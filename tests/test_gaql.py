"""Tests for the GAQL query builder."""
import pytest
from backend.utils.gaql import (
    GAQLQuery, q,
    campaign_query, ad_group_query, keyword_query,
    negative_keyword_query, rsa_query, call_asset_query,
    conversion_action_query, search_term_query, campaign_performance_query,
)


class TestGAQLBuilder:
    def test_basic_query_builds(self):
        query = q().select("campaign.id", "campaign.name").resource("campaign").build()
        assert "SELECT" in query
        assert "campaign.id" in query
        assert "campaign.name" in query
        assert "FROM campaign" in query

    def test_where_clause_added(self):
        query = (
            q()
            .select("campaign.id")
            .resource("campaign")
            .where("campaign.status = 'ENABLED'")
            .build()
        )
        assert "WHERE campaign.status = 'ENABLED'" in query

    def test_multiple_where_clauses_combined_with_and(self):
        query = (
            q()
            .select("campaign.id")
            .resource("campaign")
            .where("campaign.status = 'ENABLED'")
            .where("campaign.name != 'Test'")
            .build()
        )
        assert "WHERE" in query
        assert "AND" in query

    def test_order_by_added(self):
        query = (
            q()
            .select("metrics.cost_micros")
            .resource("campaign")
            .order_by("metrics.cost_micros", "DESC")
            .build()
        )
        assert "ORDER BY metrics.cost_micros DESC" in query

    def test_limit_added(self):
        query = q().select("campaign.id").resource("campaign").limit(100).build()
        assert "LIMIT 100" in query

    def test_missing_resource_raises(self):
        with pytest.raises(ValueError, match="Resource"):
            q().select("campaign.id").build()

    def test_missing_fields_raises(self):
        with pytest.raises(ValueError, match="SELECT"):
            q().resource("campaign").build()

    def test_str_conversion_works(self):
        qb = q().select("campaign.id").resource("campaign")
        assert str(qb) == qb.build()

    def test_fluent_chaining_returns_self(self):
        qb = q()
        assert qb.select("x") is qb
        assert qb.resource("campaign") is qb
        assert qb.where("a = 1") is qb
        assert qb.order_by("a") is qb
        assert qb.limit(10) is qb


class TestPrebuiltQueries:
    def test_campaign_query_is_valid_gaql(self):
        query = campaign_query()
        assert "SELECT" in query
        assert "FROM campaign" in query
        assert "campaign.id" in query
        assert "campaign.status" in query

    def test_campaign_query_has_status_filter(self):
        query = campaign_query("ENABLED")
        assert "ENABLED" in query

    def test_ad_group_query_is_valid(self):
        query = ad_group_query()
        assert "FROM ad_group" in query
        assert "ad_group.id" in query

    def test_ad_group_query_with_campaign_filter(self):
        query = ad_group_query(campaign_id="123456")
        assert "123456" in query

    def test_keyword_query_is_valid(self):
        query = keyword_query()
        assert "FROM ad_group_criterion" in query
        assert "KEYWORD" in query
        assert "REMOVED" in query

    def test_negative_keyword_query_filters_negatives(self):
        query = negative_keyword_query()
        assert "negative = TRUE" in query

    def test_rsa_query_filters_type(self):
        query = rsa_query()
        assert "RESPONSIVE_SEARCH_AD" in query
        assert "metrics.impressions" in query

    def test_conversion_action_query_is_valid(self):
        query = conversion_action_query()
        assert "FROM conversion_action" in query
        assert "REMOVED" in query

    def test_search_term_query_has_date_range(self):
        query = search_term_query("LAST_30_DAYS")
        assert "LAST_30_DAYS" in query
        assert "metrics.cost_micros" in query
        assert "LIMIT 500" in query

    def test_campaign_performance_query_has_metrics(self):
        query = campaign_performance_query("LAST_7_DAYS")
        assert "metrics.cost_micros" in query
        assert "metrics.conversions" in query
        assert "LAST_7_DAYS" in query
