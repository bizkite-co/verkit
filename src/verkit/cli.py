import argparse
import sys
from pathlib import Path

from rich.console import Console

from verkit.agent import conventions_json, guide_text, init_agent
from verkit.inspector import (
    display_version_info,
    find_project_root,
    get_installed_version,
    self_up,
)
from verkit.promoter import promote_version
from verkit.tagger import release_version, tag_version


def main():
    parser = argparse.ArgumentParser(
        prog="verkit",
        description="Polyglot project version inspector, promoter, tagger, and release workflow tool",
    )
    parser.add_argument(
        "-v", "--version", action="store_true", help="Show version and exit"
    )
    subparsers = parser.add_subparsers(dest="command", help="Subcommand to run")

    # verkit inspect / verkit version [up]
    inspect_p = subparsers.add_parser("inspect", help="Inspect working tree and HEAD version")
    inspect_p.add_argument("--project-root", type=Path, help="Select a project directory")

    ver_p = subparsers.add_parser("version", help="Show version info (alias for inspect)")
    ver_p.add_argument("--project-root", type=Path, help="Select a project directory")
    ver_sub = ver_p.add_subparsers(dest="version_action")
    ver_up = ver_sub.add_parser("up", help="Upgrade verkit (to local dev if present, else PyPI)")
    ver_up.add_argument("--pypi", action="store_true", help="Force upgrade from PyPI even if local dev checkout exists")

    # verkit self-up [--pypi]
    selfup_p = subparsers.add_parser("self-up", help="Upgrade verkit (to local dev if present, else PyPI)")
    selfup_p.add_argument("--pypi", action="store_true", help="Force upgrade from PyPI even if local dev checkout exists")

    # verkit promote <major|minor|patch>
    promote_p = subparsers.add_parser("promote", help="Bump version and commit/amend")
    promote_p.add_argument("part", choices=["major", "minor", "patch"])
    promote_p.add_argument("--project-root", type=Path, help="Select a project directory")
    promote_p.add_argument(
        "--no-amend",
        dest="allow_amend",
        action="store_false",
        help="Always create a new commit",
    )

    # verkit tag
    tag_p = subparsers.add_parser("tag", help="Create git tag on HEAD and push")
    tag_p.add_argument("--project-root", type=Path, help="Select a project directory")
    tag_p.add_argument(
        "--no-push",
        dest="push",
        action="store_false",
        help="Skip pushing to origin",
    )

    # verkit release <major|minor|patch>
    rel_p = subparsers.add_parser("release", help="Atomic promote + tag + push")
    rel_p.add_argument("part", choices=["major", "minor", "patch"])
    rel_p.add_argument("--project-root", type=Path, help="Select a project directory")
    rel_p.add_argument(
        "--no-push",
        dest="push",
        action="store_false",
        help="Promote and tag locally only",
    )

    # verkit conventions [--json]
    conv_p = subparsers.add_parser("conventions", help="Print conventions for AI agents")
    conv_p.add_argument("--json", action="store_true", help="Structured output")

    # verkit init-agent
    init_p = subparsers.add_parser("init-agent", help="Add verkit guidance to a project")
    init_p.add_argument("--dir", default=".", help="Project directory")
    init_p.add_argument("--mise", action="store_true", help="Also write mise.toml template")

    args = parser.parse_args()
    console = Console()

    if args.version:
        console.print(f"verkit {get_installed_version('verkit')}")
        return

    if not args.command or args.command in ("inspect", "version"):
        if getattr(args, "version_action", None) == "up":
            self_up(console, pypi=getattr(args, "pypi", False))
            return
        try:
            project_root = getattr(args, "project_root", None) or find_project_root()
            display_version_info(console, "verkit", root=project_root)
        except Exception as e:
            console.print(f"[red]Error: {e}[/red]")
            sys.exit(1)
        return

    if args.command == "self-up":
        self_up(console, pypi=getattr(args, "pypi", False))
        return

    try:
        if args.command == "conventions":
            print(conventions_json() if args.json else guide_text())
        elif args.command == "init-agent":
            changed = init_agent(Path(args.dir), mise=args.mise)
            console.print("\n".join(f"updated {c}" for c in changed) or "already up to date")
        elif args.command == "promote":
            promote_version(
                args.part,
                project_root=args.project_root,
                console=console,
                allow_amend=getattr(args, "allow_amend", True),
            )
        elif args.command == "tag":
            tag_version(
                project_root=args.project_root,
                console=console,
                push=getattr(args, "push", True),
            )
        elif args.command == "release":
            release_version(
                args.part,
                project_root=args.project_root,
                console=console,
                push=getattr(args, "push", True),
            )
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        sys.exit(1)


if __name__ == "__main__":
    main()
