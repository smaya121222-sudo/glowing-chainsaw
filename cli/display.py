"""Rich display helpers for the CLI."""
from __future__ import annotations

from typing import Any

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich import box
from rich.progress import Progress, SpinnerColumn, TextColumn

console = Console()


def print_header():
    console.print(Panel(
        "[bold cyan]Google Ads Copilot[/bold cyan]\n"
        "[dim]Angels Truck Care — Crestwood, IL[/dim]\n"
        "[dim](773) 675-7367 | Mon–Fri 7 AM–6 PM[/dim]",
        expand=False,
        border_style="cyan",
    ))


def print_audit_score(score: float, grade: str, findings_count: int):
    color = "green" if score >= 75 else "yellow" if score >= 50 else "red"
    console.print(Panel(
        f"[bold {color}]Audit Score: {score:.1f}/100  (Grade: {grade})[/bold {color}]\n"
        f"[dim]{findings_count} findings identified[/dim]",
        title="[bold]Account Health[/bold]",
        border_style=color,
    ))


def print_findings_table(findings: list[dict]):
    table = Table(
        title="Audit Findings",
        show_header=True,
        header_style="bold white on dark_blue",
        box=box.ROUNDED,
        highlight=True,
    )
    table.add_column("Priority", style="bold", width=12)
    table.add_column("Category", width=20)
    table.add_column("Finding", min_width=35)
    table.add_column("Risk", width=8)
    table.add_column("Impact", width=8)

    priority_colors = {
        "quick_win": "green",
        "medium": "yellow",
        "advanced": "blue",
    }
    risk_colors = {"HIGH": "red", "MEDIUM": "yellow", "LOW": "green"}

    for f in findings:
        pri = f.get("priority", "")
        risk = f.get("risk_level", "LOW")
        impact = abs(f.get("score_impact", 0))
        table.add_row(
            f"[{priority_colors.get(pri, 'white')}]{pri.replace('_', ' ').upper()}[/]",
            f.get("category", ""),
            f.get("title", ""),
            f"[{risk_colors.get(risk, 'white')}]{risk}[/]",
            f"[bold]-{impact:.0f}pt[/bold]",
        )
    console.print(table)


def print_finding_detail(finding: dict):
    lines = [
        f"**Finding:** {finding.get('title')}",
        "",
        f"**Why it matters:** {finding.get('why_it_matters')}",
        "",
        f"**How to fix:**\n{finding.get('how_to_fix')}",
        "",
        f"**Expected impact:** {finding.get('expected_impact')}",
    ]
    console.print(Panel(
        Markdown("\n".join(lines)),
        title=f"[bold]{finding.get('category', '').replace('_', ' ').title()}[/bold]",
        border_style="yellow",
    ))


def print_negatives_table(suggestions: list[dict]):
    table = Table(
        title="Negative Keyword Suggestions",
        show_header=True,
        header_style="bold white on dark_red",
        box=box.ROUNDED,
    )
    table.add_column("Keyword", min_width=25)
    table.add_column("Match", width=8)
    table.add_column("Category", width=16)
    table.add_column("Reason", min_width=30)
    table.add_column("Would Block", min_width=25)
    table.add_column("Risk", width=8)

    risk_colors = {"HIGH": "red", "MEDIUM": "yellow", "LOW": "green"}
    for s in suggestions:
        risk = s.get("risk", "LOW")
        table.add_row(
            f"[bold]{s.get('keyword')}[/bold]",
            s.get("match_type", ""),
            s.get("category", ""),
            s.get("reason", ""),
            f"[dim]{s.get('would_block_sample', '—')}[/dim]",
            f"[{risk_colors.get(risk, 'white')}]{risk}[/]",
        )
    console.print(table)


def print_rsa(rsa: dict, service: str):
    headlines = rsa.get("headlines", [])
    descriptions = rsa.get("descriptions", [])
    validation = rsa.get("validation", {})

    status = "[green]✅ VALID[/green]" if validation.get("valid") else "[red]❌ INVALID[/red]"

    content_lines = [f"**Ad Group:** {rsa.get('ad_group', service)}", f"**Status:** {status}", ""]
    content_lines.append("**Headlines:**")
    for i, h in enumerate(headlines):
        text = h.get("text", "")
        count = len(text)
        color = "green" if count <= 30 else "red"
        content_lines.append(f"  {i+1:2d}. [{color}]{text}[/{color}] [{count}/30]")

    content_lines.append("")
    content_lines.append("**Descriptions:**")
    for i, d in enumerate(descriptions):
        text = d.get("text", "")
        count = len(text)
        color = "green" if count <= 90 else "red"
        content_lines.append(f"  {i+1}. [{color}]{text}[/{color}] [{count}/90]")

    if validation.get("errors"):
        content_lines.append("")
        content_lines.append("[red]Errors:[/red]")
        for e in validation["errors"]:
            content_lines.append(f"  ❌ {e}")
    if validation.get("warnings"):
        content_lines.append("")
        content_lines.append("[yellow]Warnings:[/yellow]")
        for w in validation["warnings"]:
            content_lines.append(f"  ⚠️ {w}")

    console.print(Panel(
        "\n".join(content_lines),
        title=f"[bold cyan]RSA: {service.replace('_', ' ').title()}[/bold cyan]",
        border_style="cyan",
    ))


