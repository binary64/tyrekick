"""Who did the app talk to? Reads packet captures with the standard library (helper, not a check).

The sandbox takes two captures. `net.pcap` has every packet on the machine, including the
runner's own traffic to GitHub and Azure. `app.pcap` has only packets sent by the app's
user: the kernel copies them out by owner (iptables `-m owner --uid-owner`, NFLOG), so
nothing has to be guessed. Runs from before app.pcap existed fall back to matching net.pcap
against the connect() calls in the strace log.

Names come from what the app itself sent: TLS SNI, the HTTP Host header, DNS questions.
QUIC hides its SNI, so those connections get the name whose DNS answer held the address.
"""
import ipaddress
import re
import socket
import struct

from checks._strace import calls, logs

MAX_PACKETS = 2_000_000
MAX_STREAM = 64 * 1024                      # how much of each connection's start is kept
HOST = re.compile(r"^(?=.{1,253}$)[a-z0-9_]([a-z0-9_.-]*[a-z0-9_])?$")
REQUEST = re.compile(rb"(?:^|(?<=\n))(GET|HEAD|POST|PUT|DELETE|OPTIONS|PATCH|CONNECT) (\S{1,4000}) HTTP/1\.[01]\r\n"
                     rb"((?:[^\r\n]{1,8000}\r\n){0,100})")
# Azure's resolver suffix: added by the runner's resolver settings, not by the app
RUNNER_SUFFIX = re.compile(r"\.(internal\.cloudapp\.net|cloudapp\.internal)$")


def hostname(raw):
    """A lower-case host name, or None if the bytes are not one."""
    text = raw.decode("ascii", "replace") if isinstance(raw, bytes) else str(raw)
    text = text.strip().lower().rstrip(".")
    return text if HOST.match(text) else None


# ---------------------------------------------------------------- pcap
def _ip_packet(link, frame):
    """The IP packet inside one captured frame, or None."""
    if link == 239:                                    # NFLOG: 4-byte header, then TLVs
        at = 4
        while at + 4 <= len(frame):
            size, kind = struct.unpack_from("<HH", frame, at)
            if size < 4:
                return None
            if kind & 0x7FFF == 9:                     # NFULA_PAYLOAD
                return frame[at + 4:at + size]
            at += (size + 3) & ~3
        return None
    skip, proto_at = {1: (14, 12), 113: (16, 14), 276: (20, 0), 101: (0, None), 12: (0, None)}.get(link, (None, None))
    if skip is None or len(frame) < skip:
        return None
    if proto_at is not None and struct.unpack_from(">H", frame, proto_at)[0] not in (0x0800, 0x86DD):
        return None
    return frame[skip:]


def packets(path):
    """Yield (proto, src, sport, dst, dport, seq, flags, payload) for TCP (6) and UDP (17)."""
    with open(path, "rb") as f:
        head = f.read(24)
        if len(head) < 24:
            return
        order = {b"\xd4\xc3\xb2\xa1": "<", b"\x4d\x3c\xb2\xa1": "<",
                 b"\xa1\xb2\xc3\xd4": ">", b"\xa1\xb2\x3c\x4d": ">"}.get(head[:4])
        if not order:
            raise ValueError("not a pcap file")
        link = struct.unpack(order + "I", head[20:24])[0] & 0xFFFF
        for _ in range(MAX_PACKETS):
            rec = f.read(16)
            if len(rec) < 16:
                return
            size = struct.unpack(order + "I", rec[8:12])[0]
            if size > 1 << 20:
                raise ValueError("bad packet length")
            ip = _ip_packet(link, f.read(size))
            if not ip or len(ip) < 20:
                continue
            if ip[0] >> 4 == 4:
                if struct.unpack_from(">H", ip, 6)[0] & 0x1FFF:
                    continue                           # a later fragment has no ports
                proto, body = ip[9], ip[(ip[0] & 15) * 4:struct.unpack_from(">H", ip, 2)[0] or None]
                src, dst = socket.inet_ntop(socket.AF_INET, ip[12:16]), socket.inet_ntop(socket.AF_INET, ip[16:20])
            elif ip[0] >> 4 == 6 and len(ip) >= 40:
                proto, body = ip[6], ip[40:]
                src, dst = socket.inet_ntop(socket.AF_INET6, ip[8:24]), socket.inet_ntop(socket.AF_INET6, ip[24:40])
            else:
                continue
            if proto == 17 and len(body) >= 8:
                sport, dport = struct.unpack_from(">HH", body)
                yield 17, src, sport, dst, dport, 0, 0, body[8:]
            elif proto == 6 and len(body) >= 20:
                sport, dport, seq = struct.unpack_from(">HHI", body)
                yield 6, src, sport, dst, dport, seq, body[13], body[(body[12] >> 4) * 4:]


