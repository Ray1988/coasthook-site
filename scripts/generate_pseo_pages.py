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
from datetime import datetime, timedelta, timezone

BASE_URL = "https://coasthook.com"
API_BASE = "https://weather-gemini-backend-j4akgfjmya-uc.a.run.app"
IOS_URL = "https://apps.apple.com/us/app/coasthook-puget-sound-fishing/id6785412778"
ANDROID_URL = "https://play.google.com/store/apps/details?id=com.onwatermarine.app"
_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DOCS_DIR = _REPO_ROOT if os.path.exists(os.path.join(_REPO_ROOT, "CNAME")) else os.path.join(_REPO_ROOT, "docs")
LIVE_SITE_DIR = "/Users/rayli/project/salmonFishingAssistant/coasthook-site"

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
  --bg: #081119;
  --bg-elev: #0D1924;
  --panel: #101F2D;
  --panel-alt: #0B1620;
  --line: #1D3144;
  --line-soft: #152535;
  --text: #EAF0F6;
  --muted: #8A9EB2;
  --dim: #5E7388;
  --teal: #2DD4BF;
  --teal-soft: rgba(45, 212, 191, 0.11);
  --green: #34D399;
  --green-soft: rgba(52, 211, 153, 0.12);
  --amber: #FBBF24;
  --amber-soft: rgba(251, 191, 36, 0.12);
  --red: #F87171;
  --red-soft: rgba(248, 113, 113, 0.12);
  --mono: "SF Mono", ui-monospace, "JetBrains Mono", Menlo, Consolas, monospace;
  --sans: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, sans-serif;
}
* { box-sizing: border-box; margin: 0; padding: 0; }
html { -webkit-font-smoothing: antialiased; }
body {
  font-family: var(--sans);
  background: radial-gradient(900px 420px at 18% -6%, rgba(24, 68, 90, 0.34) 0%, transparent 70%), var(--bg);
  color: var(--text);
  line-height: 1.55;
  min-height: 100vh;
}
a { color: var(--teal); text-decoration: none; }
a:hover { text-decoration: underline; }
.mono { font-family: var(--mono); font-variant-numeric: tabular-nums; }
.wrap { max-width: 1020px; margin: 0 auto; padding: 0 22px; }

header {
  border-bottom: 1px solid var(--line-soft);
  background: rgba(8, 17, 25, 0.88);
  backdrop-filter: blur(10px);
  position: sticky;
  top: 0;
  z-index: 30;
}
.topbar {
  min-height: 60px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 10px 0;
  flex-wrap: wrap;
}
.brand {
  display: inline-flex;
  align-items: center;
  gap: 9px;
  font-weight: 750;
  font-size: 17px;
  letter-spacing: -0.25px;
  color: var(--text);
}
.brand:hover { text-decoration: none; }
.brand-mark {
  width: 30px;
  height: 30px;
  border-radius: 7px;
  background: var(--teal-soft);
  border: 1px solid rgba(45, 212, 191, 0.32);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--teal);
}
.nav-links {
  display: flex;
  align-items: center;
  gap: 18px;
  font-size: 13.5px;
  flex-wrap: wrap;
}
.nav-links a { color: var(--muted); font-weight: 550; }
.nav-links a:hover, .nav-links a.active { color: var(--text); text-decoration: none; }
.nav-links a.active {
  color: var(--teal);
}
.nav-store {
  padding: 5px 11px;
  border-radius: 6px;
  border: 1px solid var(--line);
  background: var(--bg-elev);
  color: var(--text) !important;
  font-size: 12.5px;
}
.nav-store:hover { border-color: var(--teal); }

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
.spot-head-main { max-width: 700px; }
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
  font-family: var(--mono);
  font-size: 11.5px;
  font-weight: 650;
  letter-spacing: 0.3px;
  text-transform: uppercase;
  padding: 3px 9px;
  border-radius: 5px;
  border: 1px solid rgba(52, 211, 153, 0.32);
  color: var(--green);
  background: var(--green-soft);
}
.pill-amber {
  color: var(--amber);
  background: var(--amber-soft);
  border-color: rgba(251, 191, 36, 0.32);
}
.pill-red {
  color: var(--red);
  background: var(--red-soft);
  border-color: rgba(248, 113, 113, 0.32);
}
.pill-teal {
  color: var(--teal);
  background: var(--teal-soft);
  border-color: rgba(45, 212, 191, 0.32);
}
.meta-loc {
  font-family: var(--mono);
  font-size: 12px;
  color: var(--muted);
}
h1 {
  font-size: clamp(25px, 4vw, 35px);
  font-weight: 780;
  letter-spacing: -0.65px;
  line-height: 1.15;
  margin-bottom: 8px;
  color: var(--text);
}
.lede {
  color: var(--muted);
  font-size: 15px;
  max-width: 680px;
}
.stamp {
  font-family: var(--mono);
  font-size: 11.5px;
  color: var(--dim);
  text-align: right;
}

