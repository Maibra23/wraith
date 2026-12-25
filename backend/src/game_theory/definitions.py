"""
Game Theory Definitions Module.

This module contains all foundational game theory definitions:
- GameType: Enum of all 35 supported game types
- SolutionConcept: Enum of solution concepts (Nash, SPE, etc.)
- Supporting enums: Timing, Information, Cooperation, Symmetry
- GameCharacteristics: Dataclass describing each game type
- GAME_CHARACTERISTICS: Registry mapping GameType to characteristics
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Optional, Set


class GameType(Enum):
    """
    All 35 supported game types.
    
    Organized by category:
    - Classic 2x2 Games: prisoners_dilemma, chicken, stag_hunt, battle_of_sexes,
                         matching_pennies, deadlock, harmony, coordination
    - Bargaining Games: nash_bargaining, ultimatum_game, alternating_offers,
                        divide_dollar, kalai_smorodinsky
    - Sequential Games: stackelberg, centipede, trust_game, entry_deterrence
    - Repeated Games: repeated_prisoners_dilemma, grim_trigger, tit_for_tat,
                      forgiving_tit_for_tat
    - Multi-player Games: public_goods, tragedy_of_commons, volunteer_dilemma,
                          minority_game
    - Signaling Games: beer_quiche, job_market_signaling, cheap_talk
    - Auction Games: first_price_auction, second_price_auction,
                     all_pay_auction, common_value_auction
    """
    
    # Classic 2x2 Games
    PRISONERS_DILEMMA = "prisoners_dilemma"
    CHICKEN = "chicken"
    STAG_HUNT = "stag_hunt"
    BATTLE_OF_SEXES = "battle_of_sexes"
    MATCHING_PENNIES = "matching_pennies"
    DEADLOCK = "deadlock"
    HARMONY = "harmony"
    COORDINATION = "coordination"
    
    # Bargaining Games
    NASH_BARGAINING = "nash_bargaining"
    ULTIMATUM_GAME = "ultimatum_game"
    ALTERNATING_OFFERS = "alternating_offers"
    DIVIDE_DOLLAR = "divide_dollar"
    KALAI_SMORODINSKY = "kalai_smorodinsky"
    
    # Sequential Games
    STACKELBERG = "stackelberg"
    CENTIPEDE = "centipede"
    TRUST_GAME = "trust_game"
    ENTRY_DETERRENCE = "entry_deterrence"
    
    # Repeated Games
    REPEATED_PRISONERS_DILEMMA = "repeated_prisoners_dilemma"
    GRIM_TRIGGER = "grim_trigger"
    TIT_FOR_TAT = "tit_for_tat"
    FORGIVING_TIT_FOR_TAT = "forgiving_tit_for_tat"
    
    # Multi-player Games
    PUBLIC_GOODS = "public_goods"
    TRAGEDY_OF_COMMONS = "tragedy_of_commons"
    VOLUNTEER_DILEMMA = "volunteer_dilemma"
    MINORITY_GAME = "minority_game"
    
    # Signaling Games
    BEER_QUICHE = "beer_quiche"
    JOB_MARKET_SIGNALING = "job_market_signaling"
    CHEAP_TALK = "cheap_talk"
    
    # Auction Games
    FIRST_PRICE_AUCTION = "first_price_auction"
    SECOND_PRICE_AUCTION = "second_price_auction"
    ALL_PAY_AUCTION = "all_pay_auction"
    COMMON_VALUE_AUCTION = "common_value_auction"

    # Cooperative / Coalition Games
    COALITION_GAME = "coalition_game"
    COST_SHARING_GAME = "cost_sharing_game"
    VOTING_GAME = "voting_game"


class SolutionConcept(Enum):
    """
    Solution concepts for game theory analysis.
    
    Each game type requires one or more solution concepts:
    - NASH_EQUILIBRIUM: Standard Nash equilibrium
    - SUBGAME_PERFECT: Subgame perfect equilibrium (sequential games)
    - BAYESIAN_NASH: Bayesian Nash equilibrium (incomplete information)
    - CORRELATED: Correlated equilibrium
    - NASH_BARGAINING: Nash bargaining solution
    - DOMINANT_STRATEGY: Dominant strategy equilibrium
    - MIXED_STRATEGY: Mixed strategy Nash equilibrium
    - TREMBLING_HAND: Trembling hand perfect equilibrium
    - MINIMAX: Minimax / value of zero-sum game (mixed strategy)
    """
    
    NASH_EQUILIBRIUM = "nash_equilibrium"
    SUBGAME_PERFECT = "subgame_perfect"
    BAYESIAN_NASH = "bayesian_nash"
    CORRELATED = "correlated"
    NASH_BARGAINING_SOLUTION = "nash_bargaining_solution"
    DOMINANT_STRATEGY = "dominant_strategy"
    MIXED_STRATEGY = "mixed_strategy"
    TREMBLING_HAND = "trembling_hand"
    MINIMAX = "minimax"
    SHAPLEY_VALUE = "shapley_value"


class Timing(Enum):
    """Game timing structure."""
    
    SIMULTANEOUS = "simultaneous"
    SEQUENTIAL = "sequential"
    REPEATED = "repeated"


class Information(Enum):
    """Information structure in the game."""
    
    COMPLETE = "complete"
    INCOMPLETE = "incomplete"
    ASYMMETRIC = "asymmetric"


class Cooperation(Enum):
    """Cooperation structure of the game."""
    
    NON_COOPERATIVE = "non_cooperative"
    COOPERATIVE = "cooperative"
    MIXED = "mixed"


class Symmetry(Enum):
    """Symmetry of player roles in the game."""
    
    SYMMETRIC = "symmetric"
    ASYMMETRIC = "asymmetric"


@dataclass
class GameCharacteristics:
    """
    Complete characteristics of a game type.
    
    Used by the classifier and solver router to:
    1. Match scenarios to game types based on features
    2. Select appropriate solution concepts
    3. Route to the correct solver
    
    Attributes:
        game_type: The GameType enum value
        name: Human-readable name
        description: Brief description of the game
        timing: When players make decisions
        information: What players know
        cooperation: Whether binding agreements are possible
        symmetry: Whether players have symmetric roles
        num_players: Valid player counts (min, max)
        solution_concepts: Applicable solution concepts in priority order
        keywords: Keywords that suggest this game type
        typical_payoff_structure: Description of typical payoff relationships
        has_dominant_strategy: Whether a dominant strategy typically exists
        is_zero_sum: Whether the game is zero-sum
        pareto_optimal_equilibrium: Whether equilibrium is typically Pareto optimal
    """
    
    game_type: GameType
    name: str
    description: str
    timing: Timing
    information: Information
    cooperation: Cooperation
    symmetry: Symmetry
    num_players: tuple  # (min, max)
    solution_concepts: List[SolutionConcept]
    keywords: Set[str] = field(default_factory=set)
    typical_payoff_structure: str = ""
    has_dominant_strategy: bool = False
    is_zero_sum: bool = False
    pareto_optimal_equilibrium: bool = True


# Complete GAME_CHARACTERISTICS registry for all 35 game types
GAME_CHARACTERISTICS: dict = {
    
    # =========================================================================
    # CLASSIC 2x2 GAMES
    # =========================================================================
    
    GameType.PRISONERS_DILEMMA: GameCharacteristics(
        game_type=GameType.PRISONERS_DILEMMA,
        name="Prisoner's Dilemma",
        description="Both players have a dominant strategy to defect, but mutual cooperation is Pareto superior",
        timing=Timing.SIMULTANEOUS,
        information=Information.COMPLETE,
        cooperation=Cooperation.NON_COOPERATIVE,
        symmetry=Symmetry.SYMMETRIC,
        num_players=(2, 2),
        solution_concepts=[SolutionConcept.DOMINANT_STRATEGY, SolutionConcept.NASH_EQUILIBRIUM],
        keywords={"cooperate", "defect", "betray", "confess", "silent", "trust", "dilemma",
                  "free rider", "collective action", "temptation", "arms race", "price war",
                  "social dilemma", "mutual defection", "competitive pressure"},
        typical_payoff_structure="T > R > P > S where T=temptation, R=reward, P=punishment, S=sucker",
        has_dominant_strategy=True,
        is_zero_sum=False,
        pareto_optimal_equilibrium=False
    ),
    
    GameType.CHICKEN: GameCharacteristics(
        game_type=GameType.CHICKEN,
        name="Chicken (Hawk-Dove)",
        description="Two players choose to swerve or stay; worst outcome is mutual collision",
        timing=Timing.SIMULTANEOUS,
        information=Information.COMPLETE,
        cooperation=Cooperation.NON_COOPERATIVE,
        symmetry=Symmetry.SYMMETRIC,
        num_players=(2, 2),
        solution_concepts=[SolutionConcept.NASH_EQUILIBRIUM, SolutionConcept.MIXED_STRATEGY],
        keywords={"chicken", "hawk", "dove", "swerve", "dare", "escalate", "back down", 
                  "collision", "confrontation", "brinkmanship"},
        typical_payoff_structure="T > R > S > P where mutual dare (P) is worst",
        has_dominant_strategy=False,
        is_zero_sum=False,
        pareto_optimal_equilibrium=True
    ),
    
    GameType.STAG_HUNT: GameCharacteristics(
        game_type=GameType.STAG_HUNT,
        name="Stag Hunt",
        description="Coordination game where cooperation yields highest payoff but requires mutual trust",
        timing=Timing.SIMULTANEOUS,
        information=Information.COMPLETE,
        cooperation=Cooperation.NON_COOPERATIVE,
        symmetry=Symmetry.SYMMETRIC,
        num_players=(2, 2),
        solution_concepts=[SolutionConcept.NASH_EQUILIBRIUM, SolutionConcept.CORRELATED],
        keywords={"stag", "hare", "hunt", "coordinate", "risky", "safe", "team",
                  "collaboration", "joint effort", "mutual benefit", "assurance game",
                  "team project", "collective effort", "trust but verify"},
        typical_payoff_structure="R > T > P > S where mutual stag (R) is best",
        has_dominant_strategy=False,
        is_zero_sum=False,
        pareto_optimal_equilibrium=True
    ),
    
    GameType.BATTLE_OF_SEXES: GameCharacteristics(
        game_type=GameType.BATTLE_OF_SEXES,
        name="Battle of the Sexes",
        description="Coordination game with asymmetric preferences; players prefer different equilibria",
        timing=Timing.SIMULTANEOUS,
        information=Information.COMPLETE,
        cooperation=Cooperation.NON_COOPERATIVE,
        symmetry=Symmetry.ASYMMETRIC,
        num_players=(2, 2),
        solution_concepts=[SolutionConcept.NASH_EQUILIBRIUM, SolutionConcept.MIXED_STRATEGY, 
                          SolutionConcept.CORRELATED],
        keywords={"coordinate", "preference", "compromise", "date", "movie", "concert", 
                  "together", "apart", "agree", "meeting"},
        typical_payoff_structure="Both prefer coordination but each prefers different coordinated outcome",
        has_dominant_strategy=False,
        is_zero_sum=False,
        pareto_optimal_equilibrium=True
    ),
    
    GameType.MATCHING_PENNIES: GameCharacteristics(
        game_type=GameType.MATCHING_PENNIES,
        name="Matching Pennies",
        description="Zero-sum game where one player wants to match, the other to mismatch",
        timing=Timing.SIMULTANEOUS,
        information=Information.COMPLETE,
        cooperation=Cooperation.NON_COOPERATIVE,
        symmetry=Symmetry.ASYMMETRIC,
        num_players=(2, 2),
        solution_concepts=[SolutionConcept.MIXED_STRATEGY],
        keywords={"match", "mismatch", "heads", "tails", "guess", "hide", "seek", 
                  "pursue", "evade", "zero-sum", "opposite"},
        typical_payoff_structure="Zero-sum: one player wins when matched, other when mismatched",
        has_dominant_strategy=False,
        is_zero_sum=True,
        pareto_optimal_equilibrium=True
    ),
    
    GameType.DEADLOCK: GameCharacteristics(
        game_type=GameType.DEADLOCK,
        name="Deadlock",
        description="Both players have a dominant strategy and the equilibrium is Pareto optimal",
        timing=Timing.SIMULTANEOUS,
        information=Information.COMPLETE,
        cooperation=Cooperation.NON_COOPERATIVE,
        symmetry=Symmetry.SYMMETRIC,
        num_players=(2, 2),
        solution_concepts=[SolutionConcept.DOMINANT_STRATEGY, SolutionConcept.NASH_EQUILIBRIUM],
        keywords={"deadlock", "defect", "no cooperation", "impasse", "stalemate"},
        typical_payoff_structure="T > P > R > S - defection is dominant and efficient",
        has_dominant_strategy=True,
        is_zero_sum=False,
        pareto_optimal_equilibrium=True
    ),
    
    GameType.HARMONY: GameCharacteristics(
        game_type=GameType.HARMONY,
        name="Harmony",
        description="Cooperation is a dominant strategy for both players",
        timing=Timing.SIMULTANEOUS,
        information=Information.COMPLETE,
        cooperation=Cooperation.NON_COOPERATIVE,
        symmetry=Symmetry.SYMMETRIC,
        num_players=(2, 2),
        solution_concepts=[SolutionConcept.DOMINANT_STRATEGY, SolutionConcept.NASH_EQUILIBRIUM],
        keywords={"harmony", "cooperate", "mutual benefit", "aligned", "win-win"},
        typical_payoff_structure="R > T > S > P - cooperation is dominant and efficient",
        has_dominant_strategy=True,
        is_zero_sum=False,
        pareto_optimal_equilibrium=True
    ),
    
    GameType.COORDINATION: GameCharacteristics(
        game_type=GameType.COORDINATION,
        name="Pure Coordination",
        description="Players have identical preferences and want to coordinate on same action",
        timing=Timing.SIMULTANEOUS,
        information=Information.COMPLETE,
        cooperation=Cooperation.NON_COOPERATIVE,
        symmetry=Symmetry.SYMMETRIC,
        num_players=(2, 2),
        solution_concepts=[SolutionConcept.NASH_EQUILIBRIUM, SolutionConcept.CORRELATED],
        keywords={"coordinate", "same", "standard", "convention", "focal point", 
                  "align", "synchronize", "match"},
        typical_payoff_structure="Players get positive payoff only when choosing same action",
        has_dominant_strategy=False,
        is_zero_sum=False,
        pareto_optimal_equilibrium=True
    ),
    
    # =========================================================================
    # BARGAINING GAMES
    # =========================================================================
    
    GameType.NASH_BARGAINING: GameCharacteristics(
        game_type=GameType.NASH_BARGAINING,
        name="Nash Bargaining",
        description="Two parties negotiate division of surplus with disagreement point",
        timing=Timing.SIMULTANEOUS,
        information=Information.COMPLETE,
        cooperation=Cooperation.COOPERATIVE,
        symmetry=Symmetry.ASYMMETRIC,
        num_players=(2, 2),
        solution_concepts=[SolutionConcept.NASH_BARGAINING_SOLUTION],
        keywords={"negotiate", "bargain", "split", "surplus", "agreement", "deal", 
                  "offer", "reservation", "batna", "outside option", "walk away", "salary"},
        typical_payoff_structure="Division of fixed surplus, both better than disagreement point",
        has_dominant_strategy=False,
        is_zero_sum=False,
        pareto_optimal_equilibrium=True
    ),
    
    GameType.ULTIMATUM_GAME: GameCharacteristics(
        game_type=GameType.ULTIMATUM_GAME,
        name="Ultimatum Game",
        description="Proposer makes take-it-or-leave-it offer; responder accepts or rejects",
        timing=Timing.SEQUENTIAL,
        information=Information.COMPLETE,
        cooperation=Cooperation.NON_COOPERATIVE,
        symmetry=Symmetry.ASYMMETRIC,
        num_players=(2, 2),
        solution_concepts=[SolutionConcept.SUBGAME_PERFECT, SolutionConcept.NASH_EQUILIBRIUM],
        keywords={"ultimatum", "take it or leave it", "final offer", "accept", "reject", 
                  "propose", "respond", "one shot"},
        typical_payoff_structure="Proposer offers split; responder chooses accept/reject",
        has_dominant_strategy=False,
        is_zero_sum=False,
        pareto_optimal_equilibrium=True
    ),
    
    GameType.ALTERNATING_OFFERS: GameCharacteristics(
        game_type=GameType.ALTERNATING_OFFERS,
        name="Alternating Offers (Rubinstein)",
        description="Players take turns making offers with time discounting",
        timing=Timing.SEQUENTIAL,
        information=Information.COMPLETE,
        cooperation=Cooperation.NON_COOPERATIVE,
        symmetry=Symmetry.SYMMETRIC,
        num_players=(2, 2),
        solution_concepts=[SolutionConcept.SUBGAME_PERFECT],
        keywords={"alternating", "counter offer", "back and forth", "rounds", "discount", 
                  "patience", "impatience", "delay cost"},
        typical_payoff_structure="Value shrinks each round; patient player has advantage",
        has_dominant_strategy=False,
        is_zero_sum=False,
        pareto_optimal_equilibrium=True
    ),
    
    GameType.DIVIDE_DOLLAR: GameCharacteristics(
        game_type=GameType.DIVIDE_DOLLAR,
        name="Divide the Dollar",
        description="Players simultaneously demand share; if total exceeds 100%, both get nothing",
        timing=Timing.SIMULTANEOUS,
        information=Information.COMPLETE,
        cooperation=Cooperation.NON_COOPERATIVE,
        symmetry=Symmetry.SYMMETRIC,
        num_players=(2, 2),
        solution_concepts=[SolutionConcept.NASH_EQUILIBRIUM],
        keywords={"divide", "dollar", "demand", "share", "claim", "greedy", "fair"},
        typical_payoff_structure="Get demand if sum <= 100%; else both get 0",
        has_dominant_strategy=False,
        is_zero_sum=False,
        pareto_optimal_equilibrium=True
    ),
    
    GameType.KALAI_SMORODINSKY: GameCharacteristics(
        game_type=GameType.KALAI_SMORODINSKY,
        name="Kalai-Smorodinsky Bargaining",
        description="Bargaining solution based on monotonicity and equal gains relative to ideal",
        timing=Timing.SIMULTANEOUS,
        information=Information.COMPLETE,
        cooperation=Cooperation.COOPERATIVE,
        symmetry=Symmetry.ASYMMETRIC,
        num_players=(2, 2),
        solution_concepts=[SolutionConcept.NASH_BARGAINING_SOLUTION],
        keywords={"fair", "proportional", "ideal point", "monotonic", "equal ratio"},
        typical_payoff_structure="Split proportional to maximum achievable gains",
        has_dominant_strategy=False,
        is_zero_sum=False,
        pareto_optimal_equilibrium=True
    ),
    
    # =========================================================================
    # SEQUENTIAL GAMES
    # =========================================================================
    
    GameType.STACKELBERG: GameCharacteristics(
        game_type=GameType.STACKELBERG,
        name="Stackelberg Competition",
        description="Leader moves first, follower observes and responds",
        timing=Timing.SEQUENTIAL,
        information=Information.COMPLETE,
        cooperation=Cooperation.NON_COOPERATIVE,
        symmetry=Symmetry.ASYMMETRIC,
        num_players=(2, 2),
        solution_concepts=[SolutionConcept.SUBGAME_PERFECT],
        keywords={"leader", "follower", "first mover", "commit", "observe", "respond", 
                  "quantity", "price", "competition"},
        typical_payoff_structure="Leader commits to action; follower best-responds",
        has_dominant_strategy=False,
        is_zero_sum=False,
        pareto_optimal_equilibrium=True
    ),
    
    GameType.CENTIPEDE: GameCharacteristics(
        game_type=GameType.CENTIPEDE,
        name="Centipede Game",
        description="Players alternate between taking or passing; pot grows but taking ends game",
        timing=Timing.SEQUENTIAL,
        information=Information.COMPLETE,
        cooperation=Cooperation.NON_COOPERATIVE,
        symmetry=Symmetry.SYMMETRIC,
        num_players=(2, 2),
        solution_concepts=[SolutionConcept.SUBGAME_PERFECT],
        keywords={"take", "pass", "continue", "stop", "growing pot", "backward induction", 
                  "trust", "chain"},
        typical_payoff_structure="Pot grows each round; taker gets lion's share",
        has_dominant_strategy=False,
        is_zero_sum=False,
        pareto_optimal_equilibrium=False
    ),
    
    GameType.TRUST_GAME: GameCharacteristics(
        game_type=GameType.TRUST_GAME,
        name="Trust Game (Investment Game)",
        description="Trustor sends money that gets multiplied; trustee decides how much to return",
        timing=Timing.SEQUENTIAL,
        information=Information.COMPLETE,
        cooperation=Cooperation.NON_COOPERATIVE,
        symmetry=Symmetry.ASYMMETRIC,
        num_players=(2, 2),
        solution_concepts=[SolutionConcept.SUBGAME_PERFECT],
        keywords={"trust", "invest", "return", "send", "keep", "multiply", "reciprocate", 
                  "betray", "trustworthy"},
        typical_payoff_structure="Sent amount multiplied; trustee divides multiplied amount",
        has_dominant_strategy=False,
        is_zero_sum=False,
        pareto_optimal_equilibrium=False
    ),
    
    GameType.ENTRY_DETERRENCE: GameCharacteristics(
        game_type=GameType.ENTRY_DETERRENCE,
        name="Entry Deterrence",
        description="Incumbent decides whether to deter entry; entrant decides whether to enter",
        timing=Timing.SEQUENTIAL,
        information=Information.COMPLETE,
        cooperation=Cooperation.NON_COOPERATIVE,
        symmetry=Symmetry.ASYMMETRIC,
        num_players=(2, 2),
        solution_concepts=[SolutionConcept.SUBGAME_PERFECT],
        keywords={"entry", "deter", "incumbent", "entrant", "market", "compete", 
                  "accommodate", "fight", "predatory"},
        typical_payoff_structure="Incumbent prefers monopoly; entrant prefers duopoly to staying out",
        has_dominant_strategy=False,
        is_zero_sum=False,
        pareto_optimal_equilibrium=True
    ),
    
    # =========================================================================
    # REPEATED GAMES
    # =========================================================================
    
    GameType.REPEATED_PRISONERS_DILEMMA: GameCharacteristics(
        game_type=GameType.REPEATED_PRISONERS_DILEMMA,
        name="Repeated Prisoner's Dilemma",
        description="Prisoner's dilemma played multiple times with memory of past actions",
        timing=Timing.REPEATED,
        information=Information.COMPLETE,
        cooperation=Cooperation.NON_COOPERATIVE,
        symmetry=Symmetry.SYMMETRIC,
        num_players=(2, 2),
        solution_concepts=[SolutionConcept.SUBGAME_PERFECT, SolutionConcept.NASH_EQUILIBRIUM],
        keywords={"repeated", "iterated", "multiple rounds", "history", "reputation", 
                  "long term", "ongoing", "future interaction"},
        typical_payoff_structure="Same as PD but discounted future payoffs matter",
        has_dominant_strategy=False,
        is_zero_sum=False,
        pareto_optimal_equilibrium=True
    ),
    
    GameType.GRIM_TRIGGER: GameCharacteristics(
        game_type=GameType.GRIM_TRIGGER,
        name="Grim Trigger Strategy",
        description="Cooperate until defection, then defect forever",
        timing=Timing.REPEATED,
        information=Information.COMPLETE,
        cooperation=Cooperation.NON_COOPERATIVE,
        symmetry=Symmetry.SYMMETRIC,
        num_players=(2, 2),
        solution_concepts=[SolutionConcept.SUBGAME_PERFECT],
        keywords={"grim", "trigger", "punishment", "forever", "harsh", "no forgiveness"},
        typical_payoff_structure="Cooperation sustained by threat of permanent punishment",
        has_dominant_strategy=False,
        is_zero_sum=False,
        pareto_optimal_equilibrium=True
    ),
    
    GameType.TIT_FOR_TAT: GameCharacteristics(
        game_type=GameType.TIT_FOR_TAT,
        name="Tit-for-Tat Strategy",
        description="Start cooperating, then copy opponent's previous action",
        timing=Timing.REPEATED,
        information=Information.COMPLETE,
        cooperation=Cooperation.NON_COOPERATIVE,
        symmetry=Symmetry.SYMMETRIC,
        num_players=(2, 2),
        solution_concepts=[SolutionConcept.NASH_EQUILIBRIUM],
        keywords={"tit for tat", "reciprocal", "mirror", "copy", "respond in kind"},
        typical_payoff_structure="Immediate reciprocation of both cooperation and defection",
        has_dominant_strategy=False,
        is_zero_sum=False,
        pareto_optimal_equilibrium=True
    ),
    
    GameType.FORGIVING_TIT_FOR_TAT: GameCharacteristics(
        game_type=GameType.FORGIVING_TIT_FOR_TAT,
        name="Forgiving Tit-for-Tat",
        description="Like tit-for-tat but occasionally forgives defection",
        timing=Timing.REPEATED,
        information=Information.COMPLETE,
        cooperation=Cooperation.NON_COOPERATIVE,
        symmetry=Symmetry.SYMMETRIC,
        num_players=(2, 2),
        solution_concepts=[SolutionConcept.NASH_EQUILIBRIUM],
        keywords={"forgiving", "generous", "second chance", "noise", "error correction"},
        typical_payoff_structure="Same as tit-for-tat but more robust to noise",
        has_dominant_strategy=False,
        is_zero_sum=False,
        pareto_optimal_equilibrium=True
    ),
    
    # =========================================================================
    # MULTI-PLAYER GAMES
    # =========================================================================
    
    GameType.PUBLIC_GOODS: GameCharacteristics(
        game_type=GameType.PUBLIC_GOODS,
        name="Public Goods Game",
        description="Players decide how much to contribute to shared pool that benefits everyone",
        timing=Timing.SIMULTANEOUS,
        information=Information.COMPLETE,
        cooperation=Cooperation.NON_COOPERATIVE,
        symmetry=Symmetry.SYMMETRIC,
        num_players=(2, 5),
        solution_concepts=[SolutionConcept.NASH_EQUILIBRIUM],
        keywords={"contribute", "public", "shared", "pool", "free ride", "collective", 
                  "provision", "club good"},
        typical_payoff_structure="Contributions multiplied and shared; free-riding tempting",
        has_dominant_strategy=True,
        is_zero_sum=False,
        pareto_optimal_equilibrium=False
    ),
    
    GameType.TRAGEDY_OF_COMMONS: GameCharacteristics(
        game_type=GameType.TRAGEDY_OF_COMMONS,
        name="Tragedy of the Commons",
        description="Shared resource depletes when individuals overuse for personal gain",
        timing=Timing.SIMULTANEOUS,
        information=Information.COMPLETE,
        cooperation=Cooperation.NON_COOPERATIVE,
        symmetry=Symmetry.SYMMETRIC,
        num_players=(2, 5),
        solution_concepts=[SolutionConcept.NASH_EQUILIBRIUM],
        keywords={"commons", "shared resource", "overuse", "deplete", "extract", 
                  "sustainable", "harvest", "fishing", "grazing"},
        typical_payoff_structure="Individual incentive to overuse depletes shared resource",
        has_dominant_strategy=False,
        is_zero_sum=False,
        pareto_optimal_equilibrium=False
    ),
    
    GameType.VOLUNTEER_DILEMMA: GameCharacteristics(
        game_type=GameType.VOLUNTEER_DILEMMA,
        name="Volunteer's Dilemma",
        description="Someone must volunteer to pay cost for everyone to benefit",
        timing=Timing.SIMULTANEOUS,
        information=Information.COMPLETE,
        cooperation=Cooperation.NON_COOPERATIVE,
        symmetry=Symmetry.SYMMETRIC,
        num_players=(2, 5),
        solution_concepts=[SolutionConcept.NASH_EQUILIBRIUM, SolutionConcept.MIXED_STRATEGY],
        keywords={"volunteer", "bystander", "step up", "cost", "benefit all", 
                  "diffusion", "responsibility"},
        typical_payoff_structure="One volunteer needed; cost for volunteer, benefit for all",
        has_dominant_strategy=False,
        is_zero_sum=False,
        pareto_optimal_equilibrium=True
    ),
    
    GameType.MINORITY_GAME: GameCharacteristics(
        game_type=GameType.MINORITY_GAME,
        name="Minority Game",
        description="Players win by being in the minority; anti-coordination",
        timing=Timing.SIMULTANEOUS,
        information=Information.COMPLETE,
        cooperation=Cooperation.NON_COOPERATIVE,
        symmetry=Symmetry.SYMMETRIC,
        num_players=(2, 5),
        solution_concepts=[SolutionConcept.MIXED_STRATEGY],
        keywords={"minority", "contrarian", "different", "opposite", "crowd", 
                  "bar", "el farol"},
        typical_payoff_structure="Minority side wins; majority side loses",
        has_dominant_strategy=False,
        is_zero_sum=False,
        pareto_optimal_equilibrium=True
    ),
    
    # =========================================================================
    # SIGNALING GAMES
    # =========================================================================
    
    GameType.BEER_QUICHE: GameCharacteristics(
        game_type=GameType.BEER_QUICHE,
        name="Beer-Quiche Game",
        description="Sender signals type through action; receiver updates beliefs and responds",
        timing=Timing.SEQUENTIAL,
        information=Information.INCOMPLETE,
        cooperation=Cooperation.NON_COOPERATIVE,
        symmetry=Symmetry.ASYMMETRIC,
        num_players=(2, 2),
        solution_concepts=[SolutionConcept.BAYESIAN_NASH, SolutionConcept.SUBGAME_PERFECT],
        keywords={"signal", "type", "bluff", "screen", "reveal", "hide", "tough", 
                  "weak", "duel"},
        typical_payoff_structure="Types prefer different signals; receiver responds to signal",
        has_dominant_strategy=False,
        is_zero_sum=False,
        pareto_optimal_equilibrium=True
    ),
    
    GameType.JOB_MARKET_SIGNALING: GameCharacteristics(
        game_type=GameType.JOB_MARKET_SIGNALING,
        name="Job Market Signaling",
        description="Workers signal ability through education; employers infer productivity",
        timing=Timing.SEQUENTIAL,
        information=Information.INCOMPLETE,
        cooperation=Cooperation.NON_COOPERATIVE,
        symmetry=Symmetry.ASYMMETRIC,
        num_players=(2, 2),
        solution_concepts=[SolutionConcept.BAYESIAN_NASH],
        keywords={"education", "degree", "credential", "signal", "ability", "productivity",
                  "hire", "wage", "screening", "certification", "qualification", "credentials",
                  "resume", "cv", "experience"},
        typical_payoff_structure="High types can afford costly signal; separating or pooling",
        has_dominant_strategy=False,
        is_zero_sum=False,
        pareto_optimal_equilibrium=True
    ),
    
    GameType.CHEAP_TALK: GameCharacteristics(
        game_type=GameType.CHEAP_TALK,
        name="Cheap Talk",
        description="Costless communication before action; credibility depends on aligned interests",
        timing=Timing.SEQUENTIAL,
        information=Information.ASYMMETRIC,
        cooperation=Cooperation.NON_COOPERATIVE,
        symmetry=Symmetry.ASYMMETRIC,
        num_players=(2, 2),
        solution_concepts=[SolutionConcept.BAYESIAN_NASH],
        keywords={"cheap talk", "message", "communicate", "announce", "declare", 
                  "credible", "babbling", "inform"},
        typical_payoff_structure="Sender sends costless message; receiver may or may not believe",
        has_dominant_strategy=False,
        is_zero_sum=False,
        pareto_optimal_equilibrium=True
    ),
    
    # =========================================================================
    # AUCTION GAMES
    # =========================================================================
    
    GameType.FIRST_PRICE_AUCTION: GameCharacteristics(
        game_type=GameType.FIRST_PRICE_AUCTION,
        name="First-Price Sealed-Bid Auction",
        description="Highest bidder wins and pays their bid",
        timing=Timing.SIMULTANEOUS,
        information=Information.INCOMPLETE,
        cooperation=Cooperation.NON_COOPERATIVE,
        symmetry=Symmetry.SYMMETRIC,
        num_players=(2, 5),
        solution_concepts=[SolutionConcept.BAYESIAN_NASH],
        keywords={"auction", "bid", "sealed", "first price", "highest bidder",
                  "pay bid", "shade", "bidder", "bidders", "tender", "procurement", "rfp"},
        typical_payoff_structure="Winner pays bid; incentive to shade below value",
        has_dominant_strategy=False,
        is_zero_sum=False,
        pareto_optimal_equilibrium=True
    ),
    
    GameType.SECOND_PRICE_AUCTION: GameCharacteristics(
        game_type=GameType.SECOND_PRICE_AUCTION,
        name="Second-Price (Vickrey) Auction",
        description="Highest bidder wins but pays second-highest bid",
        timing=Timing.SIMULTANEOUS,
        information=Information.INCOMPLETE,
        cooperation=Cooperation.NON_COOPERATIVE,
        symmetry=Symmetry.SYMMETRIC,
        num_players=(2, 5),
        solution_concepts=[SolutionConcept.DOMINANT_STRATEGY, SolutionConcept.BAYESIAN_NASH],
        keywords={"vickrey", "second price", "auction", "truthful", "honest bid"},
        typical_payoff_structure="Winner pays second bid; truthful bidding is dominant",
        has_dominant_strategy=True,
        is_zero_sum=False,
        pareto_optimal_equilibrium=True
    ),
    
    GameType.ALL_PAY_AUCTION: GameCharacteristics(
        game_type=GameType.ALL_PAY_AUCTION,
        name="All-Pay Auction",
        description="All bidders pay their bids regardless of winning",
        timing=Timing.SIMULTANEOUS,
        information=Information.INCOMPLETE,
        cooperation=Cooperation.NON_COOPERATIVE,
        symmetry=Symmetry.SYMMETRIC,
        num_players=(2, 5),
        solution_concepts=[SolutionConcept.BAYESIAN_NASH, SolutionConcept.MIXED_STRATEGY],
        keywords={"all pay", "war of attrition", "contest", "lobbying", "campaign", 
                  "everyone pays"},
        typical_payoff_structure="All pay bids; highest bidder wins prize",
        has_dominant_strategy=False,
        is_zero_sum=False,
        pareto_optimal_equilibrium=False
    ),
    
    GameType.COMMON_VALUE_AUCTION: GameCharacteristics(
        game_type=GameType.COMMON_VALUE_AUCTION,
        name="Common Value Auction",
        description="Object has same value to all bidders but value is uncertain",
        timing=Timing.SIMULTANEOUS,
        information=Information.INCOMPLETE,
        cooperation=Cooperation.NON_COOPERATIVE,
        symmetry=Symmetry.SYMMETRIC,
        num_players=(2, 5),
        solution_concepts=[SolutionConcept.BAYESIAN_NASH],
        keywords={"common value", "winner's curse", "oil lease", "estimate", 
                  "uncertain value", "information"},
        typical_payoff_structure="True value unknown; winner's curse risk",
        has_dominant_strategy=False,
        is_zero_sum=False,
        pareto_optimal_equilibrium=True
    ),

    # =========================================================================
    # COOPERATIVE / COALITION GAMES
    # =========================================================================

    GameType.COALITION_GAME: GameCharacteristics(
        game_type=GameType.COALITION_GAME,
        name="Coalition Game",
        description="Players form coalitions; characteristic function defines coalition values",
        timing=Timing.SIMULTANEOUS,
        information=Information.COMPLETE,
        cooperation=Cooperation.COOPERATIVE,
        symmetry=Symmetry.SYMMETRIC,
        num_players=(2, 5),
        solution_concepts=[SolutionConcept.SHAPLEY_VALUE],
        keywords={"coalition", "characteristic function", "shapley", "core", "fair division",
                  "joint venture", "partnership", "consortium", "alliance", "merger"},
        typical_payoff_structure="v(S) for each coalition S; Shapley value allocates v(N)",
        has_dominant_strategy=False,
        is_zero_sum=False,
        pareto_optimal_equilibrium=True
    ),
    GameType.COST_SHARING_GAME: GameCharacteristics(
        game_type=GameType.COST_SHARING_GAME,
        name="Cost Sharing Game",
        description="Players share costs; allocation via Shapley or nucleolus",
        timing=Timing.SIMULTANEOUS,
        information=Information.COMPLETE,
        cooperation=Cooperation.COOPERATIVE,
        symmetry=Symmetry.ASYMMETRIC,
        num_players=(2, 5),
        solution_concepts=[SolutionConcept.SHAPLEY_VALUE],
        keywords={"cost sharing", "fair cost", "shapley", "allocation"},
        typical_payoff_structure="Cost c(S) per coalition; allocate total cost",
        has_dominant_strategy=False,
        is_zero_sum=False,
        pareto_optimal_equilibrium=True
    ),
    GameType.VOTING_GAME: GameCharacteristics(
        game_type=GameType.VOTING_GAME,
        name="Voting Game",
        description="Weighted voting; power indices (Shapley-Shubik) measure influence",
        timing=Timing.SIMULTANEOUS,
        information=Information.COMPLETE,
        cooperation=Cooperation.COOPERATIVE,
        symmetry=Symmetry.ASYMMETRIC,
        num_players=(2, 5),
        solution_concepts=[SolutionConcept.SHAPLEY_VALUE],
        keywords={"voting", "power index", "shapley-shubik", "quota", "coalition"},
        typical_payoff_structure="Winning coalitions have value 1; power as Shapley value",
        has_dominant_strategy=False,
        is_zero_sum=False,
        pareto_optimal_equilibrium=True
    ),
}


def get_game_characteristics(game_type: GameType) -> GameCharacteristics:
    """
    Get characteristics for a game type.
    
    Args:
        game_type: The GameType enum value
        
    Returns:
        GameCharacteristics for that game type
        
    Raises:
        KeyError: If game type not found in registry
    """
    if game_type not in GAME_CHARACTERISTICS:
        raise KeyError(f"No characteristics found for game type: {game_type}")
    return GAME_CHARACTERISTICS[game_type]


def get_all_keywords() -> dict:
    """
    Get all keywords mapped to their game types.
    
    Returns:
        Dictionary mapping keyword to list of GameTypes that use it
    """
    keyword_map = {}
    for game_type, chars in GAME_CHARACTERISTICS.items():
        for keyword in chars.keywords:
            if keyword not in keyword_map:
                keyword_map[keyword] = []
            keyword_map[keyword].append(game_type)
    return keyword_map


def get_games_by_timing(timing: Timing) -> List[GameType]:
    """
    Get all game types with specified timing.
    
    Args:
        timing: The Timing enum value
        
    Returns:
        List of GameType values matching the timing
    """
    return [
        gt for gt, chars in GAME_CHARACTERISTICS.items()
        if chars.timing == timing
    ]


def get_games_by_solution_concept(concept: SolutionConcept) -> List[GameType]:
    """
    Get all game types that use a specific solution concept.
    
    Args:
        concept: The SolutionConcept enum value
        
    Returns:
        List of GameType values that use this solution concept
    """
    return [
        gt for gt, chars in GAME_CHARACTERISTICS.items()
        if concept in chars.solution_concepts
    ]


def get_games_supporting_players(num_players: int) -> List[GameType]:
    """
    Get all game types supporting the specified number of players.
    
    Args:
        num_players: Number of players
        
    Returns:
        List of GameType values supporting that player count
    """
    return [
        gt for gt, chars in GAME_CHARACTERISTICS.items()
        if chars.num_players[0] <= num_players <= chars.num_players[1]
    ]
