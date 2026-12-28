"""
Game Theory Classification Rules and Solver Router.

This module contains:
- ClassificationRule: Individual check functions for game classification
- SolverRouter: Routes games to appropriate solvers based on type
- Check functions for identifying game characteristics
- Priority-based classification logic
"""

import re
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Set, Tuple

from .definitions import (
    GAME_CHARACTERISTICS,
    GameCharacteristics,
    GameType,
    Information,
    SolutionConcept,
    Timing,
    get_all_keywords,
    get_game_characteristics,
)


@dataclass
class ClassificationResult:
    """
    Result of game classification.
    
    Attributes:
        game_type: The identified game type
        confidence: Confidence score (0.0-1.0)
        matched_keywords: Keywords that matched
        matched_features: Structural features that matched
        reasoning: Human-readable explanation
    """
    game_type: GameType
    confidence: float
    matched_keywords: List[str]
    matched_features: List[str]
    reasoning: str


@dataclass 
class ClassificationRule:
    """
    A rule for classifying games.
    
    Attributes:
        name: Rule name for debugging
        priority: Higher priority rules are checked first
        check_fn: Function that checks if rule matches
        game_types: Game types this rule can identify
    """
    name: str
    priority: int
    check_fn: Callable[[dict], Optional[Tuple[GameType, float, str]]]
    game_types: Set[GameType]


class SolverRouter:
    """
    Routes classified games to appropriate solvers.
    
    The SolverRouter determines which solution algorithm to use
    based on the game type and characteristics.
    
    Usage:
        router = SolverRouter()
        solver_info = router.get_solver(GameType.PRISONERS_DILEMMA)
        # solver_info contains solver name and required concepts
    """
    
    # Mapping of solution concepts to solver names
    SOLVER_MAP: Dict[SolutionConcept, str] = {
        SolutionConcept.NASH_EQUILIBRIUM: "nash_solver",
        SolutionConcept.SUBGAME_PERFECT: "backward_induction_solver",
        SolutionConcept.BAYESIAN_NASH: "bayesian_solver",
        SolutionConcept.CORRELATED: "correlated_solver",
        SolutionConcept.NASH_BARGAINING_SOLUTION: "bargaining_solver",
        SolutionConcept.DOMINANT_STRATEGY: "dominant_strategy_solver",
        SolutionConcept.MIXED_STRATEGY: "mixed_strategy_solver",
        SolutionConcept.TREMBLING_HAND: "trembling_hand_solver",
    }
    
    def __init__(self):
        """Initialize the solver router."""
        self._solver_cache: Dict[GameType, dict] = {}
    
    def get_solver(self, game_type: GameType) -> dict:
        """
        Get solver information for a game type.
        
        Args:
            game_type: The classified game type
            
        Returns:
            Dictionary with:
                - solver_name: Primary solver to use
                - solution_concepts: List of applicable concepts
                - fallback_solver: Backup solver if primary fails
                - requires_sequential: Whether backward induction needed
                - requires_bayesian: Whether beliefs need updating
        """
        if game_type in self._solver_cache:
            return self._solver_cache[game_type]
        
        chars = get_game_characteristics(game_type)
        primary_concept = chars.solution_concepts[0]
        
        result = {
            "solver_name": self.SOLVER_MAP.get(primary_concept, "nash_solver"),
            "solution_concepts": [c.value for c in chars.solution_concepts],
            "fallback_solver": "llm_fallback_solver",
            "requires_sequential": chars.timing == Timing.SEQUENTIAL,
            "requires_bayesian": chars.information == Information.INCOMPLETE,
            "is_zero_sum": chars.is_zero_sum,
            "has_dominant_strategy": chars.has_dominant_strategy,
        }
        
        self._solver_cache[game_type] = result
        return result
    
    def get_primary_solver_name(self, game_type: GameType) -> str:
        """
        Get just the primary solver name.
        
        Args:
            game_type: The classified game type
            
        Returns:
            String name of the primary solver
        """
        return self.get_solver(game_type)["solver_name"]
    
    def get_solution_concepts(self, game_type: GameType) -> List[str]:
        """
        Get list of applicable solution concepts.
        
        Args:
            game_type: The classified game type
            
        Returns:
            List of solution concept names
        """
        return self.get_solver(game_type)["solution_concepts"]
    
    def should_use_backward_induction(self, game_type: GameType) -> bool:
        """
        Check if game requires backward induction.
        
        Args:
            game_type: The classified game type
            
        Returns:
            True if backward induction is needed
        """
        return self.get_solver(game_type)["requires_sequential"]
    
    def should_use_bayesian_updating(self, game_type: GameType) -> bool:
        """
        Check if game requires Bayesian belief updating.
        
        Args:
            game_type: The classified game type
            
        Returns:
            True if Bayesian updating is needed
        """
        return self.get_solver(game_type)["requires_bayesian"]


# ============================================================================
# CHECK FUNCTIONS
# ============================================================================

def check_has_outside_options(context: dict) -> bool:
    """
    Check if scenario has outside options/BATNA.
    
    Args:
        context: Game context dictionary with keys like 'outside_options'
        
    Returns:
        True if outside options are present
    """
    outside_options = context.get("outside_options")
    if outside_options is None:
        return False
    if isinstance(outside_options, dict):
        return len(outside_options) > 0
    return False


def check_is_sequential(context: dict) -> bool:
    """
    Check if game has sequential timing.
    
    Args:
        context: Game context dictionary with 'timing' key
        
    Returns:
        True if timing is sequential
    """
    return context.get("timing", "").lower() == "sequential"


def check_is_simultaneous(context: dict) -> bool:
    """
    Check if game has simultaneous timing.
    
    Args:
        context: Game context dictionary with 'timing' key
        
    Returns:
        True if timing is simultaneous
    """
    return context.get("timing", "").lower() == "simultaneous"


def check_is_repeated(context: dict) -> bool:
    """
    Check if game is repeated.
    
    Args:
        context: Game context dictionary with 'timing' key
        
    Returns:
        True if timing is repeated
    """
    return context.get("timing", "").lower() == "repeated"


def check_has_incomplete_info(context: dict) -> bool:
    """
    Check if game has incomplete information.
    
    Args:
        context: Game context dictionary with 'information' key
        
    Returns:
        True if information is incomplete or asymmetric
    """
    info = context.get("information", "").lower()
    return info in ["incomplete", "asymmetric"]


def check_is_two_player(context: dict) -> bool:
    """
    Check if game has exactly two players.
    
    Args:
        context: Game context dictionary with 'players' key
        
    Returns:
        True if exactly 2 players
    """
    players = context.get("players", [])
    return len(players) == 2


def check_is_multiplayer(context: dict) -> bool:
    """
    Check if game has more than two players.
    
    Args:
        context: Game context dictionary with 'players' key
        
    Returns:
        True if more than 2 players
    """
    players = context.get("players", [])
    return len(players) > 2


def check_has_binary_actions(context: dict) -> bool:
    """
    Check if players have exactly 2 actions each.
    
    Args:
        context: Game context dictionary with 'actions' key
        
    Returns:
        True if all players have exactly 2 actions
    """
    actions = context.get("actions", {})
    if not actions:
        return False
    return all(len(acts) == 2 for acts in actions.values())


def extract_keywords_from_scenario(scenario: str) -> Set[str]:
    """
    Extract keywords from natural language scenario.
    
    Args:
        scenario: Natural language scenario text
        
    Returns:
        Set of lowercase keywords found
    """
    if not scenario:
        return set()
    
    scenario_lower = scenario.lower()
    all_keywords = get_all_keywords()
    found = set()
    
    for keyword in all_keywords.keys():
        # Use word boundaries for single-word keywords to avoid substring false positives
        # (e.g., "coordinate" should not match inside "incoordinate")
        if ' ' in keyword:
            # Multi-word keyword: use simple substring match
            if keyword in scenario_lower:
                found.add(keyword)
        else:
            # Single-word keyword: use word-start boundary + optional plural/verb suffix
            # This matches "coalition" in "coalitions", "cooperate" in "cooperating", etc.
            if re.search(r'\b' + re.escape(keyword) + r'(?:s|ed|ing|er|es)?\b', scenario_lower):
                found.add(keyword)
    
    return found


def calculate_keyword_score(
    scenario: str, 
    game_type: GameType
) -> Tuple[float, List[str]]:
    """
    Calculate keyword match score for a game type.
    
    Args:
        scenario: Natural language scenario text
        game_type: Game type to check against
        
    Returns:
        Tuple of (score, list of matched keywords)
    """
    chars = get_game_characteristics(game_type)
    scenario_keywords = extract_keywords_from_scenario(scenario)
    
    if not chars.keywords:
        return 0.0, []
    
    matched = list(scenario_keywords.intersection(chars.keywords))
    score = len(matched) / len(chars.keywords)
    
    return score, matched


def match_structural_features(
    context: dict, 
    game_type: GameType
) -> Tuple[float, List[str]]:
    """
    Match structural features of context to game type characteristics.
    
    Args:
        context: Game context dictionary
        game_type: Game type to check against
        
    Returns:
        Tuple of (score, list of matched features)
    """
    chars = get_game_characteristics(game_type)
    matched_features = []
    total_checks = 0
    matches = 0
    
    # Check timing
    total_checks += 1
    context_timing = context.get("timing", "").lower()
    if context_timing == chars.timing.value:
        matches += 1
        matched_features.append(f"timing:{context_timing}")
    
    # Check information structure
    total_checks += 1
    context_info = context.get("information", "").lower()
    if context_info == chars.information.value:
        matches += 1
        matched_features.append(f"information:{context_info}")
    
    # Check player count
    total_checks += 1
    players = context.get("players", [])
    num_players = len(players)
    if chars.num_players[0] <= num_players <= chars.num_players[1]:
        matches += 1
        matched_features.append(f"players:{num_players}")
    
    # Check for outside options (bargaining indicator)
    if check_has_outside_options(context):
        if "bargain" in chars.name.lower() or game_type in [
            GameType.NASH_BARGAINING, 
            GameType.ULTIMATUM_GAME,
            GameType.ALTERNATING_OFFERS,
            GameType.KALAI_SMORODINSKY,
        ]:
            matches += 1
            matched_features.append("has_outside_options")
        total_checks += 1
    
    # Check for binary actions (2x2 game indicator)
    if check_has_binary_actions(context) and check_is_two_player(context):
        classic_2x2 = [
            GameType.PRISONERS_DILEMMA, GameType.CHICKEN, 
            GameType.STAG_HUNT, GameType.BATTLE_OF_SEXES,
            GameType.MATCHING_PENNIES, GameType.DEADLOCK,
            GameType.HARMONY, GameType.COORDINATION,
        ]
        if game_type in classic_2x2:
            matches += 1
            matched_features.append("is_2x2_game")
        total_checks += 1
    
    score = matches / total_checks if total_checks > 0 else 0.0
    return score, matched_features


