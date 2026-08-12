from __future__ import annotations

from pathlib import Path


ACORN_DIR = ".acorn"


def normalize_repo_path(repo_root: Path, path: Path) -> str:
    return path.resolve().relative_to(repo_root.resolve()).as_posix()


def is_internal_path(path: Path) -> bool:
    return ACORN_DIR in path.parts

