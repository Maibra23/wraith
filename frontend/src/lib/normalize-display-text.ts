/**
 * Normalize text for display and export: reduce dashes and symbols unless necessary.
 * Keeps hyphens inside words (e.g. "well-known"). Replaces em/en dashes and "&" with plain text.
 */
export function normalizeDisplayText(text: string | null | undefined): string {
  if (text == null || typeof text !== "string") return "";
  let s = text;
  // Remove ">" used as callout/quote prefix (e.g. "> In short")
  s = s.replace(/^>\s*/gm, "");
  s = s.replace(/\s*>\s*/g, " ");
  s = s.replace(/\u2014/g, " , ");
  s = s.replace(/\u2013/g, " , ");
  s = s.replace(/\s[-−\u2010\u2011\u2212]\s/g, " , ");
  s = s.replace(/\s--\s/g, " , ");
  s = s.replace(/\s+&\s+/g, " and ");
  s = s.replace(/\s*\u00B7\s*/g, ". ");
  s = s.replace(/^[\s]*[\u2022\u2023\u25E6\u2043\u2219]\s*/gm, "* ");
  s = s.replace(/^[\s]*[\u2014\u2013]\s+/gm, "* ");
  s = s.replace(/^[\s]*-\s+/gm, "* ");
  s = s.replace(/\s{2,}/g, " ").trim();
  return s;
}
