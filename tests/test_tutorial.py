"""The Cloud Shell tutorial must match its generator, the guide and the starter files."""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_tutorial  # noqa: E402

TUTORIAL = (ROOT / "tutorial.md").read_text(encoding="utf-8")
SELECTS = re.findall(r'<walkthrough-editor-select-regex filePath="([^"]+)" regex="([^"]+)">', TUTORIAL)


def test_tutorial_is_up_to_date():
    assert TUTORIAL == build_tutorial.build(), "run: uv run python scripts/build_tutorial.py"


def test_every_gap_has_a_select_link():
    gaps = set(build_tutorial.fills())
    linked = {re.search(r"Step (\w+):", regex).group(1) for _, regex in SELECTS}
    assert linked == gaps


def test_select_link_picks_exactly_the_pencil_line():
    """Run each link's regex on the file as step.sh leaves it, like the editor does."""
    for src, target in build_tutorial.TARGET.items():
        text = (ROOT / src).read_text(encoding="utf-8")
        for path, regex in SELECTS:
            gap = re.search(r"Step (\w+):", regex).group(1)
            if path != target or build_tutorial.fills()[gap][0] != src:
                continue
            matches = [m.group(0) for m in re.finditer(regex, text)]
            assert len(matches) == 1, (src, gap, matches)
            assert matches[0] == build_tutorial.placeholder(src, gap)[1]


def test_pasting_every_block_gives_the_solution():
    """Paste each tutorial block over its ✏️ line: the starter must become the finished file."""
    fills = build_tutorial.fills()
    for src in build_tutorial.TARGET:
        text = (ROOT / src).read_text(encoding="utf-8")
        for gap, (gsrc, _, code) in fills.items():
            if gsrc != src:
                continue
            indent, line = build_tutorial.placeholder(src, gap)
            body = "\n".join(indent + c if c else c for c in code.splitlines())
            assert f"\n{body}\n```" in TUTORIAL, f"{gap}: block not in tutorial"
            text = text.replace(line, body)
        assert "✏️" not in text, src   # test_blanks.py checks the filled starters equal the solutions
