"""
Interactive chat loop for the Google Ads Copilot CLI.
Integrates with all backend services.
"""
from __future__ import annotations

import json
from typing import Optional

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.prompt import Prompt

from backend.config import get_settings
from backend.database import init_db
from backend.services.audit import AuditEngine
from backend.services.asset_generator import AssetGenerator
from backend.services.change_plan import ChangePlanBuilder
from backend.services.ingestion import IngestionService
from backend.services.llm import LLMService
from backend.services.negative_keywords import NegativeKeywordEngine
from backend.services.reporting import ReportingService
from backend.services.rsa_generator import RSAGenerator, SERVICE_HEADLINES
from cli.display import (
    console, print_audit_score, print_findings_table, print_finding_detail,
    print_negatives_table, print_rsa, print_change_plan, print_weekly_report,
    print_success, print_error, print_warning, print_info, spinner,
)

COMMANDS = {
    "help": "Show available commands",
    "audit": "Run full account audit",
    "negatives [cat]": "Show negative keyword suggestions",
    "rsas [service]": "Generate RSA ad copy",
    "assets": "Generate all assets",
    "plan": "Show pending change plans",
    "apply <plan_id>": "Apply a change plan (requires APPLY confirmation)",
    "rollback <plan_id>": "Get rollback guidance for a plan",
    "report": "Show weekly performance report",
    "ingest": "Pull latest data from Google Ads",
    "finding <N>": "Show detail for finding number N from last audit",
    "services": "List available service categories",
    "quit / exit": "Exit the chat",
}


