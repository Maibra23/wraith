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
      "Two teammates, Maya and Jay, are deciding whether to prepare for the quarterly presentation or wing it. If both prepare, they deliver a strong presentation and each gets a $500 bonus. If one prepares while the other wings it, the one who prepared does all the work for a $100 bonus while the slacker gets $400. If both wing it, the presentation bombs and neither gets anything. They each decide without knowing what the other will do. What's the best strategy?",
  },
  {
    id: "two-firms-pricing",
    category: "classic_2x2",
    label: "Two firms High or Low price",
    scenario:
      "Two competing firms, NexTech and DataCorp, need to set prices for a cloud storage product. Each can price high at $12 per month or low at $6 per month. If both price high, each earns about $10M in quarterly profit. If one goes low while the other stays high, the low-price firm captures more customers and earns $15M while the high-price firm only makes $5M. If both go low, they split the market and each earns around $6M. Both firms decide at the same time. What's the best pricing strategy?",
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
      "I'm negotiating my starting salary with Maria Chen at TechVenture Inc. They offered $85,000, but the market rate for this role is $95,000. I also have another offer from DataFlow at $80,000, which is my backup if negotiations fall through. TechVenture estimates that hiring me could generate roughly $110,000 in productivity gains, and if I walk away, they would need to restart their search, which could delay their project. Given these circumstances, we're in a sequential negotiation where they make offers and I respond. What salary should I propose?",
  },
  {
    id: "vendor-contract",
    category: "bargaining",
    label: "Contract terms with vendor",
    scenario:
      "I work in procurement at Ridgewood Hospital and I'm negotiating a 2-year contract with SupplyCo for medical supplies. They quoted $120,000, but I have an alternative supplier, MedSource, offering $108,000 for the same scope. SupplyCo's cost to fulfill this contract is around $95,000, and they need to close by March 31 for their quarterly targets, which gives me some time leverage. We have two rounds of offers to reach an agreement. What negotiation strategy should I use?",
  },
  // -------------------------------------------------------------------------
  // Sequential
  // -------------------------------------------------------------------------
  {
    id: "classmates-project",
    category: "sequential",
    label: "Classmates group project",
    scenario:
      "Two classmates, Priya and Marcus, have a group project due Friday. Priya decides first whether to handle the hard part or leave it. Marcus then sees what Priya did and decides whether to pick up the slack or just do his own share. If Priya does the hard work and Marcus helps, both get 85%. If Priya skips but Marcus covers, Priya gets 90% while Marcus gets only 70%. If Priya works but Marcus slacks, Priya gets 75% and Marcus gets 90%. If both slack, the project fails and both get 40%. What will happen?",
  },
  {
    id: "entrant-incumbent",
    category: "sequential",
    label: "Startup enters market",
    scenario:
      "FlowTech, a startup, is considering entering the Denver broadband market where MegaTel dominates. FlowTech decides first whether to enter or stay out. If FlowTech enters, MegaTel will respond by either accommodating the new competitor or fighting with aggressive price cuts. If FlowTech stays out, MegaTel keeps making $10M per quarter. If FlowTech enters and MegaTel accommodates, FlowTech makes $4M and MegaTel makes $6M. But if MegaTel fights, both companies lose money: FlowTech loses $2M and MegaTel earns only $2M. Should FlowTech enter this market?",
  },
  {
    id: "trust-game",
    category: "sequential",
    label: "Trust game investment",
    scenario:
      "Riley and Morgan are in a trust game. Riley starts with $10 and can send any amount to Morgan. Whatever Riley sends gets tripled before reaching Morgan. Then Morgan decides how much to return to Riley: nothing, half, or all of what they received. For example, if Riley sends $10, Morgan receives $30 and can return $0, $15, or $30. The dilemma is that pure self-interest would lead Morgan to keep everything, but if both cooperate, they can both end up better off. What should Riley send, and what will Morgan do?",
  },
  // -------------------------------------------------------------------------
  // Repeated
  // -------------------------------------------------------------------------
  {
    id: "friends-weekend",
    category: "repeated",
    label: "Two friends every weekend",
    scenario:
      "Jordan and Casey meet every weekend for the foreseeable future. Each week they both decide whether to show up at the movies or bail for other plans. When both show up, they each enjoy the outing and value it at $80. If one bails while the other shows up, the person left alone only gets $20 of enjoyment, while the one who bailed gets $100 doing their own thing. If both bail, each ends up with a mediocre $30 alternative. This happens every week with no end in sight. In a single weekend, bailing seems tempting. But since this repeats, both friends might find ways to encourage each other to keep showing up. What strategy helps them maintain their friendship?",
  },
  {
    id: "gas-stations",
    category: "repeated",
    label: "Two gas stations daily price",
    scenario:
      "QuickFill and GasStop are two gas stations on the same corner in Springfield. Every day, each station sets its price either high at $4.29 per gallon or low at $3.89. When both price high, each earns about $5,200 that day. When both price low, each only earns about $2,100. But if one undercuts the other, the cheap station earns about $8,400 while the expensive one makes just $1,000. This happens every single day, indefinitely. What's the best pricing approach?",
  },
  // -------------------------------------------------------------------------
  // Multi-player
  // -------------------------------------------------------------------------
  {
    id: "roommates-internet",
    category: "multiplayer",
    label: "Four roommates internet bill",
    scenario:
      "Four roommates, Sam, Jordan, Alex, and Taylor, need to fund a $100 monthly fiber connection. Each can either contribute $25 or skip paying. The internet only works if they collectively cover the full bill. If all four pay, everyone enjoys fast internet worth about $40 in value to each person. If only three pay, the bill comes up short and they can only afford a slower plan worth $25 each. If two or fewer pay, there's no internet at all. Everyone decides at the same time without knowing what the others will do. What's the best approach, and what will likely happen?",
  },
  {
    id: "classmates-volunteer",
    category: "multiplayer",
    label: "Three classmates volunteer to submit",
    scenario:
      "Three classmates, Morgan, Riley, and Quinn, need to submit their group report by 5pm. Submitting takes about 2 hours of effort, which costs whoever does it about $20 in lost time. If at least one person handles the submission, everyone passes and gets a grade worth $60. If more people help, the work gets split and costs less for each volunteer. But if nobody steps up, everyone fails. Each person decides whether to volunteer or wait, all at the same time. The dilemma is that everyone benefits if someone else does it, but if everyone thinks that way, nothing gets done. What's the best strategy?",
  },
  {
    id: "farmers-commons",
    category: "multiplayer",
    label: "Farmers shared irrigation",
    scenario:
      "Four neighboring farmers, Garcia, Chen, O'Brien, and Patel, share an irrigation canal that needs $400 annually for maintenance. Each farmer can contribute $100 or skip. When fully funded, each farmer's crops yield $300 in profit. With only three contributors, the canal runs at reduced capacity and yields drop to $200 per farmer. With two contributors, yields fall to $100 each. If only one or no one contributes, the canal fails completely and crops die, causing each farmer to lose $200. Everyone decides at the same time. What should each farmer do?",
  },
  // -------------------------------------------------------------------------
  // Signaling
  // -------------------------------------------------------------------------
  {
    id: "job-signaling",
    category: "signaling",
    label: "Job candidate certificate",
    scenario:
      "I'm applying to TechVenture Inc, but they can't directly observe my true ability level. I'm considering getting the AWS Solutions Architect certification to signal my skills. The certification would cost me around $2,000 and 80 hours of study, but it's much harder for less qualified candidates to obtain. TechVenture pays $120,000 to certified candidates and $70,000 to those without certification. The question is whether getting certified will help me stand out, or if everyone will end up getting certified anyway, making it less valuable as a signal. Should I invest in the certificate?",
  },
  {
    id: "cheap-talk-party",
    category: "signaling",
    label: "Two friends cheap talk before party",
    scenario:
      "Sam and Jordan are deciding whether to go to Blake's party Saturday. Sam privately knows their mood, either good or bad, but Jordan doesn't. Sam can send a message saying they're up for it or would rather skip. Jordan then suggests going to the party or staying in. Both would be happiest if Jordan's suggestion matches Sam's true mood, since they enjoy doing things together. The interesting question is whether Sam's message will actually be believed, since there's no cost to saying anything. Will Sam tell the truth about their mood, and will Jordan trust what Sam says?",
  },
  // -------------------------------------------------------------------------
  // Auction
  // -------------------------------------------------------------------------
  {
    id: "first-price-auction",
    category: "auction",
    label: "First-price sealed-bid auction",
    scenario:
      "I'm bidding in a first-price sealed-bid auction for a Department of Transport road-maintenance contract. My firm values this contract at $500,000, since our cost to complete the work is $300,000 and winning at any price above that would be profitable. There are 4 other bidders competing. All bidders submit sealed bids at the same time, and the highest bidder wins and pays their bid. The challenge is that if I bid my full value, I win more often but make no profit. If I bid too low, I might lose. How much should I bid?",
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
      "My firm NexGen is competing for a $100,000 government grant against Omega Corp and Delta Labs. This is an all-pay contest, meaning everyone pays whatever they bid regardless of whether they win. Only the highest bidder gets the grant. We value the grant at $100,000, Omega values it at $90,000, and Delta at $80,000. The tricky part is that any predictable bid can be exploited by competitors. All firms submit bids at the same time. How should I approach this strategically?",
  },
  // -------------------------------------------------------------------------
  // Cooperative / Coalition
  // -------------------------------------------------------------------------
  {
    id: "three-friends-subscription",
    category: "cooperative",
    label: "Three friends shared subscription",
    scenario:
      "Maya, James, and Sam want to share a StreamPlus family plan that costs $40. Maya values the service at $20, James at $15, and Sam at $10. Together they get $45 in total value, leaving $5 in surplus after paying for the plan. The question is how to fairly split the cost or divide the benefit. Each person contributes different value to the group, and any two of them could form a smaller group instead. How should they divide things up fairly?",
  },
  {
    id: "classmates-cost-share",
    category: "cooperative",
    label: "Three classmates cost sharing",
    scenario:
      "Priya, Marcus, and Jordan are sharing a group project tool subscription that costs $50. Priya values the tool at $35, Marcus at $30, and Jordan at $25. Together they get $90 in value, leaving $40 in surplus after paying. Each person values the tool differently, and any pair could form their own smaller group. How should they fairly split the $50 cost based on what each person brings to the group?",
  },
  {
    id: "coalition-joint-venture",
    category: "cooperative",
    label: "Three firms coalition",
    scenario:
      "TechCorp, DataFlow, and CloudNine are considering forming a data-sharing alliance. Working alone, TechCorp makes $10M, DataFlow makes $8M, and CloudNine makes $6M. But partnerships create more value: TechCorp and DataFlow together make $25M, TechCorp and CloudNine make $20M, and DataFlow and CloudNine make $18M. If all three join forces, they can generate $40M total. The question is how to fairly divide this $40M so that no company feels they'd be better off breaking away to form a smaller partnership. What's a fair division that keeps everyone in the alliance?",
  },
];
