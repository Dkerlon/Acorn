from __future__ import annotations

import time

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from acorn.core.repository import AddResult, CountResult, DeleteRootResult, ForestEntry, GraftResult, HealthResult, InspectResult, RmResult, RootResult, RootsResult, SeedResult
from acorn.core.repository import DiffResult, RestoreResult
from acorn.utils.hash import short_hash

console = Console()


def render_error(message: str) -> None:
    console.print(f"[bold red]error:[/] {message}")


def render_plant(path: str, branch: str) -> None:
    table = Table.grid(padding=(0, 2))
    table.add_row("Grove", path)
    table.add_row("Branch", branch)
    table.add_row("Status", "healthy")
    console.print(Panel(table, title="Acorn", subtitle="Great software starts from a tiny seed."))


def render_add(result: AddResult) -> None:
    if not result.files:
        console.print("[yellow]No files added to the Nursery.[/]")
        return
    console.print("[bold green]Added to Nursery[/]")
    for path in result.files:
        console.print(f"  [green]+[/] {path}")


def render_health(result: HealthResult) -> None:
    table = Table.grid(padding=(0, 2))
    table.add_row("Branch", result.branch)
    table.add_row("Last acorn", short_hash(result.last_acorn) if result.last_acorn else "none")
    table.add_row("Nursery", f"{len(result.staged)} files")
    console.print(Panel(table, title="Grove Health"))

    _render_section("Changes ready to seed", "+", "green", result.staged)
    _render_section("Changes in the garden", "~", "yellow", result.modified)
    _render_section("Removed from the garden", "-", "red", result.removed)
    _render_section("Untracked", "?", "cyan", result.untracked)
    _render_section("Graft conflicts", "!", "red", result.conflicts)

    if not any((result.staged, result.modified, result.removed, result.untracked, result.conflicts)):
        console.print("[green]Garden is clean.[/]")


def render_diff(result: DiffResult) -> None:
    if not result.entries:
        scope = "Nursery" if result.staged else "Garden"
        console.print(f"[green]{scope} has no changes to show.[/]")
        return

    title = "Nursery Diff" if result.staged else "Garden Diff"
    console.print(Panel.fit(f"{len(result.entries)} changed files", title=title))
    for entry in result.entries:
        console.print(f"\n[bold]{entry.path}[/] [dim]({entry.status})[/]")
        console.print(entry.patch.rstrip("\n"))


def render_restore(result: RestoreResult) -> None:
    if result.unstaged:
        console.print("[bold green]Removed from Nursery[/]")
        for path in result.unstaged:
            console.print(f"  [green]-[/] {path}")
        return
    if result.restored:
        console.print("[bold green]Restored in Garden[/]")
        for path in result.restored:
            console.print(f"  [green]~[/] {path}")
        return
    console.print("[yellow]Nothing restored.[/]")


def render_rm(result: RmResult) -> None:
    if not result.removed:
        console.print("[yellow]No files removed.[/]")
        return
    console.print("[bold green]Removed and staged[/]")
    for path in result.removed:
        console.print(f"  [red]-[/] {path}")


def render_inspect(result: InspectResult, raw: bool = False, stat: bool = False) -> None:
    if raw:
        console.print(result.content.decode("utf-8", errors="replace"), markup=False)
        return

    table = Table.grid(padding=(0, 2))
    table.add_row("Kind", result.kind)
    table.add_row("Hash", result.hash)
    table.add_row("Size", f"{result.size} bytes")
    console.print(Panel(table, title="Object"))

    if stat:
        return

    if result.kind == "leaf":
        console.print(result.content.decode("utf-8", errors="replace"), markup=False)
        return

    if result.kind == "tree":
        tree_table = Table("Mode", "Kind", "Hash", "Name")
        for entry in result.tree_entries:
            tree_table.add_row(entry.mode, entry.kind, short_hash(entry.hash), entry.name)
        console.print(tree_table)
        return

    if result.kind == "acorn" and result.acorn is not None:
        acorn = result.acorn
        acorn_table = Table.grid(padding=(0, 2))
        acorn_table.add_row("Tree", short_hash(acorn.tree))
        acorn_table.add_row("Parents", ", ".join(short_hash(parent) for parent in acorn.parents) or "none")
        acorn_table.add_row("Author", acorn.author)
        acorn_table.add_row("Timestamp", str(acorn.timestamp))
        acorn_table.add_row("Message", acorn.message)
        console.print(acorn_table)


def render_count(result: CountResult) -> None:
    table = Table.grid(padding=(0, 2))
    table.add_row(result.label, str(result.value))
    for label, value in result.details:
        table.add_row(label, str(value))
    console.print(Panel(table, title="Count"))


