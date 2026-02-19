"""
Asset / Extension Generator for Angels Truck Care.

Generates:
- Call asset
- Location asset guidance
- Callout assets
- Sitelink assets
- Structured snippets
"""
from __future__ import annotations

from dataclasses import dataclass, field

from backend.config import get_settings, CALLOUT_MAX_CHARS, SITELINK_HEADLINE_MAX
from backend.utils.validators import (
    validate_callout, validate_sitelink, ValidationResult
)


@dataclass
class CallAsset:
    phone_number: str
    call_conversion_reporting_state: str = "REPORT_ALL_CONVERSIONS"
    schedule: list[dict] = field(default_factory=list)
    validation: ValidationResult = field(default_factory=ValidationResult)

    def to_dict(self) -> dict:
        return {
            "type": "CALL",
            "phone_number": self.phone_number,
            "call_conversion_reporting_state": self.call_conversion_reporting_state,
            "schedule": self.schedule,
        }

    def to_operation(self) -> dict:
        return {
            "type": "asset_mutate",
            "action": "CREATE",
            "fields": {
                "asset_type": "CALL",
                "call_asset": {
                    "phone_number": self.phone_number,
                    "call_conversion_reporting_state": self.call_conversion_reporting_state,
                    "ad_schedule_targets": self.schedule,
                },
                "_meta": {
                    "note": "Call asset for Angels Truck Care. Enable call reporting.",
                },
            },
        }


@dataclass
class CalloutAsset:
    text: str
    validation: ValidationResult = field(default_factory=ValidationResult)

    def __post_init__(self):
        self.validation = validate_callout(self.text)

    def to_dict(self) -> dict:
        return {"type": "CALLOUT", "text": self.text}

    def to_operation(self) -> dict:
        return {
            "type": "asset_mutate",
            "action": "CREATE",
            "fields": {
                "asset_type": "CALLOUT",
                "callout_asset": {"callout_text": self.text},
            },
        }


@dataclass
class SitelinkAsset:
    headline: str
    description1: str = ""
    description2: str = ""
    final_url: str = ""
    validation: ValidationResult = field(default_factory=ValidationResult)

    def __post_init__(self):
        self.validation = validate_sitelink(self.headline, self.description1, self.description2)

    def to_dict(self) -> dict:
        return {
            "type": "SITELINK",
            "headline": self.headline,
            "description1": self.description1,
            "description2": self.description2,
            "final_url": self.final_url,
        }

    def to_operation(self) -> dict:
        return {
            "type": "asset_mutate",
            "action": "CREATE",
            "fields": {
                "asset_type": "SITELINK",
                "sitelink_asset": {
                    "link_text": self.headline,
                    "description1": self.description1,
                    "description2": self.description2,
                    "final_urls": [self.final_url] if self.final_url else [],
                },
            },
        }


@dataclass
class StructuredSnippetAsset:
    header: str
    values: list[str]
    validation: ValidationResult = field(default_factory=ValidationResult)

    def to_dict(self) -> dict:
        return {"type": "STRUCTURED_SNIPPET", "header": self.header, "values": self.values}

    def to_operation(self) -> dict:
        return {
            "type": "asset_mutate",
            "action": "CREATE",
            "fields": {
                "asset_type": "STRUCTURED_SNIPPET",
                "structured_snippet_asset": {
                    "header": self.header,
                    "values": self.values,
                },
            },
        }


