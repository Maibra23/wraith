/**
 * Normalize text for display and export: reduce dashes and symbols unless necessary.
 * Keeps hyphens inside words (e.g. "well-known"). Replaces em/en dashes and "&" with plain text.
 */
export function normalizeDisplayText(text: string | null | undefined): string {
  if (text == null || typeof text !== "string") return "";
  let s = text;
  // Remove ">" used as callout/quote prefix (e.g. "> In short"); elsewhere it means "greater than"
  s = s.replace(/^>\s*/gm, "");
  // Bullets first: a dash that starts a line is a list marker, not a pause
  s = s.replace(/^[\s]*[\u2022\u2023\u25E6\u2043\u2219]\s*/gm, "* ");
  s = s.replace(/^[\s]*[\u2014\u2013]\s+/gm, "* ");
  s = s.replace(/^[\s]*-\s+/gm, "* ");
  // A dash between numbers is a range: "3 to 5" is written "3-5"
  s = s.replace(/(\d)\s*[\u2013\u2014]\s*(\d)/g, "$1-$2");
  // Any other dash is a pause and becomes a comma, attached to the word before it
  s = s.replace(/\s*[\u2014\u2013]\s*/g, ", ");
  s = s.replace(/\s[-\u2212\u2010\u2011]\s/g, ", ");
  s = s.replace(/\s--\s/g, ", ");
  s = s.replace(/\s+&\s+/g, " and ");
  s = s.replace(/\s*\u00B7\s*/g, ". ");
  // Tidy a comma left next to other punctuation ("word, ." or "word, , next")
  s = s.replace(/,\s*([,.;:!?])/g, "$1");
  s = s.replace(/\s{2,}/g, " ").trim();
  return s;
}
