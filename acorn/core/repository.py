from __future__ import annotations

import os
import time
from dataclasses import dataclass
from pathlib import Path

from acorn.core.index import Index, IndexEntry
from acorn.core.objects import Acorn, Leaf, Tree, TreeEntry, parse_acorn, parse_tree
from acorn.core.refs import Refs
from acorn.storage.object_store import ObjectStore
from acorn.utils.paths import ACORN_DIR, is_internal_path, normalize_repo_path


class AcornError(Exception):
    pass


@dataclass(frozen=True)
class AddResult:
    files: tuple[str, ...]


@dataclass(frozen=True)
class HealthResult:
    branch: str
    last_acorn: str | None
    staged: tuple[str, ...]
    modified: tuple[str, ...]
    untracked: tuple[str, ...]
    removed: tuple[str, ...]


@dataclass(frozen=True)
class SeedResult:
    acorn_hash: str
    tree_hash: str
    parent_hash: str | None
    branch: str
    message: str
    files_changed: int
    verbose_events: tuple[tuple[str, str, str], ...]


@dataclass(frozen=True)
class ForestEntry:
    hash: str
    parent: str | None
    author: str
    timestamp: int
    message: str


class Repository:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.acorn_dir = self.root / ACORN_DIR
        self.index = Index(self.acorn_dir / "index")
        self.refs = Refs(self.acorn_dir)
        self.objects = ObjectStore(self.acorn_dir / "objects")

    @classmethod
    def discover(cls, start: Path | None = None) -> "Repository":
        current = (start or Path.cwd()).resolve()
        for candidate in (current, *current.parents):
            if (candidate / ACORN_DIR).is_dir():
                return cls(candidate)
        raise AcornError("not an Acorn grove. Run 'acorn plant' first.")

    @classmethod
    def plant(cls, root: Path | None = None) -> "Repository":
        repo = cls((root or Path.cwd()).resolve())
        if repo.acorn_dir.exists():
            raise AcornError("an Acorn grove already exists here.")

        repo.acorn_dir.mkdir()
        (repo.acorn_dir / "objects").mkdir()
        repo.refs.init("main")
        (repo.acorn_dir / "config").write_text(
            "[core]\nrepositoryformatversion = 1\n",
            encoding="utf-8",
        )
        repo.index.init()
        return repo

    def add(self, paths: tuple[Path, ...]) -> AddResult:
        entries = self.index.load()
        files: list[Path] = []
        for raw_path in paths:
            path = (Path.cwd() / raw_path).resolve() if not raw_path.is_absolute() else raw_path.resolve()
            if path == self.root:
                files.extend(self._walk_files(self.root))
            elif path.is_dir():
                files.extend(self._walk_files(path))
            elif path.is_file():
                files.append(path)
            else:
                raise AcornError(f"path does not exist: {raw_path}")

        added: list[str] = []
        for file_path in sorted(set(files)):
            if not file_path.is_relative_to(self.root):
                raise AcornError(f"path is outside the grove: {file_path}")
            if is_internal_path(file_path.relative_to(self.root)):
                continue

            rel_path = normalize_repo_path(self.root, file_path)
            stat = file_path.stat()
            leaf = Leaf(file_path.read_bytes())
            leaf_hash = self.objects.write(leaf.kind, leaf.serialize())
            entries[rel_path] = IndexEntry(
                path=rel_path,
                hash=leaf_hash,
                mode=self._mode_for(stat.st_mode),
                size=stat.st_size,
                mtime=int(stat.st_mtime),
            )
            added.append(rel_path)

        self.index.save(entries)
        return AddResult(files=tuple(added))

    def health(self) -> HealthResult:
        entries = self.index.load()
        current_tree = self._current_tree_entries()
        staged = sorted(
            path
            for path, entry in entries.items()
            if current_tree.get(path) != entry.hash
        )
        tracked_paths = set(current_tree) | set(entries)
        workspace = self._workspace_hashes()

        modified = sorted(
            path
            for path in tracked_paths
            if path in workspace and path not in entries and current_tree.get(path) != workspace[path]
        )
        removed = sorted(path for path in tracked_paths if path not in workspace and path not in entries)
        untracked = sorted(path for path in workspace if path not in tracked_paths)

        return HealthResult(
            branch=self.refs.current_branch(),
            last_acorn=self.refs.current_acorn(),
            staged=tuple(staged),
            modified=tuple(modified),
            untracked=tuple(untracked),
            removed=tuple(removed),
        )

    def seed(self, message: str, author: str = "Acorn User <acorn@example.local>") -> SeedResult:
        entries = self.index.load()
        if not entries:
            raise AcornError("nothing in the Nursery. Run 'acorn add <path>' first.")

        parent_hash = self.refs.current_acorn()
        base_entries = self._current_tree_entries()
        snapshot = dict(base_entries)
        for path, entry in entries.items():
            snapshot[path] = entry.hash

        tree_hash, tree_events = self._write_tree(snapshot)
        acorn = Acorn(
            tree=tree_hash,
            parent=parent_hash,
            author=author,
            timestamp=int(time.time()),
            message=message,
        )
        acorn_hash = self.objects.write(acorn.kind, acorn.serialize())
        self.refs.update_current(acorn_hash)
        self.index.save({})

        verbose_events = (
            *[(kind, path, hash_value) for kind, path, hash_value in tree_events],
            ("acorn", "/", acorn_hash),
            ("ref", f"refs/branches/{self.refs.current_branch()}", acorn_hash),
        )
        return SeedResult(
            acorn_hash=acorn_hash,
            tree_hash=tree_hash,
            parent_hash=parent_hash,
            branch=self.refs.current_branch(),
            message=message,
            files_changed=len(entries),
            verbose_events=tuple(verbose_events),
        )

    def forest(self, limit: int | None = None) -> tuple[ForestEntry, ...]:
        entries: list[ForestEntry] = []
        current = self.refs.current_acorn()
        while current:
            stored = self.objects.read(current)
            if stored.kind != "acorn":
                raise AcornError(f"object is not an acorn: {current}")
            acorn = parse_acorn(stored.content)
            entries.append(
                ForestEntry(
                    hash=current,
                    parent=acorn.parent,
                    author=acorn.author,
                    timestamp=acorn.timestamp,
                    message=acorn.message,
                )
            )
            if limit is not None and len(entries) >= limit:
                break
            current = acorn.parent
        return tuple(entries)

    def _walk_files(self, root: Path) -> list[Path]:
        files: list[Path] = []
        for dirpath, dirnames, filenames in os.walk(root):
            current = Path(dirpath)
            dirnames[:] = [
                dirname
                for dirname in dirnames
                if dirname != ACORN_DIR and dirname != ".git"
            ]
            for filename in filenames:
                path = current / filename
                if not is_internal_path(path.relative_to(self.root)):
                    files.append(path)
        return files

    def _workspace_hashes(self) -> dict[str, str]:
        hashes: dict[str, str] = {}
        for path in self._walk_files(self.root):
            rel_path = normalize_repo_path(self.root, path)
            leaf = Leaf(path.read_bytes())
            hashes[rel_path] = leaf.hash
        return hashes

    def _current_tree_entries(self) -> dict[str, str]:
        current = self.refs.current_acorn()
        if not current:
            return {}
        acorn_obj = self.objects.read(current)
        acorn = parse_acorn(acorn_obj.content)
        return self._flatten_tree(acorn.tree)

    def _flatten_tree(self, tree_hash: str, prefix: str = "") -> dict[str, str]:
        stored = self.objects.read(tree_hash)
        tree = parse_tree(stored.content)
        result: dict[str, str] = {}
        for entry in tree.entries:
            path = f"{prefix}{entry.name}"
            if entry.kind == "leaf":
                result[path] = entry.hash
            elif entry.kind == "tree":
                result.update(self._flatten_tree(entry.hash, f"{path}/"))
        return result

    def _write_tree(self, files: dict[str, str]) -> tuple[str, list[tuple[str, str, str]]]:
        nested: dict[str, object] = {}
        for path, hash_value in sorted(files.items()):
            cursor = nested
            parts = path.split("/")
            for part in parts[:-1]:
                cursor = cursor.setdefault(part, {})  # type: ignore[assignment]
            cursor[parts[-1]] = hash_value

        events: list[tuple[str, str, str]] = []

        def write_node(node: dict[str, object], path: str) -> str:
            entries: list[TreeEntry] = []
            for name, value in sorted(node.items()):
                if isinstance(value, dict):
                    child_hash = write_node(value, f"{path}{name}/")
                    entries.append(TreeEntry("040000", "tree", child_hash, name))
                else:
                    entries.append(TreeEntry("100644", "leaf", str(value), name))
            tree = Tree.from_entries(entries)
            tree_hash = self.objects.write(tree.kind, tree.serialize())
            events.append(("tree", path or "/", tree_hash))
            return tree_hash

        return write_node(nested, ""), events

    @staticmethod
    def _mode_for(st_mode: int) -> str:
        return "100755" if st_mode & 0o111 else "100644"

