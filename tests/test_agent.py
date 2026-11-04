import json

from verkit.agent import MARKER, conventions_json, guide_text, init_agent
from verkit.keys import VIM_BINDINGS


def test_guide_mentions_bindings_and_mise():
    g = guide_text()
    assert "VIM_BINDINGS" in g and "mise" in g


def test_guide_style_rules():
    g = guide_text()
    assert "Never draw borders" in g and "borderless" in g
    assert "Never use buttons" in g and "Button" in g
    assert "Footer" in g


def test_bindings_shape_and_vim_keys():
    assert all(len(b) == 3 for b in VIM_BINDINGS)
    assert {"j", "k", "h", "l"} <= {b[0] for b in VIM_BINDINGS}


def test_json_output():
    data = json.loads(conventions_json())
    assert data["vim_bindings"][0]["key"] == "j"
    assert "borders" in data["style_rules"] and "buttons" in data["style_rules"]


def test_init_agent_idempotent_and_no_clobber(tmp_path):
    (tmp_path / "AGENTS.md").write_text("# Mine\n")
    assert init_agent(tmp_path, mise=True)
    assert init_agent(tmp_path, mise=True) == []
    text = (tmp_path / "AGENTS.md").read_text()
    assert text.startswith("# Mine") and text.count(MARKER) == 1
    (tmp_path / "mise.toml").write_text("[tools]\n")
    init_agent(tmp_path, mise=True)
    assert (tmp_path / "mise.toml").read_text() == "[tools]\n"