# ============================================================================
# CLASSIFICATION RULES
# ============================================================================

# Phrases that make an offer final. Without one, two sides who name their limits are negotiating.
ULTIMATUM_CUES = ("take it or leave it", "final offer", "accept or reject", "one chance", "ultimatum")


def ultimatum_cue(scenario: str) -> Optional[str]:
    """The phrase that says an offer is final, or None."""
    text = (scenario or "").lower().replace("-", " ")
    return next((cue for cue in ULTIMATUM_CUES if cue in text), None)


def rule_bargaining_with_batna(context: dict) -> Optional[Tuple[GameType, float, str]]:
    """
    Rule: Two-player negotiation with outside options -> Nash Bargaining or Alternating Offers.

    Nash Bargaining: Simultaneous or single-round negotiation with BATNAs.
    Alternating Offers: Sequential multi-round negotiation with time pressure.

    Args:
        context: Game context dictionary

    Returns:
        Classification result or None if rule doesn't match
    """
    if not check_is_two_player(context):
        return None
    if not check_has_outside_options(context) and not context.get("price_negotiation"):
        return None

    scenario = context.get("raw_scenario", "").lower()
    keywords = extract_keywords_from_scenario(scenario)

    bargaining_keywords = {"negotiate", "bargain", "split", "offer", "deal", "salary", "batna"}
    matched = keywords.intersection(bargaining_keywords)
    # The parser fills outside_options for many non-bargaining games (auctions, entry,
    # 2x2 dilemmas), so an outside option alone is not evidence of a negotiation.
    # A buyer's and a seller's limit are, unless one side makes a final offer.
    if (
        not matched
        and not re.search(r"\b(negotiat\w*|bargain\w*|haggl\w*|counter-?offer)", scenario)
        and (not context.get("price_negotiation") or ultimatum_cue(scenario))
    ):
        return None
    evidence = f"Matched: {', '.join(sorted(matched))}" if matched else "Both sides have a limit"

    # Check for sequential/alternating offers indicators
    sequential_indicators = [
        "take turns", "back and forth", "counter offer", "counter-offer",
        "rounds of", "multiple rounds", "sequential", "they offer", "i counter",
        "alternating", "rubinstein", "discount", "patience", "time pressure"
    ]
    is_sequential = check_is_sequential(context)
    seq_keyword_match = any(ind in scenario for ind in sequential_indicators)

    # Distinguish between Nash bargaining and alternating offers
    if is_sequential and seq_keyword_match:
        return (
            GameType.ALTERNATING_OFFERS,
            0.85,
            f"Sequential bargaining with BATNA and counter-offers. {evidence}"
        )

    # Default to Nash bargaining for simultaneous or single-shot
    return (
        GameType.NASH_BARGAINING,
        0.85,
        f"Two-player negotiation with outside options. {evidence}"
    )


def rule_ultimatum_pattern(context: dict) -> Optional[Tuple[GameType, float, str]]:
    """
    Rule: Take-it-or-leave-it offer structure -> Ultimatum Game.
    
    Args:
        context: Game context dictionary
        
    Returns:
        Classification result or None if rule doesn't match
    """
    if not check_is_sequential(context):
        return None
    if not check_is_two_player(context):
        return None
    
    cue = ultimatum_cue(context.get("raw_scenario", ""))
    if cue is None:
        return None
    return (
        GameType.ULTIMATUM_GAME,
        0.90,
        f"Take-it-or-leave-it offer pattern detected: '{cue}'"
    )


def _extract_2x2_matrices(context: dict) -> Optional[Tuple[List[List[float]], List[List[float]]]]:
    """
    Build complete 2x2 payoff matrices (u1, u2) from action-profile outcomes like "Help, Skip".

    Returns None unless both players have exactly 2 actions and all 8 cells are filled.
    u1[i][j] / u2[i][j] = payoffs when player 1 plays action i and player 2 plays action j.
    """
    from backend.src.solvers.payoff_matrix import PayoffMatrix  # lazy: solvers import game_theory

    players = context.get("players") or []
    actions = context.get("actions") or {}
    if len(players) != 2:
        return None
    pids = [p.get("id") if isinstance(p, dict) else getattr(p, "id", None) for p in players]
    a0, a1 = actions.get(pids[0]) or [], actions.get(pids[1]) or []
    if len(a0) != 2 or len(a1) != 2:
        return None

    cells: List[List[List[Optional[float]]]] = [[[None, None], [None, None]] for _ in range(2)]
    for pf in context.get("payoffs") or []:
        player = pf.get("player") if isinstance(pf, dict) else getattr(pf, "player", None)
        outcome = pf.get("outcome") if isinstance(pf, dict) else getattr(pf, "outcome", "")
        value = pf.get("value") if isinstance(pf, dict) else getattr(pf, "value", None)
        if player not in pids or not isinstance(value, (int, float)):
            continue
        idx = PayoffMatrix._outcome_to_indices(outcome or "", a0, a1, 2, 2)
        if idx is None:
            continue
        cells[pids.index(player)][idx[0]][idx[1]] = float(value)

    if any(v is None for m in cells for row in m for v in row):
        return None
    return cells[0], cells[1]


def _classify_2x2_matrix(u1: List[List[float]], u2: List[List[float]]) -> Optional[str]:
    """
    Classify a complete 2x2 game by its ordinal payoff structure.

    Symmetric games are labelled via T/R/P/S, where "cooperate" is the action whose
    mutual outcome pays more (R) and "defect" the other (P):
      PD T>R>P>S, Chicken T>R & S>P, Stag Hunt R>T>=P>S, Coordination R>P>T,
      Harmony R>=T & S>=P (cooperating is dominant).
    Asymmetric games: zero-sum without pure equilibrium -> matching pennies;
    two pure equilibria -> battle of the sexes (players disagree) or coordination.

    Asymmetric games without a pure equilibrium that are not zero-sum -> "outguessing".

    Returns "pd", "chicken", "stag_hunt", "coordination", "harmony",
    "battle_of_sexes", "matching_pennies", "outguessing", or None.
    """
    symmetric = all(u1[i][j] == u2[j][i] for i in range(2) for j in range(2))
    if symmetric:
        if u1[0][0] == u1[1][1]:
            # Equal payoff on both matches: pure coordination when mismatching is worse for
            # both; anti-coordination (two asymmetric equilibria, like Chicken) when better
            on, off = u1[0][0], (u1[0][1], u1[1][0])
            if all(x < on for x in off):
                return "coordination"
            if all(x > on for x in off):
                return "chicken"
            return None
        c = 0 if u1[0][0] > u1[1][1] else 1
        d = 1 - c
        R, P, T, S = u1[c][c], u1[d][d], u1[d][c], u1[c][d]
        if T > R and P > S:
            return "pd"
        if T > R and S > P:
            return "chicken"
        if R > T and P > S:
            return "stag_hunt" if T >= P else "coordination"
        if R >= T and S >= P and (R > T or S > P):
            return "harmony"
        return None

    pure_ne = [
        (i, j) for i in range(2) for j in range(2)
        if u1[i][j] >= u1[1 - i][j] and u2[i][j] >= u2[i][1 - j]
    ]
    sums = {u1[i][j] + u2[i][j] for i in range(2) for j in range(2)}
    if len(sums) == 1 and not pure_ne:
        return "matching_pennies"
    if not pure_ne:
        # No stable pure choice but not zero-sum: an inspection-style game (comply or not vs.
        # check or not), solved by mixing like matching pennies
        return "outguessing"
    if len(pure_ne) == 2:
        (i1, j1), (i2, j2) = pure_ne
        p1_prefers_first = u1[i1][j1] > u1[i2][j2]
        p2_prefers_first = u2[i1][j1] > u2[i2][j2]
        if p1_prefers_first != p2_prefers_first and u1[i1][j1] != u1[i2][j2] and u2[i1][j1] != u2[i2][j2]:
            return "battle_of_sexes"
        return "coordination"
    return None


_MATRIX_KIND_TO_TYPE = {
    "pd": (GameType.PRISONERS_DILEMMA, 0.92, "T > R > P > S: defecting dominates, mutual defection is the equilibrium"),
    "chicken": (GameType.CHICKEN, 0.90, "T > R and S > P: mutual aggression is the worst outcome"),
    "stag_hunt": (GameType.STAG_HUNT, 0.90, "R > T >= P > S: mutual cooperation is best but risky"),
    "coordination": (GameType.COORDINATION, 0.85, "Two pure equilibria that both players rank the same way"),
    "harmony": (GameType.HARMONY, 0.90, "Cooperating is dominant and mutual cooperation is best (no dilemma)"),
    "battle_of_sexes": (GameType.BATTLE_OF_SEXES, 0.88, "Two pure equilibria with conflicting preferences"),
    "matching_pennies": (GameType.MATCHING_PENNIES, 0.88, "Zero-sum with no pure equilibrium"),
    "outguessing": (
        GameType.MATCHING_PENNIES, 0.82,
        "No stable single choice: each side does best by keeping the other guessing "
        "(like an inspector deciding whether to check and someone deciding whether to comply)",
    ),
}


_REPETITION_PATTERNS = [
    r"indefinitely",
    r"repeated(ly)?",
    r"every (single )?(day|week|month|year|weekend|round|quarter|season)",
    r"every (morning|evening|night|monday|tuesday|wednesday|thursday|friday|saturday|sunday)",
    r"(day|week|month|year) after (day|week|month|year)",
    r"for as long as",
    r"long[- ]term",
    r"ongoing relationship",
    r"future (interaction|round|game)",
    r"over (time|years|months)",
    r"again and again",
    r"multiple rounds",
    r"for the foreseeable future",
    r"will continue",
    r"continuing",
    r"iterated",
    r"series of",
    r"(daily|weekly|monthly|yearly)",
]


def _repetition_signals(scenario: str) -> List[str]:
    """Textual signals that the same stage game is played repeatedly."""
    return [p for p in _REPETITION_PATTERNS if re.search(p, scenario)]


def _matrix_kind(context: dict) -> Optional[str]:
    """Ordinal kind of a complete 2x2 payoff matrix, or None if there is no complete matrix."""
    matrices = _extract_2x2_matrices(context)
    return _classify_2x2_matrix(*matrices) if matrices is not None else None


