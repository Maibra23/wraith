// =============================================================================
// Abuse guards for the public ingest endpoint
// =============================================================================
// The ingest function is called from visitors' browsers with the public anon key,
// so anyone can call it. These guards keep a flood from filling the database:
// a body size cap, an origin allowlist and a per-visitor request limit.
//
// Plain functions with no Deno APIs, so they can be tested with Node
// (node --test supabase/functions/_shared/guard.test.ts).
// =============================================================================

// A full batch is 100 events of at most a few hundred bytes each.
export const MAX_BODY_BYTES = 64 * 1024;

// Longest string kept from the session_info block.
export const MAX_SESSION_FIELD_CHARS = 256;

export function parseAllowedOrigins(raw: string | undefined): string[] {
  return (raw ?? '')
    .split(',')
    .map((o) => o.trim().replace(/\/+$/, ''))
    .filter((o) => o.length > 0);
}

/**
 * Whether a request's Origin may use the endpoint.
 *
 * The browser always sends Origin on a cross-site POST, so the allowlist stops
 * other websites from making their visitors' browsers send events. A script can
 * still forge the header, which is why the rate limit exists as well. With no
 * allowlist configured every origin is accepted, as before.
 */
export function originAllowed(origin: string | null, allowed: string[]): boolean {
  if (allowed.length === 0) return true;
  if (!origin) return true;
  return allowed.includes(origin);
}

/** The visitor's address as the edge network reports it. */
export function clientIp(headers: Headers): string {
  const direct = headers.get('cf-connecting-ip') ?? headers.get('x-real-ip');
  if (direct) return direct.trim();
  const forwarded = headers.get('x-forwarded-for');
  if (forwarded) return forwarded.split(',')[0].trim();
  return 'unknown';
}

/**
 * Fixed-window request counter per key.
 *
 * Lives in the function instance's memory, so each warm instance counts on its
 * own and the count resets on a cold start. That stops one client hammering the
 * endpoint, not a distributed flood; the batch and body caps bound what each
 * accepted request can write.
 */
export class WindowLimiter {
  private readonly limit: number;
  private readonly windowMs: number;
  private readonly maxKeys: number;
  private readonly hits = new Map<string, { start: number; count: number }>();

  constructor(limit: number, windowMs: number, maxKeys = 10_000) {
    this.limit = limit;
    this.windowMs = windowMs;
    this.maxKeys = maxKeys;
  }

  allow(key: string, now: number = Date.now()): boolean {
    const entry = this.hits.get(key);
    if (!entry || now - entry.start >= this.windowMs) {
      if (!entry && this.hits.size >= this.maxKeys) this.prune(now);
      this.hits.set(key, { start: now, count: 1 });
      return true;
    }
    entry.count += 1;
    return entry.count <= this.limit;
  }

  private prune(now: number): void {
    for (const [key, entry] of this.hits) {
      if (now - entry.start >= this.windowMs) this.hits.delete(key);
    }
    // Still full: every key is active. Drop the oldest rather than grow without bound.
    if (this.hits.size >= this.maxKeys) {
      const oldest = this.hits.keys().next().value;
      if (oldest !== undefined) this.hits.delete(oldest);
    }
  }
}

/** Keep only short strings from the client's session_info block. */
export function cleanSessionInfo(info: unknown): Record<string, string | undefined> {
  const fields = ['entry_path', 'referrer', 'device_family', 'os_family', 'browser_family'];
  const source = info && typeof info === 'object' ? (info as Record<string, unknown>) : {};
  const clean: Record<string, string | undefined> = {};
  for (const field of fields) {
    const value = source[field];
    clean[field] = typeof value === 'string' ? value.slice(0, MAX_SESSION_FIELD_CHARS) : undefined;
  }
  return clean;
}