# ---------------------------------------------------------------- DNS
def _dns_name(msg, at):
    labels, end = [], None
    for _ in range(128):
        n = msg[at]
        if n & 0xC0 == 0xC0:
            end = end or at + 2
            at = (n & 0x3F) << 8 | msg[at + 1]
        elif n == 0:
            return b".".join(labels), end or at + 1
        else:
            labels.append(msg[at + 1:at + 1 + n])
            at += 1 + n
    raise ValueError("name too long")


def dns(msg):
    """(question name, {addresses in the answer}) or (None, set()) for anything malformed."""
    try:
        _, _, questions, answers = struct.unpack_from(">4H", msg)
        if questions != 1:
            return None, set()
        raw, at = _dns_name(msg, 12)
        at += 4
        found = set()
        for _ in range(min(answers, 100)):
            _, at = _dns_name(msg, at)
            kind, _, _, size = struct.unpack_from(">HHIH", msg, at)
            data = msg[at + 10:at + 10 + size]
            if (kind, len(data)) == (1, 4):
                found.add(socket.inet_ntop(socket.AF_INET, data))
            elif (kind, len(data)) == (28, 16):
                found.add(socket.inet_ntop(socket.AF_INET6, data))
            at += 10 + size
        return hostname(raw), found
    except (IndexError, struct.error, ValueError):
        return None, set()


# ---------------------------------------------------------------- TLS and HTTP
def sni(stream):
    """Server name in a TLS ClientHello, or None."""
    try:
        hello, at = b"", 0
        while stream[at] == 22 and stream[at + 1] == 3:            # join handshake records
            size = struct.unpack_from(">H", stream, at + 3)[0]
            hello += stream[at + 5:at + 5 + size]
            at += 5 + size
            if at >= len(stream) or len(hello) >= 4 + int.from_bytes(hello[1:4], "big"):
                break
        if hello[0] != 1:
            return None
        at = 4 + 2 + 32
        at += 1 + hello[at]                                         # session id
        at += 2 + struct.unpack_from(">H", hello, at)[0]            # cipher suites
        at += 1 + hello[at]                                         # compression
        end = at + 2 + struct.unpack_from(">H", hello, at)[0]
        at += 2
        while at + 4 <= end:
            kind, size = struct.unpack_from(">HH", hello, at)
            if kind == 0:
                n = struct.unpack_from(">H", hello, at + 7)[0]
                name = hello[at + 9:at + 9 + n]
                return hostname(name) if len(name) == n else None
            at += 4 + size
    except (IndexError, struct.error):
        pass
    return None


def http_requests(stream):
    """[(method, host or None, path without query)] of plain HTTP/1 requests."""
    if not REQUEST.match(stream):
        return []
    out = []
    for method, target, headers in REQUEST.findall(stream):
        host = re.search(rb"(?im)^host:[ \t]*([^\r\n:]+)", headers)
        path = re.sub(r"^https?://[^/?#]*", "", target.decode("ascii", "replace"), flags=re.I)
        out.append((method.decode(), hostname(host.group(1)) if host else None, re.split(r"[?#]", path)[0][:200] or "/"))
    return out