def rule_2x2_payoff_matrix(context: dict) -> Optional[Tuple[GameType, float, str]]:
    """
    Rule: 2-player, 2-action game with a complete payoff matrix -> classify by ordinal
    payoff structure (independent of scenario wording).

    Runs before the text rules: a fully specified matrix is stronger evidence than keywords
    such as "partnership" or an outside option the parser filled in. A repeated Prisoner's
    Dilemma is left to the repeated-game rules, which pick the strategy variant.
    """
    if not check_is_two_player(context):
        return None
    if not (check_is_simultaneous(context) or check_is_repeated(context)):
        return None
    matrices = _extract_2x2_matrices(context)
    if matrices is None:
        return None
    kind = _classify_2x2_matrix(*matrices)
    if kind is None:
        return None
    repeated = check_is_repeated(context) or bool(
        _repetition_signals(context.get("raw_scenario", "").lower())
    )
    if kind == "pd" and repeated:
        return None
    game_type, confidence, reason = _MATRIX_KIND_TO_TYPE[kind]
    if repeated:
        reason += " (played repeatedly; analyzed through its stage game)"
    return (game_type, confidence, f"Payoff matrix structure: {reason}")


def _analyze_payoff_structure(context: dict) -> Optional[str]:
    """
    Analyze payoff structure to distinguish between 2x2 game types.

    Game type orderings (T=Temptation, R=Reward, P=Punishment, S=Sucker):
    - PD:        T > R > P > S (defection dominates, mutual cooperation better than mutual defection)
    - Stag Hunt: R > T > P > S (mutual cooperation is best but risky)
    - Chicken:   T > R > S > P (mutual defection is WORST outcome)
    - Harmony:   R > T > S > P and R > S (both prefer cooperation, no dilemma)

    Returns: "pd", "stag_hunt", "chicken", "harmony", or None if structure unclear.
    """
    payoffs = context.get("payoffs", [])
    if not payoffs or len(payoffs) < 4:
        return None

    # Exact matrix from action-profile outcomes ("Help, Skip") beats phrase heuristics
    matrices = _extract_2x2_matrices(context)
    if matrices is not None:
        kind = _classify_2x2_matrix(*matrices)
        if kind in ("pd", "stag_hunt", "chicken", "harmony"):
            return kind

    # Try to extract payoff values by outcome pattern
    # Look for cooperation/defection language in outcomes
    coop_patterns = ["both help", "both cooperate", "mutual coop", "together", "both high",
                    "both maintain", "both show", "both work"]
    defect_patterns = ["both skip", "both defect", "neither", "both low", "both cut",
                      "both fight", "price war", "mutual defect", "both flake"]

    # Asymmetric outcome patterns
    # T (temptation): defector in asymmetric outcome - gets the benefit
    tempt_indicators = ["skipper", "defector", "free", "bail", "cheat", "cutter", "gains",
                       "one cut", "one defect", "market share"]
    # S (sucker): cooperator in asymmetric outcome - left alone / exploited
    sucker_indicators = ["helper", "alone", "left", "stuck", "exhausted", "maintains",
                        "wasted", "exploited", "stood up"]

    values_by_type: dict = {"R": [], "P": [], "T": [], "S": []}
    asymmetric_values: list = []

    for pf in payoffs:
        # Handle both dict and Payoff object
        outcome = getattr(pf, "outcome", "") if hasattr(pf, "outcome") else pf.get("outcome", "")
        value = getattr(pf, "value", 0) if hasattr(pf, "value") else pf.get("value", 0)
        outcome = (outcome or "").lower()

        if any(p in outcome for p in coop_patterns):
            values_by_type["R"].append(value)
        elif any(p in outcome for p in defect_patterns):
            values_by_type["P"].append(value)
        else:
            # Check for asymmetric outcomes
            has_tempt = any(t in outcome for t in tempt_indicators)
            has_sucker = any(s in outcome for s in sucker_indicators)

            if has_tempt:
                values_by_type["T"].append(value)
            elif has_sucker:
                values_by_type["S"].append(value)
            elif has_tempt or has_sucker:
                asymmetric_values.append(value)

    # For remaining asymmetric outcomes, higher value = T, lower value = S
    if len(asymmetric_values) >= 2 and (not values_by_type["T"] or not values_by_type["S"]):
        sorted_vals = sorted(asymmetric_values, reverse=True)
        mid = len(sorted_vals) // 2
        if not values_by_type["T"]:
            values_by_type["T"].extend(sorted_vals[:mid])
        if not values_by_type["S"]:
            values_by_type["S"].extend(sorted_vals[mid:])

    # Calculate averages for comparison
    def avg(lst):
        return sum(lst) / len(lst) if lst else None

    R = avg(values_by_type["R"])
    P = avg(values_by_type["P"])
    T = avg(values_by_type["T"])
    S = avg(values_by_type["S"])

    # Determine game type based on ordinal relationships
    if R is not None and T is not None and P is not None and S is not None:
        # Full TRPS available - check ordering

        # Chicken: T > R > S > P (mutual defection worst)
        if T > R and R > S and S > P:
            return "chicken"

        # PD: T > R > P > S (defection dominates)
        if T > R and R > P and P > S:
            return "pd"

        # Stag Hunt: R > T > P > S (mutual cooperation best)
        if R > T and T > P and P > S:
            return "stag_hunt"

        # Harmony: R > T and S > P (cooperation dominates)
        if R > T and S > P:
            return "harmony"

    # Partial information - use what we have
    if R is not None and T is not None:
        if T > R:
            # Could be PD or Chicken
            if P is not None and S is not None:
                if S > P:
                    return "chicken"
                else:
                    return "pd"
            return "pd"  # Default when P vs S unknown
        elif R > T:
            return "stag_hunt"

    # Check for Chicken pattern: mutual defection worst (P is minimum)
    if P is not None and S is not None and T is not None:
        all_vals = [v for v in [R, P, T, S] if v is not None]
        if all_vals and P == min(all_vals):
            return "chicken"

    return None


def rule_prisoners_dilemma_pattern(context: dict) -> Optional[Tuple[GameType, float, str]]:
    """
    Rule: Cooperate/defect with temptation to defect -> Prisoner's Dilemma.

    PD is characterized by T > R > P > S ordering where defection dominates.
    Stag Hunt has R > T > P > S where mutual cooperation is best but risky.

    Args:
        context: Game context dictionary

    Returns:
        Classification result or None if rule doesn't match
    """
    if not check_is_simultaneous(context):
        return None
    if not check_is_two_player(context):
        return None

    scenario = context.get("raw_scenario", "").lower()

    pd_keywords = {"cooperate", "defect", "betray", "confess", "silent", "free rider", "free-ride"}
    matched = extract_keywords_from_scenario(scenario).intersection(pd_keywords)

    # Check for Stag Hunt indicators first (risky cooperation language)
    stag_indicators = ["trust", "risky", "safe option", "safe choice", "risk averse",
                       "uncertain", "might not", "if they don't"]
    stag_count = sum(1 for ind in stag_indicators if ind in scenario)

    # Analyze payoff structure if available
    payoff_type = _analyze_payoff_structure(context)

    if len(matched) >= 2:
        # If payoff structure clearly indicates stag hunt, defer to coordination rule
        if payoff_type == "stag_hunt" or stag_count >= 2:
            return None  # Let coordination rule handle it

        confidence = 0.80
        if payoff_type == "pd":
            confidence = 0.90  # Higher confidence when payoff structure confirms

        return (
            GameType.PRISONERS_DILEMMA,
            confidence,
            f"Cooperation/defection pattern with: {list(matched)}"
        )

    # Check for structural pattern: both better if cooperate, but tempted to defect
    if "both" in scenario and ("better" in scenario or "worse" in scenario):
        if "tempt" in scenario or "cheat" in scenario or "defect" in scenario:
            return (
                GameType.PRISONERS_DILEMMA,
                0.70,
                "Structural pattern: mutual benefit from cooperation with defection temptation"
            )

    return None


def rule_coordination_pattern(context: dict) -> Optional[Tuple[GameType, float, str]]:
    """
    Rule: Need to coordinate on same action -> Coordination or Stag Hunt.

    Stag Hunt: Cooperation is best (R > T) but risky if partner defects.
    Distinguishes from PD where defection dominates.

    Args:
        context: Game context dictionary

    Returns:
        Classification result or None if rule doesn't match
    """
    if not check_is_simultaneous(context):
        return None
    if not check_is_two_player(context):
        return None

    scenario = context.get("raw_scenario", "").lower()

    # Check for stag hunt (risky coordination)
    # Explicit keywords
    stag_keywords = {"stag", "hare", "hunt", "risky", "safe choice", "safe option"}
    stag_matched = [kw for kw in stag_keywords if kw in scenario]

    # Extended stag hunt indicators: cooperation is best but requires trust/risk
    stag_indicators = [
        "trust", "risk", "uncertain", "might not", "if they don't",
        "both benefit most", "best outcome together", "mutual gain",
        "payoff-dominant", "risk-dominant", "safe alternative"
    ]
    stag_indicator_count = sum(1 for ind in stag_indicators if ind in scenario)

    # Check payoff structure
    payoff_type = _analyze_payoff_structure(context)

    if len(stag_matched) >= 2 or (stag_indicator_count >= 2 and payoff_type == "stag_hunt"):
        confidence = 0.85
        if payoff_type == "stag_hunt":
            confidence = 0.92  # Higher confidence when structure confirms
        return (
            GameType.STAG_HUNT,
            confidence,
            f"Risky coordination (stag hunt) pattern detected: {stag_matched or stag_indicators[:2]}"
        )

    # Single stag indicator + PD-like language could still be stag hunt if structure confirms
    if stag_indicator_count >= 1 and payoff_type == "stag_hunt":
        return (
            GameType.STAG_HUNT,
            0.75,
            "Payoff structure indicates stag hunt (R > T): mutual cooperation is best but risky"
        )

    # Check for battle of sexes (asymmetric preferences)
    bos_patterns = ["prefer different", "my preference", "your preference", "compromise",
                    "disagree on", "different favorite", "each prefers"]
    if any(p in scenario for p in bos_patterns):
        return (
            GameType.BATTLE_OF_SEXES,
            0.75,
            "Coordination with asymmetric preferences detected"
        )

    # Generic coordination
    coord_keywords = {"coordinate", "same", "align", "synchronize", "match", "standard"}
    matched = extract_keywords_from_scenario(scenario).intersection(coord_keywords)
    if len(matched) >= 2:
        return (
            GameType.COORDINATION,
            0.70,
            f"Pure coordination pattern with: {list(matched)}"
        )

    return None


