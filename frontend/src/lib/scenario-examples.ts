/**
 * Example scenarios across all 8 game-theory categories, written the way someone with no
 * game-theory background would describe their situation: everyday words, no theory terms, only
 * facts the person could actually know, and money only where money is really at stake. Other
 * outcomes are given as rankings ("best for me", "worst"), ratings out of 10, grades or time.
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
    label: "Help a friend move?",
    scenario:
      "My friend Sam and I are both moving apartments on the same weekend, and we could help each other. We each have to say by Friday whether we'll help, without knowing what the other will say. For each of us, the best case is getting help without having to give any. Next best is both helping each other: tiring, but both moves go fast. Third is neither helping, so we each hire movers. The worst is helping the other and getting no help back. Should I help Sam?",
  },
  {
    id: "dinner-plans",
    category: "classic_2x2",
    label: "Where to meet for dinner",
    scenario:
      "My partner and I agreed to meet for dinner after work, but both our phones died and we can't reach each other. There are two places we always go: the Thai place and the pizza place. I'd rather have Thai and my partner would rather have pizza, but we'd both much rather eat together than alone. Eating alone is equally bad for both of us, whichever place it is. Where should I go?",
  },
  {
    id: "bakery-discount",
    category: "classic_2x2",
    label: "Run a holiday discount?",
    scenario:
      "I run one of the two bakeries on our street, and we're each deciding whether to run a discount for the holiday weekend. Neither of us knows what the other will do until the weekend starts. From past years I know roughly how it goes: if neither of us discounts, we each make about $3,000. If only I discount, I make about $4,000 and she makes about $1,500, and the other way round if only she does. If we both discount, we each make about $2,000. Should I run the discount?",
  },
  {
    id: "late-pitch",
    category: "classic_2x2",
    label: "Stay late to finish the pitch?",
    scenario:
      "My coworker Dana and I could both stay late tonight to finish a big client pitch. We're in different offices and each decide on our own. Here is how I'd rate each outcome out of 10, and Dana feels the same way. If we both stay, we finish the pitch and win the client: 9 out of 10. If I go home on time, it's a normal evening: 5 out of 10, whatever Dana does. If I stay but Dana goes home, the pitch still isn't finished and I've lost my evening for nothing: 1 out of 10. Should I stay late?",
  },
  // -------------------------------------------------------------------------
  // Bargaining
  // -------------------------------------------------------------------------
  {
    id: "roommate-couch",
    category: "bargaining",
    label: "Splitting the cost of a couch",
    scenario:
      "My roommate Jamie and I want to buy a $600 couch for our living room. I'd be willing to pay up to $400 for it on my own, and Jamie says it's worth about $300 to them. If we can't agree, nobody buys it: I keep using my old chair and Jamie keeps their old couch. How should we split the $600?",
  },
  {
    id: "gift-card",
    category: "bargaining",
    label: "Sharing a gift card",
    scenario:
      "My sister and I were given a $200 gift card to share. I want to spend it on clothes and she wants to spend it on books, and the store lets us split it into two cards in any amounts. The card expires at the end of the month, so if we can't agree by then, it's wasted for both of us. How much of it should each of us get?",
  },
  {
    id: "salary-negotiation",
    category: "bargaining",
    label: "Asking for a higher salary",
    scenario:
      "A company offered me a job at $85,000 a year. I have another offer at $80,000, which I'd take if this one falls through. Similar jobs in my city pay about $95,000, so if I say no, they'd have to hire someone else at around that rate. What salary should I ask for?",
  },
  {
    id: "used-car",
    category: "bargaining",
    label: "Haggling over a used car",
    scenario:
      "I'm buying a used car from a private seller who is asking $9,000. A dealer nearby has a very similar car for $8,500, so that's the most I'd pay. The seller mentioned that a dealer offered them $7,000 for it as a trade-in, so they won't go below that. What price should I offer?",
  },
  // -------------------------------------------------------------------------
  // Sequential
  // -------------------------------------------------------------------------
  {
    id: "classmates-project",
    category: "sequential",
    label: "Who does the hard part?",
    scenario:
      "Priya and Marcus are writing a report together, and each gets their own grade for their part. Priya picks first whether to take on the hard section or leave it, and Marcus sees her choice before he decides whether to help with it. If Priya takes it and Marcus helps, they both get 85%. If Priya takes it and Marcus doesn't help, Priya gets 75% and Marcus gets 90%. If Priya leaves it and Marcus does it himself, Priya gets 90% and Marcus gets 70%. If nobody does it, they both get 40%. What will happen?",
  },
  {
    id: "coffee-truck",
    category: "sequential",
    label: "Opening next to a rival",
    scenario:
      "I'm thinking about parking my coffee truck outside an office park where one coffee cart already sells. If I stay away, the cart keeps making about $2,000 a week. If I show up and the cart owner lives with it, I'd make about $800 a week and the cart would make about $1,200. If the cart owner starts a price war instead, I'd lose about $300 a week and the cart would make only $400. The cart owner will see whether I show up before deciding. Should I park there?",
  },
  {
    id: "friend-business",
    category: "sequential",
    label: "Investing in a friend's stall",
    scenario:
      "My friend wants me to put $1,000 into her market stall. She says that with my money she can turn it into $3,000 by the end of the season. After that, she decides whether to pay me back $1,500 and keep $1,500, or keep all $3,000. Nothing is in writing, and we'd each just look out for our own money. If I don't invest, I keep my $1,000 and she gets nothing extra. Should I invest?",
  },
  // -------------------------------------------------------------------------
  // Repeated
  // -------------------------------------------------------------------------
  {
    id: "friends-weekend",
    category: "repeated",
    label: "Movie night every Friday",
    scenario:
      "My friend Casey and I plan a movie night every Friday, and we'll keep doing it for as long as we live in the same town. Each week either of us can show up or cancel at the last minute. Out of 10, a night where we both show up is an 8 for each of us. If I show up and Casey cancels, I'm stuck alone: 2 for me, while Casey gets a 10 doing something else, and the same the other way round. If we both cancel, we each get a 3. How can we keep movie night going?",
  },
  {
    id: "gas-stations",
    category: "repeated",
    label: "Gas prices every day",
    scenario:
      "I own one of the two gas stations at the same crossing. Every morning we each put up our price, either $4.29 or $3.89 a gallon, without knowing the other's price first, and this goes on day after day. When we both charge $4.29, we each make about $5,200 that day. When we both charge $3.89, we each make about $2,100. If one of us charges $3.89 and the other $4.29, the cheaper one makes about $8,400 and the other only $1,000. What price should I set?",
  },
  // -------------------------------------------------------------------------
  // Multi-player
  // -------------------------------------------------------------------------
  {
    id: "roommates-internet",
    category: "multiplayer",
    label: "Paying for the internet",
    scenario:
      "Four of us live together, and fast internet costs $100 a month. Each of us decides on our own whether to pay $25 toward it; whoever pays doesn't get the money back. The internet only gets connected if all four of us pay. Each of us would happily pay up to $40 a month for it. What will happen, and should I pay?",
  },
  {
    id: "classmates-volunteer",
    category: "multiplayer",
    label: "Who books the study room?",
    scenario:
      "Three of us need a study room for Thursday. Booking it means about 20 minutes on hold with the library. Having the room saves each of us about an hour, whoever booked it. If nobody books it, we don't get a room. We each decide on our own whether to call, and we can't check with each other first. Should I be the one to call?",
  },
  {
    id: "road-repair",
    category: "multiplayer",
    label: "Fixing our shared road",
    scenario:
      "Four households share a private gravel road that needs repairs. Each household can put in $100 or nothing, and we each decide on our own. The repair needs at least three households to put in; more money doesn't make it any better. Once it's fixed, every household saves about $300 in car repairs this year, whether they paid or not. If fewer than three put in, nothing gets done and the money isn't returned. Should I put in my $100?",
  },
  // -------------------------------------------------------------------------
  // Signaling
  // -------------------------------------------------------------------------
  {
    id: "job-signaling",
    category: "signaling",
    label: "Is a certificate worth it?",
    scenario:
      "Employers in my field can't tell from an interview whether someone is highly skilled or average, and about half the applicants are highly skilled. A certification exam costs a highly skilled person about $2,000 in fees and study time, but an average person needs courses and retakes that cost about $25,000. Employers pay $90,000 to people they believe are highly skilled and $70,000 to everyone else, and they want to pay each person what that person is really worth. I'm highly skilled. Should I get certified?",
  },
  {
    id: "cheap-talk-party",
    category: "signaling",
    label: "Saying how I feel about a party",
    scenario:
      "My friend Jordan and I are deciding whether to go to a party on Saturday or stay in. Only I know whether I'm in the mood for a party; Jordan can't tell. I text Jordan either \"I'm up for it\" or \"let's skip it\", and then Jordan decides whether we go or stay in. If we go and I was in the mood, or we stay in and I wasn't, we both have a great night. Otherwise we both have a bad night. Should I tell Jordan how I really feel, and will Jordan believe me?",
  },
  // -------------------------------------------------------------------------
  // Auction
  // -------------------------------------------------------------------------
  {
    id: "first-price-auction",
    category: "auction",
    label: "Silent auction bid",
    scenario:
      "At a school fundraiser there is a silent auction for a weekend at a lake cabin. Each of the 5 bidders, including me, writes one bid on a card without seeing the others. The highest bid wins and pays exactly what they wrote. The weekend is worth $500 to me, so that's the most I'd pay. How much should I write?",
  },
  {
    id: "second-price-auction",
    category: "auction",
    label: "Bidding on eBay",
    scenario:
      "I'm bidding on a used camera on eBay against two other people. I enter the most I'm willing to pay, and eBay bids for me automatically: the winner pays just above the second-highest maximum. The camera is worth $450 to me. What maximum should I enter?",
  },
  {
    id: "all-pay-contest",
    category: "auction",
    label: "Spending on a pitch",
    scenario:
      "My company and two others are each preparing a pitch for the same $100,000 contract. Whatever we spend on our pitch is gone whether we win or not, and the client picks the pitch that had the most spent on it. Winning is worth the full $100,000 to each of us. We each decide our budget on our own. How much should we spend?",
  },
  // -------------------------------------------------------------------------
  // Cooperative / Coalition
  // -------------------------------------------------------------------------
  {
    id: "shared-taxi",
    category: "cooperative",
    label: "Sharing a taxi home",
    scenario:
      "Ana, Ben and I are taking one taxi home from the airport. We all live along the same road, so the taxi drops me first, then Ana, then Ben. On my own, a taxi to my place would cost $30, to Ana's $40, and to Ben's $50. Sharing, the whole trip costs $50, the same as Ben's trip alone. How should we split the $50 fare fairly?",
  },
  {
    id: "family-plan",
    category: "cooperative",
    label: "Splitting a streaming plan",
    scenario:
      "Maya, James and I want the same streaming service. A single plan is $10 a month, a plan for two people is $15, and a family plan for three is $18. Each of us would sign up alone if we had to. How should we split the $18 family plan fairly?",
  },
  {
    id: "coalition-joint-venture",
    category: "cooperative",
    label: "Freelancers teaming up",
    scenario:
      "I'm a web designer, and I could team up with a copywriter and a photographer I know. Working alone, I make about $10,000 a month, the copywriter $8,000 and the photographer $6,000. The copywriter and I together would bring in about $25,000, the photographer and I $20,000, and the copywriter and photographer $18,000. All three of us together could bring in $40,000 a month. How should we divide the $40,000 so nobody would rather leave?",
  },
];
