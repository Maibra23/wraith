"""
Unit tests for game theory definitions module.

Tests cover:
- All enum values and completeness
- GameCharacteristics dataclass
- GAME_CHARACTERISTICS registry completeness (31 game types)
- Helper functions
"""

import pytest

from backend.src.game_theory.definitions import (
    Cooperation,
    GAME_CHARACTERISTICS,
    GameCharacteristics,
    GameType,
    Information,
    SolutionConcept,
    Symmetry,
    Timing,
    get_all_keywords,
    get_game_characteristics,
    get_games_by_solution_concept,
    get_games_by_timing,
    get_games_supporting_players,
)


class TestGameTypeEnum:
    """Tests for GameType enum."""
    
    def test_game_type_count(self):
        """Verify all game types are defined (including coalition/cost_sharing/voting)."""
        assert len(GameType) == 35
    
    def test_classic_2x2_games_exist(self):
        """Verify all classic 2x2 game types exist."""
        classic_games = [
            "prisoners_dilemma", "chicken", "stag_hunt", "battle_of_sexes",
            "matching_pennies", "deadlock", "harmony", "coordination"
        ]
        for game in classic_games:
            assert GameType(game) is not None
    
    def test_bargaining_games_exist(self):
        """Verify all bargaining game types exist."""
        bargaining_games = [
            "nash_bargaining", "ultimatum_game", "alternating_offers",
            "divide_dollar", "kalai_smorodinsky"
        ]
        for game in bargaining_games:
            assert GameType(game) is not None
    
    def test_sequential_games_exist(self):
        """Verify all sequential game types exist."""
        sequential_games = [
            "stackelberg", "centipede", "trust_game", "entry_deterrence"
        ]
        for game in sequential_games:
            assert GameType(game) is not None
    
    def test_repeated_games_exist(self):
        """Verify all repeated game types exist."""
        repeated_games = [
            "repeated_prisoners_dilemma", "grim_trigger",
            "tit_for_tat", "forgiving_tit_for_tat"
        ]
        for game in repeated_games:
            assert GameType(game) is not None
    
    def test_multiplayer_games_exist(self):
        """Verify all multi-player game types exist."""
        multiplayer_games = [
            "public_goods", "tragedy_of_commons",
            "volunteer_dilemma", "minority_game"
        ]
        for game in multiplayer_games:
            assert GameType(game) is not None
    
    def test_signaling_games_exist(self):
        """Verify all signaling game types exist."""
        signaling_games = [
            "beer_quiche", "job_market_signaling", "cheap_talk"
        ]
        for game in signaling_games:
            assert GameType(game) is not None
    
    def test_auction_games_exist(self):
        """Verify all auction game types exist."""
        auction_games = [
            "first_price_auction", "second_price_auction",
            "all_pay_auction", "common_value_auction"
        ]
        for game in auction_games:
            assert GameType(game) is not None
    
    def test_game_type_values_are_strings(self):
        """Verify all GameType values are strings."""
        for game_type in GameType:
            assert isinstance(game_type.value, str)


class TestSolutionConceptEnum:
    """Tests for SolutionConcept enum."""
    
    def test_solution_concept_count(self):
        """Verify all solution concepts are defined."""
        assert len(SolutionConcept) == 10

    def test_all_solution_concepts_exist(self):
        """Verify all expected solution concepts exist."""
        concepts = [
            "nash_equilibrium", "subgame_perfect", "bayesian_nash",
            "correlated", "nash_bargaining_solution", "dominant_strategy",
            "mixed_strategy", "trembling_hand", "minimax", "shapley_value"
        ]
        for concept in concepts:
            assert SolutionConcept(concept) is not None


class TestTimingEnum:
    """Tests for Timing enum."""
    
    def test_timing_values(self):
        """Verify all timing values."""
        assert Timing.SIMULTANEOUS.value == "simultaneous"
        assert Timing.SEQUENTIAL.value == "sequential"
        assert Timing.REPEATED.value == "repeated"
        assert len(Timing) == 3


