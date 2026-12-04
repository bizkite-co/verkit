import subprocess

import pytest

from verkit.promoter import _bump_project_version, _increment_semver, _stage_version_files
from verkit.tagger import release_version


def test_increment_semver():
    assert _increment_semver("0.1.0", "patch") == "0.1.1"
    assert _increment_semver("0.1.0", "minor") == "0.2.0"
    assert _increment_semver("0.1.0", "major") == "1.0.0"
    assert _increment_semver("1.2.3-rc1", "patch") == "1.2.4-rc1"


def test_bump_nested_python_package_syncs_lock_by_distribution_name(tmp_path):
    project = tmp_path / "python"
    project.mkdir()
    (project / "pyproject.toml").write_text(
        '[project]\nname = "stations"\nversion = "0.5.5"\n'
    )
    (project / "uv.lock").write_text(
        '[[package]]\nname = "stations"\nversion = "0.5.5"\n'
    )

    assert _bump_project_version("patch", project, "pyproject.toml") == "0.5.6"
    assert 'version = "0.5.6"' in (project / "uv.lock").read_text()

def test_stage_version_files_success(tmp_path):
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text('[project]\nversion = "0.1.0"\n')
    staged = _stage_version_files(tmp_path, tmp_path)
    assert staged == ["pyproject.toml"]

def test_stage_version_files_no_files(tmp_path):
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    with pytest.raises(RuntimeError, match="No version files found"):
        _stage_version_files(tmp_path, tmp_path)

def test_stage_version_files_git_error(tmp_path, monkeypatch):
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text('[project]\nversion = "0.1.0"\n')

    # Create index.lock to simulate lock error
    lock = tmp_path / ".git" / "index.lock"
    lock.write_text("")

    with pytest.raises(RuntimeError, match="Failed to stage pyproject.toml"):
        _stage_version_files(tmp_path, tmp_path)


def test_release_nested_project(tmp_path):
    project = tmp_path / "python"
    project.mkdir()
    (project / "pyproject.toml").write_text(
        '[project]\nname = "nested"\nversion = "1.0.0"\n'
    )
    subprocess.run(["git", "init", "-b", "main"], cwd=tmp_path, check=True, capture_output=True)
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

    version, tag = release_version("patch", project_root=project, push=False)

    assert (version, tag) == ("1.0.1", "v1.0.1")
    assert 'version = "1.0.1"' in (project / "pyproject.toml").read_text()

