from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from acorn.core.repository import AcornError, Repository
from acorn.render.console import (
    render_add,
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
def forest(limit: Annotated[int | None, typer.Option("--limit", "-n", help="Maximum number of Acorns to show.")] = None) -> None:
    """Show the Acorn history."""
    try:
        repo = Repository.discover()
        render_forest(repo.forest(limit=limit), repo.refs.current_branch())
    except AcornError as error:
        render_error(str(error))
        raise typer.Exit(1) from error


@app.command()
def roots(
    name: Annotated[str | None, typer.Argument(help="Root name to create or switch to.")] = None,
    switch: Annotated[bool, typer.Option("--switch", "-s", help="Switch to the root after creating it, or switch if it already exists.")] = False,
) -> None:
    """List, create or switch Roots."""
    try:
        repo = Repository.discover()
        if name is None:
            render_roots(repo.roots())
        else:
            render_root(repo.create_root(name, switch=switch))
    except AcornError as error:
        render_error(str(error))
        raise typer.Exit(1) from error


@app.command()
def graft(
    source: Annotated[str, typer.Argument(help="Root to graft into the current Root.")],
    message: Annotated[str | None, typer.Option("--message", "-m", help="Message for the merge Acorn.")] = None,
) -> None:
    """Merge another Root into the current Root."""
    try:
        repo = Repository.discover()
        render_graft(repo.graft(source, message=message))
    except AcornError as error:
        render_error(str(error))
        raise typer.Exit(1) from error

