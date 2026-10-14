"""
Tests for the richer parse structures (signaling types, group payoff rules, price limits),
the post-parse payoff check, and the metadata that tells the UI an answer is an AI estimate.
"""

from unittest.mock import AsyncMock

import pytest

from backend.src.game_theory.definitions import GameType
from backend.src.game_theory.rules import GameClassifier
from backend.src.llm.service import LLMService
from backend.src.models.game import (
    CountPayoff,
    GameContext,
    GroupPayoffRule,
    Payoff,
    Player,
    PriceNegotiation,
    SignalingStructure,
    SignalPayoff,
    SignalType,
)
from backend.src.solvers.base import SolverResult
from backend.src.solvers.factory import HybridSolverFactory, SolverFactory
from backend.src.solvers.signaling import build_game, check_pbe, find_pbe
from backend.src.verifiers import EquilibriumVerifier
from backend.src.verifiers.status import VerificationStatus

P1, P2 = "player_1", "player_2"


def _signaling_ctx(payoffs, types=("High", "Low"), text="A candidate can get certified before an employer offers a wage."):
    structure = SignalingStructure(
        sender=P1, receiver=P2,
        types=[SignalType(name=t, prior=1 / len(types)) for t in types],
        payoffs=[SignalPayoff(type=t, message=m, response=r, sender=s, receiver=v) for t, m, r, s, v in payoffs],
    )
    messages = list(dict.fromkeys(p[1] for p in payoffs))
    responses = list(dict.fromkeys(p[2] for p in payoffs))
    return GameContext(
        raw_scenario=text, players=[Player(id=P1, label="Candidate"), Player(id=P2, label="Employer")],
        actions={P1: messages, P2: responses}, payoffs=[], timing="sequential",
        information="asymmetric", confidence=0.9, signaling=structure,
    )


# Spence-style job market: certificate costs 30 (high) / 70 (low); wages 100 / 60
JOB = [
    ("High", "Certify", "High wage", 70, 20), ("High", "Certify", "Low wage", 30, 0),
    ("High", "Skip", "High wage", 100, 20), ("High", "Skip", "Low wage", 60, 0),
    ("Low", "Certify", "High wage", 30, -40), ("Low", "Certify", "Low wage", -10, 0),
    ("Low", "Skip", "High wage", 100, -40), ("Low", "Skip", "Low wage", 60, 0),
]

# Cheap talk with aligned interests: both get 1 when the suggestion matches the mood
TALK = [
    (t, m, r, 1.0 if (t == "Good") == (r == "Party") else 0.0, 1.0 if (t == "Good") == (r == "Party") else 0.0)
    for t in ("Good", "Bad") for m in ("Say up for it", "Say skip") for r in ("Party", "Stay in")
]


def test_job_market_separating_equilibrium_found_and_verified():
    ctx = _signaling_ctx(JOB)
    result = SolverFactory().solve(ctx, GameType.JOB_MARKET_SIGNALING)
    eq = result.equilibrium
    assert result.solver_name == "Signaling Solver"
    assert eq.sender_strategy_by_type == {"High": "Certify", "Low": "Skip"}
    assert eq.receiver_strategy_by_signal == {"Certify": "High wage", "Skip": "Low wage"}
    assert eq.beliefs_by_signal["Certify"] == {"High": 1.0, "Low": 0.0}
    assert "Separating" in eq.stability_explanation
    assert eq.payoffs[P1] == pytest.approx(0.5 * 70 + 0.5 * 60)
    kinds = {e.stability_explanation.split()[0] for e in result.all_equilibria}
    assert kinds == {"Separating", "Pooling"}  # pooling on "Skip" with a pessimistic off-path belief
    v = EquilibriumVerifier().verify_equilibrium(eq, ctx)
    assert v.status == VerificationStatus.VERIFIED, v.reason