def render_seed(result: SeedResult, verbose: bool = False) -> None:
    table = Table.grid(padding=(0, 2))
    table.add_row("Acorn", short_hash(result.acorn_hash), result.message)
    table.add_row("Files", str(result.files_changed))
    table.add_row("Tree", short_hash(result.tree_hash))
    table.add_row("Parent", short_hash(result.parent_hash) if result.parent_hash else "none")
    table.add_row("Branch", result.branch)
    console.print(Panel(table, title="New acorn planted"))

    if verbose:
        console.print("[bold]Internal steps[/]")
        for kind, path, hash_value in result.verbose_events:
            console.print(f"  [{kind}] {path}")
            console.print(f"       SHA-256 {hash_value}")


def render_forest(entries: tuple[ForestEntry, ...], branch: str, complete: bool = False) -> None:
    scope = "All roots" if complete else f"Root: {branch}"
    console.print(Panel.fit(scope, title="Forest"))
    if not entries:
        console.print("[yellow]The Forest is empty. Run 'acorn seed' to create the first Acorn.[/]")
        return

    if complete:
        _render_forest_graph(entries, branch, complete=complete)
        return

    for index, entry in enumerate(entries):
        marker = "*" if index == 0 else "o"
        head = f"  [bold green]{branch}[/]" if index == 0 else ""
        console.print(f"{marker} [bold]{short_hash(entry.hash)}[/]{head}")
        console.print(f"| {entry.message}")
        console.print(f"| {entry.author} - {_relative_time(entry.timestamp)}")
        if entry.parent:
            console.print("|")


def _render_forest_graph(entries: tuple[ForestEntry, ...], branch: str, complete: bool) -> None:
    entry_by_hash = {entry.hash: entry for entry in entries}
    root_names = _forest_root_names(entries, branch)
    paths = {
        root: _forest_root_path(root, entry_by_hash)
        for root in root_names
    }
    columns = _forest_columns(paths, entry_by_hash)

    if not columns:
        console.print("[yellow]No acorns found for this Forest view.[/]")
        return

    console.print("[bold]Root lanes[/]")
    _render_forest_lanes(root_names, paths, columns, entry_by_hash)
    _render_forest_grafts(root_names, paths, columns, entry_by_hash)
    _render_forest_legend(columns, entry_by_hash)


def _forest_root_names(entries: tuple[ForestEntry, ...], branch: str) -> tuple[str, ...]:
    names = sorted({root for entry in entries for root in entry.roots})
    if branch in names:
        return (branch, *tuple(name for name in names if name != branch))
    return (branch, *tuple(names))


def _forest_root_path(root: str, entry_by_hash: dict[str, ForestEntry]) -> tuple[str, ...]:
    head = next((entry for entry in entry_by_hash.values() if root in entry.roots), None)
    if head is None:
        return ()

    path: list[str] = []
    current: str | None = head.hash
    while current and current in entry_by_hash and current not in path:
        path.append(current)
        current = entry_by_hash[current].parent
    return tuple(reversed(path))


def _forest_columns(paths: dict[str, tuple[str, ...]], entry_by_hash: dict[str, ForestEntry]) -> tuple[str, ...]:
    ordered: list[str] = []
    seen: set[str] = set()

    def visit(hash_value: str) -> None:
        if hash_value in seen or hash_value not in entry_by_hash:
            return
        seen.add(hash_value)
        for parent in entry_by_hash[hash_value].parents:
            visit(parent)
        ordered.append(hash_value)

    for path in paths.values():
        if path:
            visit(path[-1])
    return tuple(ordered)


def _render_forest_lanes(
    root_names: tuple[str, ...],
    paths: dict[str, tuple[str, ...]],
    columns: tuple[str, ...],
    entry_by_hash: dict[str, ForestEntry],
) -> None:
    label_width = max(8, *(len(root) for root in root_names))
    cell_width = 10
    connector_width = 3
    header_cells = [str(index + 1).center(cell_width) for index in range(len(columns))]
    console.print(f"{'Root'.ljust(label_width)}  {'   '.join(header_cells)}")

    for root in root_names:
        path = paths[root]
        path_positions = {hash_value: columns.index(hash_value) for hash_value in path if hash_value in columns}
        cells: list[str] = []
        for index, hash_value in enumerate(columns):
            if hash_value not in path_positions:
                cells.append(" " * cell_width)
                continue
            entry = entry_by_hash[hash_value]
            marker = "M" if len(entry.parents) > 1 else "o"
            head = "*" if root in entry.roots else " "
            cells.append(f"{marker} {short_hash(hash_value)}{head}".center(cell_width))

        row = root.ljust(label_width) + "  "
        for index, cell in enumerate(cells):
            row += cell
            if index < len(cells) - 1:
                row += "---" if _forest_path_crosses_gap(path_positions, index) else " " * connector_width
        console.print(row)