class TestInformationEnum:
    """Tests for Information enum."""
    
    def test_information_values(self):
        """Verify all information values."""
        assert Information.COMPLETE.value == "complete"
        assert Information.INCOMPLETE.value == "incomplete"
        assert Information.ASYMMETRIC.value == "asymmetric"
        assert len(Information) == 3


class TestCooperationEnum:
    """Tests for Cooperation enum."""
    
    def test_cooperation_values(self):
        """Verify all cooperation values."""
        assert Cooperation.NON_COOPERATIVE.value == "non_cooperative"
        assert Cooperation.COOPERATIVE.value == "cooperative"
        assert Cooperation.MIXED.value == "mixed"
        assert len(Cooperation) == 3


class TestSymmetryEnum:
    """Tests for Symmetry enum."""
    
    def test_symmetry_values(self):
        """Verify all symmetry values."""
        assert Symmetry.SYMMETRIC.value == "symmetric"
        assert Symmetry.ASYMMETRIC.value == "asymmetric"
        assert len(Symmetry) == 2


class TestGameCharacteristics:
    """Tests for GameCharacteristics dataclass."""
    
    def test_prisoners_dilemma_characteristics(self):
        """Verify Prisoner's Dilemma characteristics."""
        pd = GAME_CHARACTERISTICS[GameType.PRISONERS_DILEMMA]
        
        assert pd.game_type == GameType.PRISONERS_DILEMMA
        assert pd.name == "Prisoner's Dilemma"
        assert pd.timing == Timing.SIMULTANEOUS
        assert pd.information == Information.COMPLETE
        assert pd.cooperation == Cooperation.NON_COOPERATIVE
        assert pd.symmetry == Symmetry.SYMMETRIC
        assert pd.num_players == (2, 2)
        assert SolutionConcept.DOMINANT_STRATEGY in pd.solution_concepts
        assert pd.has_dominant_strategy is True
        assert pd.is_zero_sum is False
        assert pd.pareto_optimal_equilibrium is False
    
    def test_nash_bargaining_characteristics(self):
        """Verify Nash Bargaining characteristics."""
        nb = GAME_CHARACTERISTICS[GameType.NASH_BARGAINING]
        
        assert nb.game_type == GameType.NASH_BARGAINING
        assert nb.timing == Timing.SIMULTANEOUS
        assert nb.cooperation == Cooperation.COOPERATIVE
        assert SolutionConcept.NASH_BARGAINING_SOLUTION in nb.solution_concepts
        assert "negotiate" in nb.keywords
        assert "bargain" in nb.keywords
    
    def test_matching_pennies_is_zero_sum(self):
        """Verify Matching Pennies is zero-sum."""
        mp = GAME_CHARACTERISTICS[GameType.MATCHING_PENNIES]
        assert mp.is_zero_sum is True
    
    def test_sequential_games_have_sequential_timing(self):
        """Verify sequential games have sequential timing."""
        sequential_types = [
            GameType.STACKELBERG, GameType.CENTIPEDE,
            GameType.TRUST_GAME, GameType.ENTRY_DETERRENCE,
            GameType.ULTIMATUM_GAME, GameType.ALTERNATING_OFFERS
        ]
        for gt in sequential_types:
            chars = GAME_CHARACTERISTICS[gt]
            assert chars.timing == Timing.SEQUENTIAL, f"{gt.value} should be sequential"
    
    def test_repeated_games_have_repeated_timing(self):
        """Verify repeated games have repeated timing."""
        repeated_types = [
            GameType.REPEATED_PRISONERS_DILEMMA, GameType.GRIM_TRIGGER,
            GameType.TIT_FOR_TAT, GameType.FORGIVING_TIT_FOR_TAT
        ]
        for gt in repeated_types:
            chars = GAME_CHARACTERISTICS[gt]
            assert chars.timing == Timing.REPEATED, f"{gt.value} should be repeated"
    
    def test_multiplayer_games_support_multiple_players(self):
        """Verify multi-player games support more than 2 players."""
        multiplayer_types = [
            GameType.PUBLIC_GOODS, GameType.TRAGEDY_OF_COMMONS,
            GameType.VOLUNTEER_DILEMMA, GameType.MINORITY_GAME
        ]
        for gt in multiplayer_types:
            chars = GAME_CHARACTERISTICS[gt]
            assert chars.num_players[1] > 2, f"{gt.value} should support > 2 players"
    
    def test_auction_games_support_multiple_players(self):
        """Verify auction games support multiple players."""
        auction_types = [
            GameType.FIRST_PRICE_AUCTION, GameType.SECOND_PRICE_AUCTION,
            GameType.ALL_PAY_AUCTION, GameType.COMMON_VALUE_AUCTION
        ]
        for gt in auction_types:
            chars = GAME_CHARACTERISTICS[gt]
            assert chars.num_players[1] >= 2
            assert chars.information == Information.INCOMPLETE


