#!/usr/bin/env python3
"""
CoastHook Programmatic SEO & Live Forecast Static Generator (GitHub Pages: docs/)
Fetches all live WA Squid Piers (16), Salmon Boat Ramps (32), and WA Steelhead Rivers (10)
from CoastHook's public /planner/7day endpoint and renders:
  - docs/piers/index.html + 16 pier pages (with inline SVG night tide curves & 7-day tables)
  - docs/ramps/index.html + 32 ramp pages (with inline SVG daytime tide curves, NOAA stations & 7-day tables)
  - docs/rivers/index.html + 10 river pages (with inline SVG 48h USGS + 7d NWPS hydrographs, WDFW access sites & 7-day tables)
  - Live Puget Sound pulse block injected into docs/index.html
  - docs/sitemap.xml + docs/robots.txt
Zero external dependencies; safe to re-run anytime.
"""
import html
import json
import math
import os
import re
import subprocess
import urllib.parse
from datetime import datetime, timedelta, timezone

BASE_URL = "https://coasthook.com"
API_BASE = "https://weather-gemini-backend-j4akgfjmya-uc.a.run.app"
IOS_APP_ID = "6785412778"
IOS_BASE_URL = "https://apps.apple.com/us/app/coasthook-puget-sound-fishing/id6785412778"
ANDROID_BASE_URL = "https://play.google.com/store/apps/details?id=com.onwatermarine.app"
APPLE_PROVIDER_TOKEN = os.environ.get("COASTHOOK_APPLE_PT", "129099785").strip()
PRIVACY_LASTMOD = "2026-12-29"
TERMS_LASTMOD = "2026-12-13"
DOWNLOAD_LASTMOD = "2026-12-29"
WC_EXPANSION_LASTMOD = "2026-12-29"
_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DOCS_DIR = _REPO_ROOT if os.path.exists(os.path.join(_REPO_ROOT, "CNAME")) else os.path.join(_REPO_ROOT, "docs")
LIVE_SITE_DIR = "/Users/rayli/project/salmonFishingAssistant/coasthook-site"


def ios_store_url(campaign="web_cta"):
    ct = re.sub(r"[^a-zA-Z0-9_-]", "", str(campaign or "web_cta"))[:40] or "web_cta"
    params = []
    if APPLE_PROVIDER_TOKEN:
        params.append(f"pt={urllib.parse.quote(APPLE_PROVIDER_TOKEN)}")
    params.append(f"ct={urllib.parse.quote(ct)}")
    params.append("mt=8")
    return f"{IOS_BASE_URL}?{'&'.join(params)}"


def android_store_url(campaign="web_cta", medium="pseo_cta"):
    ct = re.sub(r"[^a-zA-Z0-9_-]", "", str(campaign or "web_cta"))[:40] or "web_cta"
    med = re.sub(r"[^a-zA-Z0-9_-]", "", str(medium or "pseo_cta"))[:32] or "pseo_cta"
    ref = f"utm_source=coasthook_web&utm_medium={med}&utm_campaign={ct}"
    return f"{ANDROID_BASE_URL}&referrer={urllib.parse.quote(ref, safe='')}"


def make_breadcrumb_ld(items):
    """Build schema.org BreadcrumbList from [(name, absolute_url), ...]."""
    return {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": idx, "name": label, "item": url}
            for idx, (label, url) in enumerate(items, start=1)
        ],
    }

FAVICON_DATA_URI = (
    "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E"
    "%3Crect width='32' height='32' rx='7' fill='%230D1924'/%3E"
    "%3Cpath d='M20 6v12a5 5 0 0 1-10 0v-2' fill='none' stroke='%232DD4BF' stroke-width='2.6' stroke-linecap='round'/%3E"
    "%3Cpolyline points='7 18 10 14 13 18' fill='none' stroke='%232DD4BF' stroke-width='2.4' stroke-linecap='round' stroke-linejoin='round'/%3E"
    "%3Ccircle cx='20' cy='6' r='2' fill='%232DD4BF'/%3E%3C/svg%3E"
)

BRAND_SVG = (
    '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M16 3v10a4 4 0 0 1-8 0v-1"/><polyline points="5 15 8 12 11 15"/><circle cx="16" cy="4" r="1.5"/></svg>'
)

CSS = """
:root {
  --bg: #0A1220;
  --bg-elev: #131E30;
  --panel: #131E30;
  --panel-alt: #0C1626;
  --recessed: #0F233A;
  --recessed-line: rgba(56, 189, 248, 0.36);
  --line: #22334D;
  --line-soft: #18263B;
  --text: #F8FAFC;
  --muted: #94A3B8;
  --dim: #64748B;
  --sky: #38BDF8;
  --blue: #0EA5E9;
  --blue-deep: #0284C7;
  --teal: #38BDF8;
  --teal-soft: rgba(14, 165, 233, 0.14);
  --green: #34D399;
  --green-soft: rgba(16, 185, 129, 0.14);
  --amber: #FBBF24;
  --amber-soft: rgba(245, 158, 11, 0.14);
  --red: #F87171;
  --red-soft: rgba(239, 68, 68, 0.14);
  --mono: "SF Mono", ui-monospace, Menlo, Consolas, monospace;
  --sans: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Inter", "Segoe UI", Roboto, sans-serif;
}
* { box-sizing: border-box; margin: 0; padding: 0; }
html { -webkit-font-smoothing: antialiased; }
body {
  font-family: var(--sans);
  background:
    radial-gradient(960px 460px at 14% -8%, rgba(14, 165, 233, 0.17) 0%, transparent 66%),
    radial-gradient(760px 380px at 88% 4%, rgba(16, 185, 129, 0.08) 0%, transparent 62%),
    var(--bg);
  color: var(--text);
  line-height: 1.55;
  min-height: 100vh;
}
a { color: var(--sky); text-decoration: none; }
a:hover { text-decoration: underline; }
.mono { font-family: var(--mono); font-variant-numeric: tabular-nums; }
.wrap { max-width: 1060px; margin: 0 auto; padding: 0 22px; }

header {
  border-bottom: 1px solid var(--line-soft);
  background: rgba(10, 18, 32, 0.86);
  backdrop-filter: blur(14px);
  -webkit-backdrop-filter: blur(14px);
  position: sticky;
  top: 0;
  z-index: 40;
}
.topbar {
  min-height: 66px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 10px 0;
  flex-wrap: wrap;
}
.brand {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  font-weight: 800;
  font-size: 18px;
  letter-spacing: -0.35px;
  color: var(--text);
}
.brand:hover { text-decoration: none; }
.brand-icon {
  width: 32px;
  height: 32px;
  border-radius: 8px;
  display: block;
  box-shadow: 0 2px 10px rgba(14, 165, 233, 0.35);
}
.nav-links {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13.5px;
  flex-wrap: wrap;
}
.nav-links a {
  color: var(--muted);
  font-weight: 600;
  padding: 6px 12px;
  border-radius: 999px;
  transition: background 0.14s ease, color 0.14s ease;
}
.nav-links a:hover {
  color: var(--text);
  background: rgba(255, 255, 255, 0.06);
  text-decoration: none;
}
.nav-links a.active {
  background: var(--teal-soft);
  border: 1px solid rgba(56, 189, 248, 0.42);
  color: var(--sky);
}
.nav-store {
  padding: 6px 13px !important;
  border-radius: 999px !important;
  border: 1px solid var(--line);
  background: var(--card, #131E30);
  color: var(--text) !important;
  font-size: 12.5px;
  font-weight: 700 !important;
}
.nav-store.nav-ios {
  background: linear-gradient(180deg, var(--blue), var(--blue-deep));
  border-color: transparent;
  color: #FFFFFF !important;
}
.nav-store:hover { border-color: var(--sky); }

.crumb {
  padding: 20px 0 8px;
  font-size: 12.5px;
  color: var(--dim);
}
.crumb a { color: var(--muted); }

.spot-head {
  padding: 8px 0 22px;
  border-bottom: 1px solid var(--line-soft);
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  gap: 18px;
  flex-wrap: wrap;
}
.spot-head-main { max-width: 720px; }
.eyebrow-row {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 10px;
}
.pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 11.5px;
  font-weight: 750;
  letter-spacing: 0.25px;
  padding: 4px 11px;
  border-radius: 999px;
  border: 1px solid rgba(52, 211, 153, 0.52);
  color: var(--green);
  background: var(--green-soft);
  white-space: nowrap;
}
.pill-amber {
  color: var(--amber);
  background: var(--amber-soft);
  border-color: rgba(251, 191, 36, 0.52);
}
.pill-red {
  color: var(--red);
  background: var(--red-soft);
  border-color: rgba(248, 113, 113, 0.52);
}
.pill-teal {
  color: var(--sky);
  background: var(--teal-soft);
  border-color: rgba(56, 189, 248, 0.48);
}
.meta-loc {
  font-family: var(--mono);
  font-size: 12px;
  color: var(--muted);
}
h1 {
  font-size: clamp(26px, 4vw, 37px);
  font-weight: 820;
  letter-spacing: -0.75px;
  line-height: 1.12;
  margin-bottom: 8px;
  color: var(--text);
}
.lede {
  color: var(--muted);
  font-size: 15px;
  max-width: 690px;
}
.stamp {
  font-family: var(--mono);
  font-size: 11.5px;
  color: var(--dim);
  text-align: right;
}

.why-banner {
  margin: 16px 0 4px;
  padding: 14px 16px;
  border-radius: 14px;
  background: rgba(16, 185, 129, 0.11);
  border: 1px solid rgba(52, 211, 153, 0.45);
  color: #D1FAE5;
  font-size: 13.8px;
  line-height: 1.5;
}
.why-banner strong { color: var(--green); }

.inst-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin: 18px 0 16px;
}
@media (max-width: 860px) {
  .inst-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .stamp { text-align: left; }
}
@media (max-width: 480px) {
  .inst-grid { grid-template-columns: 1fr; }
}
.inst {
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 16px;
  padding: 15px 16px;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.03);
}
.inst-k {
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.55px;
  color: var(--muted);
  margin-bottom: 6px;
}
.inst-v {
  font-size: 19px;
  font-weight: 800;
  letter-spacing: -0.3px;
  color: var(--text);
  line-height: 1.25;
}
.inst-v.text-val {
  font-size: 16px;
  font-weight: 720;
}
.inst-s {
  font-size: 12.5px;
  color: var(--muted);
  margin-top: 5px;
  line-height: 1.4;
}

.panel {
  background: var(--bg-elev);
  border: 1px solid var(--line);
  border-radius: 18px;
  padding: 20px 22px;
  margin: 16px 0;
}
.panel-head {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 14px;
}
.panel-head h2 {
  font-size: 17px;
  font-weight: 760;
  letter-spacing: -0.25px;
}
.panel-note {
  font-family: var(--mono);
  font-size: 11.5px;
  color: var(--muted);
}

.chart-box {
  width: 100%;
  overflow-x: auto;
  background: var(--panel-alt);
  border: 1px solid var(--line-soft);
  border-radius: 14px;
  padding: 12px 10px 6px;
}
.chart-svg {
  width: 100%;
  min-width: 520px;
  height: auto;
  display: block;
}
.chart-legend {
  display: flex;
  gap: 16px;
  flex-wrap: wrap;
  font-size: 12px;
  color: var(--muted);
  margin-top: 10px;
}
.legend-dot {
  display: inline-block;
  width: 9px;
  height: 9px;
  border-radius: 50%;
  margin-right: 5px;
  vertical-align: middle;
}

.table-wrap { width: 100%; overflow-x: auto; }
table.outlook {
  width: 100%;
  border-collapse: collapse;
  font-size: 13.5px;
  min-width: 560px;
}
table.outlook th {
  text-align: left;
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.55px;
  color: var(--muted);
  padding: 9px 10px;
  border-bottom: 1px solid var(--line);
}
table.outlook td {
  padding: 12px 10px;
  border-bottom: 1px solid var(--line-soft);
  vertical-align: middle;
}
table.outlook tr:last-child td { border-bottom: none; }
table.outlook tr:hover td { background: rgba(56, 189, 248, 0.04); }
tr.outlook-gate-row td {
  background: linear-gradient(135deg, rgba(14, 165, 233, 0.11), rgba(15, 26, 44, 0.94));
  border-top: 1px dashed rgba(56, 189, 248, 0.38);
  padding: 15px 14px;
}
.outlook-gate-box {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.outlook-gate-copy strong {
  display: block;
  color: var(--text);
  font-size: 13.8px;
  font-weight: 720;
  margin-bottom: 2px;
}
.outlook-gate-copy span {
  display: block;
  color: var(--muted);
  font-size: 12.5px;
}
.outlook-gate-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 14px;
  border-radius: 10px;
  background: linear-gradient(180deg, var(--blue), var(--blue-deep));
  color: #FFFFFF;
  font-size: 12.8px;
  font-weight: 720;
  white-space: nowrap;
  box-shadow: 0 4px 14px rgba(14, 165, 233, 0.25);
}
.outlook-gate-btn:hover { text-decoration: none; filter: brightness(1.08); }
.bar-alert-banner {
  margin: 14px 0 6px;
  padding: 13px 16px;
  border-radius: 14px;
  background: rgba(239, 68, 68, 0.13);
  border: 1px solid rgba(248, 113, 113, 0.42);
  color: #FEE2E2;
  font-size: 13.5px;
  line-height: 1.5;
}
.bar-alert-banner strong { color: #FCA5A5; }
.td-day { font-weight: 700; color: var(--text); white-space: nowrap; }
.td-mono { font-family: var(--mono); font-variant-numeric: tabular-nums; font-size: 13px; }

.two-col {
  display: grid;
  grid-template-columns: 1.15fr 0.85fr;
  gap: 16px;
  margin: 16px 0;
}
@media (max-width: 780px) { .two-col { grid-template-columns: 1fr; } }

.kv-list { list-style: none; }
.kv-list li {
  display: flex;
  justify-content: space-between;
  gap: 14px;
  padding: 9px 0;
  border-bottom: 1px solid var(--line-soft);
  font-size: 13.5px;
}
.kv-list li:last-child { border-bottom: none; }
.kv-k { color: var(--muted); flex-shrink: 0; }
.kv-v { color: var(--text); text-align: right; font-weight: 600; }

.access-item {
  padding: 10px 0;
  border-bottom: 1px solid var(--line-soft);
}
.access-item:last-child { border-bottom: none; }
.access-name { font-weight: 700; font-size: 14px; color: var(--text); }
.access-meta { font-family: var(--mono); font-size: 11.5px; color: var(--sky); margin: 2px 0 4px; }
.access-dir { font-size: 13px; color: var(--muted); }

.app-strip {
  background: linear-gradient(180deg, rgba(16, 36, 60, 0.96) 0%, rgba(19, 30, 48, 0.98) 100%);
  border: 1px solid rgba(56, 189, 248, 0.36);
  border-radius: 18px;
  padding: 22px 24px;
  margin: 22px 0;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 18px;
  flex-wrap: wrap;
}
.app-strip-copy { max-width: 590px; }
.app-strip h2 { font-size: 18px; font-weight: 780; margin-bottom: 5px; }
.app-strip p { font-size: 13.8px; color: var(--muted); }
.btn-row { display: flex; gap: 10px; flex-wrap: wrap; }
.btn {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 11px 18px;
  border-radius: 12px;
  font-size: 14px;
  font-weight: 720;
  transition: transform 0.14s, filter 0.14s, border-color 0.14s;
}
.btn:hover { text-decoration: none; transform: translateY(-1px); }
.btn-primary {
  background: linear-gradient(180deg, var(--blue), var(--blue-deep));
  color: #FFFFFF;
  box-shadow: 0 6px 18px rgba(14, 165, 233, 0.28);
}
.btn-primary:hover { filter: brightness(1.08); }
.btn-ghost {
  background: #0F1A2C;
  color: var(--text);
  border: 1px solid var(--line);
}
.btn-ghost:hover { border-color: var(--sky); }

.qa-item {
  padding: 13px 0;
  border-top: 1px solid var(--line-soft);
}
.qa-item:first-of-type { border-top: none; padding-top: 2px; }
.qa-item h3 { font-size: 15px; font-weight: 700; margin-bottom: 5px; color: var(--text); }
.qa-item p { font-size: 13.8px; color: var(--muted); line-height: 1.55; }

.nearby-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
  margin-top: 12px;
}
@media (max-width: 780px) { .nearby-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 480px) { .nearby-grid { grid-template-columns: 1fr; } }
.near-card {
  display: block;
  background: #0F1A2C;
  border: 1px solid var(--line);
  border-radius: 14px;
  padding: 13px 14px;
  color: var(--text);
  transition: border-color 0.14s, transform 0.14s;
}
.near-card:hover { border-color: var(--sky); text-decoration: none; transform: translateY(-1px); }
.near-top {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 8px;
  margin-bottom: 4px;
}
.near-name { font-size: 14px; font-weight: 720; color: var(--text); }
.near-dist { font-family: var(--mono); font-size: 11.5px; color: var(--sky); white-space: nowrap; }
.near-sub { font-size: 12.2px; color: var(--muted); }

/* App-Style Hub Filter Bar & Interactive Cards */
.filter-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin: 18px 0 4px;
}
.chip-row {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
}
.filter-chip {
  appearance: none;
  border: 1px solid var(--line);
  background: var(--panel);
  color: var(--muted);
  font-family: var(--sans);
  font-size: 12.5px;
  font-weight: 700;
  padding: 7px 13px;
  border-radius: 999px;
  cursor: pointer;
  transition: all 0.14s ease;
}
.filter-chip:hover { color: var(--text); border-color: var(--sky); }
.filter-chip.active {
  background: var(--teal-soft);
  border-color: var(--sky);
  color: var(--sky);
}
.hub-search {
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 999px;
  color: var(--text);
  font-family: var(--sans);
  font-size: 13px;
  padding: 7px 14px;
  min-width: 245px;
  outline: none;
}
.hub-search:focus { border-color: var(--sky); }
.hub-search::placeholder { color: var(--dim); }

.hub-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(310px, 1fr));
  gap: 14px;
  margin: 16px 0 34px;
}
.hub-card {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 18px;
  padding: 16px 18px;
  color: var(--text);
  transition: border-color 0.15s, transform 0.14s, background 0.15s;
}
.hub-card:hover {
  border-color: var(--sky);
  background: #17253B;
  text-decoration: none;
  transform: translateY(-2px);
}
.hub-card.is-hidden { display: none; }
.hub-card-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 10px;
  margin-bottom: 10px;
}
.hub-card h3 { font-size: 16.5px; font-weight: 760; line-height: 1.25; letter-spacing: -0.2px; }
.hub-region { font-size: 12.5px; color: var(--muted); margin-top: 3px; }
.ma-chip {
  display: inline-block;
  font-size: 11px;
  font-weight: 700;
  color: var(--muted);
  background: rgba(148, 163, 184, 0.14);
  padding: 2px 7px;
  border-radius: 6px;
  margin-left: 6px;
  vertical-align: middle;
}
.window-box {
  background: var(--recessed);
  border: 1px solid var(--recessed-line);
  border-radius: 13px;
  padding: 11px 13px;
  margin-bottom: 11px;
}
.window-box-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  margin-bottom: 4px;
}
.window-kicker {
  font-size: 10.5px;
  font-weight: 800;
  letter-spacing: 0.55px;
  text-transform: uppercase;
  color: var(--sky);
}
.window-main {
  font-size: 18px;
  font-weight: 800;
  color: var(--text);
  letter-spacing: -0.3px;
}
.window-bite {
  font-size: 12.8px;
  font-weight: 680;
  color: #BAE6FD;
  margin-top: 3px;
}
.window-sub {
  font-size: 12.2px;
  color: var(--muted);
  margin-top: 3px;
}
.bite-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(290px, 1fr));
  gap: 12px;
}
.bite-card {
  background: var(--recessed);
  border: 1px solid var(--recessed-line);
  border-radius: 14px;
  padding: 15px 16px;
}
.bite-card.is-warn {
  background: rgba(245, 158, 11, 0.08);
  border-color: rgba(251, 191, 36, 0.36);
}
.bite-card.is-bad {
  background: rgba(239, 68, 68, 0.08);
  border-color: rgba(248, 113, 113, 0.38);
}
.bite-card-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
}
.bite-card-kicker {
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 0.55px;
  text-transform: uppercase;
  color: var(--sky);
}
.bite-card-main {
  font-size: 19px;
  font-weight: 800;
  color: var(--text);
  letter-spacing: -0.3px;
}
.bite-card-slack {
  font-size: 13.2px;
  font-weight: 680;
  color: #BAE6FD;
  margin-top: 3px;
}
.bite-card-meta {
  font-size: 12.6px;
  color: var(--muted);
  margin-top: 7px;
  line-height: 1.45;
}
.bite-card-why {
  font-size: 12.5px;
  color: #CBD5E1;
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px solid rgba(148, 163, 184, 0.16);
  line-height: 1.45;
}
.td-sub {
  display: block;
  font-family: var(--sans);
  font-size: 11.8px;
  color: #BAE6FD;
  margin-top: 2px;
}
.river-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin: 4px 0 10px;
}
.river-cfs {
  font-size: 20px;
  font-weight: 800;
  letter-spacing: -0.3px;
  color: var(--text);
}
.river-meta { font-size: 12.5px; color: var(--muted); margin-top: 2px; }
.spark-svg { width: 92px; height: 34px; flex-shrink: 0; }
.hub-metrics {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  padding-top: 10px;
  border-top: 1px solid var(--line-soft);
  font-size: 12.2px;
  color: var(--muted);
}
.hub-metrics strong { color: var(--text); font-weight: 680; }
.details-pill {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 4px 11px;
  border-radius: 999px;
  background: var(--teal-soft);
  border: 1px solid rgba(56, 189, 248, 0.45);
  color: var(--sky);
  font-size: 12px;
  font-weight: 700;
  white-space: nowrap;
}

footer {
  border-top: 1px solid var(--line-soft);
  margin-top: 48px;
  padding: 26px 0 84px;
  font-size: 12.5px;
  color: var(--dim);
}
.foot-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
}
.foot-links { display: flex; gap: 16px; flex-wrap: wrap; }
.foot-links a { color: var(--muted); }

.field-photo {
  position: relative;
  border-radius: 16px;
  overflow: hidden;
  border: 1px solid var(--line);
  margin: 18px 0 6px;
  height: 256px;
  background: #070E1A;
}
@media (max-width: 600px) { .field-photo { height: 195px; } }
.field-photo img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: center 63%;
  display: block;
}
.field-photo figcaption {
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  padding: 24px 14px 10px;
  background: linear-gradient(180deg, rgba(10, 18, 32, 0) 0%, rgba(10, 18, 32, 0.88) 100%);
  font-family: var(--mono);
  font-size: 11.5px;
  color: #E2E8F0;
  display: flex;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
}

.mobile-app-bar { display: none; }
@media (max-width: 720px) {
  .mobile-app-bar {
    position: fixed;
    left: 12px;
    right: 12px;
    bottom: 12px;
    z-index: 50;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding: 10px 12px;
    border-radius: 16px;
    background: rgba(19, 30, 48, 0.96);
    border: 1px solid rgba(56, 189, 248, 0.42);
    box-shadow: 0 12px 32px rgba(0, 0, 0, 0.55);
    backdrop-filter: blur(12px);
  }
  .mab-left { display: flex; align-items: center; gap: 10px; min-width: 0; }
  .mab-left img { width: 36px; height: 36px; border-radius: 9px; flex-shrink: 0; }
  .mab-title { font-size: 13.5px; font-weight: 760; color: var(--text); line-height: 1.2; }
  .mab-sub { font-size: 11.5px; color: var(--muted); }
  .mab-btn {
    background: linear-gradient(180deg, var(--blue), var(--blue-deep));
    color: #FFFFFF;
    font-size: 12.5px;
    font-weight: 750;
    padding: 8px 14px;
    border-radius: 999px;
    white-space: nowrap;
  }
  .mab-btn:hover { text-decoration: none; }
}
"""