def print_change_plan(plan: dict):
    validation = plan.get("validation", {})
    risk_color = {"LOW": "green", "MEDIUM": "yellow", "HIGH": "red"}.get(
        plan.get("risk_level", "LOW"), "white"
    )
    status_icon = "✅" if validation.get("valid") else "❌"

    console.print(Panel(
        Markdown(plan.get("human_summary", "")),
        title=f"[bold]Change Plan: {plan.get('title')}[/bold]",
        subtitle=f"ID: {plan.get('plan_id')} | Risk: [{risk_color}]{plan.get('risk_level')}[/{risk_color}] | {status_icon}",
        border_style=risk_color,
    ))


def print_weekly_report(report: dict):
    # Summary panel
    calls = report.get("total_calls", 0)
    calls_color = "green" if calls >= 10 else "yellow" if calls >= 3 else "red"
    cpa = report.get("cpa_usd", 0)
    cpa_color = "green" if cpa < 50 else "yellow" if cpa < 100 else "red"

    console.print(Panel(
        f"[bold]Period:[/bold] {report.get('date_range')}\n"
        f"[bold]Spend:[/bold] ${report.get('total_spend_usd', 0):.2f}\n"
        f"[bold]Clicks:[/bold] {report.get('total_clicks', 0)}\n"
        f"[bold]CTR:[/bold] {report.get('avg_ctr_pct', 0):.2f}%\n"
        f"[bold]Avg CPC:[/bold] ${report.get('avg_cpc_usd', 0):.2f}\n"
        f"[bold]Calls:[/bold] [{calls_color}]{calls:.0f}[/{calls_color}]\n"
        f"[bold]CPA:[/bold] [{cpa_color}]${cpa:.2f}[/{cpa_color}]\n"
        f"[bold]Conv. Rate:[/bold] {report.get('conversion_rate_pct', 0):.2f}%\n"
        f"[bold]Best Campaign:[/bold] [green]{report.get('best_campaign', '—')}[/green]\n"
        f"[bold]Worst Campaign:[/bold] [red]{report.get('worst_campaign', '—')}[/red]",
        title="[bold]Weekly Performance Report[/bold]",
        border_style="blue",
    ))

    # Alerts
    for alert in report.get("alerts", []):
        console.print(f"  {alert}")

    # Campaign breakdown
    breakdown = report.get("campaign_breakdown", [])
    if breakdown:
        table = Table(title="Campaign Breakdown", box=box.SIMPLE_HEAVY)
        table.add_column("Campaign", min_width=30)
        table.add_column("Spend", width=10)
        table.add_column("Clicks", width=8)
        table.add_column("Calls", width=8)
        table.add_column("CPA", width=10)
        table.add_column("CTR%", width=7)
        for row in breakdown:
            cpa_val = row.get("cpa_usd")
            cpa_str = f"${cpa_val:.2f}" if cpa_val else "—"
            table.add_row(
                row.get("campaign", ""),
                f"${row.get('spend_usd', 0):.2f}",
                str(row.get("clicks", 0)),
                str(row.get("calls", 0)),
                cpa_str,
                f"{row.get('ctr_pct', 0):.1f}%",
            )
        console.print(table)

    # Next steps
    steps = report.get("next_steps", [])
    if steps:
        console.print("\n[bold]Next Steps:[/bold]")
        for i, step in enumerate(steps, 1):
            console.print(f"  {i}. {step}")


def spinner(message: str):
    """Context manager for a spinner while a task runs."""
    return Progress(
        SpinnerColumn(),
        TextColumn(f"[progress.description]{message}"),
        transient=True,
    )


def print_success(msg: str):
    console.print(f"[green]✅ {msg}[/green]")


def print_error(msg: str):
    console.print(f"[red]❌ {msg}[/red]")


def print_warning(msg: str):
    console.print(f"[yellow]⚠️  {msg}[/yellow]")


def print_info(msg: str):
    console.print(f"[cyan]ℹ  {msg}[/cyan]")
