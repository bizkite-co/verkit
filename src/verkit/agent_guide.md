# verkit conventions for AI agents

verkit is the shared foundation for this developer's Python Textual/Rich TUIs
and CLIs. If the project you are working in depends on `verkit`, follow these
conventions. Print this guide any time with `verkit conventions`.

## 1. Vim-style navigation (required for every TUI)

Every Textual TUI must support vim-style navigation **in addition to** the
arrow keys, never instead of them.

| Key | Action | Textual action |
| :-- | :-- | :-- |
| `j` / `k` | move down / up | `cursor_down` / `cursor_up` |
| `h` / `l` | move left / right | `cursor_left` / `cursor_right` |
| `g` / `G` | jump to top / bottom | `scroll_home` / `scroll_end` |
| `ctrl+d` / `ctrl+u` | half-page down / up | `page_down` / `page_up` |
| `/` | search / filter | app-specific |
| `escape` | go back / close | app-specific |
| `q` | quit | `quit` |

Do not hand-write these. Import them:

```python
from verkit.keys import VIM_BINDINGS

class MyApp(App):
    BINDINGS = [*VIM_BINDINGS, ("f", "filter", "Filter")]
```

Show bindings in the `Footer`. Do not reassign these keys to other meanings.

## 2. Theme

Use the shared Rich theme; never copy-paste style constants:

```python
from verkit.theme import DEFAULT as theme
```

Machine-readable mirror for non-Python consumers: `theme.json` in the package.

## 3. Visual style: color and formatting, not borders; keys, not buttons

**Never draw borders.** Do not frame content with boxes — structure output with
color, weight, and whitespace instead:

- Tables are borderless: `box=None` with a subtle header band
  (`theme.header_style`, `on grey23`) and `theme.table_padding` — exactly what
  `verkit.theme.DEFAULT` yields. Never pass a visible `box=` to a `Table`.
- Avoid `Panel` entirely. If a container is genuinely unavoidable, use
  `theme.panel_box` (Rich `MINIMAL`) and nothing heavier.
- Emphasize and group with theme styles (bold/dim/italic, foreground and
  background color, indentation, blank lines, `console.rule`). No ASCII-art
  frames (`+---+`) and no heavy Rich `box.*` constants.

**Never use buttons.** Design keyboard-first; there are no click-only actions:

- Every action is a key binding: build `App.BINDINGS` (or widget `BINDINGS`)
  from `VIM_BINDINGS` (section 1) plus app-specific keys, and display them in
  the `Footer`.
- Prompt with keys, not widgets: "press `s` to save", never a `Save` button
  (`from textual.widgets import Button` is a lint-grade violation).
- Mouse support may exist incidentally, but no feature may require a click.

## 4. Dev vs. released verkit (mise)

Rule: **in the local checkout, run the local verkit source; everywhere else
(CI, Docker, end users) install the latest release from PyPI.**

- `pyproject.toml` declares a plain dependency (`"verkit"`). Never add a
  `path`/`editable` source there: it would leak to CI and to PyPI consumers.
- Local override lives only in the consumer's `mise.toml`, and is a no-op when
  the local verkit checkout does not exist. Generate it with
  `verkit init-agent --mise`. It sets `VERKIT_DEV` (default
  `~/repos/verkit`) and installs it editable after `uv sync`.
- Use `mise run install` (or `verkit self-up`), and run tools with
  `UV_NO_SYNC=1` (set by the mise template) so uv does not replace the
  editable install with the PyPI release.
- Inspect whether running source is dev or PyPI via `verkit inspect` (or `verkit version`).

## 5. Versioning in monorepos

- From a project directory, verkit uses the nearest ancestor containing a
  supported version manifest.
- From a repository root with exactly one nested project, verkit selects that
  project automatically.
- If a repository contains multiple projects, pass `--project-root PATH` to
  `inspect`, `promote`, `tag`, or `release`. For example:
  `verkit release patch --project-root python --no-push`.
- Version checks read the selected manifest at that path in `HEAD`, so nested
  projects can be promoted and tagged without adding a root-level manifest.

## 6. Agent-friendly CLI

- `verkit conventions [--json]` prints this guide (or structured JSON).
- `verkit init-agent [--mise] [--dir PATH]` adds a pointer to this guide in the
  project's `AGENTS.md` (idempotent) and, with `--mise`, writes the mise template.
- Errors exit non-zero, so agents can rely on exit codes.
