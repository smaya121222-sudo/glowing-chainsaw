"""Tests for the Change Plan system."""
import json
import pytest
from unittest.mock import patch, MagicMock

from backend.services.change_plan import ChangePlanBuilder, ChangePlanResult
from backend.utils.validators import ValidationResult
from backend.config import get_settings


class TestChangePlanBuilder:
    def setup_method(self):
        self.settings = get_settings()
        self.builder = ChangePlanBuilder(
            customer_id="test-customer", settings=self.settings
        )

    def test_plan_id_is_unique(self):
        """Each call to build() should produce a unique plan ID."""
        with patch.object(self.builder, "_save"):
            plan1 = self.builder.build("Test Plan 1", "", [])
            plan2 = self.builder.build("Test Plan 2", "", [])
        assert plan1.plan_id != plan2.plan_id

    def test_plan_id_starts_with_cp(self):
        with patch.object(self.builder, "_save"):
            plan = self.builder.build("Test", "", [])
        assert plan.plan_id.startswith("cp_")

    def test_empty_operations_produces_low_risk(self):
        with patch.object(self.builder, "_save"):
            plan = self.builder.build("Empty Plan", "", [])
        assert plan.risk_level == "LOW"

    def test_budget_operations_produce_medium_risk(self):
        ops = [{"type": "campaign_budget_mutate", "fields": {}}]
        with patch.object(self.builder, "_save"):
            plan = self.builder.build("Budget Plan", "", ops)
        assert plan.risk_level in ("MEDIUM", "HIGH")

    def test_many_operations_produce_medium_risk(self):
        ops = [{"type": "ad_group_ad_mutate", "fields": {}} for _ in range(25)]
        with patch.object(self.builder, "_save"):
            plan = self.builder.build("Large Plan", "", ops)
        assert plan.risk_level in ("MEDIUM", "HIGH")

    def test_rsa_with_valid_copy_passes_validation(self):
        ops = [
            {
                "type": "ad_group_ad_mutate",
                "action": "CREATE",
                "fields": {
                    "ad": {
                        "type": "RESPONSIVE_SEARCH_AD",
                        "responsive_search_ad": {
                            "headlines": [
                                {"text": "Truck Repair Crestwood IL", "pinned_field": None},
                                {"text": "Call for Engine Service", "pinned_field": None},
                                {"text": "OEM Diagnostics Experts", "pinned_field": None},
                            ],
                            "descriptions": [
                                {"text": "Expert truck repair in Crestwood. Call Mon–Fri 7 AM–6 PM.", "pinned_field": None},
                                {"text": "Fleet service available. Call (773) 675-7367 today.", "pinned_field": None},
                            ],
                        },
                    },
                },
            }
        ]
        with patch.object(self.builder, "_save"):
            plan = self.builder.build("RSA Plan", "", ops)
        assert plan.validation.valid is True

    def test_rsa_with_long_headline_fails_validation(self):
        ops = [
            {
                "type": "ad_group_ad_mutate",
                "action": "CREATE",
                "fields": {
                    "ad": {
                        "type": "RESPONSIVE_SEARCH_AD",
                        "responsive_search_ad": {
                            "headlines": [
                                {"text": "X" * 35, "pinned_field": None},  # Too long
                            ],
                            "descriptions": [
                                {"text": "Valid description for the ad.", "pinned_field": None},
                            ],
                        },
                    },
                },
            }
        ]
        with patch.object(self.builder, "_save"):
            plan = self.builder.build("Bad RSA Plan", "", ops)
        assert plan.validation.valid is False
        assert len(plan.validation.errors) > 0

    def test_forbidden_claim_in_rsa_fails_validation(self):
        ops = [
            {
                "type": "ad_group_ad_mutate",
                "action": "CREATE",
                "fields": {
                    "ad": {
                        "type": "RESPONSIVE_SEARCH_AD",
                        "responsive_search_ad": {
                            "headlines": [
                                {"text": "We Are Open 24/7!", "pinned_field": None},
                            ],
                            "descriptions": [
                                {"text": "Guaranteed truck repair service available.", "pinned_field": None},
                            ],
                        },
                    },
                },
            }
        ]
        with patch.object(self.builder, "_save"):
            plan = self.builder.build("Policy Violation Plan", "", ops)
        assert plan.validation.valid is False
        assert any("24/7" in e or "guaranteed" in e.lower() for e in plan.validation.errors)

    def test_callout_too_long_fails_validation(self):
        ops = [
            {
                "type": "asset_mutate",
                "action": "CREATE",
                "fields": {
                    "asset_type": "CALLOUT",
                    "callout_asset": {"callout_text": "X" * 30},  # >25 chars
                },
            }
        ]
        with patch.object(self.builder, "_save"):
            plan = self.builder.build("Long Callout Plan", "", ops)
        assert plan.validation.valid is False

    def test_budget_increase_over_20pct_fails_validation(self):
        ops = [
            {
                "type": "campaign_budget_mutate",
                "fields": {
                    "current_amount_micros": 50_000_000,
                    "proposed_amount_micros": 80_000_000,  # 60% increase
                },
            }
        ]
        with patch.object(self.builder, "_save"):
            plan = self.builder.build("Big Budget Plan", "", ops)
        assert plan.validation.valid is False

    def test_apply_requires_exact_apply_string(self):
        """Any string other than 'APPLY' must be rejected."""
        with pytest.raises(ValueError, match="Expected confirmation 'APPLY'"):
            self.builder.apply("fake-plan-id", "yes")

    def test_apply_wrong_case_rejected(self):
        """'apply' (lowercase) must not be accepted."""
        with pytest.raises(ValueError, match="Expected confirmation 'APPLY'"):
            self.builder.apply("fake-plan-id", "apply")

    def test_apply_with_extra_spaces_still_works(self):
        """'  APPLY  ' with whitespace should work."""
        # This will fail on plan not found, not on confirmation check
        with pytest.raises(ValueError) as exc_info:
            self.builder.apply("nonexistent-plan", "  APPLY  ")
        # Should fail because plan not found, not because of confirmation
        assert "not found" in str(exc_info.value).lower() or "APPLY" not in str(exc_info.value)

    def test_human_summary_contains_plan_title(self):
        with patch.object(self.builder, "_save"):
            plan = self.builder.build("My Special Plan", "Test description", [])
        assert "My Special Plan" in plan.human_summary

    def test_human_summary_contains_next_steps(self):
        with patch.object(self.builder, "_save"):
            plan = self.builder.build("Test", "", [])
        assert "APPLY" in plan.human_summary or "apply" in plan.human_summary.lower()

    def test_plan_to_dict_has_required_keys(self):
        with patch.object(self.builder, "_save"):
            plan = self.builder.build("Test", "Desc", [])
        d = plan.to_dict()
        required = {"plan_id", "title", "status", "risk_level", "human_summary",
                    "operations", "validation", "applied"}
        assert required.issubset(set(d.keys()))
