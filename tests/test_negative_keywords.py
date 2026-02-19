"""Tests for the Negative Keyword Engine."""
import pytest
from backend.services.negative_keywords import NegativeKeywordEngine, NEGATIVE_LIBRARY


class TestNegativeKeywordEngine:
    def setup_method(self):
        self.engine = NegativeKeywordEngine(customer_id=None)

    def test_generates_suggestions(self):
        suggestions = self.engine.generate_suggestions(check_against_search_terms=False)
        assert len(suggestions) > 0

    def test_all_categories_present(self):
        suggestions = self.engine.generate_suggestions(check_against_search_terms=False)
        categories = {s.category for s in suggestions}
        expected = {"diy", "job_seeker", "parts_shopper", "rental", "wrong_trailer"}
        assert expected.issubset(categories)

    def test_category_filter_works(self):
        suggestions = self.engine.generate_suggestions(
            categories=["diy"], check_against_search_terms=False
        )
        assert all(s.category == "diy" for s in suggestions)
        assert len(suggestions) > 0

    def test_diy_keywords_present(self):
        suggestions = self.engine.generate_suggestions(
            categories=["diy"], check_against_search_terms=False
        )
        kws = [s.keyword for s in suggestions]
        assert "how to" in kws
        assert "tutorial" in kws
        assert "youtube" in kws

    def test_job_seeker_keywords_present(self):
        suggestions = self.engine.generate_suggestions(
            categories=["job_seeker"], check_against_search_terms=False
        )
        kws = [s.keyword for s in suggestions]
        assert "jobs" in kws
        assert "hiring" in kws

    def test_wrong_trailer_keywords_present(self):
        suggestions = self.engine.generate_suggestions(
            categories=["wrong_trailer"], check_against_search_terms=False
        )
        kws = [s.keyword for s in suggestions]
        assert "rv repair" in kws or any("rv" in k for k in kws)

    def test_would_block_exact_match(self):
        blocked = self.engine._would_block("jobs", "EXACT", "jobs")
        assert blocked is True

    def test_would_block_phrase_match(self):
        blocked = self.engine._would_block("how to", "PHRASE", "how to fix truck engine")
        assert blocked is True

    def test_phrase_negative_does_not_block_unrelated(self):
        blocked = self.engine._would_block("how to", "PHRASE", "truck engine repair near me")
        assert blocked is False

    def test_exact_negative_does_not_block_partial(self):
        blocked = self.engine._would_block("jobs", "EXACT", "truck repair jobs")
        assert blocked is False  # EXACT requires full match

    def test_format_for_display_structure(self):
        suggestions = self.engine.generate_suggestions(
            categories=["diy"], check_against_search_terms=False
        )
        display = self.engine.format_for_display(suggestions)
        assert len(display) > 0
        for item in display:
            assert "keyword" in item
            assert "match_type" in item
            assert "category" in item
            assert "reason" in item
            assert "risk" in item

    def test_get_categories_returns_all(self):
        categories = self.engine.get_categories()
        assert "diy" in categories
        assert "job_seeker" in categories
        assert "parts_shopper" in categories
        assert "rental" in categories
        assert "wrong_trailer" in categories
        assert "light_duty" in categories

    def test_build_change_plan_operations(self):
        suggestions = self.engine.generate_suggestions(
            categories=["diy"], check_against_search_terms=False
        )[:3]
        ops = self.engine.build_change_plan_operations(suggestions, campaign_id="123456")
        assert len(ops) == 3
        for op in ops:
            assert op["type"] == "campaign_criterion_mutate"
            assert op["fields"]["negative"] is True
            assert "keyword" in op["fields"]

    def test_library_has_required_fields(self):
        """Every entry in NEGATIVE_LIBRARY must have the right tuple shape."""
        for entry in NEGATIVE_LIBRARY:
            assert len(entry) == 5, f"Entry {entry[0]} missing fields"
            keyword, match_type, category, reason, examples = entry
            assert match_type in ("EXACT", "PHRASE", "BROAD")
            assert isinstance(examples, list)
            assert len(examples) > 0

    def test_no_empty_keywords_in_library(self):
        for entry in NEGATIVE_LIBRARY:
            assert entry[0].strip() != "", "Empty keyword in library"
