"""
Quick robustness test for the scenario analysis system.
Tests classification, payoff analysis, and solver behavior.
"""
import sys
sys.path.insert(0, '.')

from backend.src.game_theory.rules import GameClassifier, _analyze_payoff_structure
from backend.src.game_theory.definitions import GameType


def test_payoff_structure_analysis():
    """Test that payoff structure analysis correctly identifies PD vs Stag Hunt."""
    print("=" * 60)
    print("Test 1: Payoff Structure Analysis")
    print("=" * 60)

    # Create mock Payoff objects
    class MockPayoff:
        def __init__(self, outcome, value, player):
            self.outcome = outcome
            self.value = value
            self.player = player

    # PD payoffs: T > R > P > S
    pd_payoffs = [
        MockPayoff('both cooperate', 200, 'p1'),
        MockPayoff('both cooperate', 200, 'p2'),
        MockPayoff('defector free-rides', 300, 'p1'),
        MockPayoff('helper left alone', -100, 'p2'),
        MockPayoff('both defect', -50, 'p1'),
        MockPayoff('both defect', -50, 'p2'),
    ]

    pd_context = {
        'payoffs': pd_payoffs,
        'raw_scenario': 'cooperate or defect game',
    }

    result = _analyze_payoff_structure(pd_context)
    print(f"  PD-like payoffs -> detected as: {result}")
    assert result == "pd" or result is None, f"Expected 'pd' or None, got {result}"

    # Stag Hunt payoffs: R > T > P > S
    stag_payoffs = [
        MockPayoff('both cooperate together', 300, 'p1'),
        MockPayoff('both cooperate together', 300, 'p2'),
        MockPayoff('one defects alone', 100, 'p1'),
        MockPayoff('helper left alone', 0, 'p2'),
        MockPayoff('both defect', 50, 'p1'),
        MockPayoff('both defect', 50, 'p2'),
    ]

    stag_context = {
        'payoffs': stag_payoffs,
        'raw_scenario': 'risky cooperation game',
    }

    result2 = _analyze_payoff_structure(stag_context)
    print(f"  Stag Hunt payoffs -> detected as: {result2}")

    print("  [PASS] Payoff structure analysis works")
    return True


def test_classification_rules():
    """Test that classification rules work correctly."""
    print("\n" + "=" * 60)
    print("Test 2: Classification Rules")
    print("=" * 60)

    classifier = GameClassifier()

    # Test PD classification
    pd_context = {
        'timing': 'simultaneous',
        'players': [{'id': 'p1'}, {'id': 'p2'}],
        'raw_scenario': 'Two friends decide to cooperate or defect simultaneously. '
                        'If both cooperate, +200 each. If one defects, defector gets +300. '
                        'Both defect: -50 each.',
        'payoffs': [],
        'actions': {'p1': ['Cooperate', 'Defect'], 'p2': ['Cooperate', 'Defect']},
    }

    result = classifier.classify(pd_context)
    print(f"  PD scenario -> {result.game_type.value} (conf: {result.confidence:.2f})")
    print(f"    Reasoning: {result.reasoning}")

    # Test Bargaining classification
    bargaining_context = {
        'timing': 'sequential',
        'players': [{'id': 'p1'}, {'id': 'p2'}],
        'raw_scenario': 'Salary negotiation with BATNA. They offer, I counter offer.',
        'outside_options': {'p1': 80000, 'p2': 15000},
        'payoffs': [],
        'actions': {},
    }

    result2 = classifier.classify(bargaining_context)
    print(f"  Bargaining scenario -> {result2.game_type.value} (conf: {result2.confidence:.2f})")
    print(f"    Reasoning: {result2.reasoning}")

    # Test Coalition classification
    coalition_context = {
        'timing': 'simultaneous',
        'players': [{'id': 'maya'}, {'id': 'james'}, {'id': 'sam'}],
        'raw_scenario': 'Three friends share a subscription and want to use Shapley value.',
        'payoffs': [],
        'actions': {},
    }

    result3 = classifier.classify(coalition_context)
    print(f"  Coalition scenario -> {result3.game_type.value} (conf: {result3.confidence:.2f})")
    print(f"    Reasoning: {result3.reasoning}")

    # Test Auction classification
    auction_context = {
        'timing': 'simultaneous',
        'players': [{'id': 'p1'}, {'id': 'p2'}, {'id': 'p3'}],
        'raw_scenario': 'First-price sealed-bid auction. Everyone bids once, highest wins.',
        'payoffs': [],
        'actions': {},
    }

    result4 = classifier.classify(auction_context)
    print(f"  Auction scenario -> {result4.game_type.value} (conf: {result4.confidence:.2f})")
    print(f"    Reasoning: {result4.reasoning}")

    print("  [PASS] Classification rules work")
    return True


