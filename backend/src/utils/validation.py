"""
Validation utilities and helpers.

Common validation functions used across models and handlers.
"""

from typing import List


def validate_probability(value: float) -> float:
    """
    Ensure value is a valid probability (0-1).
    
    Args:
        value: The value to validate
        
    Returns:
        The validated value
        
    Raises:
        ValueError: If value is outside 0-1 range
        
    Example:
        >>> validate_probability(0.5)
        0.5
        >>> validate_probability(1.5)
        ValueError: Probability must be 0-1, got 1.5
    """
    if not 0.0 <= value <= 1.0:
        raise ValueError(f'Probability must be 0-1, got {value}')
    return value


def validate_player_count(players: List) -> List:
    """
    Ensure valid number of players.
    
    Games must have 2-5 players. Single-player scenarios are
    decision problems, not games. More than 5 players becomes
    computationally intractable for exact equilibrium computation.
    
    Args:
        players: List of players
        
    Returns:
        The validated list
        
    Raises:
        ValueError: If player count is outside 2-5 range
        
    Example:
        >>> validate_player_count([p1, p2])
        [p1, p2]
        >>> validate_player_count([p1])
        ValueError: Minimum 2 players required
    """
    if len(players) < 2:
        raise ValueError('Minimum 2 players required')
    if len(players) > 5:
        raise ValueError('Maximum 5 players supported')
    return players


# Valid game types recognized by the system
VALID_GAME_TYPES = [
    'prisoners_dilemma',
    'battle_of_sexes',
    'coordination_game',
    'nash_bargaining',
    'ultimatum_game',
    'stackelberg_competition',
    'sequential_strategic',
    'signaling_game',
    'auction',
    'repeated_game',
]


def validate_game_type(game_type: str) -> str:
    """
    Ensure game type is recognized.
    
    Validates that the game type is one of the supported types
    that the system knows how to analyze.
    
    Args:
        game_type: The game type string to validate
        
    Returns:
        The validated game type
        
    Raises:
        ValueError: If game type is not recognized
        
    Example:
        >>> validate_game_type('nash_bargaining')
        'nash_bargaining'
        >>> validate_game_type('unknown_game')
        ValueError: Unknown game type: unknown_game
    """
    if game_type not in VALID_GAME_TYPES:
        raise ValueError(f'Unknown game type: {game_type}')
    return game_type


def validate_equilibrium_type(equilibrium_type: str) -> str:
    """
    Ensure equilibrium type is recognized.
    
    Args:
        equilibrium_type: The equilibrium type string to validate
        
    Returns:
        The validated equilibrium type
        
    Raises:
        ValueError: If equilibrium type is not recognized
        
    Example:
        >>> validate_equilibrium_type('nash')
        'nash'
        >>> validate_equilibrium_type('invalid')
        ValueError: Unknown equilibrium type: invalid
    """
    valid_types = ['nash', 'subgame_perfect', 'bayesian', 'dominant_strategy']
    if equilibrium_type not in valid_types:
        raise ValueError(f'Unknown equilibrium type: {equilibrium_type}')
    return equilibrium_type


def validate_visualization_type(viz_type: str) -> str:
    """
    Ensure visualization type is recognized.
    
    Args:
        viz_type: The visualization type string to validate
        
    Returns:
        The validated visualization type
        
    Raises:
        ValueError: If visualization type is not recognized
        
    Example:
        >>> validate_visualization_type('matrix')
        'matrix'
        >>> validate_visualization_type('pie')
        ValueError: Unknown visualization type: pie
    """
    valid_types = ['matrix', 'tree', 'bar', 'none']
    if viz_type not in valid_types:
        raise ValueError(f'Unknown visualization type: {viz_type}')
    return viz_type


def validate_language(language: str) -> str:
    """
    Validate and normalize language code.
    
    Converts to lowercase and validates against supported languages.
    
    Args:
        language: The language code to validate
        
    Returns:
        Normalized lowercase language code
        
    Raises:
        ValueError: If language is not supported
        
    Example:
        >>> validate_language('EN')
        'en'
        >>> validate_language('fr')
        ValueError: Language must be "en" or "sv"
    """
    normalized = language.lower()
    if normalized not in ['en', 'sv']:
        raise ValueError('Language must be "en" or "sv"')
    return normalized


def validate_scenario_length(scenario: str, min_length: int = 10, max_length: int = 5000) -> str:
    """
    Validate scenario text length.
    
    Strips whitespace and validates length bounds.
    
    Args:
        scenario: The scenario text
        min_length: Minimum allowed length (default 10)
        max_length: Maximum allowed length (default 5000)
        
    Returns:
        Trimmed scenario text
        
    Raises:
        ValueError: If scenario is empty, too short, or too long
        
    Example:
        >>> validate_scenario_length("Short text")
        'Short text'
        >>> validate_scenario_length("Hi")
        ValueError: Scenario must be at least 10 characters
    """
    stripped = scenario.strip()
    if not stripped:
        raise ValueError('Scenario cannot be empty or whitespace only')
    if len(stripped) < min_length:
        raise ValueError(f'Scenario must be at least {min_length} characters')
    if len(stripped) > max_length:
        raise ValueError(f'Scenario must be at most {max_length} characters')
    return stripped