def test_cheap_talk_aligned_interests_prefers_truthful_equilibrium():
    ctx = _signaling_ctx(TALK, types=("Good", "Bad"), text="Sam privately knows their mood and there is no cost to saying anything.")
    assert GameClassifier().classify(ctx.model_dump()).game_type == GameType.CHEAP_TALK
    eq = SolverFactory().solve(ctx, GameType.CHEAP_TALK).equilibrium
    plan = eq.sender_strategy_by_type
    assert plan["Good"] != plan["Bad"]  # message reveals the mood
    assert eq.receiver_strategy_by_signal[plan["Good"]] == "Party"
    assert eq.receiver_strategy_by_signal[plan["Bad"]] == "Stay in"


def test_signaling_classified_by_payoffs_not_wording():
    # Costly message in a hiring context -> job market signaling
    assert GameClassifier().classify(_signaling_ctx(JOB).model_dump()).game_type == GameType.JOB_MARKET_SIGNALING
    # Same costly structure without hiring words -> beer-quiche style
    duel = _signaling_ctx(JOB, text="A stranger chooses a breakfast before a rival decides to pick a fight.")
    assert GameClassifier().classify(duel.model_dump()).game_type == GameType.BEER_QUICHE


def test_pbe_check_rejects_non_equilibrium():
    g = build_game(_signaling_ctx(JOB).signaling)
    # Pooling on the certificate: the employer can't tell types apart, so it pays the low wage...
    ok, reason, _, _ = check_pbe(g, {"High": "Certify", "Low": "Certify"}, {"Certify": "Low wage", "Skip": "Low wage"})
    # ...and then nobody should pay for the certificate (both types gain by skipping)
    assert not ok and "gains by sending 'Skip'" in reason
    # Paying the high wage to a 50/50 pool loses money on average
    ok, reason, _, _ = check_pbe(g, {"High": "Certify", "Low": "Certify"}, {"Certify": "High wage", "Skip": "Low wage"})
    assert not ok and "best reply" in reason


def test_incomplete_signaling_structure_defers_with_reason():
    ctx = _signaling_ctx(JOB[:5])
    result = SolverFactory().solve(ctx, GameType.JOB_MARKET_SIGNALING)
    assert not result.success
    assert "incomplete" in result.error_message.lower() or "payoffs" in result.error_message.lower()


def _group_ctx(rule_payoffs, profile_payoffs=(), n=4):
    acts = ["Contribute", "Skip"]
    return GameContext(
        raw_scenario="Neighbors decide whether to chip in for a shared canal.",
        players=[Player(id=f"player_{i}", label=f"N{i}") for i in range(1, n + 1)],
        actions={f"player_{i}": acts for i in range(1, n + 1)},
        payoffs=[Payoff(player=p, outcome=o, value=v) for p, o, v in profile_payoffs],
        timing="simultaneous", information="complete", confidence=0.9,
        group_payoff_rule=GroupPayoffRule(
            counted_action="Contribute",
            payoffs=[CountPayoff(action=a, total=k, value=v) for a, k, v in rule_payoffs],
        ),
    )


# Farmers: yield 300/200/100/-200 for 4/3/2/<=1 contributors; contributing costs 100
def _yield(c):
    return {4: 300, 3: 200, 2: 100}.get(c, -200)


# total = contributors in total, counting this player when they contribute
FARM_RULE = [("Contribute", k, _yield(k) - 100) for k in range(1, 5)] + [("Skip", k, _yield(k)) for k in range(4)]


def test_group_rule_alone_solves_the_game():
    ctx = _group_ctx(FARM_RULE)
    assert GameClassifier().classify(ctx.model_dump()).game_type == GameType.PUBLIC_GOODS
    result = SolverFactory().solve(ctx, GameType.PUBLIC_GOODS)
    assert result.success
    pure = [e for e in result.all_equilibria if e.is_pure_strategy]
    # Skipping pays 200 when 3 others contribute, same as contributing: all-contribute is (weakly) stable
    assert any(set(e.strategies.values()) == {"Contribute"} for e in pure)
    assert any("group payoff rule" in w for w in result.warnings)


def test_complete_rule_overrides_wrong_profile_listing():
    # The live farmers parse gave the skipper -200 when three others contribute; the rule says 200
    wrong = [(f"player_{i}", "Contribute, Contribute, Contribute, Skip", v) for i, v in ((1, 100), (2, 100), (3, 100), (4, -200))]
    result = SolverFactory().solve(_group_ctx(FARM_RULE, wrong), GameType.PUBLIC_GOODS)
    eq_profiles = [tuple(e.strategies.values()) for e in result.all_equilibria if e.is_pure_strategy]
    # With the correct 200, three contributors + one skipper is also an equilibrium
    assert any(p.count("Skip") == 1 for p in eq_profiles)


