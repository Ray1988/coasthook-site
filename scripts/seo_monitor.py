#!/usr/bin/env python3
"""
CoastHook Automated SEO Monitor (local CI gate + live production crawler + IndexNow ping).
Zero external dependencies (Python 3 stdlib only).

Usage:
  python3 scripts/seo_monitor.py --mode local
  python3 scripts/seo_monitor.py --mode live --ping-indexnow --markdown-out seo-report.md
"""
import argparse
import datetime
import email.utils
import json
import os
import re
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE_URL = "https://coasthook.com"
INDEXNOW_KEY = "coasthook-indexnow-9f4c2a8e7b1d4e6a"
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
LEGAL_URLS = {f"{BASE_URL}/privacy.html", f"{BASE_URL}/terms.html"}


def fetch(url):
    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (compatible; CoastHookSEOMonitor/1.0)"},
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            return url, resp.status, dict(resp.headers), resp.read().decode("utf-8", "ignore")
    except urllib.error.HTTPError as e:
        return url, e.code, {}, str(e)
    except Exception as e:
        return url, 0, {}, str(e)


def url_to_local_path(url):
    rel = url.replace(BASE_URL, "", 1).lstrip("/")
    if not rel:
        return os.path.join(REPO_ROOT, "index.html")
    if rel.endswith("/"):
        return os.path.join(REPO_ROOT, rel, "index.html")
    return os.path.join(REPO_ROOT, rel)


def decode_entities(s):
    return (
        s.replace("&amp;", "&")
        .replace("&#x27;", "'")
        .replace("&#39;", "'")
        .replace("&quot;", '"')
        .replace("&middot;", "·")
    )


