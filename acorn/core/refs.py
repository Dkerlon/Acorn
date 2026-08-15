from __future__ import annotations

import re
from pathlib import Path


class Refs:
    def __init__(self, acorn_dir: Path) -> None:
        self.acorn_dir = acorn_dir

    @property
    def head_path(self) -> Path:
        return self.acorn_dir / "HEAD"

    def init(self, branch: str = "main") -> None:
        (self.acorn_dir / "refs" / "branches").mkdir(parents=True, exist_ok=True)
        (self.acorn_dir / "refs" / "tags").mkdir(parents=True, exist_ok=True)
        self.head_path.write_text(f"ref: refs/branches/{branch}\n", encoding="utf-8")
        self.branch_path(branch).write_text("", encoding="utf-8")

    def current_branch(self) -> str:
        head = self.head_path.read_text(encoding="utf-8").strip()
        if not head.startswith("ref: refs/branches/"):
            return "detached"
        return head.removeprefix("ref: refs/branches/")

    def current_ref_path(self) -> Path:
        head = self.head_path.read_text(encoding="utf-8").strip()
        if not head.startswith("ref: "):
            raise ValueError("detached HEAD is not supported in the MVP")
        return self.acorn_dir / head.removeprefix("ref: ")

    def current_acorn(self) -> str | None:
        ref_path = self.current_ref_path()
        if not ref_path.exists():
            return None
        value = ref_path.read_text(encoding="utf-8").strip()
        return value or None

    def update_current(self, hash_value: str) -> None:
        self.current_ref_path().write_text(f"{hash_value}\n", encoding="utf-8")

    def branch_path(self, name: str) -> Path:
        return self.acorn_dir / "refs" / "branches" / name

    def branches(self) -> dict[str, str | None]:
        refs_dir = self.acorn_dir / "refs" / "branches"
        result: dict[str, str | None] = {}
        for path in sorted(refs_dir.iterdir()):
            if not path.is_file():
                continue
            value = path.read_text(encoding="utf-8").strip()
            result[path.name] = value or None
        return result

    def branch_exists(self, name: str) -> bool:
        return self.branch_path(name).is_file()

    def create_branch(self, name: str, acorn_hash: str | None) -> None:
        self.validate_branch_name(name)
        path = self.branch_path(name)
        if path.exists():
            raise ValueError(f"root already exists: {name}")
        path.write_text(f"{acorn_hash or ''}\n", encoding="utf-8")

    def switch(self, name: str) -> None:
        if not self.branch_exists(name):
            raise ValueError(f"unknown root: {name}")
        self.head_path.write_text(f"ref: refs/branches/{name}\n", encoding="utf-8")

    def acorn_for_branch(self, name: str) -> str | None:
        if not self.branch_exists(name):
            raise ValueError(f"unknown root: {name}")
        value = self.branch_path(name).read_text(encoding="utf-8").strip()
        return value or None

    def delete_branch(self, name: str) -> None:
        if not self.branch_exists(name):
            raise ValueError(f"unknown root: {name}")
        self.branch_path(name).unlink()

    @staticmethod
    def validate_branch_name(name: str) -> None:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name):
            raise ValueError("root names must start with a letter or number and contain only letters, numbers, '.', '_' or '-'")
        if ".." in name or name.startswith("."):
            raise ValueError("invalid root name")