def rule_repeated_game_pattern(context: dict) -> Optional[Tuple[GameType, float, str]]:
    """
    Rule: Multiple rounds/interactions -> Repeated game variant.
    
    Args:
        context: Game context dictionary
        
    Returns:
        Classification result or None if rule doesn't match
    """
    if not check_is_repeated(context):
        return None
    if _matrix_kind(context) not in (None, "pd"):
        return None

    scenario = context.get("raw_scenario", "").lower()

    # Check for specific repeated game strategies
    if "grim" in scenario or "trigger" in scenario or "punish forever" in scenario:
        return (
            GameType.GRIM_TRIGGER,
            0.85,
            "Grim trigger strategy pattern detected"
        )
    
    if "tit for tat" in scenario or "tit-for-tat" in scenario:
        if "forgiv" in scenario:
            return (
                GameType.FORGIVING_TIT_FOR_TAT,
                0.90,
                "Forgiving tit-for-tat strategy detected"
            )
        return (
            GameType.TIT_FOR_TAT,
            0.90,
            "Tit-for-tat strategy detected"
        )
    
    # Default to repeated PD only if cooperation/defection language is present
    pd_indicators = {"cooperate", "defect", "betray", "trust", "cheat", "confess", "silent"}
    if any(kw in scenario for kw in pd_indicators):
        return (
            GameType.REPEATED_PRISONERS_DILEMMA,
            0.60,
            "Repeated interaction with cooperation/defection language"
        )

    # Generic repeated game — still default to repeated PD but at lower confidence
    return (
        GameType.REPEATED_PRISONERS_DILEMMA,
        0.45,
        "Repeated interaction pattern - defaulting to repeated PD (low confidence)"
    )


def rule_divide_dollar_pattern(context: dict) -> Optional[Tuple[GameType, float, str]]:
    """
    Rule: Divide-the-dollar game - splitting a fixed sum with proposals.

    Key characteristics:
    - Fixed amount to be divided (e.g., $100, a pot, a prize)
    - Each player proposes/claims a portion
    - If claims exceed the total, both/all get zero
    - No bargaining or negotiation - just simultaneous claims

    Distinct from:
    - Nash Bargaining: involves outside options and utility functions
    - Coordination: focuses on matching actions, not dividing resources

    Args:
        context: Game context dictionary

    Returns:
        Classification result or None if rule doesn't match
    """
    if not check_is_two_player(context):
        return None

    scenario = context.get("raw_scenario", "").lower()


    # Divide dollar patterns
    divide_patterns = [
        r"split(ting)? (the |a )?\$?\d+",
        r"divide (the |a )?\$?\d+",
        r"(each |both )?(propose|claim|demand)",
        r"(sum|total|claims?) (exceed|greater|more than)",
        r"neither gets (anything|nothing|zero)",
        r"both get (zero|nothing|0)",
        r"fixed (amount|sum|pot)",
        r"gift card",
        r"if.*(sum|total|claims).*(exceed|over)",
    ]

    matches = [p for p in divide_patterns if re.search(p, scenario)]

    # Also check for negative indicators - NOT divide dollar
    bargaining_indicators = ["negotiate", "outside option", "batna", "utility", "counter"]
    has_bargaining = any(ind in scenario for ind in bargaining_indicators)

    if len(matches) >= 2 and not has_bargaining:
        return (
            GameType.DIVIDE_DOLLAR,
            0.85,
            f"Divide-the-dollar pattern: {matches[:2]}"
        )

    if len(matches) >= 3:  # Strong match even with some bargaining language
        return (
            GameType.DIVIDE_DOLLAR,
            0.75,
            f"Divide-the-dollar pattern (strong): {matches[:3]}"
        )

    return None


def rule_all_pay_from_scenario(context: dict) -> Optional[Tuple[GameType, float, str]]:
    """
    Rule: All-pay auction detection without explicit 'auction' keyword.

    All-pay characteristics:
    - Multiple players invest/pay/spend effort
    - Costs are sunk regardless of outcome
    - Only one winner gets the prize
    - Examples: contests, lobbying, R&D races, grant competitions

    Args:
        context: Game context dictionary

    Returns:
        Classification result or None if rule doesn't match
    """
    scenario = context.get("raw_scenario", "").lower()


    # All-pay patterns (without "auction" keyword)
    all_pay_patterns = [
        r"(all |everyone )?(invest|pay|spend).*(regardless|lost|sunk)",
        r"(investment|effort|cost)s? (are |is )?(lost|sunk)",
        r"only (one|the winner|winner) (gets|wins|receives)",
        r"contest",
        r"compete for (a |the )?(single|one) (prize|grant|award)",
        r"(best|winning) (proposal|entry|submission)",
        r"lobbying",
        r"r&d race",
        r"patent race",
        r"research grant",
        r"(effort|investment) (wasted|lost) (if|unless|regardless)",
        # plain wording: "whatever we spend is gone whether we win or not"
        r"(spend|spent|pay|paid|invest\w*|put in)\b[^.]*\b(is |are )?(gone|wasted|lost|sunk)\b",
        r"whether (we|they|you|i|it|he|she) (win|wins|won)\b[^.]*\bor (not|lose)|win or lose",
        r"(most|highest|biggest) (spent|spending|effort|budget)|had the most (spent|effort)",
    ]

    matches = [p for p in all_pay_patterns if re.search(p, scenario)]

    # Strong indicators
    strong_indicators = [
        "all pay", "everyone pays", "investments are lost",
        "effort is lost", "regardless of outcome", "sunk cost"
    ]
    strong_match = any(ind in scenario for ind in strong_indicators)

    if len(matches) >= 2 or strong_match:
        confidence = 0.85 if strong_match else 0.75
        return (
            GameType.ALL_PAY_AUCTION,
            confidence,
            f"All-pay auction pattern (contest): {matches[:2] if matches else strong_indicators[:1]}"
        )

    return None


def rule_auction_pattern(context: dict) -> Optional[Tuple[GameType, float, str]]:
    """
    Rule: Bidding/auction structure -> Appropriate auction type.

    Args:
        context: Game context dictionary

    Returns:
        Classification result or None if rule doesn't match
    """
    scenario = context.get("raw_scenario", "").lower()

    # Word boundary: "bid" must not match "forbid", "morbid", "bidirectional"
    if "auction" not in scenario and not re.search(r"\bbid(s|der|ders|ding)?\b", scenario):
        return None

    # Auctions are typically simultaneous (sealed-bid); reject if timing is sequential
    # unless the scenario explicitly mentions "auction" (ascending/descending are sequential)
    if check_is_sequential(context) and "auction" not in scenario:
        return None

    # Check for specific auction types
    if re.search(
        r"second[- ]price|vickrey|second[- ]highest|pays? (only |just )?(above )?the second|\bebay\b|proxy bid",
        scenario,
    ):
        return (
            GameType.SECOND_PRICE_AUCTION,
            0.90,
            "Second-price (Vickrey) auction detected"
        )
    
    if "all pay" in scenario or "everyone pays" in scenario:
        return (
            GameType.ALL_PAY_AUCTION,
            0.85,
            "All-pay auction detected"
        )
    
    if "common value" in scenario or "winner's curse" in scenario:
        return (
            GameType.COMMON_VALUE_AUCTION,
            0.85,
            "Common value auction detected"
        )
    
    # Default to first-price auction
    if "first price" in scenario or "sealed" in scenario or "highest bid" in scenario:
        return (
            GameType.FIRST_PRICE_AUCTION,
            0.80,
            "First-price sealed-bid auction detected"
        )
    
    # Generic auction
    return (
        GameType.FIRST_PRICE_AUCTION,
        0.60,
        "Auction pattern detected - defaulting to first-price"
    )


def rule_signaling_pattern(context: dict) -> Optional[Tuple[GameType, float, str]]:
    """
    Rule: Signaling/screening structure -> Signaling game.
    
    Args:
        context: Game context dictionary
        
    Returns:
        Classification result or None if rule doesn't match
    """
    if not check_has_incomplete_info(context):
        return None
    if not check_is_sequential(context):
        return None
    
    scenario = context.get("raw_scenario", "").lower()
    
    # Job market signaling
    job_keywords = {"education", "degree", "credential", "hire", "wage", "productivity"}
    if any(kw in scenario for kw in job_keywords):
        return (
            GameType.JOB_MARKET_SIGNALING,
            0.85,
            "Job market signaling pattern detected"
        )
    
    # Cheap talk
    if "cheap talk" in scenario or ("message" in scenario and "costless" in scenario):
        return (
            GameType.CHEAP_TALK,
            0.80,
            "Cheap talk signaling detected"
        )
    
    # Generic signaling (beer-quiche style)
    signal_keywords = {"signal", "type", "reveal", "hide", "bluff"}
    matched = extract_keywords_from_scenario(scenario).intersection(signal_keywords)
    if len(matched) >= 2:
        return (
            GameType.BEER_QUICHE,
            0.70,
            f"Signaling game pattern with: {list(matched)}"
        )
    
    return None


def rule_public_goods_pattern(context: dict) -> Optional[Tuple[GameType, float, str]]:
    """
    Rule: Shared resource/contribution structure -> Public goods or commons.
    
    Args:
        context: Game context dictionary
        
    Returns:
        Classification result or None if rule doesn't match
    """
    scenario = context.get("raw_scenario", "").lower()

    # Public goods / commons typically involve 3+ players
    # (2-player shared resource is better modeled as PD or bargaining)
    players = context.get("players", [])
    if len(players) < 3:
        # Allow only if scenario explicitly names the game type
        explicit = any(kw in scenario for kw in ["public good", "public goods", "commons", "volunteer"])
        if not explicit:
            return None

    # Fair-division / coalition questions (cost sharing, Shapley) belong to the coalition rule
    coalition_indicators = [
        "split the cost", "split the $", "divide the", "fair division", "fairly split",
        "fairly divide", "shapley", "coalition", "alliance", "any two of them", "any pair",
        "smaller group", "smaller partnership", "family plan",
    ]
    if any(ind in scenario for ind in coalition_indicators):
        return None

    # Volunteer's dilemma: one contributor suffices, everyone hopes someone else does it
    if "volunteer" in scenario or "step up" in scenario or "bystander" in scenario:
        return (
            GameType.VOLUNTEER_DILEMMA,
            0.85,
            "Volunteer's dilemma pattern detected"
        )

    # Tragedy of commons
    commons_keywords = {"commons", "shared resource", "overuse", "deplete", "fishing", "grazing"}
    if any(kw in scenario for kw in commons_keywords):
        return (
            GameType.TRAGEDY_OF_COMMONS,
            0.85,
            "Tragedy of the commons pattern detected"
        )

    # Public goods: players privately decide whether to fund something everyone shares
    public_keywords = [
        "contribute", "contribution", "public good", "shared pool", "free ride", "free-ride",
        "collective", "chip in", "fund", "maintenance", "bill", "pay",
    ]
    matched = [kw for kw in public_keywords if kw in scenario]
    if len(matched) >= 2:
        return (
            GameType.PUBLIC_GOODS,
            0.85 if len(matched) >= 3 else 0.80,
            f"Public goods pattern with: {matched[:4]}"
        )

    # The parser described a symmetric group payoff rule: a group contribution game
    # even when the wording matched none of the keywords above
    if len(players) >= 3 and isinstance(context.get("group_payoff_rule"), dict):
        return (
            GameType.PUBLIC_GOODS,
            0.80,
            "Group game: payoffs depend on own choice and how many others contribute"
        )

    return None


