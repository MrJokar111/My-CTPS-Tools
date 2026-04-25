#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════════════════════════╗
║              JokarRecon v1.2 — by MrJokar111                   ║
║         Passive Recon + Footprint + OSINT Engine               ║
╚══════════════════════════════════════════════════════════════════╝

Install:
  pip install rich dnspython aiodns shodan aiohttp requests
"""

import asyncio
import aiohttp
import json
import os
import sys
import re
import time
import socket
import webbrowser
import argparse
import shutil
import subprocess
import requests
from pathlib import Path
from datetime import datetime
from urllib.parse import quote

# ── Rich UI ──────────────────────────────────────────────────────
try:
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn
    from rich.prompt import Prompt, Confirm
    from rich.text import Text
    from rich.columns import Columns
    from rich import box
    from rich.rule import Rule
    from rich.live import Live
    from rich.markup import escape
except ImportError:
    print("[!] Rich not installed. Run: pip install rich")
    sys.exit(1)

try:
    import dns.resolver
    import dns.exception
except ImportError:
    print("[!] dnspython not installed. Run: pip install dnspython")
    sys.exit(1)

try:
    import aiodns
except ImportError:
    print("[!] aiodns not installed. Run: pip install aiodns")
    sys.exit(1)

try:
    import shodan
except ImportError:
    print("[!] Shodan not installed. Run: pip install shodan")
    sys.exit(1)

console = Console()

# ── Version & Repo ────────────────────────────────────────────────
CURRENT_VERSION  = "1.2"
GITHUB_USER      = "MrJokar111"
GITHUB_REPO      = "My-CTPS-Tools"
GITHUB_FILE      = "JokarRecon/JokarRecon.py"
GITHUB_RAW_URL   = f"https://raw.githubusercontent.com/{GITHUB_USER}/{GITHUB_REPO}/main/{GITHUB_FILE}"
GITHUB_API_URL   = f"https://api.github.com/repos/{GITHUB_USER}/{GITHUB_REPO}/commits?path={GITHUB_FILE}&per_page=1"

# ── .env path (same folder as this script) ───────────────────────
ENV_PATH = Path(__file__).parent / ".env"

# ════════════════════════════════════════════════════════════════
# AUTO-UPDATE — silent check, ask only if update found
# ════════════════════════════════════════════════════════════════
def check_for_update() -> bool:
    """
    Fetches the latest version of JokarRecon.py from GitHub.
    Extracts the version string from the docstring.
    If newer → asks user → replaces file and restarts.
    Returns True if update was applied (caller should exit).
    """
    try:
        resp = requests.get(GITHUB_RAW_URL, timeout=8)
        if resp.status_code != 200:
            return False

        remote_code = resp.text
        # Extract version from remote file  (line: CURRENT_VERSION = "X.Y")
        match = re.search(r'CURRENT_VERSION\s*=\s*["\']([^"\']+)["\']', remote_code)
        if not match:
            return False

        remote_version = match.group(1)

        # Compare — simple float comparison works for X.Y scheme
        if float(remote_version) <= float(CURRENT_VERSION):
            return False

        # ── Update available ─────────────────────────────────────
        console.print()
        console.print(Panel(
            f"[bold yellow]New update available![/bold yellow]\n"
            f"  Current version : [red]v{CURRENT_VERSION}[/red]\n"
            f"  Latest version  : [green]v{remote_version}[/green]",
            title="[bold]🔄 JokarRecon Update[/bold]",
            border_style="yellow",
        ))

        if not Confirm.ask("[bold yellow]Do you want to update now?[/bold yellow]", default=True):
            console.print("[dim]Update skipped — running current version.[/dim]\n")
            return False

        # Backup current file
        script_path = Path(__file__).resolve()
        backup_path = script_path.with_suffix(".py.bak")
        shutil.copy(script_path, backup_path)

        # Write new version
        script_path.write_text(remote_code, encoding="utf-8")
        console.print(f"[green]✓[/green] Updated to v{remote_version} — restarting...\n")
        time.sleep(1)

        # Restart with same arguments
        os.execv(sys.executable, [sys.executable, str(script_path)] + sys.argv[1:])
        return True  # unreachable but for clarity

    except Exception:
        # Silent fail — update check should never crash the tool
        return False

# ════════════════════════════════════════════════════════════════
# FIRST-RUN SETUP WIZARD
# ════════════════════════════════════════════════════════════════
def load_env():
    """Load .env file into os.environ if it exists."""
    if not ENV_PATH.exists():
        return
    for line in ENV_PATH.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        os.environ.setdefault(key.strip(), val.strip())

def save_env(keys: dict):
    """Write keys to .env file."""
    lines = []
    if ENV_PATH.exists():
        # Keep existing lines that aren't being overwritten
        for line in ENV_PATH.read_text().splitlines():
            k = line.partition("=")[0].strip()
            if k not in keys:
                lines.append(line)
    for k, v in keys.items():
        if v:
            lines.append(f"{k}={v}")
    ENV_PATH.write_text("\n".join(lines) + "\n")

def first_run_wizard():
    """
    Shows setup wizard on first run (when .env doesn't exist).
    Collects API keys → saves to .env → clears terminal → continues.
    """
    os.system("clear")

    banner = """
[bold red]
     ██╗ ██████╗ ██╗  ██╗ █████╗ ██████╗
     ██║██╔═══██╗██║ ██╔╝██╔══██╗██╔══██╗
     ██║██║   ██║█████╔╝ ███████║██████╔╝
██   ██║██║   ██║██╔═██╗ ██╔══██║██╔══██╗
╚█████╔╝╚██████╔╝██║  ██╗██║  ██║██║  ██║
 ╚════╝  ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═╝[/bold red]
[bold yellow]             FIRST-RUN SETUP WIZARD[/bold yellow]
"""
    console.print(banner)
    console.print(Panel(
        "[bold]Welcome! This is your first time running JokarRecon.[/bold]\n\n"
        "Let's set up your API keys.\n"
        "[dim]Press Enter to skip any key you don't have — you can add it later.[/dim]",
        border_style="yellow",
        padding=(0, 2),
    ))
    console.print()

    apis = [
        {
            "key":   "SHODAN_API_KEY",
            "label": "Shodan API Key",
            "hint":  "account.shodan.io → find your API Key",
            "req":   False,
        },
        {
            "key":   "GITHUB_TOKEN",
            "label": "GitHub Token",
            "hint":  "github.com/settings/tokens → Generate new token (classic) → scope: public_repo",
            "req":   False,
        },
        {
            "key":   "GRAYHATWARFARE_KEY",
            "label": "GrayHatWarfare API Key  [dim](optional)[/dim]",
            "hint":  "grayhatwarfare.com → Account → API Key",
            "req":   False,
        },
    ]

    collected = {}
    for i, api in enumerate(apis, 1):
        console.print(f"[bold cyan][{i}/{len(apis)}][/bold cyan] [bold]{api['label']}[/bold]")
        console.print(f"      [dim]📌 {api['hint']}[/dim]")
        val = Prompt.ask(
            f"      [yellow]Enter key[/yellow]",
            default="",
            show_default=False,
        )
        val = val.strip()
        if val:
            collected[api["key"]] = val
            console.print(f"      [green]✓ Saved[/green]\n")
        else:
            console.print(f"      [dim]⏭  Skipped[/dim]\n")

    # Save to .env
    save_env(collected)

    # Summary
    console.print(Rule())
    console.print(f"[green]✓[/green] Settings saved to: [cyan]{ENV_PATH}[/cyan]")
    if collected:
        for k in collected:
            console.print(f"  [green]•[/green] {k}")
    else:
        console.print("  [yellow]⚠[/yellow]  No keys saved — tool will run in limited mode.")

    console.print()
    console.print("[dim]Initializing...[/dim]")
    time.sleep(1.5)

    # Clear terminal before starting the tool
    os.system("clear")

# ── Config — loaded after wizard/env ─────────────────────────────
def load_config():
    global SHODAN_API_KEY, GITHUB_TOKEN, GRAYHATWARFARE_KEY
    SHODAN_API_KEY     = os.environ.get("SHODAN_API_KEY", "")
    GITHUB_TOKEN       = os.environ.get("GITHUB_TOKEN", "")
    GRAYHATWARFARE_KEY = os.environ.get("GRAYHATWARFARE_KEY", "")

SHODAN_API_KEY     = ""
GITHUB_TOKEN       = ""
GRAYHATWARFARE_KEY = ""

CLOUDFLARE_RANGES = [
    "104.16.", "104.17.", "104.18.", "104.19.", "104.20.", "104.21.",
    "172.64.", "172.65.", "172.66.", "172.67.", "172.68.",
    "162.158.", "198.41.", "190.93.", "188.114.", "197.234.",
]
AWS_RANGES = ["52.", "54.", "18.", "34.", "35.", "13.", "3."]

GOOGLE_DORKS = [
    'site:{target} -www',
    'site:{target} filetype:pdf OR filetype:doc OR filetype:xls',
    'site:{target} inurl:admin OR inurl:login OR inurl:dashboard',
    'site:{target} intitle:"index of" OR intitle:"directory listing"',
    'site:{target} inurl:".env" OR inurl:"config" OR inurl:"backup"',
    'site:{target} "password" OR "secret" OR "api_key" filetype:txt',
    '"@{target}" email',
    'site:{target} inurl:api OR inurl:swagger OR inurl:graphql',
    'site:{target} ext:php OR ext:asp OR ext:jsp',
    '"error" site:{target} OR "{target}" "sql syntax"',
]

# ── Banner ────────────────────────────────────────────────────────
def print_banner():
    banner = """
[bold red]
     ██╗ ██████╗ ██╗  ██╗ █████╗ ██████╗
     ██║██╔═══██╗██║ ██╔╝██╔══██╗██╔══██╗
     ██║██║   ██║█████╔╝ ███████║██████╔╝
██   ██║██║   ██║██╔═██╗ ██╔══██║██╔══██╗
╚█████╔╝╚██████╔╝██║  ██╗██║  ██║██║  ██║
 ╚════╝  ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═╝[/bold red]
[bold yellow]          R E C O N    T O O L    v1.1[/bold yellow]
[dim]          Passive • OSINT • Footprint[/dim]
"""
    console.print(banner)

# ════════════════════════════════════════════════════════════════
# MODULE 1 — Subdomains via crt.sh
# ════════════════════════════════════════════════════════════════
async def fetch_subdomains(session: aiohttp.ClientSession, target: str) -> list[str]:
    url = f"https://crt.sh/?q=%.{target}&output=json"
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=20)) as resp:
            if resp.status != 200:
                return []
            data = await resp.json(content_type=None)
            subdomains = set()
            for entry in data:
                names = entry.get("name_value", "")
                for name in names.split("\n"):
                    name = name.strip().lower()
                    if name.endswith(f".{target}") or name == target:
                        if "*" not in name:
                            subdomains.add(name)
            return sorted(subdomains)
    except Exception as e:
        console.print(f"[yellow][crt.sh][/yellow] Error: {e}")
        return []

# ════════════════════════════════════════════════════════════════
# MODULE 2 — DNS Analyzer (Async via aiodns)
# ════════════════════════════════════════════════════════════════
def is_cdn_ip(ip: str) -> tuple[bool, str]:
    for prefix in CLOUDFLARE_RANGES:
        if ip.startswith(prefix):
            return True, "Cloudflare"
    for prefix in AWS_RANGES:
        if ip.startswith(prefix):
            return True, "AWS"
    return False, ""

# ── Async resolvers (used in Phase 1 for subdomains — non-blocking) ──
async def async_resolve_a(resolver: aiodns.DNSResolver, domain: str) -> list[str]:
    """Async A record lookup — never blocks the event loop."""
    try:
        result = await resolver.query(domain, "A")
        return [r.host for r in result]
    except Exception:
        return []

async def async_resolve_subdomain_batch(
    subdomains: list[str],
    concurrency: int = 50,
) -> dict[str, dict]:
    """
    Resolve all subdomains concurrently with a semaphore to cap DNS flood.
    Returns {subdomain: {"ips": [...], "real_ips": [...], "cdn": [...]}}
    """
    resolver = aiodns.DNSResolver()
    sem = asyncio.Semaphore(concurrency)
    results: dict[str, dict] = {}

    async def resolve_one(sub: str):
        async with sem:
            ips = await async_resolve_a(resolver, sub)
        real, cdn = [], []
        for ip in ips:
            is_c, cdn_name = is_cdn_ip(ip)
            if is_c:
                cdn.append(cdn_name)
            else:
                real.append(ip)
        results[sub] = {"ips": ips, "real_ips": real, "cdn": list(set(cdn))}

    await asyncio.gather(*[resolve_one(s) for s in subdomains])
    return results

# ── Sync resolvers — used ONLY for the main target's TXT/MX/NS records ──
# (These run once on a single domain, so blocking is not a problem here)
def _sync_resolve(domain: str, rtype: str) -> list[str]:
    try:
        if rtype == "A":
            return [str(r) for r in dns.resolver.resolve(domain, "A")]
        if rtype == "TXT":
            return [str(r) for r in dns.resolver.resolve(domain, "TXT")]
        if rtype == "MX":
            return [str(r.exchange) for r in dns.resolver.resolve(domain, "MX")]
        if rtype == "NS":
            return [str(r) for r in dns.resolver.resolve(domain, "NS")]
    except Exception:
        return []
    return []

def analyze_dns(target: str) -> dict:
    """Analyze the root domain only — single-domain, sync is fine here."""
    all_ips = _sync_resolve(target, "A")
    real_ips, cdn_filtered = [], []
    for ip in all_ips:
        is_c, cdn_name = is_cdn_ip(ip)
        if is_c:
            cdn_filtered.append((ip, cdn_name))
        else:
            real_ips.append(ip)
    return {
        "ips": all_ips,
        "txt": _sync_resolve(target, "TXT"),
        "mx":  _sync_resolve(target, "MX"),
        "ns":  _sync_resolve(target, "NS"),
        "cdn_filtered": cdn_filtered,
        "real_ips": real_ips,
    }

# ════════════════════════════════════════════════════════════════
# MODULE 3 — Shodan Passive Scan
# ════════════════════════════════════════════════════════════════
def shodan_lookup(ip: str) -> dict:
    if not SHODAN_API_KEY:
        return {"error": "No Shodan API key"}
    try:
        api = shodan.Shodan(SHODAN_API_KEY)
        host = api.host(ip)
        ports = [item["port"] for item in host.get("data", [])]
        vulns = list(host.get("vulns", {}).keys())
        banners = []
        for item in host.get("data", [])[:5]:
            b = item.get("product", "") or item.get("http", {}).get("server", "")
            if b:
                banners.append(f"{item['port']}/{b}")
        return {
            "ip": ip,
            "org": host.get("org", "Unknown"),
            "os": host.get("os", "Unknown"),
            "ports": ports,
            "vulns": vulns,
            "banners": banners,
            "country": host.get("country_name", ""),
            "city": host.get("city", ""),
            "hostnames": host.get("hostnames", []),
            "tags": host.get("tags", []),
        }
    except shodan.APIError as e:
        return {"error": str(e)}
    except Exception as e:
        return {"error": str(e)}

# ════════════════════════════════════════════════════════════════
# MODULE 4 — OSINT Engine
# ════════════════════════════════════════════════════════════════
async def search_github_leaks(session: aiohttp.ClientSession, target: str) -> list[dict]:
    # ── Fix 2: Explicit SKIPPED — never silently pass ──────────────
    if not GITHUB_TOKEN:
        return [{"skipped": True, "reason": "GITHUB_TOKEN missing — leak scan was NOT performed"}]

    headers = {
        "Authorization": f"token {GITHUB_TOKEN}",
        "Accept": "application/vnd.github.v3+json",
    }

    # ── Fix 3: Precise queries — in:file + extension filters to cut false positives ──
    queries = [
        # Credentials hardcoded in source files (not README noise)
        f'"{target}" password in:file extension:env',
        f'"{target}" password in:file extension:py',
        f'"{target}" password in:file extension:js',
        # API/secret tokens — scoped to config/secret files
        f'"{target}" secret OR api_key in:file extension:json',
        f'"{target}" secret OR api_key in:file extension:yaml',
        # DB connection strings — highest signal for real leaks
        f'"{target}" DB_PASSWORD OR DATABASE_URL in:file',
        # Private keys / credentials files
        f'"{target}" BEGIN RSA PRIVATE KEY in:file',
    ]

    results = []
    for q in queries:
        url = f"https://api.github.com/search/code?q={quote(q)}&per_page=5"
        try:
            async with session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    for item in data.get("items", []):
                        results.append({
                            "repo": item["repository"]["full_name"],
                            "file": item["name"],
                            "url": item["html_url"],
                            "query": q,
                        })
                elif resp.status == 403:
                    results.append({"warning": "GitHub rate limit hit — wait 60s"})
                    break
                elif resp.status == 422:
                    # Query too complex for GitHub — skip silently
                    continue
        except Exception as e:
            results.append({"error": str(e)})
        # Small delay between queries to avoid secondary rate limit
        await asyncio.sleep(1)

    return results

async def search_grayhatwarfare(session: aiohttp.ClientSession, target: str) -> list[dict]:
    if not GRAYHATWARFARE_KEY:
        return [{"warning": "No GrayHatWarfare key — skipping bucket search"}]
    url = f"https://buckets.grayhatwarfare.com/api/v2/files?keywords={target}&limit=20&access_token={GRAYHATWARFARE_KEY}"
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=15)) as resp:
            if resp.status == 200:
                data = await resp.json()
                buckets = []
                for f in data.get("files", []):
                    buckets.append({
                        "bucket": f.get("bucket", ""),
                        "filename": f.get("filename", ""),
                        "url": f.get("url", ""),
                    })
                return buckets
            return [{"warning": f"GrayHatWarfare status: {resp.status}"}]
    except Exception as e:
        return [{"error": str(e)}]

async def search_urlscan(session: aiohttp.ClientSession, target: str) -> list[dict]:
    url = f"https://urlscan.io/api/v1/search/?q=domain:{target}&size=10"
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=15)) as resp:
            if resp.status == 200:
                data = await resp.json()
                results = []
                for r in data.get("results", []):
                    results.append({
                        "url": r.get("page", {}).get("url", ""),
                        "ip": r.get("page", {}).get("ip", ""),
                        "server": r.get("page", {}).get("server", ""),
                        "status": r.get("page", {}).get("status", ""),
                    })
                return results
            return []
    except Exception as e:
        return []

# ════════════════════════════════════════════════════════════════
# PHASE 2 — Print Results (Rich UI)
# ════════════════════════════════════════════════════════════════
def print_subdomains_table(subdomains: list[str], ip_map: dict):
    """
    ip_map = {subdomain: {"ips": [...], "real_ips": [...], "cdn": [...]}}
    All resolution was done async in Phase 1 — we just display here, zero blocking.
    """
    table = Table(
        title=f"[bold]Subdomains Found ({len(subdomains)})[/bold]",
        box=box.ROUNDED,
        border_style="blue",
        header_style="bold cyan",
        show_lines=True,
    )
    table.add_column("#", style="dim", width=4)
    table.add_column("Subdomain", style="cyan")
    table.add_column("Real IPs", style="green")
    table.add_column("CDN?", style="yellow")

    for i, sub in enumerate(subdomains, 1):
        info = ip_map.get(sub, {"real_ips": [], "cdn": []})
        ip_str  = ", ".join(info["real_ips"]) if info["real_ips"] else "[dim]cdn / unresolved[/dim]"
        cdn_str = ", ".join(info["cdn"])       if info["cdn"]      else "[green]No[/green]"
        table.add_row(str(i), sub, ip_str, cdn_str)

    console.print(table)

def print_dns_panel(dns_data: dict, target: str):
    lines = []
    lines.append(f"[bold cyan]A Records:[/bold cyan]  {', '.join(dns_data['ips']) or 'None'}")
    lines.append(f"[bold yellow]Real IPs:[/bold yellow]   {', '.join(dns_data['real_ips']) or 'None (behind CDN)'}")
    if dns_data["cdn_filtered"]:
        cdns = [f"{ip} ({name})" for ip, name in dns_data["cdn_filtered"]]
        lines.append(f"[bold red]CDN IPs:[/bold red]    {', '.join(cdns)}")
    lines.append(f"[bold magenta]NS:[/bold magenta]         {' | '.join(dns_data['ns'][:3]) or 'None'}")
    lines.append(f"[bold blue]MX:[/bold blue]         {' | '.join(dns_data['mx'][:3]) or 'None'}")
    if dns_data["txt"]:
        lines.append(f"[bold green]TXT:[/bold green]        {dns_data['txt'][0][:80]}")

    console.print(Panel(
        "\n".join(lines),
        title=f"[bold]DNS Analysis — {target}[/bold]",
        border_style="blue",
        padding=(0, 2),
    ))

def print_shodan_table(shodan_results: list[dict]):
    if not shodan_results:
        console.print("[dim]No Shodan results[/dim]")
        return

    table = Table(
        title="[bold]Shodan — Open Ports & Vulnerabilities[/bold]",
        box=box.ROUNDED,
        border_style="red",
        header_style="bold red",
        show_lines=True,
    )
    table.add_column("IP", style="cyan")
    table.add_column("Org", style="white")
    table.add_column("Location")
    table.add_column("Open Ports", style="yellow")
    table.add_column("CVEs", style="red")
    table.add_column("Services", style="green")

    for r in shodan_results:
        if "error" in r:
            table.add_row(r.get("ip", "?"), f"[red]{r['error']}[/red]", "", "", "", "")
            continue
        ports_str = ", ".join(str(p) for p in r["ports"][:10])
        if len(r["ports"]) > 10:
            ports_str += f" +{len(r['ports'])-10} more"
        vulns_str = "\n".join(r["vulns"][:3]) if r["vulns"] else "[green]None[/green]"
        svc_str = "\n".join(r["banners"][:3])
        loc = f"{r['city']}, {r['country']}" if r["city"] else r["country"]
        table.add_row(r["ip"], r["org"], loc, ports_str, vulns_str, svc_str)

    console.print(table)

def print_github_leaks(leaks: list[dict]):
    # ── Fix 2: Distinguish SKIPPED from "scanned and found nothing" ──
    skipped = next((l for l in leaks if l.get("skipped")), None)
    if skipped:
        console.print(Panel(
            f"[bold red]⛔  [SKIPPED] {skipped['reason']}[/bold red]\n"
            "[dim]Set GITHUB_TOKEN env var to enable this module.[/dim]",
            border_style="red",
            padding=(0, 2),
        ))
        return

    real     = [l for l in leaks if "repo"    in l]
    warnings = [l for l in leaks if "warning" in l or "error" in l]

    for w in warnings:
        msg = w.get("warning") or w.get("error", "")
        console.print(f"  [yellow]⚠[/yellow]  {msg}")

    if not real:
        # Only say "clean" when we actually ran the scan
        console.print("  [green]✓[/green]  GitHub scanned — no obvious leaks found")
        return

    table = Table(
        title="[bold red]GitHub — Potential Leaks[/bold red]",
        box=box.SIMPLE_HEAVY,
        border_style="red",
        header_style="bold red",
    )
    table.add_column("Repo", style="cyan")
    table.add_column("File", style="yellow")
    table.add_column("Query", style="dim")
    table.add_column("URL", style="blue")

    for l in real[:15]:
        table.add_row(l["repo"], l["file"], l["query"], l["url"])

    console.print(table)

def print_buckets(buckets: list[dict]):
    real = [b for b in buckets if "bucket" in b]
    warnings = [b for b in buckets if "warning" in b or "error" in b]

    for w in warnings:
        msg = w.get("warning") or w.get("error", "")
        console.print(f"  [yellow]⚠[/yellow]  {msg}")

    if not real:
        console.print("  [green]✓[/green]  No public buckets found")
        return

    table = Table(
        title="[bold]Public S3/GCS Buckets[/bold]",
        box=box.SIMPLE_HEAVY,
        border_style="yellow",
        header_style="bold yellow",
    )
    table.add_column("Bucket", style="cyan")
    table.add_column("Filename", style="yellow")
    table.add_column("URL", style="blue")

    for b in real[:15]:
        table.add_row(b["bucket"], b["filename"], b["url"])

    console.print(table)

def print_urlscan(results: list[dict]):
    if not results:
        console.print("  [dim]No urlscan results[/dim]")
        return

    table = Table(
        title="[bold]URLScan.io — Crawled Pages[/bold]",
        box=box.SIMPLE_HEAVY,
        header_style="bold magenta",
    )
    table.add_column("URL", style="cyan", max_width=50)
    table.add_column("IP", style="yellow")
    table.add_column("Server", style="green")
    table.add_column("Status", style="white")

    for r in results[:10]:
        table.add_row(
            r["url"][:50],
            r["ip"],
            r["server"] or "?",
            str(r["status"]),
        )
    console.print(table)

# ════════════════════════════════════════════════════════════════
# PHASE 3 — Google Dorks Engine
# ════════════════════════════════════════════════════════════════
def run_dorks_engine(target: str):
    console.print(Rule("[bold yellow]Phase 3 — Google Dorks Engine[/bold yellow]"))
    console.print()

    dorks = [d.replace("{target}", target) for d in GOOGLE_DORKS]

    console.print("[dim]Generated dorks:[/dim]")
    for i, d in enumerate(dorks, 1):
        console.print(f"  [cyan]{i:02d}[/cyan]  {d}")
    console.print()

    if not Confirm.ask("[bold yellow]Initialize Dorks Recon Engine?[/bold yellow]", default=False):
        console.print("[dim]Skipping dorks engine...[/dim]")
        return

    def open_dorks(dork_list: list[str], start_idx: int):
        for i, dork in enumerate(dork_list, start_idx):
            url = f"https://www.google.com/search?q={quote(dork)}"
            console.print(f"  [green]►[/green] Opening dork [{i}]: [dim]{dork}[/dim]")
            webbrowser.open(url)
            time.sleep(0.5)

    console.print("\n[bold]Opening dorks 1-5...[/bold]")
    open_dorks(dorks[:5], 1)
    Prompt.ask("\n[yellow]Press Enter to load the next 5 dorks[/yellow]")
    console.print("\n[bold]Opening dorks 6-10...[/bold]")
    open_dorks(dorks[5:], 6)
    console.print("[green]✓ All dorks opened.[/green]")

# ════════════════════════════════════════════════════════════════
# PHASE 4 — Report Generation
# ════════════════════════════════════════════════════════════════
def generate_html_report(target: str, data: dict) -> str:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    subdomains = data.get("subdomains", [])
    dns_data = data.get("dns", {})
    shodan_data = data.get("shodan", [])
    github_skipped = any(l.get("skipped") for l in data.get("github", []))
    github_data = [l for l in data.get("github", []) if "repo" in l]
    bucket_data = [b for b in data.get("buckets", []) if "bucket" in b]
    urlscan_data = data.get("urlscan", [])

    def rows(items, keys):
        return "".join(
            "<tr>" + "".join(f"<td>{escape(str(item.get(k,''))[:80])}</td>" for k in keys) + "</tr>"
            for item in items
        )

    # Build Shodan rows separately — avoids nested f-string with escaped quotes (SyntaxError)
    shodan_rows = []
    for r in shodan_data:
        if "ip" not in r:
            continue
        ports_str  = ", ".join(str(p) for p in r.get("ports", []))
        vulns_str  = "".join(f'<span class="badge red">{v}</span> ' for v in r.get("vulns", []))
        banner_str = ", ".join(r.get("banners", []))
        loc        = f"{r.get('city','')}, {r.get('country','')}".strip(", ")
        shodan_rows.append(
            f"<tr>"
            f"<td>{r.get('ip','')}</td>"
            f"<td>{r.get('org','')}</td>"
            f"<td>{loc}</td>"
            f"<td>{ports_str}</td>"
            f"<td>{vulns_str}</td>"
            f"<td>{banner_str}</td>"
            f"</tr>"
        )
    shodan_html_rows = "".join(shodan_rows)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>JokarRecon Report — {target}</title>
<style>
  :root {{ --bg: #0d1117; --card: #161b22; --border: #30363d; --text: #e6edf3; --dim: #8b949e; --blue: #58a6ff; --green: #56d364; --red: #f85149; --yellow: #e3b341; }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ background: var(--bg); color: var(--text); font-family: 'Segoe UI', monospace; padding: 2rem; }}
  h1 {{ font-size: 2rem; color: var(--red); margin-bottom: 0.25rem; }}
  .meta {{ color: var(--dim); font-size: 0.85rem; margin-bottom: 2rem; }}
  .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 8px; padding: 1.5rem; margin-bottom: 1.5rem; }}
  h2 {{ font-size: 1.1rem; margin-bottom: 1rem; color: var(--blue); border-bottom: 1px solid var(--border); padding-bottom: 0.5rem; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.85rem; }}
  th {{ text-align: left; padding: 8px 12px; background: rgba(255,255,255,0.05); color: var(--dim); font-weight: 600; }}
  td {{ padding: 8px 12px; border-top: 1px solid var(--border); word-break: break-all; }}
  tr:hover td {{ background: rgba(255,255,255,0.03); }}
  .badge {{ display: inline-block; padding: 2px 8px; border-radius: 12px; font-size: 0.75rem; font-weight: 600; }}
  .red {{ background: rgba(248,81,73,0.2); color: var(--red); }}
  .green {{ background: rgba(86,211,100,0.2); color: var(--green); }}
  .yellow {{ background: rgba(227,179,65,0.2); color: var(--yellow); }}
  .stat-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 1rem; margin-bottom: 1.5rem; }}
  .stat {{ background: var(--card); border: 1px solid var(--border); border-radius: 8px; padding: 1rem; text-align: center; }}
  .stat-num {{ font-size: 2rem; font-weight: 700; color: var(--blue); }}
  .stat-label {{ font-size: 0.75rem; color: var(--dim); margin-top: 4px; }}
</style>
</head>
<body>
<h1>💀 JokarRecon Report</h1>
<p class="meta">Target: <strong>{target}</strong> &nbsp;|&nbsp; Generated: {ts}</p>

<div class="stat-grid">
  <div class="stat"><div class="stat-num">{len(subdomains)}</div><div class="stat-label">Subdomains</div></div>
  <div class="stat"><div class="stat-num">{len(dns_data.get('real_ips', []))}</div><div class="stat-label">Real IPs</div></div>
  <div class="stat"><div class="stat-num">{sum(len(r.get('ports',[])) for r in shodan_data if 'ports' in r)}</div><div class="stat-label">Open Ports</div></div>
  <div class="stat"><div class="stat-num">{sum(len(r.get('vulns',[])) for r in shodan_data if 'vulns' in r)}</div><div class="stat-label">CVEs Found</div></div>
  <div class="stat"><div class="stat-num" style="{'color:var(--red)' if github_skipped else ''}">{'"SKIP"' if github_skipped else len(github_data)}</div><div class="stat-label">GitHub Leaks</div></div>
  <div class="stat"><div class="stat-num">{len(bucket_data)}</div><div class="stat-label">Public Buckets</div></div>
</div>

<div class="card">
  <h2>Subdomains ({len(subdomains)})</h2>
  <table>
    <tr><th>#</th><th>Subdomain</th><th>IPs</th></tr>
    {"".join(f"<tr><td>{i}</td><td>{s}</td><td>{', '.join(resolve_domain(s))}</td></tr>" for i,s in enumerate(subdomains,1))}
  </table>
</div>

<div class="card">
  <h2>DNS Analysis</h2>
  <table>
    <tr><th>Type</th><th>Values</th></tr>
    <tr><td>A (Real IPs)</td><td>{', '.join(dns_data.get('real_ips', [])) or 'None'}</td></tr>
    <tr><td>CDN IPs</td><td>{', '.join(f"{ip} ({n})" for ip,n in dns_data.get('cdn_filtered', [])) or 'None'}</td></tr>
    <tr><td>MX</td><td>{', '.join(dns_data.get('mx', [])) or 'None'}</td></tr>
    <tr><td>NS</td><td>{', '.join(dns_data.get('ns', [])) or 'None'}</td></tr>
    <tr><td>TXT</td><td>{'<br>'.join(dns_data.get('txt', [])) or 'None'}</td></tr>
  </table>
</div>

<div class="card">
  <h2>Shodan Results</h2>
  <table>
    <tr><th>IP</th><th>Org</th><th>Location</th><th>Ports</th><th>CVEs</th><th>Services</th></tr>
    {shodan_html_rows}
  </table>
</div>

<div class="card">
  <h2>GitHub Leaks ({len(github_data)}{'<span class="badge red" style="margin-left:8px">SKIPPED — No Token</span>' if github_skipped else ''})</h2>
  {'<p style="color:var(--red);font-weight:600;padding:8px 0">⛔ GITHUB_TOKEN was not set — this module did NOT run. Results above may give false assurance.</p>' if github_skipped else ''}
  <table>
    <tr><th>Repo</th><th>File</th><th>Query</th><th>URL</th></tr>
    {"".join(f'<tr><td>{l["repo"]}</td><td>{l["file"]}</td><td>{l["query"]}</td><td><a href="{l["url"]}" style="color:var(--blue)">{l["url"][:60]}</a></td></tr>' for l in github_data)}
  </table>
</div>

<div class="card">
  <h2>Public Buckets ({len(bucket_data)})</h2>
  <table>
    <tr><th>Bucket</th><th>Filename</th><th>URL</th></tr>
    {"".join(f'<tr><td>{b["bucket"]}</td><td>{b["filename"]}</td><td><a href="{b["url"]}" style="color:var(--blue)">{b["url"][:60]}</a></td></tr>' for b in bucket_data)}
  </table>
</div>

<div class="card">
  <h2>URLScan.io ({len(urlscan_data)})</h2>
  <table>
    <tr><th>URL</th><th>IP</th><th>Server</th><th>Status</th></tr>
    {"".join(f'<tr><td>{r["url"][:60]}</td><td>{r["ip"]}</td><td>{r["server"]}</td><td>{r["status"]}</td></tr>' for r in urlscan_data)}
  </table>
</div>

</body>
</html>"""
    return html

def save_reports(target: str, data: dict):
    safe = target.replace(".", "_")
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")

    # JSON
    json_path = f"{safe}_report_{ts}.json"
    with open(json_path, "w") as f:
        json.dump(data, f, indent=2, default=str)

    # HTML
    html_path = f"{safe}_report_{ts}.html"
    html = generate_html_report(target, data)
    with open(html_path, "w") as f:
        f.write(html)

    return json_path, html_path

# ════════════════════════════════════════════════════════════════
# MAIN ORCHESTRATOR
# ════════════════════════════════════════════════════════════════
async def run(target: str, skip_shodan: bool, skip_osint: bool):
    print_banner()
    console.print(Panel(
        f"[bold cyan]Target:[/bold cyan] [bold white]{target}[/bold white]\n"
        f"[bold cyan]Time:[/bold cyan]   [dim]{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}[/dim]",
        title="[bold red]JOKAR RECON[/bold red]",
        border_style="red",
    ))

    all_data = {"target": target, "timestamp": str(datetime.now())}

    async with aiohttp.ClientSession() as session:

        # ── Phase 1: Async Recon ──────────────────────────────
        console.print(Rule("[bold blue]Phase 1 — Async Recon[/bold blue]"))

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(bar_width=30),
            console=console,
        ) as progress:
            t1 = progress.add_task("[cyan]Mod 1: Subdomains (crt.sh)...", total=1)
            t2 = progress.add_task("[yellow]Mod 2: DNS Analysis...", total=1)
            t3 = progress.add_task("[red]Mod 3: Shodan Passive Scan...", total=1)
            t4 = progress.add_task("[magenta]Mod 4: OSINT Engine...", total=1)

            # Run subdomains + DNS + OSINT concurrently
            sub_task = asyncio.create_task(fetch_subdomains(session, target))
            gh_task  = asyncio.create_task(search_github_leaks(session, target)) if not skip_osint else asyncio.create_task(asyncio.sleep(0))
            ghw_task = asyncio.create_task(search_grayhatwarfare(session, target)) if not skip_osint else asyncio.create_task(asyncio.sleep(0))
            url_task = asyncio.create_task(search_urlscan(session, target))

            subdomains = await sub_task
            progress.update(t1, completed=1, description=f"[cyan]Mod 1: {len(subdomains)} subdomains found")

            # ── Async DNS resolution for all subdomains (aiodns, non-blocking) ──
            ip_map = await async_resolve_subdomain_batch(subdomains)
            all_data["ip_map"] = ip_map

            dns_data = analyze_dns(target)
            all_data["dns"] = dns_data
            progress.update(t2, completed=1, description=f"[yellow]Mod 2: DNS done — {len(dns_data['real_ips'])} real IPs")

            shodan_results = []
            if not skip_shodan and SHODAN_API_KEY:
                all_ips = list(set(dns_data["real_ips"]))
                for ip in all_ips[:5]:
                    result = shodan_lookup(ip)
                    result["ip"] = ip
                    shodan_results.append(result)
            all_data["shodan"] = shodan_results
            progress.update(t3, completed=1, description=f"[red]Mod 3: {len(shodan_results)} IPs scanned")

            github_leaks = await gh_task if not skip_osint else []
            buckets = await ghw_task if not skip_osint else []
            urlscan = await url_task
            all_data["github"] = github_leaks if isinstance(github_leaks, list) else []
            all_data["buckets"] = buckets if isinstance(buckets, list) else []
            all_data["urlscan"] = urlscan
            progress.update(t4, completed=1, description=f"[magenta]Mod 4: OSINT done")

        all_data["subdomains"] = subdomains

    # ── Phase 2: Display Results ──────────────────────────────
    console.print()
    console.print(Rule("[bold blue]Phase 2 — Results[/bold blue]"))
    console.print()

    console.print("[bold cyan][ Subdomains ][/bold cyan]")
    print_subdomains_table(subdomains, ip_map)
    console.print()

    console.print("[bold cyan][ DNS Analysis ][/bold cyan]")
    print_dns_panel(dns_data, target)
    console.print()

    if shodan_results:
        console.print("[bold cyan][ Shodan Results ][/bold cyan]")
        print_shodan_table(shodan_results)
        console.print()

    console.print("[bold cyan][ GitHub Leaks ][/bold cyan]")
    print_github_leaks(all_data["github"])
    console.print()

    console.print("[bold cyan][ Public Buckets ][/bold cyan]")
    print_buckets(all_data["buckets"])
    console.print()

    console.print("[bold cyan][ URLScan.io ][/bold cyan]")
    print_urlscan(urlscan)
    console.print()

    # ── Phase 3: Dorks ───────────────────────────────────────
    run_dorks_engine(target)

    # ── Phase 4: Reports ─────────────────────────────────────
    console.print()
    console.print(Rule("[bold blue]Phase 4 — Reports[/bold blue]"))
    console.print()

    if Confirm.ask("[bold]Generate report files?[/bold]", default=True):
        json_path, html_path = save_reports(target, all_data)
        console.print(f"  [green]✓[/green]  JSON → [cyan]{json_path}[/cyan]")
        console.print(f"  [green]✓[/green]  HTML → [cyan]{html_path}[/cyan]")
        if Confirm.ask("Open HTML report in browser?", default=True):
            webbrowser.open(f"file://{os.path.abspath(html_path)}")

    console.print()
    console.print(Panel(
        "[bold green]Recon complete![/bold green] Stay legal, stay ethical.",
        border_style="green",
    ))

