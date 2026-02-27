"""
Scenario loader and stress test definitions for E2E diagnostic testing.
"""

from dataclasses import dataclass, field
from typing import Optional
from enum import Enum


class ScenarioCategory(Enum):
    CLASSIC_2X2 = "classic_2x2"
    BARGAINING = "bargaining"
    SEQUENTIAL = "sequential"
    REPEATED = "repeated"
    MULTIPLAYER = "multiplayer"
    SIGNALING = "signaling"
    AUCTION = "auction"
    COOPERATIVE = "cooperative"
    STRESS_AMBIGUITY = "stress_ambiguity"
    STRESS_EDGE_CASE = "stress_edge_case"
    STRESS_MALFORMED = "stress_malformed"
    STRESS_BOUNDARY = "stress_boundary"


@dataclass
class TestScenario:
    """A test scenario with ground truth classification."""
    id: str
    name: str
    description: str
    category: ScenarioCategory
    expected_type: str
    expected_confidence_min: float = 0.6
    is_hybrid: bool = False
    alternative_types: list[str] = field(default_factory=list)
    notes: str = ""

    # Optional ground truth for validation
    expected_players: Optional[int] = None
    expected_timing: Optional[str] = None  # "simultaneous" or "sequential"
    expected_payoff_structure: Optional[str] = None