def rule_sequential_leader_follower(context: dict) -> Optional[Tuple[GameType, float, str]]:
    """
    Rule: Leader-follower structure -> Stackelberg or entry deterrence.
    
    Args:
        context: Game context dictionary
        
    Returns:
        Classification result or None if rule doesn't match
    """
    if not check_is_sequential(context):
        return None
    if not check_is_two_player(context):
        return None
    
    scenario = context.get("raw_scenario", "").lower()
    
    # Entry deterrence: entry-specific wording only ("market" alone appears in pricing,
    # salary and Stackelberg scenarios; "entry" alone matches "entry-level")
    entry_patterns = [
        r"\bentrants?\b", r"\bincumbents?\b", r"\bdeter", r"\bstay(s|ing)? out\b",
        r"\benter(s|ing)? (the |a |this |their )?(\w+ )?market", r"\bmarket entry\b",
    ]
    if any(re.search(p, scenario) for p in entry_patterns):
        return (
            GameType.ENTRY_DETERRENCE,
            0.85,
            "Entry deterrence pattern detected"
        )
    
    # Trust game by structure: the second mover's choices are all about returning part of
    # what was received, or the text pairs giving/investing with a multiplier and a return
    actions = context.get("actions") or {}
    players = context.get("players") or []
    follower_id = (players[1].get("id") if isinstance(players[1], dict) else getattr(players[1], "id", None)) if len(players) > 1 else None
    follower_actions = [a.lower() for a in actions.get(follower_id, [])]
    returns_only = len(follower_actions) >= 2 and all(re.search(r"\b(return|give back|repay|keep)", a) for a in follower_actions)
    trust_text = sum(bool(re.search(p, scenario)) for p in (
        r"\btrust", r"\binvest\w*", r"\b(sends?|gives?|transfers?)\b", r"\breturn\w*",
        r"\b(doubl|tripl|quadrupl|multipli)\w*",
    ))
    if returns_only or trust_text >= 3:
        return (
            GameType.TRUST_GAME,
            0.85,
            "Trust game: the first mover entrusts an amount that grows, the second decides how much to return"
        )

    # Stackelberg
    stack_keywords = {"leader", "follower", "first mover", "commit"}
    if any(kw in scenario for kw in stack_keywords):
        return (
            GameType.STACKELBERG,
            0.80,
            "Stackelberg leader-follower pattern detected"
        )
    
    # Trust game
    trust_keywords = {"trust", "invest", "return", "send", "multiply"}
    matched = extract_keywords_from_scenario(scenario).intersection(trust_keywords)
    if len(matched) >= 2:
        return (
            GameType.TRUST_GAME,
            0.75,
            f"Trust game pattern with: {list(matched)}"
        )

    # Generic leader-follower game: one player moves, the other observes and responds.
    # Solved by backward induction on the (leader action, follower action) payoff tree.
    if check_has_binary_actions(context) and len(context.get("payoffs") or []) >= 4:
        observe_patterns = [
            r"decides? first", r"moves? first", r"goes first", r"\bthen\b",
            r"\bsees?\b", r"\bobserves?\b", r"after (seeing|observing|learning)",
        ]
        observed = [p for p in observe_patterns if re.search(p, scenario)]
        return (
            GameType.STACKELBERG,
            0.85 if len(observed) >= 2 else 0.75,
            "Leader-follower game: the second mover observes the first move (backward induction)"
        )

    return None


def rule_coalition_pattern(context: dict) -> Optional[Tuple[GameType, float, str]]:
    """
    Rule: Coalition/partnership/voting structure -> Cooperative game.

    Detects scenarios involving coalitions, joint ventures, cost sharing,
    subscription sharing, or voting power distribution.

    Args:
        context: Game context dictionary

    Returns:
        Classification result or None if rule doesn't match
    """
    scenario = context.get("raw_scenario", "").lower()

    # Voting game patterns
    voting_keywords = {"vote", "voting", "veto", "majority", "quota", "power index", "ballot"}
    if any(kw in scenario for kw in voting_keywords):
        return (
            GameType.VOTING_GAME,
            0.85,
            "Voting/power distribution pattern detected"
        )

    # Cost sharing patterns - expanded to catch subscription/service sharing
    cost_keywords = [
        "cost sharing", "split cost", "share cost", "allocate cost", "fair cost",
        "split the cost", "divide the cost", "how should they split",
        "share a subscription", "sharing the cost", "split the $"
    ]
    if any(kw in scenario for kw in cost_keywords):
        return (
            GameType.COST_SHARING_GAME,
            0.80,
            "Cost sharing pattern detected"
        )

    # Subscription/service sharing with coalition value structure
    subscription_patterns = [
        "subscription", "family plan", "shared plan", "streaming",
        "coalition value", "v(", "grand coalition", "surplus"
    ]
    subscription_matched = [p for p in subscription_patterns if p in scenario]
    if len(subscription_matched) >= 2:
        # Check if it's asking for Shapley value explicitly
        if "shapley" in scenario:
            return (
                GameType.COALITION_GAME,
                0.90,
                f"Coalition game with explicit Shapley value request: {subscription_matched}"
            )
        return (
            GameType.COST_SHARING_GAME,
            0.80,
            f"Subscription/service sharing pattern: {subscription_matched}"
        )

    # Coalition formation patterns
    coalition_keywords = {
        "coalition", "joint venture", "partnership", "shapley",
        "fair division", "consortium", "alliance", "merge", "pool"
    }
    matched = extract_keywords_from_scenario(scenario).intersection(coalition_keywords)
    if len(matched) >= 1 and "shapley" in scenario:
        # Even one coalition keyword + Shapley is strong signal
        return (
            GameType.COALITION_GAME,
            0.85,
            f"Coalition game with Shapley value: {list(matched)}"
        )
    if len(matched) >= 2:
        return (
            GameType.COALITION_GAME,
            0.75,
            f"Coalition game pattern with: {list(matched)}"
        )

    return None


def rule_centipede_pattern(context: dict) -> Optional[Tuple[GameType, float, str]]:
    """
    Rule: Take-or-pass with growing pot -> Centipede Game.

    Detects scenarios where players alternate between taking a pot
    or passing to grow it further.

    Args:
        context: Game context dictionary

    Returns:
        Classification result or None if rule doesn't match
    """
    if not check_is_sequential(context):
        return None
    if not check_is_two_player(context):
        return None

    scenario = context.get("raw_scenario", "").lower()

    centipede_patterns = [
        "take or pass", "take/pass", "growing pot", "pot grows",
        "continue or stop", "continue/stop", "centipede",
        "pass and the pot", "take the pot"
    ]

    for pattern in centipede_patterns:
        if pattern in scenario:
            return (
                GameType.CENTIPEDE,
                0.85,
                f"Centipede game pattern detected: '{pattern}'"
            )

    return None


def rule_classic_2x2_pattern(context: dict) -> Optional[Tuple[GameType, float, str]]:
    """
    Rule: Detect specific 2x2 game patterns (Chicken, Deadlock, Harmony, Matching Pennies).

    These games have binary actions for both players and specific payoff structures.

    Args:
        context: Game context dictionary

    Returns:
        Classification result or None if rule doesn't match
    """
    if not check_is_simultaneous(context):
        return None
    if not check_is_two_player(context):
        return None
    if not check_has_binary_actions(context):
        return None

    scenario = context.get("raw_scenario", "").lower()

    # Chicken/Hawk-Dove (brinkmanship, collision avoidance)
    chicken_keywords = {
        "chicken", "hawk", "dove", "swerve", "dare",
        "brinkmanship", "collision", "stand firm", "back down"
    }
    if any(kw in scenario for kw in chicken_keywords):
        return (
            GameType.CHICKEN,
            0.80,
            "Chicken/Hawk-Dove brinkmanship pattern detected"
        )

    # Matching Pennies (zero-sum hide/seek, pure competition)
    matching_keywords = {
        "matching pennies", "heads tails", "heads or tails",
        "hide seek", "hide and seek", "pursue evade",
        "zero-sum", "zero sum", "pure competition"
    }
    if any(kw in scenario for kw in matching_keywords):
        return (
            GameType.MATCHING_PENNIES,
            0.85,
            "Matching pennies/zero-sum pattern detected"
        )

    # Deadlock (mutual defection is stable and optimal)
    deadlock_keywords = {"deadlock", "impasse", "stalemate", "no incentive to cooperate"}
    if any(kw in scenario for kw in deadlock_keywords):
        return (
            GameType.DEADLOCK,
            0.75,
            "Deadlock pattern detected"
        )

    # Harmony (mutual cooperation is dominant for both)
    harmony_keywords = {
        "win-win", "harmony", "aligned interests",
        "both benefit from cooperating", "mutual benefit"
    }
    if any(kw in scenario for kw in harmony_keywords):
        return (
            GameType.HARMONY,
            0.70,
            "Harmony pattern detected"
        )

    return None


def rule_alternating_offers_pattern(context: dict) -> Optional[Tuple[GameType, float, str]]:
    """
    Rule: Back-and-forth negotiation with time pressure -> Alternating Offers (Rubinstein).

    Distinct from ultimatum (take-it-or-leave-it) by allowing counter-offers
    and considering delay costs/patience.

    Args:
        context: Game context dictionary

    Returns:
        Classification result or None if rule doesn't match
    """
    if not check_is_sequential(context):
        return None
    if not check_is_two_player(context):
        return None

    scenario = context.get("raw_scenario", "").lower()

    alternating_patterns = [
        "alternating offer", "counter offer", "counter-offer",
        "back and forth", "rubinstein", "discount factor",
        "patience", "impatience", "time pressure", "delay cost",
        "rounds of negotiation", "multiple rounds", "take turns offering"
    ]

    for pattern in alternating_patterns:
        if pattern in scenario:
            return (
                GameType.ALTERNATING_OFFERS,
                0.85,
                f"Alternating offers pattern detected: '{pattern}'"
            )

    return None


# ============================================================================
# ENHANCED RULES FOR BETTER DETECTION (Phase 2 fixes)
# ============================================================================

