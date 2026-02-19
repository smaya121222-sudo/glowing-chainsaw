"""Tests for the Asset Generator."""
import pytest
from backend.services.asset_generator import AssetGenerator
from backend.config import CALLOUT_MAX_CHARS, SITELINK_HEADLINE_MAX, SITELINK_DESCRIPTION_MAX


class TestAssetGenerator:
    def setup_method(self):
        self.gen = AssetGenerator()

    def test_call_asset_has_correct_phone(self):
        asset = self.gen.generate_call_asset()
        assert "(773) 675-7367" in asset.phone_number or "773" in asset.phone_number

    def test_call_asset_schedule_covers_mon_fri(self):
        asset = self.gen.generate_call_asset()
        days = {entry["day_of_week"] for entry in asset.schedule}
        required_days = {"MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY"}
        assert required_days.issubset(days)

    def test_call_asset_schedule_no_weekend(self):
        asset = self.gen.generate_call_asset()
        days = {entry["day_of_week"] for entry in asset.schedule}
        assert "SATURDAY" not in days
        assert "SUNDAY" not in days

    def test_call_asset_schedule_correct_hours(self):
        asset = self.gen.generate_call_asset()
        for entry in asset.schedule:
            assert entry["start_hour"] == 7
            assert entry["end_hour"] == 18

    def test_all_callouts_within_25_chars(self):
        callouts = self.gen.generate_callouts()
        for c in callouts:
            assert len(c.text) <= CALLOUT_MAX_CHARS, (
                f"Callout too long: '{c.text}' ({len(c.text)} chars)"
            )

    def test_callout_validation_passes(self):
        callouts = self.gen.generate_callouts()
        for c in callouts:
            assert c.validation.valid is True, (
                f"Callout validation failed for '{c.text}': {c.validation.errors}"
            )

    def test_sitelinks_have_required_fields(self):
        sitelinks = self.gen.generate_sitelinks()
        for s in sitelinks:
            assert s.headline.strip() != ""
            assert len(s.headline) <= SITELINK_HEADLINE_MAX

    def test_sitelink_validation_passes(self):
        sitelinks = self.gen.generate_sitelinks()
        for s in sitelinks:
            assert s.validation.valid is True, (
                f"Sitelink validation failed for '{s.headline}': {s.validation.errors}"
            )

    def test_sitelinks_include_call_option(self):
        sitelinks = self.gen.generate_sitelinks()
        headlines = [s.headline.lower() for s in sitelinks]
        has_contact = any("contact" in h or "call" in h for h in headlines)
        assert has_contact

    def test_structured_snippet_has_all_services(self):
        snippets = self.gen.generate_structured_snippets()
        assert len(snippets) > 0
        snippet = snippets[0]
        assert snippet.header == "Services"
        assert len(snippet.values) > 5

    def test_structured_snippet_no_unlisted_services(self):
        """Snippet must only list offered services."""
        from backend.config import OFFERED_SERVICES
        snippets = self.gen.generate_structured_snippets()
        snippet = snippets[0]
        offered_lower = [s.lower() for s in OFFERED_SERVICES]
        for value in snippet.values:
            # Service in snippet must be a recognizable subset of offered services
            is_offered = any(
                value.lower() in offered.lower() or offered.lower() in value.lower()
                for offered in offered_lower
            )
            assert is_offered, f"Unlisted service in snippet: '{value}'"

    def test_location_guidance_has_address(self):
        guidance = self.gen.generate_location_asset_guidance()
        assert "4510 W 137th St" in guidance.get("address", "")

    def test_generate_all_returns_required_keys(self):
        result = self.gen.generate_all()
        required_keys = {
            "call_asset", "callouts", "sitelinks",
            "structured_snippets", "location_asset_guidance",
            "change_plan_operations",
        }
        assert required_keys.issubset(set(result.keys()))

    def test_generate_all_operations_non_empty(self):
        result = self.gen.generate_all()
        ops = result.get("change_plan_operations", [])
        assert len(ops) > 0

    def test_call_asset_to_operation_structure(self):
        asset = self.gen.generate_call_asset()
        op = asset.to_operation()
        assert op["type"] == "asset_mutate"
        assert op["action"] == "CREATE"
        assert op["fields"]["asset_type"] == "CALL"
