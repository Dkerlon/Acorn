from __future__ import annotations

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

