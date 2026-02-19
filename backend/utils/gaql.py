"""GAQL (Google Ads Query Language) builder utilities."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class GAQLQuery:
    """Fluent builder for GAQL SELECT statements."""

    _resource: str = ""
    _fields: list[str] = field(default_factory=list)
    _conditions: list[str] = field(default_factory=list)
    _order_by: list[str] = field(default_factory=list)
    _limit: Optional[int] = None

    def resource(self, name: str) -> "GAQLQuery":
        self._resource = name
        return self

    def select(self, *fields: str) -> "GAQLQuery":
        self._fields.extend(fields)
        return self

    def where(self, condition: str) -> "GAQLQuery":
        self._conditions.append(condition)
        return self

    def order_by(self, field_name: str, direction: str = "ASC") -> "GAQLQuery":
        self._order_by.append(f"{field_name} {direction}")
        return self

    def limit(self, n: int) -> "GAQLQuery":
        self._limit = n
        return self

    def build(self) -> str:
        if not self._resource:
            raise ValueError("Resource (FROM clause) is required.")
        if not self._fields:
            raise ValueError("At least one SELECT field is required.")

        parts = [f"SELECT {', '.join(self._fields)}"]
        parts.append(f"FROM {self._resource}")
        if self._conditions:
            parts.append(f"WHERE {' AND '.join(self._conditions)}")
        if self._order_by:
            parts.append(f"ORDER BY {', '.join(self._order_by)}")
        if self._limit is not None:
            parts.append(f"LIMIT {self._limit}")
        return " ".join(parts)

    def __str__(self) -> str:
        return self.build()


def q() -> GAQLQuery:
    """Shorthand factory for a fresh GAQLQuery."""
    return GAQLQuery()


# ── Pre-built queries ────────────────────────────────────────────────────────

def campaign_query(customer_status: str = "ENABLED") -> str:
    return (
        q()
        .select(
            "campaign.id",
            "campaign.name",
            "campaign.status",
            "campaign.bidding_strategy_type",
            "campaign.target_cpa.target_cpa_micros",
            "campaign.target_roas.target_roas",
            "campaign.campaign_budget",
            "campaign.advertising_channel_type",
            "campaign.start_date",
            "campaign.end_date",
            "campaign_budget.amount_micros",
            "campaign_budget.id",
        )
        .resource("campaign")
        .where(f"campaign.status = '{customer_status}'")
        .build()
    )


def ad_group_query(campaign_id: Optional[str] = None) -> str:
    q_ = (
        q()
        .select(
            "ad_group.id",
            "ad_group.name",
            "ad_group.status",
            "ad_group.type",
            "ad_group.cpc_bid_micros",
            "campaign.id",
        )
        .resource("ad_group")
        .where("ad_group.status = 'ENABLED'")
    )
    if campaign_id:
        q_.where(f"campaign.id = '{campaign_id}'")
    return q_.build()


def keyword_query(campaign_id: Optional[str] = None) -> str:
    q_ = (
        q()
        .select(
            "ad_group_criterion.criterion_id",
            "ad_group_criterion.keyword.text",
            "ad_group_criterion.keyword.match_type",
            "ad_group_criterion.status",
            "ad_group_criterion.cpc_bid_micros",
            "ad_group_criterion.quality_info.quality_score",
            "ad_group.id",
            "campaign.id",
        )
        .resource("ad_group_criterion")
        .where("ad_group_criterion.type = 'KEYWORD'")
        .where("ad_group_criterion.status != 'REMOVED'")
    )
    if campaign_id:
        q_.where(f"campaign.id = '{campaign_id}'")
    return q_.build()


def negative_keyword_query() -> str:
    return (
        q()
        .select(
            "ad_group_criterion.criterion_id",
            "ad_group_criterion.keyword.text",
            "ad_group_criterion.keyword.match_type",
            "ad_group_criterion.negative",
            "ad_group.id",
            "campaign.id",
        )
        .resource("ad_group_criterion")
        .where("ad_group_criterion.type = 'KEYWORD'")
        .where("ad_group_criterion.negative = TRUE")
        .build()
    )


def rsa_query() -> str:
    return (
        q()
        .select(
            "ad_group_ad.ad.id",
            "ad_group_ad.ad.type",
            "ad_group_ad.ad.responsive_search_ad.headlines",
            "ad_group_ad.ad.responsive_search_ad.descriptions",
            "ad_group_ad.ad.final_urls",
            "ad_group_ad.status",
            "ad_group_ad.policy_summary.approval_status",
            "ad_group_ad.policy_summary.policy_topic_entries",
            "ad_group_ad.ad_strength",
            "metrics.impressions",
            "metrics.clicks",
            "metrics.ctr",
            "metrics.conversions",
            "metrics.cost_micros",
            "ad_group.id",
            "campaign.id",
        )
        .resource("ad_group_ad")
        .where("ad_group_ad.ad.type = 'RESPONSIVE_SEARCH_AD'")
        .where("ad_group_ad.status != 'REMOVED'")
        .build()
    )


def call_asset_query() -> str:
    return (
        q()
        .select(
            "asset.id",
            "asset.name",
            "asset.call_asset.phone_number",
            "asset.call_asset.call_conversion_reporting_state",
            "asset.policy_summary.approval_status",
        )
        .resource("asset")
        .where("asset.type = 'CALL'")
        .build()
    )


def conversion_action_query() -> str:
    return (
        q()
        .select(
            "conversion_action.id",
            "conversion_action.name",
            "conversion_action.status",
            "conversion_action.type",
            "conversion_action.category",
            "conversion_action.counting_type",
            "conversion_action.include_in_conversions_metric",
            "conversion_action.value_settings.default_value",
            "conversion_action.primary_for_goal",
        )
        .resource("conversion_action")
        .where("conversion_action.status != 'REMOVED'")
        .build()
    )


def search_term_query(date_range: str = "LAST_30_DAYS") -> str:
    return (
        q()
        .select(
            "search_term_view.search_term",
            "search_term_view.status",
            "metrics.impressions",
            "metrics.clicks",
            "metrics.cost_micros",
            "metrics.conversions",
            "ad_group.id",
            "campaign.id",
            "segments.keyword.info.match_type",
        )
        .resource("search_term_view")
        .where(f"segments.date DURING {date_range}")
        .where("metrics.impressions > 0")
        .order_by("metrics.cost_micros", "DESC")
        .limit(500)
        .build()
    )


def campaign_performance_query(date_range: str = "LAST_30_DAYS") -> str:
    return (
        q()
        .select(
            "campaign.id",
            "campaign.name",
            "campaign.status",
            "metrics.cost_micros",
            "metrics.clicks",
            "metrics.impressions",
            "metrics.ctr",
            "metrics.average_cpc",
            "metrics.conversions",
            "metrics.conversions_value",
            "metrics.cost_per_conversion",
            "metrics.phone_calls",
        )
        .resource("campaign")
        .where("campaign.status != 'REMOVED'")
        .where(f"segments.date DURING {date_range}")
        .build()
    )