# ════════════════════════════════════════════════════════════════
# CLI Entry Point
# ════════════════════════════════════════════════════════════════
def main():
    # ── Step 1: First-run wizard (only if .env doesn't exist yet) ──
    if not ENV_PATH.exists():
        first_run_wizard()

    # ── Step 2: Load .env into environment ───────────────────────
    load_env()
    load_config()

    # ── Step 3: Silent auto-update check ─────────────────────────
    check_for_update()   # restarts via os.execv if update applied

    # ── Step 4: Parse CLI args & run ─────────────────────────────
    parser = argparse.ArgumentParser(
        description="JokarRecon — Passive Recon & Footprint Tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python JokarRecon.py example.com
  python JokarRecon.py example.com --no-shodan
  python JokarRecon.py example.com --no-osint
  python JokarRecon.py example.com --no-shodan --no-osint
  python JokarRecon.py --setup          (re-run the setup wizard)
        """,
    )
    parser.add_argument("target", nargs="?", help="Target domain (e.g. example.com)")
    parser.add_argument("--no-shodan", action="store_true", help="Skip Shodan scan")
    parser.add_argument("--no-osint",  action="store_true", help="Skip GitHub + GrayHatWarfare")
    parser.add_argument("--setup",     action="store_true", help="Re-run the setup wizard")
    args = parser.parse_args()

    # --setup flag → re-run wizard anytime
    if args.setup:
        ENV_PATH.unlink(missing_ok=True)
        first_run_wizard()
        load_env()
        load_config()

    if not args.target:
        parser.print_help()
        sys.exit(0)

    target = args.target.lower().strip().removeprefix("http://").removeprefix("https://").rstrip("/")
    if not re.match(r'^[a-z0-9][a-z0-9\-\.]+\.[a-z]{2,}$', target):
        console.print(f"[red][!] Invalid domain: {target}[/red]")
        sys.exit(1)

    asyncio.run(run(target, args.no_shodan, args.no_osint))

if __name__ == "__main__":
    main()