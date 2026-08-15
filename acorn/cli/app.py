from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from acorn.core.repository import AcornError, Repository
from acorn.render.console import (
    render_add,
    render_count,
    render_delete_root,
    render_diff,
    render_error,
    render_forest,
    render_graft,
    render_health,
    render_inspect,
    render_plant,
    render_root,
    render_roots,
    render_restore,
    render_rm,
    render_seed,
)

app = typer.Typer(
    name="acorn",
    help="A Git-inspired educational version control system.",
    no_args_is_help=True,
)
count_app = typer.Typer(help="Count tracked Grove statistics.", no_args_is_help=True)
app.add_typer(count_app, name="count")


@app.command()
def plant() -> None:
    """Plant a new Grove in the current directory."""
    try:
        repo = Repository.plant()
        render_plant(str(repo.acorn_dir), repo.refs.current_branch())
    except AcornError as error:
        render_error(str(error))
        raise typer.Exit(1) from error


@app.command()
def add(paths: Annotated[list[Path], typer.Argument(help="Files or directories to add to the Nursery.")]) -> None:
    """Add files to the Nursery."""
    try:
        repo = Repository.discover()
        result = repo.add(tuple(paths))
        render_add(result)
    except AcornError as error:
        render_error(str(error))
        raise typer.Exit(1) from error


@app.command()
def health() -> None:
    """Show the health of the current Grove."""
    try:
        repo = Repository.discover()
        render_health(repo.health())
    except AcornError as error:
        render_error(str(error))
        raise typer.Exit(1) from error


@app.command()
def status() -> None:
    """Alias for health."""
    health()


@app.command()
def diff(
    paths: Annotated[list[Path] | None, typer.Argument(help="Files or directories to compare.")] = None,
    staged: Annotated[bool, typer.Option("--staged", help="Compare the Nursery with the last Acorn.")] = False,
) -> None:
    """Show Garden or Nursery changes."""
    try:
        repo = Repository.discover()
        render_diff(repo.diff(tuple(paths or ()), staged=staged))
    except AcornError as error:
        render_error(str(error))
        raise typer.Exit(1) from error


@app.command()
def restore(
    paths: Annotated[list[Path], typer.Argument(help="Files or directories to restore.")],
    staged: Annotated[bool, typer.Option("--staged", help="Remove paths from the Nursery instead of changing files.")] = False,
) -> None:
    """Restore files in the Garden or remove paths from the Nursery."""
    try:
        repo = Repository.discover()
        render_restore(repo.restore(tuple(paths), staged=staged))
    except AcornError as error:
        render_error(str(error))
        raise typer.Exit(1) from error


@app.command()
def rm(paths: Annotated[list[Path], typer.Argument(help="Tracked files or directories to remove.")]) -> None:
    """Remove tracked files from the Garden and stage the removal."""
    try:
        repo = Repository.discover()
        render_rm(repo.rm(tuple(paths)))
    except AcornError as error:
        render_error(str(error))
        raise typer.Exit(1) from error


@app.command()
def inspect(
    hash_value: Annotated[str, typer.Argument(help="Object hash or unique hash prefix to inspect.")],
    raw: Annotated[bool, typer.Option("--raw", help="Show raw object content.")] = False,
    stat: Annotated[bool, typer.Option("--stat", help="Show only object metadata.")] = False,
) -> None:
    """Inspect an internal Acorn object."""
    try:
        if raw and stat:
            raise AcornError("choose either --raw or --stat, not both.")
        repo = Repository.discover()
        render_inspect(repo.inspect(hash_value), raw=raw, stat=stat)
    except AcornError as error:
        render_error(str(error))
        raise typer.Exit(1) from error


def _render_count(target: str, ext: str | None = None, by_file: bool = False) -> None:
    try:
        repo = Repository.discover()
        render_count(repo.count(target, ext=ext, by_file=by_file))
    except AcornError as error:
        render_error(str(error))
        raise typer.Exit(1) from error


@count_app.command()
def lines(
    ext: Annotated[str | None, typer.Option("--ext", help="Only count files with this extension.")] = None,
    by_file: Annotated[bool, typer.Option("--by-file", help="Show a line count for each file.")] = False,
) -> None:
    """Count lines in tracked files at the current Acorn."""
    _render_count("lines", ext=ext, by_file=by_file)


