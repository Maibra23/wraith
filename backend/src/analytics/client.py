"""
Supabase Analytics Client for Wraith backend.

Provides async interface to Supabase for analytics data storage.
"""

import os
import logging
from functools import lru_cache
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# Check if supabase is available
try:
    from supabase import create_client, Client
    SUPABASE_AVAILABLE = True
except ImportError:
    SUPABASE_AVAILABLE = False
    logger.warning("supabase-py not installed. Analytics will be disabled.")


class SupabaseAnalyticsClient:
    """
    Client for interacting with Supabase analytics tables.

    Uses service role key for backend operations (bypasses RLS).
    """

    def __init__(self, url: str, service_key: str):
        """
        Initialize the Supabase client.

        Args:
            url: Supabase project URL
            service_key: Service role key (not anon key)
        """
        self._enabled = SUPABASE_AVAILABLE and bool(url) and bool(service_key)
        self._client: Optional[Client] = None
        self._init_error: Optional[str] = None

        if self._enabled:
            try:
                self._client = create_client(url, service_key)
                logger.info("Supabase analytics client initialized")
            except Exception as e:
                self._init_error = str(e)
                logger.error(f"Failed to initialize Supabase client: {e}")
                self._enabled = False

    @property
    def enabled(self) -> bool:
        """Check if analytics is enabled and client is available."""
        return self._enabled and self._client is not None

    async def upsert_user(self, user_id: str, consent_state: str = "unknown") -> bool:
        """Create or update a user record."""
        if not self.enabled:
            return False

        try:
            self._client.rpc(
                "analytics.upsert_user",
                {"p_user_id": user_id, "p_consent_state": consent_state}
            ).execute()
            return True
        except Exception as e:
            logger.error(f"Failed to upsert user: {e}")
            return False

    async def upsert_client_session(
        self,
        client_session_id: str,
        user_id: str,
        entry_path: Optional[str] = None,
        referrer: Optional[str] = None,
        device_family: Optional[str] = None,
        os_family: Optional[str] = None,
        browser_family: Optional[str] = None,
        country_code: Optional[str] = None,
    ) -> bool:
        """Create or update a client session record."""
        if not self.enabled:
            return False

        try:
            self._client.rpc(
                "analytics.upsert_client_session",
                {
                    "p_client_session_id": client_session_id,
                    "p_user_id": user_id,
                    "p_entry_path": entry_path,
                    "p_referrer": referrer,
                    "p_device_family": device_family,
                    "p_os_family": os_family,
                    "p_browser_family": browser_family,
                    "p_country_code": country_code,
                }
            ).execute()
            return True
        except Exception as e:
            logger.error(f"Failed to upsert client session: {e}")
            return False

    async def create_analysis_session(
        self,
        analysis_id: str,
        client_session_id: str,
        user_id: str,
    ) -> bool:
        """Create or update an analysis session record."""
        if not self.enabled:
            return False

        try:
            self._client.rpc(
                "analytics.create_analysis_session",
                {
                    "p_analysis_id": analysis_id,
                    "p_client_session_id": client_session_id,
                    "p_user_id": user_id,
                }
            ).execute()
            return True
        except Exception as e:
            logger.error(f"Failed to create analysis session: {e}")
            return False

    async def record_execution(self, execution_data: Dict[str, Any]) -> bool:
        """Record an analysis execution."""
        if not self.enabled:
            return False

        try:
            # Prefix all parameters with p_ for the stored procedure
            params = {f"p_{k}": v for k, v in execution_data.items()}
            self._client.rpc("analytics.record_execution", params).execute()
            return True
        except Exception as e:
            logger.error(f"Failed to record execution: {e}")
            return False

    async def record_error(self, error_data: Dict[str, Any]) -> bool:
        """Record an error event in diagnostics schema."""
        if not self.enabled:
            return False

        try:
            self._client.table("diagnostics.error_events").insert(error_data).execute()
            return True
        except Exception as e:
            logger.error(f"Failed to record error: {e}")
            return False

    async def record_refinement(self, refinement_data: Dict[str, Any]) -> bool:
        """Record a refinement event."""
        if not self.enabled:
            return False

        try:
            self._client.table("analytics.refinements").insert(refinement_data).execute()
            return True
        except Exception as e:
            logger.error(f"Failed to record refinement: {e}")
            return False

    async def batch_insert_events(self, events: List[Dict[str, Any]]) -> int:
        """Batch insert events."""
        if not self.enabled:
            return 0

        try:
            result = self._client.rpc(
                "analytics.batch_insert_events",
                {"p_events": events}
            ).execute()
            return result.data if result.data else 0
        except Exception as e:
            logger.error(f"Failed to batch insert events: {e}")
            return 0


# Singleton instance
_analytics_client: Optional[SupabaseAnalyticsClient] = None


def get_analytics_client() -> SupabaseAnalyticsClient:
    """Get or create the singleton analytics client."""
    global _analytics_client

    if _analytics_client is None:
        url = os.environ.get("SUPABASE_URL", "")
        service_key = os.environ.get("SUPABASE_SERVICE_KEY", "")
        _analytics_client = SupabaseAnalyticsClient(url, service_key)

    return _analytics_client
