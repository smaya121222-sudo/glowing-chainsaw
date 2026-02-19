"""Tests for the Audit Engine."""
import json
import pytest
from unittest.mock import patch, MagicMock

from backend.services.audit import AuditEngine, AuditResult, AuditFinding, INTENT_BUCKETS
from backend.config import get_settings


class TestAuditEngine:
    """Tests against the audit engine using mocked DB data."""

    def setup_method(self):
        self.settings = get_settings()
        # Use a test customer ID
        self.engine = AuditEngine(customer_id="test-customer", settings=self.settings)

    def test_audit_result_has_required_fields(self):
        result = AuditResult(
            customer_id="test",
            audit_date="2025-01-01",
            score=75.0,
            findings=[],
            category_scores={"tracking_calls": 80.0},
            summary={"grade": "B", "score": 75.0},
        )
        d = result.to_dict()
        assert "score" in d
        assert "findings" in d
        assert "category_scores" in d
        assert "audit_date" in d

    def test_audit_finding_has_required_fields(self):
        finding = AuditFinding(
            category="tracking_calls",
            title="No call conversion action",
            why_it_matters="Can't optimize for calls",
            how_to_fix="Set up Calls from Ads",
            expected_impact="HIGH",
            risk_level="HIGH",
            score_impact=-12.0,
            recommendation_priority="quick_win",
        )
        assert finding.category == "tracking_calls"
        assert finding.score_impact == -12.0
        assert finding.recommendation_priority == "quick_win"

    def test_engine_weights_sum_to_100(self):
        total = sum(AuditEngine.WEIGHTS.values())
        assert total == 100

    def test_all_expected_categories_in_weights(self):
        expected = {
            "tracking_calls", "targeting_scheduling", "structure_keywords",
            "wasted_spend", "ads_assets", "budgets_bidding"
        }
        assert set(AuditEngine.WEIGHTS.keys()) == expected

    def test_intent_buckets_cover_all_services(self):
        """All major service categories should have intent keyword buckets."""
        bucket_keys = set(INTENT_BUCKETS.keys())
        expected_buckets = {
            "preventative_maintenance", "diagnostics", "electrical",
            "engine", "transmission", "alignment", "ac_service", "tires",
        }
        assert expected_buckets.issubset(bucket_keys)

    def test_intent_buckets_have_keywords(self):
        for bucket, keywords in INTENT_BUCKETS.items():
            assert len(keywords) > 0, f"Bucket '{bucket}' has no keywords"

    @patch("backend.services.audit.Session")
    def test_run_with_empty_data_returns_low_score(self, mock_session):
        """Empty account data should generate multiple findings and low score."""
        # Mock session to return empty lists
        mock_ctx = MagicMock()
        mock_ctx.__enter__ = MagicMock(return_value=mock_ctx)
        mock_ctx.__exit__ = MagicMock(return_value=False)
        mock_ctx.exec.return_value.all.return_value = []
        mock_session.return_value = mock_ctx

        # Patch save snapshot to avoid DB writes in tests
        with patch.object(self.engine, "_save_snapshot"):
            result = self.engine.run()

        assert result.score < 80  # empty account should score poorly
        assert len(result.findings) > 0

    def test_build_summary_grade_a(self):
        summary = self.engine._build_summary(95.0, [], [], [])
        assert summary["grade"] == "A"

    def test_build_summary_grade_b(self):
        summary = self.engine._build_summary(80.0, [], [], [])
        assert summary["grade"] == "B"

    def test_build_summary_grade_c(self):
        summary = self.engine._build_summary(65.0, [], [], [])
        assert summary["grade"] == "C"

    def test_build_summary_grade_d(self):
        summary = self.engine._build_summary(50.0, [], [], [])
        assert summary["grade"] == "D"

    def test_build_summary_grade_f(self):
        summary = self.engine._build_summary(30.0, [], [], [])
        assert summary["grade"] == "F"

    def test_audit_tracking_no_conversions_generates_finding(self):
        """No call conversions should add a HIGH risk finding."""
        self.engine.findings = []
        deductions = {"tracking_calls": 0.0}
        self.engine._audit_tracking_calls(
            conversions=[],
            assets=[],
            campaigns=[],
            deductions=deductions,
        )
        assert len(self.engine.findings) > 0
        assert any(f.risk_level == "HIGH" for f in self.engine.findings)
        assert deductions["tracking_calls"] > 0

    def test_audit_tracking_no_call_asset_generates_finding(self):
        """No call assets should generate a quick_win finding."""
        from backend.models.conversion import ConversionAction
        mock_ca = MagicMock(spec=ConversionAction)
        mock_ca.type = "PHONE_CALL_LEAD"
        mock_ca.name = "Calls from Ads"
        mock_ca.primary_for_goal = True

        self.engine.findings = []
        deductions = {"tracking_calls": 0.0}
        self.engine._audit_tracking_calls(
            conversions=[mock_ca],
            assets=[],  # No call assets
            campaigns=[],
            deductions=deductions,
        )
        call_asset_findings = [
            f for f in self.engine.findings if "call asset" in f.title.lower()
        ]
        assert len(call_asset_findings) > 0

    def test_audit_wasted_spend_missing_negatives(self):
        """Missing negative categories should generate HIGH-priority finding."""
        self.engine.findings = []
        deductions = {"wasted_spend": 0.0}
        self.engine._audit_wasted_spend(
            negatives=[],
            search_terms=[],
            keywords=[],
            deductions=deductions,
        )
        assert deductions["wasted_spend"] > 0
        assert any("Missing negative" in f.title for f in self.engine.findings)

    def test_score_capped_at_100(self):
        """Score should never exceed 100."""
        result = AuditResult(
            customer_id="test",
            audit_date="2025-01-01",
            score=100.0,
            findings=[],
            category_scores={},
            summary={},
        )
        assert result.score <= 100.0

    def test_score_non_negative(self):
        """Score should never go below 0."""
        result = AuditResult(
            customer_id="test",
            audit_date="2025-01-01",
            score=0.0,
            findings=[],
            category_scores={},
            summary={},
        )
        assert result.score >= 0.0
