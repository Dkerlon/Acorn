from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class IndexEntry:
    path: str
    hash: str
    mode: str
    size: int
    mtime: int


class Index:
    def __init__(self, path: Path) -> None:
        self.path = path

    def init(self) -> None:
        self.path.write_text(
            json.dumps({"version": 1, "entries": {}}, indent=2) + "\n",
            encoding="utf-8",
        )

    def load(self) -> dict[str, IndexEntry]:
        if not self.path.exists():
            return {}
        data = json.loads(self.path.read_text(encoding="utf-8") or "{}")
        entries = data.get("entries", {})
        return {
            path: IndexEntry(path=path, **payload)
            for path, payload in entries.items()
        }

    def save(self, entries: dict[str, IndexEntry]) -> None:
        payload = {
            "version": 1,
            "entries": {
                path: {
                    "hash": entry.hash,
                    "mode": entry.mode,
                    "size": entry.size,
                    "mtime": entry.mtime,
                }
                for path, entry in sorted(entries.items())
            },
        }
        self.path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

