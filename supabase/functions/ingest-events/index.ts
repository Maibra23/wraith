// =============================================================================
// Wraith Analytics - Event Ingestion Edge Function
// =============================================================================
// Handles batched event ingestion from frontend with validation and enrichment
// =============================================================================

import { serve } from 'https://deno.land/std@0.177.0/http/server.ts';
import { createClient } from 'https://esm.sh/@supabase/supabase-js@2.38.4';
import { allowedOrigins, corsHeadersFor, handleCors } from '../_shared/cors.ts';
import {
  cleanSessionInfo,
  clientIp,
  MAX_BODY_BYTES,
  originAllowed,
  WindowLimiter,
} from '../_shared/guard.ts';
import { validateEventBatch, validateUUID, AnalyticsEvent } from '../_shared/validation.ts';

// The frontend flushes a batch every few seconds; 30 a minute leaves room for that.
const limiter = new WindowLimiter(30, 60_000);

interface IngestRequest {
  events: AnalyticsEvent[];
  user_id: string;
  client_session_id: string;
  session_info?: {
    entry_path?: string;
    referrer?: string;
    device_family?: string;
    os_family?: string;
    browser_family?: string;
  };
}

interface IngestResponse {
  success: boolean;
  accepted: number;
  rejected: number;
  errors?: string[];
}

serve(async (req: Request) => {
  const corsHeaders = corsHeadersFor(req);
  const reject = (status: number, error: string) =>
    new Response(JSON.stringify({ error }), {
      status,
      headers: { ...corsHeaders, 'Content-Type': 'application/json' },
    });

  // Handle CORS preflight
  const corsResponse = handleCors(req);
  if (corsResponse) return corsResponse;

  if (!originAllowed(req.headers.get('origin'), allowedOrigins)) {
    return reject(403, 'Origin not allowed');
  }
  if (!limiter.allow(clientIp(req.headers))) {
    return reject(429, 'Too many requests');
  }

  // Only accept POST
  if (req.method !== 'POST') {
    return new Response(JSON.stringify({ error: 'Method not allowed' }), {
      status: 405,
      headers: { ...corsHeaders, 'Content-Type': 'application/json' },
    });
  }

  try {
    // Parse request body, refusing anything larger than a full batch could be
    const declared = Number(req.headers.get('content-length') ?? '0');
    if (declared > MAX_BODY_BYTES) {
      return reject(413, 'Request body too large');
    }
    const raw = await req.text();
    if (raw.length > MAX_BODY_BYTES) {
      return reject(413, 'Request body too large');
    }
    const body = JSON.parse(raw) as IngestRequest;
    if (!body || typeof body !== 'object') {
      return reject(400, 'Request body must be a JSON object');
    }

    // The ids go straight into the database calls below, so they are checked here and
    // not only inside each event.
    if (
      typeof body.user_id !== 'string' || !validateUUID(body.user_id) ||
      typeof body.client_session_id !== 'string' || !validateUUID(body.client_session_id)
    ) {
      return reject(400, 'user_id and client_session_id must be UUIDs');
    }
    const sessionInfo = cleanSessionInfo(body.session_info);

    if (!body.events || !Array.isArray(body.events)) {
      return new Response(
        JSON.stringify({ error: 'events array is required' }),
        {
          status: 400,
          headers: { ...corsHeaders, 'Content-Type': 'application/json' },
        }
      );
    }

    // Validate all events
    const validationResults = validateEventBatch(body.events);
    const validEvents: AnalyticsEvent[] = [];
    const errors: string[] = [];

    validationResults.forEach((result, index) => {
      if (result.valid && result.sanitized) {
        validEvents.push(result.sanitized);
      } else {
        errors.push(`Event ${index}: ${result.errors.join(', ')}`);
      }
    });

    // If no valid events, return error
    if (validEvents.length === 0) {
      return new Response(
        JSON.stringify({
          success: false,
          accepted: 0,
          rejected: body.events.length,
          errors,
        } as IngestResponse),
        {
          status: 400,
          headers: { ...corsHeaders, 'Content-Type': 'application/json' },
        }
      );
    }

    // Initialize Supabase client with service role
    const supabaseUrl = Deno.env.get('SUPABASE_URL')!;
    const supabaseServiceKey = Deno.env.get('SUPABASE_SERVICE_ROLE_KEY')!;
    const supabase = createClient(supabaseUrl, supabaseServiceKey);

    // Get country code from request (if available from edge network)
    const countryCode = req.headers.get('cf-ipcountry') ||
                        req.headers.get('x-vercel-ip-country') ||
                        null;

    // Ensure user exists
    const { error: userError } = await supabase.rpc('analytics.upsert_user', {
      p_user_id: body.user_id,
    });

    if (userError) {
      console.error('Error upserting user:', userError);
    }

    // Ensure client session exists
    const { error: sessionError } = await supabase.rpc('analytics.upsert_client_session', {
      p_client_session_id: body.client_session_id,
      p_user_id: body.user_id,
      p_entry_path: sessionInfo.entry_path,
      p_referrer: sessionInfo.referrer,
      p_device_family: sessionInfo.device_family,
      p_os_family: sessionInfo.os_family,
      p_browser_family: sessionInfo.browser_family,
      p_country_code: countryCode,
    });

    if (sessionError) {
      console.error('Error upserting session:', sessionError);
    }

    // Batch insert events
    const { data, error: insertError } = await supabase.rpc('analytics.batch_insert_events', {
      p_events: validEvents,
    });

    if (insertError) {
      console.error('Error inserting events:', insertError);
      return new Response(
        JSON.stringify({
          success: false,
          accepted: 0,
          rejected: body.events.length,
          errors: ['Could not store events'],
        } as IngestResponse),
        {
          status: 500,
          headers: { ...corsHeaders, 'Content-Type': 'application/json' },
        }
      );
    }

    // Return success response
    const response: IngestResponse = {
      success: true,
      accepted: validEvents.length,
      rejected: body.events.length - validEvents.length,
      errors: errors.length > 0 ? errors : undefined,
    };

    return new Response(JSON.stringify(response), {
      status: 200,
      headers: { ...corsHeaders, 'Content-Type': 'application/json' },
    });
  } catch (error) {
    console.error('Ingestion error:', error);
    return new Response(
      JSON.stringify({
        success: false,
        accepted: 0,
        rejected: 0,
        errors: [error instanceof SyntaxError ? 'Invalid JSON' : 'Ingestion failed'],
      } as IngestResponse),
      {
        status: 500,
        headers: { ...corsHeaders, 'Content-Type': 'application/json' },
      }
    );
  }
});
