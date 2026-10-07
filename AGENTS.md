# AGENTS.md

verkit: polyglot version inspector/promoter/tagger, plus shared Rich theme and
Textual key conventions used by the author's other TUIs.

## Commands
- Setup: `uv sync`
- Test: `uv run pytest`
- Lint: `uv run ruff check .`
- Release: `verkit release <major|minor|patch>` (do not hand-edit versions)

## Layout
- `src/verkit/agent_guide.md`: canonical agent conventions (shipped in wheel;
  printed by `verkit conventions`). Edit here, not in consumers.
- `src/verkit/keys.py`: `VIM_BINDINGS`. `src/verkit/theme.py` + `theme.json`: theme
  (kept in sync by `tests/test_theme.py`).
- `src/verkit/agent.py`: `conventions` / `init-agent` implementation.

## Rules
- No Textual import in verkit; keep `keys.py` pure data.
- Changing a convention means updating `agent_guide.md`, `llms.txt`, README, and tests.
