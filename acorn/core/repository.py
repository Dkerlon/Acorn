from __future__ import annotations

import os
import time
from dataclasses import dataclass
from difflib import unified_diff
from fnmatch import fnmatch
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
    conflicts: tuple[str, ...]


@dataclass(frozen=True)
class DiffEntry:
    path: str
    status: str
    patch: str


@dataclass(frozen=True)
class DiffResult:
    entries: tuple[DiffEntry, ...]
    staged: bool


@dataclass(frozen=True)
class RestoreResult:
    restored: tuple[str, ...]
    unstaged: tuple[str, ...]


@dataclass(frozen=True)
class RmResult:
    removed: tuple[str, ...]


@dataclass(frozen=True)
class InspectResult:
    hash: str
    kind: str
    size: int
    content: bytes
    tree_entries: tuple[TreeEntry, ...] = ()
    acorn: Acorn | None = None


@dataclass(frozen=True)
class CountResult:
    label: str
    value: int
    details: tuple[tuple[str, int], ...] = ()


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
    parents: tuple[str, ...]
    author: str
    timestamp: int
    message: str
    roots: tuple[str, ...] = ()

    @property
    def parent(self) -> str | None:
        return self.parents[0] if self.parents else None


@dataclass(frozen=True)
class RootEntry:
    name: str
    acorn_hash: str | None
    current: bool


@dataclass(frozen=True)
class RootsResult:
    roots: tuple[RootEntry, ...]


@dataclass(frozen=True)
class RootResult:
    name: str
    acorn_hash: str | None
    current: bool
    created: bool


@dataclass(frozen=True)
class DeleteRootResult:
    name: str
    acorn_hash: str | None
    forced: bool


@dataclass(frozen=True)
class GraftResult:
    source: str
    target: str
    acorn_hash: str
    source_hash: str
    mode: str
    files_changed: int
    conflicts: tuple[str, ...] = ()


