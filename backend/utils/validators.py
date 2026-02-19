"""Validators for ad copy, character limits, and policy risk scanning."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from backend.config import (
    FORBIDDEN_CLAIMS,
    RSA_HEADLINE_MAX,
    RSA_DESCRIPTION_MAX,
    RSA_HEADLINE_COUNT_MAX,
    RSA_DESCRIPTION_COUNT_MAX,
    CALLOUT_MAX_CHARS,
    SITELINK_HEADLINE_MAX,
    SITELINK_DESCRIPTION_MAX,
    SNIPPET_MAX_CHARS,
)


@dataclass
class ValidationResult:
    valid: bool = True
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def add_error(self, msg: str) -> None:
        self.valid = False
        self.errors.append(msg)

    def add_warning(self, msg: str) -> None:
        self.warnings.append(msg)

    def merge(self, other: "ValidationResult") -> None:
        if not other.valid:
            self.valid = False
        self.errors.extend(other.errors)
        self.warnings.extend(other.warnings)


def validate_rsa(
    headlines: list[str],
    descriptions: list[str],
) -> ValidationResult:
    """Validate RSA headlines and descriptions for character limits and count."""
    result = ValidationResult()

    if not headlines:
        result.add_error("At least one headline is required.")
    if len(headlines) > RSA_HEADLINE_COUNT_MAX:
        result.add_error(
            f"Too many headlines: {len(headlines)} (max {RSA_HEADLINE_COUNT_MAX})."
        )
    for i, h in enumerate(headlines):
        stripped = h.strip()
        if len(stripped) > RSA_HEADLINE_MAX:
            result.add_error(
                f"Headline {i+1} too long: {len(stripped)} chars "
                f"(max {RSA_HEADLINE_MAX}): '{stripped[:40]}...'"
            )
        if not stripped:
            result.add_error(f"Headline {i+1} is empty.")

    if not descriptions:
        result.add_error("At least one description is required.")
    if len(descriptions) > RSA_DESCRIPTION_COUNT_MAX:
        result.add_error(
            f"Too many descriptions: {len(descriptions)} (max {RSA_DESCRIPTION_COUNT_MAX})."
        )
    for i, d in enumerate(descriptions):
        stripped = d.strip()
        if len(stripped) > RSA_DESCRIPTION_MAX:
            result.add_error(
                f"Description {i+1} too long: {len(stripped)} chars "
                f"(max {RSA_DESCRIPTION_MAX}): '{stripped[:60]}...'"
            )
        if not stripped:
            result.add_error(f"Description {i+1} is empty.")

    return result


def validate_callout(text: str) -> ValidationResult:
    result = ValidationResult()
    if len(text.strip()) > CALLOUT_MAX_CHARS:
        result.add_error(
            f"Callout too long: {len(text.strip())} chars (max {CALLOUT_MAX_CHARS}): '{text}'"
        )
    if not text.strip():
        result.add_error("Callout text is empty.")
    return result


def validate_sitelink(
    headline: str,
    description1: str = "",
    description2: str = "",
) -> ValidationResult:
    result = ValidationResult()
    if len(headline.strip()) > SITELINK_HEADLINE_MAX:
        result.add_error(
            f"Sitelink headline too long: {len(headline.strip())} chars "
            f"(max {SITELINK_HEADLINE_MAX}): '{headline}'"
        )
    if not headline.strip():
        result.add_error("Sitelink headline is empty.")
    if description1 and len(description1.strip()) > SITELINK_DESCRIPTION_MAX:
        result.add_error(
            f"Sitelink description1 too long: {len(description1.strip())} chars "
            f"(max {SITELINK_DESCRIPTION_MAX})"
        )
    if description2 and len(description2.strip()) > SITELINK_DESCRIPTION_MAX:
        result.add_error(
            f"Sitelink description2 too long: {len(description2.strip())} chars "
            f"(max {SITELINK_DESCRIPTION_MAX})"
        )
    return result


def scan_policy_risks(text: str) -> list[str]:
    """
    Scan text for forbidden claims or policy-risk phrases.
    Returns a list of flagged phrases found.
    """
    flagged: list[str] = []
    lower = text.lower()
    for claim in FORBIDDEN_CLAIMS:
        if claim.lower() in lower:
            flagged.append(claim)
    return flagged


def validate_ad_copy_policy(
    headlines: list[str],
    descriptions: list[str],
) -> ValidationResult:
    """Check all ad copy for policy-risk claims."""
    result = ValidationResult()
    all_text = " ".join(headlines + descriptions)
    flagged = scan_policy_risks(all_text)
    for flag in flagged:
        result.add_error(
            f"Policy risk — forbidden claim detected: '{flag}'. "
            "Remove or get explicit confirmation before using."
        )
    return result


def validate_phone_number(phone: str) -> ValidationResult:
    """Ensure phone number matches expected format."""
    result = ValidationResult()
    clean = re.sub(r"[\s\-().+]", "", phone)
    if not clean.isdigit() or len(clean) not in (10, 11):
        result.add_error(
            f"Phone number '{phone}' does not appear to be a valid US number."
        )
    return result


def validate_budget_change(
    current_budget_micros: int,
    proposed_budget_micros: int,
    max_increase_pct: float = 20.0,
) -> ValidationResult:
    """Guard against large budget increases."""
    result = ValidationResult()
    if current_budget_micros <= 0:
        return result
    change_pct = (
        (proposed_budget_micros - current_budget_micros) / current_budget_micros * 100
    )
    if change_pct > max_increase_pct:
        result.add_error(
            f"Budget increase of {change_pct:.1f}% exceeds the {max_increase_pct}% safety limit. "
            "Provide explicit approval to override."
        )
    elif change_pct > 0:
        result.add_warning(
            f"Budget increase of {change_pct:.1f}% proposed. "
            "Review before applying."
        )
    return result


def validate_schedule_vs_business_hours(
    schedule_entries: list[dict],
    business_hours_start: int = 7,
    business_hours_end: int = 18,
    business_days: list[str] | None = None,
) -> ValidationResult:
    """Check that ad schedules align with business hours."""
    result = ValidationResult()
    allowed_days = set(business_days or ["MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY"])

    for entry in schedule_entries:
        day = entry.get("day_of_week", "").upper()
        start_hr = entry.get("start_hour", 0)
        end_hr = entry.get("end_hour", 24)

        if day not in allowed_days:
            result.add_warning(
                f"Schedule includes {day} which is outside business days ({', '.join(allowed_days)})."
            )
        if start_hr < business_hours_start:
            result.add_warning(
                f"Schedule starts at {start_hr}:00 on {day}, before opening ({business_hours_start}:00)."
            )
        if end_hr > business_hours_end:
            result.add_warning(
                f"Schedule ends at {end_hr}:00 on {day}, after closing ({business_hours_end}:00)."
            )
    return result