.inst-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin: 20px 0 16px;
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
  border-radius: 10px;
  padding: 15px 16px;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.025);
}
.inst-k {
  font-size: 11px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.6px;
  color: var(--muted);
  margin-bottom: 6px;
}
.inst-v {
  font-family: var(--mono);
  font-variant-numeric: tabular-nums;
  font-size: 19px;
  font-weight: 720;
  color: var(--text);
  line-height: 1.25;
}
.inst-v.text-val {
  font-family: var(--sans);
  font-size: 16px;
  font-weight: 680;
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
  border-radius: 11px;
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
  font-size: 16.5px;
  font-weight: 700;
  letter-spacing: -0.2px;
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
  border-radius: 8px;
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

.table-wrap {
  width: 100%;
  overflow-x: auto;
}
table.outlook {
  width: 100%;
  border-collapse: collapse;
  font-size: 13.5px;
  min-width: 560px;
}
table.outlook th {
  text-align: left;
  font-size: 11px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.55px;
  color: var(--muted);
  padding: 9px 10px;
  border-bottom: 1px solid var(--line);
}
table.outlook td {
  padding: 11px 10px;
  border-bottom: 1px solid var(--line-soft);
  vertical-align: middle;
}
table.outlook tr:last-child td { border-bottom: none; }
table.outlook tr:hover td { background: rgba(255, 255, 255, 0.015); }
.td-day { font-weight: 650; color: var(--text); white-space: nowrap; }
.td-mono { font-family: var(--mono); font-variant-numeric: tabular-nums; font-size: 13px; }

.two-col {
  display: grid;
  grid-template-columns: 1.15fr 0.85fr;
  gap: 16px;
  margin: 16px 0;
}
@media (max-width: 780px) {
  .two-col { grid-template-columns: 1fr; }
}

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
.kv-v { color: var(--text); text-align: right; font-weight: 550; }

.access-item {
  padding: 10px 0;
  border-bottom: 1px solid var(--line-soft);
}
.access-item:last-child { border-bottom: none; }
.access-name { font-weight: 650; font-size: 14px; color: var(--text); }
.access-meta { font-family: var(--mono); font-size: 11.5px; color: var(--teal); margin: 2px 0 4px; }
.access-dir { font-size: 13px; color: var(--muted); }

.app-strip {
  background: linear-gradient(180deg, #102131 0%, #0C1824 100%);
  border: 1px solid #233E56;
  border-radius: 11px;
  padding: 20px 22px;
  margin: 20px 0;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 18px;
  flex-wrap: wrap;
}
.app-strip-copy { max-width: 590px; }
.app-strip h2 { font-size: 17px; font-weight: 720; margin-bottom: 5px; }
.app-strip p { font-size: 13.5px; color: var(--muted); }
.btn-row { display: flex; gap: 10px; flex-wrap: wrap; }
.btn {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 10px 16px;
  border-radius: 8px;
  font-size: 13.5px;
  font-weight: 680;
  transition: border-color 0.15s, background 0.15s;
}
.btn:hover { text-decoration: none; }
.btn-primary {
  background: var(--teal);
  color: #062229;
}
.btn-primary:hover { filter: brightness(1.06); }
.btn-ghost {
  background: var(--bg-elev);
  color: var(--text);
  border: 1px solid var(--line);
}
.btn-ghost:hover { border-color: var(--teal); }

.qa-item {
  padding: 13px 0;
  border-top: 1px solid var(--line-soft);
}
.qa-item:first-of-type { border-top: none; padding-top: 2px; }
.qa-item h3 { font-size: 15px; font-weight: 660; margin-bottom: 5px; color: var(--text); }
.qa-item p { font-size: 13.8px; color: var(--muted); line-height: 1.55; }

.nearby-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
  margin-top: 12px;
}
@media (max-width: 780px) {
  .nearby-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 480px) {
  .nearby-grid { grid-template-columns: 1fr; }
}
.near-card {
  display: block;
  background: var(--panel);
  border: 1px solid var(--line-soft);
  border-radius: 8px;
  padding: 12px 14px;
  color: var(--text);
  transition: border-color 0.14s;
}
.near-card:hover { border-color: var(--teal); text-decoration: none; }
.near-top {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 8px;
  margin-bottom: 4px;
}
.near-name { font-size: 14px; font-weight: 660; color: var(--text); }
.near-dist { font-family: var(--mono); font-size: 11.5px; color: var(--dim); white-space: nowrap; }
.near-sub { font-family: var(--mono); font-size: 12px; color: var(--muted); }

.hub-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(295px, 1fr));
  gap: 12px;
  margin: 18px 0 34px;
}
.hub-card {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 10px;
  padding: 16px 18px;
  color: var(--text);
  transition: border-color 0.15s, transform 0.12s;
}
.hub-card:hover { border-color: var(--teal); text-decoration: none; transform: translateY(-1px); }
.hub-card-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 10px;
  margin-bottom: 8px;
}
.hub-card h3 { font-size: 16px; font-weight: 700; line-height: 1.25; }
.hub-region { font-size: 12.5px; color: var(--muted); margin-top: 2px; }
.hub-metrics {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  padding-top: 10px;
  margin-top: 10px;
  border-top: 1px solid var(--line-soft);
  font-family: var(--mono);
  font-size: 12px;
  color: var(--muted);
}
.hub-metrics strong { color: var(--text); font-weight: 650; }

