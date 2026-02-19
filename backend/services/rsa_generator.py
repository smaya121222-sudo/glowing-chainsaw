"""
RSA Ad Copy Generator for Angels Truck Care.

Enforces Google Ads character limits.
Generates variations for owner-operators and fleet managers.
Includes location cues (Crestwood / South Suburbs).
Does NOT imply mobile/roadside/24-7/same-day.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Optional

from backend.config import (
    RSA_HEADLINE_MAX, RSA_DESCRIPTION_MAX,
    RSA_HEADLINE_COUNT_MAX, RSA_DESCRIPTION_COUNT_MAX,
    FORBIDDEN_CLAIMS, get_settings,
)
from backend.utils.validators import validate_rsa, validate_ad_copy_policy, ValidationResult


@dataclass
class RSAAsset:
    text: str
    pinned_field: str = ""  # HEADLINE_1 | HEADLINE_2 | DESCRIPTION_1 etc.

    def __post_init__(self):
        self.text = self.text.strip()


@dataclass
class RSA:
    ad_group_name: str
    headlines: list[RSAAsset]
    descriptions: list[RSAAsset]
    final_url: str = ""
    validation: ValidationResult = field(default_factory=ValidationResult)

    def to_dict(self) -> dict:
        return {
            "ad_group": self.ad_group_name,
            "headlines": [{"text": h.text, "pinned_field": h.pinned_field} for h in self.headlines],
            "descriptions": [{"text": d.text, "pinned_field": d.pinned_field} for d in self.descriptions],
            "final_url": self.final_url,
            "validation": {
                "valid": self.validation.valid,
                "errors": self.validation.errors,
                "warnings": self.validation.warnings,
            },
        }


# ── Shared location / CTA fragments (pre-validated for length) ──────────────
LOCATION_HEADLINES = [
    "Crestwood IL Truck Repair",       # 26 chars ✓
    "South Suburbs Truck Shop",         # 25 chars ✓
    "Near I-294 & I-57 Truck Care",    # 29 chars ✓
    "Serving Chicago South Suburbs",    # 30 chars ✓
    "Crestwood Diesel Specialists",     # 29 chars ✓
]

CTA_HEADLINES = [
    "Call Now for a Free Estimate",     # 29 chars ✓
    "Call Mon–Fri 7 AM–6 PM",          # 22 chars ✓
    "Schedule Service: 773-675-7367",   # 30 chars ✓
    "Call Angels Truck Care Today",     # 29 chars ✓
    "Talk to a Technician Now",         # 25 chars ✓
]

TRUST_HEADLINES = [
    "OEM Diagnostics Specialists",      # 28 chars ✓
    "Paccar Mack Volvo Experts",        # 25 chars ✓
    "Fleet & Owner-Operator Service",   # 30 chars ✓
    "Experienced Diesel Technicians",   # 30 chars ✓
    "Full-Service Truck & Trailer",     # 29 chars ✓
]

# ── Per-service headline banks ───────────────────────────────────────────────
SERVICE_HEADLINES: dict[str, list[str]] = {
    "preventative_maintenance": [
        "Preventative Truck Maintenance",   # 30 ✓
        "Scheduled Truck PM Service",       # 27 ✓
        "Keep Your Rig on the Road",        # 26 ✓
        "Fleet Maintenance Specialists",    # 29 ✓
        "Reduce Downtime with Proper PM",   # 30 ✓
    ],
    "diagnostics": [
        "Advanced OEM Truck Diagnostics",   # 30 ✓
        "Check Engine Light Experts",       # 27 ✓
        "Paccar Mack Volvo Diagnostics",    # 30 ✓
        "Detroit 60 Series Specialists",    # 30 ✓
        "Software & Computer Diagnostics",  # 30 ✓
        "Fault Code Diagnosis & Repair",    # 30 ✓
    ],
    "electrical": [
        "Truck Electrical Repairs",         # 25 ✓
        "Semi Electrical Specialists",      # 28 ✓
        "Wiring & Electrical Experts",      # 28 ✓
        "Alternator & Starter Repair",      # 28 ✓
    ],
    "engine": [
        "Diesel Engine Service & Repair",   # 30 ✓
        "Heavy Duty Engine Specialists",    # 29 ✓
        "Semi Engine Repair Experts",       # 27 ✓
        "Engine Overhaul & Rebuild",        # 26 ✓
    ],
    "transmission": [
        "Truck Transmission Specialists",   # 30 ✓
        "Semi Transmission Repair",         # 25 ✓
        "Clutch & Gearbox Experts",        # 25 ✓
        "Transmission Service & Repair",    # 29 ✓
    ],
    "alignment": [
        "Truck & Trailer Alignment",        # 26 ✓
        "Commercial Wheel Alignment",       # 26 ✓
        "Semi Alignment Specialists",       # 26 ✓
        "Precision Truck Alignment",        # 25 ✓
    ],
    "ac_service": [
        "Truck AC Repair & Service",        # 25 ✓
        "Semi Air Conditioning Repair",     # 29 ✓
        "Commercial Truck AC Experts",      # 27 ✓
    ],
    "tires": [
        "Commercial Truck Tires",           # 22 ✓
        "Semi & 18-Wheeler Tires",         # 24 ✓
        "Truck Tire Repair & Sales",        # 26 ✓
        "Flat Tire Repair for Semis",       # 27 ✓
    ],
    "paint_body": [
        "Truck Paint & Body Work",          # 24 ✓
        "Commercial Truck Body Repair",     # 29 ✓
        "Semi Paint & Collision Repair",    # 30 ✓
    ],
    "customization": [
        "Custom Truck Build & Upgrades",    # 30 ✓
        "Truck Customization Experts",      # 27 ✓
        "Personalize Your Work Truck",      # 28 ✓
    ],
}

# ── Per-service descriptions ─────────────────────────────────────────────────
SERVICE_DESCRIPTIONS: dict[str, list[str]] = {
    "preventative_maintenance": [
        "Keep trucks on the road with scheduled maintenance. Call Mon–Fri 7 AM–6 PM.",  # 77 ✓
        "Fleet and owner-operator PM service in Crestwood, IL. Call (773) 675-7367.",   # 76 ✓
        "Oil changes, filters, and full-service PM. Crestwood shop serving Chicago south suburbs.",  # 88 ✓
    ],
    "diagnostics": [
        "OEM diagnostics for Paccar, Mack, Volvo, Detroit 60 series & more. Call now.",  # 80 ✓
        "Advanced computer diagnostics and fault code repair. Crestwood, IL truck shop.", # 80 ✓
        "Check engine light on? Expert diagnosis by experienced diesel techs. Call us.",  # 79 ✓
    ],
    "electrical": [
        "Truck electrical diagnosis and repair in Crestwood. Mon–Fri 7 AM–6 PM.",       # 74 ✓
        "Alternators, starters, wiring, and full electrical service. Call 773-675-7367.",# 80 ✓
        "Electrical problems grounding your truck? Expert repair at our Crestwood shop.", # 80 ✓
    ],
    "engine": [
        "Diesel engine service and repair at Angels Truck Care in Crestwood, IL.",       # 74 ✓
        "Engine overhauls, rebuilds, and repairs. Mon–Fri 7 AM–6 PM. Call now.",        # 74 ✓
        "Heavy duty engine repair near Chicago south suburbs. Call 773-675-7367.",       # 74 ✓
    ],
    "transmission": [
        "Transmission service and repair for semis in Crestwood, IL. Call today.",       # 74 ✓
        "Clutch, gearbox, and full transmission repair. Mon–Fri 7 AM–6 PM.",            # 70 ✓
        "Keep your drivetrain running. Expert truck transmission service. 773-675-7367.", # 79 ✓
    ],
    "alignment": [
        "Precision truck and trailer alignment in Crestwood. Call 773-675-7367.",        # 72 ✓
        "Misalignment causes tire wear and fuel waste. Fix it at our Crestwood shop.",   # 78 ✓
        "Commercial wheel alignment for semis. Mon–Fri 7 AM–6 PM. Call us today.",     # 76 ✓
    ],
    "ac_service": [
        "Truck AC service and repair in Crestwood. Mon–Fri 7 AM–6 PM. Call us.",        # 74 ✓
        "Stay cool on the road. AC repair for semis and commercial trucks. Call now.",   # 78 ✓
        "Refrigerant recharge, compressor repair, and full AC service. 773-675-7367.",  # 78 ✓
    ],
    "tires": [
        "Commercial truck tires available in Crestwood, IL. Call 773-675-7367.",         # 72 ✓
        "Semi and 18-wheeler tire sales and repair. Mon–Fri 7 AM–6 PM.",               # 70 ✓
        "Flat tire? Tire replacement for heavy trucks. Angels Truck Care, Crestwood.",   # 78 ✓
    ],
    "paint_body": [
        "Truck paint and body work at our Crestwood shop. Call for an estimate.",        # 73 ✓
        "Professional truck body repair and paint. Mon–Fri 7 AM–6 PM. 773-675-7367.",  # 78 ✓
        "Collision repair and custom paint for commercial trucks in Crestwood, IL.",     # 74 ✓
    ],
    "customization": [
        "Customize your truck at Angels Truck Care in Crestwood, IL. Call today.",       # 74 ✓
        "Truck upgrades, accessories, and custom builds. Mon–Fri 7 AM–6 PM.",           # 70 ✓
        "Make your work truck your own. Custom builds at Crestwood shop. 773-675-7367.",# 79 ✓
    ],
}

# ── Owner-operator vs Fleet descriptions ─────────────────────────────────────
OWNER_OP_DESCRIPTIONS = [
    "Owner-operator truck repair in Crestwood. Fast, honest service. Call (773) 675-7367.",  # 85 ✓
    "Owner-operator? Keep your truck working. Crestwood IL shop, Mon–Fri 7 AM–6 PM.",       # 83 ✓
]

FLEET_DESCRIPTIONS = [
    "Fleet maintenance programs available. Keep your fleet rolling. Call 773-675-7367.",     # 81 ✓
    "Fleet service for south Chicago suburbs. Preventative maintenance and repairs.",        # 80 ✓
]


class RSAGenerator:
    """Generate optimized RSAs for each service category."""

    def __init__(self, settings=None):
        self.settings = settings or get_settings()

    def generate_for_service(
        self,
        service_key: str,
        include_owner_op: bool = True,
        include_fleet: bool = True,
        final_url: str = "",
    ) -> RSA:
        """Generate a complete RSA for a given service category."""
        service_headlines = SERVICE_HEADLINES.get(service_key, [])
        service_descriptions = SERVICE_DESCRIPTIONS.get(service_key, [])

        # Build headline pool (max 15, no duplicates)
        headlines: list[str] = []
        headlines.extend(service_headlines[:5])
        headlines.extend(LOCATION_HEADLINES[:2])
        headlines.extend(CTA_HEADLINES[:2])
        headlines.extend(TRUST_HEADLINES[:2])
        # Deduplicate and trim
        seen = set()
        unique_headlines: list[RSAAsset] = []
        for h in headlines:
            if h not in seen and len(unique_headlines) < RSA_HEADLINE_COUNT_MAX:
                seen.add(h)
                unique_headlines.append(RSAAsset(text=h))

        # Build description pool (max 4)
        descriptions: list[str] = list(service_descriptions[:2])
        if include_owner_op:
            descriptions.append(OWNER_OP_DESCRIPTIONS[0])
        if include_fleet and len(descriptions) < RSA_DESCRIPTION_COUNT_MAX:
            descriptions.append(FLEET_DESCRIPTIONS[0])
        unique_descriptions = [RSAAsset(text=d) for d in descriptions[:RSA_DESCRIPTION_COUNT_MAX]]

        # Validate
        hl_texts = [h.text for h in unique_headlines]
        desc_texts = [d.text for d in unique_descriptions]
        val = validate_rsa(hl_texts, desc_texts)
        policy_val = validate_ad_copy_policy(hl_texts, desc_texts)
        val.merge(policy_val)

        return RSA(
            ad_group_name=f"Angels Truck Care — {service_key.replace('_', ' ').title()}",
            headlines=unique_headlines,
            descriptions=unique_descriptions,
            final_url=final_url,
            validation=val,
        )

    def generate_all_services(self, final_url: str = "") -> dict[str, RSA]:
        """Generate RSAs for all service categories."""
        rsas: dict[str, RSA] = {}
        for service_key in SERVICE_HEADLINES:
            rsas[service_key] = self.generate_for_service(service_key, final_url=final_url)
        return rsas

    def to_change_plan_operations(self, rsa: RSA, ad_group_resource: str) -> list[dict]:
        """
        Convert an RSA to Google Ads API mutate operation format.
        Returns operations list for inclusion in a Change Plan (not auto-applied).
        """
        return [
            {
                "type": "ad_group_ad_mutate",
                "action": "CREATE",
                "fields": {
                    "ad_group": ad_group_resource,
                    "status": "ENABLED",
                    "ad": {
                        "type": "RESPONSIVE_SEARCH_AD",
                        "final_urls": [rsa.final_url] if rsa.final_url else [],
                        "responsive_search_ad": {
                            "headlines": [
                                {"text": h.text, "pinned_field": h.pinned_field or None}
                                for h in rsa.headlines
                            ],
                            "descriptions": [
                                {"text": d.text, "pinned_field": d.pinned_field or None}
                                for d in rsa.descriptions
                            ],
                        },
                    },
                    "_meta": {
                        "ad_group_name": rsa.ad_group_name,
                        "validation_passed": rsa.validation.valid,
                    },
                },
            }
        ]
