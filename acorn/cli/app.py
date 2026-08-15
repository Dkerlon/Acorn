from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from acorn.core.repository import AcornError, Repository
from acorn.render.console import (
    render_add,
    render_delete_root,
    render_error,
    render_forest,
    render_graft,
    render_health,
    render_plant,
    render_root,
    render_roots,
    render_seed,
)

app = typer.Typer(
    name="acorn",
    help="A Git-inspired educational version control system.",
    no_args_is_help=True,
)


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
    source: Annotated[str, typer.Argument(help="Root to graft into the current Root.")],
    message: Annotated[str | None, typer.Option("--message", "-m", help="Message for the merge Acorn.")] = None,
    no_fast_forward: Annotated[bool, typer.Option("--no-ff", help="Always create a merge Acorn when the source can fast-forward the current Root.")] = False,
) -> None:
    """Merge another Root into the current Root."""
    try:
        repo = Repository.discover()
        render_graft(repo.graft(source, message=message, no_fast_forward=no_fast_forward))
    except AcornError as error:
        render_error(str(error))
        raise typer.Exit(1) from error

