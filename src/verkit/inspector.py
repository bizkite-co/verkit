import importlib.metadata
import json
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional

from rich.console import Console


def _file_url_to_path(url: str) -> str:
    """Convert a file:// URL into a local filesystem path."""
    if not url.startswith("file://"):
        return url
    parsed = urllib.parse.urlparse(url)
    return urllib.request.url2pathname(parsed.path)


def _editable_project_version(origin_path: str) -> Optional[str]:
    """Read the live manifest version from an editable package checkout path."""
    if not origin_path:
        return None
    path = Path(origin_path)
    if not path.exists():
        return None
    start = path if path.is_dir() else path.parent
    for directory in (start, *start.parents):
        info = get_project_version(directory)
        if info.source and info.version != "unknown":
            return info.version
        if (directory / ".git").exists():
            break
    return None


def get_installed_version(package_name: str) -> str:
    """Read the installed package version, preferring live manifest for editable installs."""
    origin = get_package_origin(package_name)
    if origin["is_editable"]:
        live_version = _editable_project_version(origin["path"])
        if live_version:
            return live_version
    try:
        return importlib.metadata.version(package_name)
    except Exception:
        return "unknown"


def get_package_origin(package_name: str) -> dict:
    """Determine whether the package is running as editable dev checkout or from PyPI."""
    try:
        dist = importlib.metadata.distribution(package_name)
        direct_url_raw = dist.read_text("direct_url.json")
        if direct_url_raw:
            data = json.loads(direct_url_raw)
            url = data.get("url", "")
            editable = bool(data.get("dir_info", {}).get("editable", False))
            path_str = _file_url_to_path(url)
            return {
                "is_editable": editable,
                "url": url,
                "path": path_str,
                "source": "local-dev" if editable else "wheel",
            }
    except Exception:
        pass

    try:
        import sys

        mod = sys.modules.get(package_name)
        if mod and getattr(mod, "__file__", None):
            f = str(mod.__file__)
            if "site-packages" not in f:
                return {
                    "is_editable": True,
                    "url": f"file://{f}",
                    "path": f,
                    "source": "local-dev",
                }
    except Exception:
        pass

    return {
        "is_editable": False,
        "url": "",
        "path": "",
        "source": "pypi",
    }