class ChatSession:
    def __init__(self):
        self.settings = get_settings()
        self.llm = LLMService(settings=self.settings)
        self.history: list[dict] = []
        self.last_audit = None
        self.last_findings: list[dict] = []

    def run(self):
        """Main chat loop."""
        self._print_welcome()
        init_db()

        while True:
            try:
                user_input = Prompt.ask("\n[bold cyan]You[/bold cyan]").strip()
            except (EOFError, KeyboardInterrupt):
                console.print("\n[dim]Goodbye.[/dim]")
                break

            if not user_input:
                continue

            cmd = user_input.lower().split()[0]
            args = user_input.split()[1:] if len(user_input.split()) > 1 else []

            if cmd in ("quit", "exit", "q"):
                console.print("[dim]Goodbye.[/dim]")
                break
            elif cmd == "help":
                self._show_help()
            elif cmd == "audit":
                self._run_audit()
            elif cmd == "negatives":
                self._run_negatives(args)
            elif cmd in ("rsa", "rsas"):
                self._run_rsas(args)
            elif cmd == "assets":
                self._run_assets()
            elif cmd == "plan" or (cmd == "plans"):
                self._show_plans()
            elif cmd == "apply":
                self._apply_plan(args)
            elif cmd == "rollback":
                self._rollback_plan(args)
            elif cmd == "report":
                self._run_report()
            elif cmd == "ingest":
                self._run_ingest()
            elif cmd == "finding":
                self._show_finding(args)
            elif cmd == "services":
                self._show_services()
            else:
                # Free-form question → LLM or rules-only
                context = self._build_context()
                self.history.append({"role": "user", "content": user_input})
                with spinner("Thinking...") as progress:
                    progress.add_task("", total=None)
                    response = self.llm.chat(user_input, context=context, history=self.history[:-1])
                self.history.append({"role": "assistant", "content": response})
                console.print(Panel(
                    Markdown(response),
                    title="[bold]Copilot[/bold]",
                    border_style="cyan",
                ))

    def _print_welcome(self):
        mode_str = (
            f"[green]LLM: {self.settings.anthropic_model}[/green]"
            if self.settings.has_llm
            else "[yellow]Rules-only mode (no LLM key)[/yellow]"
        )
        ads_str = (
            "[green]Google Ads: connected[/green]"
            if self.settings.has_google_ads
            else "[yellow]Google Ads: offline/mock[/yellow]"
        )
        console.print(Panel(
            f"[bold cyan]Google Ads Copilot[/bold cyan] — {self.settings.business_name}\n"
            f"[dim]{self.settings.business_address}[/dim]\n"
            f"[dim]{self.settings.business_phone} | Mon–Fri {self.settings.business_hours_start}:00–{self.settings.business_hours_end}:00[/dim]\n\n"
            f"{mode_str}  |  {ads_str}\n\n"
            "Type [bold]help[/bold] for commands or ask any question.",
            border_style="cyan",
        ))

    def _show_help(self):
        console.print("\n[bold]Available Commands:[/bold]")
        for cmd, desc in COMMANDS.items():
            console.print(f"  [cyan]{cmd:<25}[/cyan] {desc}")
        console.print("\n[dim]Or ask any Google Ads question in plain English.[/dim]")

    def _run_audit(self):
        cid = self.settings.google_ads_customer_id
        with spinner("Running account audit...") as progress:
            progress.add_task("", total=None)
            engine = AuditEngine(customer_id=cid, settings=self.settings)
            result = engine.run()

        self.last_audit = result
        self.last_findings = result.findings

        summary = result.summary
        print_audit_score(result.score, summary.get("grade", "?"), len(result.findings))
        print_findings_table(result.to_dict()["findings"])

        quick_wins = [f for f in result.findings if f.recommendation_priority == "quick_win"]
        if quick_wins:
            console.print(f"\n[bold green]Top Quick Win:[/bold green] {quick_wins[0].title}")
            console.print(f"  [dim]{quick_wins[0].how_to_fix[:100]}...[/dim]")
            console.print("\n[dim]Type 'finding <N>' for detail on any finding.[/dim]")

    def _run_negatives(self, args: list[str]):
        cat_filter = args if args else None
        cid = self.settings.google_ads_customer_id

        with spinner("Generating negative keyword suggestions...") as progress:
            progress.add_task("", total=None)
            engine = NegativeKeywordEngine(customer_id=cid)
            suggestions = engine.generate_suggestions(categories=cat_filter)
            display = engine.format_for_display(suggestions)

        print_negatives_table(display)
        console.print(f"\n[dim]{len(suggestions)} suggestions. Type 'plan' to see change plan.[/dim]")

        # Auto-build change plan for negatives
        if suggestions:
            builder = ChangePlanBuilder(customer_id=cid, settings=self.settings)
            ops = engine.build_change_plan_operations(suggestions)
            plan = builder.build(
                title="Add Negative Keywords",
                description=f"Add {len(suggestions)} negative keywords across {len(set(s.category for s in suggestions))} categories.",
                operations=ops,
            )
            console.print(f"\n[bold]Change Plan created:[/bold] {plan.plan_id}")
            console.print("[dim]Type 'plan' to review or 'apply <plan_id>' with APPLY confirmation.[/dim]")

    def _run_rsas(self, args: list[str]):
        gen = RSAGenerator(settings=self.settings)
        service = args[0] if args else None

        if service and service not in SERVICE_HEADLINES:
            print_error(f"Unknown service '{service}'. Type 'services' for valid options.")
            return

        with spinner(f"Generating RSAs{' for ' + service if service else ' for all services'}...") as progress:
            progress.add_task("", total=None)
            if service:
                rsa = gen.generate_for_service(service)
                print_rsa(rsa.to_dict(), service)
            else:
                # Show top 3 services for brevity
                for svc in list(SERVICE_HEADLINES.keys())[:3]:
                    rsa = gen.generate_for_service(svc)
                    print_rsa(rsa.to_dict(), svc)
                console.print(f"\n[dim]Showing 3 of {len(SERVICE_HEADLINES)}. Use 'rsas <service>' for specific service.[/dim]")

    def _run_assets(self):
        gen = AssetGenerator(settings=self.settings)
        with spinner("Generating assets...") as progress:
            progress.add_task("", total=None)
            assets = gen.generate_all()

        console.print("\n[bold]Generated Assets:[/bold]")
        call = assets.get("call_asset", {})
        console.print(f"  📞 [bold]Call Asset:[/bold] {call.get('phone_number')}")
        console.print(f"     Schedule: Mon–Fri {self.settings.business_hours_start}:00–{self.settings.business_hours_end}:00")

        callouts = assets.get("callouts", [])
        console.print(f"\n  📣 [bold]Callouts ({len(callouts)}):[/bold]")
        for c in callouts:
            console.print(f"     • {c['text']} ({len(c['text'])}/25 chars)")

        sitelinks = assets.get("sitelinks", [])
        console.print(f"\n  🔗 [bold]Sitelinks ({len(sitelinks)}):[/bold]")
        for s in sitelinks:
            console.print(f"     • {s['headline']} ({len(s['headline'])}/25 chars)")
            if s.get("description1"):
                console.print(f"       {s['description1']}")

        snippets = assets.get("structured_snippets", [])
        if snippets:
            console.print(f"\n  📋 [bold]Structured Snippet:[/bold]")
            sn = snippets[0]
            console.print(f"     {sn['header']}: {', '.join(sn['values'][:5])}...")

        location = assets.get("location_asset_guidance", {})
        console.print(f"\n  📍 [bold]Location Asset:[/bold]")
        console.print(f"     {location.get('guidance', '').splitlines()[0]}")

        # Build change plan
        ops = assets.get("change_plan_operations", [])
        if ops:
            builder = ChangePlanBuilder(
                customer_id=self.settings.google_ads_customer_id, settings=self.settings
            )
            plan = builder.build(
                title="Add Call, Callout, and Sitelink Assets",
                description=f"Add {len(ops)} assets: call, {len(callouts)} callouts, {len(sitelinks)} sitelinks.",
                operations=ops,
            )
            console.print(f"\n[bold]Change Plan created:[/bold] {plan.plan_id}")

    def _show_plans(self):
        builder = ChangePlanBuilder(
            customer_id=self.settings.google_ads_customer_id, settings=self.settings
        )
        plans = builder.get_pending_plans()
        if not plans:
            print_info("No pending change plans.")
            return
        console.print(f"\n[bold]Pending Change Plans ({len(plans)}):[/bold]")
        for p in plans:
            risk_color = {"LOW": "green", "MEDIUM": "yellow", "HIGH": "red"}.get(p.risk_level, "white")
            console.print(
                f"  [cyan]{p.plan_id}[/cyan]  [{risk_color}]{p.risk_level}[/{risk_color}]  {p.title}"
            )
        console.print("\n[dim]Type 'apply <plan_id>' to apply. You will be asked to confirm.[/dim]")

    def _apply_plan(self, args: list[str]):
        if not args:
            print_error("Usage: apply <plan_id>")
            return
        plan_id = args[0]
        console.print(f"\n[bold yellow]⚠  You are about to apply change plan: {plan_id}[/bold yellow]")
        console.print("[dim]This will send API mutations to your Google Ads account.[/dim]")
        console.print("Type [bold red]APPLY[/bold red] to confirm, or anything else to cancel:")

        confirmation = Prompt.ask("Confirmation").strip()
        if confirmation.upper() != "APPLY":
            print_info("Cancelled — no changes applied.")
            return

        try:
            builder = ChangePlanBuilder(
                customer_id=self.settings.google_ads_customer_id, settings=self.settings
            )
            result = builder.apply(plan_id, "APPLY")
            if result.applied:
                print_success(f"Change plan '{plan_id}' applied successfully.")
            else:
                print_error(f"Apply failed: {result.error}")
        except Exception as e:
            print_error(str(e))

    def _rollback_plan(self, args: list[str]):
        if not args:
            print_error("Usage: rollback <plan_id>")
            return
        builder = ChangePlanBuilder(
            customer_id=self.settings.google_ads_customer_id, settings=self.settings
        )
        guide = builder.rollback(args[0])
        console.print(Panel(Markdown(guide), title="Rollback Guide", border_style="yellow"))

    def _run_report(self):
        with spinner("Generating weekly report...") as progress:
            progress.add_task("", total=None)
            service = ReportingService(
                customer_id=self.settings.google_ads_customer_id, settings=self.settings
            )
            report = service.generate_weekly_report()
        print_weekly_report(report.to_dict())

    def _run_ingest(self):
        with spinner("Pulling data from Google Ads...") as progress:
            progress.add_task("", total=None)
            service = IngestionService(
                customer_id=self.settings.google_ads_customer_id, settings=self.settings
            )
            counts = service.run_full_ingestion()
        print_success("Data ingestion complete.")
        for entity, count in counts.items():
            console.print(f"  {entity}: {count}")

    def _show_finding(self, args: list[str]):
        if not self.last_findings:
            print_info("Run 'audit' first to generate findings.")
            return
        try:
            idx = int(args[0]) - 1 if args else 0
            finding = self.last_findings[idx]
            print_finding_detail({
                "title": finding.title,
                "why_it_matters": finding.why_it_matters,
                "how_to_fix": finding.how_to_fix,
                "expected_impact": finding.expected_impact,
                "category": finding.category,
            })
        except (IndexError, ValueError):
            print_error(f"Finding {args[0] if args else '?'} not found. Use 1–{len(self.last_findings)}.")

    def _show_services(self):
        console.print("\n[bold]Available Service Categories:[/bold]")
        for k in SERVICE_HEADLINES:
            console.print(f"  [cyan]{k}[/cyan]")
        console.print("\n[dim]Use: rsas <service_key>[/dim]")

    def _build_context(self) -> str:
        """Build context string from recent audit if available."""
        if self.last_audit:
            summary = self.last_audit.summary
            return (
                f"Recent audit score: {self.last_audit.score:.1f}/100 (Grade {summary.get('grade')}). "
                f"Top findings: {', '.join(f.title for f in self.last_findings[:3])}."
            )
        return ""