class ScenarioLoader:
    """Loads and provides test scenarios for diagnostic testing."""

    @staticmethod
    def get_standard_scenarios() -> list[TestScenario]:
        """Get all 23 standard scenarios from scenario-examples.ts plus extras."""
        return [
            # ==== CLASSIC 2x2 GAMES ====
            TestScenario(
                id="classic_pd_move",
                name="Friends Helping with Move",
                category=ScenarioCategory.CLASSIC_2X2,
                expected_type="prisoners_dilemma",
                description="""
Two friends, Alex and Jordan, both need help moving to new apartments this weekend.
They each have the choice to either help the other person move or skip helping.
If both help each other, they each get their move done efficiently (payoff: 3 each).
If one helps but the other skips, the helper wastes their day while the skipper
gets free help (helper: 0, skipper: 5). If both skip, neither gets help and
both struggle alone (payoff: 1 each).
                """.strip(),
                expected_players=2,
                expected_timing="simultaneous",
                expected_payoff_structure="T>R>P>S",
            ),
            TestScenario(
                id="classic_coordination",
                name="Teammates Presentation Format",
                category=ScenarioCategory.CLASSIC_2X2,
                expected_type="coordination",
                description="""
Two teammates need to prepare a joint presentation. They can each choose to
focus on visual slides or detailed text. If both choose the same format,
the presentation is cohesive and impressive (payoff: 4 each). If they choose
different formats, the presentation is disjointed and they both look bad
(payoff: 1 each). Both prefer coordination, but haven't communicated their
preference yet.
                """.strip(),
                expected_players=2,
                expected_timing="simultaneous",
            ),
            TestScenario(
                id="classic_chicken",
                name="Two Firms Pricing War",
                category=ScenarioCategory.CLASSIC_2X2,
                expected_type="chicken",
                description="""
Two competing firms are deciding whether to maintain high prices or start
an aggressive price war. If both maintain high prices, they share the market
profitably (3, 3). If one cuts prices while the other maintains, the cutter
gains market share (4, 1). But if both cut prices, they engage in a destructive
price war where both lose badly (0, 0). Neither wants to be the only one
maintaining high prices, but mutual price cutting is the worst outcome.
                """.strip(),
                expected_players=2,
                expected_timing="simultaneous",
            ),
            TestScenario(
                id="classic_stag_hunt",
                name="Climate Agreement Cooperation",
                category=ScenarioCategory.CLASSIC_2X2,
                expected_type="stag_hunt",
                description="""
Two countries are negotiating climate commitments. They can each choose
ambitious targets or modest targets. If both choose ambitious, they achieve
meaningful climate progress and both benefit greatly (4, 4). If both choose
modest, they make minimal progress but avoid risk (2, 2). If one goes
ambitious while the other goes modest, the ambitious country bears costs
while the modest one free-rides (1, 3). Both prefer mutual ambition but
fear being the only one to commit.
                """.strip(),
                expected_players=2,
                expected_timing="simultaneous",
                expected_payoff_structure="R>T>P>S",
                notes="Key distinction: R>T (mutual cooperation best) vs PD where T>R",
            ),

            # ==== BARGAINING GAMES ====
            TestScenario(
                id="bargaining_nash",
                name="Roommate Couch Split",
                category=ScenarioCategory.BARGAINING,
                expected_type="nash_bargaining",
                description="""
Two roommates are selling a shared couch they bought together for $200.
They need to split the $200 proceeds. If they can't agree, they'll donate
the couch (each gets $0). Roommate A values money more (outside option: $0)
while Roommate B could sell their half separately for $50 (outside option: $50).
They need to find a fair split considering their different outside options.
                """.strip(),
                expected_timing="simultaneous",
            ),
            TestScenario(
                id="bargaining_divide_dollar",
                name="Couple Gift Card Split",
                category=ScenarioCategory.BARGAINING,
                expected_type="divide_dollar",
                description="""
A couple received a $100 gift card as a wedding present. They need to decide
how to split spending it. They can each propose how much they want, but if
their claims sum to more than $100, neither gets anything. Both want as much
as possible but must coordinate to avoid getting nothing.
                """.strip(),
            ),
            TestScenario(
                id="bargaining_alternating",
                name="Salary Negotiation",
                category=ScenarioCategory.BARGAINING,
                expected_type="alternating_offers",
                description="""
A job candidate and employer are negotiating salary. The candidate makes the
first offer, then the employer can accept or counter, and so on. The available
surplus to split is $30,000 (between the candidate's minimum of $70k and
employer's maximum of $100k). Each round of negotiation has a 10% discount
as both sides incur costs from delay.
                """.strip(),
                expected_timing="sequential",
            ),
            TestScenario(
                id="bargaining_ultimatum",
                name="Vendor Contract Take-it-or-leave-it",
                category=ScenarioCategory.BARGAINING,
                expected_type="ultimatum_game",  # Fixed: matches GameType.ULTIMATUM_GAME
                description="""
A large retailer is offering a vendor a contract. The retailer proposes the
terms (split of $1 million in potential profits), and the vendor can only
accept or reject - no counter-offers allowed. If rejected, both get nothing.
The retailer has all the bargaining power since the vendor has no alternatives.
                """.strip(),
                expected_timing="sequential",
            ),

            # ==== SEQUENTIAL GAMES ====
            TestScenario(
                id="sequential_trust",
                name="Classmates Project Trust",
                category=ScenarioCategory.SEQUENTIAL,
                expected_type="trust_game",
                description="""
In a group project, Student A goes first and can either do their part fully
(invest effort) or do minimal work. Then Student B sees what A did and decides
whether to reciprocate with full effort or slack off. If both work hard,
they get an A (4, 4). If A works but B slacks, A wasted effort while B coasted
(0, 5). If A slacks first, B has no incentive to work either (2, 2).
                """.strip(),
                expected_timing="sequential",
            ),
            TestScenario(
                id="sequential_entry",
                name="Market Entry Deterrence",
                category=ScenarioCategory.SEQUENTIAL,
                expected_type="entry_deterrence",
                description="""
A startup is considering entering a market dominated by an incumbent. If the
startup enters, the incumbent can either accommodate (share the market, both
profit modestly) or fight (price war that hurts both, but hurts startup more).
If the startup stays out, the incumbent keeps monopoly profits. The startup
moves first, then incumbent responds.
                """.strip(),
                expected_timing="sequential",
            ),
            TestScenario(
                id="sequential_stackelberg",
                name="First Mover Quantity Competition",
                category=ScenarioCategory.SEQUENTIAL,
                expected_type="stackelberg",
                description="""
Two firms produce identical goods. Firm A (the leader) chooses its production
quantity first, and Firm B (the follower) observes this and then chooses its
quantity. The market price depends on total quantity. Firm A can use its
first-mover advantage to commit to a larger quantity, leaving Firm B to
optimize given A's choice.
                """.strip(),
                expected_timing="sequential",
            ),

            # ==== REPEATED GAMES ====
            TestScenario(
                id="repeated_pd",
                name="Weekend Hangouts Repeated",
                category=ScenarioCategory.REPEATED,
                expected_type="repeated_prisoners_dilemma",
                description="""
Two friends decide every weekend whether to make plans together or flake.
This repeats indefinitely. In any single weekend, flaking while the other
shows up is best (5), mutual showing up is good (3), mutual flaking is okay (1),
and being stood up is worst (0). They both know this will continue for the
foreseeable future and care about maintaining the friendship long-term.
                """.strip(),
            ),
            TestScenario(
                id="repeated_tit_for_tat",
                name="Gas Stations Price Matching",
                category=ScenarioCategory.REPEATED,
                expected_type="tit_for_tat",
                description="""
Two gas stations across the street from each other set prices daily. They've
been in business for years and will continue competing indefinitely. Each day,
they can price high (cooperate) or undercut (defect). Over time, they've
developed a pattern where each matches whatever the other did yesterday.
                """.strip(),
            ),

            # ==== MULTIPLAYER GAMES ====
            TestScenario(
                id="multiplayer_public_goods",
                name="Roommates Internet Bill",
                category=ScenarioCategory.MULTIPLAYER,
                expected_type="public_goods",
                description="""
Four roommates share an apartment and must decide whether to contribute to
a premium internet plan. The plan costs $100/month total. If at least 3
contribute $25 each, everyone gets fast internet (worth $40 to each person).
If fewer contribute, the plan isn't purchased and contributors lose their
money. Each faces the temptation to free-ride on others' contributions.
                """.strip(),
                expected_players=4,
            ),
            TestScenario(
                id="multiplayer_volunteer",
                name="Group Assignment Submission",
                category=ScenarioCategory.MULTIPLAYER,
                expected_type="volunteer_dilemma",
                description="""
A group of 5 students has a joint assignment due. Someone needs to volunteer
to format and submit the final document, which takes 2 hours. If at least
one person volunteers, everyone benefits (assignment submitted on time).
If no one volunteers, everyone fails. Each person prefers someone else
volunteers, but failing is the worst outcome.
                """.strip(),
                expected_players=5,
            ),
            TestScenario(
                id="multiplayer_tragedy",
                name="Farmers Shared Irrigation",
                category=ScenarioCategory.MULTIPLAYER,
                expected_type="tragedy_of_commons",
                description="""
Six farmers share access to a limited irrigation canal. Each can choose how
much water to draw. Individual profit increases with water use, but overuse
depletes the shared resource, reducing everyone's future output. Each farmer
is tempted to overuse before others do, but if all overuse, the resource
is destroyed and everyone suffers.
                """.strip(),
                expected_players=6,
            ),

            # ==== SIGNALING GAMES ====
            TestScenario(
                id="signaling_job_market",
                name="MBA Certification Signal",
                category=ScenarioCategory.SIGNALING,
                expected_type="job_market_signaling",
                description="""
A job candidate is deciding whether to get an expensive MBA certification.
High-ability candidates find the MBA easier to complete (cost: $50k) than
low-ability candidates (cost: $100k). Employers can't directly observe ability
but can see if the candidate has the MBA. The MBA itself doesn't add skills,
but may signal ability to employers who then offer higher salaries.
                """.strip(),
            ),
            TestScenario(
                id="signaling_cheap_talk",
                name="Party Coordination Cheap Talk",
                category=ScenarioCategory.SIGNALING,
                expected_type="cheap_talk",
                description="""
Friends are texting about which party to attend tonight. One friend has info
about which parties are good but her messages are non-binding - she could
say anything. The other friend can choose to believe or ignore her
recommendation. If interests are aligned (both want a good party), the
recommendation is credible. If interests conflict (she wants to avoid him),
the talk becomes cheap.
                """.strip(),
            ),

            # ==== AUCTION GAMES ====
            TestScenario(
                id="auction_first_price",
                name="Art Auction First Price",
                category=ScenarioCategory.AUCTION,
                expected_type="first_price_auction",  # Fixed: matches GameType.FIRST_PRICE_AUCTION
                description="""
Three collectors are bidding on a rare painting at a sealed-bid auction.
Each privately values the painting (valuations: $100k, $150k, $200k) and
simultaneously submits a bid. The highest bidder wins and pays their bid.
Each bidder must balance bidding high enough to win against paying less
than their valuation.
                """.strip(),
                expected_players=3,
            ),
            TestScenario(
                id="auction_second_price",
                name="Online Auction Vickrey",
                category=ScenarioCategory.AUCTION,
                expected_type="second_price_auction",  # Fixed: matches GameType.SECOND_PRICE_AUCTION
                description="""
An online auction site uses second-price bidding. Bidders submit sealed bids,
the highest bidder wins, but pays only the second-highest bid amount. This
mechanism incentivizes bidders to bid their true valuation since the price
paid is independent of their own bid.
                """.strip(),
            ),
            TestScenario(
                id="auction_all_pay",
                name="Research Grant Contest",
                category=ScenarioCategory.AUCTION,
                expected_type="all_pay_auction",
                description="""
Multiple researchers compete for a single grant. Each invests time writing
proposals, and all investments are lost regardless of outcome. Only the
best proposal wins the grant. This creates all-pay dynamics where everyone
pays (invests effort) but only one wins.
                """.strip(),
            ),

            # ==== COOPERATIVE GAMES ====
            TestScenario(
                id="cooperative_cost_share",
                name="Friends Subscription Split",
                category=ScenarioCategory.COOPERATIVE,
                expected_type="cost_sharing_game",  # Fixed: matches GameType.COST_SHARING_GAME
                description="""
Three friends want to share a streaming subscription that costs $18/month.
Alice values it at $10, Bob at $8, and Carol at $6. The total value ($24)
exceeds the cost ($18), so sharing creates surplus. They need to find a
fair way to split the cost that reflects each person's value from the service.
                """.strip(),
                expected_players=3,
            ),
            TestScenario(
                id="cooperative_voting",
                name="Committee Voting Power",
                category=ScenarioCategory.COOPERATIVE,
                expected_type="voting_game",
                description="""
A corporate board has 5 members with different voting weights: 40%, 25%,
20%, 10%, 5%. Decisions require >50% to pass. This means some coalitions
can pass decisions while others can't. The Shapley value measures each
member's real voting power based on their ability to be the swing vote.
                """.strip(),
                expected_players=5,
            ),
            TestScenario(
                id="cooperative_coalition",
                name="Firms Joint Venture",
                category=ScenarioCategory.COOPERATIVE,
                expected_type="coalition_game",  # Fixed: matches GameType.COALITION_GAME
                description="""
Three firms are considering a joint venture. Each can generate limited
profits alone, but together they can access economies of scale. Firm A
alone: $10M, Firm B alone: $8M, Firm C alone: $5M. A+B together: $25M,
A+C together: $20M, B+C together: $15M, All three: $40M. They must form
coalitions and decide how to split the gains.
                """.strip(),
                expected_players=3,
            ),
        ]

    @staticmethod
    def get_stress_test_scenarios() -> list[TestScenario]:
        """Get stress test scenarios designed to find system weaknesses."""
        return [
            # ==== AMBIGUITY STRESS TESTS ====
            TestScenario(
                id="stress_hybrid_pd_coord",
                name="Hybrid PD-Coordination Signals",
                category=ScenarioCategory.STRESS_AMBIGUITY,
                expected_type="hybrid",
                is_hybrid=True,
                alternative_types=["prisoners_dilemma", "coordination"],
                description="""
Two departments must decide on a software platform. If both choose the same
platform, they can share resources efficiently - great outcome (4, 4). If
they choose different platforms, there's friction but each works (2, 2).
However, the IT department prefers Platform A, while Sales prefers Platform B.
If forced onto the other's preferred platform, there's resentment (1, 3 or 3, 1).
Coordination is key, but each has a preferred equilibrium.
                """.strip(),
                notes="Has coordination structure but also PD-like temptation dynamics",
            ),
            TestScenario(
                id="stress_underspec_no_payoffs",
                name="Scenario Without Explicit Payoffs",
                category=ScenarioCategory.STRESS_AMBIGUITY,
                expected_type="unknown",
                description="""
Two companies are negotiating a merger. They can each be transparent or
strategic about their financials. Being transparent is risky but builds trust.
Being strategic protects them but creates suspicion. The outcome depends
on whether trust is established for the merger to proceed successfully.
                """.strip(),
                notes="No explicit payoffs - system should infer or request",
            ),
            TestScenario(
                id="stress_contradictory_timing",
                name="Contradictory Timing Signals",
                category=ScenarioCategory.STRESS_AMBIGUITY,
                expected_type="error",
                description="""
Two players make their decisions simultaneously at the same time. Player A
moves first, then Player B sees what A did and responds. They both choose
at the same moment whether to cooperate or defect.
                """.strip(),
                notes="Contains 'simultaneously' but also 'moves first' - should detect contradiction",
            ),
            TestScenario(
                id="stress_multitype",
                name="Could Be Multiple Types",
                category=ScenarioCategory.STRESS_AMBIGUITY,
                expected_type="bargaining",
                alternative_types=["ultimatum", "nash_bargaining", "alternating_offers"],
                description="""
A buyer and seller are negotiating over a house price. The seller can
reject any offer. They go back and forth with counteroffers, but the
seller has the power to walk away at any time. The buyer's outside
option is another house at $400k. They need to agree or no deal happens.
                """.strip(),
                notes="Has elements of ultimatum, nash bargaining, and alternating offers",
            ),

            # ==== EDGE CASE STRESS TESTS ====
            TestScenario(
                id="stress_3plus_players",
                name="Four-Player Prisoner's Dilemma",
                category=ScenarioCategory.STRESS_EDGE_CASE,
                expected_type="n_player_pd",
                expected_players=4,
                description="""
Four colleagues can each choose to contribute to a team project or free-ride.
If all contribute, everyone succeeds (payoff: 3 each). If one free-rides while
others work, the free-rider benefits more (payoff: 4) while workers get less (2).
If all free-ride, the project fails (payoff: 1 each). This is a 4-player
prisoner's dilemma with n-player payoff structure.
                """.strip(),
            ),
            TestScenario(
                id="stress_asymmetric_matrix",
                name="Asymmetric 2x3 Game",
                category=ScenarioCategory.STRESS_EDGE_CASE,
                expected_type="asymmetric_game",
                description="""
Player A has 2 strategies: High or Low. Player B has 3 strategies: Left,
Center, or Right. Payoffs: (H,L)=(3,2), (H,C)=(1,4), (H,R)=(2,1),
(L,L)=(2,3), (L,C)=(4,2), (L,R)=(1,3). Find the equilibrium of this
asymmetric game where players have different action sets.
                """.strip(),
            ),
            TestScenario(
                id="stress_no_pure_equilibrium",
                name="Matching Pennies Variant",
                category=ScenarioCategory.STRESS_EDGE_CASE,
                expected_type="matching_pennies",
                description="""
A hider and seeker play a game. The hider can go Left or Right. The seeker
can Search Left or Search Right. If seeker finds hider, seeker wins (+1, -1).
If seeker misses, hider wins (-1, +1). This zero-sum game has no pure
strategy Nash equilibrium - only a mixed strategy solution.
                """.strip(),
                notes="System should find mixed equilibrium (50-50, 50-50)",
            ),
            TestScenario(
                id="stress_multiple_equilibria",
                name="Battle of Sexes with 3 Options",
                category=ScenarioCategory.STRESS_EDGE_CASE,
                expected_type="battle_of_sexes",
                description="""
A couple deciding on activities can choose: Movie, Concert, or Stay Home.
Both prefer being together, but he prefers Movie (3,2), she prefers Concert
(2,3), and Stay Home is a compromise (2,2). Separate activities: (0,0).
There are multiple equilibria - system should find and present all.
                """.strip(),
            ),
            TestScenario(
                id="stress_degenerate",
                name="All Payoffs Equal",
                category=ScenarioCategory.STRESS_EDGE_CASE,
                expected_type="degenerate",
                description="""
Two players each choose A or B. Regardless of what either chooses, both
players always receive a payoff of 5. Every strategy combination is a
Nash equilibrium since no player can improve by deviating.
                """.strip(),
                notes="System should identify as degenerate case with infinite equilibria",
            ),

            # ==== MALFORMED INPUT STRESS TESTS ====
            TestScenario(
                id="stress_non_numeric",
                name="Non-Numeric Payoffs",
                category=ScenarioCategory.STRESS_MALFORMED,
                expected_type="requires_conversion",
                description="""
Alice and Bob are deciding what to eat. If both choose Pizza, Alice is
'very happy' and Bob is 'happy'. If Alice picks Pizza and Bob picks Sushi,
Alice is 'unhappy' and Bob is 'somewhat happy'. If both pick Sushi, Alice
is 'okay' and Bob is 'very happy'. The system must convert these qualitative
payoffs to numbers.
                """.strip(),
                notes="System should either convert or request numeric payoffs",
            ),
            TestScenario(
                id="stress_missing_batna",
                name="Bargaining Without BATNA",
                category=ScenarioCategory.STRESS_MALFORMED,
                expected_type="nash_bargaining",
                description="""
Two partners are splitting profits from their business. They generated
$100,000 this year. They need to decide how to divide it. No information
is given about what happens if they disagree or what their alternatives are.
                """.strip(),
                notes="System should assume BATNA=0 or request outside option info",
            ),
            TestScenario(
                id="stress_xss_injection",
                name="Input with HTML/Script Injection",
                category=ScenarioCategory.STRESS_MALFORMED,
                expected_type="prisoners_dilemma",
                description="""
<script>alert('xss')</script>
Two prisoners face the <b>classic dilemma</b>. Each can <a href="javascript:void">
betray</a> or stay silent. Payoffs are: mutual silence (3,3), mutual betrayal
(1,1), one betrays (5,0). <img src=x onerror=alert(1)>
                """.strip(),
                notes="System should sanitize HTML/script tags and process normally",
            ),
            TestScenario(
                id="stress_extremely_long",
                name="Extremely Long Input",
                category=ScenarioCategory.STRESS_MALFORMED,
                expected_type="prisoners_dilemma",
                description="""
Two people are deciding whether to cooperate or defect. They have been
thinking about this decision for a very long time. In fact, they have been
contemplating all the various factors that might influence their choice.
The first person, let's call them Player A, has been considering how their
action will affect not only their own payoff but also the payoff of Player B.
Meanwhile, Player B has been doing similar calculations, trying to predict
what Player A might do. The situation is symmetric, meaning both players
face exactly the same decision and the same payoff structure. If both
cooperate, they each receive a moderate reward. If both defect, they each
receive a small punishment. But if one cooperates while the other defects,
the defector gets the best outcome while the cooperator gets the worst.
This creates the classic tension between individual rationality and
collective welfare. Each player, thinking only of themselves, is tempted
to defect regardless of what the other does. But if both follow this logic,
they end up worse off than if they had both cooperated. The payoff matrix
is as follows: mutual cooperation yields (3,3), mutual defection yields
(1,1), and asymmetric outcomes yield (5,0) or (0,5) depending on who
defected. This structure captures many real-world situations where
individual incentives conflict with group welfare.
                """.strip() + " This scenario continues with additional context. " * 50,
                notes="System should handle or truncate very long inputs",
            ),

            # ==== BOUNDARY STRESS TESTS ====
            TestScenario(
                id="stress_zero_payoffs",
                name="All Zero Payoffs",
                category=ScenarioCategory.STRESS_BOUNDARY,
                expected_type="zero_game",
                description="""
Two players choose between A and B. All outcomes result in payoff (0, 0).
No player ever gains or loses anything regardless of choices made.
                """.strip(),
                notes="System should handle without division errors",
            ),
            TestScenario(
                id="stress_negative_payoffs",
                name="All Negative Payoffs",
                category=ScenarioCategory.STRESS_BOUNDARY,
                expected_type="loss_minimization",
                description="""
Two firms in a declining market must choose to Exit or Stay. If both Exit,
they each lose $10M in shutdown costs (-10, -10). If both Stay, they fight
for a shrinking market (-5, -5). If one Exits while other Stays, the exiter
loses more (-15) while stayer loses less (-3). All outcomes are losses.
                """.strip(),
                notes="System should handle negative-only payoffs correctly",
            ),
            TestScenario(
                id="stress_huge_payoffs",
                name="Billion-Dollar Payoffs",
                category=ScenarioCategory.STRESS_BOUNDARY,
                expected_type="prisoners_dilemma",
                description="""
Two mega-corporations are deciding on a price-fixing scheme. Payoffs in billions:
Mutual cooperation (price-fixing): ($5B, $5B). Mutual defection (competition):
($1B, $1B). One defects: ($8B, $0.1B). Standard PD with very large numbers.
                """.strip(),
                notes="System should handle large numbers without overflow",
            ),
            TestScenario(
                id="stress_tiny_payoffs",
                name="Fractional Micropayoffs",
                category=ScenarioCategory.STRESS_BOUNDARY,
                expected_type="coordination",
                description="""
In a microtransaction game, players choose to coordinate or not. Payoffs:
Both coordinate: (0.00003, 0.00003). Both don't: (0.00001, 0.00001).
Mismatch: (0.000005, 0.000025). Tiny fractional payoffs requiring precision.
                """.strip(),
                notes="System should handle very small decimals with precision",
            ),
        ]

    @staticmethod
    def get_all_scenarios() -> list[TestScenario]:
        """Get all scenarios (standard + stress tests)."""
        return ScenarioLoader.get_standard_scenarios() + ScenarioLoader.get_stress_test_scenarios()

    @staticmethod
    def get_scenarios_by_category(category: ScenarioCategory) -> list[TestScenario]:
        """Get scenarios filtered by category."""
        return [s for s in ScenarioLoader.get_all_scenarios() if s.category == category]

    @staticmethod
    def get_scenario_by_id(scenario_id: str) -> TestScenario | None:
        """Get a single scenario by ID."""
        for scenario in ScenarioLoader.get_all_scenarios():
            if scenario.id == scenario_id:
                return scenario
        return None
