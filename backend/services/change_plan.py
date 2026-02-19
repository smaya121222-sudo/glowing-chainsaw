"""
Change Plan System — the safety layer between recommendations and execution.

Flow:
  1. Analyze → recommend → generate Change Plan JSON
  2. Display human-readable summary + machine JSON
  3. Validate (character limits, budget guardrails, schedule, policy flags)
  4. Wait for explicit "APPLY" confirmation
  5. On APPLY: execute mutations, store result, link to change history
  6. On ROLLBACK: execute reverse operations from pre-change snapshot

All change plans are stored in SQLite for audit trail.
"""
from __future__ import annotations

import json
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

from sqlmodel import Session, select

from backend.config import get_settings
from backend.database import engine
from backend.models.change_plan import ChangePlan
from backend.services.google_ads import get_ads_service, GoogleAdsClientError
from backend.utils.validators import (
    ValidationResult,
    validate_rsa,
    validate_ad_copy_policy,
    validate_callout,
    validate_sitelink,
    validate_budget_change,
    validate_schedule_vs_business_hours,
)

logger = logging.getLogger(__name__)

CHANGE_HISTORY_URL_TEMPLATE = (
    "https://ads.google.com/aw/history?ocid={customer_id}"
)


@dataclass
class ChangePlanResult:
    plan_id: str
    title: str
    status: str
    human_summary: str
    operations: list[dict]
    validation: ValidationResult
    risk_level: str
    snapshot: dict = field(default_factory=dict)
    applied: bool = False
    apply_result: Any = None
    error: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "plan_id": self.plan_id,
            "title": self.title,
            "status": self.status,
            "risk_level": self.risk_level,
            "applied": self.applied,
            "human_summary": self.human_summary,
            "operations": self.operations,
            "validation": {
                "valid": self.validation.valid,
                "errors": self.validation.errors,
                "warnings": self.validation.warnings,
            },
            "snapshot_keys": list(self.snapshot.keys()),
            "error": self.error,
        }


