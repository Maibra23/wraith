"""
Game Theory Data Models

These models represent game-theoretic concepts extracted from scenarios
"""

from pydantic import BaseModel, Field, validator
from typing import Optional, List, Dict
from enum import Enum


class Player(BaseModel):
    """
    A player in the game
    
    Example:
        Player(id="player_1", label="Employee", role="negotiator")
    """
    id: str = Field(..., description="Unique player identifier (e.g., 'player_1')")
    label: str = Field(..., description="Human-readable name (e.g., 'Employee', 'You', 'Competitor')")
    role: Optional[str] = Field(None, description="Additional context about player's role")
    
    @validator('id')
    def id_must_be_valid(cls, v):
        if not v or not v.strip():
            raise ValueError('Player ID cannot be empty')
        return v.strip()


class Payoff(BaseModel):
    """
    A payoff for a specific outcome
    
    Example:
        Payoff(
            player="player_1",
            outcome="accept_offer",
            value=55000.0,
            unit="USD"
        )
    """
    player: str = Field(..., description="Player ID this payoff belongs to")
    outcome: str = Field(..., description="Action profile or outcome description")
    value: float = Field(..., description="Numeric payoff value")
    unit: Optional[str] = Field(None, description="Unit of measurement (USD, points, etc.)")


class GameContext(BaseModel):
    """
    Structured game elements extracted from natural language scenario
    
    This is what the LLM outputs when parsing user input
    
    Example:
        GameContext(
            players=[
                Player(id="player_1", label="Employee"),
                Player(id="player_2", label="Employer")
            ],
            actions={
                "player_1": ["accept", "counter_offer", "reject"],
                "player_2": ["offer_high", "offer_low", "withdraw"]
            },
            payoffs=[
                Payoff(player="player_1", outcome="accept_55k", value=55000, unit="USD")
            ],
            timing="sequential",
            information="complete",
            confidence=0.87,
            ambiguities=["Exact employer budget unclear"]
        )
    """
    players: List[Player] = Field(..., description="All players in the game")
    actions: Dict[str, List[str]] = Field(..., description="Available actions per player")
    payoffs: List[Payoff] = Field(default_factory=list, description="Known or inferred payoffs")
    timing: str = Field(..., description="simultaneous, sequential, or repeated")
    information: str = Field(..., description="complete, incomplete, or asymmetric")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Parser confidence in extraction")
    ambiguities: List[str] = Field(default_factory=list, description="Unclear elements flagged")
    
    # Additional context
    power_dynamics: Optional[str] = Field(None, description="Description of power asymmetries")
    outside_options: Optional[Dict[str, float]] = Field(None, description="BATNA values per player")
    constraints: List[str] = Field(default_factory=list, description="Any constraints mentioned")
    
    @validator('players')
    def must_have_valid_players(cls, v):
        if len(v) < 2:
            raise ValueError('Game must have at least 2 players')
        if len(v) > 5:
            raise ValueError('Maximum 5 players supported')
        return v
    
    @validator('timing')
    def timing_must_be_valid(cls, v):
        valid = ['simultaneous', 'sequential', 'repeated']
        if v.lower() not in valid:
            raise ValueError(f'Timing must be one of {valid}')
        return v.lower()
    
    @validator('information')
    def information_must_be_valid(cls, v):
        valid = ['complete', 'incomplete', 'asymmetric']
        if v.lower() not in valid:
            raise ValueError(f'Information must be one of {valid}')
        return v.lower()


class GameClassification(BaseModel):
    """
    Game type classification result
    
    Output of the classification step
    
    Example:
        GameClassification(
            primary_classification="nash_bargaining",
            confidence=0.85,
            reasoning="Sequential negotiation with surplus to split",
            alternative_classifications=[
                {"type": "ultimatum_game", "confidence": 0.12}
            ],
            key_features=["sequential", "bargaining", "outside_option"]
        )
    """
    primary_classification: str = Field(..., description="Main game type identified")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Classification confidence")
    reasoning: str = Field(..., description="Why this classification was chosen")
    alternative_classifications: List[Dict[str, float]] = Field(
        default_factory=list,
        description="Other possible classifications with confidence scores"
    )
    key_features: List[str] = Field(
        default_factory=list,
        description="Key features that led to this classification"
    )
    
    @validator('primary_classification')
    def classification_must_be_valid(cls, v):
        # Import here to avoid circular dependency
        from backend.src.game_theory.definitions import GameType
        valid_types = [gt.value for gt in GameType]
        if v not in valid_types:
            raise ValueError(f'Unknown game type: {v}. Must be one of {valid_types}')
        return v


