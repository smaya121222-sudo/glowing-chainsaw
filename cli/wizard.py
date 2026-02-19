"""
Setup Wizard — guides user through initial configuration.

Steps:
1. Google Ads API developer token + OAuth client
2. customer_id (and optional MCC)
3. Confirm time zone and hours
4. Confirm call conversion tracking method
5. Encrypt + store credentials
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm, Prompt

console = Console()


def run_wizard():
    """Interactive setup wizard for Google Ads Copilot."""
    console.print(Panel(
        "[bold cyan]Welcome to Google Ads Copilot Setup[/bold cyan]\n"
        "[dim]Angels Truck Care — Crestwood, IL[/dim]\n\n"
        "This wizard will guide you through:\n"
        "  1. Google Ads API credentials\n"
        "  2. Customer ID configuration\n"
        "  3. Business hours confirmation\n"
        "  4. Call conversion tracking\n"
        "  5. Encryption key setup",
        border_style="cyan",
    ))

    env_path = Path(".env")
    existing_env: dict[str, str] = {}
    if env_path.exists():
        for line in env_path.read_text().splitlines():
            if "=" in line and not line.startswith("#"):
                k, _, v = line.partition("=")
                existing_env[k.strip()] = v.strip()

    new_env: dict[str, str] = dict(existing_env)

    # ── Step 1: Google Ads API ────────────────────────────────────────────────
    console.print("\n[bold]Step 1: Google Ads API Credentials[/bold]")
    console.print(
        "[dim]Get these from: https://developers.google.com/google-ads/api/docs/get-started/introduction[/dim]"
    )

    new_env["GOOGLE_ADS_DEVELOPER_TOKEN"] = _prompt_secret(
        "Developer Token",
        existing=existing_env.get("GOOGLE_ADS_DEVELOPER_TOKEN", ""),
        instructions="Google Ads → Tools → API Center → Developer Token",
    )
    new_env["GOOGLE_ADS_CLIENT_ID"] = _prompt_secret(
        "OAuth Client ID",
        existing=existing_env.get("GOOGLE_ADS_CLIENT_ID", ""),
        instructions="Google Cloud Console → APIs & Services → Credentials → OAuth 2.0 Client",
    )
    new_env["GOOGLE_ADS_CLIENT_SECRET"] = _prompt_secret(
        "OAuth Client Secret",
        existing=existing_env.get("GOOGLE_ADS_CLIENT_SECRET", ""),
    )

    console.print("\n[dim]To get a refresh token, run:[/dim]")
    console.print("[cyan]  python scripts/get_refresh_token.py[/cyan]")
    new_env["GOOGLE_ADS_REFRESH_TOKEN"] = _prompt_secret(
        "Refresh Token",
        existing=existing_env.get("GOOGLE_ADS_REFRESH_TOKEN", ""),
    )

    # ── Step 2: Customer ID ──────────────────────────────────────────────────
    console.print("\n[bold]Step 2: Google Ads Customer ID[/bold]")
    console.print("[dim]Format: 123-456-7890 (find in top-right of Google Ads UI)[/dim]")

    new_env["GOOGLE_ADS_CUSTOMER_ID"] = Prompt.ask(
        "Customer ID",
        default=existing_env.get("GOOGLE_ADS_CUSTOMER_ID", ""),
    )

    use_mcc = Confirm.ask("Using an MCC (manager) account?", default=False)
    if use_mcc:
        new_env["GOOGLE_ADS_LOGIN_CUSTOMER_ID"] = Prompt.ask(
            "MCC Customer ID (login_customer_id)",
            default=existing_env.get("GOOGLE_ADS_LOGIN_CUSTOMER_ID", ""),
        )

    # ── Step 3: Business Hours ───────────────────────────────────────────────
    console.print("\n[bold]Step 3: Business Hours Confirmation[/bold]")
    console.print("[dim]Defaults are pre-filled for Angels Truck Care[/dim]")

    tz = Prompt.ask("Time zone", default=existing_env.get("BUSINESS_TIMEZONE", "America/Chicago"))
    new_env["BUSINESS_TIMEZONE"] = tz

    hours_start = Prompt.ask(
        "Opening hour (24h, e.g. 7 for 7 AM)",
        default=existing_env.get("BUSINESS_HOURS_START", "7"),
    )
    new_env["BUSINESS_HOURS_START"] = hours_start

    hours_end = Prompt.ask(
        "Closing hour (24h, e.g. 18 for 6 PM)",
        default=existing_env.get("BUSINESS_HOURS_END", "18"),
    )
    new_env["BUSINESS_HOURS_END"] = hours_end

    console.print("\n[bold]Confirming business info:[/bold]")
    console.print(f"  Name:    {existing_env.get('BUSINESS_NAME', 'Angels Truck Care')}")
    console.print(f"  Address: {existing_env.get('BUSINESS_ADDRESS', '4510 W 137th St, Crestwood, IL 60445')}")
    console.print(f"  Phone:   {existing_env.get('BUSINESS_PHONE', '(773) 675-7367')}")
    console.print(f"  Hours:   Mon–Fri {hours_start}:00–{hours_end}:00 {tz}")

    correct = Confirm.ask("Is this correct?", default=True)
    if not correct:
        new_env["BUSINESS_NAME"] = Prompt.ask("Business name", default=existing_env.get("BUSINESS_NAME", "Angels Truck Care"))
        new_env["BUSINESS_ADDRESS"] = Prompt.ask("Address", default=existing_env.get("BUSINESS_ADDRESS", ""))
        new_env["BUSINESS_PHONE"] = Prompt.ask("Phone", default=existing_env.get("BUSINESS_PHONE", "(773) 675-7367"))

    # ── Step 4: Call Conversion Tracking ────────────────────────────────────
    console.print("\n[bold]Step 4: Call Conversion Tracking[/bold]")
    console.print(
        "Recommended method: [bold]'Calls from Ads'[/bold] using a Google forwarding number.\n"
        "This tracks calls made directly from your ads.\n"
        "\nTo set up:\n"
        "  1. Google Ads → Tools → Conversions → + New\n"
        "  2. Select 'Phone Calls'\n"
        "  3. Select 'Calls from ads using a Google forwarding number'\n"
        "  4. Set conversion window: 60 days\n"
        "  5. Count: One (per interaction)\n"
        "  6. Mark as 'Primary' conversion action"
    )
    Confirm.ask("Understood — I'll set this up (or have already)", default=True)

    # ── Step 5: LLM (Optional) ───────────────────────────────────────────────
    console.print("\n[bold]Step 5: AI/LLM Integration (Optional)[/bold]")
    console.print(
        "[dim]If you add an Anthropic API key, the bot provides AI-powered analysis.\n"
        "Without it, the bot runs in rules-only mode (still fully functional).[/dim]"
    )
    add_llm = Confirm.ask("Add Anthropic API key?", default=False)
    if add_llm:
        new_env["ANTHROPIC_API_KEY"] = _prompt_secret(
            "Anthropic API Key",
            existing=existing_env.get("ANTHROPIC_API_KEY", ""),
        )

    # ── Step 6: Encryption Key ───────────────────────────────────────────────
    console.print("\n[bold]Step 6: Encryption Key[/bold]")
    if not existing_env.get("ENCRYPTION_KEY"):
        console.print("[dim]Generating a new Fernet encryption key...[/dim]")
        try:
            from cryptography.fernet import Fernet
            key = Fernet.generate_key().decode()
            new_env["ENCRYPTION_KEY"] = key
            console.print("[green]✅ Encryption key generated.[/green]")
        except ImportError:
            console.print("[yellow]⚠ cryptography not installed — run 'pip install cryptography'[/yellow]")
    else:
        console.print("[green]✅ Existing encryption key kept.[/green]")

    # ── Write .env ───────────────────────────────────────────────────────────
    write_env = Confirm.ask("\nSave configuration to .env?", default=True)
    if write_env:
        _write_env(env_path, new_env)
        console.print(f"\n[green]✅ Configuration saved to {env_path.absolute()}[/green]")
        console.print("[yellow]⚠  Keep .env secret — never commit to git.[/yellow]")

    console.print(Panel(
        "[bold green]Setup Complete![/bold green]\n\n"
        "Next steps:\n"
        "  1. [cyan]ads-copilot ingest[/cyan]    — Pull data from Google Ads\n"
        "  2. [cyan]ads-copilot audit[/cyan]     — Run account audit\n"
        "  3. [cyan]ads-copilot chat[/cyan]      — Start interactive chat\n"
        "  4. [cyan]ads-copilot report[/cyan]    — Weekly performance report",
        border_style="green",
    ))


def _prompt_secret(label: str, existing: str = "", instructions: str = "") -> str:
    """Prompt for a secret value, showing masked existing if present."""
    if instructions:
        console.print(f"  [dim]{instructions}[/dim]")
    if existing:
        masked = existing[:6] + "****" if len(existing) > 6 else "****"
        keep = Confirm.ask(f"  Keep existing {label} ({masked})?", default=True)
        if keep:
            return existing
    return Prompt.ask(f"  {label}", password=True, default="")


def _write_env(path: Path, env_dict: dict[str, str]) -> None:
    """Write environment variables to .env file."""
    lines = [
        "# Google Ads Copilot — Generated by setup wizard",
        "# DO NOT COMMIT THIS FILE",
        "",
    ]
    for k, v in env_dict.items():
        # Quote values with spaces
        if " " in v and not v.startswith('"'):
            v = f'"{v}"'
        lines.append(f"{k}={v}")
    path.write_text("\n".join(lines) + "\n")