def self_up(console: Console, *, pypi: bool = False) -> None:
    """Sync/upgrade verkit in the active environment.

    If ~/repos/verkit (or $VERKIT_DEV) exists and not --pypi:
        Installs the local dev checkout in editable mode.
    Else:
        Upgrades to the latest release from PyPI.
    """
    dev_path = Path(os.environ.get("VERKIT_DEV", Path.home() / "repos" / "verkit"))

    if not pypi and dev_path.is_dir():
        console.print(f"[blue]Installing local dev checkout from {dev_path}...[/blue]")
        res = subprocess.run(
            ["uv", "pip", "install", "-e", str(dev_path)],
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode != 0:
            console.print(
                f"[red]Failed to install local checkout: {res.stderr or res.stdout}[/red]"
            )
            sys.exit(1)
        console.print(
            f"[bold green]Successfully installed verkit from local checkout: {dev_path}[/bold green]"
        )
    else:
        console.print("[blue]Upgrading verkit from PyPI...[/blue]")
        res = subprocess.run(
            ["uv", "pip", "install", "--upgrade", "verkit"],
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode != 0:
            console.print(
                f"[red]Failed to upgrade verkit from PyPI: {res.stderr or res.stdout}[/red]"
            )
            sys.exit(1)
        console.print("[bold green]Successfully upgraded verkit from PyPI.[/bold green]")


def get_latest_pypi_version(package_name: str, timeout: int = 4) -> Optional[str]:
    """Fetch the latest version of a package from PyPI."""
    url = f"https://pypi.org/pypi/{package_name}/json"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            data = json.load(response)
            return data["info"]["version"]
    except Exception:
        return None


def display_version_info(
    console: Console,
    package_name: str,
    root: Optional[Path] = None,
    upgrade_cmd: Optional[str] = None,
):
    """Display running, PyPI, and local project version information."""
    tool_v = get_installed_version(package_name)
    origin = get_package_origin(package_name)

    if origin["is_editable"]:
        src_desc = origin["path"] or origin["url"]
        console.print(
            f"[bold blue]Running version:[/bold blue] {tool_v} "
            f"[bold green](local dev checkout: {src_desc})[/bold green]"
        )
    else:
        console.print(
            f"[bold blue]Running version:[/bold blue] {tool_v} [dim](PyPI release)[/dim]"
        )

    latest_v = get_latest_pypi_version(package_name)
    if latest_v:
        if latest_v != tool_v and not origin["is_editable"]:
            console.print(f"[bold yellow]Latest PyPI version:[/bold yellow] {latest_v}")
            cmd = upgrade_cmd or "verkit self-up --pypi"
            console.print(f"[dim]Run [bold]{cmd}[/bold] to upgrade.[/dim]")
        elif latest_v == tool_v:
            console.print(f"[dim]Latest PyPI version:[/dim] {latest_v} (up to date)")
        else:
            console.print(f"[dim]Latest PyPI version:[/dim] {latest_v}")

    try:
        info = get_project_version(root or find_project_root())
        if info.version != "unknown":
            console.print(
                f"[dim]Local project version:[/dim] {info.version} (from {info.source})"
            )
    except Exception:
        pass

    dev_path = Path(os.environ.get("VERKIT_DEV", Path.home() / "repos" / package_name))
    if not origin["is_editable"] and dev_path.is_dir():
        console.print(
            f"[dim]Note: Local dev checkout exists at {dev_path}. "
            "Run [bold]mise run install[/bold] or [bold]verkit self-up[/bold] to use local dev source.[/dim]"
        )


@dataclass
class VersionInfo:
    version: str
    source: Optional[str] = None


def get_project_version(root: Optional[Path] = None) -> VersionInfo:
    """Read the current project version from various project files (working tree)."""
    root = root or Path.cwd()

    # Check pyproject.toml
    pyproject = root / "pyproject.toml"
    if pyproject.exists():
        try:
            with pyproject.open("r", encoding="utf-8") as f:
                content = f.read()
                match = re.search(r'version\s*=\s*"(.*?)"', content)
                if match:
                    return VersionInfo(version=match.group(1), source="pyproject.toml")
        except Exception:
            pass

    # Check package.json
    package_json = root / "package.json"
    if package_json.exists():
        try:
            with package_json.open("r", encoding="utf-8") as f:
                data = json.load(f)
                if "version" in data:
                    return VersionInfo(version=data["version"], source="package.json")
        except Exception:
            pass

    # Check Cargo.toml (Rust)
    cargo = root / "Cargo.toml"
    if cargo.exists():
        try:
            with cargo.open("r", encoding="utf-8") as f:
                content = f.read()
                match = re.search(r'^version\s*=\s*"(.*?)"', content, re.MULTILINE)
                if match:
                    return VersionInfo(version=match.group(1), source="Cargo.toml")
        except Exception:
            pass

    # Check *.csproj (.NET)
    for csproj in root.glob("*.csproj"):
        try:
            with csproj.open("r", encoding="utf-8") as f:
                content = f.read()
                match = re.search(r"<Version>(.*?)</Version>", content)
                if match:
                    return VersionInfo(version=match.group(1), source=csproj.name)
        except Exception:
            pass

    # Check pom.xml (Java/Maven)
    pom = root / "pom.xml"
    if pom.exists():
        try:
            with pom.open("r", encoding="utf-8") as f:
                content = f.read()
                match = re.search(r"<version>(.*?)</version>", content)
                if match:
                    return VersionInfo(version=match.group(1), source="pom.xml")
        except Exception:
            pass

    # Check build.gradle (Java/Gradle)
    gradle_kts = root / "build.gradle.kts"
    gradle = root / "build.gradle"
    gradle_file = None
    if gradle_kts.exists():
        gradle_file = gradle_kts
    elif gradle.exists():
        gradle_file = gradle

    if gradle_file:
        try:
            with gradle_file.open("r", encoding="utf-8") as f:
                content = f.read()
                match = re.search(r'version\s*=\s*["\'](.*?)["\']', content)
                if match:
                    return VersionInfo(version=match.group(1), source=gradle_file.name)
        except Exception:
            pass

    return VersionInfo(version="unknown", source=None)


def _git_root(path: Path) -> Optional[Path]:
    result = subprocess.run(
        ["git", "-C", str(path), "rev-parse", "--show-toplevel"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode == 0 and result.stdout.strip():
        return Path(result.stdout.strip()).resolve()
    return None


def _candidate_project_dirs(root: Path) -> Iterable[Path]:
    """Yield directories containing known project version files."""
    ignored = {".git", ".venv", "venv", "node_modules", "dist", "build", ".tox"}
    for current, dirs, files in os.walk(root):
        dirs[:] = [
            name for name in dirs if name not in ignored and not name.startswith(".")
        ]
        names = set(files)
        if names.intersection(
            {
                "pyproject.toml",
                "package.json",
                "Cargo.toml",
                "pom.xml",
                "build.gradle",
                "build.gradle.kts",
            }
        ) or any(name.endswith(".csproj") for name in names):
            yield Path(current)


def find_project_root(start: Optional[Path] = None) -> Path:
    """Find the nearest project from a path, or a unique nested project.

    An existing project in the current directory or one of its parents wins,
    which makes commands inside a nested package unambiguous. When invoked at
    a repository root with no project metadata there, a sole nested project is
    selected. Repositories with multiple nested projects must pass
    ``--project-root`` (or the API's ``project_root=`` argument).
    """
    start = (start or Path.cwd()).resolve()
    current = start if start.is_dir() else start.parent

    for directory in (current, *current.parents):
        if get_project_version(directory).source:
            return directory

    repo_root = _git_root(current)
    if repo_root is None:
        return current

    candidates = [
        directory
        for directory in _candidate_project_dirs(repo_root)
        if get_project_version(directory).source
    ]
    if len(candidates) == 1:
        return candidates[0]
    if len(candidates) > 1:
        choices = ", ".join(
            str(path.relative_to(repo_root)) or "." for path in candidates
        )
        raise RuntimeError(
            f"Found multiple projects in this repository ({choices}); "
            "select one with --project-root."
        )
    return current


def inspect_project(root: Optional[Path] = None) -> VersionInfo:
    return get_project_version(root)


def inspect_committed(
    root: Optional[Path] = None,
    *,
    project_root: Optional[Path] = None,
    source: Optional[str] = None,
) -> VersionInfo:
    """Read a project's version from HEAD, not from the working tree.

    ``root`` is the Git repository root. ``project_root`` identifies a nested
    package within that repository; ``source`` can pin the manifest selected
    from the working tree.
    """
    files_to_check = [
        ("pyproject.toml", r'version\s*=\s*"(.*?)"'),
        ("package.json", None),
        ("Cargo.toml", r'^version\s*=\s*"(.*?)"'),
    ]

    git_c = ["git"]
    if root is not None:
        git_c = ["git", "-C", str(root)]

    if project_root is not None:
        project_root = project_root.resolve()
        git_root = root.resolve() if root is not None else _git_root(project_root)
        if git_root is None:
            return VersionInfo(version="unknown", source=None)
        try:
            relative_dir = project_root.relative_to(git_root).as_posix()
        except ValueError as exc:
            raise RuntimeError(
                f"Project directory {project_root} is outside Git repository {git_root}."
            ) from exc
        selected = source or get_project_version(project_root).source
        if selected:
            filenames = [selected]
        else:
            filenames = [
                "pyproject.toml",
                "package.json",
                "Cargo.toml",
                "pom.xml",
                "build.gradle",
                "build.gradle.kts",
            ]
            filenames.extend(path.name for path in project_root.glob("*.csproj"))
        patterns = {
            "pyproject.toml": r'version\s*=\s*"(.*?)"',
            "package.json": None,
            "Cargo.toml": r'^version\s*=\s*"(.*?)"',
            "pom.xml": r"<version>(.*?)</version>",
            "build.gradle": r'version\s*=\s*["\'](.*?)["\']',
            "build.gradle.kts": r'version\s*=\s*["\'](.*?)["\']',
        }
        files_to_check = []
        for filename in filenames:
            git_filename = (
                f"{relative_dir}/{filename}" if relative_dir != "." else filename
            )
            pattern = (
                r"<Version>(.*?)</Version>"
                if filename.endswith(".csproj")
                else patterns.get(filename)
            )
            files_to_check.append((git_filename, pattern))

    for filename, pattern in files_to_check:
        try:
            result = subprocess.run(
                git_c + ["show", f"HEAD:{filename}"],
                capture_output=True,
                text=True,
                check=False,
                shell=(os.name == "nt"),
            )
            if result.returncode == 0:
                if filename == "package.json":
                    try:
                        data = json.loads(result.stdout)
                        if "version" in data:
                            return VersionInfo(
                                version=data["version"], source="package.json"
                            )
                    except Exception:
                        pass
                elif pattern:
                    match = re.search(pattern, result.stdout, re.MULTILINE)
                    if match:
                        return VersionInfo(version=match.group(1), source=filename)
        except Exception:
            pass

    return VersionInfo(version="unknown", source=None)