class AssetGenerator:
    """Generate all assets for Angels Truck Care."""

    def __init__(self, settings=None):
        self.settings = settings or get_settings()

    def generate_call_asset(self) -> CallAsset:
        """Generate call asset with business phone + Mon-Fri 7AM-6PM schedule."""
        schedule = []
        for day in ["MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY"]:
            schedule.append({
                "day_of_week": day,
                "start_hour": self.settings.business_hours_start,
                "start_minute": "ZERO",
                "end_hour": self.settings.business_hours_end,
                "end_minute": "ZERO",
            })
        return CallAsset(
            phone_number=self.settings.business_phone,
            call_conversion_reporting_state="REPORT_ALL_CONVERSIONS",
            schedule=schedule,
        )

    def generate_callouts(self) -> list[CalloutAsset]:
        """
        Generate callout assets. All verified under 25 chars.
        Honest and non-deceptive for Angels Truck Care.
        """
        texts = [
            "OEM Computer Diagnostics",   # 24 ✓
            "Fleet Service Available",     # 23 ✓
            "Tires Available",             # 16 ✓
            "Truck Alignment",             # 15 ✓
            "Mon–Fri 7 AM–6 PM",          # 18 ✓
            "Crestwood IL Location",       # 21 ✓
            "Transmission Specialists",    # 25 ✓
            "AC Service & Repair",         # 20 ✓
            "Diesel Engine Experts",       # 21 ✓
            "Paint & Body Service",        # 21 ✓
        ]
        return [CalloutAsset(text=t) for t in texts]

    def generate_sitelinks(self, base_url: str = "") -> list[SitelinkAsset]:
        """
        Generate sitelink assets.
        If no website exists, uses placeholder URLs with implementation guidance.
        """
        links = [
            SitelinkAsset(
                headline="Our Services",                          # 12 ✓
                description1="Full-service truck repair shop",    # 30 ✓
                description2="Crestwood, IL — Mon–Fri",          # 22 ✓
                final_url=f"{base_url}/services" if base_url else "",
            ),
            SitelinkAsset(
                headline="OEM Diagnostics",                       # 15 ✓
                description1="Paccar, Mack, Volvo, Detroit",     # 29 ✓
                description2="Advanced computer diagnostics",     # 29 ✓
                final_url=f"{base_url}/diagnostics" if base_url else "",
            ),
            SitelinkAsset(
                headline="Tires",                                  # 5 ✓
                description1="Commercial truck tires",            # 22 ✓
                description2="Semi & 18-wheeler tires",          # 22 ✓
                final_url=f"{base_url}/tires" if base_url else "",
            ),
            SitelinkAsset(
                headline="Truck Alignment",                        # 15 ✓
                description1="Precision truck alignment",         # 25 ✓
                description2="Reduces tire wear and fuel costs",  # 33 ✓ — wait, max 35 ✓
                final_url=f"{base_url}/alignment" if base_url else "",
            ),
            SitelinkAsset(
                headline="Contact & Call",                         # 14 ✓
                description1="Call (773) 675-7367",               # 20 ✓
                description2="Mon–Fri 7:00 AM – 6:00 PM",        # 26 ✓
                final_url=f"{base_url}/contact" if base_url else "",
            ),
            SitelinkAsset(
                headline="Fleet Service",                          # 13 ✓
                description1="Preventative maintenance programs",  # 34 ✓
                description2="Keep your fleet rolling",           # 22 ✓
                final_url=f"{base_url}/fleet" if base_url else "",
            ),
        ]
        return links

    def generate_structured_snippets(self) -> list[StructuredSnippetAsset]:
        """Generate structured snippets listing offered services."""
        return [
            StructuredSnippetAsset(
                header="Services",
                values=[
                    "Engine Service",
                    "Transmission Service",
                    "OEM Diagnostics",
                    "Electrical Repairs",
                    "Alignment",
                    "AC Service",
                    "Tires",
                    "Paint & Body",
                    "Truck Customization",
                ],
            )
        ]

    def generate_location_asset_guidance(self) -> dict:
        """Return guidance for setting up location asset (links to GBP)."""
        return {
            "type": "LOCATION",
            "guidance": (
                "To add a Location asset:\n"
                "1. Go to Google Ads → Campaigns → Assets → + Location.\n"
                "2. Link your Google Business Profile:\n"
                "   Business name: Angels Truck Care\n"
                f"   Address: {self.settings.business_address}\n"
                "3. If no GBP exists, create one at business.google.com first.\n"
                "4. Location asset shows address + map pin in your ads (free)."
            ),
            "business_name": self.settings.business_name,
            "address": self.settings.business_address,
        }

    def generate_all(self, base_url: str = "") -> dict:
        """Generate all assets in one call."""
        call = self.generate_call_asset()
        callouts = self.generate_callouts()
        sitelinks = self.generate_sitelinks(base_url)
        snippets = self.generate_structured_snippets()
        location_guidance = self.generate_location_asset_guidance()

        # Collect all operations
        operations = [call.to_operation()]
        operations.extend(c.to_operation() for c in callouts)
        operations.extend(s.to_operation() for s in sitelinks)
        operations.extend(sn.to_operation() for sn in snippets)

        return {
            "call_asset": call.to_dict(),
            "callouts": [c.to_dict() for c in callouts],
            "sitelinks": [s.to_dict() for s in sitelinks],
            "structured_snippets": [sn.to_dict() for sn in snippets],
            "location_asset_guidance": location_guidance,
            "change_plan_operations": operations,
            "validation": {
                "callout_errors": [e for c in callouts for e in c.validation.errors],
                "sitelink_errors": [e for s in sitelinks for e in s.validation.errors],
            },
        }
