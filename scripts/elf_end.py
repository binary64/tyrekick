#!/usr/bin/env python3
"""Print the byte offset where an AppImage's ELF runtime ends (= where the squashfs starts).

Same calculation the runtime's --appimage-offset does, without executing the runtime:
section header table offset + entry size * entry count.
"""
import struct
import sys

with open(sys.argv[1], "rb") as f:
    h = f.read(64)
if h[:4] != b"\x7fELF":
    sys.exit("not an ELF file")
is64 = h[4] == 2
end = "<" if h[5] == 1 else ">"
if is64:
    shoff = struct.unpack(end + "Q", h[0x28:0x30])[0]
    shentsize, shnum = struct.unpack(end + "HH", h[0x3A:0x3E])
else:
    shoff = struct.unpack(end + "I", h[0x20:0x24])[0]
    shentsize, shnum = struct.unpack(end + "HH", h[0x2E:0x32])
print(shoff + shentsize * shnum)
