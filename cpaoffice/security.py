"""What this kit can show about where it listens and talks. Read from the live process.

Not Boyd-signed."""

from __future__ import annotations

import json
import os
import socket
import struct
from pathlib import Path

from . import paths

PROOF = paths.KIT_ROOT / "proofs" / "airgap-latest.json"
TCP_STATES = {"01": "ESTABLISHED", "0A": "LISTEN", "06": "TIME_WAIT", "08": "CLOSE_WAIT", "02": "SYN_SENT"}


def _addr(hexaddr: str) -> tuple[str, int]:
    ip, port = hexaddr.split(":")
    port_n = int(port, 16)
    raw = bytes.fromhex(ip)
    if len(raw) == 4:
        return socket.inet_ntop(socket.AF_INET, struct.pack("<I", int(ip, 16))), port_n
    # /proc/net/tcp6 stores four little-endian 32-bit words
    words = [raw[i:i + 4][::-1] for i in range(0, 16, 4)]
    return socket.inet_ntop(socket.AF_INET6, b"".join(words)), port_n


def _socket_inodes(pid: int | str = "self") -> set[str]:
    out = set()
    fd_dir = Path(f"/proc/{pid}/fd")
    try:
        for fd in fd_dir.iterdir():
            try:
                target = os.readlink(fd)
            except OSError:
                continue
            if target.startswith("socket:["):
                out.add(target[8:-1])
    except OSError:
        pass
    return out


def sockets(pid: int | str = "self") -> list[dict]:
    """Every TCP socket this process holds, with local and remote addresses."""
    inodes = _socket_inodes(pid)
    rows = []
    for table in ("tcp", "tcp6"):
        p = Path(f"/proc/{pid}/net/{table}")
        if not p.is_file():
            continue
        for line in p.read_text().splitlines()[1:]:
            parts = line.split()
            if len(parts) < 10 or parts[9] not in inodes:
                continue
            (lip, lport), (rip, rport) = _addr(parts[1]), _addr(parts[2])
            rows.append({
                "local": f"{lip}:{lport}", "remote": f"{rip}:{rport}",
                "state": TCP_STATES.get(parts[3], parts[3]),
                "loopback": _is_loopback(lip) and (_is_loopback(rip) or rip in ("0.0.0.0", "::")),
            })
    return rows


def _is_loopback(ip: str) -> bool:
    return ip.startswith("127.") or ip in ("::1", "::ffff:127.0.0.1")


def snapshot() -> dict:
    socks = sockets()
    listening = [s for s in socks if s["state"] == "LISTEN"]
    outside = [s for s in socks if not s["loopback"]]
    proof = None
    if PROOF.is_file():
        try:
            proof = json.loads(PROOF.read_text())
        except ValueError:
            proof = None
    return {
        "bind": f"{paths.HOST}:{paths.PORT}",
        "listening": listening,
        "sockets": socks,
        "outside_connections": len(outside),
        "all_loopback": not outside,
        "host_guard": "requests whose Host is not 127.0.0.1 or localhost get 403",
        "desk_modes": {
            "1099": "rules-only (DESK_LABELS=rules; no label model)",
            "bank": "BANKREC_MODEL=0 (no model)",
            "tax": "local reader; page images stay in the office folder",
        },
        "data": "Invented office. Names are made up, SSNs are 9XX, EINs start 98-.",
        "airgap": proof,
    }
