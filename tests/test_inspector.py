import subprocess

import pytest

from verkit.inspector import (
    find_project_root,
    get_package_origin,
    inspect_committed,
    inspect_project,
)

def test_inspect_python_project(tmp_path):
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text('[project]\nname = "myproject"\nversion = "1.2.3"\n')
    info = inspect_project(tmp_path)
    assert info.version == "1.2.3"
    assert info.source == "pyproject.toml"

def test_inspect_node_project(tmp_path):
    pkg = tmp_path / "package.json"
    pkg.write_text('{"name": "my-node-app", "version": "2.0.0"}')
    info = inspect_project(tmp_path)
    assert info.version == "2.0.0"
    assert info.source == "package.json"

def test_inspect_unknown_project(tmp_path):
    info = inspect_project(tmp_path)
    assert info.version == "unknown"
    assert info.source is None


def test_find_unique_nested_project_from_repository_root(tmp_path):
    project = tmp_path / "python"
    project.mkdir()
    (project / "pyproject.toml").write_text(
        '[project]\nname = "nested"\nversion = "1.2.3"\n'
    )
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)

    assert find_project_root(tmp_path) == project


def test_find_project_root_requires_selection_for_multiple_projects(tmp_path):
    for name in ("python", "tools"):
        project = tmp_path / name
        project.mkdir()
        (project / "pyproject.toml").write_text(
            f'[project]\nname = "{name}"\nversion = "1.0.0"\n'
        )
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)

    with pytest.raises(RuntimeError, match="multiple projects"):
        find_project_root(tmp_path)


def test_inspect_committed_nested_project_manifest(tmp_path):
    project = tmp_path / "python"
    project.mkdir()
    (project / "pyproject.toml").write_text(
        '[project]\nname = "nested"\nversion = "1.2.3"\n'
    )
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    subprocess.run(
        ["git", "-C", str(tmp_path), "config", "user.email", "test@example.com"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(tmp_path), "config", "user.name", "Test"],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(tmp_path), "config", "commit.gpgsign", "false"],
        check=True,
        capture_output=True,
    )
    subprocess.run(["git", "add", "python/pyproject.toml"], cwd=tmp_path, check=True)
    subprocess.run(
        ["git", "commit", "-m", "initial"], cwd=tmp_path, check=True, capture_output=True
    )

    info = inspect_committed(tmp_path, project_root=project, source="pyproject.toml")
    assert info.version == "1.2.3"

def test_get_package_origin_unknown():
    origin = get_package_origin("nonexistent_package_xyz123")
    assert origin["is_editable"] is False
    assert origin["source"] == "pypi"

def test_get_package_origin_verkit():
    origin = get_package_origin("verkit")
    assert isinstance(origin["is_editable"], bool)
    assert origin["source"] in ("local-dev", "wheel", "pypi")