def rule_repeated_game_from_scenario(context: dict) -> Optional[Tuple[GameType, float, str]]:
    """
    Rule: Detect repeated games from scenario text even when timing isn't set.

    This rule fires on textual signals of repetition, regardless of the
    structured 'timing' field, to catch cases where the LLM parser
    didn't extract timing correctly.

    Args:
        context: Game context dictionary

    Returns:
        Classification result or None if rule doesn't match
    """
    scenario = context.get("raw_scenario", "").lower()

    matched_indicators = _repetition_signals(scenario)
    if len(matched_indicators) < 1:
        return None
    # A complete stage game that is not a PD is classified by the 2x2 matrix rule
    if _matrix_kind(context) not in (None, "pd"):
        return None

    # Check for specific strategy patterns
    if "tit" in scenario and "tat" in scenario:
        if "forgiv" in scenario:
            return (
                GameType.FORGIVING_TIT_FOR_TAT,
                0.92,
                f"Forgiving tit-for-tat pattern with repetition signals: {matched_indicators[:2]}"
            )
        return (
            GameType.TIT_FOR_TAT,
            0.92,
            f"Tit-for-tat pattern with repetition signals: {matched_indicators[:2]}"
        )

    # Check for matching/reciprocating behavior
    match_patterns = [
        r"match(es|ed|ing)? (what|whatever)",
        r"reciprocat",
        r"copy(ing)? (the|what)",
        r"do(es)? (what|the same)",
        r"mirrors?",
    ]
    if any(re.search(p, scenario) for p in match_patterns):
        return (
            GameType.TIT_FOR_TAT,
            0.85,
            f"Matching/reciprocating behavior in repeated context: {matched_indicators[:2]}"
        )

    if "grim" in scenario or "trigger" in scenario or "punish forever" in scenario:
        return (
            GameType.GRIM_TRIGGER,
            0.88,
            f"Grim trigger strategy with repetition signals: {matched_indicators[:2]}"
        )

    # The stage game's payoffs are a Prisoner's Dilemma: decided by structure, whatever the
    # actions are called ("follow the schedule" / "take extra water")
    if _matrix_kind(context) == "pd":
        return (
            GameType.REPEATED_PRISONERS_DILEMMA,
            0.9,
            f"Prisoner's Dilemma payoffs played repeatedly: {matched_indicators[:2]}"
        )

    # Check for PD-like structure in repeated context
    pd_indicators = ["cooperate", "defect", "betray", "trust", "cheat", "confess",
                     "silent", "free-ride", "free ride", "flake", "show up",
                     "undercut", "price high", "price low", "high price", "low price", "bail"]
    if any(kw in scenario for kw in pd_indicators):
        confidence = 0.80 if len(matched_indicators) >= 2 else 0.70
        if check_is_repeated(context):
            # Parser independently extracted repeated timing - corroborating signal
            confidence += 0.08
        return (
            GameType.REPEATED_PRISONERS_DILEMMA,
            confidence,
            f"Repeated PD pattern with: {matched_indicators[:2]}"
        )

    # Generic repeated game - check if it looks like PD structure
    if len(matched_indicators) >= 2:
        return (
            GameType.REPEATED_PRISONERS_DILEMMA,
            0.60,
            f"Repeated game pattern detected: {matched_indicators[:2]}"
        )

    return None


def _coalition_value_count(context: dict) -> Tuple[int, bool]:
    """
    How many distinct groups of players have a listed value (outcomes like "player_1,player_2"
    or "Ann + Ben"), and whether the whole group is among them.
    """
    players = context.get("players") or []
    names: Dict[str, str] = {}
    for p in players:
        pid = p.get("id") if isinstance(p, dict) else getattr(p, "id", None)
        label = (p.get("label") if isinstance(p, dict) else getattr(p, "label", None)) or ""
        if pid:
            names[pid.lower()] = pid
            if label:
                names[label.lower()] = pid
    groups: Set[frozenset] = set()
    for pf in context.get("payoffs") or []:
        outcome = (pf.get("outcome") if isinstance(pf, dict) else getattr(pf, "outcome", "")) or ""
        parts = [s.strip().lower() for s in re.split(r",|\+|&|\band\b", outcome) if s.strip()]
        ids = [names.get(part) for part in parts]
        if parts and all(ids):
            groups.add(frozenset(ids))
    grand = frozenset(names.values())
    return len(groups), grand in groups


def rule_coalition_structure(context: dict) -> Optional[Tuple[GameType, float, str]]:
    """
    Rule: payoffs are values of groups of players (v(S)), including the whole group ->
    cooperative game, whatever the wording. Voting when the values are only win/lose (0/1)
    or the text is about votes; cost sharing when the text is about a shared cost.
    """
    players = context.get("players") or []
    if len(players) < 3:
        return None
    count, has_grand = _coalition_value_count(context)
    if not has_grand or count < len(players) + 1:
        return None
    scenario = context.get("raw_scenario", "").lower()
    values = {
        float(pf.get("value") if isinstance(pf, dict) else getattr(pf, "value", 0))
        for pf in context.get("payoffs") or []
    }
    if values <= {0.0, 1.0} or re.search(r"\bvot(e|es|ing)\b|\bquota\b|\bmajority\b|\bveto\b", scenario):
        return (GameType.VOTING_GAME, 0.9, "Values listed for groups of voters: a winning/losing coalition game")
    if re.search(r"\bcosts?\b|split the (bill|cost)|\bfees?\b|\bshare the (cost|bill|price)", scenario):
        return (GameType.COST_SHARING_GAME, 0.88, "Values listed for every group, and the question is how to share a cost")
    return (GameType.COALITION_GAME, 0.9, "Values listed for every group of players (characteristic function)")


def _group_rule_kind(context: dict) -> Optional[str]:
    """
    Shape of a complete group payoff rule (two actions, payoff by how many OTHERS choose the
    counted action C): 'volunteer', 'minority', 'dilemma' (free riding dominant but all-C
    beats all-D), or None.
    """
    rule = context.get("group_payoff_rule")
    players = context.get("players") or []
    n = len(players)
    if isinstance(rule, dict) and isinstance(rule.get("group_size"), int) and rule["group_size"] > n:
        n = rule["group_size"]  # a large group: the listed players only stand in for its members
    if not isinstance(rule, dict) or n < 3:
        return None
    counted = (rule.get("counted_action") or "").strip().lower()
    entries = rule.get("payoffs") or []
    acts = {(e.get("action") or "").strip().lower() for e in entries}
    if counted not in acts or len(acts) != 2:
        return None
    other = (acts - {counted}).pop()
    C, D = {}, {}  # keyed by how many OTHER players choose the counted action
    for e in entries:
        chose_counted = (e.get("action") or "").strip().lower() == counted
        total = int(e.get("total", -1))
        target = C if chose_counted else D
        target[total - 1 if chose_counted else total] = float(e.get("value", 0))
    ks = range(n)
    if not all(k in C and k in D for k in ks):
        return None
    c_flat = max(C.values()) - min(C.values()) < 1e-9
    d_flat = max(D.values()) - min(D.values()) < 1e-9
    if c_flat and D[0] < C[0] and all(D[k] > C[k] for k in ks if k >= 1):
        return "volunteer"
    if d_flat and C[0] > D[0] and C[n - 1] < D[n - 1]:
        return "minority"
    if all(D[k] > C[k] for k in ks) and C[n - 1] > D[0]:
        return "dilemma"
    return None


def rule_group_payoff_structure(context: dict) -> Optional[Tuple[GameType, float, str]]:
    """Rule: classify a 3+ player group game by the shape of its payoff rule, not its wording."""
    kind = _group_rule_kind(context)
    if kind is None:
        return None
    if kind == "volunteer":
        return (GameType.VOLUNTEER_DILEMMA, 0.9, "One person acting is enough and everyone else would rather wait (volunteer's dilemma)")
    if kind == "minority":
        return (GameType.MINORITY_GAME, 0.88, "Choosing an option pays only while few others choose it (minority game)")
    scenario = context.get("raw_scenario", "").lower()
    if re.search(r"commons|overuse|over-?fish|deplet|graz|pasture|shared resource|\blake\b|\bfish", scenario):
        return (GameType.TRAGEDY_OF_COMMONS, 0.88, "Each user gains by taking more, but everyone restraining beats everyone overusing")
    return (GameType.PUBLIC_GOODS, 0.88, "Free riding pays individually, but everyone contributing beats no one contributing")


def rule_signaling_structure(context: dict) -> Optional[Tuple[GameType, float, str]]:
    """
    Rule: the parse describes sender types (a signaling structure) -> signaling game,
    sub-typed by the payoffs rather than wording: if the sender's payoff never depends on
    the message sent, messages are free (cheap talk); otherwise the signal is costly
    (job-market style when the scenario is about hiring, beer-quiche style otherwise).
    """
    sig = context.get("signaling")
    if not isinstance(sig, dict):
        return None
    types = sig.get("types") or []
    payoffs = sig.get("payoffs") or []
    if len(types) < 2 or not payoffs:
        return None
    by_type_response: Dict[Tuple[str, str], Set[float]] = {}
    for p in payoffs:
        by_type_response.setdefault((p.get("type"), p.get("response")), set()).add(
            round(float(p.get("sender", 0)), 9)
        )
    costless = all(len(values) == 1 for values in by_type_response.values())
    scenario_text = context.get("raw_scenario", "").lower()
    # Wording that says messages are free wins over a parse that priced in a "lying penalty"
    says_costless = re.search(
        r"cheap talk|no cost to (say|send|tell|claim)|costs? (me |them |him |her )?nothing to (say|tell|send|claim)"
        r"|(telling|saying)( \w+)? costs?( \w+)? nothing|free to (say|tell)|non[- ]?binding",
        scenario_text,
    )
    if costless or says_costless:
        return (GameType.CHEAP_TALK, 0.9, "Sender has private types and messages cost nothing (sender payoff does not depend on the message)")
    scenario = context.get("raw_scenario", "").lower()
    if re.search(r"\b(hir\w*|wages?|salar\w*|employers?|jobs?|candidates?|degrees?|certif\w*|credential\w*|mba)\b", scenario):
        return (GameType.JOB_MARKET_SIGNALING, 0.9, "Sender has private types and a costly signal in a hiring context")
    return (GameType.BEER_QUICHE, 0.85, "Sender has private types and the message's cost depends on the type (costly signaling)")