def audit_pages(mode="live"):
    if mode == "local":
        sm_path = os.path.join(REPO_ROOT, "sitemap.xml")
        sm_xml = open(sm_path, encoding="utf-8").read()
        locs = re.findall(r"<loc>(.*?)</loc>", sm_xml)
        pages = []
        for u in locs:
            lp = url_to_local_path(u)
            if os.path.exists(lp):
                pages.append((u, 200, {}, open(lp, encoding="utf-8").read()))
            else:
                pages.append((u, 404, {}, ""))
        robots_ok = os.path.exists(os.path.join(REPO_ROOT, "robots.txt"))
        llms_ok = os.path.exists(os.path.join(REPO_ROOT, "llms.txt"))
        last_modified = None
        stale_hours = None
    else:
        _, sm_st, sm_hdrs, sm_xml = fetch(f"{BASE_URL}/sitemap.xml")
        if sm_st != 200:
            raise RuntimeError(f"Failed to fetch sitemap.xml: HTTP {sm_st}")
        locs = re.findall(r"<loc>(.*?)</loc>", sm_xml)
        with ThreadPoolExecutor(max_workers=10) as ex:
            pages = list(ex.map(fetch, locs))
        _, rst, _, _ = fetch(f"{BASE_URL}/robots.txt")
        _, lst, _, _ = fetch(f"{BASE_URL}/llms.txt")
        robots_ok = rst == 200
        llms_ok = lst == 200
        last_modified = sm_hdrs.get("Last-Modified") or sm_hdrs.get("last-modified")
        stale_hours = None
        if last_modified:
            try:
                dt = email.utils.parsedate_to_datetime(last_modified)
                stale_hours = round(
                    (datetime.datetime.now(datetime.timezone.utc) - dt).total_seconds() / 3600,
                    1,
                )
            except Exception:
                pass

    errors = []
    warnings = []

    non_200 = []
    noindex = []
    missing_title = []
    dup_titles = []
    dup_word_titles = []
    long_titles = []
    missing_desc = []
    long_descs = []
    missing_canonical = []
    bad_canonical = []
    missing_h1 = []
    missing_jsonld = []
    invalid_jsonld = []
    missing_smart_banner = []
    missing_analytics = []
    apple_total = apple_ct = apple_pt = 0
    play_total = play_ref = 0
    og_images = set()
    titles_seen = {}
    inbound_counts = {u: 0 for u in locs}

    for url, status, _, html in pages:
        if status != 200:
            non_200.append((url, status))
            continue
        is_legal = url in LEGAL_URLS

        if re.search(r'<meta[^>]+name=["\']robots["\'][^>]+content=["\'][^"\']*noindex', html, re.I):
            noindex.append(url)

        t_m = re.findall(r"<title[^>]*>(.*?)</title>", html, re.S | re.I)
        title = decode_entities(re.sub(r"\s+", " ", t_m[0]).strip()) if t_m else ""
        if not title:
            missing_title.append(url)
        else:
            if len(title) > 60:
                long_titles.append((url, len(title), title))
            if re.search(r"\b(\w+)\s+\1\b", title, re.I):
                dup_word_titles.append((url, title))
            if title in titles_seen:
                dup_titles.append((title, titles_seen[title], url))
            titles_seen[title] = url

        d_m = re.findall(
            r'<meta[^>]+name=["\']description["\'][^>]+content=["\'](.*?)["\']',
            html,
            re.S | re.I,
        )
        desc = decode_entities(d_m[0].strip()) if d_m else ""
        if not desc:
            missing_desc.append(url)
        elif len(desc) > 160:
            long_descs.append((url, len(desc)))

        c_m = re.findall(
            r'<link[^>]+rel=["\']canonical["\'][^>]+href=["\'](.*?)["\']',
            html,
            re.S | re.I,
        )
        canon = c_m[0] if c_m else ""
        if not canon:
            missing_canonical.append(url)
        elif canon != url:
            bad_canonical.append((url, canon))

        if not re.search(r"<h1[^>]*>.*?</h1>", html, re.S | re.I):
            missing_h1.append(url)

        jlds = re.findall(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', html, re.S | re.I)
        for jtxt in jlds:
            try:
                json.loads(jtxt)
            except Exception as exc:
                invalid_jsonld.append((url, str(exc)[:60]))

        if not is_legal:
            if not jlds:
                missing_jsonld.append(url)
            if not re.search(r"apple-itunes-app", html, re.I):
                missing_smart_banner.append(url)
            if not re.search(r"/assets/analytics\.js|gtag|plausible|cloudflareinsights", html, re.I):
                missing_analytics.append(url)

        seen_targets = set()
        for href in re.findall(r'href=["\']([^"\']+)["\']', html):
            clean_h = href.split("#")[0].split("?")[0]
            if clean_h.startswith(BASE_URL):
                clean_h = clean_h[len(BASE_URL):]
            if clean_h.startswith("/"):
                tgt = BASE_URL + clean_h
                if tgt in inbound_counts and tgt != url and tgt not in seen_targets:
                    inbound_counts[tgt] += 1
                    seen_targets.add(tgt)

        for s in re.findall(r'href=["\'](https?://apps\.apple\.com[^"\']+)["\']', html, re.I):
            apple_total += 1
            if "ct=" in s:
                apple_ct += 1
            if "pt=" in s:
                apple_pt += 1
        for s in re.findall(r'href=["\'](https?://play\.google\.com[^"\']+)["\']', html, re.I):
            play_total += 1
            if "referrer=" in s:
                play_ref += 1

        for img in re.findall(
            r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\'](.*?)["\']',
            html,
            re.S | re.I,
        ):
            og_images.add(img)

    og_broken = []
    if mode == "live":
        for img in sorted(og_images):
            _, ist, _, _ = fetch(img)
            if ist != 200:
                og_broken.append((img, ist))

    orphans = [u for u, cnt in inbound_counts.items() if cnt == 0 and u != f"{BASE_URL}/"]

    if not robots_ok:
        errors.append("`robots.txt` is missing or non-200.")
    if not llms_ok:
        warnings.append("`llms.txt` is missing or non-200.")
    if non_200:
        errors.append(f"{len(non_200)} sitemap URL(s) returned non-200: {non_200[:5]}")
    if noindex:
        errors.append(f"{len(noindex)} sitemap URL(s) have `noindex`: {noindex[:5]}")
    if missing_title:
        errors.append(f"{len(missing_title)} page(s) missing `<title>`: {missing_title[:5]}")
    if dup_titles:
        errors.append(f"{len(dup_titles)} duplicate `<title>` tag(s): {dup_titles[:3]}")
    if dup_word_titles:
        errors.append(f"{len(dup_word_titles)} duplicate-word `<title>` bug(s): {dup_word_titles[:3]}")
    if missing_desc:
        errors.append(f"{len(missing_desc)} page(s) missing meta description: {missing_desc[:5]}")
    if missing_canonical or bad_canonical:
        errors.append(f"Canonical issues: missing={len(missing_canonical)}, mismatched={len(bad_canonical)}")
    if missing_h1:
        errors.append(f"{len(missing_h1)} page(s) missing `<h1>`: {missing_h1[:5]}")
    if invalid_jsonld:
        errors.append(f"{len(invalid_jsonld)} page(s) have invalid JSON-LD: {invalid_jsonld[:3]}")
    if og_broken:
        errors.append(f"Broken `og:image` URL(s): {og_broken}")

    if orphans:
        warnings.append(f"{len(orphans)} orphan sitemap page(s) with 0 inbound links: {orphans[:5]}")

    if long_titles:
        warnings.append(f"{len(long_titles)} page(s) have `<title>` > 60 chars (longest: {max(x[1] for x in long_titles)} chars).")
    if long_descs:
        warnings.append(f"{len(long_descs)} page(s) have meta description > 160 chars.")
    if missing_jsonld:
        warnings.append(f"{len(missing_jsonld)} non-legal page(s) missing JSON-LD.")
    if missing_smart_banner:
        warnings.append(f"{len(missing_smart_banner)} non-legal page(s) missing iOS Smart App Banner.")
    if missing_analytics:
        warnings.append(f"{len(missing_analytics)} non-legal page(s) missing analytics script.")
    if apple_total > 0 and apple_pt < apple_total:
        warnings.append(
            f"Apple App Store links missing `pt=` Provider Token ({apple_pt}/{apple_total}). "
            "Set repo variable or secret `COASTHOOK_APPLE_PT` from App Store Connect -> App Analytics -> Campaigns so iOS `ct=` attribution tracks."
        )
    if play_total > 0 and play_ref < play_total:
        warnings.append(f"Google Play links missing `referrer=` UTM ({play_ref}/{play_total}).")
    if stale_hours is not None and stale_hours > 36:
        warnings.append(f"Live `sitemap.xml` `Last-Modified` is {stale_hours}h old (> 36h threshold).")

    return {
        "mode": mode,
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "sitemap_urls": len(locs),
        "urls": locs,
        "robots_ok": robots_ok,
        "llms_ok": llms_ok,
        "last_modified": last_modified,
        "stale_hours": stale_hours,
        "long_titles": long_titles[:5],
        "long_titles_count": len(long_titles),
        "long_descs_count": len(long_descs),
        "apple_links": {"total": apple_total, "with_ct": apple_ct, "with_pt": apple_pt},
        "play_links": {"total": play_total, "with_referrer": play_ref},
        "errors": errors,
        "warnings": warnings,
    }


def ping_indexnow(urls):
    payload = json.dumps(
        {
            "host": "coasthook.com",
            "key": INDEXNOW_KEY,
            "keyLocation": f"{BASE_URL}/{INDEXNOW_KEY}.txt",
            "urlList": urls,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        "https://api.indexnow.org/indexnow",
        data=payload,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.status, "submitted"
    except urllib.error.HTTPError as e:
        return e.code, str(e)
    except Exception as e:
        return 0, str(e)


def format_markdown(res, indexnow_result=None):
    status_badge = "PASS" if not res["errors"] and not res["warnings"] else ("FAIL" if res["errors"] else "WARN")
    lines = [
        f"## CoastHook Daily SEO Monitor — `{status_badge}` ({res['timestamp_utc']})",
        "",
        "| Check | Status |",
        "| :--- | :--- |",
        f"| Mode | `{res['mode']}` |",
        f"| Sitemap URLs | **{res['sitemap_urls']}** |",
        f"| `robots.txt` / `llms.txt` | `{res['robots_ok']}` / `{res['llms_ok']}` |",
        f"| Titles > 60 chars | **{res['long_titles_count']}** |",
        f"| Meta descriptions > 160 chars | **{res['long_descs_count']}** |",
        f"| Apple Store links (`ct=` / `pt=`) | `{res['apple_links']['with_ct']}/{res['apple_links']['total']}` / `{res['apple_links']['with_pt']}/{res['apple_links']['total']}` |",
        f"| Play Store links (`referrer=`) | `{res['play_links']['with_referrer']}/{res['play_links']['total']}` |",
    ]
    if res["last_modified"]:
        lines.append(f"| Live `Last-Modified` | `{res['last_modified']}` ({res['stale_hours']}h ago) |")
    if indexnow_result:
        lines.append(f"| IndexNow Ping (Bing/DuckDuckGo/AI) | HTTP `{indexnow_result[0]}` ({indexnow_result[1]}) |")

    if res["errors"]:
        lines += ["", "### Blocking Errors"] + [f"- {e}" for e in res["errors"]]
    if res["warnings"]:
        lines += ["", "### Actionable Warnings"] + [f"- {w}" for w in res["warnings"]]
    if not res["errors"] and not res["warnings"]:
        lines += ["", "All automated technical SEO checks passed with zero errors or warnings."]
    return "\n".join(lines) + "\n"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=["local", "live"], default="live")
    p.add_argument("--ping-indexnow", action="store_true")
    p.add_argument("--markdown-out", default="")
    p.add_argument("--fail-on-error", action="store_true")
    args = p.parse_args()

    res = audit_pages(args.mode)
    idx_res = None
    if args.ping_indexnow and args.mode == "live" and not res["errors"]:
        idx_res = ping_indexnow(res["urls"])

    md = format_markdown(res, idx_res)
    print(md)
    if args.markdown_out:
        with open(args.markdown_out, "w", encoding="utf-8") as f:
            f.write(md)

    if args.fail_on_error and res["errors"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
