"""The solved examples on the website must be what the solvers calculate today."""

import asyncio
import json

import pytest

from scripts.build_solved_examples import EXAMPLES, OUT_FILE, build

SAVED = {e["id"]: e for e in json.loads(OUT_FILE.read_text(encoding="utf-8"))}


@pytest.fixture(scope="module")
def calculated():
    return {e["id"]: e for e in asyncio.run(build())}


def _same(a, b):
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(map(_same, a, b))
    if isinstance(a, float) or isinstance(b, float):
        return a == pytest.approx(b)
    return a == b


@pytest.mark.parametrize("example_id", [e["id"] for e in EXAMPLES])
def test_saved_result_matches_the_solvers(example_id, calculated):
    assert _same(SAVED[example_id], calculated[example_id]), (
        "Run python -m scripts.build_solved_examples and check the texts against the new numbers"
    )


def test_every_example_is_solved_exactly_and_explained():
    assert len(SAVED) == 6
    for example in SAVED.values():
        result = example["result"]
        assert result["metadata"]["solver_type"] == "deterministic"
        assert result["visualization"]
        assert all(result["explanation"].values())
        assert result["interactive_params"] == {}


def test_the_numbers_are_called_what_they_are():
    def label(example_id):
        return SAVED[example_id]["result"]["solution"]["expected_outcome"].split(":")[0]

    assert label("friends-move") == "Expected payoffs"
    assert label("first-price-auction") == "Equilibrium bids"
    assert label("shared-taxi") == "Cost shares"


@pytest.mark.parametrize(
    "example_id, payoffs",
    [
        ("friends-move", [4, 4]),
        ("dinner-plans", [8, 3]),
        ("first-price-auction", [500 * 4 / 5]),
        ("salary-negotiation", [(95_000 - 80_000) / 2] * 2),
        ("shared-taxi", [30 / 3, 30 / 3 + 10 / 2, 30 / 3 + 10 / 2 + 10]),
        ("job-signaling", [(88_000 + 70_000) / 2, 0]),
    ],
)
def test_numbers_worked_out_by_hand(example_id, payoffs):
    equilibrium = SAVED[example_id]["result"]["solution"]["equilibrium"]
    assert list(equilibrium["payoffs"].values()) == pytest.approx(payoffs)