def _forest_path_crosses_gap(path_positions: dict[str, int], gap_index: int) -> bool:
    positions = sorted(path_positions.values())
    return any(left <= gap_index < right for left, right in zip(positions, positions[1:]))


def _render_forest_grafts(
    root_names: tuple[str, ...],
    paths: dict[str, tuple[str, ...]],
    columns: tuple[str, ...],
    entry_by_hash: dict[str, ForestEntry],
) -> None:
    notes: list[str] = []
    for hash_value in columns:
        entry = entry_by_hash[hash_value]
        if len(entry.parents) > 1:
            target_roots = _roots_containing(paths, hash_value)
            parent_roots = [
                ", ".join(_roots_containing(paths, parent)) or "unknown"
                for parent in entry.parents
            ]
            notes.append(
                f"  M {short_hash(hash_value)} joins {', '.join(target_roots) or 'current root'} from parents {', '.join(parent_roots)}"
            )

    for root in root_names:
        path = paths[root]
        for parent, child in zip(path, path[1:]):
            parent_heads = tuple(root_name for root_name in entry_by_hash[parent].roots if root_name != root)
            if parent_heads and len(entry_by_hash[child].parents) == 1:
                notes.append(
                    f"  {root} continues from {', '.join(parent_heads)} at {short_hash(parent)} -> {short_hash(child)}"
                )

    if not notes:
        return

    console.print("\n[bold]Grafts and joins[/]")
    for note in notes:
        console.print(note)


def _roots_containing(paths: dict[str, tuple[str, ...]], hash_value: str) -> tuple[str, ...]:
    return tuple(root for root, path in paths.items() if hash_value in path)


def _render_forest_legend(columns: tuple[str, ...], entry_by_hash: dict[str, ForestEntry]) -> None:
    console.print("\n[bold]Acorns[/]")
    for index, hash_value in enumerate(columns, start=1):
        entry = entry_by_hash[hash_value]
        labels = f" [{', '.join(entry.roots)}]" if entry.roots else ""
        marker = " merge" if len(entry.parents) > 1 else ""
        console.print(f"  {index}. {short_hash(hash_value)}{labels}{marker} - {entry.message}")


def render_roots(result: RootsResult) -> None:
    table = Table("Root", "Acorn")
    for root in result.roots:
        name = f"* {root.name}" if root.current else f"  {root.name}"
        table.add_row(name, short_hash(root.acorn_hash) if root.acorn_hash else "none")
    console.print(Panel(table, title="Roots"))


def render_root(result: RootResult) -> None:
    action = "Created and switched to root" if result.created and result.current else "Created root" if result.created else "Switched root"
    table = Table.grid(padding=(0, 2))
    table.add_row("Root", result.name)
    table.add_row("Acorn", short_hash(result.acorn_hash) if result.acorn_hash else "none")
    table.add_row("Current", "yes" if result.current else "no")
    console.print(Panel(table, title=action))


def render_delete_root(result: DeleteRootResult) -> None:
    table = Table.grid(padding=(0, 2))
    table.add_row("Root", result.name)
    table.add_row("Acorn", short_hash(result.acorn_hash) if result.acorn_hash else "none")
    table.add_row("Forced", "yes" if result.forced else "no")
    console.print(Panel(table, title="Deleted root"))


def render_graft(result: GraftResult) -> None:
    titles = {
        "fast-forward": "Graft fast-forwarded",
        "up-to-date": "Grove already up to date",
        "merge": "Roots grafted",
    }
    table = Table.grid(padding=(0, 2))
    table.add_row("Target", result.target)
    table.add_row("Source", result.source, short_hash(result.source_hash))
    table.add_row("Acorn", short_hash(result.acorn_hash))
    table.add_row("Mode", result.mode)
    table.add_row("Files", str(result.files_changed))
    console.print(Panel(table, title=titles.get(result.mode, "Graft")))


def _render_section(title: str, marker: str, color: str, paths: tuple[str, ...]) -> None:
    if not paths:
        return
    console.print(f"\n[bold]{title}[/]")
    for path in paths:
        console.print(f"  [{color}]{marker}[/] {path}")


def _relative_time(timestamp: int) -> str:
    delta = max(0, int(time.time()) - timestamp)
    if delta < 60:
        return "just now"
    if delta < 3600:
        return f"{delta // 60} min ago"
    if delta < 86400:
        return f"{delta // 3600} hours ago"
    return f"{delta // 86400} days ago"

