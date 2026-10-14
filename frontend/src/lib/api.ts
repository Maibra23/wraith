import { API_URL } from "@/lib/constants";
import type { AnalysisResult } from "@/types/analysis";
import { SCENARIO_EXAMPLES } from "@/lib/scenario-examples";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public retryable: boolean = false,
    public code?: string
  ) {
    super(message);
    this.name = "ApiError";
  }
}

const DEFAULT_MESSAGES: Record<number, string> = {
  400: "Please check your scenario.",
  404: "Analysis expired. Start again.",
  429: "Too many requests. Wait a moment.",
  500: "Something went wrong. Trying again...",
  503: "AI service unavailable.",
};

const TIMEOUTS = {
  analyze: 600_000,  // 600s — full pipeline: parse + classify + solve + explain (multiple LLM calls)
  get: 30_000,       // 30s  — simple session lookup
  refine: 600_000,   // 600s — re-solves + re-explains via LLM
} as const;

async function parseErrorResponse(res: Response): Promise<{ message: string; code?: string }> {
  try {
    const body = await res.json();
    const message =
      body?.error?.message ??
      (typeof body?.detail === "string" ? body.detail : body?.detail ? JSON.stringify(body.detail) : null);
    const code = body?.error?.code;
    return {
      message: message ?? ((DEFAULT_MESSAGES[res.status] ?? res.statusText) || "Request failed."),
      code,
    };
  } catch {
    // ignore
  }
  return { message: (DEFAULT_MESSAGES[res.status] ?? res.statusText) || "Request failed." };
}

function isRetryable(status: number): boolean {
  return status >= 500 && status < 600;
}

function fetchWithTimeout(
  url: string,
  options: RequestInit,
  timeoutMs: number
): Promise<Response> {
  const controller = new AbortController();
  const id = setTimeout(() => controller.abort(), timeoutMs);
  return fetch(url, { ...options, signal: controller.signal }).finally(() =>
    clearTimeout(id)
  );
}

async function fetchWithRetry(
  url: string,
  options: RequestInit,
  retries = 1,
  timeoutMs: number = TIMEOUTS.get
): Promise<Response> {
  let lastRes: Response | null = null;
  for (let attempt = 0; attempt <= retries; attempt++) {
    try {
      const res = await fetchWithTimeout(url, options, timeoutMs);
      lastRes = res;
      if (res.ok) return res;
      if (attempt >= retries) return res;
      if (!isRetryable(res.status)) return res;
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") {
        throw new ApiError(0, "Request timed out. The server may be busy.", true);
      }
      if (attempt >= retries) throw err;
    }
  }
  return lastRes!;
}

async function handleResponse<T>(res: Response, parse: (res: Response) => Promise<T>): Promise<T> {
  if (res.ok) return parse(res);
  const { message, code } = await parseErrorResponse(res);
  throw new ApiError(res.status, message, isRetryable(res.status), code);
}

const normalize = (text: string) => text.trim().split(/\s+/).join(" ");
const EXAMPLE_TEXTS = new Set(SCENARIO_EXAMPLES.map((e) => normalize(e.scenario)));

/** True when the text is one of the site's examples, unedited (the backend can reuse its result). */
export function isUneditedExample(scenario: string): boolean {
  return EXAMPLE_TEXTS.has(normalize(scenario));
}

export async function analyzeScenario(scenario: string): Promise<AnalysisResult> {
  const trimmed = scenario.trim();
  const res = await fetchWithRetry(
    `${API_URL}/analyze/`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ scenario: trimmed, example: isUneditedExample(trimmed) }),
    },
    1,
    TIMEOUTS.analyze
  );
  return handleResponse(res, async (r) => {
    const data: AnalysisResult = await r.json();
    cacheAnalysis(data);
    return data;
  });
}

// ---------------------------------------------------------------------------
// Session-storage cache helpers
// ---------------------------------------------------------------------------

const CACHE_PREFIX = "wraith:analysis:";
const CACHE_MAX_ENTRIES = 10;

function cleanupOldCaches(keepKey: string): void {
  try {
    const keys: string[] = [];
    for (let i = 0; i < sessionStorage.length; i++) {
      const k = sessionStorage.key(i);
      if (k?.startsWith(CACHE_PREFIX)) keys.push(k);
    }
    if (keys.length >= CACHE_MAX_ENTRIES) {
      const other = keys.filter((k) => k !== keepKey);
      const toRemove = other.slice(0, other.length - (CACHE_MAX_ENTRIES - 1));
      toRemove.forEach((k) => sessionStorage.removeItem(k));
    }
  } catch {
    // non-critical
  }
}

export function cacheAnalysis(data: AnalysisResult): void {
  try {
    const key = CACHE_PREFIX + data.analysis_id;
    cleanupOldCaches(key);
    sessionStorage.setItem(key, JSON.stringify(data));
  } catch {
    // storage full or unavailable — non-critical
  }
}

export function getCachedAnalysis(sessionId: string): AnalysisResult | null {
  try {
    const raw = sessionStorage.getItem(CACHE_PREFIX + sessionId);
    if (raw) return JSON.parse(raw) as AnalysisResult;
  } catch {
    // parse error or unavailable
  }
  return null;
}

export function invalidateCache(sessionId: string): void {
  try {
    sessionStorage.removeItem(CACHE_PREFIX + sessionId);
  } catch {
    // non-critical
  }
}

export async function getAnalysis(sessionId: string): Promise<AnalysisResult> {
  try {
    const res = await fetchWithTimeout(`${API_URL}/analyze/${sessionId}`, {}, TIMEOUTS.get);
    return handleResponse(res, (r) => r.json());
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new ApiError(0, "Request timed out. The server may be busy.", true);
    }
    throw err;
  }
}

/** Correct numbers misread from the scenario; the backend re-solves without an AI call. */
export async function correctReading(
  sessionId: string,
  values: Record<string, number>
): Promise<AnalysisResult> {
  const res = await fetchWithRetry(
    `${API_URL}/analyze/${sessionId}/reading`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ values }),
    },
    0,
    TIMEOUTS.get
  );
  return handleResponse(res, (r) => r.json());
}

export async function refineAnalysis(
  sessionId: string,
  params: Record<string, number>
): Promise<AnalysisResult> {
  const res = await fetchWithRetry(
    `${API_URL}/analyze/${sessionId}/refine`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        analysis_id: sessionId,
        param_adjustments: params,
      }),
    },
    1,
    TIMEOUTS.refine
  );
  return handleResponse(res, (r) => r.json());
}