class TestGameCharacteristicsRegistry:
    """Tests for GAME_CHARACTERISTICS registry."""
    
    def test_registry_has_all_game_types(self):
        """Verify registry has entry for every GameType."""
        for game_type in GameType:
            assert game_type in GAME_CHARACTERISTICS, f"Missing: {game_type.value}"
    
    def test_registry_count(self):
        """Verify registry has entry for every GameType (35)."""
        assert len(GAME_CHARACTERISTICS) == 35
    
    def test_all_entries_have_keywords(self):
        """Verify all game types have at least some keywords."""
        for game_type, chars in GAME_CHARACTERISTICS.items():
            assert len(chars.keywords) > 0, f"{game_type.value} has no keywords"
    
    def test_all_entries_have_solution_concepts(self):
        """Verify all game types have at least one solution concept."""
        for game_type, chars in GAME_CHARACTERISTICS.items():
            assert len(chars.solution_concepts) > 0, f"{game_type.value} has no solution concepts"
    
    def test_all_entries_have_valid_player_range(self):
        """Verify all game types have valid player count range."""
        for game_type, chars in GAME_CHARACTERISTICS.items():
            min_p, max_p = chars.num_players
            assert min_p >= 2, f"{game_type.value} min players < 2"
            assert max_p >= min_p, f"{game_type.value} max < min players"
            assert max_p <= 5, f"{game_type.value} max players > 5"


class TestGetGameCharacteristics:
    """Tests for get_game_characteristics function."""
    
    def test_get_valid_game_type(self):
        """Test getting characteristics for valid game type."""
        chars = get_game_characteristics(GameType.PRISONERS_DILEMMA)
        assert chars.game_type == GameType.PRISONERS_DILEMMA
    
    def test_get_all_game_types(self):
        """Test getting characteristics for all game types."""
        for game_type in GameType:
            chars = get_game_characteristics(game_type)
            assert chars.game_type == game_type


class TestGetAllKeywords:
    """Tests for get_all_keywords function."""
    
    def test_returns_dict(self):
        """Test that function returns a dictionary."""
        keywords = get_all_keywords()
        assert isinstance(keywords, dict)
    
    def test_keywords_map_to_game_types(self):
        """Test that keywords map to lists of GameTypes."""
        keywords = get_all_keywords()
        for keyword, game_types in keywords.items():
            assert isinstance(keyword, str)
            assert isinstance(game_types, list)
            for gt in game_types:
                assert isinstance(gt, GameType)
    
    def test_common_keywords_exist(self):
        """Test that common keywords are present."""
        keywords = get_all_keywords()
        assert "cooperate" in keywords
        assert "defect" in keywords
        assert "negotiate" in keywords
        assert "bargain" in keywords


class TestGetGamesByTiming:
    """Tests for get_games_by_timing function."""
    
    def test_simultaneous_games(self):
        """Test getting simultaneous games."""
        games = get_games_by_timing(Timing.SIMULTANEOUS)
        assert len(games) > 0
        assert GameType.PRISONERS_DILEMMA in games
        assert GameType.MATCHING_PENNIES in games
    
    def test_sequential_games(self):
        """Test getting sequential games."""
        games = get_games_by_timing(Timing.SEQUENTIAL)
        assert len(games) > 0
        assert GameType.STACKELBERG in games
        assert GameType.ULTIMATUM_GAME in games
    
    def test_repeated_games(self):
        """Test getting repeated games."""
        games = get_games_by_timing(Timing.REPEATED)
        assert len(games) > 0
        assert GameType.REPEATED_PRISONERS_DILEMMA in games
        assert GameType.TIT_FOR_TAT in games


