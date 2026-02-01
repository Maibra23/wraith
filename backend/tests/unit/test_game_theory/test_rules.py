"""
Unit tests for game theory rules module.

Tests cover:
- Check functions
- Classification rules
- GameClassifier class
- SolverRouter class
"""

import pytest

from backend.src.game_theory.definitions import (
    GameType,
    SolutionConcept,
    Timing,
)
from backend.src.game_theory.rules import (
    ClassificationResult,
    GameClassifier,
    SolverRouter,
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
    rule_auction_pattern,
    rule_bargaining_with_batna,
    rule_coordination_pattern,
    rule_prisoners_dilemma_pattern,
    rule_public_goods_pattern,
    rule_repeated_game_pattern,
    rule_sequential_leader_follower,
    rule_signaling_pattern,
    rule_ultimatum_pattern,
)


class TestCheckFunctions:
    """Tests for check functions."""
    
    def test_check_has_outside_options_true(self):
        """Test detecting outside options when present."""
        context = {
            "outside_options": {"player_1": 50000.0, "player_2": 0.0}
        }
        assert check_has_outside_options(context) is True
    
    def test_check_has_outside_options_false(self):
        """Test detecting no outside options."""
        context = {"outside_options": None}
        assert check_has_outside_options(context) is False
        
        context = {"outside_options": {}}
        assert check_has_outside_options(context) is False
        
        context = {}
        assert check_has_outside_options(context) is False
    
    def test_check_is_sequential(self):
        """Test detecting sequential timing."""
        assert check_is_sequential({"timing": "sequential"}) is True
        assert check_is_sequential({"timing": "Sequential"}) is True
        assert check_is_sequential({"timing": "simultaneous"}) is False
        assert check_is_sequential({}) is False
    
    def test_check_is_simultaneous(self):
        """Test detecting simultaneous timing."""
        assert check_is_simultaneous({"timing": "simultaneous"}) is True
        assert check_is_simultaneous({"timing": "Simultaneous"}) is True
        assert check_is_simultaneous({"timing": "sequential"}) is False
    
    def test_check_is_repeated(self):
        """Test detecting repeated timing."""
        assert check_is_repeated({"timing": "repeated"}) is True
        assert check_is_repeated({"timing": "Repeated"}) is True
        assert check_is_repeated({"timing": "simultaneous"}) is False
    
    def test_check_has_incomplete_info(self):
        """Test detecting incomplete information."""
        assert check_has_incomplete_info({"information": "incomplete"}) is True
        assert check_has_incomplete_info({"information": "asymmetric"}) is True
        assert check_has_incomplete_info({"information": "complete"}) is False
    
    def test_check_is_two_player(self):
        """Test detecting two-player games."""
        two_players = {"players": [{"id": "p1"}, {"id": "p2"}]}
        three_players = {"players": [{"id": "p1"}, {"id": "p2"}, {"id": "p3"}]}
        
        assert check_is_two_player(two_players) is True
        assert check_is_two_player(three_players) is False
        assert check_is_two_player({}) is False
    
    def test_check_is_multiplayer(self):
        """Test detecting multi-player games."""
        two_players = {"players": [{"id": "p1"}, {"id": "p2"}]}
        three_players = {"players": [{"id": "p1"}, {"id": "p2"}, {"id": "p3"}]}
        
        assert check_is_multiplayer(two_players) is False
        assert check_is_multiplayer(three_players) is True
    
    def test_check_has_binary_actions(self):
        """Test detecting binary actions."""
        binary = {"actions": {"p1": ["a", "b"], "p2": ["c", "d"]}}
        non_binary = {"actions": {"p1": ["a", "b", "c"], "p2": ["d", "e"]}}
        
        assert check_has_binary_actions(binary) is True
        assert check_has_binary_actions(non_binary) is False
        assert check_has_binary_actions({}) is False