def rule_signaling_from_scenario(context: dict) -> Optional[Tuple[GameType, float, str]]:
    """
    Rule: Detect signaling games from scenario text without requiring flags.

    Many signaling scenarios don't have 'incomplete' info flag set, but
    contain clear textual signals about signaling, credentials, and
    information asymmetry.

    Args:
        context: Game context dictionary

    Returns:
        Classification result or None if rule doesn't match
    """
    scenario = context.get("raw_scenario", "").lower()

    # Job market signaling patterns
    job_market_patterns = [
        r"signal(s|ing)? (ability|quality|type|skill)",
        r"can'?t (directly )?observe",
        # Word-bounded: "degree" alone also means "to some degree"
        r"\b(credentials?|certifications?|certified|diplomas?|mba)\b|\b(college|university|master'?s|bachelor'?s) degree",
        r"(employer|firm|company) (can'?t|cannot|doesn'?t) (see|observe|know)",
        r"(costly|expensive) signal",
        r"\bscreening (test|process|device|candidates|applicants)",
        r"high[- ]ability",
        r"low[- ]ability",
        r"separate(s|ing)? (type|worker)",
        # "pool" alone is common in public-goods text ("pool resources")
        r"\b(pooling|separating) equilibri",
    ]

    job_matches = [p for p in job_market_patterns if re.search(p, scenario)]

    if len(job_matches) >= 2:
        return (
            GameType.JOB_MARKET_SIGNALING,
            0.90,
            f"Job market signaling pattern: {job_matches[:2]}"
        )

    # Cheap talk patterns
    cheap_talk_patterns = [
        r"cheap talk",
        r"non[- ]?binding",
        r"costless (message|communication|signal)",
        r"say anything",
        r"credib(le|ility)",
        r"(message|recommendation|advice).*(believe|ignore|trust)",
        r"interests (align|conflict|diverge)",
        r"babbling",
        r"no cost to (say|send|talk|claim)",
        r"costs? nothing to (say|send|claim)",
        r"privately knows?",
        r"tell(s|ing)? the truth",
    ]

    cheap_talk_matches = [p for p in cheap_talk_patterns if re.search(p, scenario)]

    if len(cheap_talk_matches) >= 2:
        return (
            GameType.CHEAP_TALK,
            0.85,
            f"Cheap talk pattern: {cheap_talk_matches[:2]}"
        )

    # Check for single strong signal + supporting context
    if "cheap talk" in scenario:
        return (
            GameType.CHEAP_TALK,
            0.90,
            "Explicit 'cheap talk' mention"
        )

    if any(re.search(p, scenario) for p in [r"signal(s|ing)? ability", r"can'?t observe"]):
        if any(kw in scenario for kw in ["mba", "degree", "education", "credential", "hire", "salary"]):
            return (
                GameType.JOB_MARKET_SIGNALING,
                0.80,
                "Signaling + job market context"
            )

    # Generic signaling
    signal_patterns = [
        r"signal(s|ing)?",
        r"reveal(s|ing)? (type|information)",
        r"(private|hidden) (type|information)",
        r"(sender|receiver)",
    ]
    signal_matches = [p for p in signal_patterns if re.search(p, scenario)]

    if len(signal_matches) >= 2:
        # Check if it's more like beer-quiche
        if any(kw in scenario for kw in ["tough", "wimpy", "beer", "quiche", "fight", "duel"]):
            return (
                GameType.BEER_QUICHE,
                0.75,
                f"Beer-quiche style signaling: {signal_matches[:2]}"
            )
        return (
            GameType.JOB_MARKET_SIGNALING,
            0.70,
            f"Generic signaling pattern: {signal_matches[:2]}"
        )

    return None


def rule_chicken_from_payoff_structure(context: dict) -> Optional[Tuple[GameType, float, str]]:
    """
    Rule: Detect Chicken game from payoff structure (mutual aggression is worst).

    Chicken (aka Hawk-Dove) is distinguished from PD by:
    - PD: T > R > P > S (mutual defection is bad but not worst)
    - Chicken: T > R > S > P (mutual defection/aggression is WORST)

    This means in Chicken, both players aggressively competing (both defect)
    is the worst possible outcome for both, worse than being exploited.

    Args:
        context: Game context dictionary

    Returns:
        Classification result or None if rule doesn't match
    """
    if not check_is_simultaneous(context):
        return None
    if not check_is_two_player(context):
        return None

    scenario = context.get("raw_scenario", "").lower()
    payoffs = context.get("payoffs", [])

    # First check textual indicators for chicken
    chicken_text_patterns = [
        r"price war",
        r"destructive",
        r"both (cut|slash|lower)",
        r"race to the bottom",
        r"both lose badly",
        r"worst.*(both|mutual)",
        r"collision",
        r"crash",
        r"(0,\s*0)",  # explicit (0,0) payoff for mutual defection
        r"brinkmanship",
        r"escalat",
    ]

    text_matches = [p for p in chicken_text_patterns if re.search(p, scenario)]

    # Also check scenario for structure: mutual aggressive action is worst
    worst_mutual_indicators = [
        "both cut prices", "both fight", "both aggressive",
        "mutual price", "price war", "both lose badly",
        "destructive", "worst outcome", "both crash"
    ]
    worst_mutual_count = sum(1 for ind in worst_mutual_indicators if ind in scenario)

    # Try to analyze payoff structure
    if payoffs and len(payoffs) >= 4:
        # Look for (0, 0) or lowest payoffs for mutual defection
        mutual_defect_values = []
        asymmetric_values = []

        for pf in payoffs:
            outcome = getattr(pf, "outcome", "") if hasattr(pf, "outcome") else pf.get("outcome", "")
            value = getattr(pf, "value", 0) if hasattr(pf, "value") else pf.get("value", 0)
            outcome = (outcome or "").lower()

            # Look for mutual aggression/defection outcomes
            defect_patterns = ["both cut", "both fight", "both defect", "both low",
                            "price war", "both aggressive", "(0", "0)"]
            if any(p in outcome for p in defect_patterns):
                mutual_defect_values.append(value)

            # Asymmetric outcomes
            elif any(p in outcome for p in ["one cut", "cutter", "maintains", "swerve"]):
                asymmetric_values.append(value)

        # In Chicken, mutual defection should have lowest values
        if mutual_defect_values and asymmetric_values:
            min_mutual = min(mutual_defect_values)
            min_asymm = min(asymmetric_values)
            if min_mutual < min_asymm:
                # Mutual defection is worse than being exploited -> Chicken!
                return (
                    GameType.CHICKEN,
                    0.88,
                    f"Payoff structure indicates Chicken: mutual defection ({min_mutual}) < exploitation ({min_asymm})"
                )

    # Fall back to text patterns
    if len(text_matches) >= 2 or worst_mutual_count >= 2:
        return (
            GameType.CHICKEN,
            0.80,
            f"Chicken/brinkmanship pattern: {text_matches[:2] if text_matches else worst_mutual_indicators[:2]}"
        )

    if len(text_matches) >= 1 and worst_mutual_count >= 1:
        return (
            GameType.CHICKEN,
            0.70,
            f"Chicken pattern with worst-mutual-outcome structure"
        )

    return None


def rule_stackelberg_vs_entry(context: dict) -> Optional[Tuple[GameType, float, str]]:
    """
    Rule: Better distinguish Stackelberg from Entry Deterrence.

    Key differences:
    - Entry Deterrence: Potential entrant vs incumbent, entry/stay out decision
    - Stackelberg: Both firms are active competitors, quantity/price leadership

    Args:
        context: Game context dictionary

    Returns:
        Classification result or None if rule doesn't match
    """
    if not check_is_sequential(context):
        return None
    if not check_is_two_player(context):
        return None

    scenario = context.get("raw_scenario", "").lower()


    # Entry deterrence - focus on entry/stay out decision
    entry_patterns = [
        r"(potential |new )?entrant",
        r"enter(s|ing)? (the |a )?market",
        r"stay(s|ing)? out",
        r"incumbent",
        r"monopol",
        r"deter(rence|ring)?",
        r"fight or accommodate",
        r"accommodate or fight",
        r"barrier",
        r"threat(en)? to",
    ]
    entry_score = sum(1 for p in entry_patterns if re.search(p, scenario))

    # Stackelberg - focus on leader-follower quantity/price
    stackelberg_patterns = [
        r"leader.*(follow|second)",
        r"follow.*(leader|first)",
        r"first[- ]mover",
        r"(choose|set|select)s? (quantity|output|price|production) first",
        r"commit(s|ting)? to (a |an )?(quantity|output|price|level)",
        r"observe(s|d)?.*(then|and) (choose|decide|set)",
        r"cournot",
        r"bertrand",
        r"duopol",
        r"(firm|company) (a|1|one).*(firm|company) (b|2|two)",
        r"both (firm|compan|produc)",
        r"market price.*(total|depends)",
    ]
    stackelberg_score = sum(1 for p in stackelberg_patterns if re.search(p, scenario))

    # Decisive keywords
    if "stay out" in scenario or "potential entrant" in scenario or "monopoly profit" in scenario:
        entry_score += 3
    if "quantity competition" in scenario or "production quantity" in scenario or "cournot" in scenario:
        stackelberg_score += 3

    # Make decision
    if stackelberg_score > entry_score and stackelberg_score >= 2:
        return (
            GameType.STACKELBERG,
            min(0.92, 0.70 + 0.05 * stackelberg_score),
            f"Stackelberg leader-follower: matched {stackelberg_score} patterns"
        )

    if entry_score > stackelberg_score and entry_score >= 2:
        return (
            GameType.ENTRY_DETERRENCE,
            min(0.92, 0.70 + 0.05 * entry_score),
            f"Entry deterrence: matched {entry_score} patterns"
        )

    # Tie or low scores - don't match
    return None


# ============================================================================
# CLASSIFIER CLASS
# ============================================================================