def _price_ctx(buyer_max, seller_min):
    return GameContext(
        raw_scenario="We are negotiating the price of a supply contract.",
        players=[Player(id=P1, label="Hospital"), Player(id=P2, label="SupplyCo")],
        actions={P1: ["Offer", "Walk"], P2: ["Accept", "Counter"]}, payoffs=[],
        timing="sequential", information="incomplete", confidence=0.9,
        outside_options={P1: 108000, P2: 0},  # the mixed-meaning parse that used to defeat the solver
        price_negotiation=PriceNegotiation(buyer=P1, seller=P2, buyer_max=buyer_max, seller_min=seller_min),
    )


def test_price_negotiation_splits_the_gap():
    ctx = _price_ctx(108000, 95000)
    assert GameClassifier().classify(ctx.model_dump()).game_type in (GameType.NASH_BARGAINING, GameType.ALTERNATING_OFFERS)
    bs = SolverFactory().solve(ctx, GameType.NASH_BARGAINING).bargaining_solution
    assert bs.deal_reached
    assert bs.equilibrium_split == pytest.approx({P1: 6500.0, P2: 6500.0})
    assert "101,500" in bs.terms
    assert EquilibriumVerifier().verify_bargaining(bs).is_valid


def test_price_negotiation_without_overlap_has_no_deal():
    bs = SolverFactory().solve(_price_ctx(90000, 95000), GameType.NASH_BARGAINING).bargaining_solution
    assert not bs.deal_reached and "No deal" in bs.terms


# ---------------------------------------------------------------- post-parse payoff check

FARM_TEXT = (
    "Each farmer can contribute $100 or skip. With only three contributors, the canal runs at reduced "
    "capacity and yields drop to $200 per farmer."
)


def _farm_ctx_for_audit():
    ctx = _group_ctx(FARM_RULE)
    ctx.raw_scenario = FARM_TEXT
    ctx.payoffs = [Payoff(player="player_4", outcome="Contribute, Contribute, Contribute, Skip", value=-200)]
    return ctx


def _service_returning(corrections):
    provider = AsyncMock()
    provider.complete_json.return_value = {"checks": corrections}
    return LLMService(provider=provider)


@pytest.mark.asyncio
async def test_audit_applies_grounded_correction():
    svc = _service_returning([
        {"id": "P0", "text_value": 200, "evidence": "yields drop to $200 per farmer"},
        {"id": "G0", "text_value": None, "evidence": ""},  # text silent: keep the parsed value
    ])
    fixed = await svc.audit_payoffs(_farm_ctx_for_audit())
    assert fixed.payoffs[0].value == 200
    assert len(fixed.parse_corrections) == 1 and "-200" in fixed.parse_corrections[0]


@pytest.mark.asyncio
async def test_audit_rejects_correction_without_quote_from_scenario():
    svc = _service_returning([{"id": "P0", "text_value": 999, "evidence": "the farmers earn a lot of money"}])
    ctx = _farm_ctx_for_audit()
    assert await svc.audit_payoffs(ctx) is ctx


@pytest.mark.asyncio
async def test_audit_ignores_mass_corrections():
    ctx = _farm_ctx_for_audit()
    flagged = [{"id": f"G{i}", "text_value": 1, "evidence": "yields drop to $200 per farmer"} for i in range(8)]
    flagged.append({"id": "P0", "text_value": 1, "evidence": "yields drop to $200 per farmer"})
    fixed = await _service_returning(flagged).audit_payoffs(ctx)
    assert [e.value for e in fixed.group_payoff_rule.payoffs] == [e.value for e in ctx.group_payoff_rule.payoffs]
    assert "no numbers were changed" in fixed.parse_corrections[0]


