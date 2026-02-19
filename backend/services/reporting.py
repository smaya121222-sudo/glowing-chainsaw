"""
Reporting & Alerts service.

Weekly report: spend, clicks, CTR, CPC, calls, CPA, best/worst campaigns.
Alerts: spend spike, calls drop, disapproved ads.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

from sqlmodel import Session, select

from backend.config import get_settings
from backend.database import engine
from backend.models.snapshot import DailySnapshot
from backend.models.ad import Ad
from backend.models.campaign import Campaign
from backend.services.google_ads import get_ads_service, GoogleAdsClientError
from backend.utils.gaql import campaign_performance_query

logger = logging.getLogger(__name__)


@dataclass
class WeeklyReport:
    customer_id: str
    date_range: str
    total_spend_usd: float
    total_clicks: int
    total_impressions: int
    avg_ctr_pct: float
    avg_cpc_usd: float
    total_calls: float
    cpa_usd: float
    conversion_rate_pct: float
    best_campaign: str
    worst_campaign: str
    campaign_breakdown: list[dict]
    alerts: list[str]
    next_steps: list[str]

    def to_dict(self) -> dict:
        return {
            "customer_id": self.customer_id,
            "date_range": self.date_range,
            "total_spend_usd": round(self.total_spend_usd, 2),
            "total_clicks": self.total_clicks,
            "total_impressions": self.total_impressions,
            "avg_ctr_pct": round(self.avg_ctr_pct, 2),
            "avg_cpc_usd": round(self.avg_cpc_usd, 2),
            "total_calls": self.total_calls,
            "cpa_usd": round(self.cpa_usd, 2),
            "conversion_rate_pct": round(self.conversion_rate_pct, 2),
            "best_campaign": self.best_campaign,
            "worst_campaign": self.worst_campaign,
            "campaign_breakdown": self.campaign_breakdown,
            "alerts": self.alerts,
            "next_steps": self.next_steps,
        }


class ReportingService:
    """Generate weekly reports and check for alerts."""

    def __init__(self, customer_id: str | None = None, settings=None):
        self.settings = settings or get_settings()
        self.customer_id = customer_id or self.settings.google_ads_customer_id

    def generate_weekly_report(self, date_range: str = "LAST_7_DAYS") -> WeeklyReport:
        """Generate a full weekly performance report."""
        # Try to get live data first
        campaign_data = self._fetch_campaign_performance(date_range)
        alerts = self._check_alerts(campaign_data)
        return self._build_report(campaign_data, date_range, alerts)

    def _fetch_campaign_performance(self, date_range: str) -> list[dict]:
        """Fetch campaign performance metrics."""
        ads_service = get_ads_service(customer_id=self.customer_id, settings=self.settings)
        try:
            rows = list(ads_service.search_stream(campaign_performance_query(date_range)))
            data = []
            for row in rows:
                c = row.campaign
                m = row.metrics
                data.append({
                    "campaign_id": str(c.id),
                    "campaign_name": c.name,
                    "status": c.status.name if hasattr(c.status, "name") else str(c.status),
                    "cost_micros": m.cost_micros,
                    "clicks": m.clicks,
                    "impressions": m.impressions,
                    "ctr": m.ctr,
                    "avg_cpc": m.average_cpc,
                    "conversions": m.conversions,
                    "phone_calls": m.phone_calls,
                    "cost_per_conversion": m.cost_per_conversion,
                })
            return data
        except (GoogleAdsClientError, Exception) as e:
            logger.warning("Live data fetch failed: %s — using cached snapshots.", e)
            return self._load_from_snapshots()

    def _load_from_snapshots(self) -> list[dict]:
        """Fallback to last 7 days of cached snapshots."""
        end = date.today()
        start = end - timedelta(days=7)
        with Session(engine) as session:
            snaps = session.exec(
                select(DailySnapshot).where(
                    DailySnapshot.customer_id == self.customer_id,
                    DailySnapshot.entity_type == "campaign",
                    DailySnapshot.snapshot_date >= start.isoformat(),
                )
            ).all()

        # Aggregate by campaign
        by_campaign: dict[str, dict] = {}
        for snap in snaps:
            eid = snap.entity_id
            if eid not in by_campaign:
                data = json.loads(snap.data_json)
                by_campaign[eid] = {
                    "campaign_id": eid,
                    "campaign_name": data.get("name", eid),
                    "status": data.get("status", ""),
                    "cost_micros": 0,
                    "clicks": 0,
                    "impressions": 0,
                    "conversions": 0,
                    "phone_calls": 0,
                    "days": 0,
                }
            metrics = json.loads(snap.metrics_json)
            by_campaign[eid]["cost_micros"] += metrics.get("cost_micros", 0)
            by_campaign[eid]["clicks"] += metrics.get("clicks", 0)
            by_campaign[eid]["impressions"] += metrics.get("impressions", 0)
            by_campaign[eid]["conversions"] += metrics.get("conversions", 0)
            by_campaign[eid]["phone_calls"] += metrics.get("phone_calls", 0)
            by_campaign[eid]["days"] += 1

        return list(by_campaign.values())

    def _build_report(
        self, campaign_data: list[dict], date_range: str, alerts: list[str]
    ) -> WeeklyReport:
        total_spend = sum(c.get("cost_micros", 0) for c in campaign_data) / 1_000_000
        total_clicks = sum(c.get("clicks", 0) for c in campaign_data)
        total_impressions = sum(c.get("impressions", 0) for c in campaign_data)
        total_calls = sum(c.get("phone_calls", c.get("conversions", 0)) for c in campaign_data)
        avg_ctr = (total_clicks / total_impressions * 100) if total_impressions else 0
        avg_cpc = (total_spend / total_clicks) if total_clicks else 0
        cpa = (total_spend / total_calls) if total_calls else 0
        conversion_rate = (total_calls / total_clicks * 100) if total_clicks else 0

        # Best / worst by CPA (lower is better)
        ranked = sorted(
            [c for c in campaign_data if c.get("clicks", 0) > 0],
            key=lambda x: x.get("cost_per_conversion", x.get("cost_micros", 0) / max(x.get("phone_calls", x.get("conversions", 1)), 1)),
        )
        best = ranked[0]["campaign_name"] if ranked else "—"
        worst = ranked[-1]["campaign_name"] if len(ranked) > 1 else "—"

        # Campaign breakdown
        breakdown = []
        for c in campaign_data:
            spend = c.get("cost_micros", 0) / 1_000_000
            clicks = c.get("clicks", 0)
            calls = c.get("phone_calls", c.get("conversions", 0))
            breakdown.append({
                "campaign": c.get("campaign_name", ""),
                "spend_usd": round(spend, 2),
                "clicks": clicks,
                "calls": calls,
                "cpa_usd": round(spend / calls, 2) if calls else None,
                "ctr_pct": round(c.get("ctr", 0) * 100, 2),
            })

        # Next steps
        next_steps = self._generate_next_steps(
            total_calls=total_calls,
            avg_cpc=avg_cpc,
            total_spend=total_spend,
            alerts=alerts,
        )

        return WeeklyReport(
            customer_id=self.customer_id,
            date_range=date_range,
            total_spend_usd=total_spend,
            total_clicks=total_clicks,
            total_impressions=total_impressions,
            avg_ctr_pct=avg_ctr,
            avg_cpc_usd=avg_cpc,
            total_calls=total_calls,
            cpa_usd=cpa,
            conversion_rate_pct=conversion_rate,
            best_campaign=best,
            worst_campaign=worst,
            campaign_breakdown=breakdown,
            alerts=alerts,
            next_steps=next_steps,
        )

    def _check_alerts(self, current_data: list[dict]) -> list[str]:
        """Check for spend spikes, call drops, and disapproved ads."""
        alerts: list[str] = []
        spend_threshold = self.settings.spend_spike_threshold_pct
        calls_threshold = self.settings.calls_drop_threshold_pct

        current_spend = sum(c.get("cost_micros", 0) for c in current_data) / 1_000_000
        current_calls = sum(c.get("phone_calls", c.get("conversions", 0)) for c in current_data)

        # Spend spike: compare to previous 7-day avg from snapshots
        prev_spend = self._get_previous_period_spend(days=7)
        if prev_spend > 0:
            spike_pct = (current_spend - prev_spend) / prev_spend * 100
            if spike_pct > spend_threshold:
                alerts.append(
                    f"🔴 SPEND SPIKE: Current spend ${current_spend:.2f} is "
                    f"{spike_pct:.0f}% above 7-day average (${prev_spend:.2f})."
                )

        # Calls drop
        prev_calls = self._get_previous_period_calls(days=7)
        if prev_calls > 0:
            drop_pct = (prev_calls - current_calls) / prev_calls * 100
            if drop_pct > calls_threshold:
                alerts.append(
                    f"🔴 CALLS DROP: Calls ({current_calls:.0f}) are "
                    f"{drop_pct:.0f}% below 7-day baseline ({prev_calls:.0f})."
                )

        # Disapproved ads
        with Session(engine) as session:
            disapproved = session.exec(
                select(Ad).where(
                    Ad.customer_id == self.customer_id,
                    Ad.policy_summary.contains("DISAPPROVED"),  # type: ignore
                )
            ).all()
            if disapproved:
                alerts.append(
                    f"⚠️ {len(disapproved)} disapproved ad(s) found. "
                    "Review in Google Ads → Ads & Assets."
                )

        return alerts

    def _get_previous_period_spend(self, days: int = 7) -> float:
        end = date.today() - timedelta(days=days)
        start = end - timedelta(days=days)
        with Session(engine) as session:
            snaps = session.exec(
                select(DailySnapshot).where(
                    DailySnapshot.customer_id == self.customer_id,
                    DailySnapshot.entity_type == "campaign",
                    DailySnapshot.snapshot_date >= start.isoformat(),
                    DailySnapshot.snapshot_date < end.isoformat(),
                )
            ).all()
        total = sum(json.loads(s.metrics_json).get("cost_micros", 0) for s in snaps)
        return total / 1_000_000

    def _get_previous_period_calls(self, days: int = 7) -> float:
        end = date.today() - timedelta(days=days)
        start = end - timedelta(days=days)
        with Session(engine) as session:
            snaps = session.exec(
                select(DailySnapshot).where(
                    DailySnapshot.customer_id == self.customer_id,
                    DailySnapshot.entity_type == "campaign",
                    DailySnapshot.snapshot_date >= start.isoformat(),
                    DailySnapshot.snapshot_date < end.isoformat(),
                )
            ).all()
        return sum(json.loads(s.metrics_json).get("phone_calls", 0) for s in snaps)

    def _generate_next_steps(
        self,
        total_calls: float,
        avg_cpc: float,
        total_spend: float,
        alerts: list[str],
    ) -> list[str]:
        steps = []
        if alerts:
            steps.append("Address alerts above immediately.")
        if total_calls < 5:
            steps.append(
                "Calls are low — check call asset, conversion tracking, and ad schedule. "
                "Run audit for specific findings."
            )
        if avg_cpc > 10:
            steps.append(
                f"CPC is ${avg_cpc:.2f} — consider adding negatives to reduce irrelevant clicks."
            )
        if total_calls >= 30:
            steps.append(
                "You have enough call data (30+) to switch from Max Clicks to Max Conversions bidding."
            )
        if not steps:
            steps.append("Performance looks stable. Review audit for optimization opportunities.")
        return steps
