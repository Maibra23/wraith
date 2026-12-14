// =============================================================================
// Shared CORS Headers for Supabase Edge Functions
// =============================================================================
// With ALLOWED_ORIGINS set, only those origins are echoed back, so other websites
// cannot read responses or make their visitors' browsers send events. Without it,
// every origin is allowed, as before.
// =============================================================================

import { originAllowed, parseAllowedOrigins } from './guard.ts';

export const allowedOrigins = parseAllowedOrigins(Deno.env.get('ALLOWED_ORIGINS'));

if (allowedOrigins.length === 0) {
  console.warn('ALLOWED_ORIGINS is not set: ingest accepts events from any website');
}

export function corsHeadersFor(req: Request): Record<string, string> {
  const origin = req.headers.get('origin');
  const allowOrigin =
    allowedOrigins.length === 0 ? '*' : origin && originAllowed(origin, allowedOrigins) ? origin : 'null';
  return {
    'Access-Control-Allow-Origin': allowOrigin,
    'Access-Control-Allow-Headers':
      'authorization, x-client-info, apikey, content-type, x-user-id, x-client-session-id, x-request-id',
    'Access-Control-Allow-Methods': 'POST, OPTIONS',
    Vary: 'Origin',
  };
}

export function handleCors(req: Request): Response | null {
  if (req.method === 'OPTIONS') {
    return new Response('ok', { headers: corsHeadersFor(req) });
  }
  return null;
}