class TestExtractKeywords:
    """Tests for keyword extraction."""
    
    def test_extract_keywords_basic(self):
        """Test basic keyword extraction."""
        scenario = "I want to cooperate but fear they will defect"
        keywords = extract_keywords_from_scenario(scenario)
        
        assert "cooperate" in keywords
        assert "defect" in keywords
    
    def test_extract_keywords_case_insensitive(self):
        """Test case insensitive extraction."""
        scenario = "NEGOTIATE a BARGAIN with the employer"
        keywords = extract_keywords_from_scenario(scenario)
        
        assert "negotiate" in keywords
        assert "bargain" in keywords
    
    def test_extract_keywords_empty(self):
        """Test extraction from empty scenario."""
        keywords = extract_keywords_from_scenario("")
        assert len(keywords) == 0
        
        keywords = extract_keywords_from_scenario(None)
        assert len(keywords) == 0


class TestCalculateKeywordScore:
    """Tests for keyword score calculation."""
    
    def test_prisoners_dilemma_keywords(self):
        """Test scoring for Prisoner's Dilemma keywords."""
        scenario = "Should I cooperate or defect? Trust is the dilemma."
        score, matched = calculate_keyword_score(scenario, GameType.PRISONERS_DILEMMA)
        
        assert score > 0
        assert len(matched) > 0
        assert "cooperate" in matched or "defect" in matched or "trust" in matched
    
    def test_bargaining_keywords(self):
        """Test scoring for bargaining keywords."""
        scenario = "We need to negotiate a deal and split the surplus"
        score, matched = calculate_keyword_score(scenario, GameType.NASH_BARGAINING)
        
        assert score > 0
        assert "negotiate" in matched or "deal" in matched or "split" in matched
    
    def test_no_match_keywords(self):
        """Test scoring when no keywords match."""
        scenario = "A completely unrelated text about weather"
        score, matched = calculate_keyword_score(scenario, GameType.PRISONERS_DILEMMA)
        
        assert score == 0
        assert len(matched) == 0


class TestMatchStructuralFeatures:
    """Tests for structural feature matching."""
    
    def test_match_simultaneous_two_player(self):
        """Test matching simultaneous two-player game."""
        context = {
            "timing": "simultaneous",
            "information": "complete",
            "players": [{"id": "p1"}, {"id": "p2"}],
            "actions": {"p1": ["a", "b"], "p2": ["c", "d"]}
        }
        score, features = match_structural_features(context, GameType.PRISONERS_DILEMMA)
        
        assert score > 0
        assert "timing:simultaneous" in features
        assert "information:complete" in features
    
    def test_match_sequential_game(self):
        """Test matching sequential game."""
        context = {
            "timing": "sequential",
            "information": "complete",
            "players": [{"id": "p1"}, {"id": "p2"}]
        }
        score, features = match_structural_features(context, GameType.STACKELBERG)
        
        assert "timing:sequential" in features


