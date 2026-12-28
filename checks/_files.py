"""Reading files and ELF headers from an unpacked AppImage (helper, not a check)."""
import os
import struct


def regular(root):
    """Yield (path, relative path, size) of every regular file. Symlinks are left out and a
    file with several hard links comes once, so sizes add up to what is really there."""
    seen = set()
    for d, dirs, files in os.walk(root):
        dirs.sort()
        for f in sorted(files):
            p = os.path.join(d, f)
            if os.path.islink(p) or not os.path.isfile(p):
                continue
            st = os.stat(p)
            if st.st_nlink > 1:
                if (st.st_dev, st.st_ino) in seen:
                    continue
                seen.add((st.st_dev, st.st_ino))
            yield p, os.path.relpath(p, root), st.st_size


def inside(root, path):
    """The real path if `path` is a regular file inside root after following links, else None.
    An AppImage can hold a link to any file of the machine that reads it."""
    real, base = os.path.realpath(path), os.path.realpath(root)
    return real if real.startswith(base + os.sep) and os.path.isfile(real) else None


def read(path, limit=1 << 20):
    with open(path, "rb") as f:
        return f.read(limit)


def elf_sections(path):
    """[(name, type, offset, size)] of an ELF file, or None if it isn't a little-endian ELF."""
    with open(path, "rb") as f:
        head = f.read(64)
        if len(head) < 64 or head[:4] != b"\x7fELF" or head[5] != 1:
            return None
        if head[4] == 2:
            shoff, (entsize, count, strndx) = struct.unpack("<Q", head[0x28:0x30])[0], struct.unpack("<HHH", head[0x3A:0x40])
            fmt = "<IIQQQQ"
        else:
            shoff, (entsize, count, strndx) = struct.unpack("<I", head[0x20:0x24])[0], struct.unpack("<HHH", head[0x2E:0x34])
            fmt = "<IIIIII"
        width = struct.calcsize(fmt)
        if not width <= entsize <= 256 or strndx >= count or shoff > os.path.getsize(path):
            return []
        f.seek(shoff)
        table = f.read(entsize * count)
        if len(table) < entsize * count:
            return []
        rows = [struct.unpack_from(fmt, table, i * entsize) for i in range(count)]
        if rows[strndx][4] > os.path.getsize(path):
            return []
        f.seek(rows[strndx][4])
        strings = f.read(min(rows[strndx][5], 1 << 20))
    return [(strings[r[0]:r[0] + 200].split(b"\0", 1)[0].decode("ascii", "replace"), r[1], r[4], r[5]) for r in rows]


SHT_NOBITS = 8


def debug_and_symbols(path):
    """(bytes of debug information, bytes of the symbol table), both removable with strip.

    .debug_gdb_scripts doesn't count: Rust puts that tiny section in release builds too."""
    size = os.path.getsize(path)
    debug = symbols = 0
    for name, kind, _, length in elf_sections(path) or []:
        if kind == SHT_NOBITS or length > size:
            continue
        if name.startswith((".debug_", ".zdebug_", ".gdb_index")) and name != ".debug_gdb_scripts":
            debug += length
        elif name in (".symtab", ".strtab"):
            symbols += length
    return debug, symbols
