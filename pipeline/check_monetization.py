#!/usr/bin/env python3
"""Post-build checker for site/: exits 1 when the built HTML breaks a monetization or compliance rule.

Run after build_site.py (build_site.py also calls it at the end). Stdlib only.
"""
import os, re, sys
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import monetization

ROOT = monetization.ROOT
SITE = os.path.join(ROOT, "site")
SITE_URL = "https://actions247.fr"

FORBIDDEN_AFFILIATE = ["data-affiliate", 'rel="sponsored"', "ad-badge", "ad-box", "pxf.io", "utm_"]
FORBIDDEN_AFFILIATE_RE = re.compile(r"[?&;]ref=")
DEMO_STRINGS = ["Prototype", "Démo : l'inscription", "Démo : l&#x27;inscription"]
FORBIDDEN_WORDS = ["sans frais", "garanti", "approuvé par l'amf", "approuvé par l&#x27;amf", "meilleur", "gagnez", "rendement",
                   "levier", "leverage", "margin", "futures", "guaranteed", "no fees", "fee-free"]
US_MARK = ("non destiné aux personnes américaines", "not for us persons")
HREF_RE = re.compile(r'href="([^"]+)"')

def read(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()

def site_files():
    for d, _, files in os.walk(SITE):
        for n in files:
            yield os.path.join(d, n)

def url_of(rel):
    rel = rel.replace(os.sep, "/")
    lang_prefix = "/en/" if rel.startswith("en/") else "/"
    rel = rel[3:] if rel.startswith("en/") else rel
    return SITE_URL + lang_prefix + ("" if rel == "index.html" else rel)

def main():
    errors = []
    active = monetization.any_active()
    official = {p: urlparse(monetization.official_url(p)).hostname or "" for p in monetization.PLATFORMS}
    official_hosts = {h.replace("www.", "") for h in official.values() if h}
    pages = {}
    for path in site_files():
        rel = os.path.relpath(path, SITE)
        if not rel.endswith((".html", ".xml", ".js", ".css", ".txt")):
            continue
        txt = read(path)
        if rel.endswith(".html"):
            pages[rel] = txt
        if not active:
            for bad in FORBIDDEN_AFFILIATE:
                if bad in txt:
                    errors.append(f"{rel}: contains '{bad}' while no affiliate is active")
            if FORBIDDEN_AFFILIATE_RE.search(txt):
                errors.append(f"{rel}: contains a 'ref=' parameter while no affiliate is active")
        for t in DEMO_STRINGS:
            if t in txt:
                errors.append(f"{rel}: demo string '{t}'")
    if not active:
        platform_hosts = set(official_hosts) | {"kraken.com", "okx.com", "bitpanda.com"}
        for rel, txt in pages.items():
            for href in HREF_RE.findall(txt):
                u = urlparse(href.replace("&amp;", "&"))
                host = (u.hostname or "").lower().replace("www.", "")
                if host and any(host == h or host.endswith("." + h) for h in platform_hosts):
                    if host not in official_hosts or u.query:
                        errors.append(f"{rel}: link to platform host with unexpected host/query: {href}")
    # banner, canonical, hreflang, robots, sitemap
    sitemap = read(os.path.join(SITE, "sitemap.xml")) if os.path.exists(os.path.join(SITE, "sitemap.xml")) else ""
    in_sitemap = set(re.findall(r"<loc>([^<]+)</loc>", sitemap))
    indexable_urls = set()
    for rel, txt in pages.items():
        banner = re.search(r'<div class="banner">(.*?)</div>', txt, re.S)
        if not banner or not any(m in banner.group(1).lower() for m in US_MARK):
            errors.append(f"{rel}: banner without the 'not for US persons' wording")
        if '<link rel="canonical"' not in txt:
            errors.append(f"{rel}: missing canonical")
        for hl in ("fr", "en", "x-default"):
            if f'hreflang="{hl}"' not in txt:
                errors.append(f"{rel}: missing hreflang {hl}")
        noindex = 'name="robots" content="noindex' in txt
        u = url_of(rel)
        if noindex and u in in_sitemap:
            errors.append(f"{rel}: noindex page listed in sitemap.xml")
        if not noindex:
            indexable_urls.add(u)
            if u not in in_sitemap:
                errors.append(f"{rel}: indexable page missing from sitemap.xml")
    for np in monetization.NEW_PAGES:
        for lg_prefix, base in (("", "/"), ("en/", "/en/")):
            if not os.path.exists(os.path.join(SITE, lg_prefix + np)):
                errors.append(f"{lg_prefix}{np}: new page not built")
            if SITE_URL + base + np not in in_sitemap:
                errors.append(f"{lg_prefix}{np}: new page missing from sitemap.xml")
    for u in in_sitemap - indexable_urls:
        errors.append(f"sitemap.xml lists {u} which is not an indexable built page")
    # forbidden words in the new pages (data tables, <style> blocks and style attributes are skipped)
    for np in monetization.NEW_PAGES:
        for lg_prefix in ("", "en/"):
            txt = pages.get(lg_prefix + np)
            if txt is None:
                continue
            txt = re.sub(r"<(table|style).*?</\1>", "", txt, flags=re.S)
            txt = re.sub(r'\sstyle="[^"]*"', "", txt).lower()
            for w in FORBIDDEN_WORDS:
                if w in txt:
                    errors.append(f"{lg_prefix}{np}: forbidden word '{w}'")
    if errors:
        print("check_monetization: FAILED")
        for x in errors[:50]:
            print("  -", x)
        if len(errors) > 50:
            print(f"  ... and {len(errors) - 50} more")
        sys.exit(1)
    print(f"check_monetization: OK ({len(pages)} html pages, {len(indexable_urls)} indexable, affiliates active={monetization.active_platforms()})")

if __name__ == "__main__":
    main()