footer {
  border-top: 1px solid var(--line-soft);
  margin-top: 48px;
  padding: 26px 0 42px;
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
  border-radius: 10px;
  overflow: hidden;
  border: 1px solid var(--line);
  margin: 18px 0 6px;
  height: 248px;
  background: #070F17;
}
@media (max-width: 600px) { .field-photo { height: 190px; } }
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
  padding: 22px 14px 10px;
  background: linear-gradient(180deg, rgba(8, 17, 25, 0) 0%, rgba(8, 17, 25, 0.86) 100%);
  font-family: var(--mono);
  font-size: 11.5px;
  color: #D6E2EE;
  display: flex;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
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


def pill_class(badge_or_tier):
    b = str(badge_or_tier or "").upper()
    if any(k in b for k in ["BLOWN", "ROUGH", "CLOSED", "AVOID", "POOR", "SKIP", "MUDDY"]):
        return "pill pill-red"
    if any(k in b for k in ["FAIR", "CHOP", "EXPOSED", "WIND", "HIGH", "RISING", "LOW", "SLOW", "WAIT"]):
        return "pill pill-amber"
    return "pill"


def haversine_miles(lat1, lon1, lat2, lon2):
    if None in (lat1, lon1, lat2, lon2):
        return 999.0
    r = 3958.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def fetch_fishery(fishery):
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
    for idx_m, tag_color in ((hi_idx, "#2DD4BF"), (lo_idx, "#8A9EB2")):
        mx, my = pts[idx_m]
        mv = heights[idx_m]
        dy = -9 if idx_m == hi_idx else 15
        markers.append(
            f'<circle cx="{mx}" cy="{my}" r="3.5" fill="{tag_color}" stroke="#081119" stroke-width="1.5"/>'
            f'<text x="{mx}" y="{max(13, min(pad_t + ph - 3, my + dy))}" text-anchor="middle" fill="{tag_color}" '
            f'font-family="monospace" font-size="10.5" font-weight="600">{mv:+.1f}ft</text>'
        )

    grad_id = f"tideGrad-{mode}"
    return f"""
    <div class="chart-box">
      <svg class="chart-svg" viewBox="0 0 {w} {h}" role="img" aria-label="Hourly NOAA tide height curve">
        <defs>
          <linearGradient id="{grad_id}" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#2DD4BF" stop-opacity="0.28"/>
            <stop offset="100%" stop-color="#2DD4BF" stop-opacity="0.02"/>
          </linearGradient>
        </defs>
        {''.join(grids)}
        <polygon points="{area}" fill="url(#{grad_id})"/>
        <polyline points="{poly}" fill="none" stroke="#2DD4BF" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"/>
        {''.join(markers)}
        {''.join(xlabels)}
      </svg>
    </div>
    """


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
        {f'<polyline points="{obs_poly}" fill="none" stroke="#2DD4BF" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>' if obs_poly else ''}
        {f'<polyline points="{fcst_poly}" fill="none" stroke="#FBBF24" stroke-width="2.1" stroke-dasharray="5,4" stroke-linecap="round" stroke-linejoin="round"/>' if fcst_poly else ''}
        {now_marker}
        {''.join(xlabels)}
      </svg>
    </div>
    <div class="chart-legend">
      <span><i class="legend-dot" style="background:#2DD4BF;"></i>48h USGS Observed (CFS)</span>
      {('<span><i class="legend-dot" style="background:#FBBF24;"></i>NOAA NWPS Forecast</span>') if fcst_poly else ''}
      {('<span><i class="legend-dot" style="background:#34D399;"></i>Prime Fishable Band (' + esc(f"{int(min_cfs):,}–{int(max_cfs):,} CFS") + ')</span>') if (min_cfs and max_cfs) else ''}
    </div>
    """


def render_layout(title, desc, canonical, active_nav, body_html, json_ld=None):
    ld_tag = ""
    if json_ld:
        ld_tag = f'<script type="application/ld+json">\n{json.dumps(json_ld, indent=2)}\n</script>'
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <link rel="icon" href="{FAVICON_DATA_URI}" />
  <title>{esc(title)}</title>
  <meta name="description" content="{esc(desc)}" />
  <link rel="canonical" href="{esc(canonical)}" />
  <meta property="og:title" content="{esc(title)}" />
  <meta property="og:description" content="{esc(desc)}" />
  <meta property="og:url" content="{esc(canonical)}" />
  <meta property="og:type" content="website" />
  <meta property="og:image" content="{BASE_URL}/assets/don-armeni-5am-launch.jpg" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:image" content="{BASE_URL}/assets/don-armeni-5am-launch.jpg" />
  {ld_tag}
  <style>{CSS}</style>
</head>
<body>
  <header>
    <div class="wrap topbar">
      <a class="brand" href="/"><span class="brand-mark">{BRAND_SVG}</span>CoastHook</a>
      <nav class="nav-links" aria-label="Primary">
        <a href="/ramps/" class="{'active' if active_nav=='ramps' else ''}">Boat Ramps</a>
        <a href="/rivers/" class="{'active' if active_nav=='rivers' else ''}">WA Rivers</a>
        <a href="/piers/" class="{'active' if active_nav=='piers' else ''}">Squid Piers</a>
        <a class="nav-store" href="{IOS_URL}" target="_blank" rel="noopener">iOS App</a>
        <a class="nav-store" href="{ANDROID_URL}" target="_blank" rel="noopener">Android</a>
      </nav>
    </div>
  </header>
  <main class="wrap">
    {body_html}
  </main>
  <footer>
    <div class="wrap foot-row">
      <div>&copy; 2026 CoastHook &middot; Built in Washington by <a href="https://rxllogic.com" target="_blank" rel="noopener">RXL Logic</a>. Independent of WDFW, NOAA, and USGS.</div>
      <div class="foot-links">
        <a href="/ramps/">Boat Ramps</a>
        <a href="/rivers/">WA Rivers</a>
        <a href="/piers/">Squid Piers</a>
        <a href="/privacy.html">Privacy</a>
        <a href="/terms.html">Terms</a>
      </div>
    </div>
  </footer>
</body>
</html>
"""


