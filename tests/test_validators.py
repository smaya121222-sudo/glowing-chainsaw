"""Tests for ad copy validators and character limit enforcement."""
import pytest
from backend.utils.validators import (
    validate_rsa,
    validate_callout,
    validate_sitelink,
    validate_ad_copy_policy,
    validate_phone_number,
    validate_budget_change,
    validate_schedule_vs_business_hours,
    scan_policy_risks,
)


class TestRSAValidation:
    def test_valid_rsa_passes(self):
        headlines = ["Truck Repair Crestwood IL", "Call for Engine Service", "OEM Diagnostics"]
        descriptions = [
            "Expert truck repair in Crestwood. Call Mon–Fri 7 AM–6 PM.",
            "Fleet and owner-operator service. Call (773) 675-7367.",
        ]
        result = validate_rsa(headlines, descriptions)
        assert result.valid is True
        assert result.errors == []

    def test_headline_too_long_fails(self):
        headlines = ["This headline is way too long and exceeds thirty characters easily"]
        descriptions = ["A valid description under ninety characters fits here."]
        result = validate_rsa(headlines, descriptions)
        assert result.valid is False
        assert any("too long" in e for e in result.errors)

    def test_description_too_long_fails(self):
        headlines = ["Valid Headline"]
        descriptions = [
            "This description is intentionally way too long and exceeds the ninety character limit set by Google Ads for RSA descriptions."
        ]
        result = validate_rsa(headlines, descriptions)
        assert result.valid is False
        assert any("too long" in e for e in result.errors)

    def test_no_headlines_fails(self):
        result = validate_rsa([], ["Valid description here."])
        assert result.valid is False
        assert any("headline" in e.lower() for e in result.errors)

    def test_no_descriptions_fails(self):
        result = validate_rsa(["Valid Headline"], [])
        assert result.valid is False
        assert any("description" in e.lower() for e in result.errors)

    def test_too_many_headlines_fails(self):
        headlines = [f"Headline {i+1}" for i in range(16)]  # 16 > 15 max
        descriptions = ["Valid description."]
        result = validate_rsa(headlines, descriptions)
        assert result.valid is False
        assert any("Too many headlines" in e for e in result.errors)

    def test_too_many_descriptions_fails(self):
        headlines = ["Valid Headline"]
        descriptions = ["Desc 1", "Desc 2", "Desc 3", "Desc 4", "Desc 5"]  # 5 > 4 max
        result = validate_rsa(headlines, descriptions)
        assert result.valid is False

    def test_exactly_30_char_headline_passes(self):
        # Exactly 30 characters: "Serving Chicago South Suburbs" = 29, add one more
        headline = "X" * 30
        result = validate_rsa([headline], ["Valid description."])
        assert result.valid is True

    def test_31_char_headline_fails(self):
        headline = "X" * 31
        result = validate_rsa([headline], ["Valid description."])
        assert result.valid is False


class TestCalloutValidation:
    def test_valid_callout_passes(self):
        result = validate_callout("OEM Computer Diagnostics")  # 24 chars
        assert result.valid is True

    def test_callout_exactly_25_chars_passes(self):
        result = validate_callout("X" * 25)
        assert result.valid is True

    def test_callout_26_chars_fails(self):
        result = validate_callout("X" * 26)
        assert result.valid is False

    def test_empty_callout_fails(self):
        result = validate_callout("")
        assert result.valid is False


class TestSitelinkValidation:
    def test_valid_sitelink_passes(self):
        result = validate_sitelink("Our Services", "Full truck repair shop", "Crestwood, IL")
        assert result.valid is True

    def test_sitelink_headline_too_long_fails(self):
        result = validate_sitelink("X" * 26, "Description 1", "Description 2")
        assert result.valid is False

    def test_sitelink_description_too_long_fails(self):
        result = validate_sitelink("Valid", "X" * 36, "")
        assert result.valid is False


class TestPolicyScanner:
    def test_detects_24_7_claim(self):
        flagged = scan_policy_risks("We are open 24/7 for your truck needs!")
        assert "24/7" in flagged

    def test_detects_roadside_claim(self):
        flagged = scan_policy_risks("Expert roadside service available")
        assert "roadside" in flagged

    def test_detects_guaranteed_claim(self):
        flagged = scan_policy_risks("Guaranteed satisfaction or money back")
        assert "guaranteed" in flagged

    def test_clean_text_passes(self):
        flagged = scan_policy_risks(
            "Truck repair in Crestwood IL. Call Mon–Fri 7 AM–6 PM."
        )
        assert flagged == []

    def test_policy_validate_rsa_flags_forbidden_claims(self):
        headlines = ["We Are Open 24/7!", "Best Truck Shop"]
        descriptions = ["Guaranteed repairs at lowest price."]
        result = validate_ad_copy_policy(headlines, descriptions)
        assert result.valid is False
        assert len(result.errors) >= 2  # 24/7, guaranteed (best, cheapest)


class TestPhoneValidation:
    def test_valid_us_phone_passes(self):
        result = validate_phone_number("(773) 675-7367")
        assert result.valid is True

    def test_valid_dashed_phone_passes(self):
        result = validate_phone_number("773-675-7367")
        assert result.valid is True

    def test_invalid_phone_fails(self):
        result = validate_phone_number("12345")
        assert result.valid is False


class TestBudgetGuardrail:
    def test_within_limit_passes(self):
        result = validate_budget_change(50_000_000, 55_000_000, max_increase_pct=20.0)
        assert result.valid is True  # 10% increase — OK

    def test_exceeds_limit_fails(self):
        result = validate_budget_change(50_000_000, 75_000_000, max_increase_pct=20.0)
        assert result.valid is False
        assert any("exceeds" in e for e in result.errors)

    def test_exactly_at_limit_passes(self):
        # Exactly 20% increase
        result = validate_budget_change(50_000_000, 60_000_000, max_increase_pct=20.0)
        assert result.valid is True


class TestScheduleValidation:
    def test_business_hours_within_range_passes(self):
        schedule = [{"day_of_week": "MONDAY", "start_hour": 7, "end_hour": 18}]
        result = validate_schedule_vs_business_hours(schedule, 7, 18, ["MONDAY"])
        assert result.warnings == []

    def test_schedule_on_closed_day_warns(self):
        schedule = [{"day_of_week": "SATURDAY", "start_hour": 9, "end_hour": 17}]
        result = validate_schedule_vs_business_hours(
            schedule, 7, 18, ["MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY"]
        )
        assert any("SATURDAY" in w for w in result.warnings)

    def test_schedule_before_opening_warns(self):
        schedule = [{"day_of_week": "MONDAY", "start_hour": 5, "end_hour": 18}]
        result = validate_schedule_vs_business_hours(schedule, 7, 18, ["MONDAY"])
        assert any("before opening" in w for w in result.warnings)
