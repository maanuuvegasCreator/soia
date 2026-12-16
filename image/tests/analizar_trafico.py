"""Analiza una captura de tráfico (.pcap) de una VM de pruebas de S.O.I.A.

Lista lo que la VM ha contactado: consultas DNS, nombres TLS (SNI), cabecera Host de HTTP
y, por cada destino (IP, protocolo, puerto), el número de conexiones y los nombres
asociados. Sirve para comparar con docs/conexiones.md (docs/pruebas-virtualbox.md).

Uso (en el equipo anfitrión, no en la imagen):
    python image/tests/analizar_trafico.py trafico.pcap > informe.md

Dependencia solo de pruebas: dpkt (BSD-3-Clause), `pip install dpkt`.
"""

from __future__ import annotations

import datetime as dt
import ipaddress
import socket
import sys
from collections import defaultdict
from dataclasses import dataclass, field

import dpkt  # type: ignore[import-untyped]

VM_NET = ipaddress.ip_network("10.0.2.0/24")  # red NAT de VirtualBox
NAT_DNS = "10.0.2.3"
WELL_KNOWN = {53: "DNS", 80: "HTTP", 123: "NTP", 443: "HTTPS", 853: "DNS-TLS", 5353: "mDNS"}


@dataclass
class Flow:
    proto: str
    ip: str
    port: int
    connections: int = 0
    packets: int = 0
    bytes: int = 0
    first: float = 0.0
    last: float = 0.0
    names: set[str] = field(default_factory=set)


def _ip(raw: bytes) -> str:
    family = socket.AF_INET if len(raw) == 4 else socket.AF_INET6
    return socket.inet_ntop(family, raw)


def tls_sni(payload: bytes) -> str | None:
    """Nombre del servidor (SNI) de un ClientHello TLS, si lo hay.

    Se recorre a mano y tolera que el ClientHello llegue partido en varios segmentos TCP
    (pasa con las claves postcuánticas): basta con que la extensión SNI esté en el primero.
    """
    if len(payload) < 44 or payload[0] != 0x16 or payload[5] != 0x01:
        return None
    try:
        pos = 5 + 4 + 2 + 32  # registro + cabecera de handshake + versión + random
        pos += 1 + payload[pos]  # session id
        pos += 2 + int.from_bytes(payload[pos : pos + 2], "big")  # cipher suites
        pos += 1 + payload[pos]  # compresión
        pos += 2  # longitud total de extensiones
        while pos + 4 <= len(payload):
            ext_type = int.from_bytes(payload[pos : pos + 2], "big")
            ext_len = int.from_bytes(payload[pos + 2 : pos + 4], "big")
            data = payload[pos + 4 : pos + 4 + ext_len]
            if ext_type == 0 and len(data) >= 5:
                name_len = int.from_bytes(data[3:5], "big")
                return data[5 : 5 + name_len].decode("ascii", "replace")
            pos += 4 + ext_len
    except IndexError:
        return None
    return None


def http_host(payload: bytes) -> str | None:
    if not payload[:8].split(b" ")[0] in (b"GET", b"POST", b"HEAD", b"PUT"):
        return None
    for line in payload.split(b"\r\n")[1:]:
        if line.lower().startswith(b"host:"):
            return line[5:].strip().decode("ascii", "replace")
    return None


