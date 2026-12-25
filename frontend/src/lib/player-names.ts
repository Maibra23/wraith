/** Players are often called "You" or "You (buyer)", which takes different grammar from a name. */
function isYou(name: string): boolean {
  return /^you(\s*\(.*\))?$/i.test(name.trim());
}

/** "Your" for "You" ("your" inside a sentence), otherwise "Sam's". */
export function possessive(name: string, startOfSentence = true): string {
  if (!isYou(name)) return `${name}'s`;
  return startOfSentence ? "Your" : "your";
}

/** A present-tense verb that agrees with the player: "You choose", "Sam chooses". */
export function verbFor(name: string, verb: string): string {
  return isYou(name) ? verb : `${verb}s`;
}
