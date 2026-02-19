"""Data ingestion — pull from Google Ads API and persist to SQLite."""
from __future__ import annotations

import json
import logging
from datetime import datetime, date
from typing import Any

from sqlmodel import Session, select

from backend.config import get_settings
from backend.database import engine
from backend.models.campaign import Campaign, AdGroup
from backend.models.keyword import Keyword, NegativeKeyword, SearchTerm
from backend.models.ad import Ad
from backend.models.asset import Asset
from backend.models.conversion import ConversionAction, ConversionMetric
from backend.models.snapshot import DailySnapshot
from backend.services.google_ads import get_ads_service, GoogleAdsClientError
from backend.utils.gaql import (
    campaign_query,
    ad_group_query,
    keyword_query,
    negative_keyword_query,
    rsa_query,
    call_asset_query,
    conversion_action_query,
    search_term_query,
    campaign_performance_query,
)

logger = logging.getLogger(__name__)


def _micros_to_dollars(micros: int) -> float:
    return micros / 1_000_000 if micros else 0.0


class IngestionService:
    """Pulls data from Google Ads and upserts into SQLite."""

    def __init__(self, customer_id: str | None = None, settings=None):
        self.settings = settings or get_settings()
        self.customer_id = customer_id or self.settings.google_ads_customer_id
        self.ads_service = get_ads_service(customer_id=self.customer_id, settings=self.settings)

    # ── Campaigns ────────────────────────────────────────────────────────────
    def ingest_campaigns(self) -> list[Campaign]:
        """Fetch campaigns and upsert into DB."""
        campaigns: list[Campaign] = []
        try:
            rows = list(self.ads_service.search_stream(campaign_query()))
        except GoogleAdsClientError as e:
            logger.warning("Campaign fetch failed: %s — using cached data.", e)
            return self._load_cached_campaigns()

        with Session(engine) as session:
            for row in rows:
                c = row.campaign
                b = row.campaign_budget
                existing = session.exec(
                    select(Campaign).where(
                        Campaign.customer_id == self.customer_id,
                        Campaign.campaign_id == str(c.id),
                    )
                ).first()
                obj = existing or Campaign(
                    customer_id=self.customer_id,
                    campaign_id=str(c.id),
                    name=c.name,
                )
                obj.name = c.name
                obj.status = c.status.name if hasattr(c.status, "name") else str(c.status)
                obj.bidding_strategy_type = (
                    c.bidding_strategy_type.name
                    if hasattr(c.bidding_strategy_type, "name")
                    else str(c.bidding_strategy_type)
                )
                obj.budget_micros = b.amount_micros if b else None
                obj.budget_id = str(b.id) if b else None
                obj.advertising_channel_type = (
                    c.advertising_channel_type.name
                    if hasattr(c.advertising_channel_type, "name")
                    else ""
                )
                obj.start_date = c.start_date or ""
                obj.end_date = c.end_date or ""
                obj.fetched_at = datetime.utcnow()
                session.add(obj)
                campaigns.append(obj)
            session.commit()

        logger.info("Ingested %d campaigns for customer %s.", len(campaigns), self.customer_id)
        return campaigns

    def _load_cached_campaigns(self) -> list[Campaign]:
        with Session(engine) as session:
            return list(session.exec(
                select(Campaign).where(Campaign.customer_id == self.customer_id)
            ).all())

    # ── Ad Groups ─────────────────────────────────────────────────────────────
    def ingest_ad_groups(self) -> list[AdGroup]:
        ad_groups: list[AdGroup] = []
        try:
            rows = list(self.ads_service.search_stream(ad_group_query()))
        except GoogleAdsClientError as e:
            logger.warning("AdGroup fetch failed: %s", e)
            return []

        with Session(engine) as session:
            for row in rows:
                ag = row.ad_group
                existing = session.exec(
                    select(AdGroup).where(
                        AdGroup.customer_id == self.customer_id,
                        AdGroup.ad_group_id == str(ag.id),
                    )
                ).first()
                obj = existing or AdGroup(
                    customer_id=self.customer_id,
                    campaign_id=str(row.campaign.id),
                    ad_group_id=str(ag.id),
                    name=ag.name,
                )
                obj.name = ag.name
                obj.status = ag.status.name if hasattr(ag.status, "name") else str(ag.status)
                obj.cpc_bid_micros = ag.cpc_bid_micros or None
                obj.type = ag.type_.name if hasattr(ag.type_, "name") else str(ag.type_)
                obj.fetched_at = datetime.utcnow()
                session.add(obj)
                ad_groups.append(obj)
            session.commit()

        logger.info("Ingested %d ad groups.", len(ad_groups))
        return ad_groups

    # ── Keywords ──────────────────────────────────────────────────────────────
    def ingest_keywords(self) -> list[Keyword]:
        keywords: list[Keyword] = []
        try:
            rows = list(self.ads_service.search_stream(keyword_query()))
        except GoogleAdsClientError as e:
            logger.warning("Keyword fetch failed: %s", e)
            return []

        with Session(engine) as session:
            for row in rows:
                kw = row.ad_group_criterion
                existing = session.exec(
                    select(Keyword).where(
                        Keyword.customer_id == self.customer_id,
                        Keyword.criterion_id == str(kw.criterion_id),
                    )
                ).first()
                obj = existing or Keyword(
                    customer_id=self.customer_id,
                    campaign_id=str(row.campaign.id),
                    ad_group_id=str(row.ad_group.id),
                    criterion_id=str(kw.criterion_id),
                    text=kw.keyword.text,
                    match_type=kw.keyword.match_type.name if hasattr(kw.keyword.match_type, "name") else "",
                )
                obj.status = kw.status.name if hasattr(kw.status, "name") else str(kw.status)
                obj.cpc_bid_micros = kw.cpc_bid_micros or None
                obj.quality_score = (
                    kw.quality_info.quality_score if hasattr(kw, "quality_info") else None
                )
                obj.fetched_at = datetime.utcnow()
                session.add(obj)
                keywords.append(obj)
            session.commit()

        logger.info("Ingested %d keywords.", len(keywords))
        return keywords

    # ── Search Terms ─────────────────────────────────────────────────────────
    def ingest_search_terms(self, date_range: str = "LAST_30_DAYS") -> list[SearchTerm]:
        terms: list[SearchTerm] = []
        try:
            rows = list(self.ads_service.search_stream(search_term_query(date_range)))
        except GoogleAdsClientError as e:
            logger.warning("Search term fetch failed: %s", e)
            return []

        with Session(engine) as session:
            # Clear old entries for date range
            session.exec(
                select(SearchTerm).where(
                    SearchTerm.customer_id == self.customer_id,
                    SearchTerm.date_range == date_range,
                )
            )
            for row in rows:
                stv = row.search_term_view
                metrics = row.metrics
                obj = SearchTerm(
                    customer_id=self.customer_id,
                    campaign_id=str(row.campaign.id),
                    ad_group_id=str(row.ad_group.id),
                    search_term=stv.search_term,
                    match_type=(
                        row.segments.keyword.info.match_type.name
                        if hasattr(row.segments.keyword.info.match_type, "name")
                        else ""
                    ),
                    impressions=metrics.impressions,
                    clicks=metrics.clicks,
                    cost_micros=metrics.cost_micros,
                    conversions=metrics.conversions,
                    date_range=date_range,
                )
                session.add(obj)
                terms.append(obj)
            session.commit()

        logger.info("Ingested %d search terms.", len(terms))
        return terms

    # ── Ads (RSAs) ────────────────────────────────────────────────────────────
    def ingest_ads(self) -> list[Ad]:
        ads: list[Ad] = []
        try:
            rows = list(self.ads_service.search_stream(rsa_query()))
        except GoogleAdsClientError as e:
            logger.warning("RSA fetch failed: %s", e)
            return []

        with Session(engine) as session:
            for row in rows:
                aga = row.ad_group_ad
                ad = aga.ad
                rsa = ad.responsive_search_ad
                existing = session.exec(
                    select(Ad).where(
                        Ad.customer_id == self.customer_id,
                        Ad.ad_id == str(ad.id),
                    )
                ).first()
                obj = existing or Ad(
                    customer_id=self.customer_id,
                    campaign_id=str(row.campaign.id),
                    ad_group_id=str(row.ad_group.id),
                    ad_id=str(ad.id),
                )
                obj.status = aga.status.name if hasattr(aga.status, "name") else str(aga.status)
                obj.headlines_json = json.dumps([
                    {"text": h.text, "pinned_field": h.pinned_field.name if hasattr(h.pinned_field, "name") else ""}
                    for h in rsa.headlines
                ])
                obj.descriptions_json = json.dumps([
                    {"text": d.text, "pinned_field": d.pinned_field.name if hasattr(d.pinned_field, "name") else ""}
                    for d in rsa.descriptions
                ])
                obj.final_urls = json.dumps(list(ad.final_urls))
                obj.policy_summary = (
                    aga.policy_summary.approval_status.name
                    if hasattr(aga.policy_summary.approval_status, "name")
                    else ""
                )
                obj.strength = (
                    aga.ad_strength.name if hasattr(aga.ad_strength, "name") else ""
                )
                metrics = row.metrics
                obj.impressions = metrics.impressions
                obj.clicks = metrics.clicks
                obj.ctr = metrics.ctr
                obj.conversions = metrics.conversions
                obj.cost_micros = metrics.cost_micros
                obj.fetched_at = datetime.utcnow()
                session.add(obj)
                ads.append(obj)
            session.commit()

        logger.info("Ingested %d RSAs.", len(ads))
        return ads

    # ── Conversion Actions ────────────────────────────────────────────────────
    def ingest_conversion_actions(self) -> list[ConversionAction]:
        actions: list[ConversionAction] = []
        try:
            rows = list(self.ads_service.search_stream(conversion_action_query()))
        except GoogleAdsClientError as e:
            logger.warning("Conversion action fetch failed: %s", e)
            return []

        with Session(engine) as session:
            for row in rows:
                ca = row.conversion_action
                existing = session.exec(
                    select(ConversionAction).where(
                        ConversionAction.customer_id == self.customer_id,
                        ConversionAction.conversion_action_id == str(ca.id),
                    )
                ).first()
                obj = existing or ConversionAction(
                    customer_id=self.customer_id,
                    conversion_action_id=str(ca.id),
                    name=ca.name,
                )
                obj.status = ca.status.name if hasattr(ca.status, "name") else str(ca.status)
                obj.type = ca.type_.name if hasattr(ca.type_, "name") else ""
                obj.category = ca.category.name if hasattr(ca.category, "name") else ""
                obj.counting_type = ca.counting_type.name if hasattr(ca.counting_type, "name") else ""
                obj.include_in_conversions_metric = ca.include_in_conversions_metric
                obj.primary_for_goal = ca.primary_for_goal
                obj.fetched_at = datetime.utcnow()
                session.add(obj)
                actions.append(obj)
            session.commit()

        logger.info("Ingested %d conversion actions.", len(actions))
        return actions

    # ── Full refresh ──────────────────────────────────────────────────────────
    def run_full_ingestion(self) -> dict[str, int]:
        """Run all ingestion tasks and return counts."""
        campaigns = self.ingest_campaigns()
        ad_groups = self.ingest_ad_groups()
        keywords = self.ingest_keywords()
        search_terms = self.ingest_search_terms()
        ads = self.ingest_ads()
        conversions = self.ingest_conversion_actions()

        return {
            "campaigns": len(campaigns),
            "ad_groups": len(ad_groups),
            "keywords": len(keywords),
            "search_terms": len(search_terms),
            "ads": len(ads),
            "conversion_actions": len(conversions),
        }

    def take_daily_snapshot(self) -> None:
        """Snapshot today's campaign metrics for trend tracking."""
        today = date.today().isoformat()
        try:
            rows = list(self.ads_service.search_stream(campaign_performance_query()))
        except GoogleAdsClientError:
            return

        with Session(engine) as session:
            for row in rows:
                c = row.campaign
                m = row.metrics
                snapshot = DailySnapshot(
                    customer_id=self.customer_id,
                    snapshot_date=today,
                    entity_type="campaign",
                    entity_id=str(c.id),
                    data_json=json.dumps({"name": c.name, "status": c.status.name if hasattr(c.status, "name") else ""}),
                    metrics_json=json.dumps({
                        "cost_micros": m.cost_micros,
                        "clicks": m.clicks,
                        "impressions": m.impressions,
                        "ctr": m.ctr,
                        "conversions": m.conversions,
                        "phone_calls": m.phone_calls,
                    }),
                )
                session.add(snapshot)
            session.commit()
        logger.info("Daily snapshot taken for %s.", today)