@count_app.command()
def files(ext: Annotated[str | None, typer.Option("--ext", help="Only count files with this extension.")] = None) -> None:
    """Count tracked files at the current Acorn."""
    _render_count("files", ext=ext)


@count_app.command()
def objects() -> None:
    """Count internal objects by kind."""
    _render_count("objects")


@count_app.command()
def acorns() -> None:
    """Count internal Acorn commit objects."""
    _render_count("acorns")


@count_app.command()
def roots() -> None:
    """Count Roots in the Grove."""
    _render_count("roots")


@count_app.command()
def nursery() -> None:
    """Count files currently in the Nursery."""
    _render_count("nursery")


@app.command()
def seed(
    message: Annotated[str, typer.Option("--message", "-m", help="Message for the new Acorn.")],
    verbose: Annotated[bool, typer.Option("--verbose", help="Show internal object creation steps.")] = False,
) -> None:
    """Create a new Acorn from the Nursery."""
    try:
        repo = Repository.discover()
        result = repo.seed(message)
        render_seed(result, verbose=verbose)
    except AcornError as error:
        render_error(str(error))
        raise typer.Exit(1) from error


@app.command()
def forest(
    root_name: Annotated[str | None, typer.Argument(help="Root to show. Defaults to the current Root.")] = None,
    limit: Annotated[int | None, typer.Option("--limit", "-n", help="Maximum number of Acorns to show.")] = None,
    complete: Annotated[bool, typer.Option("--complete", "-c", help="Show a didactic graph with every Root in the Grove.")] = False,
) -> None:
    """Show the Acorn history."""
    try:
        repo = Repository.discover()
        render_forest(
            repo.forest(limit=limit, complete=complete, include_merges=complete, root=root_name),
            root_name or repo.refs.current_branch(),
            complete=complete,
        )
    except AcornError as error:
        render_error(str(error))
        raise typer.Exit(1) from error


@app.command()
def roots(
    name: Annotated[str | None, typer.Argument(help="Root name to create or switch to.")] = None,
    switch: Annotated[bool, typer.Option("--switch", "-s", help="Switch to the root after creating it, or switch if it already exists.")] = False,
    delete: Annotated[bool, typer.Option("--delete", "-d", help="Delete an existing Root.")] = False,
    force: Annotated[bool, typer.Option("--force", "-F", help="Force deleting a Root that has not been grafted.")] = False,
) -> None:
    """List, create or switch Roots."""
    try:
        repo = Repository.discover()
        if name is None:
            if delete:
                raise AcornError("choose a root to delete.")
            render_roots(repo.roots())
        elif delete:
            render_delete_root(repo.delete_root(name, force=force))
        else:
            render_root(repo.create_root(name, switch=switch))
    except AcornError as error:
        render_error(str(error))
        raise typer.Exit(1) from error


@app.command()
def graft(
    source: Annotated[str | None, typer.Argument(help="Root to graft into the current Root.")] = None,
    message: Annotated[str | None, typer.Option("--message", "-m", help="Message for the merge Acorn.")] = None,
    no_fast_forward: Annotated[bool, typer.Option("--no-ff", help="Always create a merge Acorn when the source can fast-forward the current Root.")] = False,
    continue_graft: Annotated[bool, typer.Option("--continue", help="Continue a graft after resolving conflicts.")] = False,
    abort: Annotated[bool, typer.Option("--abort", help="Abort a graft in progress and restore the current Root.")] = False,
) -> None:
    """Merge another Root into the current Root."""
    try:
        repo = Repository.discover()
        if continue_graft and abort:
            raise AcornError("choose either --continue or --abort, not both.")
        if abort:
            if source is not None:
                raise AcornError("do not pass a root when aborting a graft.")
            render_restore(repo.abort_graft())
            return
        if continue_graft:
            if source is not None:
                raise AcornError("do not pass a root when continuing a graft.")
            render_graft(repo.continue_graft(message=message))
            return
        if source is None:
            raise AcornError("choose a root to graft.")
        render_graft(repo.graft(source, message=message, no_fast_forward=no_fast_forward))
    except AcornError as error:
        render_error(str(error))
        raise typer.Exit(1) from error

