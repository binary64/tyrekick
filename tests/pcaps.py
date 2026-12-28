"""Writes small capture files for the tests."""
import socket
import struct


def pcap(path, *packets, link=101):
    """packets: (proto, src, sport, dst, dport, seq, flags, payload); link 101 = raw IP, 239 = NFLOG"""
    with open(path, "wb") as f:
        f.write(struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 262144, link))
        for proto, src, sport, dst, dport, seq, flags, data in packets:
            if proto == 17:
                body = struct.pack(">HHHH", sport, dport, 8 + len(data), 0) + data
            else:
                body = struct.pack(">HHIIBBHHH", sport, dport, seq, 0, 5 << 4, flags, 1000, 0, 0) + data
            ip = struct.pack(">BBHHHBBH4s4s", 0x45, 0, 20 + len(body), 0, 0, 64, proto, 0,
                             socket.inet_aton(src), socket.inet_aton(dst)) + body
            if link == 239:
                tlv = struct.pack("<HH", 8, 1) + b"\0" * 4 + struct.pack("<HH", 4 + len(ip), 9) + ip
                ip = b"\x02\0\0\x40" + tlv
            f.write(struct.pack("<IIII", 0, 0, len(ip), len(ip)) + ip)


def _name(host):
    return b"".join(bytes([len(p)]) + p.encode() for p in host.split(".")) + b"\0"


def dns_question(host):
    return struct.pack(">6H", 1, 0x100, 1, 0, 0, 0) + _name(host) + struct.pack(">HH", 1, 1)


def dns_answer(host, address):
    return (struct.pack(">6H", 1, 0x8180, 1, 1, 0, 0) + _name(host) + struct.pack(">HH", 1, 1)
            + b"\xc0\x0c" + struct.pack(">HHIH", 1, 1, 60, 4) + socket.inet_aton(address))


def client_hello(host):
    sni = struct.pack(">HBH", len(host) + 3, 0, len(host)) + host.encode()
    ext = struct.pack(">HH", 10, 2) + b"\0\0" + struct.pack(">HH", 0, len(sni)) + sni
    body = b"\x03\x03" + b"r" * 32 + b"\0" + b"\0\x02\x13\x01" + b"\x01\0" + struct.pack(">H", len(ext)) + ext
    hello = b"\x01" + len(body).to_bytes(3, "big") + body
    return b"\x16\x03\x01" + struct.pack(">H", len(hello)) + hello