class Repository:
    REMOVED_HASH = "0" * 64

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
        ignore_patterns = self._ignore_patterns()
        for file_path in sorted(set(files)):
            if not file_path.is_relative_to(self.root):
                raise AcornError(f"path is outside the grove: {file_path}")
            rel_path_obj = file_path.relative_to(self.root)
            if is_internal_path(rel_path_obj) or self._is_ignored_path(rel_path_obj, ignore_patterns):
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

    def rm(self, paths: tuple[Path, ...]) -> RmResult:
        if not paths:
            raise AcornError("choose at least one path to remove.")

        entries = self.index.load()
        current_tree = self._current_tree_entries()
        selected = self._selected_paths(paths, set(current_tree) | set(entries))
        removed: list[str] = []

        for path in selected:
            target = self.root / path
            if target.exists() and target.is_file():
                target.unlink()
            if path in current_tree:
                entries[path] = self._removed_entry(path)
            else:
                entries.pop(path, None)
            removed.append(path)

        self.index.save(entries)
        self._remove_empty_dirs()
        return RmResult(removed=tuple(sorted(removed)))

    def inspect(self, hash_prefix: str) -> InspectResult:
        hash_value = self._resolve_hash(hash_prefix)
        try:
            stored = self.objects.read(hash_value)
        except FileNotFoundError as error:
            raise AcornError(str(error)) from error

        tree_entries: tuple[TreeEntry, ...] = ()
        acorn: Acorn | None = None
        if stored.kind == "tree":
            tree_entries = parse_tree(stored.content).entries
        elif stored.kind == "acorn":
            acorn = parse_acorn(stored.content)

        return InspectResult(
            hash=stored.hash,
            kind=stored.kind,
            size=len(stored.content),
            content=stored.content,
            tree_entries=tree_entries,
            acorn=acorn,
        )

    def count(self, target: str, ext: str | None = None, by_file: bool = False) -> CountResult:
        match target:
            case "lines":
                entries = self._filtered_tree_entries(ext)
                by_path = tuple(
                    (path, self._line_count(self._leaf_content(hash_value)))
                    for path, hash_value in sorted(entries.items())
                )
                total = sum(value for _path, value in by_path)
                details = by_path if by_file else (("files", len(entries)),)
                return CountResult(label="Lines", value=total, details=details)
            case "files":
                entries = self._filtered_tree_entries(ext)
                return CountResult(label="Tracked files", value=len(entries))
            case "objects":
                details = self._object_kind_counts()
                return CountResult(label="Objects", value=sum(value for _kind, value in details), details=details)
            case "acorns":
                details = dict(self._object_kind_counts())
                return CountResult(label="Acorns", value=details.get("acorn", 0))
            case "roots":
                return CountResult(label="Roots", value=len(self.refs.branches()))
            case "nursery":
                return CountResult(label="Nursery files", value=len(self.index.load()))
            case _:
                raise AcornError("unknown count target. Choose lines, files, objects, acorns, roots or nursery.")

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
        baseline = self._index_overlay(current_tree, entries)
        conflicts = self._conflicted_paths()

        modified = sorted(
            path
            for path in tracked_paths
            if path in workspace and baseline.get(path) != workspace[path]
        )
        removed = sorted(path for path in tracked_paths if path not in workspace and path in baseline)
        untracked = sorted(path for path in workspace if path not in tracked_paths)

        return HealthResult(
            branch=self.refs.current_branch(),
            last_acorn=self.refs.current_acorn(),
            staged=tuple(staged),
            modified=tuple(modified),
            untracked=tuple(untracked),
            removed=tuple(removed),
            conflicts=conflicts,
        )

    def diff(self, paths: tuple[Path, ...] = (), staged: bool = False) -> DiffResult:
        index_entries = self.index.load()
        current_tree = self._current_tree_entries()
        workspace = self._workspace_hashes()
        workspace_content = self._workspace_content()

        before = current_tree
        after = self._index_overlay(current_tree, index_entries) if staged else workspace
        if not staged:
            before = self._index_overlay(current_tree, index_entries)

        selected = self._selected_paths(paths, set(before) | set(after), require_known=False)
        diff_paths = sorted(path for path in selected if before.get(path) != after.get(path))
        entries = tuple(
            self._diff_entry(
                path,
                before.get(path),
                after.get(path),
                after_content=workspace_content.get(path) if not staged else None,
            )
            for path in diff_paths
        )
        return DiffResult(entries=entries, staged=staged)

    def restore(self, paths: tuple[Path, ...], staged: bool = False) -> RestoreResult:
        if not paths:
            raise AcornError("choose at least one path to restore.")

        index_entries = self.index.load()
        current_tree = self._current_tree_entries()

        if staged:
            selected = self._selected_paths(paths, set(index_entries))
            for path in selected:
                index_entries.pop(path, None)
            self.index.save(index_entries)
            return RestoreResult(restored=(), unstaged=tuple(sorted(selected)))

        baseline = self._index_overlay(current_tree, index_entries)
        selected = self._selected_paths(paths, set(baseline))
        restored: list[str] = []
        for path in sorted(selected):
            target = self.root / path
            hash_value = baseline.get(path)
            if hash_value is None:
                if target.exists() and target.is_file():
                    target.unlink()
                    restored.append(path)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(self._leaf_content(hash_value))
            restored.append(path)
        self._remove_empty_dirs()
        return RestoreResult(restored=tuple(restored), unstaged=())

    def seed(self, message: str, author: str = "Acorn User <acorn@example.local>") -> SeedResult:
        conflicts = self._conflicted_paths()
        if conflicts:
            raise AcornError(f"cannot seed with unresolved graft conflicts: {', '.join(conflicts)}")
        if self._has_graft_in_progress():
            raise AcornError("cannot seed with a graft in progress. Run 'acorn graft --continue'.")

        entries = self.index.load()
        if not entries:
            raise AcornError("nothing in the Nursery. Run 'acorn add <path>' first.")

        parent_hash = self.refs.current_acorn()
        base_entries = self._current_tree_entries()
        snapshot = dict(base_entries)
        for path, entry in entries.items():
            if self._is_removed_entry(entry):
                snapshot.pop(path, None)
            else:
                snapshot[path] = entry.hash

        tree_hash, tree_events = self._write_tree(snapshot)
        acorn = Acorn(
            tree=tree_hash,
            parents=(parent_hash,) if parent_hash else (),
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

    def forest(
        self,
        limit: int | None = None,
        complete: bool = False,
        include_merges: bool = False,
        root: str | None = None,
    ) -> tuple[ForestEntry, ...]:
        root_heads = self.refs.branches()
        root_labels: dict[str, list[str]] = {}
        for name, hash_value in root_heads.items():
            if hash_value:
                root_labels.setdefault(hash_value, []).append(name)

        if complete:
            starts = tuple(hash_value for hash_value in root_heads.values() if hash_value)
        else:
            try:
                current = self.refs.acorn_for_branch(root) if root else self.refs.current_acorn()
            except ValueError as error:
                raise AcornError(str(error)) from error
            starts = (current,) if current else ()

        entries_by_hash: dict[str, ForestEntry] = {}
        stack = list(starts)
        while stack:
            current = stack.pop()
            if current in entries_by_hash:
                continue
            stored = self.objects.read(current)
            if stored.kind != "acorn":
                raise AcornError(f"object is not an acorn: {current}")
            acorn = parse_acorn(stored.content)
            entries_by_hash[current] = (
                ForestEntry(
                    hash=current,
                    parents=acorn.parents,
                    author=acorn.author,
                    timestamp=acorn.timestamp,
                    message=acorn.message,
                    roots=tuple(sorted(root_labels.get(current, ()))),
                )
            )
            if complete or include_merges:
                stack.extend(acorn.parents)
            elif acorn.parent:
                stack.append(acorn.parent)

        entries = sorted(entries_by_hash.values(), key=lambda entry: entry.timestamp, reverse=True)
        if limit is not None:
            entries = entries[:limit]
        return tuple(entries)

    def roots(self) -> RootsResult:
        current = self.refs.current_branch()
        return RootsResult(
            roots=tuple(
                RootEntry(name=name, acorn_hash=hash_value, current=name == current)
                for name, hash_value in self.refs.branches().items()
            )
        )

    def create_root(self, name: str, switch: bool = False) -> RootResult:
        if switch:
            self._ensure_clean_garden("switch roots")
        if switch and self.refs.branch_exists(name):
            return self.switch_root(name)
        try:
            self.refs.create_branch(name, self.refs.current_acorn())
        except ValueError as error:
            raise AcornError(str(error)) from error
        if switch:
            self.switch_root(name)
        return RootResult(
            name=name,
            acorn_hash=self.refs.acorn_for_branch(name),
            current=self.refs.current_branch() == name,
            created=True,
        )

    def switch_root(self, name: str) -> RootResult:
        self._ensure_clean_garden("switch roots")
        previous_entries = self._current_tree_entries()
        try:
            target_hash = self.refs.acorn_for_branch(name)
            self.refs.switch(name)
        except ValueError as error:
            raise AcornError(str(error)) from error
        self._checkout_tree(self._tree_entries_for_acorn(target_hash), previous_entries)
        self.index.save({})
        return RootResult(
            name=name,
            acorn_hash=target_hash,
            current=True,
            created=False,
        )

    def delete_root(self, name: str, force: bool = False) -> DeleteRootResult:
        if name == self.refs.current_branch():
            raise AcornError("cannot delete the current root. Switch to another Root first.")
        try:
            root_hash = self.refs.acorn_for_branch(name)
        except ValueError as error:
            raise AcornError(str(error)) from error

        current_hash = self.refs.current_acorn()
        is_merged = root_hash is None or root_hash == current_hash or (
            current_hash is not None and self._is_ancestor(root_hash, current_hash)
        )
        if not force and not is_merged:
            raise AcornError(f"root is not merged: {name}. Use -F to force delete it.")

        try:
            self.refs.delete_branch(name)
        except ValueError as error:
            raise AcornError(str(error)) from error
        return DeleteRootResult(name=name, acorn_hash=root_hash, forced=force and not is_merged)

    def graft(
        self,
        source: str,
        message: str | None = None,
        author: str = "Acorn User <acorn@example.local>",
        no_fast_forward: bool = False,
    ) -> GraftResult:
        self._ensure_clean_garden("graft roots")
        target = self.refs.current_branch()
        current_hash = self.refs.current_acorn()
        try:
            source_hash = self.refs.acorn_for_branch(source)
        except ValueError as error:
            raise AcornError(str(error)) from error

        if source == target:
            raise AcornError("cannot graft a root into itself.")
        if source_hash is None:
            raise AcornError(f"root has no acorns to graft: {source}")
        if current_hash is None:
            previous_entries = self._current_tree_entries()
            target_entries = self._tree_entries_for_acorn(source_hash)
            self.refs.update_current(source_hash)
            self._checkout_tree(target_entries, previous_entries)
            return GraftResult(
                source=source,
                target=target,
                acorn_hash=source_hash,
                source_hash=source_hash,
                mode="fast-forward",
                files_changed=self._count_changed_paths(previous_entries, target_entries),
            )
        if current_hash == source_hash or self._is_ancestor(source_hash, current_hash):
            return GraftResult(source=source, target=target, acorn_hash=current_hash, source_hash=source_hash, mode="up-to-date", files_changed=0)
        if self._is_ancestor(current_hash, source_hash):
            previous_entries = self._current_tree_entries()
            target_entries = self._tree_entries_for_acorn(source_hash)
            if no_fast_forward:
                acorn_hash = self._write_merge_acorn(
                    target_entries,
                    (current_hash, source_hash),
                    message or f"Graft {source} into {target}",
                    author,
                )
                self.refs.update_current(acorn_hash)
                self._checkout_tree(target_entries, previous_entries)
                self.index.save({})
                return GraftResult(
                    source=source,
                    target=target,
                    acorn_hash=acorn_hash,
                    source_hash=source_hash,
                    mode="merge",
                    files_changed=self._count_changed_paths(previous_entries, target_entries),
                )
            self.refs.update_current(source_hash)
            self._checkout_tree(target_entries, previous_entries)
            return GraftResult(
                source=source,
                target=target,
                acorn_hash=source_hash,
                source_hash=source_hash,
                mode="fast-forward",
                files_changed=self._count_changed_paths(previous_entries, target_entries),
            )

        base_hash = self._merge_base(current_hash, source_hash)
        base_entries = self._tree_entries_for_acorn(base_hash)
        current_entries = self._tree_entries_for_acorn(current_hash)
        source_entries = self._tree_entries_for_acorn(source_hash)
        merged_entries, conflicts = self._merge_entries(base_entries, current_entries, source_entries)
        if conflicts:
            self._checkout_tree(merged_entries, current_entries)
            self._write_conflicts(conflicts, current_entries, source_entries)
            self._write_graft_state(source_hash, message or f"Graft {source} into {target}")
            self.index.save({})
            raise AcornError(f"graft has conflicts: {', '.join(conflicts)}")

        acorn_hash = self._write_merge_acorn(
            merged_entries,
            (current_hash, source_hash),
            message or f"Graft {source} into {target}",
            author,
        )
        self.refs.update_current(acorn_hash)
        self._checkout_tree(merged_entries, current_entries)
        self.index.save({})
        return GraftResult(
            source=source,
            target=target,
            acorn_hash=acorn_hash,
            source_hash=source_hash,
            mode="merge",
            files_changed=self._count_changed_paths(current_entries, merged_entries),
        )

    def continue_graft(
        self,
        message: str | None = None,
        author: str = "Acorn User <acorn@example.local>",
    ) -> GraftResult:
        source_hash = self._read_graft_head()
        if source_hash is None:
            raise AcornError("no graft in progress.")

        conflicts = self._conflicted_paths()
        if conflicts:
            raise AcornError(f"resolve graft conflicts before continuing: {', '.join(conflicts)}")

        health = self.health()
        if any((health.modified, health.removed, health.untracked)):
            raise AcornError("add resolved files to the Nursery before continuing the graft.")
        if not health.staged:
            raise AcornError("nothing in the Nursery. Run 'acorn add <path>' after resolving conflicts.")

        current_hash = self.refs.current_acorn()
        if current_hash is None:
            raise AcornError("cannot continue graft without a current Acorn.")

        current_entries = self._tree_entries_for_acorn(current_hash)
        index_entries = self.index.load()
        merged_entries = self._index_overlay(current_entries, index_entries)
        acorn_hash = self._write_merge_acorn(
            merged_entries,
            (current_hash, source_hash),
            message or self._read_graft_message() or "Continue graft",
            author,
        )
        self.refs.update_current(acorn_hash)
        self.index.save({})
        self._clear_graft_state()
        return GraftResult(
            source="pending graft",
            target=self.refs.current_branch(),
            acorn_hash=acorn_hash,
            source_hash=source_hash,
            mode="merge",
            files_changed=len(index_entries),
        )

    def abort_graft(self) -> RestoreResult:
        if not self._has_graft_in_progress():
            raise AcornError("no graft in progress.")
        current_entries = self._current_tree_entries()
        workspace_entries = self._workspace_hashes()
        self._checkout_tree(current_entries, workspace_entries)
        self.index.save({})
        self._clear_graft_state()
        return RestoreResult(restored=tuple(sorted(current_entries)), unstaged=())

    def _write_merge_acorn(
        self,
        entries: dict[str, str],
        parents: tuple[str, str],
        message: str,
        author: str,
    ) -> str:
        tree_hash, _events = self._write_tree(entries)
        acorn = Acorn(
            tree=tree_hash,
            parents=parents,
            author=author,
            timestamp=int(time.time()),
            message=message,
        )
        return self.objects.write(acorn.kind, acorn.serialize())

    def _walk_files(self, root: Path) -> list[Path]:
        files: list[Path] = []
        ignore_patterns = self._ignore_patterns()
        for dirpath, dirnames, filenames in os.walk(root):
            current = Path(dirpath)
            dirnames[:] = [
                dirname
                for dirname in dirnames
                if dirname != ACORN_DIR
                and dirname != ".git"
                and not self._is_ignored_path((current / dirname).relative_to(self.root), ignore_patterns, is_dir=True)
            ]
            for filename in filenames:
                path = current / filename
                rel_path = path.relative_to(self.root)
                if not is_internal_path(rel_path) and not self._is_ignored_path(rel_path, ignore_patterns):
                    files.append(path)
        return files

    def _workspace_hashes(self) -> dict[str, str]:
        hashes: dict[str, str] = {}
        for path in self._walk_files(self.root):
            rel_path = normalize_repo_path(self.root, path)
            leaf = Leaf(path.read_bytes())
            hashes[rel_path] = leaf.hash
        return hashes

    def _workspace_content(self) -> dict[str, bytes]:
        return {
            normalize_repo_path(self.root, path): path.read_bytes()
            for path in self._walk_files(self.root)
        }

    def _resolve_hash(self, hash_prefix: str) -> str:
        if not hash_prefix:
            raise AcornError("choose an object hash to inspect.")
        matches = tuple(hash_value for hash_value in self.objects.hashes() if hash_value.startswith(hash_prefix))
        if not matches:
            raise AcornError(f"object not found: {hash_prefix}")
        if len(matches) > 1:
            raise AcornError(f"ambiguous object hash: {hash_prefix}")
        return matches[0]

    def _object_kind_counts(self) -> tuple[tuple[str, int], ...]:
        counts: dict[str, int] = {}
        for hash_value in self.objects.hashes():
            try:
                kind = self.objects.read(hash_value).kind
            except FileNotFoundError:
                continue
            counts[kind] = counts.get(kind, 0) + 1
        return tuple(sorted(counts.items()))

    def _filtered_tree_entries(self, ext: str | None) -> dict[str, str]:
        entries = self._current_tree_entries()
        if ext is None:
            return entries
        suffix = ext if ext.startswith(".") else f".{ext}"
        return {
            path: hash_value
            for path, hash_value in entries.items()
            if Path(path).suffix == suffix
        }

    def _ignore_patterns(self) -> tuple[str, ...]:
        path = self.root / ".acornignore"
        if not path.exists():
            return ()
        patterns: list[str] = []
        for line in path.read_text(encoding="utf-8").splitlines():
            pattern = line.strip()
            if not pattern or pattern.startswith("#"):
                continue
            patterns.append(pattern.replace("\\", "/"))
        return tuple(patterns)

    def _is_ignored_path(self, path: Path, patterns: tuple[str, ...], is_dir: bool = False) -> bool:
        rel_path = path.as_posix()
        name = path.name
        for pattern in patterns:
            directory_pattern = pattern.endswith("/")
            clean_pattern = pattern.rstrip("/")
            if directory_pattern:
                if is_dir and (rel_path == clean_pattern or rel_path.startswith(f"{clean_pattern}/")):
                    return True
                if rel_path.startswith(f"{clean_pattern}/"):
                    return True
                continue
            if "/" in clean_pattern:
                if fnmatch(rel_path, clean_pattern):
                    return True
            elif fnmatch(name, clean_pattern) or fnmatch(rel_path, clean_pattern):
                return True
        return False

    @staticmethod
    def _line_count(content: bytes) -> int:
        if not content:
            return 0
        return len(content.splitlines())

    def _index_overlay(self, current_tree: dict[str, str], entries: dict[str, IndexEntry]) -> dict[str, str]:
        overlay = dict(current_tree)
        for path, entry in entries.items():
            if self._is_removed_entry(entry):
                overlay.pop(path, None)
            else:
                overlay[path] = entry.hash
        return overlay

    def _removed_entry(self, path: str) -> IndexEntry:
        return IndexEntry(path=path, hash=self.REMOVED_HASH, mode="000000", size=0, mtime=0)

    def _is_removed_entry(self, entry: IndexEntry) -> bool:
        return entry.hash == self.REMOVED_HASH and entry.mode == "000000"

    def _conflicted_paths(self) -> tuple[str, ...]:
        conflicts: list[str] = []
        for path in self._walk_files(self.root):
            rel_path = normalize_repo_path(self.root, path)
            try:
                content = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            if "<<<<<<< current" in content and "======= graft" in content and ">>>>>>>" in content:
                conflicts.append(rel_path)
        return tuple(sorted(conflicts))

    def _selected_paths(self, paths: tuple[Path, ...], known_paths: set[str], require_known: bool = True) -> tuple[str, ...]:
        if not paths:
            return tuple(sorted(known_paths))

        selected: set[str] = set()
        for raw_path in paths:
            path = (Path.cwd() / raw_path).resolve() if not raw_path.is_absolute() else raw_path.resolve()
            if not path.is_relative_to(self.root):
                raise AcornError(f"path is outside the grove: {raw_path}")
            if is_internal_path(path.relative_to(self.root)):
                raise AcornError(f"path is inside Acorn internals: {raw_path}")

            rel_path = normalize_repo_path(self.root, path)
            matches = {known for known in known_paths if known == rel_path or known.startswith(f"{rel_path}/")}
            if matches:
                selected.update(matches)
            elif require_known:
                raise AcornError(f"path is not tracked or staged: {raw_path}")
            else:
                selected.add(rel_path)
        return tuple(sorted(selected))

    def _diff_entry(
        self,
        path: str,
        before_hash: str | None,
        after_hash: str | None,
        after_content: bytes | None = None,
    ) -> DiffEntry:
        if before_hash is None:
            status = "added"
            before_content = b""
        else:
            status = "modified"
            before_content = self._leaf_content(before_hash)

        if after_hash is None:
            status = "removed"
            after_content = b""
        elif after_content is None:
            after_content = self._leaf_content(after_hash)

        before_lines = before_content.decode("utf-8", errors="replace").splitlines(keepends=True)
        after_lines = after_content.decode("utf-8", errors="replace").splitlines(keepends=True)
        patch = "".join(
            unified_diff(
                before_lines,
                after_lines,
                fromfile=f"a/{path}",
                tofile=f"b/{path}",
                lineterm="",
            )
        )
        return DiffEntry(path=path, status=status, patch=patch)

    def _current_tree_entries(self) -> dict[str, str]:
        current = self.refs.current_acorn()
        return self._tree_entries_for_acorn(current)

    def _tree_entries_for_acorn(self, acorn_hash: str | None) -> dict[str, str]:
        if not acorn_hash:
            return {}
        acorn_obj = self.objects.read(acorn_hash)
        acorn = parse_acorn(acorn_obj.content)
        return self._flatten_tree(acorn.tree)

    def _acorn_parents(self, acorn_hash: str) -> tuple[str, ...]:
        stored = self.objects.read(acorn_hash)
        if stored.kind != "acorn":
            raise AcornError(f"object is not an acorn: {acorn_hash}")
        return parse_acorn(stored.content).parents

    def _ancestor_distances(self, acorn_hash: str) -> dict[str, int]:
        distances: dict[str, int] = {}
        stack: list[tuple[str, int]] = [(acorn_hash, 0)]
        while stack:
            current, distance = stack.pop()
            if current in distances and distances[current] <= distance:
                continue
            distances[current] = distance
            stack.extend((parent, distance + 1) for parent in self._acorn_parents(current))
        return distances

    def _is_ancestor(self, ancestor: str, acorn_hash: str) -> bool:
        return ancestor in self._ancestor_distances(acorn_hash)

    def _merge_base(self, left: str, right: str) -> str | None:
        left_distances = self._ancestor_distances(left)
        right_distances = self._ancestor_distances(right)
        common = set(left_distances) & set(right_distances)
        if not common:
            return None
        return min(common, key=lambda item: left_distances[item] + right_distances[item])

    def _merge_entries(
        self,
        base: dict[str, str],
        current: dict[str, str],
        source: dict[str, str],
    ) -> tuple[dict[str, str], tuple[str, ...]]:
        merged: dict[str, str] = {}
        conflicts: list[str] = []
        for path in sorted(set(base) | set(current) | set(source)):
            base_hash = base.get(path)
            current_hash = current.get(path)
            source_hash = source.get(path)
            if current_hash == source_hash:
                chosen = current_hash
            elif base_hash == current_hash:
                chosen = source_hash
            elif base_hash == source_hash:
                chosen = current_hash
            else:
                conflicts.append(path)
                chosen = current_hash
            if chosen is not None:
                merged[path] = chosen
        return merged, tuple(conflicts)

    def _ensure_clean_garden(self, action: str) -> None:
        health = self.health()
        if any((health.staged, health.modified, health.removed, health.untracked)):
            raise AcornError(f"cannot {action} with pending changes. Seed or clear the Garden first.")

    def _checkout_tree(self, target_entries: dict[str, str], previous_entries: dict[str, str]) -> None:
        for path in sorted(set(previous_entries) - set(target_entries), reverse=True):
            target = self.root / path
            if target.exists() and target.is_file():
                target.unlink()
        for path, hash_value in sorted(target_entries.items()):
            target = self.root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(self._leaf_content(hash_value))
        self._remove_empty_dirs()

    def _remove_empty_dirs(self) -> None:
        for dirpath, dirnames, filenames in os.walk(self.root, topdown=False):
            path = Path(dirpath)
            if path == self.root or is_internal_path(path.relative_to(self.root)):
                continue
            if not dirnames and not filenames:
                path.rmdir()

    def _leaf_content(self, hash_value: str) -> bytes:
        stored = self.objects.read(hash_value)
        if stored.kind != "leaf":
            raise AcornError(f"object is not a leaf: {hash_value}")
        return stored.content

    def _write_conflicts(self, paths: tuple[str, ...], current: dict[str, str], source: dict[str, str]) -> None:
        for path in paths:
            ours = self._leaf_text(current.get(path))
            theirs = self._leaf_text(source.get(path))
            conflict = f"<<<<<<< current\n{ours}======= graft\n{theirs}>>>>>>>\n"
            target = self.root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(conflict, encoding="utf-8")

    def _graft_head_path(self) -> Path:
        return self.acorn_dir / "GRAFT_HEAD"

    def _graft_message_path(self) -> Path:
        return self.acorn_dir / "GRAFT_MSG"

    def _write_graft_state(self, source_hash: str, message: str) -> None:
        self._graft_head_path().write_text(f"{source_hash}\n", encoding="utf-8")
        self._graft_message_path().write_text(f"{message}\n", encoding="utf-8")

    def _read_graft_head(self) -> str | None:
        path = self._graft_head_path()
        if not path.exists():
            return None
        value = path.read_text(encoding="utf-8").strip()
        return value or None

    def _has_graft_in_progress(self) -> bool:
        return self._read_graft_head() is not None

    def _read_graft_message(self) -> str | None:
        path = self._graft_message_path()
        if not path.exists():
            return None
        value = path.read_text(encoding="utf-8").strip()
        return value or None

    def _clear_graft_state(self) -> None:
        for path in (self._graft_head_path(), self._graft_message_path()):
            if path.exists():
                path.unlink()

    def _leaf_text(self, hash_value: str | None) -> str:
        if hash_value is None:
            return ""
        return self._leaf_content(hash_value).decode("utf-8", errors="replace")

    @staticmethod
    def _count_changed_paths(before: dict[str, str], after: dict[str, str]) -> int:
        return sum(1 for path in set(before) | set(after) if before.get(path) != after.get(path))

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