class TestClassificationRules:
    """Tests for individual classification rules."""
    
    def test_rule_bargaining_with_batna(self):
        """Test bargaining rule detection."""
        context = {
            "timing": "simultaneous",
            "players": [{"id": "p1"}, {"id": "p2"}],
            "outside_options": {"p1": 50000, "p2": 0},
            "raw_scenario": "We need to negotiate a salary deal"
        }
        result = rule_bargaining_with_batna(context)
        
        assert result is not None
        game_type, confidence, reasoning = result
        assert game_type == GameType.NASH_BARGAINING
        assert confidence > 0
    
    def test_rule_bargaining_requires_two_players(self):
        """Test bargaining rule requires two players."""
        context = {
            "timing": "simultaneous",
            "players": [{"id": "p1"}, {"id": "p2"}, {"id": "p3"}],
            "outside_options": {"p1": 50000},
            "raw_scenario": "Negotiating"
        }
        result = rule_bargaining_with_batna(context)
        assert result is None
    
    def test_rule_ultimatum_pattern(self):
        """Test ultimatum rule detection."""
        context = {
            "timing": "sequential",
            "players": [{"id": "p1"}, {"id": "p2"}],
            "raw_scenario": "This is a take it or leave it offer"
        }
        result = rule_ultimatum_pattern(context)
        
        assert result is not None
        game_type, confidence, reasoning = result
        assert game_type == GameType.ULTIMATUM_GAME
    
    def test_rule_ultimatum_requires_sequential(self):
        """Test ultimatum rule requires sequential timing."""
        context = {
            "timing": "simultaneous",
            "players": [{"id": "p1"}, {"id": "p2"}],
            "raw_scenario": "Take it or leave it"
        }
        result = rule_ultimatum_pattern(context)
        assert result is None
    
    def test_rule_prisoners_dilemma_pattern(self):
        """Test Prisoner's Dilemma rule detection."""
        context = {
            "timing": "simultaneous",
            "players": [{"id": "p1"}, {"id": "p2"}],
            "raw_scenario": "Should I cooperate or defect in this dilemma?"
        }
        result = rule_prisoners_dilemma_pattern(context)
        
        assert result is not None
        game_type, _, _ = result
        assert game_type == GameType.PRISONERS_DILEMMA
    
    def test_rule_coordination_stag_hunt(self):
        """Test coordination rule detects stag hunt."""
        context = {
            "timing": "simultaneous",
            "players": [{"id": "p1"}, {"id": "p2"}],
            "raw_scenario": "We can hunt the stag together or go for the hare alone"
        }
        result = rule_coordination_pattern(context)
        
        assert result is not None
        game_type, _, _ = result
        assert game_type == GameType.STAG_HUNT
    
    def test_rule_repeated_game_tit_for_tat(self):
        """Test repeated game rule detects tit for tat."""
        context = {
            "timing": "repeated",
            "players": [{"id": "p1"}, {"id": "p2"}],
            "raw_scenario": "I'll play tit for tat strategy"
        }
        result = rule_repeated_game_pattern(context)
        
        assert result is not None
        game_type, _, _ = result
        assert game_type == GameType.TIT_FOR_TAT
    
    def test_rule_auction_vickrey(self):
        """Test auction rule detects Vickrey auction."""
        context = {
            "timing": "simultaneous",
            "players": [{"id": "p1"}, {"id": "p2"}],
            "raw_scenario": "This is a second price auction"
        }
        result = rule_auction_pattern(context)
        
        assert result is not None
        game_type, _, _ = result
        assert game_type == GameType.SECOND_PRICE_AUCTION
    
    def test_rule_public_goods(self):
        """Test public goods rule detection."""
        context = {
            "timing": "simultaneous",
            "players": [{"id": "p1"}, {"id": "p2"}, {"id": "p3"}],
            "raw_scenario": "Everyone should contribute to the public pool but free riding is tempting"
        }
        result = rule_public_goods_pattern(context)
        
        assert result is not None
        game_type, _, _ = result
        assert game_type == GameType.PUBLIC_GOODS
    
    def test_rule_signaling_job_market(self):
        """Test signaling rule detects job market signaling."""
        context = {
            "timing": "sequential",
            "information": "incomplete",
            "players": [{"id": "p1"}, {"id": "p2"}],
            "raw_scenario": "Getting a degree signals ability to employers for hiring"
        }
        result = rule_signaling_pattern(context)
        
        assert result is not None
        game_type, _, _ = result
        assert game_type == GameType.JOB_MARKET_SIGNALING
    
    def test_rule_sequential_stackelberg(self):
        """Test sequential rule detects Stackelberg."""
        context = {
            "timing": "sequential",
            "players": [{"id": "p1"}, {"id": "p2"}],
            "raw_scenario": "The leader commits to a quantity first, then the follower observes and responds"
        }
        result = rule_sequential_leader_follower(context)
        
        assert result is not None
        game_type, _, _ = result
        assert game_type == GameType.STACKELBERG


