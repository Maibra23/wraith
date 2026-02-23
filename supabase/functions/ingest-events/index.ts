// =============================================================================
// Wraith Analytics - Event Ingestion Edge Function
// =============================================================================
// Handles batched event ingestion from frontend with validation and enrichment
// =============================================================================

import { serve } from 'https://deno.land/std@0.177.0/http/server.ts';
import { createClient } from 'https://esm.sh/@supabase/supabase-js@2.38.4';
import { corsHeaders, handleCors } from '../_shared/cors.ts';
import { validateEventBatch, AnalyticsEvent } from '../_shared/validation.ts';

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
  // Handle CORS preflight
  const corsResponse = handleCors(req);
  if (corsResponse) return corsResponse;

  // Only accept POST
  if (req.method !== 'POST') {
    return new Response(JSON.stringify({ error: 'Method not allowed' }), {
      status: 405,
      headers: { ...corsHeaders, 'Content-Type': 'application/json' },
    });
  }

  try {
    // Parse request body
    const body: IngestRequest = await req.json();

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
      p_entry_path: body.session_info?.entry_path,
      p_referrer: body.session_info?.referrer,
      p_device_family: body.session_info?.device_family,
      p_os_family: body.session_info?.os_family,
      p_browser_family: body.session_info?.browser_family,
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
          errors: [insertError.message],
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
        errors: [(error as Error).message],
      } as IngestResponse),
      {
        status: 500,
        headers: { ...corsHeaders, 'Content-Type': 'application/json' },
      }
    );
  }
});
