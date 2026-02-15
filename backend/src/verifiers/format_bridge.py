"""Bridge between solver output formats and verifier input formats.

Converts mixed strategy strings like "mix(0.50, 0.50)" produced by solvers
into Dict[str, float] format expected by verify_mixed_strategy_equilibrium().
"""

import re
from typing import Dict, List, Optional, Union


def parse_mix_string(
    mix_string: Union[str, Dict[str, float], None],
    action_names: List[str],
) -> Optional[Dict[str, float]]:
    """
    Convert solver mix string to verifier dict format.

    Examples:
        parse_mix_string("mix(0.50, 0.50)", ["Heads", "Tails"])
        -> {"Heads": 0.5, "Tails": 0.5}

        parse_mix_string("Defect", ["Cooperate", "Defect"])
        -> {"Cooperate": 0.0, "Defect": 1.0}  # pure strategy

    Args:
        mix_string: A "mix(...)" string, a pure strategy name, or already a dict.
        action_names: Ordered action names for this player.

    Returns:
        Dict mapping action name to probability, or None if conversion fails.
    """
    if mix_string is None:
        return None

    # Already a dict — pass through
    if isinstance(mix_string, dict):
        return mix_string

    mix_str = str(mix_string)

    # Check "mix(...)" format
    mix_match = re.match(r"mix\(([\d.,\s]+)\)", mix_str)
    if mix_match:
        probs_str = mix_match.group(1)
        try:
            probs = [float(p.strip()) for p in probs_str.split(",")]
        except ValueError:
            return None
        if len(probs) != len(action_names):
            return None
        return {name: prob for name, prob in zip(action_names, probs)}

    # Check if it's a pure strategy name (exact match)
    clean = mix_str.strip()
    if clean in action_names:
        return {name: (1.0 if name == clean else 0.0) for name in action_names}

    # Case-insensitive match
    for name in action_names:
        if name.lower() == clean.lower():
            return {n: (1.0 if n == name else 0.0) for n in action_names}

    return None


def convert_strategies_for_verification(
    strategies: Dict[str, str],
    action_names_by_player: Dict[str, List[str]],
) -> Optional[Dict[str, Dict[str, float]]]:
    """
    Convert a full strategy profile from solver output to verifier format.

    Args:
        strategies: player_id -> strategy string (may be "mix(...)" or action name).
        action_names_by_player: player_id -> list of action names.

    Returns:
        player_id -> {action_name: probability} dict, or None if conversion fails.
    """
    result: Dict[str, Dict[str, float]] = {}
    for player_id, strategy in strategies.items():
        actions = action_names_by_player.get(player_id)
        if actions is None:
            return None
        parsed = parse_mix_string(strategy, actions)
        if parsed is None:
            return None
        result[player_id] = parsed
    return result