class TestGameClassifier:
    """Tests for GameClassifier class."""
    
    @pytest.fixture
    def classifier(self):
        """Create a GameClassifier instance."""
        return GameClassifier()
    
    def test_classify_returns_classification_result(self, classifier):
        """Test that classify returns a ClassificationResult."""
        context = {
            "timing": "simultaneous",
            "information": "complete",
            "players": [{"id": "p1"}, {"id": "p2"}],
            "raw_scenario": "A basic scenario"
        }
        result = classifier.classify(context)
        
        assert isinstance(result, ClassificationResult)
        assert isinstance(result.game_type, GameType)
        assert 0 <= result.confidence <= 1
    
    def test_classify_prisoners_dilemma(self, classifier):
        """Test classifying a Prisoner's Dilemma scenario."""
        context = {
            "timing": "simultaneous",
            "information": "complete",
            "players": [{"id": "p1"}, {"id": "p2"}],
            "raw_scenario": "Both parties can cooperate or defect. Mutual cooperation is best but there's temptation to defect."
        }
        result = classifier.classify(context)
        
        assert result.game_type == GameType.PRISONERS_DILEMMA
        assert result.confidence > 0.5
    
    def test_classify_nash_bargaining(self, classifier):
        """Test classifying a Nash Bargaining scenario."""
        context = {
            "timing": "simultaneous",
            "information": "complete",
            "players": [{"id": "p1"}, {"id": "p2"}],
            "outside_options": {"p1": 50000, "p2": 0},
            "raw_scenario": "Negotiating my salary. I need to bargain for a good deal with my BATNA as backup."
        }
        result = classifier.classify(context)
        
        assert result.game_type == GameType.NASH_BARGAINING
        assert result.confidence > 0.6
    
    def test_classify_ultimatum(self, classifier):
        """Test classifying an ultimatum game scenario."""
        context = {
            "timing": "sequential",
            "information": "complete",
            "players": [{"id": "p1"}, {"id": "p2"}],
            "raw_scenario": "The employer makes a final offer. I must accept or reject - take it or leave it."
        }
        result = classifier.classify(context)
        
        assert result.game_type == GameType.ULTIMATUM_GAME
        assert result.confidence > 0.6
    
    def test_classify_auction(self, classifier):
        """Test classifying an auction scenario."""
        context = {
            "timing": "simultaneous",
            "information": "incomplete",
            "players": [{"id": "p1"}, {"id": "p2"}, {"id": "p3"}],
            "raw_scenario": "Sealed bid auction where the highest bidder wins"
        }
        result = classifier.classify(context)
        
        assert result.game_type in [
            GameType.FIRST_PRICE_AUCTION, 
            GameType.SECOND_PRICE_AUCTION
        ]
    
    def test_classify_fallback(self, classifier):
        """Test fallback classification for ambiguous scenarios."""
        context = {
            "timing": "simultaneous",
            "information": "complete",
            "players": [{"id": "p1"}, {"id": "p2"}],
            "raw_scenario": "Two people making a decision"
        }
        result = classifier.classify(context)
        
        # Should return some classification even if low confidence
        assert result.game_type is not None
        assert result.confidence > 0
    
    def test_get_alternative_classifications(self, classifier):
        """Test getting alternative classifications."""
        context = {
            "timing": "simultaneous",
            "information": "complete",
            "players": [{"id": "p1"}, {"id": "p2"}],
            "raw_scenario": "A coordination problem where we need to cooperate"
        }
        alternatives = classifier.get_alternative_classifications(context, top_n=3)
        
        assert len(alternatives) <= 3
        for alt in alternatives:
            assert isinstance(alt, ClassificationResult)
        
        # Should be sorted by confidence
        for i in range(len(alternatives) - 1):
            assert alternatives[i].confidence >= alternatives[i + 1].confidence