def _stream(parts, first):
    """The start of a connection, put together from {sequence number: payload}."""
    base = first if first is not None else min(parts, default=0)
    out = b""
    for offset, data in sorted(((seq - base) & 0xFFFFFFFF, data) for seq, data in parts.items()):
        if offset > len(out):
            break                                                   # a packet is missing
        out += data[len(out) - offset:]
    return out[:MAX_STREAM]


# ---------------------------------------------------------------- the app's traffic
def connects(ctx):
    """{(address, port)} of the app's successful or pending connect() calls."""
    out = set()
    for _, call in calls(logs(ctx), "connect"):
        addr = re.search(r'inet_addr\("([^"]+)"\)', call) or re.search(r'inet_pton\(AF_INET6, "([^"]+)"', call)
        port = re.search(r"sin6?_port=htons\((\d+)\)", call)
        if addr and port and "ENETUNREACH" not in call:
            out.add((addr.group(1), int(port.group(1))))
    return out


def scope(address):
    ip = ipaddress.ip_address(address)
    ip = getattr(ip, "ipv4_mapped", None) or ip
    if ip.is_loopback or ip.is_unspecified:
        return "this computer"
    return "local network" if ip.is_private or ip.is_multicast or ip.is_link_local or str(ip) == "255.255.255.255" else "internet"


def app_traffic(ctx):
    """{attribution, flows, dns_names}, or None if there is nothing to read.

    flows: [{address, port, transport, protocol, host, host_from, requests}], one per
    connection that left this computer. attribution is "uid" (exact) or "strace"."""
    exact = ctx.has("app.pcap")
    if not exact and not (ctx.has("net.pcap") and logs(ctx)):
        return None
    wanted = None if exact else connects(ctx)

    asked, answers = set(), {}
    if ctx.has("net.pcap"):
        for proto, _, sport, _, _, _, _, data in packets(ctx.path("net.pcap")):
            if proto == 17 and sport == 53:
                name, found = dns(data)
                if name:
                    answers.setdefault(name, set()).update(found)

    flows = {}
    for proto, src, sport, dst, dport, seq, flags, data in packets(ctx.path("app.pcap" if exact else "net.pcap")):
        if exact and proto == 17 and dport == 53:
            asked.add(dns(data)[0])
        if scope(dst) == "this computer" or (wanted is not None and (dst, dport) not in wanted):
            continue
        flow = flows.setdefault((proto, src, sport, dst, dport), {"parts": {}, "first": None, "size": 0})
        if flags & 0x12 == 2:             # SYN without ACK
            flow["first"] = (seq + 1) & 0xFFFFFFFF
        if data and flow["size"] < 4 * MAX_STREAM:
            if len(data) > len(flow["parts"].get(seq, b"")):
                flow["parts"][seq] = data
            flow["size"] += len(data)
    if not exact:
        reached = {a for a, _ in wanted}
        asked = {n for n, found in answers.items() if found & reached}
    asked = {n for n in asked if n and not RUNNER_SUFFIX.search(n)}

    out = []
    for (proto, _, _, dst, dport), flow in flows.items():
        if proto == 6 and flow["first"] is None:
            continue                      # no SYN from the app: it is answering, not connecting
        start = _stream(flow["parts"], flow["first"]) if proto == 6 else next(iter(flow["parts"].values()), b"")
        requests = http_requests(start) if proto == 6 else []
        host, source, protocol = None, None, "tcp" if proto == 6 else "udp"
        if requests:
            protocol, host, source = "http", requests[0][1], "http"
        elif proto == 6 and start[:2] == b"\x16\x03":
            protocol, host, source = "tls", sni(start), "sni"
        elif proto == 17 and dport == 443 and start[:1] >= b"\xc0":
            protocol = "quic"
        elif proto == 17 and dport == 53:
            protocol = "dns"
        if not host:
            names = sorted(n for n in asked if dst in answers.get(n, ()))
            host, source = (names[0], "dns") if names else (None, None)
        out.append({"address": dst, "port": dport, "transport": "tcp" if proto == 6 else "udp", "protocol": protocol,
                    "host": host, "host_from": source, "requests": requests})
    return {"attribution": "uid" if exact else "strace", "flows": out, "dns_names": sorted(asked)}