def esc(s):
    return html.escape(str(s or ""), quote=True)


def clean_text(s):
    """Normalize raw backend strings so no ASCII arrows, double parens, or em-dashes leak into copy."""
    t = str(s or "")
    t = t.replace("->", "→").replace("—", "·").replace("--", "·")
    t = re.sub(r"\s*\(Today(?:\s+Live)?\)\s*", "", t, flags=re.I)
    t = re.sub(r"\s*\(Tomorrow\)\s*", " · Tomorrow", t, flags=re.I)
    return t.strip()


def lower_first(s):
    """Lowercase only the first word (e.g. 'Faces WNW' -> 'faces WNW'), keeping compass bearings uppercase."""
    t = clean_text(s)
    if not t:
        return ""
    parts = t.split(" ", 1)
    return parts[0].lower() + (" " + parts[1] if len(parts) > 1 else "")


def pill_class(badge_or_tier, tier=None):
    b = str(badge_or_tier or "").upper()
    t = str(tier or "").upper()
    if any(k in b for k in ["USCG", "BAR", "SWELL", "HEAVY", "DANGEROUS", "HAZARD", "BLOWN", "ROUGH", "STEEP", "CLOSED", "AVOID", "POOR", "SKIP", "MUDDY"]):
        return "pill pill-red"
    if any(k in b for k in ["CLOSES", "LIVE GAUGE", "CAUTION", "ADVISORY", "FAIR", "CHOP", "EXPOSED", "WIND", "HIGH", "RISING", "LOW", "SLOW", "WAIT"]):
        return "pill pill-amber"
    if t in ("SKIP", "DANGEROUS", "AVOID", "BLOWN_OUT"):
        return "pill pill-red"
    if t in ("FAIR", "CAUTION", "MARGINAL"):
        return "pill pill-amber"
    return "pill"


def pick_matching_salmon_window(spot):
    """Select the salmonWindow matching spot.bestWindow (never blindly pick morning sws[0])."""
    sws = spot.get("salmonWindows") or []
    if not sws:
        return {}
    bw = clean_text(spot.get("bestWindow") or "")
    if bw:
        for w in sws:
            if clean_text(w.get("dockWindow") or "") == bw:
                return w
    for w in sws:
        if not w.get("passedToday"):
            return w
    return sws[0]


def make_campaign_slug(prefix, sid="", suffix=""):
    """Build <=40-char App Store Connect `ct` campaign slug without truncating suffix."""
    s = str(sid or "").strip()
    core = f"{prefix}_{s}" if s else str(prefix or "web").strip()
    max_core = max(8, 40 - len(suffix))
    if len(core) > max_core:
        core = core[:max_core].rstrip("-_")
    return f"{core}{suffix}"


def haversine_miles(lat1, lon1, lat2, lon2):
    if None in (lat1, lon1, lat2, lon2):
        return 999.0
    r = 3958.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def fetch_fishery(fishery, region_id=None):
    if region_id:
        url = f"{API_BASE}/planner/7day?regionId={urllib.parse.quote(region_id)}&fishery={fishery}"
    else:
        url = f"{API_BASE}/planner/7day?fishery={fishery}"
    raw = subprocess.check_output(["curl", "-sS", url]).decode("utf-8")
    return json.loads(raw)


def render_tide_svg(curve, mode="squid"):
    """Draws a crisp inline SVG NOAA tide curve (with current kt callouts when present)."""
    if not curve or len(curve) < 3:
        return ""
    w, h = 680, 175
    pad_l, pad_r, pad_t, pad_b = 52, 18, 22, 30
    pw = w - pad_l - pad_r
    ph = h - pad_t - pad_b

    heights = [float(p.get("heightFt") or 0.0) for p in curve]
    lo, hi = min(heights), max(heights)
    span = max(hi - lo, 2.0)
    y_min = lo - span * 0.18
    y_max = hi + span * 0.22

    def xy(i, val):
        x = pad_l + (i / (len(curve) - 1)) * pw
        y = pad_t + (1.0 - (val - y_min) / (y_max - y_min)) * ph
        return round(x, 1), round(y, 1)

    pts = [xy(i, v) for i, v in enumerate(heights)]
    poly = " ".join(f"{x},{y}" for x, y in pts)
    area = f"{pts[0][0]},{pad_t + ph} " + poly + f" {pts[-1][0]},{pad_t + ph}"

    # Grid lines (3 horizontal levels)
    grids = []
    for frac in (0.0, 0.5, 1.0):
        gv = lo + frac * (hi - lo)
        _, gy = xy(0, gv)
        grids.append(
            f'<line x1="{pad_l}" y1="{gy}" x2="{w - pad_r}" y2="{gy}" stroke="#192C3E" stroke-dasharray="3,3" stroke-width="1"/>'
            f'<text x="{pad_l - 7}" y="{gy + 4}" text-anchor="end" fill="#6E8499" font-family="monospace" font-size="10.5">{gv:+.1f}ft</text>'
        )

    # X-axis labels every 2 hours
    xlabels = []
    step = 2 if len(curve) > 9 else 1
    for i, p in enumerate(curve):
        if i % step == 0 or i == len(curve) - 1:
            x, _ = pts[i]
            lbl = esc(p.get("clockLabel") or "")
            xlabels.append(
                f'<text x="{x}" y="{h - 8}" text-anchor="middle" fill="#7F95AA" font-family="monospace" font-size="10.5">{lbl}</text>'
            )

    # Peak & trough markers
    hi_idx = heights.index(hi)
    lo_idx = heights.index(lo)
    markers = []
    for idx_m, tag_color in ((hi_idx, "#38BDF8"), (lo_idx, "#94A3B8")):
        mx, my = pts[idx_m]
        mv = heights[idx_m]
        dy = -9 if idx_m == hi_idx else 15
        markers.append(
            f'<circle cx="{mx}" cy="{my}" r="3.8" fill="{tag_color}" stroke="#0A1220" stroke-width="1.5"/>'
            f'<text x="{mx}" y="{max(13, min(pad_t + ph - 3, my + dy))}" text-anchor="middle" fill="{tag_color}" '
            f'font-family="monospace" font-size="10.5" font-weight="600">{mv:+.1f}ft</text>'
        )

    grad_id = f"tideGrad-{mode}"
    return f"""
    <div class="chart-box">
      <svg class="chart-svg" viewBox="0 0 {w} {h}" role="img" aria-label="Hourly NOAA tide height curve">
        <defs>
          <linearGradient id="{grad_id}" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#38BDF8" stop-opacity="0.30"/>
            <stop offset="100%" stop-color="#38BDF8" stop-opacity="0.02"/>
          </linearGradient>
        </defs>
        {''.join(grids)}
        <polygon points="{area}" fill="url(#{grad_id})"/>
        <polyline points="{poly}" fill="none" stroke="#38BDF8" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>
        {''.join(markers)}
        {''.join(xlabels)}
      </svg>
    </div>
    """


def render_river_sparkline(hist, fcst, stroke="#34D399"):
    """Compact inline 48h+forecast SVG sparkline matching CoastHook's mobile river cards."""
    obs = [float(p["cfs"]) for p in (hist or []) if p.get("cfs") is not None]
    fc = [float(p["cfs"]) for p in (fcst or []) if p.get("cfs") is not None]
    all_v = obs + fc
    if len(all_v) < 3:
        return ""
    w, h = 92, 34
    pad = 4
    lo, hi = min(all_v), max(all_v)
    span = max(hi - lo, 50.0)
    def xy(i, v):
        x = pad + (i / (len(all_v) - 1)) * (w - pad * 2)
        y = pad + (1.0 - (v - lo) / span) * (h - pad * 2)
        return round(x, 1), round(y, 1)
    pts = [xy(i, v) for i, v in enumerate(all_v)]
    oc = len(obs)
    obs_pts = " ".join(f"{x},{y}" for x, y in pts[:oc]) if oc >= 2 else ""
    fc_pts = " ".join(f"{x},{y}" for x, y in pts[max(0, oc - 1):]) if len(fc) >= 1 else ""
    dot = ""
    if 0 < oc <= len(pts):
        nx, ny = pts[oc - 1]
        dot = f'<circle cx="{nx}" cy="{ny}" r="2.6" fill="{stroke}"/>'
    return (
        f'<svg class="spark-svg" viewBox="0 0 {w} {h}" aria-hidden="true">'
        + (f'<polyline points="{obs_pts}" fill="none" stroke="{stroke}" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/>' if obs_pts else "")
        + (f'<polyline points="{fc_pts}" fill="none" stroke="{stroke}" stroke-opacity="0.72" stroke-width="1.8" stroke-dasharray="3,2.5" stroke-linecap="round"/>' if fc_pts else "")
        + dot
        + "</svg>"
    )


