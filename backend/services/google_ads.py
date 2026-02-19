"""Google Ads API client wrapper."""
from __future__ import annotations

import logging
from typing import Any, Generator, Optional

from backend.config import get_settings

logger = logging.getLogger(__name__)


class GoogleAdsClientError(Exception):
    """Raised when API client cannot be initialized or a request fails."""


def _build_config_dict(settings=None) -> dict:
    """Build the config dict for the google-ads library."""
    s = settings or get_settings()
    cfg: dict[str, Any] = {
        "developer_token": s.google_ads_developer_token,
        "client_id": s.google_ads_client_id,
        "client_secret": s.google_ads_client_secret,
        "refresh_token": s.google_ads_refresh_token,
        "use_proto_plus": True,
    }
    if s.google_ads_login_customer_id:
        cfg["login_customer_id"] = s.google_ads_login_customer_id.replace("-", "")
    return cfg


def get_google_ads_client(settings=None):
    """Return an initialized GoogleAdsClient or raise GoogleAdsClientError."""
    try:
        from google.ads.googleads.client import GoogleAdsClient  # type: ignore
        cfg = _build_config_dict(settings)
        return GoogleAdsClient.load_from_dict(cfg)
    except ImportError as e:
        raise GoogleAdsClientError(
            "google-ads library not installed. Run: pip install google-ads"
        ) from e
    except Exception as e:
        raise GoogleAdsClientError(f"Failed to initialize Google Ads client: {e}") from e


class GoogleAdsService:
    """High-level service for executing GAQL queries and mutations."""

    def __init__(self, customer_id: str | None = None, settings=None):
        self.settings = settings or get_settings()
        self.customer_id = (
            (customer_id or self.settings.google_ads_customer_id)
            .replace("-", "")
        )
        self._client = None

    @property
    def client(self):
        if self._client is None:
            self._client = get_google_ads_client(self.settings)
        return self._client

    def search(self, query: str, customer_id: str | None = None) -> list[Any]:
        """Execute a GAQL query and return all rows as a list."""
        cid = (customer_id or self.customer_id).replace("-", "")
        try:
            ga_service = self.client.get_service("GoogleAdsService")
            request = self.client.get_type("SearchGoogleAdsRequest")
            request.customer_id = cid
            request.query = query
            request.page_size = 1000

            rows: list[Any] = []
            for batch in ga_service.search(request=request):
                rows.append(batch)
            return rows
        except Exception as e:
            logger.error("GAQL query failed: %s | Query: %s", e, query[:200])
            raise GoogleAdsClientError(f"GAQL search failed: {e}") from e

    def search_stream(self, query: str, customer_id: str | None = None) -> Generator:
        """Stream GAQL results row by row."""
        cid = (customer_id or self.customer_id).replace("-", "")
        try:
            ga_service = self.client.get_service("GoogleAdsService")
            stream = ga_service.search_stream(customer_id=cid, query=query)
            for batch in stream:
                for row in batch.results:
                    yield row
        except Exception as e:
            logger.error("GAQL stream failed: %s | Query: %s", e, query[:200])
            raise GoogleAdsClientError(f"GAQL stream failed: {e}") from e

    def mutate(
        self,
        operations: list[Any],
        customer_id: str | None = None,
        partial_failure: bool = False,
    ) -> Any:
        """Execute mutate operations. NOT auto-called — only via apply confirmation."""
        cid = (customer_id or self.customer_id).replace("-", "")
        try:
            ga_service = self.client.get_service("GoogleAdsService")
            request = self.client.get_type("MutateGoogleAdsRequest")
            request.customer_id = cid
            request.mutate_operations.extend(operations)
            request.partial_failure = partial_failure
            response = ga_service.mutate(request=request)
            logger.info(
                "Mutate executed: %d operations for customer %s",
                len(operations),
                cid,
            )
            return response
        except Exception as e:
            logger.error("Mutate failed: %s", e)
            raise GoogleAdsClientError(f"Mutate failed: {e}") from e

    def get_accessible_customers(self) -> list[str]:
        """Return list of accessible customer IDs."""
        try:
            svc = self.client.get_service("CustomerService")
            response = svc.list_accessible_customers()
            return list(response.resource_names)
        except Exception as e:
            raise GoogleAdsClientError(f"Cannot list customers: {e}") from e


class MockGoogleAdsService:
    """
    Offline mock for testing and demos when no credentials exist.
    Returns realistic-looking data for Angels Truck Care.
    """

    def __init__(self, customer_id: str = "123-456-7890", settings=None):
        self.customer_id = customer_id.replace("-", "")
        self.settings = settings or get_settings()

    def search(self, query: str, customer_id: str | None = None) -> list:
        logger.info("[MOCK] GAQL query: %s", query[:100])
        return []

    def search_stream(self, query: str, customer_id: str | None = None):
        logger.info("[MOCK] GAQL stream: %s", query[:100])
        return iter([])

    def mutate(self, operations, customer_id=None, partial_failure=False):
        raise GoogleAdsClientError(
            "[MOCK] Mutate not available in offline mode. "
            "Connect real credentials to apply changes."
        )

    def get_accessible_customers(self) -> list[str]:
        return [f"customers/{self.customer_id}"]


def get_ads_service(customer_id: str | None = None, settings=None) -> GoogleAdsService | MockGoogleAdsService:
    """
    Return a real or mock service based on credential availability.
    Uses mock if credentials are missing so the bot can still run audits
    from cached/demo data.
    """
    s = settings or get_settings()
    if s.has_google_ads:
        return GoogleAdsService(customer_id=customer_id, settings=s)
    logger.warning("No Google Ads credentials found — running in offline/mock mode.")
    return MockGoogleAdsService(customer_id=customer_id or s.google_ads_customer_id, settings=s)
