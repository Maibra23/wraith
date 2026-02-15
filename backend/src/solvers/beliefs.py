"""
Bayesian belief computation for signaling games.

Replaces hardcoded 0.5 off-equilibrium beliefs with proper Bayesian
posterior beliefs: P(type | signal) = P(signal | type) * P(type) / P(signal).
"""

from __future__ import annotations

from typing import Dict, List, Optional


def compute_bayesian_beliefs(
    actions: List[str],
    eq_action: str,
    prior: Optional[Dict[str, float]] = None,
) -> Dict[str, float]:
    """Compute posterior beliefs for each action being the sender's type.

    For the on-equilibrium action, belief is 1.0 (fully revealing).
    For off-equilibrium actions, we use a uniform prior over off-path
    types as the minimally-informative refinement.

    Args:
        actions: All available sender actions.
        eq_action: The equilibrium action chosen by the sender.
        prior: Optional prior over actions (uniform if None).

    Returns:
        Dict mapping each action to the receiver's belief probability.
    """
    n = len(actions)
    if n == 0:
        return {}

    # Default: uniform prior
    if prior is None:
        prior = {a: 1.0 / n for a in actions}

    beliefs: Dict[str, float] = {}
    off_eq_actions = [a for a in actions if a != eq_action]
    n_off = len(off_eq_actions)

    for action in actions:
        if action == eq_action:
            # On-equilibrium path: fully separating belief
            beliefs[action] = 1.0
        elif n_off > 0:
            # Off-equilibrium: uniform over off-path types
            # P(type_a | off-path) = prior(a) / sum(prior(off-path))
            off_path_total = sum(prior.get(a, 0.0) for a in off_eq_actions)
            if off_path_total > 0:
                beliefs[action] = prior.get(action, 0.0) / off_path_total
            else:
                beliefs[action] = 1.0 / n_off
        else:
            beliefs[action] = 0.0

    return beliefs