def render_river_svg(hist, fcst, min_cfs, max_cfs, blown_cfs):
    """Draws 48h observed USGS flow + 7d NOAA NWPS forecast with shaded green fishable band."""
    pts_raw = []
    for p in (hist or []):
        if p.get("cfs") is not None:
            pts_raw.append(("obs", p.get("timeIso", ""), float(p["cfs"])))
    obs_count = len(pts_raw)
    for p in (fcst or []):
        if p.get("cfs") is not None:
            pts_raw.append(("fcst", p.get("timeIso", ""), float(p["cfs"])))
    if len(pts_raw) < 3:
        return ""

    w, h = 680, 185
    pad_l, pad_r, pad_t, pad_b = 52, 18, 20, 30
    pw = w - pad_l - pad_r
    ph = h - pad_t - pad_b

    vals = [v for _, _, v in pts_raw]
    lo_v = min(vals + ([float(min_cfs)] if min_cfs else []))
    hi_v = max(vals + ([float(max_cfs)] if max_cfs else []))
    span = max(hi_v - lo_v, 200.0)
    y_min = max(0.0, lo_v - span * 0.18)
    y_max = hi_v + span * 0.22

    def xy(i, val):
        x = pad_l + (i / (len(pts_raw) - 1)) * pw
        y = pad_t + (1.0 - (val - y_min) / (y_max - y_min)) * ph
        return round(x, 1), round(y, 1)

    # Shaded green prime fishable band
    band_svg = ""
    if min_cfs and max_cfs and max_cfs > min_cfs:
        _, y_top = xy(0, min(y_max, float(max_cfs)))
        _, y_bot = xy(0, max(y_min, float(min_cfs)))
        bh = max(2.0, y_bot - y_top)
        band_svg = (
            f'<rect x="{pad_l}" y="{y_top}" width="{pw}" height="{bh}" fill="#34D399" fill-opacity="0.10"/>'
            f'<line x1="{pad_l}" y1="{y_top}" x2="{w - pad_r}" y2="{y_top}" stroke="#34D399" stroke-opacity="0.35" stroke-dasharray="4,3" stroke-width="1"/>'
            f'<line x1="{pad_l}" y1="{y_bot}" x2="{w - pad_r}" y2="{y_bot}" stroke="#34D399" stroke-opacity="0.35" stroke-dasharray="4,3" stroke-width="1"/>'
        )

    blow_svg = ""
    if blown_cfs and y_min < float(blown_cfs) < y_max:
        _, yb = xy(0, float(blown_cfs))
        blow_svg = (
            f'<line x1="{pad_l}" y1="{yb}" x2="{w - pad_r}" y2="{yb}" stroke="#F87171" stroke-opacity="0.55" stroke-dasharray="4,3" stroke-width="1"/>'
        )

    # Horizontal grid labels
    grids = []
    for frac in (0.0, 0.5, 1.0):
        gv = y_min + frac * (y_max - y_min)
        _, gy = xy(0, gv)
        lbl = f"{gv/1000:.1f}k" if gv >= 1000 else f"{int(round(gv))}"
        grids.append(
            f'<line x1="{pad_l}" y1="{gy}" x2="{w - pad_r}" y2="{gy}" stroke="#192C3E" stroke-dasharray="2,3" stroke-width="1"/>'
            f'<text x="{pad_l - 7}" y="{gy + 4}" text-anchor="end" fill="#6E8499" font-family="monospace" font-size="10.5">{lbl}</text>'
        )

    all_xy = [xy(i, v) for i, (_, _, v) in enumerate(pts_raw)]
    obs_xy = all_xy[:obs_count]
    fcst_xy = all_xy[max(0, obs_count - 1):]

    obs_poly = " ".join(f"{x},{y}" for x, y in obs_xy) if len(obs_xy) >= 2 else ""
    fcst_poly = " ".join(f"{x},{y}" for x, y in fcst_xy) if len(fcst_xy) >= 2 else ""

    now_marker = ""
    if 0 < obs_count <= len(all_xy):
        nx, ny = all_xy[obs_count - 1]
        now_marker = (
            f'<line x1="{nx}" y1="{pad_t}" x2="{nx}" y2="{pad_t + ph}" stroke="#8A9EB2" stroke-opacity="0.35" stroke-width="1"/>'
            f'<circle cx="{nx}" cy="{ny}" r="3.8" fill="#2DD4BF" stroke="#081119" stroke-width="1.5"/>'
            f'<text x="{nx}" y="{pad_t - 5}" text-anchor="middle" fill="#8A9EB2" font-family="monospace" font-size="10">NOW</text>'
        )

    # X-axis date ticks (4 evenly spaced ticks)
    xlabels = []
    tick_indices = sorted(set([0, max(0, obs_count - 1), len(pts_raw) // 2, len(pts_raw) - 1]))
    for idx_t in tick_indices:
        x, _ = all_xy[idx_t]
        iso = pts_raw[idx_t][1]
        short_d = iso[5:10].replace("-", "/") if len(iso) >= 10 else ""
        xlabels.append(
            f'<text x="{x}" y="{h - 8}" text-anchor="middle" fill="#7F95AA" font-family="monospace" font-size="10.5">{esc(short_d)}</text>'
        )

    return f"""
    <div class="chart-box">
      <svg class="chart-svg" viewBox="0 0 {w} {h}" role="img" aria-label="USGS 48-hour observed and NOAA 7-day forecast river flow hydrograph">
        {''.join(grids)}
        {band_svg}
        {blow_svg}
        {f'<polyline points="{obs_poly}" fill="none" stroke="#34D399" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>' if obs_poly else ''}
        {f'<polyline points="{fcst_poly}" fill="none" stroke="#38BDF8" stroke-width="2.2" stroke-dasharray="5,4" stroke-linecap="round" stroke-linejoin="round"/>' if fcst_poly else ''}
        {now_marker}
        {''.join(xlabels)}
      </svg>
    </div>
    <div class="chart-legend">
      <span><i class="legend-dot" style="background:#34D399;"></i>48h USGS Observed (CFS)</span>
      {('<span><i class="legend-dot" style="background:#38BDF8;"></i>NOAA NWPS Forecast</span>') if fcst_poly else ''}
      {('<span><i class="legend-dot" style="background:#34D399;"></i>Prime Fishable Band (' + esc(f"{int(min_cfs):,}–{int(max_cfs):,} CFS") + ')</span>') if (min_cfs and max_cfs) else ''}
    </div>
    """


def shorten_spot_name(name):
    """Strip parenthetical notes and secondary slash/middle-dot aliases for concise <title> tags."""
    s = re.sub(r"\s*\([^)]*\)", "", str(name or "")).strip()
    if " / " in s:
        s = s.split(" / ", 1)[0].strip()
    if " · " in s:
        s = s.split(" · ", 1)[0].strip()
    s = re.sub(r"^Port of\s+", "", s).strip()
    return s


def fit_seo_title(candidates, brand="CoastHook", max_len=60):
    """Return the first candidate + ' | CoastHook' that fits within max_len characters."""
    suffix = f" | {brand}"
    for cand in candidates:
        full = f"{cand.strip()}{suffix}"
        if len(full) <= max_len:
            return full
    base = candidates[-1].strip()
    limit = max_len - len(suffix)
    if len(base) <= limit:
        return f"{base}{suffix}"
    trimmed = base[:limit].rsplit(" ", 1)[0].rstrip(":,-· ")
    return f"{trimmed}{suffix}"


def clamp_meta_desc(text, max_len=155):
    """Clamp meta description cleanly at word/sentence boundaries within max_len."""
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(s) <= max_len:
        return s
    cut = s[: max_len - 1].rsplit(" ", 1)[0].rstrip(",;:- ")
    return f"{cut}."


def render_layout(title, desc, canonical, active_nav, body_html, json_ld=None, nav_campaign="web_nav"):
    desc = clamp_meta_desc(desc, 155)
    ld_tag = ""
    if json_ld:
        ld_tag = f'<script type="application/ld+json">\n{json.dumps(json_ld, indent=2)}\n</script>'
    nav_ct = make_campaign_slug(nav_campaign, "", "_nav")
    sticky_ct = make_campaign_slug(nav_campaign, "", "_sticky")
    nav_ios = ios_store_url(nav_ct)
    nav_and = android_store_url(nav_ct, medium="top_nav")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="apple-itunes-app" content="app-id={IOS_APP_ID}, app-argument={esc(canonical)}" />
  <link rel="icon" type="image/png" href="/assets/coasthook-icon.png" />
  <link rel="apple-touch-icon" href="/assets/coasthook-icon.png" />
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(desc)}" />
  <link rel="canonical" href="{esc(canonical)}" />
  <meta property="og:site_name" content="CoastHook" />
  <meta property="og:title" content="{esc(title)}" />
  <meta property="og:description" content="{esc(desc)}" />
  <meta property="og:url" content="{esc(canonical)}" />
  <meta property="og:type" content="website" />
  <meta property="og:image" content="{BASE_URL}/assets/don-armeni-5am-launch.jpg" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{esc(title)}" />
  <meta name="twitter:description" content="{esc(desc)}" />
  <meta name="twitter:image" content="{BASE_URL}/assets/don-armeni-5am-launch.jpg" />
  {ld_tag}
  <style>{CSS}</style>
</head>
<body>
  <header>
    <div class="wrap topbar">
      <a class="brand" href="/"><img class="brand-icon" src="/assets/coasthook-icon.png" alt="CoastHook app icon" width="32" height="32" />CoastHook</a>
      <nav class="nav-links" aria-label="Primary">
        <a href="/ramps/" class="{'active' if active_nav=='ramps' else ''}">Boat Ramps</a>
        <a href="/rivers/" class="{'active' if active_nav=='rivers' else ''}">WA Rivers</a>
        <a href="/piers/" class="{'active' if active_nav=='piers' else ''}">Squid Piers</a>
        <a href="/or/" class="{'active' if active_nav=='or' else ''}">OR</a>
        <a href="/ca/" class="{'active' if active_nav=='ca' else ''}">CA</a>
        <a class="nav-store nav-ios" data-store-cta="ios" data-campaign="{esc(nav_ct)}" href="{esc(nav_ios)}" target="_blank" rel="noopener">iOS App</a>
        <a class="nav-store" data-store-cta="android" data-campaign="{esc(nav_ct)}" href="{esc(nav_and)}" target="_blank" rel="noopener">Android</a>
      </nav>
    </div>
  </header>
  <main class="wrap">
    {body_html}
  </main>
  <footer>
    <div class="wrap foot-row">
      <div>&copy; 2026 CoastHook &middot; Built in Washington by <a href="https://rxllogic.com" target="_blank" rel="noopener">RXL Logic</a>. Independent of WDFW, ODFW, CDFW, NOAA, and USGS.</div>
      <div class="foot-links">
        <a href="/ramps/">Boat Ramps</a>
        <a href="/rivers/">WA Rivers</a>
        <a href="/piers/">Squid Piers</a>
        <a href="/or/">Oregon</a>
        <a href="/ca/">California</a>
        <a href="https://www.reddit.com/r/CoastHook/" target="_blank" rel="noopener">r/CoastHook</a>
        <a href="/privacy.html">Privacy</a>
        <a href="/terms.html">Terms</a>
      </div>
    </div>
  </footer>
  <div class="mobile-app-bar" aria-label="Get CoastHook app">
    <div class="mab-left">
      <img src="/assets/coasthook-icon.png" alt="CoastHook" width="36" height="36" />
      <div>
        <div class="mab-title">CoastHook App</div>
        <div class="mab-sub">Free 7-Day Ramps, Rivers &amp; Piers</div>
      </div>
    </div>
    <a class="mab-btn" href="/download/?ct={esc(sticky_ct)}">Get Free</a>
  </div>
  <script defer src="/assets/analytics.js"></script>
</body>
</html>
"""


def app_callout_block(heading, copy, campaign="web_cta", medium="pseo_cta"):
    i_url = ios_store_url(campaign)
    a_url = android_store_url(campaign, medium=medium)
    return f"""
    <section class="app-strip">
      <div class="app-strip-copy">
        <h2>{esc(heading)}</h2>
        <p>{esc(copy)}</p>
      </div>
      <div class="btn-row">
        <a class="btn btn-primary" data-store-cta="ios" data-campaign="{esc(campaign)}" href="{esc(i_url)}" target="_blank" rel="noopener">App Store (iOS)</a>
        <a class="btn btn-ghost" data-store-cta="android" data-campaign="{esc(campaign)}" href="{esc(a_url)}" target="_blank" rel="noopener">Google Play</a>
      </div>
    </section>
    """


def live_hydration_script(fishery, spot_id, region_id=None, separate_tide_time=False):
    api_fishery = "steelhead" if fishery in ("rivers", "steelhead") else fishery
    q = f"regionId={region_id}&fishery={api_fishery}" if region_id else f"fishery={api_fishery}"
    is_river = fishery in ("rivers", "steelhead")
    if is_river:
        body_js = """
        var cfsVal = s.currentObservedCfs ? Math.round(s.currentObservedCfs).toLocaleString() + " CFS" : "";
        set("live-window", cfsVal);
        set("live-wind", s.trendLabel || "");
        setStatus(s.ratingBadge || s.windowSubLabel, s.ratingTier);"""
    elif fishery == "squid":
        tide_js = (
            'var tideVal = s.peakHighDisplay ? s.peakHighDisplay.replace(/->/g, "→") : "";'
            if separate_tide_time
            else 'var tideVal = s.peakHighDisplay ? (s.peakHighDisplay.replace(/->/g, "→") + (s.peakTimeDisplay ? " @ " + s.peakTimeDisplay : "")) : "";'
        )
        body_js = f"""
        set("live-window", (s.bestWindow || "").replace(/->/g, "→"));
        set("live-wind", s.windDisplay || s.windKtDisplay || "");
        {tide_js}
        set("live-tide", tideVal);
        setStatus(s.ratingBadge || s.windowSubLabel, s.ratingTier);"""
    else:
        body_js = """
        set("live-window", (s.bestWindow || "").replace(/->/g, "→"));
        set("live-wind", s.windKtDisplay || s.windDisplay || "");
        set("live-tide", s.peakHighDisplay ? s.peakHighDisplay.replace(/->/g, "→") : "");
        setStatus(s.ratingBadge || s.windowSubLabel, s.ratingTier);"""
    return f"""
    <script>
    (function() {{
      var api = "{API_BASE}/planner/7day?{q}";
      function pillClass(txt, tier) {{
        var b = String(txt || "").toUpperCase();
        var t = String(tier || "").toUpperCase();
        if (/USCG|BAR|SWELL|HEAVY|DANGEROUS|HAZARD|BLOWN|ROUGH|STEEP|CLOSED|AVOID|POOR|SKIP|MUDDY/.test(b)) return "pill pill-red";
        if (/CLOSES|LIVE GAUGE|CAUTION|ADVISORY|FAIR|CHOP|EXPOSED|WIND|HIGH|RISING|LOW|SLOW|WAIT/.test(b)) return "pill pill-amber";
        if (t === "SKIP" || t === "DANGEROUS" || t === "AVOID" || t === "BLOWN_OUT") return "pill pill-red";
        if (t === "FAIR" || t === "CAUTION" || t === "MARGINAL") return "pill pill-amber";
        return "pill";
      }}
      fetch(api, {{ mode: "cors" }}).then(function(r) {{
        return r.ok ? r.json() : null;
      }}).then(function(data) {{
        if (!data || !data.days || !data.days[0]) return;
        var allSpots = (data.days[0].spots || []).concat(data.days[0].observedOnlySpots || []);
        var s = allSpots.find(function(x) {{ return (x.id || x.spotId) === "{spot_id}"; }});
        if (!s) return;
        var set = function(id, v) {{ var el = document.getElementById(id); if (el && v) el.textContent = v; }};
        var setStatus = function(v, tier) {{ var el = document.getElementById("live-status"); if (el && v) {{ el.textContent = v; el.className = pillClass(v, tier); }} }};
        {body_js}
        var dLbl = (data.days[0].fullLabel || "Today").replace(/\\s*\\(Today(?:\\s+Live)?\\)/i, "");
        set("live-updated", "Live NOAA/USGS sync · " + dLbl);
      }}).catch(function() {{}});
    }})();
    </script>
    """


def write_page(rel_path, content):
    targets = [DOCS_DIR]
    if os.path.isdir(LIVE_SITE_DIR) and os.path.abspath(DOCS_DIR) != os.path.abspath(LIVE_SITE_DIR):
        targets.append(LIVE_SITE_DIR)
    for base in targets:
        full = os.path.join(base, rel_path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(content)


def build_7day_rows(days, spot_id, fishery, free_days=2, app_campaign=None):
    rows = []
    locked_labels = []
    for idx, d in enumerate(days[:7]):
        day_lbl = clean_text(d.get("fullLabel") or f"{d.get('dayShortLabel','')} {d.get('dateMdLabel','')}")
        if d.get("dayOffset") == 0 and "Today" not in day_lbl:
            day_lbl = f"{day_lbl} · Today"
        day_spots = (d.get("spots") or []) + (d.get("observedOnlySpots") or [])
        match = next((x for x in day_spots if (x.get("id") or x.get("spotId")) == spot_id), None)
        if not match:
            continue
        if free_days is not None and idx >= free_days:
            locked_labels.append(clean_text(d.get("dayShortLabel") or day_lbl.split(" ")[0]))
            continue
        win = clean_text(match.get("bestWindow") or "Check app")
        win_sub = ""
        if fishery == "squid":
            tide_col = f"{clean_text(match.get('peakHighDisplay',''))} @ {clean_text(match.get('peakTimeDisplay',''))}".strip(" @")
            wind_col = f"{clean_text(match.get('windDisplay',''))} · {clean_text(match.get('shelterBadge',''))}".strip(" ·")
        elif fishery == "salmon":
            matched_w = pick_matching_salmon_window(match)
            if match.get("windowSubLabel"):
                win_sub = clean_text(match.get("windowSubLabel"))
            elif matched_w and matched_w.get("biteWindow"):
                bw = clean_text(matched_w.get("biteWindow"))
                sl = clean_text(matched_w.get("slackClock") or "")
                win_sub = f"Bite {bw}" + (f" · Slack {sl}" if sl else "")
            tide_col = clean_text(match.get("peakHighDisplay") or match.get("currentFlowLabel") or "")
            wind_col = f"{clean_text(match.get('windKtDisplay') or match.get('windDisplay') or '')} · {clean_text(match.get('shelterBadge',''))}".strip(" ·")
        else:
            day_off = d.get("dayOffset") if d.get("dayOffset") is not None else idx
            proj_cfs = match.get("projectedCfs")
            obs_cfs = match.get("currentObservedCfs")
            if proj_cfs:
                tide_col = f"{int(round(proj_cfs)):,} CFS"
            elif day_off == 0 and obs_cfs:
                tide_col = f"{int(round(obs_cfs)):,} CFS"
            else:
                tide_col = "Live Gauge Only"
            wind_col = clean_text(match.get("rainDisplay") or match.get("trendLabel") or "")
        badge = clean_text(match.get("ratingBadge") or match.get("windowSubLabel") or "")
        pcls = pill_class(badge, match.get("ratingTier"))
        win_cell = f'{esc(win)}<span class="td-sub">{esc(win_sub)}</span>' if win_sub else esc(win)
        rows.append(
            f"<tr>"
            f'<td class="td-day">{esc(day_lbl)}</td>'
            f'<td class="td-mono">{win_cell}</td>'
            f'<td class="td-mono">{esc(tide_col)}</td>'
            f"<td>{esc(wind_col)}</td>"
            f'<td><span class="{pcls}">{esc(badge)}</span></td>'
            f"</tr>"
        )
    if locked_labels:
        gate_campaign = make_campaign_slug(app_campaign or f"web_{fishery}_{spot_id}", "", "_7d_gate")
        ct = urllib.parse.quote(gate_campaign)
        span_txt = f"{locked_labels[0]}–{locked_labels[-1]}" if len(locked_labels) > 1 else locked_labels[0]
        rows.append(
            f'<tr class="outlook-gate-row"><td colspan="5">'
            f'<div class="outlook-gate-box">'
            f'<div class="outlook-gate-copy">'
            f'<strong>Days 3&ndash;7 ({esc(span_txt)}) + Free Prime-Window Push Alerts</strong>'
            f'<span>Open the free CoastHook iOS &amp; Android app for the full 7-day forecast and automatic prime-window alerts.</span>'
            f'</div>'
            f'<a class="outlook-gate-btn" data-store-cta="smart" data-campaign="{esc(gate_campaign)}" href="/download/?ct={ct}">Unlock 7-Day in App &rarr;</a>'
            f'</div></td></tr>'
        )
    return "".join(rows)


def clean_regional_slug(state_code, folder, spot_id):
    """Turn API spot IDs like 'or-pier-garibaldi' or 'ca-berkeley-marina' into clean URL slugs."""
    slug = str(spot_id or "").strip().lower()
    prefix = f"{state_code.lower()}-"
    if slug.startswith(prefix):
        slug = slug[len(prefix):]
    if folder == "piers" and slug.startswith("pier-"):
        slug = slug[len("pier-"):]
    return slug or str(spot_id or "").strip().lower()


def build_regional_spot_pages(pt_stamp, lastmod_iso, region_spec):
    """Fetch live regional spots (e.g. or-coast, ca-north) and render SEO-optimized individual pages."""
    region_id = region_spec["region_id"]
    state_code = region_spec["state_code"]
    state_name = region_spec["state_name"]
    state_abbr = region_spec["state_abbr"]
    default_region = region_spec["default_region"]
    subtitle = region_spec["subtitle"]
    app_ver_note = region_spec["app_ver_note"]
    configs = region_spec["configs"]

    fetched = {}
    spots_by_folder = {}
    for fishery, folder, hub_short, hub_title in configs:
        try:
            data = fetch_fishery(fishery, region_id=region_id)
        except Exception as exc:
            print(f"WARN: skipping {state_abbr} {fishery} fetch: {exc}")
            fetched[folder] = ([], [], "Today")
            spots_by_folder[folder] = []
            continue
        days = data.get("days") or []
        spots = (days[0].get("spots") if days else None) or []
        for sp in spots:
            sid = sp.get("id") or sp.get("spotId")
            if sid:
                sp["_slug"] = clean_regional_slug(state_code, folder, sid)
        day_label = clean_text((days[0].get("fullLabel") if days else None) or "Today")
        fetched[folder] = (days, spots, day_label)
        spots_by_folder[folder] = spots

    def sort_by_distance(ref_spot, candidates, limit=6):
        rlat, rlon = ref_spot.get("latitude"), ref_spot.get("longitude")
        if rlat is not None and rlon is not None:
            scored = []
            for idx, c in enumerate(candidates):
                clat, clon = c.get("latitude"), c.get("longitude")
                d = haversine_miles(rlat, rlon, clat, clon) if (clat is not None and clon is not None) else 9999.0 + idx
                scored.append((d, c))
            scored.sort(key=lambda x: x[0])
            return scored[:limit]
        return [(None, c) for c in candidates[:limit]]

    urls = []
    for fishery, folder, hub_short, hub_title in configs:
        days, spots, day_label = fetched[folder]
        for s in spots:
            sid = s.get("id") or s.get("spotId")
            if not sid:
                continue
            slug = s["_slug"]
            name = clean_text(s.get("name") or sid)
            region = clean_text(s.get("regionLabel") or default_region)
            sub = clean_text(s.get("subRegion") or state_name)
            badge_txt = clean_text(s.get("ratingBadge") or s.get("windowSubLabel") or "Live")
            badge_cls = pill_class(badge_txt, s.get("ratingTier"))
            lat, lon = s.get("latitude"), s.get("longitude")
            spot_url = f"{BASE_URL}/{state_code}/{folder}/{slug}/"
            urls.append(spot_url)

            short_name = shorten_spot_name(name.split("—")[0].strip())
            base_campaign = make_campaign_slug(f"web_{state_code}_{folder}", slug)
            bar_alert_html = ""
            river_notes_html = ""
            if fishery == "salmon":
                page_title = fit_seo_title([
                    f"{short_name}: Tide, Wind & Chop ({state_abbr})",
                    f"{short_name}: Tides & Wind ({state_abbr})",
                    f"{short_name} Tides & Wind",
                ])
                raw_desc = (
                    f"Live NOAA tides, marine wind chop, bar conditions, and launch windows for {name} "
                    f"({region}, {state_abbr})."
                )
                if len(raw_desc) > 155:
                    raw_desc = f"Live NOAA tides, marine wind chop, and boat launch windows for {short_name} ({region}, {state_abbr})."
                page_desc = clamp_meta_desc(raw_desc)
                bar_adv = clean_text(s.get("barAdvisory") or s.get("launchHazardNote") or "")
                buoy_h = s.get("buoyWaveHeightFt")
                buoy_p = s.get("buoyPeriodSec")
                swell_extra = f" (NDBC buoy {buoy_h:.1f} ft @ {int(round(buoy_p))}s)" if (isinstance(buoy_h, (int, float)) and buoy_h > 0 and isinstance(buoy_p, (int, float)) and buoy_p > 0) else ""
                if bar_adv:
                    bar_alert_html = f'<div class="bar-alert-banner"><strong>Ocean Bar &amp; Swell Safety:</strong> {esc(bar_adv)}{esc(swell_extra)}. Always verify official USCG bar restrictions and NWS marine advisories before crossing.</div>'
                stat1 = ("Best Window", clean_text(s.get("bestWindow") or "Check 7-Day"), clean_text(s.get("windowSubLabel") or "Launch & slack timing"), False)
                stat2 = ("Marine Wind", clean_text(s.get("windKtDisplay") or s.get("windDisplay") or "Live NWS"), clean_text(s.get("shelterBadge") or "NWS coastal forecast"), False)
                stat3 = ("Launch → Haul-Out Tide", clean_text(s.get("peakHighDisplay") or "NOAA MLLW"), clean_text(s.get("currentFlowLabel") or "Official NOAA CO-OPS"), False)
                stat4 = ("Region", region, f"{sub}, {state_abbr}", True)
                lede = f"Live NOAA CO-OPS tides, NWS marine wind, and bar/launch windows for {name} in {region}, {state_name}."
                svg_html = render_tide_svg(s.get("tideCurve") or [], mode="salmon")
                chart_title = "Today's NOAA Tide Curve"
                app_h = f"Get {short_name} Calm-Launch Alerts in CoastHook"
                app_p = f"Track 7-day launch windows, wind chop, and ocean bar conditions for {name} in the free CoastHook iOS & Android app."
                bar_faq_note = f" Bar/swell advisory: {bar_adv}{swell_extra}." if bar_adv else ""
                faqs = [
                    (f"What are today's launch conditions at {short_name}?", f"Current status is {badge_txt} with {stat2[1]} wind and {stat3[1]} tide swing.{bar_faq_note}"),
                    (f"Where does CoastHook get {short_name} tide and wind data?", "All tides come from official NOAA CO-OPS stations, offshore swell from NDBC buoys, and marine wind from NWS 2.5km NDFD forecasts."),
                ]
            elif fishery == "steelhead":
                cfs = s.get("currentObservedCfs")
                cfs_str = f"{int(round(cfs)):,} CFS" if isinstance(cfs, (int, float)) and cfs > 0 else "Live USGS"
                trend = clean_text(s.get("trendLabel") or "Observed")
                band = clean_text(s.get("fishableBandLabel") or s.get("primeBandLabel") or "USGS Gage")
                gage_ft = s.get("gageHeightFt")
                stage_sub = f"Stage {gage_ft:.2f} ft · 15-min USGS" if isinstance(gage_ft, (int, float)) and gage_ft > 0 else "15-min USGS gage"
                blown_cfs = s.get("blownOutCfs")
                reg_note = clean_text(s.get("wdfwNote") or "")
                page_title = fit_seo_title([
                    f"{short_name} Flow (CFS) & Steelhead ({state_abbr})",
                    f"{short_name} Flow (CFS) & Level",
                    f"{short_name} River Flow (CFS)",
                ])
                raw_desc = (
                    f"Live 15-minute USGS river discharge (CFS), 48-hour recession hydrograph, and rain-flow forecast "
                    f"for the {short_name} in {state_name}."
                )
                page_desc = clamp_meta_desc(raw_desc)
                stat1 = ("Current Flow", cfs_str, stage_sub, False)
                stat2 = ("Flow Trend", trend, clean_text(s.get("windowSubLabel") or "48h hydrograph trend"), False)
                stat3 = ("Fishable Band", band, (f"High/muddy >{int(round(blown_cfs)):,} CFS" if isinstance(blown_cfs, (int, float)) and blown_cfs > 0 else "Target steelhead window"), True)
                stat4 = ("Basin", region, f"{sub}, {state_abbr}", True)
                lede = f"Live 15-minute USGS stream discharge ({cfs_str}), 48-hour recession trend, and weather & rain-flow outlook for {name} in {state_name}."
                if reg_note:
                    agency_lbl = "CDFW Low-Flow & Regulation Note" if state_code == "ca" else "ODFW Regulation Note"
                    river_notes_html = f'<div class="why-banner"><strong>{agency_lbl}:</strong> {esc(reg_note)}</div>'
                svg_html = render_river_svg(
                    s.get("history48h"),
                    s.get("forecast7d"),
                    s.get("fishableMinCfs"),
                    s.get("fishableMaxCfs"),
                    s.get("blownOutCfs"),
                )
                chart_title = "48-Hour USGS Flow Hydrograph"
                app_h = f"Get {short_name} River-Drop Push Alerts"
                app_p = f"Never miss a prime post-rain drop on the {short_name}. Set free USGS river-drop alerts in the CoastHook app."
                extra_reg = f" {reg_note}" if reg_note else ""
                faqs = [
                    (f"What is the {short_name} flowing at right now?", f"The latest USGS reading is {cfs_str} ({trend}), currently rated {badge_txt}."),
                    (f"When is the best time to fish the {short_name} for winter steelhead?", f"Most {state_name} coastal steelhead rivers fish best on a steady clearing drop into their prime CFS band ({band}) after a rain pulse.{extra_reg}"),
                ]
            else:
                page_title = fit_seo_title([
                    f"{short_name}: Tide & Wind ({state_abbr})",
                    f"{short_name}: Tides & Crabbing",
                    f"{short_name} Tides & Wind",
                ])
                raw_desc = (
                    f"Live NOAA tide windows, coastal wind shelter, and fishing & crabbing forecast for {name} "
                    f"({region}, {state_abbr})."
                )
                if len(raw_desc) > 155:
                    raw_desc = f"Live NOAA tides, coastal wind, and fishing & crabbing windows for {short_name} ({region}, {state_abbr})."
                page_desc = clamp_meta_desc(raw_desc)
                best_win = clean_text(s.get("bestWindow") or "Check 7-Day")
                stat1 = ("Best Window", best_win, "Daylight access only" if "dusk" in best_win.lower() else "High-slack window", False)
                stat2 = ("Pier Wind", clean_text(s.get("windDisplay") or s.get("windKtDisplay") or "Live NWS"), clean_text(s.get("shelterBadge") or "NWS coastal wind"), False)
                stat3 = ("High Tide", clean_text(s.get("peakHighDisplay") or "NOAA MLLW"), clean_text(s.get("peakTimeDisplay") or "Official NOAA CO-OPS"), False)
                stat4 = ("Region", region, f"{sub}, {state_abbr}", True)
                lede = f"Live NOAA tide windows, coastal wind forecast, and outlook for {name} in {region}, {state_name}."
                svg_html = render_tide_svg(s.get("tideCurve") or [], mode="squid")
                chart_title = "Today's NOAA Tide Curve"
                app_h = f"Get {short_name} Prime-Tide Alerts in CoastHook"
                app_p = f"Check 7-day tide windows and set free push alerts for {name} in the CoastHook iOS & Android app."
                if "closes dusk" in best_win.lower():
                    faq_win_ans = f"{short_name} is a daylight-only pier that closes at dusk. High tide is {stat3[1]} ({stat3[2]}); check the CoastHook app for tomorrow's daylight tide windows."
                else:
                    faq_win_ans = f"Today's highlighted window is {best_win} ({badge_txt}) with high tide {stat3[1]}."
                faqs = [
                    (f"When is the best tide window at {short_name} today?", faq_win_ans),
                    (f"Is {short_name} covered in the CoastHook mobile app?", app_ver_note),
                ]

            rows_7d = build_7day_rows(days, sid, "rivers" if fishery == "steelhead" else fishery, free_days=2, app_campaign=base_campaign)
            seven_day_html = (
                f"""<section class="panel"><div class="panel-head"><h2>Today &amp; 7-Day Outlook</h2><span class="panel-note">NOAA / NWS / USGS</span></div>
                <div class="table-wrap"><table class="outlook"><thead><tr><th>Day</th><th>Best Window</th><th>Tide / Flow</th><th>Wind / Weather</th><th>Rating</th></tr></thead>
                <tbody>{rows_7d}</tbody></table></div></section>"""
                if rows_7d
                else ""
            )
            chart_section = (
                f'<section class="panel"><div class="panel-head"><h2>{esc(chart_title)}</h2><span class="panel-note">Official NOAA / USGS</span></div>{svg_html}</section>'
                if svg_html
                else ""
            )

            same_candidates = [x for x in spots if (x.get("id") or x.get("spotId")) != sid]
            nearest_same = sort_by_distance(s, same_candidates, limit=6)
            nearby_html = "".join(
                f'<a class="near-card" href="/{state_code}/{folder}/{esc(x["_slug"])}/">'
                f'<div class="near-top"><span class="near-name">{esc(clean_text(x.get("name") or ""))}</span>'
                f'<span class="near-dist">{f"{dist:.1f} mi" if dist is not None else esc(clean_text(x.get("ratingBadge") or "Live"))}</span></div>'
                f'<div class="near-sub">{esc(clean_text(x.get("regionLabel") or default_region))} &middot; {esc(clean_text(x.get("ratingBadge") or "Live"))}</div></a>'
                for dist, x in nearest_same
            )

            # Cross-pillar nearest spots (e.g. Ramp <-> Pier <-> River in the same state)
            cross_pool = []
            for _, other_folder, other_short, _ in configs:
                if other_folder == folder:
                    continue
                for ox in spots_by_folder.get(other_folder) or []:
                    cross_pool.append((other_folder, other_short, ox))
            cross_scored = []
            for ofolder, oshort, ox in cross_pool:
                olat, olon = ox.get("latitude"), ox.get("longitude")
                d = haversine_miles(lat, lon, olat, olon) if (lat is not None and lon is not None and olat is not None and olon is not None) else 9999.0
                cross_scored.append((d, ofolder, oshort, ox))
            cross_scored.sort(key=lambda x: x[0])
            cross_cards = "".join(
                f'<a class="near-card" href="/{state_code}/{ofolder}/{esc(ox["_slug"])}/">'
                f'<div class="near-top"><span class="near-name">{esc(clean_text(ox.get("name") or ""))}</span>'
                f'<span class="near-dist">{f"{d:.1f} mi" if d < 9000 else esc(oshort)}</span></div>'
                f'<div class="near-sub">{esc(oshort)} &middot; {esc(clean_text(ox.get("ratingBadge") or "Live"))}</div></a>'
                for d, ofolder, oshort, ox in cross_scored[:3]
            )
            cross_section = (
                f'<section class="panel"><div class="panel-head"><h2>Nearby {esc(state_name)} Waters</h2>'
                f'<span class="panel-note">Ramps, Rivers &amp; Piers</span></div>'
                f'<div class="nearby-grid">{cross_cards}</div></section>'
                if cross_cards
                else ""
            )

            faq_html = "".join(f'<div class="qa-item"><h3>{esc(q)}</h3><p>{esc(a)}</p></div>' for q, a in faqs)
            place_ld = {
                "@type": "Place",
                "name": name,
                "address": {
                    "@type": "PostalAddress",
                    "addressLocality": sub,
                    "addressRegion": state_abbr,
                    "addressCountry": "US",
                },
            }
            if lat is not None and lon is not None:
                place_ld["geo"] = {
                    "@type": "GeoCoordinates",
                    "latitude": round(float(lat), 5),
                    "longitude": round(float(lon), 5),
                }
            json_ld = {
                "@context": "https://schema.org",
                "@graph": [
                    make_breadcrumb_ld([
                        ("CoastHook", f"{BASE_URL}/"),
                        (state_name, f"{BASE_URL}/{state_code}/"),
                        (hub_short, f"{BASE_URL}/{state_code}/{folder}/"),
                        (short_name, spot_url),
                    ]),
                    place_ld,
                    {
                        "@type": "FAQPage",
                        "mainEntity": [
                            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                            for q, a in faqs
                        ],
                    },
                ],
            }

            spot_body = f"""
            <div class="crumb"><a href="/">CoastHook</a> / <a href="/{state_code}/">{esc(state_name)}</a> / <a href="/{state_code}/{folder}/">{esc(hub_short)}</a> / {esc(short_name)}</div>
            <section class="spot-head">
              <div class="spot-head-main">
                <div class="eyebrow-row">
                  <span class="{badge_cls}" id="live-status">{esc(badge_txt)}</span>
                  <span class="meta-loc">{esc(region)} &middot; {esc(sub)}, {esc(state_abbr)}</span>
                </div>
                <h1>{esc(name)}</h1>
                <p class="lede">{esc(lede)}</p>
              </div>
              <div class="stamp" id="live-updated">Snapshot {esc(pt_stamp)}<br/>{esc(day_label)}</div>
            </section>
            {bar_alert_html}
            {river_notes_html}
            <section class="inst-grid" aria-label="Current conditions">
              <div class="inst"><div class="inst-k">{esc(stat1[0])}</div><div class="inst-v {'text-val' if stat1[3] else ''}" id="live-window">{esc(stat1[1])}</div><div class="inst-s">{esc(stat1[2])}</div></div>
              <div class="inst"><div class="inst-k">{esc(stat2[0])}</div><div class="inst-v {'text-val' if stat2[3] else ''}" id="live-wind">{esc(stat2[1])}</div><div class="inst-s">{esc(stat2[2])}</div></div>
              <div class="inst"><div class="inst-k">{esc(stat3[0])}</div><div class="inst-v {'text-val' if stat3[3] else ''}" id="live-tide">{esc(stat3[1])}</div><div class="inst-s">{esc(stat3[2])}</div></div>
              <div class="inst"><div class="inst-k">{esc(stat4[0])}</div><div class="inst-v {'text-val' if stat4[3] else ''}">{esc(stat4[1])}</div><div class="inst-s">{esc(stat4[2])}</div></div>
            </section>
            {chart_section}
            {seven_day_html}
            {app_callout_block(app_h, app_p, campaign=base_campaign, medium="spot_cta")}
            <section class="panel"><div class="panel-head"><h2>Common Questions for {esc(short_name)}</h2></div>{faq_html}</section>
            <section class="panel"><div class="panel-head"><h2>Closest {esc(hub_title)}</h2><span class="panel-note">{esc(subtitle)}</span></div><div class="nearby-grid">{nearby_html}</div></section>
            {cross_section}
            {live_hydration_script(fishery, sid, region_id=region_id, separate_tide_time=(fishery == "squid"))}
            """
            write_page(
                f"{state_code}/{folder}/{slug}/index.html",
                render_layout(page_title, page_desc, spot_url, state_code, spot_body, json_ld=json_ld, nav_campaign=base_campaign),
            )
    return urls, spots_by_folder


def build_west_coast_directories(lastmod_iso, regional_spots_by_state=None):
    """Build state-scoped /or/ and /ca/ SEO directories with BreadcrumbList + FAQPage JSON-LD."""
    regional_spots_by_state = regional_spots_by_state or {}
    generated_urls = []

    states = [
        {
            "code": "or",
            "name": "Oregon",
            "agency": "ODFW",
            "title": "Oregon Coast Launches, Rivers & Crabbing | CoastHook",
            "desc": "Oregon Coast fishing directory: bar-crossing NOAA tide stations, steelhead USGS river gages, bay crabbing slack windows, and public piers.",
            "lede": "Bar-crossing tide stations, coastal river USGS gages, bay crabbing slack windows, and public fishing docks from Astoria and Tillamook down to Coos Bay and Brookings.",
            "live_note": "Live in CoastHook v1.2.0 today: full 7-day ranked Oregon Coast planners covering 13 boat launches with live NDBC ocean bar swell & USCG bar advisories, 12 NWPS-modeled coastal rivers with 15-minute USGS CFS hydrographs, and 10 public crabbing docks/piers — plus coastwide NOAA tides/currents, GPS Troll HUD, and Catch Logbook. Free, no account required.",
            "status_eyebrow": "Live Now in CoastHook v1.2.0",
            "status_panel_note": "Live Now in CoastHook v1.2.0",
            "hub_cta_h": "Open live 7-day Oregon Coast planners in CoastHook",
            "hub_cta_p": "CoastHook v1.2.0 includes full 7-day ranked Oregon Coast planners: 13 boat launches with live NDBC ocean bar swell & USCG bar advisories, 12 coastal steelhead/salmon rivers with 15-min USGS CFS, and 10 crabbing docks/piers. Free, no account required.",
            "dir_cta_h": "Open live 7-day Oregon Coast planners in CoastHook",
            "dir_cta_p": "CoastHook v1.2.0 includes full 7-day ranked Oregon Coast planners: 13 boat launches with live NDBC ocean bar swell & USCG bar advisories, 12 coastal steelhead/salmon rivers with 15-min USGS CFS, and 10 crabbing docks/piers. Free, no account required.",
            "faqs": [
                (
                    "Does CoastHook already cover Oregon Coast tides, bars, rivers, and crabbing?",
                    "Yes — CoastHook v1.2.0 includes full 7-day ranked Oregon Coast planners (13 boat launches with live NDBC ocean bar swell & USCG bar advisories, 12 coastal steelhead/salmon rivers with 15-minute USGS CFS & NWPS rain-flow forecasts, and 10 crabbing docks/piers), plus coastwide NOAA tides/currents, GPS Troll HUD, and Catch Logbook.",
                ),
                (
                    "Why does ebb tide matter so much on Oregon Coast bars?",
                    "When a strong outgoing ebb current meets an incoming west or northwest Pacific swell at entrances like the Columbia River Bar, Tillamook, Yaquina, Umpqua, or Coos Bay, waves steepen sharply and can break across the channel. Small boats plan bar crossings around high slack and always verify USCG bar status before leaving the basin.",
                ),
                (
                    "Where should Oregon crabbers verify biotoxin closures before soaking pots?",
                    "Always check the Oregon Department of Agriculture (ODA) and ODFW recreational shellfish safety hotline before keeping Dungeness or red rock crab, as marine biotoxins like domoic acid can close individual bays or ocean stretches on short notice.",
                ),
            ],
            "sections": [
                {
                    "slug": "ramps",
                    "nav_label": "Boat Launches",
                    "h1": "Oregon Coast Boat Launches & Bar-Crossing Tides",
                    "title": "Oregon Coast Boat Launches & Bar Tides | CoastHook",
                    "desc": "Oregon Coast saltwater launches from Buoy 10 and Garibaldi to Newport, Winchester Bay, and Charleston with NOAA tide stations and bar notes.",
                    "lede": "Primary Oregon Coast trailer launches paired with their reference NOAA tide stations, bar-crossing timing notes, and bay shelter context.",
                    "badge": "6 Coastal Ports",
                    "rows": [
                        ("Hammond Boat Basin (Buoy 10)", "Clatsop County · Columbia River Bar", "NOAA 9439040 (Astoria)", "Heavy August Chinook/Coho traffic; monitor strong river ebb against west swell and USCG bar alerts."),
                        ("Garibaldi Marina Boat Launch", "Tillamook Bay · North Coast", "NOAA 9437540 (Garibaldi)", "Inside-bay salmon and crabbing shelter; Tillamook Bar stacks quickly on outgoing tides with long-period swell."),
                        ("South Beach Marina Launch", "Yaquina Bay · Newport", "NOAA 9435380 (South Beach)", "Multi-lane concrete launch close to the Yaquina jetties for halibut, rockfish, salmon, and bay crabbing."),
                        ("Depoe Bay Boat Launch", "Lincoln County · Central Coast", "NOAA 9435827 (Depoe Bay)", "Tightest harbor entrance on the Oregon Coast; check swell period and tide stage carefully before timing the channel."),
                        ("Salmon Harbor Launch (Winchester Bay)", "Umpqua River · Douglas County", "NOAA 9434098 (Winchester Bay)", "Protected basin with quick run to Umpqua estuary salmon, crabbing, and nearshore bottomfish when the bar allows."),
                        ("Charleston Marina Launch", "Coos Bay · South Coast", "NOAA 9432780 (Charleston)", "All-tide harbor access for Coos Bay fall Chinook, bay Dungeness crab, and nearshore lingcod/rockfish."),
                    ],
                    "faqs": [
                        (
                            "Which NOAA tide stations anchor Oregon Coast boat launches?",
                            "Key primary harmonic stations include Astoria/Tongue Point (9439040) for Buoy 10, Garibaldi (9437540) for Tillamook Bay, South Beach (9435380) for Yaquina Bay, and Charleston (9432780) for Coos Bay. All are available inside CoastHook's mobile tide view today.",
                        ),
                        (
                            "When is the safest tide window to cross an Oregon coastal bar?",
                            "Small-boat skippers generally favor the end of the incoming flood into high slack when opposing current is weakest, and avoid peak ebb tides paired with west swell. Always confirm live USCG bar restrictions before clearing the jetties.",
                        ),
                    ],
                },
                {
                    "slug": "rivers",
                    "nav_label": "Coastal Rivers",
                    "h1": "Oregon Coastal Steelhead & Salmon Rivers (USGS Gages)",
                    "title": "Oregon Steelhead River Flows (USGS CFS) | CoastHook",
                    "desc": "USGS river flow gages for Oregon winter steelhead and salmon rivers: Wilson, Trask, Nestucca, Siletz, Alsea, North Umpqua, Rogue, and Chetco.",
                    "lede": "North, central, and south coast Oregon steelhead and salmon watersheds mapped to their primary USGS discharge gages.",
                    "badge": "8 Coastal Rivers",
                    "rows": [
                        ("Wilson River", "Tillamook Basin · North Coast", "USGS 14301500 (near Tillamook)", "Flashy coastal rain watershed; spikes hard on atmospheric rivers and clears quickly on a steady 24 to 48 hour drop."),
                        ("Trask River", "Tillamook Basin · North Coast", "USGS 14302480 (near Tillamook)", "Popular winter steelhead and fall Chinook system; watch tidewater backwater effects below Highway 101."),
                        ("Nestucca River", "Tillamook County · North Coast", "USGS 14303600 (near Beaver)", "Classic drift-boat and bank steelhead river; holds good green color longer than smaller north-coast creeks."),
                        ("Siletz River", "Lincoln County · Central Coast", "USGS 14305500 (at Siletz)", "Year-round summer and winter steelhead system; gage drops smoothly after rain events into prime drift shape."),
                        ("Alsea River", "Lincoln County · Central Coast", "USGS 14306500 (near Tidewater)", "High-return winter hatchery steelhead river; clears faster than nearby glacial systems after coastal squalls."),
                        ("North Umpqua River", "Douglas County · Umpqua Basin", "USGS 14319500 (at Winchester)", "Iconic summer and winter steelhead watershed with slower snow/rain recession than short coast streams."),
                        ("Rogue River", "Curry & Josephine Counties", "USGS 14372300 (near Agness)", "Major south-coast salmon and half-pounder/winter steelhead river; monitor lower canyon tributary mud inputs."),
                        ("Chetco River", "Curry County · Brookings", "USGS 14400000 (near Brookings)", "Famous emerald-green clarity; blows out fast in heavy rain and drops back into clear drift water rapidly."),
                    ],
                    "faqs": [
                        (
                            "Why do Oregon coastal rivers fish best on the drop?",
                            "Coastal rain-fed rivers like the Wilson, Nestucca, Siletz, Alsea, and Chetco turn muddy quickly during heavy storms. As rain stops and the USGS hydrograph recedes into a green tint, fresh winter steelhead move upstream and hold in softer edges.",
                        ),
                        (
                            "Are live 7-day Oregon river hydrographs available in CoastHook?",
                            "Yes — CoastHook v1.2.0 runs live 15-minute USGS hydrographs and 7-day NOAA NWPS rain-flow projections for 12 Oregon Coast rivers (Wilson, Trask, Nestucca, Nehalem, Siletz, Alsea, Siuslaw, Umpqua, Coquille, Rogue, Chetco, and more) alongside 10 Washington rivers.",
                        ),
                    ],
                },
                {
                    "slug": "crabbing",
                    "nav_label": "Bay Crabbing",
                    "h1": "Oregon Bay Crabbing: High-Slack Windows & Salinity Timing",
                    "title": "Oregon Bay Crabbing Tides & Slack Windows | CoastHook",
                    "desc": "Oregon Dungeness crabbing tide timing across Tillamook, Netarts, Yaquina, Alsea, Siuslaw, and Coos Bay with runoff and ODFW reminders.",
                    "lede": "High-slack soak windows, rain-runoff salinity checks, and public bay crabbing access across Oregon's six top Dungeness estuaries.",
                    "badge": "6 Crabbing Bays",
                    "rows": [
                        ("Tillamook Bay", "Garibaldi & Bayocean", "NOAA 9437540", "Heavy river inflow from five tributaries; best fall/winter crabbing follows several dry days on an incoming high slack."),
                        ("Netarts Bay", "Tillamook County · South of Tillamook", "NOAA 9437540 (ref)", "Minimal freshwater inflow keeps salinity high even after coastal storms, making Netarts a top wet-weather backup."),
                        ("Yaquina Bay", "Newport · South Beach & Pier", "NOAA 9435380", "Strong channel currents near the bridge; time ring and pot soaks within 90 minutes of high or low slack."),
                        ("Alsea Bay", "Waldport · Highway 101 Bridge", "NOAA 9434939 (Waldport)", "Shallow estuary that fishes well from small skiffs and the public dock during late summer and fall dry spells."),
                        ("Siuslaw River Bay", "Florence · Old Town & North Jetty", "NOAA 9434098 (ref)", "Watch river discharge after fall rainstorms; focus closer to the lower estuary mouth on clean incoming saltwater."),
                        ("Coos Bay", "Charleston & Empire Docks", "NOAA 9432780", "Large protected shipping estuary with dependable Dungeness and red rock crab action near Charleston basin."),
                    ],
                    "faqs": [
                        (
                            "What is the best tide for Oregon bay crabbing?",
                            "Incoming flood water brings salty ocean water into the bay, and crab walk most actively as current slows near high slack. Plan to soak rings or pots from roughly 2 hours before high tide through 1 hour after high slack.",
                        ),
                        (
                            "How does heavy coastal rain affect Oregon bay crabbing?",
                            "Freshwater runoff from coastal rivers pushes Dungeness crab back toward the ocean mouth. After big rainstorms, low-inflow bays like Netarts Bay or outer-mouth docks near Charleston and Newport hold higher salinity than upper estuaries.",
                        ),
                    ],
                },
                {
                    "slug": "piers",
                    "nav_label": "Public Piers",
                    "h1": "Oregon Coast Public Fishing & Crabbing Piers",
                    "title": "Oregon Coast Fishing & Crabbing Piers | CoastHook",
                    "desc": "Public Oregon Coast docks and piers for crabbing, perch, and jetty fishing in Newport, Garibaldi, Waldport, Charleston, and Bandon.",
                    "lede": "Shoreline and bay public piers across Oregon with tide-current timing, wind shelter notes, and family-friendly rail access.",
                    "badge": "5 Public Docks",
                    "rows": [
                        ("Newport Public Fishing Pier", "Yaquina Bay · Under Hwy 101 Bridge", "NOAA 9435380", "Protected bay pier popular for crab rings, surfperch, and herring; strongest current sweeps through on mid-tide."),
                        ("Garibaldi Public Pier", "Tillamook Bay · Garibaldi Harbor", "NOAA 9437540", "Easy drive-up dock inside the harbor basin for bay crabbing and bottomfish; sheltered from open ocean swell."),
                        ("Waldport Public Dock", "Alsea Bay · Port of Alsea", "NOAA 9434939", "Classic family crabbing dock along the lower Alsea estuary; best action around clean incoming high slack."),
                        ("Charleston Fishing Dock", "Coos Bay · Charleston Basin", "NOAA 9432780", "Accessible public rail near the boat basin for Dungeness crabbing, perch, and smelt when bait enters the bay."),
                        ("Bandon Weber Pier", "Coquille River · Old Town Bandon", "NOAA 9432373 (Bandon)", "Scenic river-mouth dock for bay crabbing and seasonal perch; watch afternoon north wind and ebb current."),
                    ],
                    "faqs": [
                        (
                            "When is the easiest tide to fish or crab from Oregon bay piers?",
                            "Mid-tide exchanges can sweep light sinkers and crab rings sideways under the pilings. Arriving 90 minutes before high slack gives cleaner saltwater, slower current, and easier vertical drops.",
                        ),
                        (
                            "Do I need a license to fish or crab from Oregon public piers?",
                            "Yes. Unlike California's license-free public ocean piers, Oregon requires an ODFW shellfish license for crabbing and an angling license for finfish for anglers age 12 and older. Check ODFW rules before heading out.",
                        ),
                    ],
                },
            ],
        },
        {
            "code": "ca",
            "name": "California",
            "agency": "CDFW",
            "title": "California Launches, Rivers & Ocean Piers | CoastHook",
            "desc": "California coastal fishing directory: harbor launches, CDFW low-flow steelhead river gages, Dungeness crabbing tides, and ocean piers.",
            "lede": "Harbor launch NOAA stations, CDFW low-flow steelhead river thresholds, Dungeness crabbing tide windows, and public ocean piers from Crescent City to Southern California.",
            "live_note": "Live in CoastHook v1.3.0 today: full 7-day ranked Northern California & SF Bay planners covering 12 harbor boat launches, 10 coastal steelhead rivers with 15-minute USGS CFS & 5-day CNRFC rain-flow forecasts, and 11 public ocean/bay piers — plus coastwide NOAA tides/currents, GPS Troll HUD, and Catch Logbook. Central & Southern California 7-day ranked cards are next.",
            "status_eyebrow": "Northern California Live Now (v1.3.0) · SoCal Next",
            "status_panel_note": "NorCal Live in CoastHook v1.3.0",
            "hub_cta_h": "Open live 7-day Northern California planners in CoastHook",
            "hub_cta_p": "CoastHook v1.3.0 includes full 7-day ranked Northern California & SF Bay planners: 12 harbor launches, 10 coastal steelhead rivers with 15-min USGS CFS, and 11 public piers — plus coastwide NOAA tides. Free, no account required.",
            "dir_cta_h": "Open live 7-day Northern California planners in CoastHook",
            "dir_cta_p": "CoastHook v1.3.0 includes full 7-day ranked Northern California & SF Bay planners: 12 harbor launches, 10 coastal steelhead rivers with 15-min USGS CFS, and 11 public piers — plus coastwide NOAA tides. Free, no account required.",
            "faqs": [
                (
                    "Does CoastHook cover California tides, rivers, and piers today?",
                    "Yes — CoastHook v1.3.0 includes full 7-day ranked Northern California & SF Bay planners (12 boat launches from Crescent City to Monterey, 10 coastal steelhead rivers with 15-minute USGS CFS, and 11 public ocean/bay piers), plus coastwide NOAA tide & current lookups, GPS Troll HUD, and Catch Logbook. Central & Southern California ranked cards are next.",
                ),
                (
                    "What are CDFW coastal river low-flow closures?",
                    "Between September 1 and April 30, CDFW temporarily closes selected coastal steelhead and salmon rivers whenever USGS streamflows drop below legal minimum CFS thresholds so migrating fish are not trapped in shallow pools. Anglers must always verify the official CDFW low-flow hotline before fishing.",
                ),
                (
                    "Do you need a fishing license on California public ocean piers?",
                    "Under CDFW regulations, sport fishing from a qualifying public ocean pier does not require a California sport fishing license, though all bag limits, size limits, gear limits (such as two rods/appliances), and seasonal closures still apply.",
                ),
            ],
            "sections": [
                {
                    "slug": "ramps",
                    "nav_label": "Boat Launches",
                    "h1": "California Coastal Boat Launches & Harbor Tides",
                    "title": "California Boat Launches: Harbor Tides & Swell | CoastHook",
                    "desc": "California saltwater launches from Crescent City, Humboldt Bay, Bodega Bay, and Half Moon Bay to Santa Cruz, Monterey, Ventura, and Dana Point.",
                    "lede": "Major Northern, Central, and Southern California public saltwater ramps mapped to their nearest NOAA tide stations and afternoon wind patterns.",
                    "badge": "8 Harbor Launches",
                    "rows": [
                        ("Crescent City Harbor Launch", "Del Norte County · North Coast", "NOAA 9419750 (Crescent City)", "Protected inner basin with quick access to nearshore rockfish, lingcod, and seasonal salmon; watch NW wind buildup."),
                        ("Woodley Island / Fields Landing", "Humboldt Bay · Eureka", "NOAA 9418767 (North Spit)", "Humboldt Bay entrance demands close attention to ebb-vs-swell conditions before clearing the North and South jetties."),
                        ("Westside Park Launch (Bodega Bay)", "Sonoma County · Bodega Harbor", "NOAA 9415625 (Bodega Harbor)", "Workhorse launch for rockfish, crab, halibut, and salmon; morning glass routinely turns to 20+ kt NW afternoon chop."),
                        ("Pillar Point Harbor Launch", "Half Moon Bay · San Mateo County", "NOAA 9414131 (Pillar Point)", "Multi-lane protected breakwater ramp; popular pre-dawn departure for Dungeness crab, rockfish, and coastal salmon."),
                        ("Santa Cruz Harbor Launch", "Monterey Bay North · Santa Cruz", "NOAA 9413745 (Santa Cruz)", "Monitor harbor entrance sandbar shoaling on low minus tides and south/west groundswell before launching."),
                        ("Monterey Coast Guard / Breakwater Launch", "Monterey Bay South · Monterey", "NOAA 9413450 (Monterey)", "Sheltered lee from afternoon NW wind inside southern Monterey Bay; fast run to deep canyon drop-offs."),
                        ("Ventura Harbor Public Launch", "Ventura County · Channel Islands", "NOAA 9411140 (Santa Barbara ref)", "Primary Channel Islands crossing departure; plan early departures ahead of midday Santa Barbara Channel west winds."),
                        ("Dana Point Harbor Launch", "Orange County · South Coast", "NOAA 9410660 (Los Angeles ref)", "Protected Southern California ramp for kelp-bed calico bass, halibut, and offshore pelagic runs."),
                    ],
                    "faqs": [
                        (
                            "Why do California coastal boaters launch before dawn?",
                            "Along Northern and Central California from Bodega Bay to Santa Cruz, thermal pressure gradients routinely build strong northwest winds (15 to 25+ knots) by late morning. Launching near dawn gives calmer crossings and safer harbor returns.",
                        ),
                        (
                            "Which harbors are most sensitive to low minus tides and swell?",
                            "Harbor mouths with active sandbars like Santa Cruz, Humboldt Bay, and Morro Bay can shoal sharply during winter groundswell combined with minus tides. Always check NOAA tide height and harbor patrol advisories before clearing the jetties.",
                        ),
                    ],
                },
                {
                    "slug": "rivers",
                    "nav_label": "Coastal Rivers",
                    "h1": "California Coastal Steelhead Rivers & CDFW Low-Flow Gages",
                    "title": "California Steelhead Rivers & Low-Flow CFS | CoastHook",
                    "desc": "USGS stream gages and CDFW low-flow closure CFS minimums for the Smith, Eel, Mad, Russian, San Lorenzo, and Soquel steelhead rivers.",
                    "lede": "Key California coastal steelhead rivers paired with their official USGS stream gages and CDFW Sept 1 to Apr 30 low-flow closure CFS thresholds.",
                    "badge": "6 Steelhead Gages",
                    "rows": [
                        ("Smith River", "Del Norte County · North Coast", "USGS 11532500 (Jed Smith) · 600 CFS min", "Clears faster than almost any river on the West Coast; verify CDFW low-flow status when approaching 600 CFS."),
                        ("Eel River (Mainstem)", "Humboldt County · North Coast", "USGS 11477000 (at Scotia) · 350 CFS min", "Huge watershed that takes longer to drop and clear after storms; check CDFW 350 CFS closure threshold."),
                        ("Mad River", "Humboldt County · Arcata", "USGS 11481000 (near Arcata) · 200 CFS min", "Accessible hatchery winter steelhead river; closes under CDFW low-flow rules below 200 CFS at the Arcata gage."),
                        ("Russian River", "Sonoma County · North Bay", "USGS 11467000 (Hacienda Bridge) · 300 CFS min", "Mainstem winter steelhead run; monitor both storm turbidity and the 300 CFS CDFW low-flow threshold."),
                        ("San Lorenzo River", "Santa Cruz County · Central Coast", "USGS 11160500 (at Big Trees) · 40 CFS min", "Opens only after winter rain lifts flows above the 40 CFS CDFW low-flow minimum; confirm seasonal open days."),
                        ("Soquel Creek", "Santa Cruz County · Central Coast", "USGS 11160000 (at Soquel) · 20 CFS min", "Small rain-dependent Central Coast creek regulated under the 20 CFS CDFW low-flow threshold."),
                    ],
                    "faqs": [
                        (
                            "How do I verify if a California coastal river is legally open today?",
                            "CDFW publishes official low-flow closure status updates on Monday, Wednesday, and Friday (effective the following morning) from September 1 through April 30. Use USGS gages to track trends, and always confirm the official CDFW Low-Flow Fishing Information hotline before fishing.",
                        ),
                        (
                            "Why do California rivers need both CFS minimums and storm recession tracking?",
                            "Before winter rain, rivers can be closed for low flow; immediately after atmospheric rivers, they blow out with mud. Tracking the USGS hydrograph shows both when a river crosses above its legal minimum and when it clears into green steelhead water.",
                        ),
                    ],
                },
                {
                    "slug": "crabbing",
                    "nav_label": "Crabbing Zones",
                    "h1": "California Dungeness & Rock Crabbing: Tides & Rules Check",
                    "title": "California Crabbing Tides: Pacifica to Bodega | CoastHook",
                    "desc": "California recreational crabbing tide windows for Pacifica Pier, Half Moon Bay, Bodega Bay, Ocean Beach, and Monterey Bay plus CDFW notes.",
                    "lede": "Incoming tide windows, swell safety, and CDFW trap-vs-snare regulation checkpoints across Northern and Central California's top crabbing zones.",
                    "badge": "5 Crabbing Zones",
                    "rows": [
                        ("Pacifica Municipal Pier", "San Mateo County · Ocean Pier", "NOAA 9414290 (San Francisco ref)", "Top Bay Area public pier for crab snares and hoop nets; fish the incoming flood and watch long-period swell surge."),
                        ("Half Moon Bay / Pillar Point", "San Mateo County · Harbor & Jetty", "NOAA 9414131 (Pillar Point)", "Sheltered inside harbor rock crabbing plus outer breakwater and boat hoop-net zones when swell drops."),
                        ("Bodega Bay (Doran & Spud Point)", "Sonoma County · Jetty & Bay", "NOAA 9415625 (Bodega Harbor)", "Strong channel exchange near the Doran Beach jetties; soak hoop nets around high slack and check CDFW trap status."),
                        ("San Francisco / Ocean & Baker Beach", "San Francisco County · Surf Snare", "NOAA 9414290 (Golden Gate)", "Surf-casting crab snares demands low swell period and safe beach conditions; never turn your back on sneaker waves."),
                        ("Monterey Bay & Santa Cruz", "Central Coast · Wharf & Boat", "NOAA 9413450 / 9413745", "Rock crab available year-round from wharves and nearshore reefs; verify CDFW Dungeness management zone rules."),
                    ],
                    "faqs": [
                        (
                            "Why can crab snares and hoop nets be open when crab traps are restricted?",
                            "To protect migrating whales from vertical buoy lines, CDFW periodically delays or restricts recreational Dungeness crab traps in specific fishing zones while still allowing hoop nets and crab snares. Always verify current CDFW zone notices before deploying gear.",
                        ),
                        (
                            "What tide is best for pier and surf crabbing in California?",
                            "Incoming flood tides pushing into high slack move bait scent shoreward and keep snare lines manageable compared to a ripping outgoing ebb combined with heavy surf.",
                        ),
                    ],
                },
                {
                    "slug": "piers",
                    "nav_label": "Ocean Piers",
                    "h1": "California Public Ocean Piers & Swell Conditions",
                    "title": "California Fishing Piers: Tides & Swell | CoastHook",
                    "desc": "Public California ocean piers including Pacifica, Half Moon Bay, Santa Cruz Wharf, Capitola, Monterey, Ventura, and Santa Monica tide notes.",
                    "lede": "Iconic California public fishing piers paired with their nearest NOAA tide stations, wind exposure, and Pacific swell safety notes.",
                    "badge": "7 Public Piers",
                    "rows": [
                        ("Pacifica Municipal Pier", "San Mateo County · Open Pacific", "NOAA 9414290 (ref)", "Exposed open-coast concrete pier famous for Dungeness crab, surfperch, and striped bass; check west swell before going."),
                        ("Half Moon Bay / Johnson Pier", "Pillar Point Harbor · Protected", "NOAA 9414131", "Inside-breakwater harbor dock sheltered from heavy open-ocean surf; steady rock crab, jacksmelt, and perch."),
                        ("Santa Cruz Municipal Wharf", "Santa Cruz County · Monterey Bay", "NOAA 9413745", "Long wooden wharf with easy drive-on access for perch, mackerel, rock crab, and summer halibut."),
                        ("Capitola Wharf", "Santa Cruz County · Soquel Cove", "NOAA 9413745 (ref)", "Protected northern Monterey Bay cove pier; check municipal wharf access updates after winter storm swells."),
                        ("Monterey Municipal Wharf #2", "Monterey County · South Bay", "NOAA 9413450", "Deep-water concrete/wood commercial-public pier sheltered from afternoon NW wind; holds sanddabs, mackerel, and perch."),
                        ("Ventura Pier", "Ventura County · South Coast", "NOAA 9411140 (ref)", "Long sandy-bottom ocean pier producing barred surfperch, croaker, and summer halibut; breezy in the afternoon."),
                        ("Santa Monica Pier", "Los Angeles County · Santa Monica Bay", "NOAA 9410840 (Santa Monica)", "Year-round urban ocean pier for mackerel, perch, halibut, and sharks; calmest morning wind windows before noon."),
                    ],
                    "faqs": [
                        (
                            "How does Pacific swell period affect California pier fishing?",
                            "Short-period wind waves create surface chop, while long-period groundswell (14 to 20 seconds) generates heavy surge under pier pilings and sneaker waves along beaches and jetties. Check both tide height and NDBC swell before fishing exposed piers like Pacifica.",
                        ),
                        (
                            "Are California public ocean piers really license-free?",
                            "Yes, anglers fishing from qualifying public ocean piers in California do not need a sport fishing license under CDFW rules, though all species size limits, bag limits, two-rod limits, and closed seasons are strictly enforced.",
                        ),
                    ],
                },
            ],
        },
    ]

    for st in states:
        code = st["code"]
        st_name = st["name"]
        st_url = f"{BASE_URL}/{code}/"
        generated_urls.append(st_url)

        # Build state hub directory cards
        sec_cards = []
        for sec in st["sections"]:
            sec_url = f"/{code}/{sec['slug']}/"
            sec_cards.append(f"""
            <a class="hub-card" href="{sec_url}">
              <div>
                <div class="hub-card-top">
                  <h3>{esc(st_name)} {esc(sec['nav_label'])}</h3>
                  <span class="pill pill-teal">{esc(sec['badge'])}</span>
                </div>
                <div class="hub-region">{esc(sec['lede'])}</div>
              </div>
              <div class="hub-metrics">
                <span><strong>View {esc(sec['nav_label'])} &rarr;</strong></span>
                <span>NOAA + USGS</span>
              </div>
            </a>
            """)

        st_faqs_html = "".join(
            f'<div class="qa-item"><h3>{esc(q)}</h3><p>{esc(a)}</p></div>'
            for q, a in st["faqs"]
        )
        st_ld = {
            "@context": "https://schema.org",
            "@graph": [
                make_breadcrumb_ld([
                    ("CoastHook", f"{BASE_URL}/"),
                    (f"{st_name} Fishing Directory", st_url),
                ]),
                {
                    "@type": "FAQPage",
                    "mainEntity": [
                        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                        for q, a in st["faqs"]
                    ],
                },
            ],
        }
        st_spots = regional_spots_by_state.get(code) or {}
        featured_cards = []
        for f_slug, f_label in [("ramps", "Boat Launch"), ("rivers", "Steelhead River"), ("piers", "Public Pier")]:
            for sp in (st_spots.get(f_slug) or [])[:2]:
                sp_slug = sp.get("_slug") or sp.get("id")
                if not sp_slug:
                    continue
                sp_name = clean_text(sp.get("name") or sp_slug)
                sp_badge = clean_text(sp.get("ratingBadge") or sp.get("windowSubLabel") or "Live")
                sp_reg = clean_text(sp.get("regionLabel") or st_name)
                featured_cards.append(
                    f'<a class="near-card" href="/{code}/{f_slug}/{esc(sp_slug)}/">'
                    f'<div class="near-top"><span class="near-name">{esc(sp_name)}</span>'
                    f'<span class="{pill_class(sp_badge)}">{esc(sp_badge)}</span></div>'
                    f'<div class="near-sub">{esc(f_label)} &middot; {esc(sp_reg)} &rarr;</div></a>'
                )
        featured_live_html = (
            f'<section class="panel"><div class="panel-head">'
            f'<h2>Live {esc(st_name)} Spot Forecasts</h2>'
            f'<span class="panel-note">Updated Daily · NOAA / USGS / NWS</span></div>'
            f'<div class="nearby-grid">{"".join(featured_cards)}</div></section>'
            if featured_cards
            else ""
        )

        st_body = f"""
        <div class="crumb"><a href="/">CoastHook</a> / {esc(st_name)}</div>
        <section class="spot-head">
          <div class="spot-head-main">
            <div class="eyebrow-row">
              <span class="pill pill-teal">{esc(st_name)} Coast Directory</span>
              <span class="meta-loc">{esc(st['status_eyebrow'])}</span>
            </div>
            <h1>{esc(st_name)} Coast Boat Launches, Rivers, Crabbing &amp; Piers</h1>
            <p class="lede">{esc(st['lede'])}</p>
          </div>
          <div class="stamp">West Coast Expansion<br/>Updated {esc(lastmod_iso)}</div>
        </section>

        <section class="panel">
          <div class="panel-head">
            <h2>What Works in {esc(st_name)} Today</h2>
            <span class="panel-note">Honest Coverage Status</span>
          </div>
          <p style="font-size:14px;color:var(--muted);">{esc(st['live_note'])}</p>
        </section>

        <section class="hub-grid">
          {''.join(sec_cards)}
        </section>
        {featured_live_html}

        {app_callout_block(
            st["hub_cta_h"],
            st["hub_cta_p"],
            campaign=f"web_{code}_hub",
            medium="state_hub_cta",
        )}

        <section class="panel">
          <div class="panel-head"><h2>Common {esc(st_name)} Fishing Questions</h2></div>
          {st_faqs_html}
        </section>
        """
        write_page(
            f"{code}/index.html",
            render_layout(st["title"], st["desc"], st_url, code, st_body, json_ld=st_ld, nav_campaign=f"web_{code}_hub"),
        )

        # Build each category sub-directory page (/or/ramps/, /or/rivers/, /ca/ramps/, etc.)
        for sec in st["sections"]:
            sec_url = f"{BASE_URL}/{code}/{sec['slug']}/"
            generated_urls.append(sec_url)

            rows_html = []
            for r_name, r_area, r_station, r_note in sec["rows"]:
                rows_html.append(
                    f"<tr>"
                    f'<td class="td-day">{esc(r_name)}</td>'
                    f"<td>{esc(r_area)}</td>"
                    f'<td class="td-mono">{esc(r_station)}</td>'
                    f"<td>{esc(r_note)}</td>"
                    f"</tr>"
                )

            sibling_links = "".join(
                f'<a class="near-card" href="/{code}/{s2["slug"]}/">'
                f'<div class="near-top"><span class="near-name">{esc(st_name)} {esc(s2["nav_label"])}</span>'
                f'<span class="near-dist">{esc(s2["badge"])}</span></div>'
                f'<div class="near-sub">{esc(s2["h1"])}</div></a>'
                for s2 in st["sections"]
                if s2["slug"] != sec["slug"]
            )

            sec_faqs_html = "".join(
                f'<div class="qa-item"><h3>{esc(q)}</h3><p>{esc(a)}</p></div>'
                for q, a in sec["faqs"]
            )
            sec_ld = {
                "@context": "https://schema.org",
                "@graph": [
                    make_breadcrumb_ld([
                        ("CoastHook", f"{BASE_URL}/"),
                        (st_name, st_url),
                        (sec["nav_label"], sec_url),
                    ]),
                    {
                        "@type": "FAQPage",
                        "mainEntity": [
                            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                            for q, a in sec["faqs"]
                        ],
                    },
                ],
            }

            live_state_grid = ""
            if sec["slug"] == "crabbing":
                crab_cards = []
                for c_folder, c_tag in [("piers", "Crabbing Pier"), ("ramps", "Bay Launch")]:
                    for osp in (st_spots.get(c_folder) or [])[:6]:
                        oslug = osp.get("_slug") or osp.get("id")
                        if not oslug:
                            continue
                        oname = clean_text(osp.get("name") or oslug)
                        obadge = clean_text(osp.get("ratingBadge") or osp.get("windowSubLabel") or "Live")
                        oreg = clean_text(osp.get("regionLabel") or st_name)
                        crab_cards.append(
                            f'<a class="near-card" href="/{code}/{c_folder}/{esc(oslug)}/">'
                            f'<div class="near-top"><span class="near-name">{esc(oname)}</span>'
                            f'<span class="{pill_class(obadge, osp.get("ratingTier"))}">{esc(obadge)}</span></div>'
                            f'<div class="near-sub">{esc(c_tag)} &middot; {esc(oreg)} &rarr;</div></a>'
                        )
                if crab_cards:
                    live_state_grid = (
                        f'<section class="panel"><div class="panel-head">'
                        f'<h2>Live {esc(st_name)} Crabbing Pier &amp; Bay Launch Forecasts ({len(crab_cards)})</h2>'
                        f'<span class="panel-note">High-Slack &amp; Wind Checks</span></div>'
                        f'<div class="nearby-grid">{"".join(crab_cards)}</div></section>'
                    )
            elif st_spots.get(sec["slug"]):
                sec_cards_live = []
                for osp in st_spots[sec["slug"]]:
                    oslug = osp.get("_slug") or osp.get("id")
                    if not oslug:
                        continue
                    oname = clean_text(osp.get("name") or oslug)
                    obadge = clean_text(osp.get("ratingBadge") or osp.get("windowSubLabel") or "Live")
                    oreg = clean_text(osp.get("regionLabel") or st_name)
                    sec_cards_live.append(
                        f'<a class="near-card" href="/{code}/{sec["slug"]}/{esc(oslug)}/">'
                        f'<div class="near-top"><span class="near-name">{esc(oname)}</span>'
                        f'<span class="{pill_class(obadge, osp.get("ratingTier"))}">{esc(obadge)}</span></div>'
                        f'<div class="near-sub">{esc(oreg)} &middot; Live Forecast &rarr;</div></a>'
                    )
                if sec_cards_live:
                    live_state_grid = (
                        f'<section class="panel"><div class="panel-head">'
                        f'<h2>Live {esc(st_name)} {esc(sec["nav_label"])} ({len(sec_cards_live)})</h2>'
                        f'<span class="panel-note">Live NOAA / USGS / NWS</span></div>'
                        f'<div class="nearby-grid">{"".join(sec_cards_live)}</div></section>'
                    )

            sec_body = f"""
            <div class="crumb"><a href="/">CoastHook</a> / <a href="/{code}/">{esc(st_name)}</a> / {esc(sec['nav_label'])}</div>
            <section class="spot-head">
              <div class="spot-head-main">
                <div class="eyebrow-row">
                  <span class="pill pill-teal">{esc(sec['badge'])}</span>
                  <span class="meta-loc">{esc(st_name)} &middot; {esc(st['agency'])} + NOAA/USGS Reference</span>
                </div>
                <h1>{esc(sec['h1'])}</h1>
                <p class="lede">{esc(sec['lede'])}</p>
              </div>
              <div class="stamp">West Coast Directory<br/>Updated {esc(lastmod_iso)}</div>
            </section>
            {live_state_grid}

            <section class="panel">
              <div class="panel-head">
                <h2>Reference Locations &amp; Official Stations</h2>
                <span class="panel-note">NOAA / USGS Station Guide</span>
              </div>
              <div class="table-wrap">
                <table class="outlook">
                  <thead>
                    <tr>
                      <th>Location</th>
                      <th>Region</th>
                      <th>NOAA / USGS Reference</th>
                      <th>Local Water &amp; Timing Notes</th>
                    </tr>
                  </thead>
                  <tbody>
                    {''.join(rows_html)}
                  </tbody>
                </table>
              </div>
            </section>

            <section class="panel">
              <div class="panel-head">
                <h2>Live App Status for {esc(st_name)}</h2>
                <span class="panel-note">{esc(st['status_panel_note'])}</span>
              </div>
              <p style="font-size:13.8px;color:var(--muted);">{esc(st['live_note'])}</p>
            </section>

            {app_callout_block(
                st["dir_cta_h"],
                st["dir_cta_p"],
                campaign=f"web_{code}_{sec['slug']}",
                medium="state_dir_cta",
            )}

            <section class="panel">
              <div class="panel-head"><h2>Common Questions</h2></div>
              {sec_faqs_html}
            </section>

            <section class="panel">
              <div class="panel-head">
                <h2>More {esc(st_name)} Directories</h2>
                <span class="panel-note">Explore {esc(st_name)} Coast</span>
              </div>
              <div class="nearby-grid">{sibling_links}</div>
            </section>
            """
            write_page(
                f"{code}/{sec['slug']}/index.html",
                render_layout(sec["title"], sec["desc"], sec_url, code, sec_body, json_ld=sec_ld, nav_campaign=f"web_{code}_{sec['slug']}"),
            )

    return generated_urls


def build_all():
    now_utc = datetime.now(timezone.utc)
    now_pt = now_utc - timedelta(hours=8)
    lastmod_iso = now_utc.strftime("%Y-%m-%d")
    pt_stamp = now_pt.strftime("%b %d, %I:%M %p PT").replace(" 0", " ")

    # sitemap entries: list of (url, lastmod, changefreq)
    sitemap_items = [
        (f"{BASE_URL}/", lastmod_iso, "daily"),
        (f"{BASE_URL}/download/", DOWNLOAD_LASTMOD, "monthly"),
        (f"{BASE_URL}/privacy.html", PRIVACY_LASTMOD, "yearly"),
        (f"{BASE_URL}/terms.html", TERMS_LASTMOD, "yearly"),
    ]

    configs = [
        (
            "salmon",
            "ramps",
            "Puget Sound & Strait Boat Ramps",
            "Puget Sound Boat Ramps: Tides, Wind & Chop | CoastHook",
            "Live marine launch wind (kt), wind-against-current chop, ramp tide depth, and salmon slack windows across 32 WA launches from Neah Bay to Olympia.",
        ),
        (
            "rivers",
            "rivers",
            "Washington Steelhead & Salmon Rivers",
            "WA Steelhead & Salmon River Flows (CFS) | CoastHook",
            "15-minute USGS river discharge (CFS), 48-hour recession curves, NOAA rain-flow projections, and WDFW access points on 10 Washington rivers.",
        ),
        (
            "squid",
            "piers",
            "Puget Sound Squid Piers",
            "Puget Sound Squid Piers: Tides & Wind | CoastHook",
            "Night tide high-slack windows, shoreline bluff wind shelter, and pier lighting across 16 public Puget Sound squid docks.",
        ),
    ]

    counts = {}
    top_pulse = {}
    all_spots = {}
    fetched_data = {}

    # Pre-fetch all 3 fisheries so spot detail pages can cross-link nearby pillars
    for fishery, folder, *_ in configs:
        data = fetch_fishery(fishery)
        fetched_data[fishery] = data
        days = data.get("days") or []
        spots = days[0]["spots"] if days else []
        counts[folder] = len(spots)
        all_spots[folder] = spots
        if spots:
            top_pulse[folder] = spots[0]

    def hub_group_for(fishery, s):
        if fishery == "salmon":
            code = str(s.get("wdfwAreaOrRiverCode") or "").strip()
            if code in {"4", "5", "6", "7"}:
                return ("strait", "Strait & San Juans (MA 4-7)")
            if code in {"8-1", "8-2", "9"}:
                return ("north", "North Sound (MA 8-9)")
            if code == "10":
                return ("central", "Seattle / MA 10")
            return ("south", "South Sound & Hood Canal (MA 11-13)")
        if fishery == "rivers":
            sub = str(s.get("subRegion") or "").lower()
            if any(k in sub for k in ["olympic", "forks", "aberdeen", "satsop", "hoh", "humptulips", "wynoochee"]):
                return ("olympic", "Olympic & Coastal")
            if any(k in sub for k in ["castle rock", "cowlitz", "lewis", "kalama", "southwest"]):
                return ("southwest", "SW Washington")
            return ("puget", "Puget Sound Basins")
        # piers (squid)
        code = str(s.get("wdfwAreaOrRiverCode") or "").strip()
        if code in {"8-1", "8-2", "9"}:
            return ("north", "North Sound (MA 8-9)")
        if code == "10":
            return ("central", "Seattle / MA 10")
        return ("south", "South Sound (MA 11-13)")

    def river_spark_stroke(badge):
        cls = pill_class(badge)
        if "pill-red" in cls:
            return "#F87171"
        if "pill-amber" in cls:
            return "#FBBF24"
        return "#34D399"

    for fishery, folder, hub_title, hub_page_title, hub_desc in configs:
        data = fetched_data[fishery]
        days = data.get("days") or []
        day0 = days[0]
        day_label = clean_text(day0.get("fullLabel") or "Today")
        spots = day0["spots"]

        hub_url = f"{BASE_URL}/{folder}/"
        sitemap_items.append((hub_url, lastmod_iso, "daily"))

        # Build App-Matched Hub Index Cards with region groups & instant search metadata
        cards_html = []
        group_order = []
        group_counts = {}
        for s in spots:
            sid = s["id"]
            name = clean_text(s["name"])
            region = clean_text(s.get("regionLabel") or "")
            sub = clean_text(s.get("subRegion") or "")
            region_line = f"{region} · {sub}".strip(" ·")
            badge = clean_text(s.get("ratingBadge") or s.get("windowSubLabel") or "")
            pcls = pill_class(badge)
            grp_key, grp_label = hub_group_for(fishery, s)
            if grp_key not in group_counts:
                group_order.append((grp_key, grp_label))
                group_counts[grp_key] = 0
            group_counts[grp_key] += 1
            search_blob = f"{name} {region} {sub} {badge}".lower()

            if fishery == "rivers":
                cfs = f"{int(round(s.get('currentObservedCfs') or 0)):,} CFS" if s.get("currentObservedCfs") else "USGS Live"
                chg = s.get("change24hPct")
                chg_str = f"{chg:+.0f}% 24h" if isinstance(chg, (int, float)) else clean_text(s.get("trendLabel") or "Steady")
                stage = f"Stage {s.get('gageHeightFt')} ft" if s.get("gageHeightFt") else ""
                rmeta = " · ".join(x for x in [chg_str, stage] if x)
                spark = render_river_sparkline(s.get("history48h"), s.get("forecast7d"), stroke=river_spark_stroke(badge))
                prime_band = clean_text(s.get("fishableBandLabel") or "USGS Gage")
                cards_html.append(f"""
            <a class="hub-card" href="/{folder}/{esc(sid)}/" data-group="{esc(grp_key)}" data-search="{esc(search_blob)}">
              <div>
                <div class="hub-card-top">
                  <div>
                    <h3>{esc(name)}</h3>
                    <div class="hub-region">{esc(sub)} &middot; {esc(clean_text(s.get('targetSpecies') or 'Steelhead & Salmon'))}</div>
                  </div>
                  <span class="{pcls}">{esc(badge)}</span>
                </div>
                <div class="river-row">
                  <div>
                    <div class="river-cfs mono">{esc(cfs)}</div>
                    <div class="river-meta">{esc(rmeta)}</div>
                  </div>
                  {spark}
                </div>
              </div>
              <div class="hub-metrics">
                <span>Prime <strong>{esc(prime_band)}</strong></span>
                <span class="details-pill">Details &rsaquo;</span>
              </div>
            </a>
            """)
            elif fishery == "salmon":
                ma_code = clean_text(s.get("regionLabel") or "")
                ma_chip = f'<span class="ma-chip">{esc(ma_code.replace("Marine Area ", "MA "))}</span>' if ma_code else ""
                w0 = pick_matching_salmon_window(s)
                period_lbl = clean_text(w0.get("shortChipLabel") or "Launch").upper()
                win = clean_text(s.get("bestWindow") or w0.get("dockWindow") or "Check Window")
                bite_str = ""
                if s.get("windowSubLabel"):
                    bite_str = clean_text(s.get("windowSubLabel"))
                elif w0.get("biteWindow"):
                    bite_str = f"Bite {clean_text(w0.get('biteWindow'))}"
                    if w0.get("slackClock"):
                        bite_str += f" · Slack {clean_text(w0.get('slackClock'))}"
                tide_rng = clean_text(s.get("peakHighDisplay") or w0.get("tideRangeDisplay") or "")
                wind = clean_text(s.get("windKtDisplay") or s.get("windDisplay") or "")
                shelter = clean_text(s.get("shelterBadge") or "")
                wsub = " · ".join(x for x in [f"Tide {tide_rng}" if tide_rng else "", wind, shelter] if x)
                access = clean_text(s.get("accessTitle") or sub)
                bite_html = f'<div class="window-bite">{esc(bite_str)}</div>' if bite_str else ""
                cards_html.append(f"""
            <a class="hub-card" href="/{folder}/{esc(sid)}/" data-group="{esc(grp_key)}" data-search="{esc(search_blob)}">
              <div>
                <div class="hub-card-top">
                  <div>
                    <h3>{esc(name)}{ma_chip}</h3>
                    <div class="hub-region">{esc(sub)}</div>
                  </div>
                </div>
                <div class="window-box">
                  <div class="window-box-top">
                    <span class="window-kicker">BEST BITE &middot; {esc(period_lbl)}</span>
                    <span class="{pcls}">{esc(badge)}</span>
                  </div>
                  <div class="window-main mono">{esc(win)}</div>
                  {bite_html}
                  <div class="window-sub">{esc(wsub)}</div>
                </div>
              </div>
              <div class="hub-metrics">
                <span>{esc(access)}</span>
                <span class="details-pill">Details &rsaquo;</span>
              </div>
            </a>
            """)
            else:  # squid piers
                ma_code = clean_text(s.get("regionLabel") or "")
                ma_chip = f'<span class="ma-chip">{esc(ma_code.replace("Marine Area ", "MA "))}</span>' if ma_code else ""
                win = clean_text(s.get("bestWindow") or "Evening High")
                wind = clean_text(s.get("windDisplay") or "")
                shelter = clean_text(s.get("shelterBadge") or "")
                peak = clean_text(s.get("peakHighDisplay") or "")
                wsub = " · ".join(x for x in [wind, shelter, f"High {peak}" if peak else ""] if x)
                access = clean_text(s.get("accessTitle") or sub)
                cards_html.append(f"""
            <a class="hub-card" href="/{folder}/{esc(sid)}/" data-group="{esc(grp_key)}" data-search="{esc(search_blob)}">
              <div>
                <div class="hub-card-top">
                  <div>
                    <h3>{esc(name)}{ma_chip}</h3>
                    <div class="hub-region">{esc(sub)}</div>
                  </div>
                </div>
                <div class="window-box">
                  <div class="window-box-top">
                    <span class="window-kicker">BEST &middot; NIGHT</span>
                    <span class="{pcls}">{esc(badge)}</span>
                  </div>
                  <div class="window-main mono">{esc(win)}</div>
                  <div class="window-sub">{esc(wsub)}</div>
                </div>
              </div>
              <div class="hub-metrics">
                <span>{esc(access)}</span>
                <span class="details-pill">Details &rsaquo;</span>
              </div>
            </a>
            """)

        filter_chips_html = [
            f'<button class="filter-chip active" type="button" data-filter="all">All ({len(spots)})</button>'
        ]
        for gk, gl in group_order:
            filter_chips_html.append(
                f'<button class="filter-chip" type="button" data-filter="{esc(gk)}">{esc(gl)} ({group_counts[gk]})</button>'
            )
        filter_bar_html = f"""
        <div class="filter-bar" aria-label="Filter locations">
          <div class="chip-row">{''.join(filter_chips_html)}</div>
          <input class="hub-search" id="hub-search" type="search" placeholder="Search {esc(folder)} or area..." aria-label="Filter locations" />
        </div>
        """
        filter_script = """
        <script>
          (function () {
            var chips = document.querySelectorAll(".filter-chip[data-filter]");
            var search = document.getElementById("hub-search");
            var cards = document.querySelectorAll(".hub-card[data-group]");
            var activeGroup = "all";
            function apply() {
              var q = (search && search.value ? search.value.trim().toLowerCase() : "");
              cards.forEach(function (c) {
                var grpOk = activeGroup === "all" || c.getAttribute("data-group") === activeGroup;
                var txtOk = !q || (c.getAttribute("data-search") || "").indexOf(q) !== -1;
                c.classList.toggle("is-hidden", !(grpOk && txtOk));
              });
            }
            chips.forEach(function (ch) {
              ch.addEventListener("click", function () {
                activeGroup = ch.getAttribute("data-filter") || "all";
                chips.forEach(function (x) { x.classList.toggle("active", x === ch); });
                apply();
              });
            });
            if (search) search.addEventListener("input", apply);
          })();
        </script>
        """

        ramp_hub_photo = ""
        if folder == "ramps":
            ramp_hub_photo = """
        <figure class="field-photo">
          <img src="/assets/don-armeni-5am-launch.jpg" alt="Pre-dawn salmon boat trailers lined up at Don Armeni Boat Ramp in West Seattle looking across Elliott Bay toward the Seattle skyline" width="1440" height="1080" />
          <figcaption>
            <span>DON ARMENI BOAT RAMP &middot; AREA 10 (WEST SEATTLE)</span>
            <span>PRE-DAWN LAUNCH LINEUP ACROSS ELLIOTT BAY</span>
          </figcaption>
        </figure>
        """

        hub_body = f"""
        <div class="crumb"><a href="/">CoastHook</a> / {esc(hub_title)}</div>
        <section class="spot-head">
          <div class="spot-head-main">
            <div class="eyebrow-row">
              <span class="pill pill-teal">{len(spots)} Washington Locations</span>
              <span class="meta-loc">Ranked for {esc(day_label)}</span>
            </div>
            <h1>{esc(hub_title)}</h1>
            <p class="lede">{esc(hub_desc)}</p>
          </div>
          <div class="stamp">Updated {esc(pt_stamp)}<br/>NOAA + NWS 2.5km + USGS</div>
        </section>
        {ramp_hub_photo}
        {filter_bar_html}
        <section class="hub-grid">
          {''.join(cards_html)}
        </section>

        {app_callout_block(
            "Take these forecasts onto the water",
            "Check hourly wind-vs-current chop, run a 30-second GPS drift check for trolling speed, or set river CFS drop alerts on iOS and Android. Free to browse without an account.",
            campaign=f"web_hub_{folder}",
            medium="hub_cta",
        )}
        {filter_script}
        """
        hub_ld = {
            "@context": "https://schema.org",
            "@graph": [
                make_breadcrumb_ld([("CoastHook", f"{BASE_URL}/"), (hub_title, hub_url)]),
                {
                    "@type": "ItemList",
                    "name": hub_title,
                    "numberOfItems": len(spots),
                    "itemListElement": [
                        {
                            "@type": "ListItem",
                            "position": idx + 1,
                            "name": clean_text(sp["name"]),
                            "url": f"{BASE_URL}/{folder}/{sp['id']}/",
                        }
                        for idx, sp in enumerate(spots)
                    ],
                },
            ],
        }
        write_page(
            f"{folder}/index.html",
            render_layout(hub_page_title, hub_desc, hub_url, folder, hub_body, json_ld=hub_ld, nav_campaign=f"web_hub_{folder}"),
        )

        # Build Individual Spot Pages
        for s in spots:
            sid = s["id"]
            name = clean_text(s["name"])
            region = clean_text(s.get("regionLabel") or "Puget Sound")
            sub = clean_text(s.get("subRegion") or "Washington")
            lat, lon = s.get("latitude"), s.get("longitude")
            spot_url = f"{BASE_URL}/{folder}/{sid}/"
            sitemap_items.append((spot_url, lastmod_iso, "daily"))

            # True geographic distance sorting for Nearby spots (same pillar)
            peers = []
            for o in spots:
                if o["id"] == sid:
                    continue
                dist = haversine_miles(lat, lon, o.get("latitude"), o.get("longitude"))
                peers.append((dist, o))
            peers.sort(key=lambda x: x[0])
            nearby_cards = []
            for dist, o in peers[:6]:
                dist_lbl = f"{dist:.1f} mi" if dist < 500 else ""
                if fishery == "rivers":
                    ocfs = f"{int(round(o.get('currentObservedCfs') or 0)):,} CFS" if o.get("currentObservedCfs") else ""
                    osub = f"{ocfs} · {clean_text(o.get('windowSubLabel',''))}".strip(" ·")
                else:
                    osub = f"{clean_text(o.get('bestWindow',''))} · {clean_text(o.get('ratingBadge',''))}".strip(" ·")
                nearby_cards.append(
                    f'<a class="near-card" href="/{folder}/{esc(o["id"])}/">'
                    f'<div class="near-top"><span class="near-name">{esc(o.get("shortName") or o["name"])}</span>'
                    f'<span class="near-dist">{esc(dist_lbl)}</span></div>'
                    f'<div class="near-sub">{esc(osub)}</div></a>'
                )
            nearby_html = "".join(nearby_cards)

            # Cross-pillar nearby links (strengthens internal SEO graph across ramps / rivers / piers)
            cross_pool = []
            pillar_meta = [
                ("ramps", "Boat Ramp"),
                ("rivers", "Steelhead River"),
                ("piers", "Squid Pier"),
            ]
            for other_folder, other_tag in pillar_meta:
                if other_folder == folder:
                    continue
                for o in all_spots.get(other_folder) or []:
                    d = haversine_miles(lat, lon, o.get("latitude"), o.get("longitude"))
                    cross_pool.append((d, other_folder, other_tag, o))
            cross_pool.sort(key=lambda x: x[0])
            cross_cards = []
            for d, ofolder, otag, o in cross_pool[:3]:
                dist_lbl = f"{d:.1f} mi" if d < 500 else ""
                if ofolder == "rivers":
                    ocfs = f"{int(round(o.get('currentObservedCfs') or 0)):,} CFS" if o.get("currentObservedCfs") else "USGS Live"
                    osub = f"{otag} · {ocfs}"
                else:
                    osub = f"{otag} · {clean_text(o.get('ratingBadge') or o.get('bestWindow') or '')}".strip(" ·")
                cross_cards.append(
                    f'<a class="near-card" href="/{ofolder}/{esc(o["id"])}/">'
                    f'<div class="near-top"><span class="near-name">{esc(o.get("shortName") or o["name"])}</span>'
                    f'<span class="near-dist">{esc(dist_lbl)}</span></div>'
                    f'<div class="near-sub">{esc(osub)}</div></a>'
                )
            cross_nearby_section = ""
            if cross_cards:
                cross_title = (
                    "Nearby Piers & Steelhead Rivers"
                    if folder == "ramps"
                    else ("Nearby Boat Ramps & Squid Piers" if folder == "rivers" else "Nearby Boat Ramps & Rivers")
                )
                cross_nearby_section = f"""
            <section class="panel">
              <div class="panel-head">
                <h2>{esc(cross_title)}</h2>
                <span class="panel-note">Plan backup water nearby</span>
              </div>
              <div class="nearby-grid">{''.join(cross_cards)}</div>
            </section>
            """

            maps_url = f"https://www.google.com/maps/search/?api=1&query={lat},{lon}" if (lat and lon) else ""
            coord_str = f"{abs(lat):.4f}°N, {abs(lon):.4f}°W" if (lat and lon) else "Washington"
            seven_day_rows = build_7day_rows(days, sid, fishery, free_days=2, app_campaign=make_campaign_slug(f"web_{folder}", sid))

            short_name = shorten_spot_name(name)
            if fishery == "squid":
                page_title = fit_seo_title([
                    f"{short_name}: Squid Tide & Wind Shelter",
                    f"{short_name}: Squid Tide & Wind",
                    f"{short_name} Squid Tides",
                ])
                raw_desc = f"Tonight's squid jigging window, bluff wind shelter, dock lights, and 7-day NOAA evening tide chart for {name} in {sub}, WA ({region})."
                if len(raw_desc) > 155:
                    raw_desc = f"Tonight's squid window, bluff wind shelter, dock lights, and 7-day NOAA night tide chart for {short_name} in {sub}, WA ({region})."
                page_desc = clamp_meta_desc(raw_desc)
                lede = (
                    f"Night tide height, dock orientation ({clean_text(s.get('windSubLabel','Puget Sound shoreline'))}), "
                    f"and wind exposure for squid jigging at {name} in {sub} (WDFW {region})."
                )
                stat1 = ("Tonight's Squid Window", clean_text(s.get("bestWindow") or "Check App"), clean_text(s.get("windowDetailLabel")), False)
                stat2 = ("Wind & Pier Shelter", clean_text(s.get("windDisplay") or "Calm"), f"{clean_text(s.get('shelterBadge'))} · {clean_text(s.get('windSubLabel'))}".strip(" ·"), False)
                stat3 = ("Evening High Tide", f"{clean_text(s.get('peakHighDisplay'))} @ {clean_text(s.get('peakTimeDisplay'))}".strip(" @"), clean_text(s.get("currentFlowLabel")), False)
                stat4 = ("Dock Hours & Lights", clean_text(s.get("accessTitle") or "Public Pier"), clean_text(s.get("accessSubLabel") or "Bring headlamp / overhead lights"), True)
                chart_title = f"Evening & Overnight NOAA Tide Curve ({day_label})"
                swing_raw = re.sub(r"\s*swing\s*$", "", clean_text(s.get("tidalSwingDisplay") or ""), flags=re.I).strip()
                chart_note = f"{swing_raw} tidal swing" if swing_raw else "NOAA Harmonic Station"
                orient_clause = lower_first(s.get("windSubLabel") or "") or "faces Puget Sound"
                chart_html = render_tide_svg(s.get("tideCurve"), mode="squid")
                col4_th = "Night Wind & Shelter"
                col3_th = "Evening High"

                field_notes_html = f"""
                <div class="panel">
                  <div class="panel-head"><h2>Pier Details &amp; Dock Notes</h2></div>
                  <ul class="kv-list">
                    <li><span class="kv-k">WDFW Catch Area</span><span class="kv-v mono">{esc(region)} ({esc(sub)})</span></li>
                    <li><span class="kv-k">Dock Orientation</span><span class="kv-v">{esc(clean_text(s.get('windSubLabel') or 'Public shoreline pier'))}</span></li>
                    <li><span class="kv-k">Hours &amp; Lighting</span><span class="kv-v">{esc(clean_text(s.get('accessTitle')))} &middot; {esc(clean_text(s.get('accessSubLabel')))}</span></li>
                    <li><span class="kv-k">Evening Weather</span><span class="kv-v">{esc(str(s.get('temperatureF') or ''))}&deg;F &middot; {esc(clean_text(s.get('rainDisplay') or 'Check radar'))}</span></li>
                    <li><span class="kv-k">Coordinates</span><span class="kv-v mono"><a href="{esc(maps_url)}" target="_blank" rel="noopener">{esc(coord_str)} &nearr;</a></span></li>
                  </ul>
                </div>
                <div class="panel">
                  <div class="panel-head"><h2>How This Pier Fishes</h2></div>
                  <p style="font-size:13.8px;color:var(--muted);margin-bottom:10px;">
                    Puget Sound squid schools push along the shoreline drop-offs after dark, holding longest under dock lights when tidal current slows near high slack.
                  </p>
                  <p style="font-size:13.8px;color:var(--muted);">
                    Because {esc(name)} {esc(orient_clause)}, wind angle matters as much as tide height: keeping the breeze at your back lets 1.5 to 2.5 size jigs sink straight into the light cone without bowing your line.
                  </p>
                </div>
                """
                faqs = [
                    (
                        f"When is the best tide to jig squid at {name}?",
                        f"At {name} ({region}), squid action usually builds on the incoming evening flood and peaks within 60 to 90 minutes of high slack after dark. For {day_label}, the primary window is {clean_text(s.get('bestWindow'))} ({clean_text(s.get('windowDetailLabel'))}).",
                    ),
                    (
                        f"Is {name} out of the wind tonight?",
                        f"The pier {orient_clause}. Current forecast calls for {clean_text(s.get('windDisplay'))}, rated {clean_text(s.get('shelterBadge'))} for keeping light squid jigs vertical.",
                    ),
                    (
                        f"Does {name} have night lighting and late hours?",
                        f"Listed dock access for {name} in {sub}: {clean_text(s.get('accessTitle'))} ({clean_text(s.get('accessSubLabel'))}). Always check posted city or park signs at the trailhead for seasonal gate hours.",
                    ),
                ]
                app_h = f"Compare all 16 squid piers before driving to {sub}"
                app_p = "When wind shifts across Puget Sound, one shore blows out while the opposite bluff stays glass calm. Open CoastHook on iOS or Android to rank sheltered piers for tonight."

            elif fishery == "salmon":
                page_title = fit_seo_title([
                    f"{short_name}: Tide, Wind & Chop ({region})",
                    f"{short_name}: Tide, Wind & Chop",
                    f"{short_name}: Tide & Wind",
                ])
                raw_desc = f"Live launch wind (kt), wind-vs-current chop, ramp tide curve, and 7-day NOAA slack salmon windows for {name} in {sub}, WA ({region})."
                if len(raw_desc) > 155:
                    raw_desc = f"Live launch wind (kt), wind-vs-current chop, ramp tide curve, and 7-day NOAA slack windows for {short_name} in {sub}, WA ({region})."
                if len(raw_desc) > 155:
                    raw_desc = f"Live launch wind, wind-vs-current chop, ramp tide curve, and 7-day NOAA slack windows for {short_name} ({region}), WA."
                page_desc = clamp_meta_desc(raw_desc)
                lede = (
                    f"Morning launch wind, wind-against-current chop check, and ramp tide stages for {name} "
                    f"in {sub} (WDFW {region})."
                )
                stat1 = ("Slack & Launch Window", clean_text(s.get("bestWindow") or "Check App"), clean_text(s.get("windowSubLabel")), False)
                stat2 = ("Marine Wind & Lee", clean_text(s.get("windKtDisplay") or s.get("windDisplay")), clean_text(s.get("shelterBadge")), False)
                stat3 = ("Launch → Haul-Out Tide", clean_text(s.get("peakHighDisplay") or "NOAA Live"), clean_text(s.get("currentFlowLabel")), False)
                stat4 = ("Ramp Lanes & Hours", clean_text(s.get("accessTitle") or "Public Ramp"), clean_text(s.get("accessSubLabel")), True)
                chart_title = f"Daytime NOAA Ramp Tide Curve ({day_label})"
                chart_note = clean_text(s.get("noaaTideStation") or "NOAA Harmonic Station")
                chart_html = render_tide_svg(s.get("tideCurve"), mode="salmon")
                col4_th = "Marine Wind & Shelter"
                col3_th = "Launch → Haul Tide"

                field_notes_html = f"""
                <div class="panel">
                  <div class="panel-head"><h2>Ramp &amp; Station Reference</h2></div>
                  <ul class="kv-list">
                    <li><span class="kv-k">Marine Area</span><span class="kv-v mono">{esc(region)} &middot; {esc(sub)}</span></li>
                    <li><span class="kv-k">Lanes &amp; Hours</span><span class="kv-v">{esc(clean_text(s.get('accessTitle')))}</span></li>
                    <li><span class="kv-k">Shoreline Exposure</span><span class="kv-v">{esc(clean_text(s.get('accessSubLabel')))}</span></li>
                    <li><span class="kv-k">NOAA Tide Station</span><span class="kv-v mono">{esc(clean_text(s.get('noaaTideStation') or 'Local Puget Sound Harmonic'))}</span></li>
                    <li><span class="kv-k">NOAA Current Station</span><span class="kv-v mono">{esc(clean_text(s.get('noaaCurrentStation') or 'Nearest Admiralty / Sound Station'))}</span></li>
                    <li><span class="kv-k">Ramp Coordinates</span><span class="kv-v mono"><a href="{esc(maps_url)}" target="_blank" rel="noopener">{esc(coord_str)} &nearr;</a></span></li>
                  </ul>
                </div>
                <div class="panel">
                  <div class="panel-head"><h2>Chop &amp; Regulations Check</h2></div>
                  <p style="font-size:13.8px;color:var(--muted);margin-bottom:10px;">
                    <strong style="color:var(--text);">Wind vs. Current:</strong> {esc(clean_text(s.get('windVsCurrentSummary') or s.get('chopLabel') or 'Check opposing flood/ebb current against NWS wind before clearing the breakwater.'))}
                  </p>
                  <p style="font-size:13.8px;color:var(--muted);">
                    <strong style="color:var(--text);">Run &amp; Rules:</strong> {esc(clean_text(s.get('windowDetailLabel')))}. {esc(clean_text(s.get('rampSeasonNote') or 'Check WDFW emergency rules for current Marine Area Chinook and Coho retention quotas before launching.'))}
                  </p>
                </div>
                """
                faqs = [
                    (
                        f"How are launch conditions at {name} today?",
                        f"For {day_label}, {name} ({sub}) is rated {clean_text(s.get('ratingBadge'))} with {clean_text(s.get('windKtDisplay') or s.get('windDisplay'))} marine wind ({clean_text(s.get('shelterBadge'))}). {clean_text(s.get('windVsCurrentSummary') or '')}",
                    ),
                    (
                        f"What time is slack tide near {name}?",
                        f"The primary launch-to-haul salmon window for {day_label} is {clean_text(s.get('bestWindow'))} ({clean_text(s.get('windowDetailLabel'))}), referenced to NOAA tide station {clean_text(s.get('noaaTideStation') or sub)} and current station {clean_text(s.get('noaaCurrentStation') or region)}.",
                    ),
                    (
                        f"How many lanes does {name} have and what wind blows it out?",
                        f"{name} features {clean_text(s.get('accessTitle'))}. Local exposure note: {clean_text(s.get('accessSubLabel'))}.",
                    ),
                ]
                app_h = "Dial in downrigger speed once you clear the dock"
                app_p = "GPS speed-over-ground lies when Puget Sound tide rips at 2.5 knots. Use CoastHook's 30-second neutral Drift Check on iOS or Android to hold true Chinook and Coho lure speed through the water."

            else:  # rivers
                cfs_val = f"{int(round(s.get('currentObservedCfs') or 0)):,} CFS" if s.get("currentObservedCfs") else "USGS Live"
                chg = s.get("change24hPct")
                chg_str = f" ({chg:+.0f}% in 24h)" if isinstance(chg, (int, float)) else ""
                page_title = fit_seo_title([
                    f"{short_name} Flow (CFS) & Level ({sub})",
                    f"{short_name} Flow (CFS) & Steelhead Level",
                    f"{short_name} Flow (CFS) & Level",
                ])
                page_desc = clamp_meta_desc(
                    f"Live 15-min USGS discharge (CFS), 48h hydrograph, 7-day NOAA rain-flow forecast, and WDFW access points for the {name} near {sub}, WA."
                )
                lede = (
                    f"Live USGS discharge and river stage near {sub} ({clean_text(s.get('accessSubLabel'))}), "
                    f"benchmarked against the {clean_text(s.get('fishableBandLabel'))} steelhead and salmon flow band."
                )
                stat1 = ("Live USGS Discharge", cfs_val, f"Stage {s.get('gageHeightFt','N/A')} ft{chg_str}", False)
                stat2 = ("24-Hour River Trend", clean_text(s.get("trendLabel") or "Steady"), clean_text(s.get("windowSubLabel")), False)
                stat3 = ("Prime Fishable Band", clean_text(s.get("fishableBandLabel") or "Check Gage"), f"Blowout above {int(s.get('blownOutCfs') or 0):,} CFS" if s.get("blownOutCfs") else clean_text(s.get("windowDetailLabel")), False)
                stat4 = ("Target Run & WDFW Code", clean_text(s.get("targetSpecies") or "Winter Steelhead"), f"WDFW Code {s.get('wdfwAreaOrRiverCode','')} · Check E-Rules".strip(" ·"), True)
                chart_title = f"{name} 48-Hour USGS Flow & Forecast Hydrograph"
                chart_note = clean_text(s.get("accessSubLabel") or f"USGS Gage · {sub}")
                chart_html = render_river_svg(
                    s.get("history48h"),
                    s.get("forecast7d"),
                    s.get("fishableMinCfs"),
                    s.get("fishableMaxCfs"),
                    s.get("blownOutCfs"),
                )
                col4_th = "Rain & Flow Trend"
                col3_th = "Projected Flow"

                access_sites = s.get("wdfwAccessSites") or []
                if access_sites:
                    acc_items = []
                    for a in access_sites[:4]:
                        alat, alon = a.get("latitude"), a.get("longitude")
                        amap = f"https://www.google.com/maps/search/?api=1&query={alat},{alon}" if (alat and alon) else ""
                        link_tag = f' &middot; <a href="{esc(amap)}" target="_blank" rel="noopener">Map &nearr;</a>' if amap else ""
                        acc_items.append(
                            f'<div class="access-item">'
                            f'<div class="access-name">{esc(a.get("name"))}</div>'
                            f'<div class="access-meta">{esc(clean_text(a.get("facilitySummary")))} &middot; {esc(a.get("managingEntity","WDFW"))}{link_tag}</div>'
                            f'<div class="access-dir">{esc(clean_text(a.get("directions")))}</div>'
                            f"</div>"
                        )
                    access_panel = f"""
                    <div class="panel">
                      <div class="panel-head"><h2>Public Access &amp; Boat Launches</h2><span class="panel-note">WDFW Managed Sites</span></div>
                      {''.join(acc_items)}
                    </div>
                    """
                else:
                    access_panel = f"""
                    <div class="panel">
                      <div class="panel-head"><h2>Gage &amp; River Notes</h2></div>
                      <p style="font-size:13.8px;color:var(--muted);">{esc(clean_text(s.get('windowDetailLabel')))}. {esc(clean_text(s.get('wdfwNote')))}</p>
                    </div>
                    """

                field_notes_html = f"""
                <div class="panel">
                  <div class="panel-head"><h2>Gage &amp; Watershed Benchmarks</h2></div>
                  <ul class="kv-list">
                    <li><span class="kv-k">USGS Gage Reference</span><span class="kv-v mono">{esc(clean_text(s.get('accessSubLabel') or sub))}</span></li>
                    <li><span class="kv-k">Current Stage</span><span class="kv-v mono">{esc(str(s.get('gageHeightFt') or 'N/A'))} ft ({esc(cfs_val)})</span></li>
                    <li><span class="kv-k">Green Water Band</span><span class="kv-v mono">{esc(clean_text(s.get('fishableBandLabel')))}</span></li>
                    <li><span class="kv-k">High / Muddy Threshold</span><span class="kv-v mono">{esc(f"{int(s.get('blownOutCfs') or 0):,} CFS") if s.get('blownOutCfs') else 'Varies by tributary'}</span></li>
                    <li><span class="kv-k">WDFW River Code</span><span class="kv-v mono">{esc(str(s.get('wdfwAreaOrRiverCode') or 'N/A'))}</span></li>
                    <li><span class="kv-k">Gage Coordinates</span><span class="kv-v mono"><a href="{esc(maps_url)}" target="_blank" rel="noopener">{esc(coord_str)} &nearr;</a></span></li>
                  </ul>
                  <p style="font-size:12.8px;color:var(--dim);margin-top:10px;">{esc(clean_text(s.get('wdfwNote') or 'Verify current WDFW emergency closures and wild steelhead release rules before fishing.'))}</p>
                </div>
                {access_panel}
                """
                faqs = [
                    (
                        f"What CFS flow fishes best on the {name}?",
                        f"On the {name} at {sub} ({clean_text(s.get('accessSubLabel'))}), bank and drift-boat anglers typically look for flows inside {clean_text(s.get('fishableBandLabel'))}, especially on a dropping green recession after rain. Clarity usually degrades above {int(s.get('blownOutCfs') or 0):,} CFS.",
                    ),
                    (
                        f"Is the {name} dropping or rising today?",
                        f"Latest 15-minute USGS reading is {cfs_val} at {s.get('gageHeightFt','N/A')} ft ({clean_text(s.get('trendLabel'))}, {clean_text(s.get('windowSubLabel'))}). {clean_text(s.get('windowDetailLabel'))}.",
                    ),
                    (
                        f"Where are the public WDFW access points on the {name}?",
                        (
                            f"Public launches and walk-ins include {', '.join(a.get('name','') for a in access_sites[:4])}. "
                            if access_sites
                            else f"Check WDFW River Code {s.get('wdfwAreaOrRiverCode','')} near {sub}. "
                        )
                        + clean_text(s.get("wdfwNote") or "Verify WDFW emergency regulations before heading out."),
                    ),
                ]
                app_h = f"Get notified when the {name} drops into prime shape"
                app_p = "Instead of refreshing USGS tables all week, use CoastHook on iOS or Android to compare all 10 Washington steelhead rivers side by side and catch the green drop after a storm."

            # Structured Data: BreadcrumbList + Place + FAQPage
            json_ld = {
                "@context": "https://schema.org",
                "@graph": [
                    make_breadcrumb_ld([
                        ("CoastHook", f"{BASE_URL}/"),
                        (hub_title, hub_url),
                        (name, spot_url),
                    ]),
                    {
                        "@type": "Place",
                        "name": name,
                        "description": page_desc,
                        "url": spot_url,
                        "address": {"@type": "PostalAddress", "addressLocality": sub, "addressRegion": "WA", "addressCountry": "US"},
                        **(
                            {"geo": {"@type": "GeoCoordinates", "latitude": lat, "longitude": lon}}
                            if (lat and lon)
                            else {}
                        ),
                    },
                    {
                        "@type": "FAQPage",
                        "mainEntity": [
                            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                            for q, a in faqs
                        ],
                    },
                ],
            }

            faq_html = "".join(
                f'<div class="qa-item"><h3>{esc(q)}</h3><p>{esc(a)}</p></div>' for q, a in faqs
            )

            badge_txt = clean_text(s.get("ratingBadge") or s.get("windowSubLabel") or "Live Forecast")
            badge_cls = pill_class(badge_txt, s.get("ratingTier"))

            chart_section = ""
            if chart_html:
                chart_section = f"""
                <section class="panel">
                  <div class="panel-head">
                    <h2>{esc(chart_title)}</h2>
                    <span class="panel-note">{esc(chart_note)}</span>
                  </div>
                  {chart_html}
                </section>
                """

            seven_day_section = ""
            if seven_day_rows:
                win_th = "Launch & Bite Window" if fishery == "salmon" else "Best Window"
                seven_day_section = f"""
                <section class="panel">
                  <div class="panel-head">
                    <h2>7-Day Conditions Outlook</h2>
                    <span class="panel-note">NOAA + NWS 2.5km Forecast</span>
                  </div>
                  <div class="table-wrap">
                    <table class="outlook">
                      <thead>
                        <tr>
                          <th>Day</th>
                          <th>{esc(win_th)}</th>
                          <th>{esc(col3_th)}</th>
                          <th>{esc(col4_th)}</th>
                          <th>Rating</th>
                        </tr>
                      </thead>
                      <tbody>
                        {seven_day_rows}
                      </tbody>
                    </table>
                  </div>
                </section>
                """

            # Dedicated Morning / Afternoon Bite & Launch Windows panel for Boat Ramps (matches mobile app)
            bite_windows_section = ""
            if fishery == "salmon":
                sws = s.get("salmonWindows") or []
                if sws:
                    bw_cards = []
                    for idx, w in enumerate(sws):
                        sev = str(w.get("chopSeverity") or "").upper()
                        wscore = w.get("displayScore")
                        sev_label = sev.replace("_", " ").title() if sev else "Forecast"
                        if sev == "GLASS":
                            w_badge = f"{wscore} GLASS LAUNCH" if wscore is not None else "GLASS LAUNCH"
                            c_extra = ""
                            w_pcls = "pill"
                        elif sev in ("STEEP_CHOP", "ROUGH", "BLOWN_OUT", "DANGEROUS"):
                            w_badge = f"{wscore} {sev.replace('_', ' ')}" if wscore is not None else sev_label
                            c_extra = " is-bad"
                            w_pcls = "pill pill-red"
                        else:
                            w_badge = f"{wscore} {sev.replace('_', ' ')}" if wscore is not None else sev_label
                            c_extra = " is-warn"
                            w_pcls = "pill pill-amber"
                        p_lbl = clean_text(w.get("periodLabel") or ("Morning Window" if idx == 0 else "Afternoon Window"))
                        is_best_win = clean_text(w.get("dockWindow") or "") == clean_text(s.get("bestWindow") or "")
                        kicker_txt = f"BEST BITE · {p_lbl.upper()}" if is_best_win else p_lbl.upper()
                        b_win = clean_text(w.get("biteWindow") or "")
                        d_win = clean_text(w.get("dockWindow") or "")
                        sl_lbl = clean_text(w.get("slackTurnLabel") or (f"Slack {w.get('slackClock')}" if w.get("slackClock") else ""))
                        meta_parts = [
                            f"Launch–Haul {d_win}" if d_win else "",
                            f"Tide {clean_text(w.get('tideRangeDisplay'))}" if w.get("tideRangeDisplay") else "",
                            clean_text(w.get("windKtDisplay")),
                            clean_text(w.get("currentSummary")),
                        ]
                        meta_line = " · ".join(x for x in meta_parts if x)
                        why_w = clean_text((w.get("weatherBreakdown") or {}).get("whyExplanation") or w.get("seaStateSummary") or "")
                        why_w_html = f'<div class="bite-card-why">{esc(why_w)}</div>' if why_w else ""
                        bw_cards.append(f"""
                        <div class="bite-card{c_extra}">
                          <div class="bite-card-top">
                            <span class="bite-card-kicker">{esc(kicker_txt)}</span>
                            <span class="{w_pcls}">{esc(w_badge)}</span>
                          </div>
                          <div class="bite-card-main mono">Bite {esc(b_win or d_win)}</div>
                          <div class="bite-card-slack">{esc(sl_lbl)}</div>
                          <div class="bite-card-meta">{esc(meta_line)}</div>
                          {why_w_html}
                        </div>
                        """)
                    bite_windows_section = f"""
                    <section class="panel">
                      <div class="panel-head">
                        <h2>Today's Bite &amp; Launch Windows ({esc(day_label)})</h2>
                        <span class="panel-note">1h Before &middot; Slack Turn &middot; 1h After</span>
                      </div>
                      <div class="bite-grid">{''.join(bw_cards)}</div>
                    </section>
                    """

            spot_photo_html = ""
            if sid == "don-armeni-ramp":
                spot_photo_html = """
            <figure class="field-photo">
              <img src="/assets/don-armeni-5am-launch.jpg" alt="Pre-dawn salmon boat trailers lined up at Don Armeni Boat Ramp in West Seattle with the Seattle skyline across Elliott Bay" width="1440" height="1080" />
              <figcaption>
                <span>DON ARMENI 5-LANE CONCRETE LAUNCH &middot; ALKI / WEST SEATTLE</span>
                <span>PRE-DAWN LAUNCH LINEUP FACING ELLIOTT BAY</span>
              </figcaption>
            </figure>
            """

            # App-matched "Why <Badge>" condition summary banner
            if fishery == "salmon":
                sw0 = pick_matching_salmon_window(s)
                why_detail = clean_text(
                    (sw0.get("weatherBreakdown") or {}).get("whyExplanation")
                    or s.get("windVsCurrentSummary")
                    or f"{clean_text(s.get('windKtDisplay') or s.get('windDisplay'))} ({clean_text(s.get('shelterBadge'))}), {clean_text(s.get('windowDetailLabel'))}"
                )
            elif fishery == "rivers":
                why_detail = clean_text(
                    f"USGS {cfs_val} ({clean_text(s.get('trendLabel'))}) against the {clean_text(s.get('fishableBandLabel'))} prime flow band. {clean_text(s.get('windowDetailLabel'))}"
                )
            else:
                pk_hi = clean_text(s.get("peakHighDisplay"))
                pk_tm = clean_text(s.get("peakTimeDisplay"))
                hi_part = f"evening high {pk_hi} at {pk_tm}" if (pk_hi and pk_tm) else (f"evening high {pk_hi}" if pk_hi else "official NOAA evening tide")
                why_detail = clean_text(
                    f"{clean_text(s.get('windDisplay'))} ({clean_text(s.get('shelterBadge'))}), {hi_part}."
                )
            why_banner_html = (
                f'<div class="why-banner"><strong>Why {esc(badge_txt)}:</strong> {esc(why_detail)}</div>'
                if why_detail
                else ""
            )

            spot_body = f"""
            <div class="crumb"><a href="/">CoastHook</a> / <a href="/{folder}/">{esc(hub_title)}</a> / {esc(name)}</div>
            <section class="spot-head">
              <div class="spot-head-main">
                <div class="eyebrow-row">
                  <span class="{badge_cls}" id="live-status">{esc(badge_txt)}</span>
                  <span class="meta-loc">{esc(region)} &middot; {esc(sub)}, WA</span>
                </div>
                <h1>{esc(name)}</h1>
                <p class="lede">{esc(lede)}</p>
              </div>
              <div class="stamp" id="live-updated">Snapshot {esc(pt_stamp)}<br/>{esc(day_label)}</div>
            </section>
            {why_banner_html}
            {spot_photo_html}
            <section class="inst-grid" aria-label="Current conditions">
              <div class="inst">
                <div class="inst-k">{esc(stat1[0])}</div>
                <div class="inst-v {'text-val' if stat1[3] else ''}" id="live-window">{esc(stat1[1])}</div>
                <div class="inst-s">{esc(stat1[2])}</div>
              </div>
              <div class="inst">
                <div class="inst-k">{esc(stat2[0])}</div>
                <div class="inst-v {'text-val' if stat2[3] else ''}" id="live-wind">{esc(stat2[1])}</div>
                <div class="inst-s">{esc(stat2[2])}</div>
              </div>
              <div class="inst">
                <div class="inst-k">{esc(stat3[0])}</div>
                <div class="inst-v {'text-val' if stat3[3] else ''}" id="live-tide">{esc(stat3[1])}</div>
                <div class="inst-s">{esc(stat3[2])}</div>
              </div>
              <div class="inst">
                <div class="inst-k">{esc(stat4[0])}</div>
                <div class="inst-v {'text-val' if stat4[3] else ''}">{esc(stat4[1])}</div>
                <div class="inst-s">{esc(stat4[2])}</div>
              </div>
            </section>

            {bite_windows_section}

            {chart_section}

            {seven_day_section}

            <section class="two-col">
              {field_notes_html}
            </section>

            {app_callout_block(app_h, app_p, campaign=f"web_{folder}_{sid}", medium="spot_cta")}

            <section class="panel">
              <div class="panel-head"><h2>Common Questions for {esc(name)}</h2></div>
              {faq_html}
            </section>

            <section class="panel">
              <div class="panel-head">
                <h2>Closest {esc(hub_title)}</h2>
                <span class="panel-note">Sorted by straight-line distance</span>
              </div>
              <div class="nearby-grid">{nearby_html}</div>
            </section>
            {cross_nearby_section}
            {live_hydration_script(fishery, sid)}
            """

            write_page(
                f"{folder}/{sid}/index.html",
                render_layout(page_title, page_desc, spot_url, folder, spot_body, json_ld=json_ld, nav_campaign=f"web_{folder}_{sid}"),
            )

    # Build Live Regional Spot Pages: Oregon Coast (/or/*) & Northern California (/ca/*)
    regional_specs = [
        {
            "region_id": "or-coast",
            "state_code": "or",
            "state_name": "Oregon",
            "state_abbr": "OR",
            "default_region": "Oregon Coast",
            "subtitle": "Live Oregon Coast & Columbia",
            "app_ver_note": "Yes — CoastHook v1.3.0 includes full 7-day Oregon Coast & Columbia forecasts for ramps, piers, and steelhead rivers.",
            "configs": [
                ("salmon", "ramps", "Oregon Boat Launches", "Oregon Coast Boat Ramps"),
                ("steelhead", "rivers", "Oregon Steelhead Rivers", "Oregon Coastal Steelhead Rivers"),
                ("squid", "piers", "Oregon Public Piers", "Oregon Public Piers & Crab Docks"),
            ],
        },
        {
            "region_id": "ca-north",
            "state_code": "ca",
            "state_name": "California",
            "state_abbr": "CA",
            "default_region": "Northern California",
            "subtitle": "Live Northern California & SF Bay",
            "app_ver_note": "Yes — CoastHook v1.3.0 includes full 7-day Northern California & SF Bay forecasts for launches, piers, and steelhead rivers.",
            "configs": [
                ("salmon", "ramps", "California Boat Launches", "Northern California Boat Launches"),
                ("steelhead", "rivers", "California Steelhead Rivers", "California Coastal Steelhead Rivers"),
                ("squid", "piers", "California Ocean Piers", "Northern California Ocean & Bay Piers"),
            ],
        },
    ]
    regional_spot_urls = []
    regional_spots_by_state = {}
    for rspec in regional_specs:
        r_urls, r_spots = build_regional_spot_pages(pt_stamp, lastmod_iso, rspec)
        regional_spot_urls.extend(r_urls)
        regional_spots_by_state[rspec["state_code"]] = r_spots
        for r_url in r_urls:
            sitemap_items.append((r_url, lastmod_iso, "daily"))

    # Build State-Scoped West Coast Directories (/or/ and /ca/)
    wc_pages = build_west_coast_directories(lastmod_iso, regional_spots_by_state=regional_spots_by_state)
    for wc_url in wc_pages:
        sitemap_items.append((wc_url, lastmod_iso, "daily"))

    # Update live 3-pillar app-styled planner widget inside docs/index.html if markers exist
    home_path = os.path.join(DOCS_DIR, "index.html")
    if os.path.exists(home_path) and len(top_pulse) == 3:
        home_txt = open(home_path, encoding="utf-8").read()
        if "<!-- LIVE_PULSE_START -->" in home_txt and "<!-- LIVE_PULSE_END -->" in home_txt:
            ramps_list = all_spots.get("ramps") or [top_pulse["ramps"]]
            rivers_list = all_spots.get("rivers") or [top_pulse["rivers"]]
            piers_list = all_spots.get("piers") or [top_pulse["piers"]]

            # Pick 3 top diverse ramps: Seattle/MA 10, North/South Sound, and Strait/San Juans
            sound_areas = {"10"}
            north_south = {"8-1", "8-2", "9", "11", "12", "13"}
            strait_areas = {"4", "5", "6", "7"}
            picked_ramps = []
            for bucket in (sound_areas, north_south, strait_areas):
                cand = next((r for r in ramps_list if str(r.get("wdfwAreaOrRiverCode")) in bucket and r not in picked_ramps), None)
                if cand:
                    picked_ramps.append(cand)
            for r in ramps_list:
                if len(picked_ramps) >= 3:
                    break
                if r not in picked_ramps:
                    picked_ramps.append(r)

            def render_home_ramp_card(r):
                ma_short = clean_text(r.get("regionLabel") or "").replace("Marine Area ", "MA ")
                badge = clean_text(r.get("ratingBadge") or "Live")
                w0 = pick_matching_salmon_window(r)
                period_lbl = clean_text(w0.get("shortChipLabel") or "Launch").upper()
                bite_str = ""
                if r.get("windowSubLabel"):
                    bite_str = clean_text(r.get("windowSubLabel"))
                elif w0.get("biteWindow"):
                    bite_str = f"Bite {clean_text(w0.get('biteWindow'))}"
                    if w0.get("slackClock"):
                        bite_str += f" · Slack {clean_text(w0.get('slackClock'))}"
                tide_rng = clean_text(r.get("peakHighDisplay") or w0.get("tideRangeDisplay") or "")
                wline = " · ".join(
                    x for x in [
                        f"Tide {tide_rng}" if tide_rng else "",
                        clean_text(r.get("windKtDisplay") or r.get("windDisplay")),
                        clean_text(r.get("shelterBadge")),
                    ] if x
                )
                bite_html = f'\n              <div class="app-window-bite">{esc(bite_str)}</div>' if bite_str else ""
                return f"""          <a class="app-spot-card" href="/ramps/{esc(r['id'])}/">
            <div class="app-card-head">
              <div class="app-card-name-row">
                <span class="app-card-name">{esc(clean_text(r['name']))}</span>
                <span class="ma-chip">{esc(ma_short)}</span>
              </div>
            </div>
            <div class="app-window-box">
              <div class="app-window-top">
                <span class="app-window-kicker">BEST BITE &middot; {esc(period_lbl)}</span>
                <span class="{pill_class(badge)}">{esc(badge)}</span>
              </div>
              <div class="app-window-time mono">{esc(clean_text(r.get('bestWindow')))}</div>{bite_html}
              <div class="app-window-sub">{esc(wline)}</div>
            </div>
            <div class="app-card-foot">
              <span>{esc(clean_text(r.get('accessTitle') or r.get('subRegion')))}</span>
              <span class="details-pill">Details &rsaquo;</span>
            </div>
          </a>"""

            def render_home_river_card(rv):
                badge = clean_text(rv.get("windowSubLabel") or rv.get("ratingBadge") or "USGS Live")
                cfs_s = f"{int(round(rv.get('currentObservedCfs') or 0)):,} CFS" if rv.get("currentObservedCfs") else "USGS Live"
                chg = rv.get("change24hPct")
                chg_s = f"{chg:+.0f}% 24h" if isinstance(chg, (int, float)) else clean_text(rv.get("trendLabel") or "Steady")
                spark = render_river_sparkline(rv.get("history48h"), rv.get("forecast7d"), stroke=river_spark_stroke(badge))
                return f"""          <a class="app-spot-card" href="/rivers/{esc(rv['id'])}/">
            <div class="app-card-head">
              <div class="app-card-name-row">
                <span class="app-card-name">{esc(clean_text(rv['name']))}</span>
                <span class="ma-chip">{esc(clean_text(rv.get('subRegion')))}</span>
              </div>
              <span class="{pill_class(badge)}">{esc(badge)}</span>
            </div>
            <div class="river-row">
              <div>
                <div class="river-cfs mono">{esc(cfs_s)}</div>
                <div class="river-meta">{esc(chg_s)} &middot; Prime {esc(clean_text(rv.get('fishableBandLabel')))}</div>
              </div>
              {spark}
            </div>
            <div class="app-card-foot">
              <span>{esc(clean_text(rv.get('targetSpecies') or 'Steelhead & Salmon'))}</span>
              <span class="details-pill">Details &rsaquo;</span>
            </div>
          </a>"""

            def render_home_pier_card(p):
                ma_short = clean_text(p.get("regionLabel") or "").replace("Marine Area ", "MA ")
                badge = clean_text(p.get("ratingBadge") or "Live")
                wline = " · ".join(
                    x for x in [
                        clean_text(p.get("windDisplay")),
                        clean_text(p.get("shelterBadge")),
                    ] if x
                )
                return f"""          <a class="app-spot-card" href="/piers/{esc(p['id'])}/">
            <div class="app-card-head">
              <div class="app-card-name-row">
                <span class="app-card-name">{esc(clean_text(p['name']))}</span>
                <span class="ma-chip">{esc(ma_short)}</span>
              </div>
            </div>
            <div class="app-window-box">
              <div class="app-window-top">
                <span class="app-window-kicker">BEST &middot; NIGHT</span>
                <span class="{pill_class(badge)}">{esc(badge)}</span>
              </div>
              <div class="app-window-time mono">{esc(clean_text(p.get('bestWindow')))}</div>
              <div class="app-window-sub">{esc(wline)}</div>
            </div>
            <div class="app-card-foot">
              <span>{esc(clean_text(p.get('accessTitle') or p.get('subRegion')))}</span>
              <span class="details-pill">Details &rsaquo;</span>
            </div>
          </a>"""

            ramps_cards = "\n".join(render_home_ramp_card(r) for r in picked_ramps[:3])
            rivers_cards = "\n".join(render_home_river_card(rv) for rv in rivers_list[:3])
            piers_cards = "\n".join(render_home_pier_card(p) for p in piers_list[:3])

            pulse_block = f"""<!-- LIVE_PULSE_START -->
        <div class="planner-topbar">
          <div class="planner-title"><span class="live-dot"></span>Live 7-Day Planner</div>
          <span class="planner-stamp">{esc(pt_stamp.upper())}</span>
        </div>
        <div class="seg-bar" role="tablist" aria-label="Fishery pillar">
          <button class="seg-btn active" type="button" data-tab="ramps" aria-selected="true">Boat Ramps</button>
          <button class="seg-btn" type="button" data-tab="rivers" aria-selected="false">WA Rivers</button>
          <button class="seg-btn" type="button" data-tab="piers" aria-selected="false">Squid Piers</button>
        </div>
        <div class="app-card-stack" data-panel="ramps">
{ramps_cards}
          <a class="planner-more" href="/ramps/">Compare all {counts['ramps']} Washington Boat Ramps &rarr;</a>
        </div>
        <div class="app-card-stack" data-panel="rivers" hidden>
{rivers_cards}
          <a class="planner-more" href="/rivers/">Compare all {counts['rivers']} WA Steelhead Rivers &rarr;</a>
        </div>
        <div class="app-card-stack" data-panel="piers" hidden>
{piers_cards}
          <a class="planner-more" href="/piers/">Compare all {counts['piers']} Puget Sound Squid Piers &rarr;</a>
        </div>
        <!-- LIVE_PULSE_END -->"""
            home_txt = re.sub(
                r"<!-- LIVE_PULSE_START -->.*?<!-- LIVE_PULSE_END -->",
                pulse_block,
                home_txt,
                flags=re.S,
            )
            if APPLE_PROVIDER_TOKEN:
                pt_q = urllib.parse.quote(APPLE_PROVIDER_TOKEN)
                home_txt = re.sub(
                    r'(https://apps\.apple\.com/us/app/coasthook-puget-sound-fishing/id6785412778\?)(?:pt=[^&"]*&amp;|pt=[^&"]*&)?',
                    rf'\1pt={pt_q}&amp;',
                    home_txt,
                )
            with open(home_path, "w", encoding="utf-8") as f:
                f.write(home_txt)
            if os.path.isdir(LIVE_SITE_DIR) and os.path.abspath(DOCS_DIR) != os.path.abspath(LIVE_SITE_DIR):
                with open(os.path.join(LIVE_SITE_DIR, "index.html"), "w", encoding="utf-8") as f:
                    f.write(home_txt)

    # Also sync APPLE_PT into download/index.html when COASTHOOK_APPLE_PT is set
    if APPLE_PROVIDER_TOKEN:
        for base in [DOCS_DIR, LIVE_SITE_DIR]:
            dl_path = os.path.join(base, "download", "index.html")
            if os.path.exists(dl_path):
                dl_txt = open(dl_path, encoding="utf-8").read()
                dl_txt = re.sub(r'var APPLE_PT = "[^"]*";', f'var APPLE_PT = "{APPLE_PROVIDER_TOKEN}";', dl_txt)
                pt_q = urllib.parse.quote(APPLE_PROVIDER_TOKEN)
                dl_txt = re.sub(
                    r'(href="https://apps\.apple\.com/us/app/coasthook-puget-sound-fishing/id6785412778\?)(?:pt=[^&"]*&amp;|pt=[^&"]*&)?',
                    rf'\1pt={pt_q}&amp;',
                    dl_txt,
                )
                with open(dl_path, "w", encoding="utf-8") as f:
                    f.write(dl_txt)

    # Write sitemap.xml (daily lastmod for dynamic forecast pages; static lastmod for legal docs)
    sm_entries = "\n".join(
        f"  <url><loc>{esc(u)}</loc><lastmod>{esc(lm)}</lastmod><changefreq>{esc(cf)}</changefreq></url>"
        for u, lm, cf in sitemap_items
    )
    write_page(
        "sitemap.xml",
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{sm_entries}\n</urlset>\n',
    )
    write_page("robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {BASE_URL}/sitemap.xml\n")

    # Write llms.txt (AI Search / LLM retrieval index)
    ramp_lines = "\n".join(
        f"- [{clean_text(s['name'])}]({BASE_URL}/ramps/{s['id']}/) ({clean_text(s.get('regionLabel',''))}, {clean_text(s.get('subRegion','WA'))})"
        for s in (all_spots.get("ramps") or [])
    )
    river_lines = "\n".join(
        f"- [{clean_text(s['name'])}]({BASE_URL}/rivers/{s['id']}/) ({clean_text(s.get('subRegion','WA'))}, Prime {clean_text(s.get('fishableBandLabel',''))})"
        for s in (all_spots.get("rivers") or [])
    )
    pier_lines = "\n".join(
        f"- [{clean_text(s['name'])}]({BASE_URL}/piers/{s['id']}/) ({clean_text(s.get('regionLabel',''))}, {clean_text(s.get('subRegion','WA'))})"
        for s in (all_spots.get("piers") or [])
    )

    def regional_llms_lines(st_code, folder, default_sub):
        spots = (regional_spots_by_state.get(st_code) or {}).get(folder) or []
        return "\n".join(
            f"- [{clean_text(s['name'])}]({BASE_URL}/{st_code}/{folder}/{s.get('_slug') or s['id']}/) ({clean_text(s.get('regionLabel') or default_sub)})"
            for s in spots
        )

    or_ramps_llms = regional_llms_lines("or", "ramps", "Oregon Coast")
    or_rivers_llms = regional_llms_lines("or", "rivers", "Oregon Coast")
    or_piers_llms = regional_llms_lines("or", "piers", "Oregon Coast")
    ca_ramps_llms = regional_llms_lines("ca", "ramps", "Northern California")
    ca_rivers_llms = regional_llms_lines("ca", "rivers", "Northern California")
    ca_piers_llms = regional_llms_lines("ca", "piers", "Northern California")
    or_spot_count = sum(len(v) for v in (regional_spots_by_state.get("or") or {}).values())
    ca_spot_count = sum(len(v) for v in (regional_spots_by_state.get("ca") or {}).values())

    llms_txt = f"""# CoastHook

> CoastHook (Ramp, River & Pier) is a free West Coast fishing and boating conditions web directory and mobile app (iOS and Android) built in Washington by RXL Logic. It combines live NOAA CO-OPS tides and tidal currents, NWS 2.5km marine wind-against-current chop, NDBC buoy swell, 15-minute USGS river discharge (CFS) hydrographs, NOAA NWPS/CNRFC rain-flow projections, WDFW/ODFW/CDFW public access reference data, and an on-water GPS Troll HUD surface drift check.

## Official Links & Store Downloads
- Website: {BASE_URL}/
- Smart App Download: {BASE_URL}/download/
- Apple App Store (iOS): {IOS_BASE_URL}
- Google Play (Android): {ANDROID_BASE_URL}
- YouTube: https://www.youtube.com/@CoastHook
- Instagram: https://www.instagram.com/coasthook/
- TikTok: https://www.tiktok.com/@coasthookfishing
- X: https://x.com/coasthook
- Facebook: https://www.facebook.com/coasthook/
- Reddit Community: https://www.reddit.com/r/CoastHook/

## Coverage Status (Honest Scope — v1.3.0)
- **Live Full 7-Day Ranked Planners Today (126 Spots Across WA, OR & Northern CA):**
  - **Washington:** 32 Puget Sound, Strait of Juan de Fuca & San Juan boat launches (WDFW Marine Areas 4-13), 10 Washington steelhead and salmon rivers with 15-minute USGS CFS hydrographs, and 16 Puget Sound public night squid piers with shoreline bluff wind-shelter scoring.
  - **Oregon Coast:** 13 boat launches with live NDBC ocean bar swell & USCG bar advisories, 12 NWPS-modeled coastal steelhead & salmon rivers with 15-minute USGS CFS hydrographs, and 10 public crabbing docks/piers.
  - **Northern California & SF Bay:** 12 harbor boat launches (Crescent City to Monterey), 10 coastal steelhead rivers with 15-minute USGS CFS & 5-day CNRFC rain-flow forecasts, and 11 public ocean & bay piers. Free to browse without an account.
- **Coastwide Today:** Live NOAA tide station predictions across WA, OR, and CA, major NOAA current stations (including Puget Sound, Yaquina Bay, Humboldt Bay, and San Francisco Bay), GPS Troll HUD surface drift check, and Private Catch Logbook.
- **Next Expansion:** Central & Southern California 7-day ranked planners.

## Primary Hubs
- [Puget Sound & Strait Boat Ramps (32 Launches)]({BASE_URL}/ramps/)
- [Washington Steelhead & Salmon Rivers (10 USGS Gages)]({BASE_URL}/rivers/)
- [Puget Sound Night Squid Piers (16 Public Piers)]({BASE_URL}/piers/)
- [Oregon Coast Directory (35 Live Spots)]({BASE_URL}/or/)
  - [Oregon Boat Launches & Bar-Crossing Tides]({BASE_URL}/or/ramps/)
  - [Oregon Coastal Steelhead Rivers (USGS Gages)]({BASE_URL}/or/rivers/)
  - [Oregon Bay Crabbing Tides]({BASE_URL}/or/crabbing/)
  - [Oregon Public Piers]({BASE_URL}/or/piers/)
- [California Coast Directory (33 Live NorCal Spots)]({BASE_URL}/ca/)
  - [California Coastal Boat Launches]({BASE_URL}/ca/ramps/)
  - [California Coastal Steelhead Rivers & CDFW Low-Flow Gages]({BASE_URL}/ca/rivers/)
  - [California Dungeness & Rock Crabbing]({BASE_URL}/ca/crabbing/)
  - [California Public Ocean Piers]({BASE_URL}/ca/piers/)

## Washington Boat Ramps (32)
{ramp_lines}

## Washington Steelhead & Salmon Rivers (10)
{river_lines}

## Puget Sound Public Squid Piers (16)
{pier_lines}

## Oregon Coast Boat Launches ({len((regional_spots_by_state.get('or') or {}).get('ramps') or [])})
{or_ramps_llms}

## Oregon Coastal Steelhead Rivers ({len((regional_spots_by_state.get('or') or {}).get('rivers') or [])})
{or_rivers_llms}

## Oregon Coast Crabbing & Public Piers ({len((regional_spots_by_state.get('or') or {}).get('piers') or [])})
{or_piers_llms}

## Northern California Boat Launches ({len((regional_spots_by_state.get('ca') or {}).get('ramps') or [])})
{ca_ramps_llms}

## Northern California Steelhead Rivers ({len((regional_spots_by_state.get('ca') or {}).get('rivers') or [])})
{ca_rivers_llms}

## Northern California Ocean & Bay Piers ({len((regional_spots_by_state.get('ca') or {}).get('piers') or [])})
{ca_piers_llms}

## Data Sources & Independence
- Official public data feeds: NOAA CO-OPS (tides & currents), NWS 2.5km NDFD (marine wind & weather), NDBC buoys (ocean swell), USGS Water Services (15-min stream discharge), NOAA NWPS/CNRFC (river rain-flow forecasts), and WDFW/ODFW/CDFW public access & creel records.
- Independent tool built by RXL Logic. Not affiliated with WDFW, ODFW, CDFW, NOAA, or USGS.
"""
    write_page("llms.txt", llms_txt)

    print(
        f"GENERATED_PSEO_OK: piers={counts['piers']}, ramps={counts['ramps']}, "
        f"rivers={counts['rivers']}, or_spots={or_spot_count}, ca_spots={ca_spot_count}, "
        f"wc_expansion={len(wc_pages)}, total_pages={sum(counts.values()) + 3 + len(regional_spot_urls) + len(wc_pages)}, "
        f"sitemap_urls={len(sitemap_items)}"
    )


if __name__ == "__main__":
    build_all()