@pytest.mark.asyncio
async def test_audit_writes_back_to_rule_signaling_and_price_fields():
    ctx = _signaling_ctx(JOB, text="An MBA costs a high-ability candidate $30k and the high wage is $100k.")
    ctx.price_negotiation = PriceNegotiation(buyer=P2, seller=P1, buyer_max=1, seller_min=0)
    svc = _service_returning([
        {"id": "S0s", "text_value": 70.5, "evidence": "costs a high-ability candidate $30k"},
        {"id": "PB", "text_value": 100, "evidence": "the high wage is $100k"},
    ])
    fixed = await svc.audit_payoffs(ctx)
    assert fixed.signaling.payoffs[0].sender == 70.5
    assert fixed.price_negotiation.buyer_max == 100


# ---------------------------------------------------------------- AI-estimate metadata

@pytest.mark.asyncio
async def test_llm_fallback_records_reason_for_the_ui():
    llm = AsyncMock()
    llm.solve.return_value = SolverResult(
        success=True, solver_name="LLM Solver",
        equilibrium=None, bargaining_solution=None,
    )
    ctx = _signaling_ctx(JOB[:3])
    result = await HybridSolverFactory(llm).solve(ctx, GameType.JOB_MARKET_SIGNALING)
    assert result.metadata.solver_type == "llm_fallback"
    assert result.metadata.fallback_reason


@pytest.mark.asyncio
async def test_audit_warn_mode_flags_without_changing_numbers():
    svc = _service_returning([{"id": "P0", "text_value": 200, "evidence": "yields drop to $200 per farmer"}])
    checked = await svc.audit_payoffs(_farm_ctx_for_audit(), apply=False)
    assert checked.payoffs[0].value == -200
    assert "double-check" in checked.parse_corrections[0]


@pytest.mark.asyncio
async def test_analyzer_skips_payoff_check_by_default(monkeypatch):
    """Measured as unreliable when auto-correcting, so it never runs unless switched on."""
    from backend.src.core.analyzer import Analyzer

    monkeypatch.delenv("WRAITH_PAYOFF_AUDIT", raising=False)
    svc = _service_returning([{"id": "P0", "text_value": 200, "evidence": "yields drop to $200 per farmer"}])
    analyzer = Analyzer(llm_service=svc, solver_factory=None, verifier=None)
    ctx = _farm_ctx_for_audit()
    assert await analyzer._audit_payoffs(ctx) is ctx
    monkeypatch.setenv("WRAITH_PAYOFF_AUDIT", "warn")
    warned = await analyzer._audit_payoffs(ctx)
    assert warned.payoffs[0].value == -200 and warned.parse_corrections


class TestSymbolicPayoffs:
    """An unknown amount written as a symbol ("x", "1000 - x") is dropped, never fatal, never invented."""

    @staticmethod
    def _ultimatum(values):
        return {
            "raw_scenario": "Take-it-or-leave-it split of a $1,000 bonus.",
            "players": [{"id": "player_1", "label": "You"}, {"id": "player_2", "label": "Colleague"}],
            "actions": {"player_1": ["Offer x"], "player_2": ["Accept", "Reject"]},
            "payoffs": [
                {"player": "player_1", "outcome": "Offer x, Accept", "value": values[0]},
                {"player": "player_2", "outcome": "Offer x, Accept", "value": values[1]},
                {"player": "player_1", "outcome": "Offer x, Reject", "value": 0},
                {"player": "player_2", "outcome": "Offer x, Reject", "value": "0"},
            ],
            "timing": "sequential",
            "information": "complete",
            "confidence": 0.9,
        }

    def test_symbolic_values_are_dropped_with_a_warning(self):
        ctx = GameContext.model_validate(self._ultimatum(["x", "1000 - x"]))
        assert [(p.outcome, p.value) for p in ctx.payoffs] == [("Offer x, Reject", 0.0), ("Offer x, Reject", 0.0)]
        assert any("not numbers" in w and "'x'" in w for w in ctx.coercion_warnings)

    def test_numeric_values_and_numeric_strings_are_kept(self):
        ctx = GameContext.model_validate(self._ultimatum([600, "400"]))
        assert [p.value for p in ctx.payoffs] == [600.0, 400.0, 0.0, 0.0]
        assert not any("not numbers" in w for w in ctx.coercion_warnings)