class GameClassifier:
    """
    Classifies game contexts into specific game types.
    
    Uses a priority-ordered set of rules to identify the most likely
    game type for a given context.
    
    Usage:
        classifier = GameClassifier()
        result = classifier.classify(game_context_dict)
    """
    
    # Rules in priority order (higher priority = checked first)
    # Phase 2 enhancements: Added new rules for better detection of repeated games,
    # signaling games, chicken, and stackelberg vs entry deterrence
    RULES = [
        ClassificationRule(
            name="ultimatum_pattern",
            priority=100,
            check_fn=rule_ultimatum_pattern,
            game_types={GameType.ULTIMATUM_GAME}
        ),
        ClassificationRule(
            name="bargaining_with_batna",
            priority=95,
            check_fn=rule_bargaining_with_batna,
            game_types={GameType.NASH_BARGAINING}
        ),
        # NEW: Divide-the-dollar detection
        ClassificationRule(
            name="divide_dollar_pattern",
            priority=94,
            check_fn=rule_divide_dollar_pattern,
            game_types={GameType.DIVIDE_DOLLAR}
        ),
        ClassificationRule(
            name="alternating_offers_pattern",
            priority=92,
            check_fn=rule_alternating_offers_pattern,
            game_types={GameType.ALTERNATING_OFFERS}
        ),
        # NEW: All-pay auction from scenario text (contests, grants, etc.)
        ClassificationRule(
            name="all_pay_from_scenario",
            priority=91,
            check_fn=rule_all_pay_from_scenario,
            game_types={GameType.ALL_PAY_AUCTION}
        ),
        ClassificationRule(
            name="auction_pattern",
            priority=90,
            check_fn=rule_auction_pattern,
            game_types={
                GameType.FIRST_PRICE_AUCTION, GameType.SECOND_PRICE_AUCTION,
                GameType.ALL_PAY_AUCTION, GameType.COMMON_VALUE_AUCTION
            }
        ),
        # Values listed for groups of players: cooperative game, whatever the wording
        ClassificationRule(
            name="coalition_structure",
            priority=87,
            check_fn=rule_coalition_structure,
            game_types={GameType.COALITION_GAME, GameType.COST_SHARING_GAME, GameType.VOTING_GAME}
        ),
        # Group payoff rule: volunteer / minority / commons / public goods by its shape
        ClassificationRule(
            name="group_payoff_structure",
            priority=76,
            check_fn=rule_group_payoff_structure,
            game_types={
                GameType.VOLUNTEER_DILEMMA, GameType.MINORITY_GAME,
                GameType.TRAGEDY_OF_COMMONS, GameType.PUBLIC_GOODS,
            }
        ),
        # Parsed sender types: classify by the payoff structure, not wording
        ClassificationRule(
            name="signaling_structure",
            priority=89,
            check_fn=rule_signaling_structure,
            game_types={
                GameType.BEER_QUICHE, GameType.JOB_MARKET_SIGNALING,
                GameType.CHEAP_TALK
            }
        ),
        # NEW: Enhanced signaling detection from scenario text (doesn't require flags)
        ClassificationRule(
            name="signaling_from_scenario",
            priority=88,
            check_fn=rule_signaling_from_scenario,
            game_types={
                GameType.BEER_QUICHE, GameType.JOB_MARKET_SIGNALING,
                GameType.CHEAP_TALK
            }
        ),
        ClassificationRule(
            name="signaling_pattern",
            priority=85,
            check_fn=rule_signaling_pattern,
            game_types={
                GameType.BEER_QUICHE, GameType.JOB_MARKET_SIGNALING,
                GameType.CHEAP_TALK
            }
        ),
        # NEW: Enhanced repeated game detection from scenario text
        ClassificationRule(
            name="repeated_game_from_scenario",
            priority=83,
            check_fn=rule_repeated_game_from_scenario,
            game_types={
                GameType.REPEATED_PRISONERS_DILEMMA, GameType.GRIM_TRIGGER,
                GameType.TIT_FOR_TAT, GameType.FORGIVING_TIT_FOR_TAT
            }
        ),
        ClassificationRule(
            name="repeated_game_pattern",
            priority=80,
            check_fn=rule_repeated_game_pattern,
            game_types={
                GameType.REPEATED_PRISONERS_DILEMMA, GameType.GRIM_TRIGGER,
                GameType.TIT_FOR_TAT, GameType.FORGIVING_TIT_FOR_TAT
            }
        ),
        ClassificationRule(
            name="public_goods_pattern",
            priority=75,
            check_fn=rule_public_goods_pattern,
            game_types={
                GameType.PUBLIC_GOODS, GameType.TRAGEDY_OF_COMMONS,
                GameType.VOLUNTEER_DILEMMA
            }
        ),
        ClassificationRule(
            name="centipede_pattern",
            priority=73,
            check_fn=rule_centipede_pattern,
            game_types={GameType.CENTIPEDE}
        ),
        ClassificationRule(
            name="coalition_pattern",
            priority=72,
            check_fn=rule_coalition_pattern,
            game_types={
                GameType.COALITION_GAME, GameType.VOTING_GAME,
                GameType.COST_SHARING_GAME
            }
        ),
        # NEW: Better Stackelberg vs Entry Deterrence distinction
        ClassificationRule(
            name="stackelberg_vs_entry",
            priority=71,
            check_fn=rule_stackelberg_vs_entry,
            game_types={
                GameType.STACKELBERG, GameType.ENTRY_DETERRENCE
            }
        ),
        ClassificationRule(
            name="sequential_leader_follower",
            priority=70,
            check_fn=rule_sequential_leader_follower,
            game_types={
                GameType.STACKELBERG, GameType.ENTRY_DETERRENCE,
                GameType.TRUST_GAME
            }
        ),
        # Complete 2x2 payoff matrix: classify by ordinal structure, not wording.
        # Above every text rule (only ultimatum, which needs sequential timing, is higher).
        ClassificationRule(
            name="2x2_payoff_matrix",
            priority=96,
            check_fn=rule_2x2_payoff_matrix,
            game_types={
                GameType.PRISONERS_DILEMMA, GameType.CHICKEN, GameType.STAG_HUNT,
                GameType.COORDINATION, GameType.HARMONY, GameType.BATTLE_OF_SEXES,
                GameType.MATCHING_PENNIES,
            }
        ),
        # NEW: Chicken detection from payoff structure and text
        ClassificationRule(
            name="chicken_from_payoff_structure",
            priority=67,
            check_fn=rule_chicken_from_payoff_structure,
            game_types={GameType.CHICKEN}
        ),
        ClassificationRule(
            name="prisoners_dilemma_pattern",
            priority=65,
            check_fn=rule_prisoners_dilemma_pattern,
            game_types={GameType.PRISONERS_DILEMMA}
        ),
        ClassificationRule(
            name="coordination_pattern",
            priority=60,
            check_fn=rule_coordination_pattern,
            game_types={
                GameType.STAG_HUNT, GameType.BATTLE_OF_SEXES,
                GameType.COORDINATION
            }
        ),
        ClassificationRule(
            name="classic_2x2_pattern",
            priority=55,
            check_fn=rule_classic_2x2_pattern,
            game_types={
                GameType.CHICKEN, GameType.MATCHING_PENNIES,
                GameType.DEADLOCK, GameType.HARMONY
            }
        ),
    ]
    
    def __init__(self):
        """Initialize the classifier with sorted rules."""
        self._rules = sorted(self.RULES, key=lambda r: -r.priority)
        self._keyword_map = get_all_keywords()
    
    def classify(self, context: dict) -> ClassificationResult:
        """
        Classify a game context into a specific game type.
        
        Args:
            context: Dictionary with game context (timing, players, actions, etc.)
            
        Returns:
            ClassificationResult with identified game type and confidence
        """
        # Try each rule in priority order
        for rule in self._rules:
            result = rule.check_fn(context)
            if result is not None:
                game_type, confidence, reasoning = result
                
                # Get matched keywords and features for the result
                scenario = context.get("raw_scenario", "")
                keyword_score, matched_keywords = calculate_keyword_score(
                    scenario, game_type
                )
                feature_score, matched_features = match_structural_features(
                    context, game_type
                )
                
                # Adjust confidence based on keyword/feature match
                # Weights: rule_confidence dominates (0.7) to reduce sensitivity to wording;
                # keyword_score reduced (0.1) to improve stability across rephrasings
                adjusted_confidence = (
                    confidence * 0.7 +
                    keyword_score * 0.1 +
                    feature_score * 0.2
                )
                # Scenario clarity factor: more structure (payoffs, actions) = slightly higher variance
                # so similar scenarios don't all cluster at the same confidence
                payoffs = context.get("payoffs") or []
                actions = context.get("actions") or {}
                has_payoffs = len(payoffs) > 0
                num_actions = sum(len(a) for a in actions.values()) if actions else 0
                clarity = (1.0 if has_payoffs else 0.0) * 0.5 + min(1.0, num_actions / 8) * 0.5
                clarity_factor = 0.96 + 0.08 * clarity
                adjusted_confidence *= clarity_factor
                adjusted_confidence = min(1.0, max(0.0, adjusted_confidence))
                
                return ClassificationResult(
                    game_type=game_type,
                    confidence=adjusted_confidence,
                    matched_keywords=matched_keywords,
                    matched_features=matched_features,
                    reasoning=reasoning
                )
        
        # No rule matched - use keyword-based fallback
        return self._keyword_fallback(context)
    
    def _keyword_fallback(self, context: dict) -> ClassificationResult:
        """
        Fallback classification using keyword matching.
        
        Args:
            context: Game context dictionary
            
        Returns:
            ClassificationResult based on keyword matching
        """
        scenario = context.get("raw_scenario", "")
        
        best_match = None
        best_score = 0.0
        best_keywords = []
        
        for game_type in GameType:
            score, matched = calculate_keyword_score(scenario, game_type)
            if score > best_score:
                best_score = score
                best_match = game_type
                best_keywords = matched
        
        if best_match is None or best_score < 0.1:
            # Default to prisoners dilemma as most common game
            return ClassificationResult(
                game_type=GameType.PRISONERS_DILEMMA,
                confidence=0.30,
                matched_keywords=[],
                matched_features=[],
                reasoning="No clear pattern matched - defaulting to Prisoner's Dilemma"
            )
        
        _, matched_features = match_structural_features(context, best_match)
        
        return ClassificationResult(
            game_type=best_match,
            confidence=min(0.60, best_score + 0.2),
            matched_keywords=best_keywords,
            matched_features=matched_features,
            reasoning=f"Keyword-based classification with {len(best_keywords)} keyword matches"
        )
    
    def get_alternative_classifications(
        self, 
        context: dict, 
        top_n: int = 3
    ) -> List[ClassificationResult]:
        """
        Get multiple possible classifications ranked by likelihood.
        
        Args:
            context: Game context dictionary
            top_n: Number of alternatives to return
            
        Returns:
            List of ClassificationResult ordered by confidence
        """
        results = []
        scenario = context.get("raw_scenario", "")
        
        for game_type in GameType:
            keyword_score, matched_keywords = calculate_keyword_score(
                scenario, game_type
            )
            feature_score, matched_features = match_structural_features(
                context, game_type
            )
            
            combined_score = keyword_score * 0.5 + feature_score * 0.5
            
            if combined_score > 0.1:
                results.append(ClassificationResult(
                    game_type=game_type,
                    confidence=combined_score,
                    matched_keywords=matched_keywords,
                    matched_features=matched_features,
                    reasoning=f"Combined keyword ({keyword_score:.2f}) and feature ({feature_score:.2f}) match"
                ))
        
        # Sort by confidence and return top N
        results.sort(key=lambda r: -r.confidence)
        return results[:top_n]