def analyze(path: str) -> str:
    flows: dict[tuple[str, str, int], Flow] = {}
    dns_queries: dict[tuple[str, str], int] = defaultdict(int)  # (servidor, nombre)
    ip_names: dict[str, set[str]] = defaultdict(set)
    plain_http: list[tuple[str, str]] = []
    start = end = None
    with open(path, "rb") as handle:
        for ts, buf in dpkt.pcap.Reader(handle):
            start = ts if start is None else start
            end = ts
            try:
                eth = dpkt.ethernet.Ethernet(buf)
            except dpkt.UnpackError:
                continue
            ip = eth.data
            if not isinstance(ip, (dpkt.ip.IP, dpkt.ip6.IP6)):
                continue
            src, dst = _ip(ip.src), _ip(ip.dst)
            transport = ip.data
            # Respuestas DNS: IP → nombre
            if isinstance(transport, dpkt.udp.UDP) and transport.sport == 53:
                try:
                    msg = dpkt.dns.DNS(transport.data)
                    asked = msg.qd[0].name if msg.qd else ""
                    for answer in msg.an:
                        if answer.type in (dpkt.dns.DNS_A, dpkt.dns.DNS_AAAA):
                            # El nombre preguntado (p. ej. dl.flathub.org), no el final de la
                            # cadena CNAME (p. ej. el de la CDN).
                            ip_names[_ip(answer.rdata)].add(asked or answer.name)
                except (dpkt.UnpackError, dpkt.NeedData):
                    pass
                continue
            try:
                outgoing = ipaddress.ip_address(src) in VM_NET
            except ValueError:
                continue
            if not outgoing or not isinstance(transport, (dpkt.tcp.TCP, dpkt.udp.UDP)):
                continue
            proto = "TCP" if isinstance(transport, dpkt.tcp.TCP) else "UDP"
            key = (proto, dst, transport.dport)
            flow = flows.setdefault(key, Flow(proto, dst, transport.dport, first=ts))
            flow.packets += 1
            flow.bytes += len(transport.data)
            flow.last = ts
            payload = bytes(transport.data)
            if proto == "TCP":
                tcp = transport
                if tcp.flags & dpkt.tcp.TH_SYN and not tcp.flags & dpkt.tcp.TH_ACK:
                    flow.connections += 1
                name = tls_sni(payload) or http_host(payload)
                if name:
                    flow.names.add(name)
                    if transport.dport == 80:
                        plain_http.append((name, payload.split(b"\r\n")[0].decode("ascii", "replace")))
            else:
                if transport.dport == 53:
                    try:
                        for q in dpkt.dns.DNS(payload).qd:
                            dns_queries[(dst, q.name)] += 1
                    except (dpkt.UnpackError, dpkt.NeedData):
                        pass
                flow.connections += 1 if flow.packets == 1 else 0

    for flow in flows.values():
        flow.names |= ip_names.get(flow.ip, set())

    def when(t: float) -> str:
        assert start is not None
        seconds = int(t - start)
        return f"+{seconds // 60:02d}:{seconds % 60:02d}"

    out = ["# Análisis de tráfico", ""]
    if start is not None and end is not None:
        out.append(
            f"Duración de la captura: {(end - start) / 60:.1f} min. Horas relativas al inicio de "
            "la captura (VirtualBox empieza en 0). Origen: la VM (red NAT 10.0.2.0/24; el DNS "
            f"de la NAT de VirtualBox es {NAT_DNS})."
        )
    out += ["", "## Consultas DNS", "", "| Servidor DNS | Nombre | Consultas |", "|---|---|---|"]
    out += [f"| {srv} | `{n}` | {c} |" for (srv, n), c in sorted(dns_queries.items())]
    out += [
        "",
        "## Destinos (excepto el DNS de la NAT)",
        "",
        "| Protocolo | Destino | Puerto | Servicio | Conexiones | Paquetes | Bytes enviados "
        "| Primera | Última | Nombres (SNI/Host/DNS) |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for flow in sorted(flows.values(), key=lambda f: (f.port, sorted(f.names), f.ip)):
        if flow.ip == NAT_DNS and flow.port == 53:
            continue
        names = ", ".join(f"`{n}`" for n in sorted(flow.names)) or "—"
        out.append(
            f"| {flow.proto} | {flow.ip} | {flow.port} | {WELL_KNOWN.get(flow.port, '')} | "
            f"{flow.connections} | {flow.packets} | {flow.bytes} | {when(flow.first)} | "
            f"{when(flow.last)} | {names} |"
        )
    out += ["", "## Peticiones en claro (HTTP, puerto 80)", ""]
    if plain_http:
        out += [f"- `{host}`: `{line}`" for host, line in plain_http]
    else:
        out.append("Ninguna.")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Uso: analizar_trafico.py <captura.pcap>")
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    print(analyze(sys.argv[1]), end="")
