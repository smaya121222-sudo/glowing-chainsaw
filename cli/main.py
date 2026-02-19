"""
Google Ads Copilot — CLI Entry Point

Usage:
  ads-copilot setup          # Run setup wizard
  ads-copilot chat           # Interactive chat
  ads-copilot audit          # Run account audit
  ads-copilot ingest         # Pull data from Google Ads
  ads-copilot negatives      # Show negative keyword suggestions
  ads-copilot rsas [service] # Generate RSA ad copy
  ads-copilot assets         # Generate assets
  ads-copilot report         # Weekly report
  ads-copilot serve          # Start FastAPI server
"""
from __future__ import annotations

import sys
from typing import Optional

import typer
from rich.console import Console

from cli.display import print_header, console

app = typer.Typer(
    name="ads-copilot",
    help="Google Ads Copilot for Angels Truck Care",
    rich_markup_mode="rich",
    add_completion=False,
)


@app.command()
def setup():
    """Run the setup wizard to configure credentials and business settings."""
    from cli.wizard import run_wizard
    run_wizard()


@app.command()
def chat():
    """Start the interactive chat interface."""
    print_header()
    from cli.chat import ChatSession
    session = ChatSession()
    session.run()


@app.command()
def audit(
    customer_id: Optional[str] = typer.Option(None, help="Google Ads Customer ID"),
):
    """Run a full account audit and display scored findings."""
    print_header()
    from backend.config import get_settings
    from backend.database import init_db
    from backend.services.audit import AuditEngine
    from cli.display import print_audit_score, print_findings_table

    init_db()
    settings = get_settings()
    cid = customer_id or settings.google_ads_customer_id

    console.print(f"[dim]Running audit for customer: {cid}[/dim]")
    engine = AuditEngine(customer_id=cid, settings=settings)
    result = engine.run()

    summary = result.summary
    print_audit_score(result.score, summary.get("grade", "?"), len(result.findings))
    print_findings_table(result.to_dict()["findings"])


@app.command()
def ingest(
    customer_id: Optional[str] = typer.Option(None, help="Google Ads Customer ID"),
    snapshot: bool = typer.Option(True, help="Also take daily snapshot"),
):
    """Pull latest data from Google Ads and cache locally."""
    print_header()
    from backend.config import get_settings
    from backend.database import init_db
    from backend.services.ingestion import IngestionService
    from cli.display import print_success

    init_db()
    settings = get_settings()
    cid = customer_id or settings.google_ads_customer_id

    console.print(f"[dim]Ingesting data for customer: {cid}[/dim]")
    service = IngestionService(customer_id=cid, settings=settings)
    counts = service.run_full_ingestion()
    if snapshot:
        service.take_daily_snapshot()

    print_success("Ingestion complete.")
    for entity, count in counts.items():
        console.print(f"  {entity}: {count}")


@app.command()
def negatives(
    customer_id: Optional[str] = typer.Option(None, help="Google Ads Customer ID"),
    categories: Optional[str] = typer.Option(None, help="Comma-separated category filter"),
):
    """Generate negative keyword suggestions."""
    print_header()
    from backend.config import get_settings
    from backend.database import init_db
    from backend.services.negative_keywords import NegativeKeywordEngine
    from cli.display import print_negatives_table

    init_db()
    settings = get_settings()
    cid = customer_id or settings.google_ads_customer_id
    cat_filter = [c.strip() for c in categories.split(",")] if categories else None

    engine = NegativeKeywordEngine(customer_id=cid)
    suggestions = engine.generate_suggestions(categories=cat_filter)
    display = engine.format_for_display(suggestions)
    print_negatives_table(display)
    console.print(f"\n[dim]{len(suggestions)} negative keyword suggestions.[/dim]")


@app.command()
def rsas(
    service: Optional[str] = typer.Argument(default=None, help="Service key (e.g. diagnostics)"),
    url: str = typer.Option("", help="Final URL for ads"),
):
    """Generate RSA ad copy for service categories."""
    print_header()
    from backend.config import get_settings
    from backend.services.rsa_generator import RSAGenerator, SERVICE_HEADLINES
    from cli.display import print_rsa

    settings = get_settings()
    gen = RSAGenerator(settings=settings)

    if service:
        if service not in SERVICE_HEADLINES:
            console.print(f"[red]Unknown service '{service}'.[/red]")
            console.print("Available: " + ", ".join(SERVICE_HEADLINES.keys()))
            raise typer.Exit(1)
        rsa = gen.generate_for_service(service, final_url=url)
        print_rsa(rsa.to_dict(), service)
    else:
        all_rsas = gen.generate_all_services(final_url=url)
        for svc, rsa in all_rsas.items():
            print_rsa(rsa.to_dict(), svc)


@app.command()
def assets(
    url: str = typer.Option("", help="Base URL for sitelinks"),
):
    """Generate all assets: call, callouts, sitelinks, snippets."""
    print_header()
    from backend.config import get_settings
    from backend.services.asset_generator import AssetGenerator

    settings = get_settings()
    gen = AssetGenerator(settings=settings)
    result = gen.generate_all(base_url=url)

    import json
    console.print("[bold]Generated Assets JSON:[/bold]")
    console.print_json(json.dumps({
        k: v for k, v in result.items() if k != "change_plan_operations"
    }, indent=2))


@app.command()
def report(
    customer_id: Optional[str] = typer.Option(None, help="Google Ads Customer ID"),
    date_range: str = typer.Option("LAST_7_DAYS", help="Date range (GAQL format)"),
):
    """Generate and display weekly performance report."""
    print_header()
    from backend.config import get_settings
    from backend.database import init_db
    from backend.services.reporting import ReportingService
    from cli.display import print_weekly_report

    init_db()
    settings = get_settings()
    cid = customer_id or settings.google_ads_customer_id

    service = ReportingService(customer_id=cid, settings=settings)
    result = service.generate_weekly_report(date_range=date_range)
    print_weekly_report(result.to_dict())


@app.command()
def serve(
    host: str = typer.Option("127.0.0.1", help="Host to bind"),
    port: int = typer.Option(8000, help="Port to bind"),
    reload: bool = typer.Option(False, help="Enable auto-reload (dev mode)"),
):
    """Start the FastAPI backend server."""
    try:
        import uvicorn
    except ImportError:
        console.print("[red]uvicorn not installed. Run: pip install uvicorn[standard][/red]")
        raise typer.Exit(1)

    console.print(f"[green]Starting FastAPI server at http://{host}:{port}[/green]")
    console.print(f"[dim]Docs: http://{host}:{port}/docs[/dim]")
    uvicorn.run(
        "backend.main:app",
        host=host,
        port=port,
        reload=reload,
    )


if __name__ == "__main__":
    app()
