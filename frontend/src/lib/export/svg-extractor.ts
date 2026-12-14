/**
 * SVG extraction for PDF export: extract SVG from DOM, inline styles, sanitize for jsPDF.
 *
 * Supports all visualization types:
 * - game_tree: Custom SVG game tree
 * - bar: Recharts bar chart
 * - pareto_frontier: Recharts scatter/line for Pareto frontier
 * - timeline: Recharts line chart for strategy timeline
 * - strategy_simplex: Recharts bar chart for mixed strategies
 * - shapley_breakdown: Recharts bar chart for Shapley values
 * - bid_strategy: Recharts line chart for bid strategies
 *
 * Note: matrix type is HTML table, not SVG - handled by html2canvas fallback.
 */

/** Visualization types that use SVG and can be extracted */
export const SVG_VIZ_TYPES = [
  "game_tree",
  "bar",
  "pareto_frontier",
  "timeline",
  "strategy_simplex",
  "shapley_breakdown",
  "bid_strategy",
] as const;

export type SvgVizType = typeof SVG_VIZ_TYPES[number];

/** Check if a visualization type uses SVG */
export function isSvgVizType(type: string): type is SvgVizType {
  return SVG_VIZ_TYPES.includes(type as SvgVizType);
}

function getComputedStyleMap(el: Element): Map<string, string> {
  const map = new Map<string, string>();
  if (typeof window === "undefined" || !window.getComputedStyle) return map;
  const cs = window.getComputedStyle(el);
  const svgRelevant = [
    "fill",
    "stroke",
    "stroke-width",
    "stroke-dasharray",
    "stroke-linecap",
    "stroke-linejoin",
    "font-size",
    "font-family",
    "font-weight",
    "opacity",
    "color",
    "text-anchor",
    "dominant-baseline",
  ];
  for (const prop of svgRelevant) {
    const v = cs.getPropertyValue(prop);
    if (v) map.set(prop, v);
  }
  return map;
}

function inlineStylesOnClone(svg: SVGElement): void {
  const walk = (el: Element) => {
    if (el instanceof SVGElement) {
      const style = getComputedStyleMap(el);
      if (style.size > 0) {
        const str = Array.from(style.entries())
          .map(([k, v]) => `${k}: ${v}`)
          .join("; ");
        el.setAttribute("style", str);
      }
    }
    for (let i = 0; i < el.children.length; i++) {
      walk(el.children[i]);
    }
  };
  walk(svg);
}

function sanitizeSvg(svg: SVGElement): void {
  svg.removeAttribute("class");
  const scripts = svg.querySelectorAll("script, style[type='text/css']");
  scripts.forEach((s) => s.remove());
  svg.querySelectorAll("[style*='cursor']").forEach((el) => {
    el.removeAttribute("style");
  });
}

/**
 * Find first <svg> in container, clone, inline computed styles, sanitize, serialize.
 * Returns SVG string or null if none found.
 */
/**
 * Index of the chart's own SVG in a container: the largest one on screen. A chart
 * container also holds icons and legend swatches, which are SVGs too and often come first.
 * With nothing laid out, it falls back to the first SVG.
 */
export function findChartSvgIndex(container: Element): number {
  const svgs = Array.from(container.querySelectorAll("svg"));
  let best = -1;
  let bestArea = 0;
  svgs.forEach((svg, i) => {
    const rect = svg.getBoundingClientRect();
    const area = rect.width * rect.height;
    if (area > bestArea) {
      bestArea = area;
      best = i;
    }
  });
  return best >= 0 ? best : svgs.length > 0 ? 0 : -1;
}

export function getSvgFromElement(container: HTMLElement): string | null {
  const svg = container.querySelectorAll("svg")[findChartSvgIndex(container)];
  if (!svg) return null;

  const clone = svg.cloneNode(true) as SVGElement;
  inlineStylesOnClone(clone);
  sanitizeSvg(clone);

  try {
    return new XMLSerializer().serializeToString(clone);
  } catch {
    return null;
  }
}

/**
 * Find GameTree visualization container (data-viz-type="game_tree" or svg with game tree aria-label) and extract SVG.
 */
export function extractGameTreeSvg(root: HTMLElement): string | null {
  const container =
    root.querySelector('[data-viz-type="game_tree"]') ||
    root.querySelector('svg[aria-label*="Game tree" i]')?.closest("[data-export-viz]") ||
    root.querySelector('svg[role="img"][aria-label*="tree" i]')?.parentElement;
  if (!container || !(container instanceof HTMLElement)) return null;
  return getSvgFromElement(container);
}

/**
 * Find all Recharts SVG containers and extract each SVG string.
 */
export function extractRechartsSvg(root: HTMLElement): string[] {
  const results: string[] = [];
  const containers = root.querySelectorAll(
    '[data-viz-type="bar"], .recharts-wrapper, [class*="recharts"]'
  );
  for (const container of containers) {
    const el = container instanceof HTMLElement ? container : container.parentElement;
    if (!el) continue;
    const svg = el.querySelector("svg");
    if (!svg) continue;
    const parent = svg.closest("[data-export-viz]") || el;
    const str = getSvgFromElement(parent as HTMLElement);
    if (str) results.push(str);
  }
  return results;
}

/**
 * For a given viz container (element with data-export-viz), try to extract SVG.
 * Supports all SVG-based visualization types.
 */
export function extractSvgFromVizContainer(container: HTMLElement): string | null {
  const type = container.getAttribute("data-viz-type");
  if (type && isSvgVizType(type)) {
    return getSvgFromElement(container);
  }
  return null;
}

/**
 * Extract all SVGs from visualization containers in the root element.
 * Returns a map of container element to SVG string.
 */
export function extractAllVizSvgs(root: HTMLElement): Map<HTMLElement, string> {
  const results = new Map<HTMLElement, string>();
  const containers = root.querySelectorAll("[data-export-viz]");

  for (const container of containers) {
    if (!(container instanceof HTMLElement)) continue;
    const type = container.getAttribute("data-viz-type");
    if (type && isSvgVizType(type)) {
      const svg = getSvgFromElement(container);
      if (svg) {
        results.set(container, svg);
      }
    }
  }

  return results;
}

/**
 * Get SVG dimensions from the serialized SVG string.
 * Returns { width, height } or null if not determinable.
 */
export function getSvgDimensions(svgString: string): { width: number; height: number } | null {
  const parser = new DOMParser();
  const doc = parser.parseFromString(svgString, "image/svg+xml");
  const svg = doc.querySelector("svg");
  if (!svg) return null;

  // Try viewBox first
  const viewBox = svg.getAttribute("viewBox");
  if (viewBox) {
    const parts = viewBox.split(/\s+|,/).map(Number);
    if (parts.length === 4 && !parts.some(isNaN)) {
      return { width: parts[2], height: parts[3] };
    }
  }

  // Fall back to width/height attributes
  const width = parseFloat(svg.getAttribute("width") || "0");
  const height = parseFloat(svg.getAttribute("height") || "0");
  if (width > 0 && height > 0) {
    return { width, height };
  }

  return null;
}
