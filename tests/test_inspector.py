import io
import json
import subprocess

import pytest
from rich.console import Console

import verkit.inspector as inspector_mod
from verkit.inspector import (
    display_version_info,
    find_project_root,
    get_installed_version,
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


def test_get_installed_version_prefers_live_manifest_for_editable_install(
    tmp_path, monkeypatch
):
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo-pkg"\nversion = "0.3.3"\n'
    )

    class FakeDist:
        def read_text(self, filename):
            if filename == "direct_url.json":
                return json.dumps(
                    {
                        "url": tmp_path.as_uri(),
                        "dir_info": {"editable": True},
                    }
                )
            return None

    monkeypatch.setattr(
        inspector_mod.importlib.metadata, "distribution", lambda name: FakeDist()
    )
    monkeypatch.setattr(
        inspector_mod.importlib.metadata, "version", lambda name: "0.1.5"
    )

    assert get_installed_version("demo-pkg") == "0.3.3"


def test_get_installed_version_walks_from_module_file_to_manifest(
    tmp_path, monkeypatch
):
    (tmp_path / ".git").mkdir()
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo-pkg"\nversion = "0.4.0"\n'
    )
    pkg_init = tmp_path / "src" / "demo_pkg" / "__init__.py"
    pkg_init.parent.mkdir(parents=True)
    pkg_init.write_text("")

    monkeypatch.setattr(
        inspector_mod,
        "get_package_origin",
        lambda name: {
            "is_editable": True,
            "url": pkg_init.as_uri(),
            "path": str(pkg_init),
            "source": "local-dev",
        },
    )
    monkeypatch.setattr(
        inspector_mod.importlib.metadata, "version", lambda name: "0.1.0"
    )

    assert get_installed_version("demo-pkg") == "0.4.0"


def test_get_installed_version_uses_dist_metadata_when_not_editable(
    tmp_path, monkeypatch
):
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "demo-pkg"\nversion = "9.9.9"\n'
    )
    monkeypatch.setattr(
        inspector_mod,
        "get_package_origin",
        lambda name: {
            "is_editable": False,
            "url": "",
            "path": str(tmp_path),
            "source": "pypi",
        },
    )
    monkeypatch.setattr(
        inspector_mod.importlib.metadata, "version", lambda name: "0.3.2"
    )

    assert get_installed_version("demo-pkg") == "0.3.2"


def test_display_version_info_editable_ahead_of_pypi(tmp_path, monkeypatch):
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "verkit"\nversion = "0.3.3"\n'
    )
    monkeypatch.setattr(
        inspector_mod,
        "get_package_origin",
        lambda name: {
            "is_editable": True,
            "url": tmp_path.as_uri(),
            "path": str(tmp_path),
            "source": "local-dev",
        },
    )
    monkeypatch.setattr(
        inspector_mod.importlib.metadata, "version", lambda name: "0.1.5"
    )
    monkeypatch.setattr(
        inspector_mod, "get_latest_pypi_version", lambda name: "0.3.2"
    )

    buf = io.StringIO()
    console = Console(file=buf, force_terminal=False, width=120)
    display_version_info(console, "verkit", root=tmp_path)
    out = buf.getvalue()

    assert "Running version: 0.3.3" in out
    assert "Latest PyPI version: 0.3.2" in out
    assert "(up to date)" not in out
