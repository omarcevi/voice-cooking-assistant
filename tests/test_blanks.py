"""Each step's starter file, with the guide's code typed into its ✏️ gaps, must equal the working code."""
import re
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
GUIDE = (ROOT / "guide/voice-cooking-assistant.md").read_text(encoding="utf-8")
STARTERS = {
    "lab/blanks/step1.py": "lab/steps/step1.py",
    "lab/blanks/step2.py": "lab/steps/step2.py",
    "lab/blanks/step3.py": "lab/steps/step3.py",
    "lab/blanks/main_step4.py": "server/main.py",
    "lab/blanks/app_step4.js": "server/static/app.js",
    "lab/blanks/main_step5.py": "server/main.py",
}
FILL = re.compile(r"<!-- fill: (\S+) (\w+) -->\n```\w*\n(.*?)\n```", re.S)


def guide_blocks():
    out = {}
    for path, gap, code in FILL.findall(GUIDE):
        out[(path, gap)] = code
    return out


@pytest.mark.parametrize("starter", STARTERS)
def test_guide_code_completes_the_starter(starter):
    blocks = guide_blocks()
    lines = (ROOT / starter).read_text(encoding="utf-8").split("\n")
    out = []
    for line in lines:
        m = re.search(r"✏️ Step (\w+):", line)
        if not m:
            out.append(line)
            continue
        code = blocks.get((starter, m.group(1)))
        assert code is not None, f"the guide has no code for gap {m.group(1)} in {starter}"
        indent = line[: len(line) - len(line.lstrip())]
        out.extend(textwrap.indent(code, indent).split("\n"))
    assert "\n".join(out) == (ROOT / STARTERS[starter]).read_text(encoding="utf-8")


def test_every_guide_gap_has_a_starter():
    for path, gap in guide_blocks():
        assert f"✏️ Step {gap}:" in (ROOT / path).read_text(encoding="utf-8"), (path, gap)