def app_callout_block(heading, copy):
    return f"""
    <section class="app-strip">
      <div class="app-strip-copy">
        <h2>{esc(heading)}</h2>
        <p>{esc(copy)}</p>
      </div>
      <div class="btn-row">
        <a class="btn btn-primary" href="{IOS_URL}" target="_blank" rel="noopener">App Store (iOS)</a>
        <a class="btn btn-ghost" href="{ANDROID_URL}" target="_blank" rel="noopener">Google Play</a>
      </div>
    </section>
    """


def live_hydration_script(fishery, spot_id):
    return f"""
    <script>
    (function() {{
      var api = "{API_BASE}/planner/7day?fishery={fishery}";
      fetch(api, {{ mode: "cors" }}).then(function(r) {{
        return r.ok ? r.json() : null;
      }}).then(function(data) {{
        if (!data || !data.days || !data.days[0] || !data.days[0].spots) return;
        var s = data.days[0].spots.find(function(x) {{ return x.id === "{spot_id}"; }});
        if (!s) return;
        var set = function(id, v) {{ var el = document.getElementById(id); if (el && v) el.textContent = v; }};
        set("live-window", (s.bestWindow || "").replace("->", "→"));
        set("live-wind", s.windKtDisplay || s.windDisplay || s.trendLabel);
        set("live-tide", s.peakHighDisplay ? (s.peakHighDisplay.replace("->", "→") + (s.peakTimeDisplay ? " @ " + s.peakTimeDisplay : "")) : (s.currentObservedCfs ? Math.round(s.currentObservedCfs).toLocaleString() + " CFS" : ""));
        set("live-status", s.ratingBadge || s.windowSubLabel);
        var dLbl = (data.days[0].fullLabel || "Today").replace(/\\s*\\(Today\\)/i, "");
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


def build_7day_rows(days, spot_id, fishery):
    rows = []
    for d in days[:7]:
        day_lbl = clean_text(d.get("fullLabel") or f"{d.get('dayShortLabel','')} {d.get('dateMdLabel','')}")
        if d.get("dayOffset") == 0 and "Today" not in day_lbl:
            day_lbl = f"{day_lbl} · Today"
        match = next((x for x in (d.get("spots") or []) if x.get("id") == spot_id), None)
        if not match:
            continue
        win = clean_text(match.get("bestWindow") or "Check app")
        if fishery == "squid":
            tide_col = f"{clean_text(match.get('peakHighDisplay',''))} @ {clean_text(match.get('peakTimeDisplay',''))}".strip(" @")
            wind_col = f"{clean_text(match.get('windDisplay',''))} · {clean_text(match.get('shelterBadge',''))}".strip(" ·")
        elif fishery == "salmon":
            tide_col = clean_text(match.get("peakHighDisplay") or match.get("currentFlowLabel") or "")
            wind_col = f"{clean_text(match.get('windKtDisplay') or match.get('windDisplay') or '')} · {clean_text(match.get('shelterBadge',''))}".strip(" ·")
        else:
            cfs_n = match.get("projectedCfs") or match.get("currentObservedCfs")
            tide_col = f"{int(round(cfs_n)):,} CFS" if cfs_n else "USGS Live"
            wind_col = clean_text(match.get("rainDisplay") or match.get("trendLabel") or "")
        badge = clean_text(match.get("ratingBadge") or match.get("windowSubLabel") or "")
        pcls = pill_class(badge)
        rows.append(
            f"<tr>"
            f'<td class="td-day">{esc(day_lbl)}</td>'
            f'<td class="td-mono">{esc(win)}</td>'
            f'<td class="td-mono">{esc(tide_col)}</td>'
            f"<td>{esc(wind_col)}</td>"
            f'<td><span class="{pcls}">{esc(badge)}</span></td>'
            f"</tr>"
        )
    return "".join(rows)


def build_all():
    now_utc = datetime.now(timezone.utc)
    now_pt = now_utc - timedelta(hours=8)
    lastmod_iso = now_utc.strftime("%Y-%m-%d")
    pt_stamp = now_pt.strftime("%b %d, %I:%M %p PT").replace(" 0", " ")

    urls = [
        f"{BASE_URL}/",
        f"{BASE_URL}/download/",
        f"{BASE_URL}/privacy.html",
        f"{BASE_URL}/terms.html",
    ]

    configs = [
        (
            "salmon",
            "ramps",
            "Puget Sound & Strait Boat Ramps",
            "Morning launch wind (kt), wind-against-current chop checks, launch-to-haul ramp tide heights, and slack-water salmon windows across 32 Washington launches from Neah Bay to Olympia.",
        ),
        (
            "rivers",
            "rivers",
            "Washington Steelhead & Salmon Rivers",
            "15-minute USGS river discharge (CFS), 48-hour recession curves, NOAA rain-flow projections, and WDFW access points on 10 Washington rivers.",
        ),
        (
            "squid",
            "piers",
            "Puget Sound Squid Piers",
            "Night tide high-slack windows, shoreline bluff wind shelter, and pier lighting across 16 public Puget Sound squid docks.",
        ),
    ]

    counts = {}
    top_pulse = {}
    all_spots = {}

    for fishery, folder, hub_title, hub_desc in configs:
        data = fetch_fishery(fishery)
        days = data.get("days") or []
        day0 = days[0]
        day_label = clean_text(day0.get("fullLabel") or "Today")
        spots = day0["spots"]
        counts[folder] = len(spots)
        all_spots[folder] = spots
        if spots:
            top_pulse[folder] = spots[0]

        hub_url = f"{BASE_URL}/{folder}/"
        urls.append(hub_url)

        # Build Hub Index Page
        cards_html = []
        for s in spots:
            sid = s["id"]
            name = clean_text(s["name"])
            region = f"{s.get('regionLabel', '')} · {s.get('subRegion', '')}".strip(" ·")
            badge = clean_text(s.get("ratingBadge") or s.get("windowSubLabel") or "")
            pcls = pill_class(badge)
            if fishery == "rivers":
                cfs = f"{int(round(s.get('currentObservedCfs') or 0)):,} CFS" if s.get("currentObservedCfs") else "USGS Live"
                left_m = f"<strong>{esc(cfs)}</strong>"
                right_m = esc(f"Prime {s.get('fishableBandLabel', '')}")
            elif fishery == "salmon":
                left_m = f"<strong>{esc(clean_text(s.get('bestWindow', '')))}</strong>"
                right_m = esc(f"{clean_text(s.get('windKtDisplay') or s.get('windDisplay', ''))} · {clean_text(s.get('shelterBadge', ''))}".strip(" ·"))
            else:
                left_m = f"<strong>{esc(clean_text(s.get('bestWindow', '')))}</strong>"
                right_m = esc(f"{clean_text(s.get('windDisplay', ''))} · {clean_text(s.get('shelterBadge', ''))}".strip(" ·"))

            cards_html.append(f"""
            <a class="hub-card" href="/{folder}/{esc(sid)}/">
              <div>
                <div class="hub-card-top">
                  <h3>{esc(name)}</h3>
                  <span class="{pcls}">{esc(badge)}</span>
                </div>
                <div class="hub-region">{esc(region)}</div>
              </div>
              <div class="hub-metrics">
                <span>{left_m}</span>
                <span>{right_m}</span>
              </div>
            </a>
            """)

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
        <section class="hub-grid">
          {''.join(cards_html)}
        </section>

        {app_callout_block(
            "Take these forecasts onto the water",
            "Check hourly wind-vs-current chop, run a 30-second GPS drift check for trolling speed, or set river CFS drop alerts on iOS and Android. Free to browse without an account."
        )}
        """
        write_page(
            f"{folder}/index.html",
            render_layout(f"{hub_title}: Live Tides, Wind & Flows | CoastHook", hub_desc, hub_url, folder, hub_body),
        )

        # Build Individual Spot Pages
        for s in spots:
            sid = s["id"]
            name = clean_text(s["name"])
            region = clean_text(s.get("regionLabel") or "Puget Sound")
            sub = clean_text(s.get("subRegion") or "Washington")
            lat, lon = s.get("latitude"), s.get("longitude")
            spot_url = f"{BASE_URL}/{folder}/{sid}/"
            urls.append(spot_url)

            # True geographic distance sorting for Nearby spots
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

            maps_url = f"https://www.google.com/maps/search/?api=1&query={lat},{lon}" if (lat and lon) else ""
            coord_str = f"{abs(lat):.4f}°N, {abs(lon):.4f}°W" if (lat and lon) else "Washington"
            seven_day_rows = build_7day_rows(days, sid, fishery)

            if fishery == "squid":
                page_title = f"{name} Squid Tide, Wind Shelter & Tonight's Window | CoastHook"
                page_desc = (
                    f"Tonight's squid jigging window ({clean_text(s.get('bestWindow',''))}), bluff wind shelter "
                    f"({clean_text(s.get('windDisplay',''))}), and 7-day NOAA night tide chart at {name} in {sub}, WA."
                )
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
                page_title = f"{name} Launch Wind, Tide & Slack Forecast ({region}) | CoastHook"
                page_desc = (
                    f"Marine wind ({clean_text(s.get('windKtDisplay'))}), ramp chop rating ({clean_text(s.get('ratingBadge'))}), "
                    f"and NOAA slack-water salmon window ({clean_text(s.get('bestWindow'))}) for {name} in {sub}, WA."
                )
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
                page_title = f"{name} Flow (CFS), Hydrograph & Steelhead Level ({sub}) | CoastHook"
                page_desc = (
                    f"Live 15-min USGS river flow ({cfs_val}), 48h hydrograph, NOAA rain-flow forecast, "
                    f"and WDFW public access points on the {name} near {sub}, WA."
                )
                lede = (
                    f"Live USGS discharge and river stage near {sub} ({clean_text(s.get('accessSubLabel'))}), "
                    f"benchmarked against the {clean_text(s.get('fishableBandLabel'))} steelhead and salmon flow band."
                )
                stat1 = ("Live USGS Discharge", cfs_val, f"Stage {s.get('gageHeightFt','—')} ft{chg_str}", False)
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
                    <li><span class="kv-k">Current Stage</span><span class="kv-v mono">{esc(str(s.get('gageHeightFt') or '—'))} ft ({esc(cfs_val)})</span></li>
                    <li><span class="kv-k">Green Water Band</span><span class="kv-v mono">{esc(clean_text(s.get('fishableBandLabel')))}</span></li>
                    <li><span class="kv-k">High / Muddy Threshold</span><span class="kv-v mono">{esc(f"{int(s.get('blownOutCfs') or 0):,} CFS") if s.get('blownOutCfs') else 'Varies by tributary'}</span></li>
                    <li><span class="kv-k">WDFW River Code</span><span class="kv-v mono">{esc(str(s.get('wdfwAreaOrRiverCode') or '—'))}</span></li>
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
                        f"Latest 15-minute USGS reading is {cfs_val} at {s.get('gageHeightFt','—')} ft ({clean_text(s.get('trendLabel'))}, {clean_text(s.get('windowSubLabel'))}). {clean_text(s.get('windowDetailLabel'))}.",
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

            # Structured Data: Place + FAQPage
            json_ld = {
                "@context": "https://schema.org",
                "@graph": [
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
            badge_cls = pill_class(badge_txt)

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
                          <th>Best Window</th>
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

            {chart_section}

            {seven_day_section}

            <section class="two-col">
              {field_notes_html}
            </section>

            {app_callout_block(app_h, app_p)}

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
            {live_hydration_script(fishery, sid)}
            """

            write_page(
                f"{folder}/{sid}/index.html",
                render_layout(page_title, page_desc, spot_url, folder, spot_body, json_ld=json_ld),
            )

    # Update live pulse block inside docs/index.html if markers exist
    home_path = os.path.join(DOCS_DIR, "index.html")
    if os.path.exists(home_path) and len(top_pulse) == 3:
        home_txt = open(home_path, encoding="utf-8").read()
        if "<!-- LIVE_PULSE_START -->" in home_txt and "<!-- LIVE_PULSE_END -->" in home_txt:
            ramps_list = all_spots.get("ramps") or [top_pulse["ramps"]]
            # Pick top Inner Puget Sound launch (MA 8-13) AND top Strait/San Juan launch (MA 4-7)
            sound_areas = {"8-1", "8-2", "9", "10", "11", "12", "13"}
            strait_areas = {"4", "5", "6", "7"}
            p_ramp_sound = next((r for r in ramps_list if str(r.get("wdfwAreaOrRiverCode")) in sound_areas), ramps_list[0])
            p_ramp_strait = next((r for r in ramps_list if str(r.get("wdfwAreaOrRiverCode")) in strait_areas and r["id"] != p_ramp_sound["id"]), ramps_list[min(1, len(ramps_list)-1)])
            p_riv = top_pulse["rivers"]
            p_pier = top_pulse["piers"]
            riv_cfs = f"{int(round(p_riv.get('currentObservedCfs') or 0)):,} CFS" if p_riv.get("currentObservedCfs") else "Live"
            pulse_block = f"""<!-- LIVE_PULSE_START -->
          <div class="pulse-head">
            <span class="pulse-dot"></span>
            <span class="mono">LIVE LAUNCH &amp; WATER SNAPSHOT &middot; {esc(pt_stamp.upper())}</span>
          </div>
          <a class="pulse-row" href="/ramps/{esc(p_ramp_sound['id'])}/">
            <div>
              <div class="pulse-cat">Puget Sound Boat Launch &middot; {esc(clean_text(p_ramp_sound.get('regionLabel')))}</div>
              <div class="pulse-title">{esc(clean_text(p_ramp_sound['name']))}</div>
              <div class="pulse-sub mono">{esc(clean_text(p_ramp_sound.get('bestWindow')))} &middot; {esc(clean_text(p_ramp_sound.get('windKtDisplay') or p_ramp_sound.get('windDisplay')))} &middot; {esc(clean_text(p_ramp_sound.get('shelterBadge')))}</div>
            </div>
            <span class="{pill_class(p_ramp_sound.get('ratingBadge'))}">{esc(clean_text(p_ramp_sound.get('ratingBadge')))}</span>
          </a>
          <a class="pulse-row" href="/ramps/{esc(p_ramp_strait['id'])}/">
            <div>
              <div class="pulse-cat">Strait &amp; San Juans Launch &middot; {esc(clean_text(p_ramp_strait.get('regionLabel')))}</div>
              <div class="pulse-title">{esc(clean_text(p_ramp_strait['name']))}</div>
              <div class="pulse-sub mono">{esc(clean_text(p_ramp_strait.get('bestWindow')))} &middot; {esc(clean_text(p_ramp_strait.get('windKtDisplay') or p_ramp_strait.get('windDisplay')))} &middot; {esc(clean_text(p_ramp_strait.get('shelterBadge')))}</div>
            </div>
            <span class="{pill_class(p_ramp_strait.get('ratingBadge'))}">{esc(clean_text(p_ramp_strait.get('ratingBadge')))}</span>
          </a>
          <a class="pulse-row" href="/rivers/{esc(p_riv['id'])}/">
            <div>
              <div class="pulse-cat">Steelhead &amp; Salmon River &middot; {esc(clean_text(p_riv.get('subRegion')))}</div>
              <div class="pulse-title">{esc(clean_text(p_riv['name']))}</div>
              <div class="pulse-sub mono">{esc(riv_cfs)} &middot; Prime {esc(clean_text(p_riv.get('fishableBandLabel')))}</div>
            </div>
            <span class="{pill_class(p_riv.get('windowSubLabel'))}">{esc(clean_text(p_riv.get('windowSubLabel') or p_riv.get('ratingBadge')))}</span>
          </a>
          <a class="pulse-row" href="/piers/{esc(p_pier['id'])}/">
            <div>
              <div class="pulse-cat">Tonight Shore &amp; Squid Pier &middot; {esc(clean_text(p_pier.get('regionLabel')))}</div>
              <div class="pulse-title">{esc(clean_text(p_pier['name']))}</div>
              <div class="pulse-sub mono">{esc(clean_text(p_pier.get('bestWindow')))} &middot; {esc(clean_text(p_pier.get('windDisplay')))}</div>
            </div>
            <span class="{pill_class(p_pier.get('ratingBadge'))}">{esc(clean_text(p_pier.get('ratingBadge')))}</span>
          </a>
          <!-- LIVE_PULSE_END -->"""
            home_txt = re.sub(
                r"<!-- LIVE_PULSE_START -->.*?<!-- LIVE_PULSE_END -->",
                pulse_block,
                home_txt,
                flags=re.S,
            )
            with open(home_path, "w", encoding="utf-8") as f:
                f.write(home_txt)
            if os.path.isdir(LIVE_SITE_DIR) and os.path.abspath(DOCS_DIR) != os.path.abspath(LIVE_SITE_DIR):
                with open(os.path.join(LIVE_SITE_DIR, "index.html"), "w", encoding="utf-8") as f:
                    f.write(home_txt)

    # Write sitemap.xml
    sm_entries = "\n".join(
        f"  <url><loc>{esc(u)}</loc><lastmod>{lastmod_iso}</lastmod><changefreq>daily</changefreq></url>"
        for u in urls
    )
    write_page(
        "sitemap.xml",
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{sm_entries}\n</urlset>\n',
    )
    write_page("robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {BASE_URL}/sitemap.xml\n")

    print(
        f"GENERATED_PSEO_OK: piers={counts['piers']}, ramps={counts['ramps']}, "
        f"rivers={counts['rivers']}, total_pages={sum(counts.values()) + 3}, sitemap_urls={len(urls)}"
    )


if __name__ == "__main__":
    build_all()
