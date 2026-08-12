from __future__ import annotations

import hashlib


def object_payload(kind: str, content: bytes) -> bytes:
    header = f"{kind} {len(content)}".encode("utf-8")
    return header + b"\0" + content


def object_hash(kind: str, content: bytes) -> str:
    return hashlib.sha256(object_payload(kind, content)).hexdigest()


def short_hash(value: str, length: int = 7) -> str:
    return value[:length]

