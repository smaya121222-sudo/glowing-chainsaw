"""
LLM Service — Claude API integration with rules-only fallback.

If ANTHROPIC_API_KEY is not set, all LLM calls return deterministic
rules-based responses so the bot remains fully functional.
"""
from __future__ import annotations

import logging
from typing import Optional

from backend.config import get_settings, OFFERED_SERVICES

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are the Google Ads Copilot for Angels Truck Care, a commercial truck and trailer \
maintenance and repair shop at 4510 W 137th St, Crestwood, IL 60445. Phone: (773) 675-7367. \
Hours: Monday–Friday 7:00 AM–6:00 PM Central Time.

Services offered (ONLY these):
- Preventative Truck Maintenance
- Electrical Repairs
- Engine Service
- Transmission Service
- Paint & Body Work
- AC Service
- Alignment
- Software Diagnostics
- Advanced OEM Computer Diagnostics (Paccar, Mack, Volvo, Detroit 60 series, and more)
- Truck Customization
- Tires

PRIMARY GOAL: Get more qualified PHONE CALLS from fleet managers and owner-operators.

STRICT RULES:
1. Do NOT claim: 24/7, same-day, mobile, roadside, best, cheapest, #1, guaranteed, certified.
2. Do NOT mention services not listed above.
3. Always include location relevance (Crestwood / Chicago south suburbs).
4. NEVER auto-apply changes. Always output a Change Plan for user review.
5. Keep recommendations to 1-2 actionable steps.
6. Be direct, coach-like, and practical.
"""


class LLMService:
    """Wraps Claude API with graceful rules-only fallback."""

    def __init__(self, settings=None):
        self.settings = settings or get_settings()
        self._client = None

    def _get_client(self):
        if not self.settings.has_llm:
            return None
        if self._client is None:
            try:
                import anthropic
                self._client = anthropic.Anthropic(api_key=self.settings.anthropic_api_key)
            except ImportError:
                logger.warning("anthropic library not installed.")
        return self._client

    @property
    def mode(self) -> str:
        return "llm" if self.settings.has_llm else "rules_only"

    def chat(
        self,
        user_message: str,
        context: str = "",
        history: list[dict] | None = None,
    ) -> str:
        """
        Send a message and get a response.
        Falls back to rules-only if no API key.
        """
        client = self._get_client()
        if client is None:
            return self._rules_only_response(user_message, context)

        messages = list(history or [])
        if context:
            messages.append({
                "role": "user",
                "content": f"[Context]\n{context}\n\n[Question]\n{user_message}",
            })
        else:
            messages.append({"role": "user", "content": user_message})

        try:
            response = client.messages.create(
                model=self.settings.anthropic_model,
                max_tokens=2048,
                system=SYSTEM_PROMPT,
                messages=messages,
            )
            return response.content[0].text
        except Exception as e:
            logger.error("LLM call failed: %s — falling back to rules.", e)
            return self._rules_only_response(user_message, context)

    def interpret_audit_finding(self, finding: dict) -> str:
        """Get LLM explanation of an audit finding."""
        prompt = (
            f"Explain this Google Ads audit finding for Angels Truck Care in 2–3 plain English sentences. "
            f"Be practical and direct.\n\n"
            f"Finding: {finding.get('title')}\n"
            f"Why it matters: {finding.get('why_it_matters')}\n"
            f"Proposed fix: {finding.get('how_to_fix')}"
        )
        return self.chat(prompt)

    def suggest_negative_keywords(self, search_terms: list[str]) -> str:
        """Ask LLM to suggest negatives from a list of search terms."""
        terms_str = "\n".join(f"- {t}" for t in search_terms[:30])
        prompt = (
            f"Review these search terms from a commercial truck repair shop's Google Ads account. "
            f"Identify which should become negative keywords and explain why.\n\n"
            f"Search terms:\n{terms_str}\n\n"
            f"Group your suggestions by: DIY, Job seekers, Parts shoppers, Wrong vehicle, Other."
        )
        return self.chat(prompt)

    def improve_rsa_copy(self, current_headlines: list[str], service: str) -> str:
        """Ask LLM to improve RSA headlines."""
        headlines_str = "\n".join(f"{i+1}. {h}" for i, h in enumerate(current_headlines))
        prompt = (
            f"Improve these Google Ads RSA headlines for Angels Truck Care's {service} service. "
            f"Each headline must be ≤30 characters. Do not claim: 24/7, same-day, mobile, roadside, "
            f"best, cheapest, #1, guaranteed, certified. Include location cues where possible.\n\n"
            f"Current headlines:\n{headlines_str}\n\n"
            f"Return exactly 5 improved headlines, one per line, with character count in parentheses."
        )
        return self.chat(prompt)

    def weekly_report_narrative(self, metrics: dict) -> str:
        """Generate narrative for weekly performance report."""
        prompt = (
            f"Write a concise weekly Google Ads performance summary for Angels Truck Care. "
            f"2–3 paragraphs max. End with 3 actionable 'Next Steps' bullets.\n\n"
            f"Metrics:\n{metrics}"
        )
        return self.chat(prompt)

    def _rules_only_response(self, user_message: str, context: str = "") -> str:
        """
        Deterministic rules-only response when no LLM key is available.
        Routes to appropriate template based on message keywords.
        """
        msg = user_message.lower()

        if any(w in msg for w in ["audit", "score", "health"]):
            return self._rules_audit_tip()
        if any(w in msg for w in ["negative", "waste", "block"]):
            return self._rules_negative_tip()
        if any(w in msg for w in ["rsa", "headline", "ad copy", "write"]):
            return self._rules_rsa_tip()
        if any(w in msg for w in ["call", "phone", "conversion"]):
            return self._rules_call_tip()
        if any(w in msg for w in ["budget", "spend", "cost"]):
            return self._rules_budget_tip()
        if any(w in msg for w in ["report", "weekly", "performance"]):
            return self._rules_report_tip()
        if any(w in msg for w in ["help", "what", "how"]):
            return self._rules_help()

        return (
            "**[Rules-Only Mode]** — No LLM key configured.\n\n"
            "I can still help with:\n"
            "- `audit` — Run a full account audit\n"
            "- `negatives` — Generate negative keyword suggestions\n"
            "- `rsas` — Generate RSA ad copy for any service\n"
            "- `assets` — Generate call, callout, sitelink assets\n"
            "- `plan` — Build a change plan\n"
            "- `report` — Show performance report\n\n"
            "Add `ANTHROPIC_API_KEY` to `.env` for AI-powered analysis."
        )

    def _rules_audit_tip(self) -> str:
        return (
            "**Audit Quick Tips for Angels Truck Care:**\n\n"
            "1. **Call Conversion** — Ensure 'Calls from Ads' conversion action is active and marked Primary.\n"
            "2. **Call Asset** — (773) 675-7367 must be attached at account level.\n"
            "3. **Ad Schedule** — Limit to Mon–Fri 7 AM–6 PM to avoid waste when shop is closed.\n"
            "4. **Location** — Target Crestwood, IL + 20-mile radius. No statewide targeting.\n"
            "5. **Negatives** — Add DIY, job-seeker, parts-shopper, and RV/camper negatives.\n\n"
            "Run `audit` for your full scored report."
        )

    def _rules_negative_tip(self) -> str:
        return (
            "**Key Negative Keyword Categories:**\n\n"
            "- **DIY**: [how to], [tutorial], [diy], [youtube], [diagram], [pdf]\n"
            "- **Job seekers**: [jobs], [hiring], [salary], [career], [apprentice]\n"
            "- **Parts shoppers**: [parts], [for sale], [ebay], [amazon], [autozone]\n"
            "- **Rentals**: [rental], [rent a truck], [uhaul], [penske]\n"
            "- **Wrong trailer**: [rv repair], [camper], [boat trailer], [utility trailer]\n"
            "- **Light duty**: [car repair], [auto repair], [honda], [f150]\n\n"
            "Run `negatives` to see a full list with blocked query previews."
        )

    def _rules_rsa_tip(self) -> str:
        return (
            "**RSA Best Practices for Angels Truck Care:**\n\n"
            "- Use all 15 headline slots for maximum coverage.\n"
            "- Headlines: include service name, location cue (Crestwood/South Suburbs), and CTA.\n"
            "- Descriptions: include phone (773) 675-7367, hours Mon–Fri 7 AM–6 PM.\n"
            "- Avoid: '24/7', 'same-day', 'mobile', 'roadside', 'best', 'cheapest'.\n"
            "- Aim for Excellent ad strength before moving on.\n\n"
            "Run `rsas` to generate copy for any service category."
        )

    def _rules_call_tip(self) -> str:
        return (
            "**Phone Call Optimization Checklist:**\n\n"
            "1. Call conversion action: 'Calls from Ads' → set as Primary.\n"
            "2. Call asset: (773) 675-7367 at account level, schedule Mon–Fri 7 AM–6 PM.\n"
            "3. Call reporting: ON (tracks call duration).\n"
            "4. Mobile bid adjustment: +15–20% (calls skew mobile).\n"
            "5. Ad schedule: restrict to business hours (no point running ads when closed).\n"
            "6. Bidding: Max Clicks with CPC cap until 30+ calls tracked; then Max Conversions."
        )

    def _rules_budget_tip(self) -> str:
        return (
            "**Budget & Bidding Guidance:**\n\n"
            "- **<30 calls/month**: Use Max Clicks with CPC cap (~$5–8 for truck repair).\n"
            "- **30+ calls/month**: Switch to Max Conversions (targeting calls as primary).\n"
            "- **Budget increases**: System caps at +20% without explicit approval.\n"
            "- **Low budget warning**: <$10/day will throttle impressions significantly.\n"
            "- **Budget floor**: Aim for at least $20–30/day per active campaign.\n\n"
            "Any budget changes go through a Change Plan for your review."
        )

    def _rules_report_tip(self) -> str:
        return (
            "**Weekly Report Key Metrics:**\n\n"
            "| Metric | Target |\n"
            "|--------|--------|\n"
            "| CPC | <$8 for truck repair |\n"
            "| CTR | >3% for branded, >1.5% for generic |\n"
            "| Call conversion rate | >5% of clicks |\n"
            "| CPA (cost per call) | <$50 goal |\n\n"
            "Run `report` for your full weekly performance summary."
        )

    def _rules_help(self) -> str:
        return (
            "**Google Ads Copilot — Angels Truck Care**\n\n"
            "Available commands:\n"
            "- `audit` — Full account audit with score\n"
            "- `negatives` — Negative keyword suggestions\n"
            "- `rsas [service]` — Generate RSA ad copy\n"
            "- `assets` — Generate call, callout, sitelink assets\n"
            "- `plan` — Review pending change plans\n"
            "- `report` — Weekly performance report\n"
            "- `ingest` — Pull latest data from Google Ads\n"
            "- `setup` — Run setup wizard\n\n"
            "Safety: No changes are applied without your explicit **APPLY** confirmation."
        )
