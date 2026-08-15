from __future__ import annotations

import zlib
from dataclasses import dataclass
from pathlib import Path

from acorn.utils.hash import object_hash, object_payload


@dataclass(frozen=True)
class StoredObject:
    kind: str
    content: bytes
    hash: str


class ObjectStore:
    def __init__(self, objects_dir: Path) -> None:
        self.objects_dir = objects_dir

    def write(self, kind: str, content: bytes) -> str:
        hash_value = object_hash(kind, content)
        path = self.path_for(hash_value)
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(zlib.compress(object_payload(kind, content)))
        return hash_value

    def read(self, hash_value: str) -> StoredObject:
        path = self.path_for(hash_value)
        if not path.exists():
            raise FileNotFoundError(f"object not found: {hash_value}")

        raw = zlib.decompress(path.read_bytes())
        header, content = raw.split(b"\0", 1)
        kind, _size = header.decode("utf-8").split(" ", 1)
        return StoredObject(kind=kind, content=content, hash=hash_value)

    def path_for(self, hash_value: str) -> Path:
        return self.objects_dir / hash_value[:2] / hash_value[2:]

    def hashes(self) -> tuple[str, ...]:
        hashes: list[str] = []
        if not self.objects_dir.exists():
            return ()
        for directory in sorted(self.objects_dir.iterdir()):
            if not directory.is_dir() or len(directory.name) != 2:
                continue
            for path in sorted(directory.iterdir()):
                if path.is_file():
                    hashes.append(f"{directory.name}{path.name}")
        return tuple(hashes)