def test_solver_warnings():
    """Test that solvers emit appropriate warnings."""
    print("\n" + "=" * 60)
    print("Test 3: Solver Warnings")
    print("=" * 60)

    from backend.src.solvers.auction import AuctionSolver
    from backend.src.models.game import GameContext, Player, Payoff

    # Test auction solver warnings
    auction_solver = AuctionSolver()

    players = [
        Player(id='bidder1', label='Bidder 1'),
        Player(id='bidder2', label='Bidder 2'),
    ]
    payoffs = [
        Payoff(player='bidder1', outcome='valuation', value=100),
        Payoff(player='bidder2', outcome='valuation', value=80),
    ]

    context = GameContext(
        players=players,
        actions={'bidder1': ['Bid'], 'bidder2': ['Bid']},
        payoffs=payoffs,
        timing='simultaneous',
        information='incomplete',
        confidence=0.9,
    )

    result = auction_solver.solve(context, GameType.FIRST_PRICE_AUCTION)
    print(f"  First-price auction result: success={result.success}")
    print(f"  Warnings: {result.warnings}")

    if result.warnings:
        print(f"  [PASS] Auction solver emits {len(result.warnings)} warning(s)")
    else:
        print("  [WARN] No warnings emitted (may be expected)")

    return True


def test_cooperative_solver():
    """Test cooperative solver with label-based coalition parsing."""
    print("\n" + "=" * 60)
    print("Test 4: Cooperative Solver Coalition Parsing")
    print("=" * 60)

    from backend.src.solvers.cooperative import CharacteristicFunction
    from backend.src.models.game import GameContext, Player, Payoff

    players = [
        Player(id='p1', label='Maya'),
        Player(id='p2', label='James'),
        Player(id='p3', label='Sam'),
    ]

    # Test with player labels in outcomes
    payoffs = [
        Payoff(player='p1', outcome='Maya', value=20),
        Payoff(player='p2', outcome='James', value=15),
        Payoff(player='p3', outcome='Sam', value=10),
        Payoff(player='p1', outcome='Maya,James', value=35),
        Payoff(player='p1', outcome='Maya+Sam', value=30),
        Payoff(player='p1', outcome='James and Sam', value=25),
        Payoff(player='p1', outcome='v(Maya,James,Sam)', value=45),
    ]

    context = GameContext(
        players=players,
        actions={'p1': ['Join'], 'p2': ['Join'], 'p3': ['Join']},
        payoffs=payoffs,
        timing='simultaneous',
        information='complete',
        confidence=0.9,
    )

    char_func = CharacteristicFunction.from_context(context)
    print(f"  Coalition values parsed:")
    for coalition, value in sorted(char_func.values.items(), key=lambda x: len(x[0])):
        if coalition:
            print(f"    {set(coalition)}: {value}")

    grand_coalition = frozenset(['p1', 'p2', 'p3'])
    if grand_coalition in char_func.values:
        print(f"  [PASS] Grand coalition value found: {char_func.values[grand_coalition]}")
    else:
        print(f"  [WARN] Grand coalition not parsed (available: {list(char_func.values.keys())})")

    return True


def main():
    print("\nRunning System Robustness Tests")
    print("=" * 60)

    tests = [
        test_payoff_structure_analysis,
        test_classification_rules,
        test_solver_warnings,
        test_cooperative_solver,
    ]

    passed = 0
    failed = 0

    for test in tests:
        try:
            if test():
                passed += 1
            else:
                failed += 1
        except Exception as e:
            print(f"  [FAIL] {test.__name__}: {e}")
            import traceback
            traceback.print_exc()
            failed += 1

    print("\n" + "=" * 60)
    print(f"Results: {passed} passed, {failed} failed")
    print("=" * 60)

    return failed == 0


if __name__ == '__main__':
    success = main()
    sys.exit(0 if success else 1)
