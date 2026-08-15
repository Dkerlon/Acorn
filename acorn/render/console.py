from __future__ import annotations

import time

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from acorn.core.repository import AddResult, ForestEntry, GraftResult, HealthResult, RootResult, RootsResult, SeedResult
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

    if not any((result.staged, result.modified, result.removed, result.untracked)):
        console.print("[green]Garden is clean.[/]")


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


def render_forest(entries: tuple[ForestEntry, ...], branch: str) -> None:
    console.print(Panel.fit(f"Branch: {branch}", title="Forest"))
    if not entries:
        console.print("[yellow]The Forest is empty. Run 'acorn seed' to create the first Acorn.[/]")
        return

    for index, entry in enumerate(entries):
        marker = "*" if index == 0 else "o"
        head = f"  [bold green]{branch}[/]" if index == 0 else ""
        console.print(f"{marker} [bold]{short_hash(entry.hash)}[/]{head}")
        console.print(f"| {entry.message}")
        console.print(f"| {entry.author} - {_relative_time(entry.timestamp)}")
        if entry.parent:
            console.print("|")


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

