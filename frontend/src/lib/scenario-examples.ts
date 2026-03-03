/**
 * Comprehensive scenario examples across all 8 game-theory categories.
 * Each scenario includes key classification parameters: players, timing, actions, payoffs, BATNA (when relevant).
 */

export type ScenarioCategory =
  | "classic_2x2"
  | "bargaining"
  | "sequential"
  | "repeated"
  | "multiplayer"
  | "signaling"
  | "auction"
  | "cooperative";

export interface ScenarioExample {
  id: string;
  category: ScenarioCategory;
  label: string;
  scenario: string;
}

function shuffleArray<T>(array: T[]): T[] {
  const copy = [...array];
  for (let i = copy.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy;
}

export function getShuffledExamples(count: number): ScenarioExample[] {
  return shuffleArray(SCENARIO_EXAMPLES).slice(0, count);
}

export const SCENARIO_EXAMPLES: ScenarioExample[] = [
  // -------------------------------------------------------------------------
  // Classic 2x2
  // -------------------------------------------------------------------------
  {
    id: "friends-move",
    category: "classic_2x2",
    label: "Two friends help with move",
    scenario:
      "Two friends (Alex and Sam) are deciding whether to help each other move on Saturday. Each can Help or Skip. Both Help: the move is efficient, both save on movers (net +$200 each). One Helps, one Skips: helper does all the work alone and is exhausted (net -$100), skipper saves time and gets free help (net +$300). Both Skip: each hires movers individually, manageable but costly (net -$50 each). They decide at the same time without knowing the other's choice. What should each do?",
  },
  {
    id: "teammates-presentation",
    category: "classic_2x2",
    label: "Teammates prepare or wing it",
    scenario:
      "Two teammates (Maya and Jay) are choosing whether to prepare for the quarterly presentation or wing it. Each can Prepare or Wing it. Both Prepare: they deliver a strong presentation, each gets a $500 bonus (value $500 each). One Prepares, one Wings: preparer carries the team alone and gets a C grade with $100 bonus (value $100), winger coasts to an A and $400 bonus (value $400). Both Wing: disaster, both get an F and no bonus (value $0 each). Decisions are made at the same time without knowing the other's choice. This is a Prisoner's Dilemma: winging it dominates preparing, yet both preparing yields higher payoffs than both winging it. What is the best strategy?",
  },
  {
    id: "two-firms-pricing",
    category: "classic_2x2",
    label: "Two firms High or Low price",
    scenario:
      "Two competing firms (NexTech and DataCorp) must set prices for a cloud storage product. Each can choose High ($12/month) or Low ($6/month). If both High: each earns $10.2M quarterly profit. If one Low, one High: the Low firm gains market share and earns $15.1M, the High firm earns $5.0M. If both Low: each earns $6.3M. Decisions are simultaneous. Information is complete. What is the best strategy?",
  },
  {
    id: "couple-climate",
    category: "classic_2x2",
    label: "Two countries climate cooperation",
    scenario:
      "Two countries (Nordia and Suden) are deciding whether to cooperate on climate policy or defect. Each can Cooperate or Defect. Both Cooperate: both invest $2B and each gains $10B in avoided damage (net $8B each). One Cooperates, one Defects: cooperator spends $2B and gets $4B benefit ($2B net), defector gets $12B benefit ($12B net). Both Defect: no investment, each gets $3B in avoided damage ($3B net). They decide at the same time. What should each do?",
  },
  // -------------------------------------------------------------------------
  // Bargaining
  // -------------------------------------------------------------------------
  {
    id: "roommate-couch",
    category: "bargaining",
    label: "Roommates split couch cost",
    scenario:
      "I'm splitting the cost of a new $600 couch with my roommate Jamie. The couch is worth $400 in comfort value to me and $350 to Jamie. My BATNA: keep my old chair (value $0 to me). Jamie's BATNA: keep their current couch (value $50 to them after repairs). If we buy together, total value is $750 minus $600 cost = $150 surplus to split. We take turns making offers. What split should I propose?",
  },
  {
    id: "couple-gift-card",
    category: "bargaining",
    label: "Couple split gift card",
    scenario:
      "Jordan and Taylor have a $200 gift card expiring this month. Jordan prefers dining at Bistro Max (values dining at $180, streaming at $50). Taylor prefers a year of StreamPlus (values streaming at $180, dining at $50). If they can't agree, the card expires worthless (BATNA = $0 each). They can split the $200 any way: all dining, all streaming, or some mix. They negotiate back and forth. What's a fair division?",
  },
  {
    id: "salary-negotiation",
    category: "bargaining",
    label: "Salary negotiation with BATNA",
    scenario:
      "I'm negotiating my starting salary with Maria Chen at TechVenture Inc. They offered $85,000. Market rate for this role is $95,000. I have an offer from DataFlow at $80,000, so my BATNA is $80,000. TechVenture values filling this role at $110,000 (productivity gains from hiring me). If I walk away, they would need to restart their search, costing them time and potentially losing the project momentum—their BATNA value is effectively $0 (no immediate hire). The total surplus is therefore $110,000 (value they get from hiring me) minus $80,000 (my BATNA) = $30,000. With equal bargaining power (0.5 each), Nash bargaining predicts I receive my BATNA plus half the surplus: $80,000 + $15,000 = $95,000. Timing is sequential: they offer, I counter or accept. What should I propose?",
  },
  {
    id: "vendor-contract",
    category: "bargaining",
    label: "Contract terms with vendor",
    scenario:
      "I (procurement at Ridgewood Hospital) am negotiating a 2-year contract with SupplyCo for medical supplies. They quoted $120,000; my alternative supplier (MedSource) quoted $108,000 for the same scope, so my BATNA is $108,000 (I pay $108k to MedSource if no deal). SupplyCo's cost to fulfill this contract is $95,000. Their BATNA is selling to another hospital at their standard margin, netting them $10,000 profit on a similar deal. So SupplyCo's BATNA value is $10,000. The surplus available is: $120,000 (their quote) - $108,000 (my BATNA) = $12,000 from my perspective, but the true joint surplus is $108,000 - $95,000 = $13,000 (what I'd pay minus their cost). SupplyCo needs to close by March 31 (end of quarter), giving me time leverage. We have two rounds of offers; timing is sequential. What strategy should I use?",
  },
  // -------------------------------------------------------------------------
  // Sequential
  // -------------------------------------------------------------------------
  {
    id: "classmates-project",
    category: "sequential",
    label: "Classmates group project",
    scenario:
      "Two classmates (Priya and Marcus) on a group project due Friday. Priya moves first: do the hard part (coding) or leave it. Marcus sees that and then chooses: pick up the slack or do only his share (write-up). If Priya does coding and Marcus picks up slack: both get 85% (Priya 85, Marcus 85). If Priya leaves it and Marcus picks up: Priya 90%, Marcus 70%. If Priya does coding and Marcus only write-up: Priya 75%, Marcus 90%. If Priya leaves it and Marcus only write-up: project fails, both 40%. Sequential, complete information. What's the outcome?",
  },
  {
    id: "entrant-incumbent",
    category: "sequential",
    label: "Startup enters market",
    scenario:
      "FlowTech (startup) is considering entering the broadband market in Denver, where MegaTel is the incumbent. FlowTech moves first: Enter or Stay Out. If Enter, MegaTel responds: Accommodate (share the market) or Fight (slash prices). Stay Out: FlowTech $0, MegaTel $10M quarterly. Enter + Accommodate: FlowTech $4M, MegaTel $6M. Enter + Fight: FlowTech loses $2M, MegaTel $2M. Sequential timing, complete information. What should FlowTech do?",
  },
  {
    id: "trust-game",
    category: "sequential",
    label: "Trust game investment",
    scenario:
      "Riley and Morgan play a trust game. Riley starts with $10 and moves first: send $0, $5, or $10 to Morgan. Any amount sent is tripled by the experimenter (e.g., $10 becomes $30). Morgan then sees the tripled amount and chooses one of three options: Return Nothing ($0 back to Riley), Return Half (give Riley half of what Morgan received), or Return All (give Riley the full tripled amount). Payoffs if Riley sends $10: Morgan gets $30, then if Morgan returns nothing: Riley $0, Morgan $30; if Morgan returns half: Riley $15, Morgan $15; if Morgan returns all: Riley $30, Morgan $0. By backward induction, a purely self-interested Morgan returns nothing; anticipating this, Riley sends $0. But cooperation (send $10, return half) yields $15 each—better than $10/$0. Sequential, complete information. What should Riley send, and what will Morgan do?",
  },
  // -------------------------------------------------------------------------
  // Repeated
  // -------------------------------------------------------------------------
  {
    id: "friends-weekend",
    category: "repeated",
    label: "Two friends every weekend",
    scenario:
      "Jordan and Casey meet every weekend for the foreseeable future (assume at least 10 weeks, with no known end date). Each week they simultaneously choose to Cooperate (go to the movies together) or Defect (bail for other plans). If both Cooperate: each values the outing at $80. One Cooperates, one Defects: cooperator is left alone (value $20), defector gets their preferred plan (value $100). Both Defect: each gets a mediocre alternative (value $30). This repeats weekly with a discount factor of approximately 0.9 (future weeks matter almost as much as this week). In a one-shot game, Defect dominates. But with repetition, strategies like Tit-for-Tat or Grim Trigger can sustain cooperation. What strategy sustains cooperation, and under what conditions?",
  },
  {
    id: "gas-stations",
    category: "repeated",
    label: "Two gas stations daily price",
    scenario:
      "QuickFill and GasStop are the two gas stations on the same corner in Springfield. Each day they set price High ($4.29/gal) or Low ($3.89/gal) simultaneously. Both High: each earns about $5,200 that day. Both Low: each earns about $2,100. One Low, one High: the Low station earns about $8,400, the High earns about $1,000. Repeated daily. What's the best approach?",
  },
  // -------------------------------------------------------------------------
  // Multi-player
  // -------------------------------------------------------------------------
  {
    id: "roommates-internet",
    category: "multiplayer",
    label: "Four roommates internet bill",
    scenario:
      "Four roommates (Sam, Jordan, Alex, Taylor) need to fund a $100/month fiber connection. Each can Contribute $25 or Free-ride ($0). The internet only works if they collectively pay the $100 bill. If all four contribute ($100 total): internet is active, each gets value $40 from fast internet, net payoff = $40 - $25 = +$15 each. If exactly three contribute ($75 total): bill is short, internet is downgraded to slow plan worth $25 each; contributors net $25 - $25 = $0, free-rider nets $25 - $0 = +$25. If two or fewer contribute: not enough to pay any plan, no internet, everyone gets $0 (contributors lose their $25). This is a public goods game with a provision threshold. Simultaneous decisions. What is the equilibrium, and what happens?",
  },
  {
    id: "classmates-volunteer",
    category: "multiplayer",
    label: "Three classmates volunteer to submit",
    scenario:
      "Three classmates (Morgan, Riley, Quinn) must submit the group report by 5pm. Submitting costs 2 hours of effort (worth $20 in opportunity cost to whoever does it). If at least one person submits, all three pass and receive grade value worth $60 each. If multiple people volunteer, they split the submission work: two volunteers each spend 1 hour ($10 cost each); three volunteers each spend 40 minutes ($7 cost each). If no one submits, all fail and get $0. Payoffs: One volunteer → volunteer nets $60 - $20 = $40, waiters net $60 each. Two volunteers → each volunteer nets $60 - $10 = $50, waiter nets $60. Three volunteers → each nets $60 - $7 = $53. No volunteers → all get $0. Each chooses Volunteer or Wait simultaneously. This is the Volunteer's Dilemma. What's the equilibrium?",
  },
  {
    id: "farmers-commons",
    category: "multiplayer",
    label: "Farmers shared irrigation",
    scenario:
      "Four neighboring farmers (Garcia, Chen, O'Brien, Patel) share an irrigation canal that requires $400 total for annual maintenance. Each can Contribute $100 or Free-ride ($0). The canal's benefit depends on total contributions: if fully funded ($400), each farmer's crops yield $300 profit. If 3 contribute ($300): canal runs at 75% capacity, each farmer gets $200 yield. If 2 contribute ($200): canal runs at 50% capacity, each farmer gets $100 yield. If 1 or 0 contribute: canal fails completely, crops die, each farmer loses $200. Payoffs (yield minus contribution): All contribute → $300 - $100 = +$200 each. Three contribute → contributors get $200 - $100 = +$100, free-rider gets $200 - $0 = +$200. Two contribute → contributors get $100 - $100 = $0, free-riders get $100 each. One or none → everyone gets -$200. This is a public goods game with declining marginal returns. Simultaneous decisions. What should each farmer do?",
  },
  // -------------------------------------------------------------------------
  // Signaling
  // -------------------------------------------------------------------------
  {
    id: "job-signaling",
    category: "signaling",
    label: "Job candidate certificate",
    scenario:
      "I'm a job candidate (high-ability type). TechVenture Inc can't directly observe my ability (asymmetric information). Based on their hiring data, TechVenture believes approximately 40% of applicants are high-ability and 60% are low-ability (prior belief). I can get the AWS Solutions Architect certification as a signal. Cost to me (high-ability): $2,000 and 80 hours of study. Cost to a low-ability type: $4,500 and 200 hours (harder for them). TechVenture pays $120,000 to certified candidates (believing they're high-ability) and $70,000 to uncertified candidates. My payoff if certified: $120,000 - $2,000 = $118,000. My payoff if not certified: $70,000. A low-ability type's payoff if certified: $120,000 - $4,500 = $115,500. A low-ability type's payoff if not certified: $70,000. For a separating equilibrium (only high types certify), the signal must be worth it for me but not for low types. Check: $118,000 > $70,000 (yes, I benefit from certifying). Low type: $115,500 > $70,000 (they also benefit!). This suggests a pooling equilibrium where everyone certifies—unless TechVenture adjusts beliefs. Should I get the certificate?",
  },
  {
    id: "cheap-talk-party",
    category: "signaling",
    label: "Two friends cheap talk before party",
    scenario:
      "Sam and Jordan are deciding whether to go to Blake's party Saturday. Sam privately knows their mood: Good (50% chance) or Bad (50% chance). Jordan doesn't know Sam's mood. Sam sends a costless message: \"I'm up for it\" or \"I'd rather skip.\" Jordan then suggests: Go to party or Stay in. Payoffs depend on matching Sam's true preference. If Sam is in Good mood: both prefer going to party (Sam +$50, Jordan +$40 if Go; Sam +$10, Jordan +$10 if Stay). If Sam is in Bad mood: both prefer staying in (Sam +$50, Jordan +$40 if Stay; Sam +$10, Jordan +$10 if Go). Jordan wants to match Sam's preference. Sam's message is cheap talk (costless to send, non-binding). Question: In equilibrium, does Sam's message convey information? Since preferences are aligned (both want the same outcome), there exists an informative equilibrium where Sam truthfully reveals mood and Jordan follows. But a babbling equilibrium (Sam's message ignored) also exists. Sequential, incomplete information. What happens?",
  },
  // -------------------------------------------------------------------------
  // Auction
  // -------------------------------------------------------------------------
  {
    id: "first-price-auction",
    category: "auction",
    label: "First-price sealed-bid auction",
    scenario:
      "I'm bidding in a first-price sealed-bid auction for a Department of Transport road-maintenance contract. My firm's value for this contract is $500,000 (our cost to complete is $300,000, so winning at any price above $300k is profitable). There are 4 other bidders (Atlas Paving, Brice Construction, Delta Roads, and Eason Ltd). Based on past auctions, bidder values are approximately uniformly distributed between $350,000 and $550,000. All 5 bidders submit sealed bids simultaneously. Highest bidder wins and pays their bid. With n=5 risk-neutral bidders and uniform values, the optimal bid is b*(v) = v × (n-1)/n = $500,000 × 4/5 = $400,000. This shades below my value to balance winning probability against profit margin. If I bid my true value ($500k), I'd win more often but make zero profit when I win. How much should I bid?",
  },
  {
    id: "second-price-auction",
    category: "auction",
    label: "Second-price (Vickrey) auction",
    scenario:
      "Three bidders (me, Valerie, and Tom) are in a second-price (Vickrey) auction for a 1967 Ford Mustang. My private value is $45,000. I don't know their values. Highest bidder wins but pays the second-highest bid. All bid at once. What should I bid?",
  },
  {
    id: "all-pay-contest",
    category: "auction",
    label: "All-pay contest / lobbying",
    scenario:
      "My firm (NexGen) is competing in an all-pay lobbying contest for a $100,000 government grant. Omega Corp and Delta Labs are also competing. Each firm's value for the grant: NexGen $100,000, Omega Corp $90,000, Delta Labs $80,000. Rules: everyone pays their bid regardless of outcome; highest bidder wins the grant. With n=3 bidders and known values, the all-pay auction has no pure-strategy equilibrium—any deterministic bid can be exploited. The equilibrium involves mixed strategies: each bidder randomizes over a range of bids. For symmetric bidders with value v and n competitors, expected equilibrium bid is approximately v×(n-1)/(n²) and expected payoff is v/n. My expected bid: $100,000 × 2/9 ≈ $22,222. My expected payoff: $100,000/3 ≈ $33,333 (grant value minus expected bid). The contest dissipates significant value through competitive bidding. All submit bids simultaneously. How should I approach this strategically?",
  },
  // -------------------------------------------------------------------------
  // Cooperative / Coalition
  // -------------------------------------------------------------------------
  {
    id: "three-friends-subscription",
    category: "cooperative",
    label: "Three friends shared subscription",
    scenario:
      "Maya, James, and Sam want to share a StreamPlus family plan. The value each gets from the service: Maya values it at $20, James at $15, Sam at $10. Coalition values (total value members receive): v(Maya) = $20, v(James) = $15, v(Sam) = $10; v(Maya,James) = $35, v(Maya,Sam) = $30, v(James,Sam) = $25; v(all three) = $45. The plan costs $40, so the grand coalition surplus is $5. How should they divide the $45 value (or equivalently, the $5 surplus) using Shapley value?",
  },
  {
    id: "classmates-cost-share",
    category: "cooperative",
    label: "Three classmates cost sharing",
    scenario:
      "Priya, Marcus, and Jordan are sharing a group project tool subscription. Each values the tool: Priya $35, Marcus $30, Jordan $25 (total $90). The subscription costs $50 for all three. Coalition values (value to members): v(Priya) = $35, v(Marcus) = $30, v(Jordan) = $25; v(Priya,Marcus) = $65, v(Priya,Jordan) = $60, v(Marcus,Jordan) = $55; v(all three) = $90. Grand coalition surplus = $90 - $50 = $40. How should they split the $50 cost, or equivalently divide the $40 surplus, using Shapley value?",
  },
  {
    id: "coalition-joint-venture",
    category: "cooperative",
    label: "Three firms coalition",
    scenario:
      "TechCorp, DataFlow, and CloudNine are considering a data-sharing alliance. Characteristic function v(S): v(TechCorp) = $10M, v(DataFlow) = $8M, v(CloudNine) = $6M (standalone). v(TechCorp+DataFlow) = $25M, v(TechCorp+CloudNine) = $20M, v(DataFlow+CloudNine) = $18M (pairs). v(all three) = $40M (grand coalition). The Shapley value allocates based on marginal contributions across all possible orderings. For this game: φ(TechCorp) ≈ $15.83M, φ(DataFlow) ≈ $13.17M, φ(CloudNine) ≈ $11M. Core stability check: For the allocation to be in the core, no coalition should want to break away. Check: TechCorp+DataFlow get $15.83M + $13.17M = $29M ≥ v(TC+DF) = $25M ✓. TechCorp+CloudNine get $15.83M + $11M = $26.83M ≥ v(TC+CN) = $20M ✓. DataFlow+CloudNine get $13.17M + $11M = $24.17M ≥ v(DF+CN) = $18M ✓. The Shapley allocation is in the core—no subcoalition can do better alone. How should they divide the $40M using Shapley value?",
  },
];
