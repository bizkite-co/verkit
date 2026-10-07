"""Canonical vim-style key bindings for Textual TUIs.

Pure data with no Textual import, so verkit does not depend on Textual.
Entries are ``(key, action, description)`` tuples, which is what Textual's
``BINDINGS`` accepts directly::

    from verkit.keys import VIM_BINDINGS

    class MyApp(App):
        BINDINGS = [*VIM_BINDINGS, ("f", "filter", "Filter")]

Arrow keys keep working through Textual's defaults; these add the vim keys.
"""

from __future__ import annotations

VIM_BINDINGS: list[tuple[str, str, str]] = [
    ("j", "cursor_down", "Down"),
    ("k", "cursor_up", "Up"),
    ("h", "cursor_left", "Left"),
    ("l", "cursor_right", "Right"),
    ("g", "scroll_home", "Top"),
    ("G", "scroll_end", "Bottom"),
    ("ctrl+d", "page_down", "Page down"),
    ("ctrl+u", "page_up", "Page up"),
    ("q", "quit", "Quit"),
]

__all__ = ["VIM_BINDINGS"]
