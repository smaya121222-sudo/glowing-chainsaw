"""
Negative Keyword Engine for Angels Truck Care.

Produces reusable lists with explanations and shows what queries each would block.
Never blindly adds — always suggests with preview.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Optional

from sqlmodel import Session, select

from backend.database import engine
from backend.models.keyword import SearchTerm


@dataclass
class NegativeSuggestion:
    keyword: str
    match_type: str  # EXACT, PHRASE, BROAD
    category: str
    reason: str
    example_blocked_queries: list[str]
    would_block_current_terms: list[str] = field(default_factory=list)
    risk_of_blocking_good_traffic: str = "LOW"  # LOW | MEDIUM | HIGH


# ── Master negative library ──────────────────────────────────────────────────
# Format: (keyword, match_type, category, reason, example_queries_blocked)
NEGATIVE_LIBRARY: list[tuple] = [
    # ── DIY intent ──────────────────────────────────────────────────────────
    ("how to", "PHRASE", "diy", "DIY searchers won't pay for service", ["how to change truck oil", "how to fix truck AC"]),
    ("tutorial", "PHRASE", "diy", "Tutorial seekers want self-service info", ["truck transmission tutorial"]),
    ("diy", "PHRASE", "diy", "DIY seekers do their own work", ["diy truck engine repair"]),
    ("youtube", "PHRASE", "diy", "Looking for video guides, not a shop", ["youtube truck alignment"]),
    ("diagram", "PHRASE", "diy", "Electrical diagram searchers are troubleshooting themselves", ["truck wiring diagram"]),
    ("pdf", "PHRASE", "diy", "Looking for manuals/guides, not service", ["truck service pdf"]),
    ("instructions", "PHRASE", "diy", "Want step-by-step to do it themselves", ["transmission rebuild instructions"]),
    ("manual", "PHRASE", "diy", "Service manual seekers", ["detroit diesel manual", "paccar manual"]),
    ("forum", "PHRASE", "diy", "Seeking free advice from community", ["truck repair forum"]),

    # ── Job seekers ──────────────────────────────────────────────────────────
    ("jobs", "PHRASE", "job_seeker", "Searching for employment, not repairs", ["truck mechanic jobs", "diesel jobs near me"]),
    ("hiring", "PHRASE", "job_seeker", "Employment search", ["diesel shop hiring"]),
    ("salary", "PHRASE", "job_seeker", "Checking pay rates", ["diesel mechanic salary"]),
    ("career", "PHRASE", "job_seeker", "Career research, not repair need", ["truck mechanic career"]),
    ("apprentice", "PHRASE", "job_seeker", "Trade school applicants", ["diesel apprentice program"]),
    ("resume", "PHRASE", "job_seeker", "Job application research", ["truck mechanic resume"]),
    ("trade school", "PHRASE", "job_seeker", "Vocational training search", ["truck mechanic trade school"]),
    ("certification", "PHRASE", "job_seeker", "ASE cert seekers, not repair customers", ["diesel mechanic certification"]),

    # ── Parts-only shoppers ──────────────────────────────────────────────────
    ("parts", "PHRASE", "parts_shopper", "Parts buyers, not service customers", ["truck engine parts", "transmission parts"]),
    ("part number", "PHRASE", "parts_shopper", "Looking up OEM part numbers", ["paccar part number"]),
    ("for sale", "PHRASE", "parts_shopper", "Buying used parts/trucks", ["diesel engine for sale"]),
    ("ebay", "PHRASE", "parts_shopper", "Online parts marketplace", ["alternator ebay truck"]),
    ("amazon", "PHRASE", "parts_shopper", "Online parts marketplace", ["truck battery amazon"]),
    ("autozone", "PHRASE", "parts_shopper", "Retail auto parts", ["autozone truck parts"]),
    ("napa", "PHRASE", "parts_shopper", "Retail auto parts", ["napa truck filter"]),
    ("o'reilly", "PHRASE", "parts_shopper", "Retail auto parts chain", ["o reilly truck parts"]),
    ("advance auto", "PHRASE", "parts_shopper", "Retail auto parts", ["advance auto truck"]),
    ("rockauto", "PHRASE", "parts_shopper", "Online parts marketplace", ["rockauto diesel"]),
    ("buy", "PHRASE", "parts_shopper", "Product purchase intent, not repair", ["buy truck starter"]),
    ("wholesale", "PHRASE", "parts_shopper", "Wholesale parts buyers", ["wholesale truck parts"]),

    # ── Rental / lease ───────────────────────────────────────────────────────
    ("rental", "PHRASE", "rental", "Truck renters, not repair customers", ["truck rental near me"]),
    ("rent a truck", "PHRASE", "rental", "Looking to rent, not repair", ["rent a semi truck"]),
    ("lease a truck", "PHRASE", "rental", "Truck leasing, not repair", ["lease a semi truck"]),
    ("uhaul", "EXACT", "rental", "U-Haul brand — rental, not commercial truck repair", ["uhaul"]),
    ("penske", "PHRASE", "rental", "Penske rental, not repair", ["penske truck rental"]),
    ("ryder", "PHRASE", "rental", "Ryder rental search", ["ryder truck rental"]),

    # ── Light-duty / consumer auto (apply carefully) ─────────────────────────
    ("car repair", "PHRASE", "light_duty", "Personal vehicle repair — not commercial truck", ["car repair near me"]),
    ("auto repair", "PHRASE", "light_duty", "Generic auto repair — may be consumer not commercial", ["auto repair shop"]),
    ("honda", "PHRASE", "light_duty", "Consumer vehicle brand", ["honda repair"]),
    ("toyota", "PHRASE", "light_duty", "Consumer vehicle brand", ["toyota truck repair"]),
    ("ford f150", "PHRASE", "light_duty", "Light-duty pickup, not commercial semi", ["ford f150 repair"]),
    ("chevy silverado", "PHRASE", "light_duty", "Light-duty pickup, not commercial semi", ["silverado repair"]),
    ("pickup truck repair", "PHRASE", "light_duty", "Usually refers to light-duty pickups", ["pickup truck repair"]),
    ("oil change", "PHRASE", "light_duty", "Usually consumer vehicles; block unless relevant", ["quick oil change near me"]),

    # ── Wrong trailer / RV / consumer towing ────────────────────────────────
    ("rv repair", "PHRASE", "wrong_trailer", "RV service, not commercial truck", ["rv repair near me"]),
    ("camper repair", "PHRASE", "wrong_trailer", "Camper/RV service", ["camper repair shop"]),
    ("boat trailer", "PHRASE", "wrong_trailer", "Consumer boat trailers", ["boat trailer repair"]),
    ("utility trailer", "PHRASE", "wrong_trailer", "Small consumer trailers", ["utility trailer repair"]),
    ("horse trailer", "PHRASE", "wrong_trailer", "Specialty consumer trailer", ["horse trailer repair"]),
    ("hitch install", "PHRASE", "wrong_trailer", "Consumer hitch installation, not truck repair", ["hitch install near me"]),
    ("tow bar", "PHRASE", "wrong_trailer", "Consumer towing equipment", ["tow bar installation"]),
    ("harbor freight", "PHRASE", "wrong_trailer", "Discount tool store — wrong intent", ["harbor freight trailer"]),
    ("small trailer", "PHRASE", "wrong_trailer", "Consumer small trailers", ["small trailer repair"]),

    # ── Competitors (optional — review before adding) ───────────────────────
    # Uncomment after review:
    # ("pep boys", "PHRASE", "competitor", "Consumer auto chain — wrong market", ["pep boys truck"]),
    # ("midas", "PHRASE", "competitor", "Consumer auto chain", ["midas truck"]),
    # ("jiffy lube", "PHRASE", "competitor", "Consumer quick lube chain", ["jiffy lube truck"]),

    # ── Free / cheap intent ──────────────────────────────────────────────────
    ("free", "PHRASE", "price_intent", "Looking for free service/advice", ["free truck diagnostic", "free truck inspection"]),
    ("coupon", "PHRASE", "price_intent", "Coupon hunters may have very low intent", ["truck repair coupon"]),
    ("cheap", "PHRASE", "price_intent", "Price-sensitive shoppers may not match service level", ["cheap truck repair"]),
    ("lowest price", "PHRASE", "price_intent", "Extreme price shoppers", ["lowest price truck alignment"]),
]


class NegativeKeywordEngine:
    """Generate, preview, and manage negative keyword suggestions."""

    def __init__(self, customer_id: str | None = None):
        self.customer_id = customer_id

    def generate_suggestions(
        self,
        categories: list[str] | None = None,
        check_against_search_terms: bool = True,
    ) -> list[NegativeSuggestion]:
        """
        Generate negative keyword suggestions, optionally filtered by category.
        If check_against_search_terms=True, shows which current search terms would be blocked.
        """
        # Load current search terms for cross-referencing
        current_terms: list[str] = []
        if check_against_search_terms and self.customer_id:
            with Session(engine) as session:
                rows = session.exec(
                    select(SearchTerm.search_term).where(
                        SearchTerm.customer_id == self.customer_id
                    )
                ).all()
                current_terms = [r.lower() for r in rows]

        suggestions: list[NegativeSuggestion] = []
        for (kw, match_type, cat, reason, examples) in NEGATIVE_LIBRARY:
            if categories and cat not in categories:
                continue

            # Find which current search terms this negative would block
            would_block: list[str] = []
            if current_terms:
                for term in current_terms:
                    if self._would_block(kw, match_type, term):
                        would_block.append(term)

            suggestions.append(NegativeSuggestion(
                keyword=kw,
                match_type=match_type,
                category=cat,
                reason=reason,
                example_blocked_queries=examples,
                would_block_current_terms=would_block[:10],
                risk_of_blocking_good_traffic=self._assess_risk(kw, cat),
            ))

        return suggestions

    def _would_block(self, negative: str, match_type: str, query: str) -> bool:
        """Simulate if a negative keyword would block a search query."""
        neg_lower = negative.lower()
        query_lower = query.lower()
        if match_type == "EXACT":
            return query_lower == neg_lower
        elif match_type == "PHRASE":
            return neg_lower in query_lower
        else:  # BROAD — simplified check
            return all(word in query_lower for word in neg_lower.split())

    def _assess_risk(self, keyword: str, category: str) -> str:
        """Assess risk of blocking good traffic."""
        high_risk = {"light_duty", "price_intent"}
        medium_risk = {"parts_shopper", "rental"}
        if category in high_risk:
            return "MEDIUM"
        if category in medium_risk:
            return "LOW"
        return "LOW"

    def build_change_plan_operations(
        self,
        suggestions: list[NegativeSuggestion],
        campaign_id: str | None = None,
        list_name: str = "Copilot Auto-Negatives",
    ) -> list[dict]:
        """
        Build Google Ads API mutate operations for adding negative keywords.
        Returns operations list for a Change Plan (NOT applied automatically).
        """
        operations = []
        for s in suggestions:
            op: dict = {
                "type": "campaign_criterion_mutate",
                "action": "CREATE",
                "fields": {
                    "campaign": f"customers/{{customer_id}}/campaigns/{campaign_id or 'ALL'}",
                    "negative": True,
                    "keyword": {
                        "text": s.keyword,
                        "match_type": s.match_type,
                    },
                    "_meta": {
                        "category": s.category,
                        "reason": s.reason,
                        "would_block_terms": s.would_block_current_terms,
                    },
                },
            }
            operations.append(op)
        return operations

    def get_categories(self) -> list[str]:
        """Return all available negative keyword categories."""
        return list({entry[2] for entry in NEGATIVE_LIBRARY})

    def format_for_display(self, suggestions: list[NegativeSuggestion]) -> list[dict]:
        """Format suggestions for Rich table / CLI display."""
        result = []
        for s in suggestions:
            blocked_preview = (
                ", ".join(s.would_block_current_terms[:3])
                if s.would_block_current_terms
                else "No current search terms matched"
            )
            result.append({
                "keyword": s.keyword,
                "match_type": s.match_type,
                "category": s.category,
                "reason": s.reason,
                "would_block_sample": blocked_preview,
                "risk": s.risk_of_blocking_good_traffic,
            })
        return result
