import importlib.util
from pathlib import Path

import pytest

STEPS = sorted((Path(__file__).parents[1] / "lab" / "steps").glob("*.py"))


@pytest.mark.parametrize("path", STEPS, ids=lambda p: p.stem)
def test_step_agent_loads(path):
    spec = importlib.util.spec_from_file_location(f"sous_chef.{path.stem}", path,
                                                  submodule_search_locations=None)
    module = importlib.util.module_from_spec(spec)
    module.__package__ = "sous_chef"
    spec.loader.exec_module(module)
    agent = module.root_agent
    assert agent.name == "sous_chef"
    model = agent.model if isinstance(agent.model, str) else agent.model.model
    assert model.startswith("gemini-3.8-live") or model == "gemini-3.8-live"


def test_final_matches_repo_agent():
    root = Path(__file__).parents[1]
    assert (root / "lab/steps/final.py").read_text() == (root / "sous_chef/agent.py").read_text()