class TestSolverRouter:
    """Tests for SolverRouter class."""
    
    @pytest.fixture
    def router(self):
        """Create a SolverRouter instance."""
        return SolverRouter()
    
    def test_get_solver_returns_dict(self, router):
        """Test that get_solver returns a dictionary."""
        result = router.get_solver(GameType.PRISONERS_DILEMMA)
        
        assert isinstance(result, dict)
        assert "solver_name" in result
        assert "solution_concepts" in result
        assert "fallback_solver" in result
    
    def test_get_solver_prisoners_dilemma(self, router):
        """Test solver routing for Prisoner's Dilemma."""
        result = router.get_solver(GameType.PRISONERS_DILEMMA)
        
        assert result["solver_name"] == "dominant_strategy_solver"
        assert result["has_dominant_strategy"] is True
        assert result["requires_sequential"] is False
    
    def test_get_solver_nash_bargaining(self, router):
        """Test solver routing for Nash Bargaining."""
        result = router.get_solver(GameType.NASH_BARGAINING)
        
        assert result["solver_name"] == "bargaining_solver"
        assert "nash_bargaining_solution" in result["solution_concepts"]
    
    def test_get_solver_sequential_game(self, router):
        """Test solver routing for sequential games."""
        result = router.get_solver(GameType.STACKELBERG)
        
        assert result["solver_name"] == "backward_induction_solver"
        assert result["requires_sequential"] is True
    
    def test_get_solver_bayesian_game(self, router):
        """Test solver routing for Bayesian games."""
        result = router.get_solver(GameType.FIRST_PRICE_AUCTION)
        
        assert result["solver_name"] == "bayesian_solver"
        assert result["requires_bayesian"] is True
    
    def test_get_solver_zero_sum(self, router):
        """Test solver correctly identifies zero-sum games."""
        result = router.get_solver(GameType.MATCHING_PENNIES)
        
        assert result["is_zero_sum"] is True
    
    def test_get_primary_solver_name(self, router):
        """Test getting primary solver name."""
        solver_name = router.get_primary_solver_name(GameType.NASH_BARGAINING)
        assert solver_name == "bargaining_solver"
    
    def test_get_solution_concepts(self, router):
        """Test getting solution concepts."""
        concepts = router.get_solution_concepts(GameType.PRISONERS_DILEMMA)
        
        assert "dominant_strategy" in concepts
        assert "nash_equilibrium" in concepts
    
    def test_should_use_backward_induction(self, router):
        """Test backward induction check."""
        assert router.should_use_backward_induction(GameType.STACKELBERG) is True
        assert router.should_use_backward_induction(GameType.ULTIMATUM_GAME) is True
        assert router.should_use_backward_induction(GameType.PRISONERS_DILEMMA) is False
    
    def test_should_use_bayesian_updating(self, router):
        """Test Bayesian updating check."""
        assert router.should_use_bayesian_updating(GameType.FIRST_PRICE_AUCTION) is True
        assert router.should_use_bayesian_updating(GameType.BEER_QUICHE) is True
        assert router.should_use_bayesian_updating(GameType.PRISONERS_DILEMMA) is False
    
    def test_solver_caching(self, router):
        """Test that solver results are cached."""
        # First call
        result1 = router.get_solver(GameType.PRISONERS_DILEMMA)
        # Second call should use cache
        result2 = router.get_solver(GameType.PRISONERS_DILEMMA)
        
        assert result1 is result2  # Same object due to caching


class TestClassificationResultDataclass:
    """Tests for ClassificationResult dataclass."""
    
    def test_create_classification_result(self):
        """Test creating a ClassificationResult."""
        result = ClassificationResult(
            game_type=GameType.PRISONERS_DILEMMA,
            confidence=0.85,
            matched_keywords=["cooperate", "defect"],
            matched_features=["timing:simultaneous"],
            reasoning="Test reasoning"
        )
        
        assert result.game_type == GameType.PRISONERS_DILEMMA
        assert result.confidence == 0.85
        assert len(result.matched_keywords) == 2
        assert len(result.matched_features) == 1


class TestIntegration:
    """Integration tests for classifier and router working together."""
    
    def test_classify_and_route_prisoners_dilemma(self):
        """Test full flow for Prisoner's Dilemma."""
        classifier = GameClassifier()
        router = SolverRouter()
        
        context = {
            "timing": "simultaneous",
            "information": "complete",
            "players": [{"id": "p1"}, {"id": "p2"}],
            "raw_scenario": "Classic dilemma: cooperate or defect"
        }
        
        # Classify
        classification = classifier.classify(context)
        assert classification.game_type == GameType.PRISONERS_DILEMMA
        
        # Route
        solver_info = router.get_solver(classification.game_type)
        assert solver_info["solver_name"] == "dominant_strategy_solver"
    
    def test_classify_and_route_bargaining(self):
        """Test full flow for Nash Bargaining."""
        classifier = GameClassifier()
        router = SolverRouter()
        
        context = {
            "timing": "simultaneous",
            "information": "complete",
            "players": [{"id": "p1"}, {"id": "p2"}],
            "outside_options": {"p1": 50000, "p2": 45000},
            "raw_scenario": "Salary negotiation with BATNA. Need to bargain and split the surplus."
        }
        
        # Classify
        classification = classifier.classify(context)
        assert classification.game_type == GameType.NASH_BARGAINING
        
        # Route
        solver_info = router.get_solver(classification.game_type)
        assert solver_info["solver_name"] == "bargaining_solver"