class EquilibriumResult(BaseModel):
    """
    Game theory equilibrium solution
    
    Output of the solver
    
    Example:
        EquilibriumResult(
            equilibrium_type="nash",
            strategies={"player_1": "defect", "player_2": "defect"},
            payoffs={"player_1": 1.0, "player_2": 1.0},
            is_pure_strategy=True,
            is_pareto_optimal=False,
            stability_explanation="No player can improve by unilateral deviation"
        )
    """
    equilibrium_type: str = Field(..., description="nash, subgame_perfect, bayesian, etc.")
    strategies: Dict[str, str] = Field(..., description="Player ID to action mapping")
    payoffs: Dict[str, float] = Field(..., description="Player ID to payoff mapping")
    is_pure_strategy: bool = Field(..., description="True if pure strategy equilibrium")
    is_pareto_optimal: Optional[bool] = Field(None, description="Whether outcome is Pareto efficient")
    stability_explanation: str = Field(..., description="Why this is an equilibrium")
    
    @validator('strategies', 'payoffs')
    def dicts_must_have_same_players(cls, v, values):
        # Ensure strategies and payoffs have same keys
        if 'strategies' in values and len(v) != len(values['strategies']):
            raise ValueError('Strategies and payoffs must have same players')
        return v


class BargainingSolution(BaseModel):
    """
    Nash bargaining solution
    
    Specific to bargaining games
    
    Example:
        BargainingSolution(
            equilibrium_split={"player_1": 58000, "player_2": 2000},
            bargaining_power={"player_1": 0.6, "player_2": 0.4},
            reservation_values={"player_1": 50000, "player_2": 55000},
            total_surplus=60000,
            deal_reached=True
        )
    """
    equilibrium_split: Dict[str, float] = Field(..., description="Final payoffs per player")
    bargaining_power: Dict[str, float] = Field(..., description="Bargaining power (0-1) per player")
    reservation_values: Dict[str, float] = Field(..., description="BATNA/disagreement point per player")
    total_surplus: float = Field(..., description="Total value to be split")
    deal_reached: bool = Field(..., description="Whether agreement is possible")
    
    @validator('bargaining_power')
    def power_must_sum_to_one(cls, v):
        total = sum(v.values())
        if abs(total - 1.0) > 1e-6:
            raise ValueError(f'Bargaining power must sum to 1.0, got {total}')
        return v
    
    @validator('equilibrium_split')
    def split_must_not_exceed_surplus(cls, v, values):
        if 'total_surplus' in values:
            total_split = sum(v.values())
            if total_split > values['total_surplus'] + 1e-6:
                raise ValueError(f'Split ({total_split}) exceeds surplus ({values["total_surplus"]})')
        return v
    
    @validator('equilibrium_split')
    def split_must_respect_reservation_values(cls, v, values):
        if 'reservation_values' in values and 'deal_reached' in values:
            if values['deal_reached']:
                for player, split in v.items():
                    if player in values['reservation_values']:
                        if split < values['reservation_values'][player] - 1e-6:
                            raise ValueError(
                                f'Player {player} gets {split} which is below '
                                f'reservation value {values["reservation_values"][player]}'
                            )
        return v


class SequentialGameNode(BaseModel):
    """
    A node in a sequential game tree
    
    Example:
        SequentialGameNode(
            node_id="node_1",
            player="player_1",
            actions=["enter", "stay_out"],
            children={"enter": "node_2", "stay_out": "terminal_1"},
            is_terminal=False
        )
    """
    node_id: str = Field(..., description="Unique node identifier")
    player: Optional[str] = Field(None, description="Player who moves at this node (None if terminal)")
    actions: List[str] = Field(default_factory=list, description="Available actions at this node")
    children: Dict[str, str] = Field(default_factory=dict, description="Action to child node ID mapping")
    payoffs: Optional[Dict[str, float]] = Field(None, description="Terminal node payoffs")
    is_terminal: bool = Field(..., description="Whether this is a terminal node")
    
    @validator('actions', 'children')
    def terminal_nodes_have_no_actions(cls, v, values):
        if 'is_terminal' in values and values['is_terminal']:
            if len(v) > 0:
                raise ValueError('Terminal nodes cannot have actions or children')
        return v


class SequentialGame(BaseModel):
    """
    Sequential game represented as tree
    
    Example:
        SequentialGame(
            root="node_1",
            nodes={
                "node_1": SequentialGameNode(...),
                "node_2": SequentialGameNode(...),
                "terminal_1": SequentialGameNode(is_terminal=True, payoffs={...})
            }
        )
    """
    root: str = Field(..., description="ID of root node")
    nodes: Dict[str, SequentialGameNode] = Field(..., description="All nodes in tree")
    
    @validator('root')
    def root_must_exist(cls, v, values):
        if 'nodes' in values and v not in values['nodes']:
            raise ValueError(f'Root node {v} not found in nodes')
        return v