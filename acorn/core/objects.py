from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from acorn.utils.hash import object_hash


@dataclass(frozen=True)
class Leaf:
    content: bytes

    kind: str = "leaf"

    def serialize(self) -> bytes:
        return self.content

    @property
    def hash(self) -> str:
        return object_hash(self.kind, self.serialize())


@dataclass(frozen=True)
class TreeEntry:
    mode: str
    kind: str
    hash: str
    name: str

    def serialize(self) -> str:
        return f"{self.mode} {self.kind} {self.hash} {self.name}"


@dataclass(frozen=True)
class Tree:
    entries: tuple[TreeEntry, ...]

    kind: str = "tree"

    @classmethod
    def from_entries(cls, entries: Iterable[TreeEntry]) -> "Tree":
        return cls(tuple(sorted(entries, key=lambda entry: entry.name)))

    def serialize(self) -> bytes:
        lines = [entry.serialize() for entry in self.entries]
        return ("\n".join(lines) + ("\n" if lines else "")).encode("utf-8")

    @property
    def hash(self) -> str:
        return object_hash(self.kind, self.serialize())


@dataclass(frozen=True)
class Acorn:
    tree: str
    parents: tuple[str, ...]
    author: str
    timestamp: int
    message: str

    kind: str = "acorn"

    def serialize(self) -> bytes:
        lines = [f"tree {self.tree}"]
        for parent in self.parents:
            lines.append(f"parent {parent}")
        lines.extend(
            [
                f"author {self.author}",
                f"timestamp {self.timestamp}",
                "",
                self.message,
            ]
        )
        return "\n".join(lines).encode("utf-8")

    @property
    def hash(self) -> str:
        return object_hash(self.kind, self.serialize())

    @property
    def parent(self) -> str | None:
        return self.parents[0] if self.parents else None


def parse_tree(content: bytes) -> Tree:
    entries: list[TreeEntry] = []
    text = content.decode("utf-8")
    for line in text.splitlines():
        if not line:
            continue
        mode, kind, hash_value, name = line.split(" ", 3)
        entries.append(TreeEntry(mode=mode, kind=kind, hash=hash_value, name=name))
    return Tree.from_entries(entries)


def parse_acorn(content: bytes) -> Acorn:
    header, _, message = content.decode("utf-8").partition("\n\n")
    data: dict[str, str] = {}
    parents: list[str] = []
    for line in header.splitlines():
        key, value = line.split(" ", 1)
        if key == "parent":
            parents.append(value)
            continue
        data[key] = value
    return Acorn(
        tree=data["tree"],
        parents=tuple(parents),
        author=data["author"],
        timestamp=int(data["timestamp"]),
        message=message,
    )