class TestGetGamesBySolutionConcept:
    """Tests for get_games_by_solution_concept function."""
    
    def test_nash_equilibrium_games(self):
        """Test getting games with Nash equilibrium."""
        games = get_games_by_solution_concept(SolutionConcept.NASH_EQUILIBRIUM)
        assert len(games) > 0
        assert GameType.PRISONERS_DILEMMA in games
    
    def test_dominant_strategy_games(self):
        """Test getting games with dominant strategy."""
        games = get_games_by_solution_concept(SolutionConcept.DOMINANT_STRATEGY)
        assert len(games) > 0
        assert GameType.PRISONERS_DILEMMA in games
        assert GameType.SECOND_PRICE_AUCTION in games
    
    def test_subgame_perfect_games(self):
        """Test getting games with subgame perfect equilibrium."""
        games = get_games_by_solution_concept(SolutionConcept.SUBGAME_PERFECT)
        assert len(games) > 0
        assert GameType.STACKELBERG in games
        assert GameType.ULTIMATUM_GAME in games
    
    def test_bargaining_solution_games(self):
        """Test getting games with Nash bargaining solution."""
        games = get_games_by_solution_concept(SolutionConcept.NASH_BARGAINING_SOLUTION)
        assert len(games) > 0
        assert GameType.NASH_BARGAINING in games
        assert GameType.KALAI_SMORODINSKY in games


class TestGetGamesSupportingPlayers:
    """Tests for get_games_supporting_players function."""
    
    def test_two_player_games(self):
        """Test getting games supporting 2 players."""
        games = get_games_supporting_players(2)
        assert len(games) == 35  # All games support 2 players
    
    def test_three_player_games(self):
        """Test getting games supporting 3 players."""
        games = get_games_supporting_players(3)
        assert len(games) > 0
        assert GameType.PUBLIC_GOODS in games
        assert GameType.FIRST_PRICE_AUCTION in games
        # Classic 2x2 games should not be included
        assert GameType.PRISONERS_DILEMMA not in games
    
    def test_five_player_games(self):
        """Test getting games supporting 5 players."""
        games = get_games_supporting_players(5)
        assert len(games) > 0
        assert GameType.PUBLIC_GOODS in games
    
    def test_invalid_player_count(self):
        """Test with invalid player counts."""
        games_one = get_games_supporting_players(1)
        assert len(games_one) == 0
        
        games_six = get_games_supporting_players(6)
        assert len(games_six) == 0


class TestCharacteristicsConsistency:
    """Tests for consistency across game characteristics."""
    
    def test_signaling_games_have_incomplete_info(self):
        """Verify signaling games have incomplete information."""
        signaling_types = [
            GameType.BEER_QUICHE, GameType.JOB_MARKET_SIGNALING
        ]
        for gt in signaling_types:
            chars = GAME_CHARACTERISTICS[gt]
            assert chars.information == Information.INCOMPLETE
    
    def test_cooperative_games_have_bargaining_solution(self):
        """Verify cooperative games use bargaining or Shapley solution."""
        for game_type, chars in GAME_CHARACTERISTICS.items():
            if chars.cooperation == Cooperation.COOPERATIVE:
                has_bargaining = SolutionConcept.NASH_BARGAINING_SOLUTION in chars.solution_concepts
                has_shapley = SolutionConcept.SHAPLEY_VALUE in chars.solution_concepts
                assert has_bargaining or has_shapley, (
                    f"{game_type.value} is cooperative but has no bargaining/Shapley solution"
                )
    
    def test_zero_sum_games_are_not_pareto_optimal(self):
        """Verify zero-sum games handle Pareto optimality correctly."""
        # In zero-sum games, all outcomes are Pareto optimal by definition
        for game_type, chars in GAME_CHARACTERISTICS.items():
            if chars.is_zero_sum:
                # Zero-sum games should have pareto_optimal_equilibrium = True
                # because in zero-sum games, no trade is possible
                assert chars.pareto_optimal_equilibrium is True
