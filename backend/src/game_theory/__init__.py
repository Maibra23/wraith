"""
Game Theory Module.

This module provides the complete game theory foundation for the Wraith analyzer:

Enums:
    - GameType: All 31 supported game types
    - SolutionConcept: Solution concepts (Nash, SPE, Bayesian, etc.)
    - Timing: Game timing structure (simultaneous, sequential, repeated)
    - Information: Information structure (complete, incomplete, asymmetric)
    - Cooperation: Cooperation type (cooperative, non-cooperative, mixed)
    - Symmetry: Player symmetry (symmetric, asymmetric)

Classes:
    - GameCharacteristics: Dataclass describing game type properties
    - ClassificationResult: Result of game classification
    - ClassificationRule: Individual classification rule
    - GameClassifier: Classifies contexts into game types
    - SolverRouter: Routes games to appropriate solvers

Registry:
    - GAME_CHARACTERISTICS: Maps GameType to GameCharacteristics

Helper Functions:
    - get_game_characteristics: Get characteristics for a game type
    - get_all_keywords: Get keyword to game type mapping
    - get_games_by_timing: Filter games by timing
    - get_games_by_solution_concept: Filter games by solution concept
    - get_games_supporting_players: Filter games by player count

Check Functions:
    - check_has_outside_options: Check for BATNA/outside options
    - check_is_sequential: Check for sequential timing
    - check_is_simultaneous: Check for simultaneous timing
    - check_is_repeated: Check for repeated timing
    - check_has_incomplete_info: Check for incomplete information
    - check_is_two_player: Check for exactly 2 players
    - check_is_multiplayer: Check for more than 2 players
    - check_has_binary_actions: Check for 2 actions per player
    - extract_keywords_from_scenario: Extract keywords from text
    - calculate_keyword_score: Score keyword match for game type
    - match_structural_features: Score structural feature match

Usage:
    from backend.src.game_theory import (
        GameType, SolutionConcept, GameCharacteristics,
        GameClassifier, SolverRouter,
        GAME_CHARACTERISTICS, get_game_characteristics
    )
    
    # Classify a game context
    classifier = GameClassifier()
    result = classifier.classify(game_context)
    print(f"Game type: {result.game_type.value}")
    print(f"Confidence: {result.confidence}")
    
    # Route to solver
    router = SolverRouter()
    solver_info = router.get_solver(result.game_type)
    print(f"Solver: {solver_info['solver_name']}")
"""

from backend.src.game_theory.definitions import (
    # Enums
    Cooperation,
    GameType,
    Information,
    SolutionConcept,
    Symmetry,
    Timing,
    # Dataclass
    GameCharacteristics,
    # Registry
    GAME_CHARACTERISTICS,
    # Helper functions
    get_all_keywords,
    get_game_characteristics,
    get_games_by_solution_concept,
    get_games_by_timing,
    get_games_supporting_players,
)

from backend.src.game_theory.rules import (
    # Classes
    ClassificationResult,
    ClassificationRule,
    GameClassifier,
    SolverRouter,
    # Check functions
    calculate_keyword_score,
    check_has_binary_actions,
    check_has_incomplete_info,
    check_has_outside_options,
    check_is_multiplayer,
    check_is_repeated,
    check_is_sequential,
    check_is_simultaneous,
    check_is_two_player,
    extract_keywords_from_scenario,
    match_structural_features,
)

__all__ = [
    # Enums
    "Cooperation",
    "GameType",
    "Information",
    "SolutionConcept",
    "Symmetry",
    "Timing",
    # Dataclass
    "GameCharacteristics",
    # Registry
    "GAME_CHARACTERISTICS",
    # Helper functions from definitions
    "get_all_keywords",
    "get_game_characteristics",
    "get_games_by_solution_concept",
    "get_games_by_timing",
    "get_games_supporting_players",
    # Classes from rules
    "ClassificationResult",
    "ClassificationRule",
    "GameClassifier",
    "SolverRouter",
    # Check functions from rules
    "calculate_keyword_score",
    "check_has_binary_actions",
    "check_has_incomplete_info",
    "check_has_outside_options",
    "check_is_multiplayer",
    "check_is_repeated",
    "check_is_sequential",
    "check_is_simultaneous",
    "check_is_two_player",
    "extract_keywords_from_scenario",
    "match_structural_features",
]
