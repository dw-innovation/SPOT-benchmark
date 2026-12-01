"""RL9-tool-subsets: with the chat's SPOT_TOOL_SUBSETS on, a round whose query is still empty is offered only
new_query, decline and report_limitations. Every gold turn of the conversation suite (its own cases and the reused
dialogues, replay cases and e2e dialogues) still has the tools it needs on offer; and the local stack's chat takes the
setting from the shell that starts it (`SPOT_TOOL_SUBSETS=on ./bench stack up`)."""

from pathlib import Path

import pytest

from e2e import conversations as cv
from e2e.config import load_settings
from e2e.tests.test_deploy_compose import service_block

ROOT = Path(__file__).resolve().parents[2]


def test_the_stack_chat_takes_the_tool_subsets_from_the_shell():
    block = service_block((ROOT / "e2e" / "compose.lodestar.yml").read_text(encoding="utf-8"), "chat")
    assert "SPOT_TOOL_SUBSETS: ${SPOT_TOOL_SUBSETS:-}" in block


def _needed(expect, start_empty: bool) -> set:
    needed = set(expect.uses)
    if expect.refusal:
        needed.add("decline")
    if expect.limitations:
        needed.add("report_limitations")
    if start_empty and (isinstance(expect.query, dict) or expect.query == "any"):
        needed.add("new_query")
    return needed


def test_every_gold_turn_of_the_suite_has_its_tools_on_offer(monkeypatch):
    chat = cv.chat_modules()
    try:
        from spot_chat.tools import START_TOOLS, offered_tools
    except ImportError:
        pytest.skip("the chat's checkout has no tool subsets")
    monkeypatch.setenv("SPOT_TOOL_SUBSETS", "on")
    built = {"area": {"type": "area", "value": "Bonn"}, "entities": [{"id": 0, "name": "cafe", "type": "nwr"}],
             "relations": []}
    cases, _ = cv.load_all(load_settings())
    turns, missing = 0, []
    for case in cases:
        start = chat.query.empty_query() if case.start is None else built if case.start.get("entities") else \
            chat.query.empty_query()
        for index, turn in enumerate(case.turns):
            turns += 1
            offered = set(offered_tools(start))
            lacking = _needed(turn.expect, offered == set(START_TOOLS)) - offered
            if lacking:
                missing.append(f"{case.id}#{index}: {sorted(lacking)}")
            if isinstance(turn.expect.query, dict) or turn.expect.query == "any":
                start = built
            elif turn.expect.query == "empty":
                start = chat.query.empty_query()
    assert turns > 500
    assert not missing, missing
