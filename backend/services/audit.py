"""
Audit Engine — produces an Audit Score + prioritized findings for Angels Truck Care.

Categories:
  1. Tracking & Calls
  2. Targeting & Scheduling
  3. Structure & Keyword Intent
  4. Wasted Spend Control
  5. Ads & Assets Quality
  6. Budgets & Bidding
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Optional

from sqlmodel import Session, select

from backend.config import get_settings, OFFERED_SERVICES
from backend.database import engine
from backend.models.campaign import Campaign, AdGroup
from backend.models.keyword import Keyword, NegativeKeyword, SearchTerm
from backend.models.ad import Ad
from backend.models.asset import Asset
from backend.models.conversion import ConversionAction
from backend.models.change_plan import AuditSnapshot

logger = logging.getLogger(__name__)

# ── Service category intent buckets (for campaign structure audit) ──────────
INTENT_BUCKETS = {
    "preventative_maintenance": [
        "preventative maintenance", "preventive maintenance", "truck maintenance",
        "oil change truck", "fleet maintenance", "PM service",
    ],
    "diagnostics": [
        "check engine", "diagnostic", "obd", "oem diagnostic", "software diagnostic",
        "paccar diagnostic", "mack diagnostic", "volvo diagnostic", "detroit diesel",
        "engine light", "fault code",
    ],
    "electrical": [
        "electrical repair", "truck electrical", "wiring repair", "alternator",
        "starter repair truck", "battery truck",
    ],
    "engine": [
        "engine repair", "engine service", "engine overhaul", "engine rebuild",
        "semi engine", "diesel engine repair",
    ],
    "transmission": [
        "transmission repair", "transmission service", "gearbox", "clutch repair truck",
    ],
    "alignment": [
        "truck alignment", "semi alignment", "wheel alignment truck", "trailer alignment",
    ],
    "ac_service": [
        "truck ac", "semi ac", "air conditioning truck", "hvac truck", "ac repair truck",
    ],
    "tires": [
        "truck tires", "semi tires", "commercial tires", "18 wheeler tires",
        "flat tire truck", "tire repair truck",
    ],
    "paint_body": [
        "truck paint", "body work truck", "collision repair truck", "paint booth",
    ],
    "customization": [
        "truck customization", "custom truck", "truck accessories", "truck upgrade",
    ],
}

# ── Bidding recommendation thresholds ─────────────────────────────────────
MIN_CONVERSIONS_FOR_MAX_CONV = 30  # last 30 days before switching from Max Clicks


@dataclass
class AuditFinding:
    category: str
    title: str
    why_it_matters: str
    how_to_fix: str
    expected_impact: str
    risk_level: str  # LOW | MEDIUM | HIGH
    score_impact: float  # negative number (deduction)
    recommendation_priority: str  # quick_win | medium | advanced
    data_snapshot: dict = field(default_factory=dict)


@dataclass
class AuditResult:
    customer_id: str
    audit_date: str
    score: float  # 0–100
    findings: list[AuditFinding]
    category_scores: dict[str, float]
    summary: dict

    def to_dict(self) -> dict:
        return {
            "customer_id": self.customer_id,
            "audit_date": self.audit_date,
            "score": round(self.score, 1),
            "category_scores": {k: round(v, 1) for k, v in self.category_scores.items()},
            "findings": [
                {
                    "category": f.category,
                    "title": f.title,
                    "why_it_matters": f.why_it_matters,
                    "how_to_fix": f.how_to_fix,
                    "expected_impact": f.expected_impact,
                    "risk_level": f.risk_level,
                    "score_impact": f.score_impact,
                    "priority": f.recommendation_priority,
                    "data": f.data_snapshot,
                }
                for f in self.findings
            ],
            "summary": self.summary,
        }


class AuditEngine:
    """Run full account audit against rules and data in SQLite."""

    # Category weights (must sum to 100)
    WEIGHTS = {
        "tracking_calls": 25,
        "targeting_scheduling": 20,
        "structure_keywords": 20,
        "wasted_spend": 15,
        "ads_assets": 12,
        "budgets_bidding": 8,
    }

    def __init__(self, customer_id: str | None = None, settings=None):
        self.settings = settings or get_settings()
        self.customer_id = customer_id or self.settings.google_ads_customer_id
        self.findings: list[AuditFinding] = []

    def run(self) -> AuditResult:
        self.findings = []
        with Session(engine) as session:
            campaigns = list(session.exec(
                select(Campaign).where(Campaign.customer_id == self.customer_id)
            ).all())
            ad_groups = list(session.exec(
                select(AdGroup).where(AdGroup.customer_id == self.customer_id)
            ).all())
            keywords = list(session.exec(
                select(Keyword).where(Keyword.customer_id == self.customer_id)
            ).all())
            negatives = list(session.exec(
                select(NegativeKeyword).where(NegativeKeyword.customer_id == self.customer_id)
            ).all())
            search_terms = list(session.exec(
                select(SearchTerm).where(SearchTerm.customer_id == self.customer_id)
            ).all())
            ads = list(session.exec(
                select(Ad).where(Ad.customer_id == self.customer_id)
            ).all())
            assets = list(session.exec(
                select(Asset).where(Asset.customer_id == self.customer_id)
            ).all())
            conversions = list(session.exec(
                select(ConversionAction).where(ConversionAction.customer_id == self.customer_id)
            ).all())

        # ── Run each category ────────────────────────────────────────────────
        cat_deductions: dict[str, float] = {k: 0.0 for k in self.WEIGHTS}

        self._audit_tracking_calls(conversions, assets, campaigns, cat_deductions)
        self._audit_targeting_scheduling(campaigns, cat_deductions)
        self._audit_structure_keywords(campaigns, ad_groups, keywords, cat_deductions)
        self._audit_wasted_spend(negatives, search_terms, keywords, cat_deductions)
        self._audit_ads_assets(ads, assets, cat_deductions)
        self._audit_budgets_bidding(campaigns, conversions, cat_deductions)

        # ── Calculate scores ──────────────────────────────────────────────────
        category_scores: dict[str, float] = {}
        total = 0.0
        for cat, weight in self.WEIGHTS.items():
            deduction = min(cat_deductions[cat], weight)  # cap at full weight
            score = weight - deduction
            category_scores[cat] = (score / weight) * 100 if weight else 100.0
            total += score
        final_score = total  # already out of 100

        result = AuditResult(
            customer_id=self.customer_id,
            audit_date=date.today().isoformat(),
            score=final_score,
            findings=sorted(self.findings, key=lambda f: abs(f.score_impact), reverse=True),
            category_scores=category_scores,
            summary=self._build_summary(final_score, campaigns, ads, conversions),
        )
        self._save_snapshot(result)
        return result

    # ── Category audits ──────────────────────────────────────────────────────

    def _audit_tracking_calls(
        self,
        conversions: list[ConversionAction],
        assets: list[Asset],
        campaigns: list[Campaign],
        deductions: dict,
    ) -> None:
        cat = "tracking_calls"

        # 1. Call conversion action present?
        call_conversions = [
            c for c in conversions
            if "PHONE_CALL" in (c.type or "").upper() or "CALL" in (c.name or "").upper()
        ]
        if not call_conversions:
            self.findings.append(AuditFinding(
                category=cat,
                title="No 'Calls from Ads' conversion action found",
                why_it_matters=(
                    "Without a call conversion action, Google can't optimize for phone calls — "
                    "your primary revenue driver. Max Conversions bidding is blind."
                ),
                how_to_fix=(
                    "1. In Google Ads → Tools → Conversions → + New → Phone Calls → "
                    "'Calls from ads using a Google forwarding number'.\n"
                    "2. Link it to your campaigns and set as primary goal."
                ),
                expected_impact="HIGH — enables call-optimized bidding and accurate ROI tracking.",
                risk_level="HIGH",
                score_impact=-12.0,
                recommendation_priority="quick_win",
            ))
            deductions[cat] += 12.0
        else:
            # Check primary_for_goal
            primary_call = any(c.primary_for_goal for c in call_conversions)
            if not primary_call:
                self.findings.append(AuditFinding(
                    category=cat,
                    title="Call conversion exists but is not set as primary goal",
                    why_it_matters="Google's Smart Bidding ignores conversions not marked as primary.",
                    how_to_fix=(
                        "In Conversions → select your call conversion → Edit → "
                        "check 'Include in Conversions' and set as primary."
                    ),
                    expected_impact="MEDIUM — Smart Bidding will now optimize for calls.",
                    risk_level="MEDIUM",
                    score_impact=-5.0,
                    recommendation_priority="quick_win",
                    data_snapshot={"call_conversion_names": [c.name for c in call_conversions]},
                ))
                deductions[cat] += 5.0

        # 2. Call asset present?
        call_assets = [a for a in assets if a.asset_type == "CALL"]
        if not call_assets:
            self.findings.append(AuditFinding(
                category=cat,
                title="No call asset (phone extension) attached",
                why_it_matters=(
                    "Call assets show your phone number directly in the ad. "
                    "Missing this is a significant missed call opportunity, "
                    "especially on mobile."
                ),
                how_to_fix=(
                    f"1. Add Call asset: (773) 675-7367 at the account level.\n"
                    "2. Enable call reporting to track calls from the asset.\n"
                    "3. Set schedule: Mon–Fri 7 AM–6 PM CT."
                ),
                expected_impact="HIGH — typically increases call volume 15–30%.",
                risk_level="HIGH",
                score_impact=-8.0,
                recommendation_priority="quick_win",
            ))
            deductions[cat] += 8.0
        else:
            # Check phone number consistency
            expected = self.settings.business_phone.replace(" ", "").replace("-", "").replace("(", "").replace(")", "")
            for ca in call_assets:
                if ca.phone_number:
                    clean = ca.phone_number.replace(" ", "").replace("-", "").replace("(", "").replace(")", "")
                    if expected not in clean and clean not in expected:
                        self.findings.append(AuditFinding(
                            category=cat,
                            title="Call asset phone number mismatch",
                            why_it_matters=(
                                f"Call asset has '{ca.phone_number}' but business phone is "
                                f"'{self.settings.business_phone}'. Wrong number wastes calls."
                            ),
                            how_to_fix="Update or remove the incorrect call asset.",
                            expected_impact="HIGH — stops sending callers to wrong number.",
                            risk_level="HIGH",
                            score_impact=-6.0,
                            recommendation_priority="quick_win",
                            data_snapshot={"asset_phone": ca.phone_number, "expected": self.settings.business_phone},
                        ))
                        deductions[cat] += 6.0

    def _audit_targeting_scheduling(
        self,
        campaigns: list[Campaign],
        deductions: dict,
    ) -> None:
        cat = "targeting_scheduling"
        biz_start = self.settings.business_hours_start
        biz_end = self.settings.business_hours_end
        biz_days = set(self.settings.business_day_list)

        for campaign in campaigns:
            if not campaign.ad_schedule_json or campaign.ad_schedule_json == "[]":
                self.findings.append(AuditFinding(
                    category=cat,
                    title=f"No ad schedule set — '{campaign.name}'",
                    why_it_matters=(
                        "Ads running 24/7 waste budget nights/weekends when shop is closed. "
                        "Callers get no answer → negative experience → wasted spend."
                    ),
                    how_to_fix=(
                        "Set ad schedule: Mon–Fri 7:00 AM–6:00 PM (America/Chicago). "
                        "Consider +10–20% bid adjustment on peak hours (8 AM–5 PM)."
                    ),
                    expected_impact="MEDIUM — 20–40% budget efficiency improvement.",
                    risk_level="MEDIUM",
                    score_impact=-4.0,
                    recommendation_priority="quick_win",
                    data_snapshot={"campaign": campaign.name},
                ))
                deductions[cat] += 4.0
            else:
                schedule = json.loads(campaign.ad_schedule_json)
                for entry in schedule:
                    day = entry.get("day_of_week", "").upper()
                    if day and day not in biz_days:
                        self.findings.append(AuditFinding(
                            category=cat,
                            title=f"Schedule includes {day} (shop closed) — '{campaign.name}'",
                            why_it_matters="Spending budget when shop is closed → no one answers calls.",
                            how_to_fix=f"Remove {day} from ad schedule or set bid adj to -100%.",
                            expected_impact="LOW-MEDIUM — stops weekend/off-day waste.",
                            risk_level="LOW",
                            score_impact=-2.0,
                            recommendation_priority="quick_win",
                            data_snapshot={"campaign": campaign.name, "day": day},
                        ))
                        deductions[cat] += 2.0
                        break

            # Location check
            locations = json.loads(campaign.location_ids or "[]")
            if not locations:
                self.findings.append(AuditFinding(
                    category=cat,
                    title=f"No location targeting — '{campaign.name}'",
                    why_it_matters=(
                        "Without location targeting, ads may show nationwide. "
                        "Angels Truck Care serves Crestwood and the Chicago south suburbs — "
                        "not drivers in California."
                    ),
                    how_to_fix=(
                        "Add location targeting: Crestwood IL + 20–30mi radius, "
                        "or nearby cities: Chicago, Orland Park, Tinley Park, Joliet, Bolingbrook. "
                        "Set 'People in targeted locations' (not 'interested in')."
                    ),
                    expected_impact="HIGH — stops spending on irrelevant geographies.",
                    risk_level="HIGH",
                    score_impact=-5.0,
                    recommendation_priority="quick_win",
                    data_snapshot={"campaign": campaign.name},
                ))
                deductions[cat] += 5.0

    def _audit_structure_keywords(
        self,
        campaigns: list[Campaign],
        ad_groups: list[AdGroup],
        keywords: list[Keyword],
        deductions: dict,
    ) -> None:
        cat = "structure_keywords"

        if not campaigns:
            self.findings.append(AuditFinding(
                category=cat,
                title="No campaigns found in account",
                why_it_matters="Account appears to have no active campaigns. Ads are not running.",
                how_to_fix="Create campaigns for each service category (see Change Plan generator).",
                expected_impact="CRITICAL — no campaigns = no impressions = no calls.",
                risk_level="HIGH",
                score_impact=-15.0,
                recommendation_priority="medium",
            ))
            deductions[cat] += 15.0
            return

        # Check for broad match keywords without approval
        broad_kws = [k for k in keywords if k.match_type == "BROAD"]
        if broad_kws:
            self.findings.append(AuditFinding(
                category=cat,
                title=f"{len(broad_kws)} broad match keyword(s) — review for wasted spend",
                why_it_matters=(
                    "Broad match triggers ads for loosely related queries. "
                    "Without extensive negatives, this drives irrelevant traffic. "
                    "Start with Exact/Phrase."
                ),
                how_to_fix=(
                    "1. Review search term report for each broad keyword.\n"
                    "2. Convert high-waste broads to Phrase or Exact.\n"
                    "3. Only keep Broad if using Smart Bidding with strong conversion data."
                ),
                expected_impact="MEDIUM — reduces irrelevant clicks / wasted spend.",
                risk_level="MEDIUM",
                score_impact=-3.0,
                recommendation_priority="medium",
                data_snapshot={"broad_keywords": [k.text for k in broad_kws[:10]]},
            ))
            deductions[cat] += 3.0

        # Check for low keyword count (thin ad groups)
        ag_kw_counts: dict[str, int] = {}
        for kw in keywords:
            ag_kw_counts[kw.ad_group_id] = ag_kw_counts.get(kw.ad_group_id, 0) + 1

        thin_ag = [
            ag for ag in ad_groups
            if ag_kw_counts.get(ag.ad_group_id, 0) == 0
        ]
        if thin_ag:
            self.findings.append(AuditFinding(
                category=cat,
                title=f"{len(thin_ag)} ad group(s) with no keywords",
                why_it_matters="Empty ad groups can't trigger ads. Budget allocated here is wasted.",
                how_to_fix="Add relevant keywords or pause/remove empty ad groups.",
                expected_impact="LOW-MEDIUM — fixes ad eligibility.",
                risk_level="LOW",
                score_impact=-2.0,
                recommendation_priority="medium",
                data_snapshot={"empty_ad_groups": [ag.name for ag in thin_ag[:10]]},
            ))
            deductions[cat] += 2.0

        # Campaign intent coverage check
        all_kw_text = " ".join(k.text.lower() for k in keywords)
        missing_buckets = []
        for bucket, terms in INTENT_BUCKETS.items():
            covered = any(t.lower() in all_kw_text for t in terms)
            if not covered:
                missing_buckets.append(bucket)

        if missing_buckets:
            bucket_str = ", ".join(missing_buckets[:5])
            self.findings.append(AuditFinding(
                category=cat,
                title=f"Missing keyword coverage for: {bucket_str}",
                why_it_matters=(
                    "These service categories have no keywords — zero chance of showing ads "
                    "for these intents. Each is a potential call missed."
                ),
                how_to_fix=(
                    "Use the Change Plan generator to create campaigns/ad groups "
                    "for missing service categories with recommended starter keywords."
                ),
                expected_impact="HIGH — adds coverage for untapped service demand.",
                risk_level="LOW",
                score_impact=-4.0,
                recommendation_priority="medium",
                data_snapshot={"missing_buckets": missing_buckets},
            ))
            deductions[cat] += 4.0

    def _audit_wasted_spend(
        self,
        negatives: list[NegativeKeyword],
        search_terms: list[SearchTerm],
        keywords: list[Keyword],
        deductions: dict,
    ) -> None:
        cat = "wasted_spend"

        neg_texts = {n.text.lower() for n in negatives}

        # Essential negative categories
        essential_negatives = {
            "diy": ["how to", "tutorial", "diy", "youtube", "diagram", "pdf", "instructions"],
            "job_seekers": ["jobs", "hiring", "salary", "career", "apprentice", "mechanic job"],
            "parts": ["parts", "part number", "for sale", "ebay", "amazon", "autozone", "napa"],
            "rentals": ["rental", "rent a truck", "lease a truck", "uhaul"],
            "light_duty": ["car repair", "honda repair", "toyota repair", "auto repair", "sedan"],
            "wrong_trailer": ["rv repair", "camper repair", "boat trailer", "utility trailer", "hitch install", "tow bar", "harbor freight"],
        }

        missing_categories = []
        for cat_name, phrases in essential_negatives.items():
            has_coverage = any(
                any(phrase in neg for neg in neg_texts)
                for phrase in phrases
            )
            if not has_coverage:
                missing_categories.append(cat_name)

        if missing_categories:
            self.findings.append(AuditFinding(
                category=cat,
                title=f"Missing negative keyword categories: {', '.join(missing_categories)}",
                why_it_matters=(
                    "Without these negatives, budget is wasted on DIY seekers, job hunters, "
                    "parts shoppers, and wrong-vehicle types — none of whom will call for service."
                ),
                how_to_fix=(
                    "Use the Negative Keyword Engine to generate a full negative list. "
                    "Review which queries they block before applying."
                ),
                expected_impact="HIGH — commonly recovers 15–30% of wasted spend.",
                risk_level="LOW",
                score_impact=-8.0,
                recommendation_priority="quick_win",
                data_snapshot={"missing_negative_categories": missing_categories},
            ))
            deductions[cat] += 8.0

        # Search terms analysis — find high-cost zero-conversion terms
        wasted_terms = [
            st for st in search_terms
            if st.cost_micros > 500_000 and st.conversions == 0  # >$0.50 and no conversions
        ]
        if wasted_terms:
            total_wasted = sum(st.cost_micros for st in wasted_terms) / 1_000_000
            self.findings.append(AuditFinding(
                category=cat,
                title=f"{len(wasted_terms)} search terms with spend but zero conversions",
                why_it_matters=(
                    f"${total_wasted:.2f} spent on these terms with no calls generated. "
                    "These are prime negative keyword candidates."
                ),
                how_to_fix=(
                    "1. Review each term below.\n"
                    "2. Add irrelevant ones as negatives.\n"
                    "3. For relevant terms, improve ad copy or landing page."
                ),
                expected_impact="MEDIUM — recovers wasted budget for better-performing terms.",
                risk_level="LOW",
                score_impact=-4.0,
                recommendation_priority="quick_win",
                data_snapshot={
                    "total_wasted_usd": round(total_wasted, 2),
                    "top_wasted_terms": [
                        {"term": st.search_term, "spend": round(st.cost_micros / 1_000_000, 2)}
                        for st in sorted(wasted_terms, key=lambda x: x.cost_micros, reverse=True)[:10]
                    ],
                },
            ))
            deductions[cat] += 4.0

    def _audit_ads_assets(
        self,
        ads: list[Ad],
        assets: list[Asset],
        deductions: dict,
    ) -> None:
        cat = "ads_assets"

        # RSA count
        if not ads:
            self.findings.append(AuditFinding(
                category=cat,
                title="No responsive search ads (RSAs) found",
                why_it_matters="Without ads, account cannot serve. All structure work is irrelevant.",
                how_to_fix="Use RSA Generator to create optimized ads for each ad group.",
                expected_impact="CRITICAL — no ads = no impressions = no calls.",
                risk_level="HIGH",
                score_impact=-8.0,
                recommendation_priority="medium",
            ))
            deductions[cat] += 8.0
        else:
            # Check for poor/no ad strength
            poor_ads = [a for a in ads if a.strength in ("POOR", "NO_ADS", "")]
            if poor_ads:
                self.findings.append(AuditFinding(
                    category=cat,
                    title=f"{len(poor_ads)} RSA(s) with Poor or unknown ad strength",
                    why_it_matters=(
                        "Poor ad strength = fewer assets served = lower CTR. "
                        "Google rewards high-strength RSAs with better auction positioning."
                    ),
                    how_to_fix=(
                        "1. Add more unique headlines (aim for 15).\n"
                        "2. Ensure headlines don't repeat the same message.\n"
                        "3. Use RSA Generator to create optimized copy."
                    ),
                    expected_impact="MEDIUM — can improve CTR 5–20%.",
                    risk_level="LOW",
                    score_impact=-3.0,
                    recommendation_priority="medium",
                    data_snapshot={"poor_ad_ids": [a.ad_id for a in poor_ads[:5]]},
                ))
                deductions[cat] += 3.0

            # Disapproved ads
            disapproved = [a for a in ads if "DISAPPROVED" in (a.policy_summary or "").upper()]
            if disapproved:
                self.findings.append(AuditFinding(
                    category=cat,
                    title=f"{len(disapproved)} disapproved RSA(s)",
                    why_it_matters="Disapproved ads don't run. Revenue lost until fixed.",
                    how_to_fix=(
                        "Review disapproval reasons in Google Ads → Ads & Assets. "
                        "Edit policy-violating content and resubmit."
                    ),
                    expected_impact="HIGH — immediately restores ad serving.",
                    risk_level="HIGH",
                    score_impact=-4.0,
                    recommendation_priority="quick_win",
                    data_snapshot={"disapproved_ads": [a.ad_id for a in disapproved]},
                ))
                deductions[cat] += 4.0

        # Asset checks
        callout_assets = [a for a in assets if a.asset_type == "CALLOUT"]
        if not callout_assets:
            self.findings.append(AuditFinding(
                category=cat,
                title="No callout assets attached",
                why_it_matters="Callouts add free text lines to your ad, increasing CTR and trust signals.",
                how_to_fix="Add callout assets: 'OEM Diagnostics', 'Fleet Service', 'Tires Available', etc.",
                expected_impact="LOW-MEDIUM — extends ad real estate at no extra cost.",
                risk_level="LOW",
                score_impact=-1.0,
                recommendation_priority="quick_win",
            ))
            deductions[cat] += 1.0

        sitelink_assets = [a for a in assets if a.asset_type == "SITELINK"]
        if not sitelink_assets:
            self.findings.append(AuditFinding(
                category=cat,
                title="No sitelink assets",
                why_it_matters=(
                    "Sitelinks dramatically expand ad size and direct users to specific services. "
                    "Missing them reduces CTR by 10–20%."
                ),
                how_to_fix=(
                    "Add sitelinks: Services, Diagnostics, Tires, Alignment, Contact/Call. "
                    "Use Asset Generator for pre-built options."
                ),
                expected_impact="MEDIUM — increases ad visibility and CTR.",
                risk_level="LOW",
                score_impact=-2.0,
                recommendation_priority="quick_win",
            ))
            deductions[cat] += 2.0

    def _audit_budgets_bidding(
        self,
        campaigns: list[Campaign],
        conversions: list[ConversionAction],
        deductions: dict,
    ) -> None:
        cat = "budgets_bidding"

        call_conversions = [c for c in conversions if "PHONE_CALL" in (c.type or "").upper()]
        has_call_tracking = bool(call_conversions)

        for campaign in campaigns:
            bidding = campaign.bidding_strategy_type or ""

            # Recommend Max Conversions only when call tracking is set up
            if "MAX_CONVERSIONS" in bidding.upper() and not has_call_tracking:
                self.findings.append(AuditFinding(
                    category=cat,
                    title=f"Max Conversions bidding with no call conversion — '{campaign.name}'",
                    why_it_matters=(
                        "Max Conversions with no tracked conversions makes Google optimize for "
                        "ghost goals. This is worse than manual CPC."
                    ),
                    how_to_fix=(
                        "1. Set up 'Calls from ads' conversion action first.\n"
                        "2. Temporarily switch to Max Clicks with CPC cap while building data."
                    ),
                    expected_impact="HIGH — prevents wasted Smart Bidding cycles.",
                    risk_level="HIGH",
                    score_impact=-4.0,
                    recommendation_priority="quick_win",
                    data_snapshot={"campaign": campaign.name, "bidding": bidding},
                ))
                deductions[cat] += 4.0

            # Very low budget warning
            if campaign.budget_micros and campaign.budget_micros < 10_000_000:  # <$10/day
                self.findings.append(AuditFinding(
                    category=cat,
                    title=f"Daily budget <$10/day may limit impressions — '{campaign.name}'",
                    why_it_matters=(
                        "Very low budgets cause Google to throttle ads. "
                        "You may miss most of your target searches."
                    ),
                    how_to_fix=(
                        "Consider increasing budget to at least $20–30/day per campaign "
                        "to get meaningful data. Review after 2 weeks."
                    ),
                    expected_impact="MEDIUM — allows Google to serve ads more consistently.",
                    risk_level="LOW",
                    score_impact=-1.0,
                    recommendation_priority="medium",
                    data_snapshot={
                        "campaign": campaign.name,
                        "budget_usd": round((campaign.budget_micros or 0) / 1_000_000, 2),
                    },
                ))
                deductions[cat] += 1.0

    def _build_summary(
        self,
        score: float,
        campaigns: list,
        ads: list,
        conversions: list,
    ) -> dict:
        grade = (
            "A" if score >= 90 else
            "B" if score >= 75 else
            "C" if score >= 60 else
            "D" if score >= 45 else
            "F"
        )
        quick_wins = [f for f in self.findings if f.recommendation_priority == "quick_win"]
        return {
            "grade": grade,
            "score": round(score, 1),
            "total_findings": len(self.findings),
            "quick_wins": len(quick_wins),
            "campaigns_found": len(campaigns),
            "ads_found": len(ads),
            "call_conversions_found": len([c for c in conversions if "CALL" in (c.type or "").upper()]),
            "top_quick_win": quick_wins[0].title if quick_wins else "None",
        }

    def _save_snapshot(self, result: AuditResult) -> None:
        try:
            with Session(engine) as session:
                snap = AuditSnapshot(
                    customer_id=result.customer_id,
                    snapshot_date=result.audit_date,
                    audit_score=result.score,
                    findings_json=json.dumps([f.title for f in result.findings]),
                    summary_json=json.dumps(result.summary),
                )
                session.add(snap)
                session.commit()
        except Exception as e:
            logger.warning("Could not save audit snapshot: %s", e)
