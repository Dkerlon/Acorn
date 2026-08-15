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


def test_status_is_alias_for_health(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    runner.invoke(app, ["plant"])
    (tmp_path / "hello.txt").write_text("hello\n", encoding="utf-8")

    result = runner.invoke(app, ["status"])

    assert result.exit_code == 0
    assert "Grove Health" in result.output
    assert "hello.txt" in result.output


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


def test_acornignore_skips_matching_files_for_add_and_health(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    runner.invoke(app, ["plant"])
    (tmp_path / ".acornignore").write_text("*.log\nbuild/\n", encoding="utf-8")
    (tmp_path / "keep.txt").write_text("keep\n", encoding="utf-8")
    (tmp_path / "debug.log").write_text("debug\n", encoding="utf-8")
    (tmp_path / "build").mkdir()
    (tmp_path / "build" / "artifact.txt").write_text("artifact\n", encoding="utf-8")

    add_dot = runner.invoke(app, ["add", "."])
    add_ignored = runner.invoke(app, ["add", "debug.log"])
    health_result = runner.invoke(app, ["health"])

    assert add_dot.exit_code == 0
    assert "keep.txt" in add_dot.output
    assert ".acornignore" in add_dot.output
    assert "debug.log" not in add_dot.output
    assert "artifact.txt" not in add_dot.output
    assert add_ignored.exit_code == 0
    assert "No files added" in add_ignored.output
    assert health_result.exit_code == 0
    assert "debug.log" not in health_result.output
    assert "artifact.txt" not in health_result.output


def test_diff_shows_garden_changes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    runner.invoke(app, ["plant"])
    (tmp_path / "hello.txt").write_text("hello\n", encoding="utf-8")
    runner.invoke(app, ["add", "hello.txt"])
    runner.invoke(app, ["seed", "-m", "First acorn"])
    (tmp_path / "hello.txt").write_text("hello\nworld\n", encoding="utf-8")

    result = runner.invoke(app, ["diff"])

    assert result.exit_code == 0
    assert "Garden Diff" in result.output
    assert "hello.txt" in result.output
    assert "+world" in result.output


def test_diff_staged_shows_nursery_changes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    runner.invoke(app, ["plant"])
    (tmp_path / "hello.txt").write_text("hello\n", encoding="utf-8")
    runner.invoke(app, ["add", "hello.txt"])
    runner.invoke(app, ["seed", "-m", "First acorn"])
    (tmp_path / "hello.txt").write_text("hello\nworld\n", encoding="utf-8")
    runner.invoke(app, ["add", "hello.txt"])

    garden_result = runner.invoke(app, ["diff"])
    staged_result = runner.invoke(app, ["diff", "--staged"])

    assert garden_result.exit_code == 0
    assert "Garden has no changes to show" in garden_result.output
    assert staged_result.exit_code == 0
    assert "Nursery Diff" in staged_result.output
    assert "+world" in staged_result.output


def test_restore_reverts_garden_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    runner.invoke(app, ["plant"])
    (tmp_path / "hello.txt").write_text("hello\n", encoding="utf-8")
    runner.invoke(app, ["add", "hello.txt"])
    runner.invoke(app, ["seed", "-m", "First acorn"])
    (tmp_path / "hello.txt").write_text("changed\n", encoding="utf-8")

    result = runner.invoke(app, ["restore", "hello.txt"])

    assert result.exit_code == 0
    assert "Restored in Garden" in result.output
    assert (tmp_path / "hello.txt").read_text(encoding="utf-8") == "hello\n"


def test_restore_staged_removes_file_from_nursery(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    runner.invoke(app, ["plant"])
    (tmp_path / "hello.txt").write_text("hello\n", encoding="utf-8")
    runner.invoke(app, ["add", "hello.txt"])

    result = runner.invoke(app, ["restore", "--staged", "hello.txt"])

    assert result.exit_code == 0
    assert "Removed from Nursery" in result.output
    repo = Repository.discover(tmp_path)
    assert repo.index.load() == {}


def test_rm_stages_tracked_file_removal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    runner.invoke(app, ["plant"])
    (tmp_path / "hello.txt").write_text("hello\n", encoding="utf-8")
    runner.invoke(app, ["add", "hello.txt"])
    runner.invoke(app, ["seed", "-m", "First acorn"])

    rm_result = runner.invoke(app, ["rm", "hello.txt"])
    health_result = runner.invoke(app, ["health"])
    diff_result = runner.invoke(app, ["diff", "--staged"])
    seed_result = runner.invoke(app, ["seed", "-m", "Remove hello"])

    assert rm_result.exit_code == 0
    assert "Removed and staged" in rm_result.output
    assert not (tmp_path / "hello.txt").exists()
    assert health_result.exit_code == 0
    assert "Changes ready to seed" in health_result.output
    assert "hello.txt" in health_result.output
    assert diff_result.exit_code == 0
    assert "removed" in diff_result.output
    assert "-hello" in diff_result.output
    assert seed_result.exit_code == 0

    repo = Repository.discover(tmp_path)
    assert "hello.txt" not in repo._current_tree_entries()


def test_inspect_shows_acorn_tree_and_leaf_objects(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    runner.invoke(app, ["plant"])
    (tmp_path / "hello.txt").write_text("hello\nworld\n", encoding="utf-8")
    runner.invoke(app, ["add", "hello.txt"])
    runner.invoke(app, ["seed", "-m", "First acorn"])

    repo = Repository.discover(tmp_path)
    acorn_hash = repo.refs.current_acorn()
    assert acorn_hash is not None
    acorn = parse_acorn(repo.objects.read(acorn_hash).content)
    tree_hash = acorn.tree
    leaf_hash = repo._current_tree_entries()["hello.txt"]

    acorn_result = runner.invoke(app, ["inspect", acorn_hash[:8]])
    tree_result = runner.invoke(app, ["inspect", tree_hash, "--stat"])
    leaf_result = runner.invoke(app, ["inspect", leaf_hash, "--raw"])

    assert acorn_result.exit_code == 0
    assert "Object" in acorn_result.output
    assert "Kind" in acorn_result.output
    assert "acorn" in acorn_result.output
    assert "First acorn" in acorn_result.output
    assert tree_result.exit_code == 0
    assert "tree" in tree_result.output
    assert "hello.txt" not in tree_result.output
    assert leaf_result.exit_code == 0
    assert "hello\nworld\n" in leaf_result.output


def test_count_commands_report_tracked_grove_stats(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    runner.invoke(app, ["plant"])
    (tmp_path / "hello.txt").write_text("hello\nworld\n", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("one\n", encoding="utf-8")
    runner.invoke(app, ["add", "."])
    nursery_result = runner.invoke(app, ["count", "nursery"])
    runner.invoke(app, ["seed", "-m", "First acorn"])
    runner.invoke(app, ["roots", "feature"])

    lines_result = runner.invoke(app, ["count", "lines"])
    files_result = runner.invoke(app, ["count", "files"])
    objects_result = runner.invoke(app, ["count", "objects"])
    acorns_result = runner.invoke(app, ["count", "acorns"])
    roots_result = runner.invoke(app, ["count", "roots"])

    assert nursery_result.exit_code == 0
    assert "Nursery files" in nursery_result.output
    assert "2" in nursery_result.output
    assert lines_result.exit_code == 0
    assert "Lines" in lines_result.output
    assert "3" in lines_result.output
    assert files_result.exit_code == 0
    assert "Tracked files" in files_result.output
    assert "2" in files_result.output
    assert objects_result.exit_code == 0
    assert "Objects" in objects_result.output
    assert "leaf" in objects_result.output
    assert "tree" in objects_result.output
    assert "acorn" in objects_result.output
    assert acorns_result.exit_code == 0
    assert "Acorns" in acorns_result.output
    assert roots_result.exit_code == 0
    assert "Roots" in roots_result.output
    assert "2" in roots_result.output


def test_count_lines_and_files_can_filter_by_extension(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    runner.invoke(app, ["plant"])
    (tmp_path / "app.py").write_text("print('a')\nprint('b')\n", encoding="utf-8")
    (tmp_path / "README.md").write_text("title\n", encoding="utf-8")
    runner.invoke(app, ["add", "."])
    runner.invoke(app, ["seed", "-m", "First acorn"])

    lines_result = runner.invoke(app, ["count", "lines", "--ext", ".py", "--by-file"])
    files_result = runner.invoke(app, ["count", "files", "--ext", "md"])

    assert lines_result.exit_code == 0
    assert "Lines" in lines_result.output
    assert "app.py" in lines_result.output
    assert "2" in lines_result.output
    assert "README.md" not in lines_result.output
    assert files_result.exit_code == 0
    assert "Tracked files" in files_result.output
    assert "1" in files_result.output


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


def test_graft_conflicts_can_be_resolved_and_continued(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    runner.invoke(app, ["plant"])
    (tmp_path / "story.txt").write_text("base\n", encoding="utf-8")
    runner.invoke(app, ["add", "."])
    runner.invoke(app, ["seed", "-m", "Base"])
    runner.invoke(app, ["roots", "feature", "--switch"])
    (tmp_path / "story.txt").write_text("feature\n", encoding="utf-8")
    runner.invoke(app, ["add", "."])
    runner.invoke(app, ["seed", "-m", "Feature"])
    runner.invoke(app, ["roots", "main", "--switch"])
    (tmp_path / "story.txt").write_text("main\n", encoding="utf-8")
    runner.invoke(app, ["add", "."])
    runner.invoke(app, ["seed", "-m", "Main"])

    graft_result = runner.invoke(app, ["graft", "feature"])
    health_result = runner.invoke(app, ["health"])
    blocked_seed = runner.invoke(app, ["seed", "-m", "Should not work"])
    conflict_text = (tmp_path / "story.txt").read_text(encoding="utf-8")
    graft_head_exists = (tmp_path / ".acorn" / "GRAFT_HEAD").exists()
    (tmp_path / "story.txt").write_text("resolved\n", encoding="utf-8")
    runner.invoke(app, ["add", "story.txt"])
    blocked_normal_seed = runner.invoke(app, ["seed", "-m", "Still should not work"])
    continue_result = runner.invoke(app, ["graft", "--continue"])

    assert graft_result.exit_code == 1
    assert "graft has conflicts" in graft_result.output
    assert "<<<<<<< current" in conflict_text
    assert graft_head_exists
    assert health_result.exit_code == 0
    assert "Graft conflicts" in health_result.output
    assert blocked_seed.exit_code == 1
    assert "unresolved graft conflicts" in blocked_seed.output
    assert blocked_normal_seed.exit_code == 1
    assert "graft in progress" in blocked_normal_seed.output
    assert continue_result.exit_code == 0
    assert "Roots grafted" in continue_result.output
    assert (tmp_path / "story.txt").read_text(encoding="utf-8") == "resolved\n"
    assert not (tmp_path / ".acorn" / "GRAFT_HEAD").exists()

    repo = Repository.discover(tmp_path)
    merge_hash = repo.refs.current_acorn()
    assert merge_hash is not None
    merge_acorn = parse_acorn(repo.objects.read(merge_hash).content)
    assert len(merge_acorn.parents) == 2


def test_graft_conflict_can_be_aborted(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    runner.invoke(app, ["plant"])
    (tmp_path / "story.txt").write_text("base\n", encoding="utf-8")
    runner.invoke(app, ["add", "."])
    runner.invoke(app, ["seed", "-m", "Base"])
    runner.invoke(app, ["roots", "feature", "--switch"])
    (tmp_path / "story.txt").write_text("feature\n", encoding="utf-8")
    runner.invoke(app, ["add", "."])
    runner.invoke(app, ["seed", "-m", "Feature"])
    runner.invoke(app, ["roots", "main", "--switch"])
    (tmp_path / "story.txt").write_text("main\n", encoding="utf-8")
    runner.invoke(app, ["add", "."])
    runner.invoke(app, ["seed", "-m", "Main"])

    graft_result = runner.invoke(app, ["graft", "feature"])
    abort_result = runner.invoke(app, ["graft", "--abort"])
    health_result = runner.invoke(app, ["health"])

    assert graft_result.exit_code == 1
    assert "graft has conflicts" in graft_result.output
    assert abort_result.exit_code == 0
    assert "Restored in Garden" in abort_result.output
    assert (tmp_path / "story.txt").read_text(encoding="utf-8") == "main\n"
    assert not (tmp_path / ".acorn" / "GRAFT_HEAD").exists()
    assert health_result.exit_code == 0
    assert "Garden is clean" in health_result.output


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

