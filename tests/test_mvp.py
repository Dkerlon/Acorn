from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from acorn.core.objects import parse_acorn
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


def test_roots_create_switch_and_graft_merge(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    runner.invoke(app, ["plant"])
    (tmp_path / "base.txt").write_text("base\n", encoding="utf-8")
    runner.invoke(app, ["add", "."])
    runner.invoke(app, ["seed", "-m", "Base"])

    create_feature = runner.invoke(app, ["roots", "feature", "--switch"])
    (tmp_path / "feature.txt").write_text("feature\n", encoding="utf-8")
    runner.invoke(app, ["add", "."])
    runner.invoke(app, ["seed", "-m", "Feature work"])
    switch_main = runner.invoke(app, ["roots", "main", "--switch"])
    (tmp_path / "main.txt").write_text("main\n", encoding="utf-8")
    runner.invoke(app, ["add", "."])
    runner.invoke(app, ["seed", "-m", "Main work"])

    roots_result = runner.invoke(app, ["roots"])
    graft_result = runner.invoke(app, ["graft", "feature"])
    forest_complete_result = runner.invoke(app, ["forest", "--complete"])

    assert create_feature.exit_code == 0
    assert "feature" in create_feature.output
    assert switch_main.exit_code == 0
    assert "main" in switch_main.output
    assert roots_result.exit_code == 0
    assert "* main" in roots_result.output
    assert "feature" in roots_result.output
    assert graft_result.exit_code == 0
    assert "merge" in graft_result.output
    assert forest_complete_result.exit_code == 0
    assert "All roots" in forest_complete_result.output
    assert "Root lanes" in forest_complete_result.output
    assert "Grafts and joins" in forest_complete_result.output
    assert "Feature work" in forest_complete_result.output
    assert "main" in forest_complete_result.output
    assert "feature" in forest_complete_result.output
    assert (tmp_path / "main.txt").read_text(encoding="utf-8") == "main\n"
    assert (tmp_path / "feature.txt").read_text(encoding="utf-8") == "feature\n"

    repo = Repository.discover(tmp_path)
    merge_hash = repo.refs.current_acorn()
    assert merge_hash is not None
    merge_acorn = parse_acorn(repo.objects.read(merge_hash).content)
    assert len(merge_acorn.parents) == 2


def test_forest_can_show_selected_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    runner.invoke(app, ["plant"])
    (tmp_path / "base.txt").write_text("base\n", encoding="utf-8")
    runner.invoke(app, ["add", "."])
    runner.invoke(app, ["seed", "-m", "Base"])
    runner.invoke(app, ["roots", "feature", "--switch"])
    (tmp_path / "feature.txt").write_text("feature\n", encoding="utf-8")
    runner.invoke(app, ["add", "."])
    runner.invoke(app, ["seed", "-m", "Feature work"])
    runner.invoke(app, ["roots", "main", "--switch"])

    by_argument = runner.invoke(app, ["forest", "feature"])
    help_result = runner.invoke(app, ["forest", "--help"])

    assert by_argument.exit_code == 0
    assert "Root: feature" in by_argument.output
    assert "Feature work" in by_argument.output
    assert help_result.exit_code == 0
    assert "--branch" not in help_result.output


def test_graft_no_ff_creates_merge_acorn_for_fast_forward(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    runner.invoke(app, ["plant"])
    (tmp_path / "base.txt").write_text("base\n", encoding="utf-8")
    runner.invoke(app, ["add", "."])
    runner.invoke(app, ["seed", "-m", "Base"])
    runner.invoke(app, ["roots", "feature", "--switch"])
    (tmp_path / "feature.txt").write_text("feature\n", encoding="utf-8")
    runner.invoke(app, ["add", "."])
    runner.invoke(app, ["seed", "-m", "Feature work"])
    runner.invoke(app, ["roots", "main", "--switch"])

    graft_result = runner.invoke(app, ["graft", "feature", "--no-ff"])
    forest_complete_result = runner.invoke(app, ["forest", "--complete"])

    assert graft_result.exit_code == 0
    assert "merge" in graft_result.output
    assert forest_complete_result.exit_code == 0
    assert "M " in forest_complete_result.output

    repo = Repository.discover(tmp_path)
    merge_hash = repo.refs.current_acorn()
    assert merge_hash is not None
    merge_acorn = parse_acorn(repo.objects.read(merge_hash).content)
    assert len(merge_acorn.parents) == 2


def test_roots_delete_requires_merge_or_force(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    runner.invoke(app, ["plant"])
    (tmp_path / "base.txt").write_text("base\n", encoding="utf-8")
    runner.invoke(app, ["add", "."])
    runner.invoke(app, ["seed", "-m", "Base"])
    runner.invoke(app, ["roots", "feature", "--switch"])
    (tmp_path / "feature.txt").write_text("feature\n", encoding="utf-8")
    runner.invoke(app, ["add", "."])
    runner.invoke(app, ["seed", "-m", "Feature work"])
    runner.invoke(app, ["roots", "main", "--switch"])

    safe_delete = runner.invoke(app, ["roots", "feature", "--delete"])
    forced_delete = runner.invoke(app, ["roots", "feature", "--delete", "-F"])
    roots_result = runner.invoke(app, ["roots"])

    assert safe_delete.exit_code == 1
    assert "not merged" in safe_delete.output
    assert forced_delete.exit_code == 0
    assert "Deleted root" in forced_delete.output
    assert roots_result.exit_code == 0
    assert "feature" not in roots_result.output


def test_roots_delete_merged_root_without_force(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    runner.invoke(app, ["plant"])
    (tmp_path / "base.txt").write_text("base\n", encoding="utf-8")
    runner.invoke(app, ["add", "."])
    runner.invoke(app, ["seed", "-m", "Base"])
    runner.invoke(app, ["roots", "feature", "--switch"])
    (tmp_path / "feature.txt").write_text("feature\n", encoding="utf-8")
    runner.invoke(app, ["add", "."])
    runner.invoke(app, ["seed", "-m", "Feature work"])
    runner.invoke(app, ["roots", "main", "--switch"])
    runner.invoke(app, ["graft", "feature"])

    delete_result = runner.invoke(app, ["roots", "feature", "--delete"])

    assert delete_result.exit_code == 0
    assert "Deleted root" in delete_result.output
    assert not (tmp_path / ".acorn" / "refs" / "branches" / "feature").exists()