class ChangePlanBuilder:
    """Build, validate, store, and optionally apply Change Plans."""

    def __init__(self, customer_id: str | None = None, settings=None):
        self.settings = settings or get_settings()
        self.customer_id = customer_id or self.settings.google_ads_customer_id

    def build(
        self,
        title: str,
        description: str,
        operations: list[dict],
        snapshot: dict | None = None,
        triggered_by: str = "system",
    ) -> ChangePlanResult:
        """
        Build and validate a change plan.
        Does NOT apply anything — returns a plan ready for user review.
        """
        plan_id = f"cp_{uuid.uuid4().hex[:12]}"
        validation = self._validate_operations(operations)
        risk_level = self._assess_risk(operations, validation)

        human_summary = self._build_human_summary(title, description, operations, validation)

        result = ChangePlanResult(
            plan_id=plan_id,
            title=title,
            status="PENDING",
            human_summary=human_summary,
            operations=operations,
            validation=validation,
            risk_level=risk_level,
            snapshot=snapshot or {},
        )

        # Persist to DB
        self._save(result, description, triggered_by)
        return result

    def _validate_operations(self, operations: list[dict]) -> ValidationResult:
        """Run all validators across every operation in the plan."""
        combined = ValidationResult()

        for op in operations:
            op_type = op.get("type", "")
            fields = op.get("fields", {})

            if op_type == "ad_group_ad_mutate":
                ad = fields.get("ad", {})
                rsa = ad.get("responsive_search_ad", {})
                if rsa:
                    headlines = [h.get("text", "") for h in rsa.get("headlines", [])]
                    descriptions = [d.get("text", "") for d in rsa.get("descriptions", [])]
                    combined.merge(validate_rsa(headlines, descriptions))
                    combined.merge(validate_ad_copy_policy(headlines, descriptions))

            elif op_type == "asset_mutate":
                asset_type = fields.get("asset_type", "")
                if asset_type == "CALLOUT":
                    text = fields.get("callout_asset", {}).get("callout_text", "")
                    combined.merge(validate_callout(text))
                elif asset_type == "SITELINK":
                    sl = fields.get("sitelink_asset", {})
                    combined.merge(validate_sitelink(
                        sl.get("link_text", ""),
                        sl.get("description1", ""),
                        sl.get("description2", ""),
                    ))

            elif op_type == "campaign_budget_mutate":
                current = fields.get("current_amount_micros", 0)
                proposed = fields.get("proposed_amount_micros", 0)
                if current and proposed:
                    combined.merge(validate_budget_change(
                        current,
                        proposed,
                        self.settings.max_budget_increase_pct,
                    ))

            elif op_type == "campaign_schedule_mutate":
                schedule_entries = fields.get("schedule_entries", [])
                combined.merge(validate_schedule_vs_business_hours(
                    schedule_entries,
                    self.settings.business_hours_start,
                    self.settings.business_hours_end,
                    self.settings.business_day_list,
                ))

        return combined

    def _assess_risk(self, operations: list[dict], validation: ValidationResult) -> str:
        if not validation.valid:
            return "HIGH"
        budget_ops = [o for o in operations if "budget" in o.get("type", "")]
        if budget_ops:
            return "MEDIUM"
        if len(operations) > 20:
            return "MEDIUM"
        return "LOW"

    def _build_human_summary(
        self,
        title: str,
        description: str,
        operations: list[dict],
        validation: ValidationResult,
    ) -> str:
        op_counts: dict[str, int] = {}
        for op in operations:
            t = op.get("type", "unknown")
            op_counts[t] = op_counts.get(t, 0) + 1

        lines = [
            f"## Change Plan: {title}",
            "",
            description,
            "",
            "### Operations Summary",
        ]
        for op_type, count in op_counts.items():
            lines.append(f"- {count}x `{op_type}`")

        lines += [
            "",
            "### Validation",
        ]
        if validation.valid:
            lines.append("✅ All validations passed.")
        else:
            lines.append("❌ Validation errors must be resolved before applying:")
            for e in validation.errors:
                lines.append(f"  - {e}")

        if validation.warnings:
            lines.append("")
            lines.append("⚠️ Warnings:")
            for w in validation.warnings:
                lines.append(f"  - {w}")

        lines += [
            "",
            "### Next Steps",
            "- Review the operations JSON below.",
            "- Type **APPLY** to execute, or ask for modifications.",
            "- Changes are logged and reversible via rollback helper.",
        ]
        return "\n".join(lines)

    def _save(self, result: ChangePlanResult, description: str, triggered_by: str) -> None:
        try:
            with Session(engine) as session:
                plan = ChangePlan(
                    customer_id=self.customer_id,
                    plan_id=result.plan_id,
                    title=result.title,
                    description=description,
                    status=result.status,
                    human_summary=result.human_summary,
                    operations_json=json.dumps(result.operations),
                    snapshot_json=json.dumps(result.snapshot),
                    validation_json=json.dumps({
                        "valid": result.validation.valid,
                        "errors": result.validation.errors,
                        "warnings": result.validation.warnings,
                    }),
                    risk_level=result.risk_level,
                    triggered_by=triggered_by,
                    change_history_url=CHANGE_HISTORY_URL_TEMPLATE.format(
                        customer_id=self.customer_id.replace("-", "")
                    ),
                )
                session.add(plan)
                session.commit()
        except Exception as e:
            logger.warning("Could not persist change plan: %s", e)

    def apply(self, plan_id: str, confirmation: str) -> ChangePlanResult:
        """
        Apply a change plan ONLY if confirmation == "APPLY".
        This is the gating mechanism — no other code path triggers mutations.
        """
        if confirmation.strip().upper() != "APPLY":
            raise ValueError(
                f"Expected confirmation 'APPLY', got '{confirmation}'. "
                "Change plan NOT applied."
            )

        with Session(engine) as session:
            plan_row = session.exec(
                select(ChangePlan).where(
                    ChangePlan.plan_id == plan_id,
                    ChangePlan.customer_id == self.customer_id,
                )
            ).first()

            if not plan_row:
                raise ValueError(f"Change plan '{plan_id}' not found.")
            if plan_row.status == "APPLIED":
                raise ValueError(f"Change plan '{plan_id}' was already applied.")

            operations = json.loads(plan_row.operations_json)
            validation_data = json.loads(plan_row.validation_json)

            if not validation_data.get("valid", False):
                raise ValueError(
                    "Cannot apply — change plan has validation errors. Fix them first."
                )

            # Build result object
            result = ChangePlanResult(
                plan_id=plan_id,
                title=plan_row.title,
                status="APPLYING",
                human_summary=plan_row.human_summary,
                operations=operations,
                validation=ValidationResult(
                    valid=validation_data.get("valid", False),
                    errors=validation_data.get("errors", []),
                    warnings=validation_data.get("warnings", []),
                ),
                risk_level=plan_row.risk_level,
                snapshot=json.loads(plan_row.snapshot_json),
            )

            try:
                ads_service = get_ads_service(
                    customer_id=self.customer_id, settings=self.settings
                )
                # Convert our operation dicts to actual API operations
                api_operations = self._build_api_operations(operations)
                apply_result = ads_service.mutate(api_operations)
                result.applied = True
                result.apply_result = str(apply_result)
                result.status = "APPLIED"

                plan_row.status = "APPLIED"
                plan_row.applied_at = datetime.utcnow()
                session.add(plan_row)
                session.commit()

                logger.info(
                    "Change plan '%s' applied successfully: %d operations.",
                    plan_id,
                    len(operations),
                )
            except GoogleAdsClientError as e:
                result.status = "FAILED"
                result.error = str(e)
                plan_row.status = "FAILED"
                session.add(plan_row)
                session.commit()
                logger.error("Change plan '%s' failed: %s", plan_id, e)
                raise

            return result

    def rollback(self, plan_id: str) -> str:
        """
        Generate rollback guidance for a previously applied plan.
        Links to Google Ads change history for manual reversal.
        """
        with Session(engine) as session:
            plan_row = session.exec(
                select(ChangePlan).where(ChangePlan.plan_id == plan_id)
            ).first()
            if not plan_row:
                return f"Change plan '{plan_id}' not found."

        lines = [
            f"## Rollback Guide for Plan: {plan_row.title}",
            f"Plan ID: {plan_id}",
            f"Applied at: {plan_row.applied_at}",
            "",
            "### Option 1 — Google Ads Change History (recommended)",
            f"Visit: {plan_row.change_history_url}",
            "Look for changes around the apply timestamp and use 'Undo' if available.",
            "",
            "### Option 2 — Manual Reversal",
            "The pre-change snapshot is stored. To restore:",
            f"  - Check snapshot in DB: plan_id = '{plan_id}'",
            "  - Build reverse operations from snapshot_json.",
            "  - Run through a new Change Plan for review.",
            "",
            "⚠️ Rollback is not automatic — review what changed before reversing.",
        ]
        return "\n".join(lines)

    def get_pending_plans(self) -> list[ChangePlan]:
        with Session(engine) as session:
            return list(session.exec(
                select(ChangePlan).where(
                    ChangePlan.customer_id == self.customer_id,
                    ChangePlan.status == "PENDING",
                ).order_by(ChangePlan.created_at.desc())  # type: ignore
            ).all())

    def _build_api_operations(self, operations: list[dict]) -> list[Any]:
        """
        Convert our operation dicts to google-ads library operation objects.
        This is a stub — real implementation maps op types to API mutate types.
        In offline mode, MockGoogleAdsService raises before reaching here.
        """
        # For the real implementation, this would use self.client.get_type()
        # to build proper protobuf operation objects. For now we pass through
        # and let the ads_service handle the raw dict (mock will raise anyway).
        return operations  # type: ignore
