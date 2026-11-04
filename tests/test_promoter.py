import subprocess

import pytest

from verkit.promoter import _increment_semver, _stage_version_files


def test_increment_semver():
    assert _increment_semver("0.1.0", "patch") == "0.1.1"
    assert _increment_semver("0.1.0", "minor") == "0.2.0"
    assert _increment_semver("0.1.0", "major") == "1.0.0"
    assert _increment_semver("1.2.3-rc1", "patch") == "1.2.4-rc1"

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

