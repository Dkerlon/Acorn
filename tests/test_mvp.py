from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from acorn.cli.app import app
from acorn.core.repository import Repository


runner = CliRunner()


def test_plant_creates_grove_structure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)

    result = runner.invoke(app, ["plant"])

    assert result.exit_code == 0
    assert (tmp_path / ".acorn" / "HEAD").read_text(encoding="utf-8") == "ref: refs/branches/main\n"
    assert (tmp_path / ".acorn" / "index").exists()
    assert (tmp_path / ".acorn" / "objects").is_dir()
    assert (tmp_path / ".acorn" / "refs" / "branches" / "main").exists()


def test_add_health_seed_and_forest_flow(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    runner.invoke(app, ["plant"])
    (tmp_path / "hello.txt").write_text("hello\n", encoding="utf-8")

    add_result = runner.invoke(app, ["add", "hello.txt"])
    health_result = runner.invoke(app, ["health"])
    seed_result = runner.invoke(app, ["seed", "-m", "First acorn"])
    forest_result = runner.invoke(app, ["forest"])

    assert add_result.exit_code == 0
    assert "hello.txt" in add_result.output
    assert health_result.exit_code == 0
    assert "Changes ready to seed" in health_result.output
    assert "hello.txt" in health_result.output
    assert seed_result.exit_code == 0
    assert "First acorn" in seed_result.output
    assert forest_result.exit_code == 0
    assert "First acorn" in forest_result.output

    repo = Repository.discover(tmp_path)
    assert repo.refs.current_acorn() is not None
    assert repo.index.load() == {}


def test_add_dot_ignores_internal_directories(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    runner.invoke(app, ["plant"])
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "main.py").write_text("print('hello')\n", encoding="utf-8")

    result = runner.invoke(app, ["add", "."])

    assert result.exit_code == 0
    repo = Repository.discover(tmp_path)
    entries = repo.index.load()
    assert list(entries) == ["src/main.py"]

