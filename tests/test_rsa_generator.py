"""Tests for the RSA Generator."""
import pytest
from backend.services.rsa_generator import RSAGenerator, SERVICE_HEADLINES, RSA
from backend.config import RSA_HEADLINE_MAX, RSA_DESCRIPTION_MAX


class TestRSAGenerator:
    def setup_method(self):
        self.gen = RSAGenerator()

    def test_all_services_generate_rsa(self):
        """Every service key must produce a valid RSA."""
        for service_key in SERVICE_HEADLINES:
            rsa = self.gen.generate_for_service(service_key)
            assert isinstance(rsa, RSA)
            assert len(rsa.headlines) > 0
            assert len(rsa.descriptions) > 0

    def test_no_headline_exceeds_30_chars(self):
        for service_key in SERVICE_HEADLINES:
            rsa = self.gen.generate_for_service(service_key)
            for h in rsa.headlines:
                assert len(h.text) <= RSA_HEADLINE_MAX, (
                    f"Headline too long in {service_key}: '{h.text}' ({len(h.text)} chars)"
                )

    def test_no_description_exceeds_90_chars(self):
        for service_key in SERVICE_HEADLINES:
            rsa = self.gen.generate_for_service(service_key)
            for d in rsa.descriptions:
                assert len(d.text) <= RSA_DESCRIPTION_MAX, (
                    f"Description too long in {service_key}: '{d.text}' ({len(d.text)} chars)"
                )

    def test_max_15_headlines(self):
        for service_key in SERVICE_HEADLINES:
            rsa = self.gen.generate_for_service(service_key)
            assert len(rsa.headlines) <= 15

    def test_max_4_descriptions(self):
        for service_key in SERVICE_HEADLINES:
            rsa = self.gen.generate_for_service(service_key)
            assert len(rsa.descriptions) <= 4

    def test_validation_passes_for_all_generated_rsas(self):
        for service_key in SERVICE_HEADLINES:
            rsa = self.gen.generate_for_service(service_key)
            assert rsa.validation.valid is True, (
                f"Validation failed for '{service_key}': {rsa.validation.errors}"
            )

    def test_no_forbidden_claims_in_generated_copy(self):
        """Generated RSAs must not contain forbidden claims."""
        from backend.utils.validators import scan_policy_risks
        for service_key in SERVICE_HEADLINES:
            rsa = self.gen.generate_for_service(service_key)
            all_text = " ".join(h.text for h in rsa.headlines)
            all_text += " ".join(d.text for d in rsa.descriptions)
            flagged = scan_policy_risks(all_text)
            assert flagged == [], (
                f"Forbidden claims in '{service_key}' RSA: {flagged}"
            )

    def test_location_cue_present_in_copy(self):
        """At least one asset per service should mention Crestwood or South Suburbs."""
        for service_key in SERVICE_HEADLINES:
            rsa = self.gen.generate_for_service(service_key)
            all_text = " ".join(h.text for h in rsa.headlines)
            all_text += " " + " ".join(d.text for d in rsa.descriptions)
            has_location = (
                "Crestwood" in all_text
                or "South Suburbs" in all_text
                or "Chicago" in all_text
            )
            assert has_location, f"No location cue in '{service_key}' RSA copy"

    def test_phone_number_in_descriptions(self):
        """At least one description should include the business phone."""
        for service_key in SERVICE_HEADLINES:
            rsa = self.gen.generate_for_service(service_key)
            all_desc = " ".join(d.text for d in rsa.descriptions)
            has_phone = "773" in all_desc or "675-7367" in all_desc
            assert has_phone, f"No phone number in '{service_key}' descriptions"

    def test_generate_all_services_returns_dict(self):
        rsas = self.gen.generate_all_services()
        assert isinstance(rsas, dict)
        assert len(rsas) == len(SERVICE_HEADLINES)

    def test_to_change_plan_operations_structure(self):
        rsa = self.gen.generate_for_service("diagnostics")
        ops = self.gen.to_change_plan_operations(rsa, "customers/123/adGroups/456")
        assert len(ops) == 1
        op = ops[0]
        assert op["type"] == "ad_group_ad_mutate"
        assert op["action"] == "CREATE"
        assert "responsive_search_ad" in op["fields"]["ad"]

    def test_no_mobile_roadside_in_copy(self):
        """Explicitly verify no mobile/roadside references."""
        for service_key in SERVICE_HEADLINES:
            rsa = self.gen.generate_for_service(service_key)
            all_text = " ".join(h.text for h in rsa.headlines).lower()
            all_text += " " + " ".join(d.text for d in rsa.descriptions).lower()
            assert "mobile" not in all_text, f"'mobile' found in '{service_key}'"
            assert "roadside" not in all_text, f"'roadside' found in '{service_key}'"

    def test_rsa_to_dict_structure(self):
        rsa = self.gen.generate_for_service("engine")
        d = rsa.to_dict()
        assert "headlines" in d
        assert "descriptions" in d
        assert "validation" in d
        assert isinstance(d["headlines"], list)
        assert isinstance(d["descriptions"], list)
        assert "valid" in d["validation"]
