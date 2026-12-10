#!/usr/bin/env python3
"""Monetization config loader and validator (stdlib only).

Nothing monetary is rendered unless config/monetization.json says so AND the owner approved it.
An affiliate platform is "active" only if all of these hold:
  url is non-empty, owner_approved is true, the scheme is https, the host is (a subdomain of) one of
  allowed_hosts, and both legal_fr and legal_en are non-empty.
A url that is set but not approved stays inactive with a WARNING. An approved but invalid
configuration stops the build (SystemExit 1) so CI never publishes a bad link.
"""
import json, os, sys
from urllib.parse import urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(ROOT, "config", "monetization.json")
PLATFORMS = ("Kraken", "OKX", "Bitpanda")

DISCLOSURE_FR = "Publicité. Actions 24/7 est rémunéré si vous ouvrez un compte ou passez des ordres via les liens marqués « Publicité ». Cela ne change ni les données affichées ni leur ordre."
DISCLOSURE_EN = "Advertisement. Actions 24/7 is paid if you open an account or trade through the links marked “Ad”. This does not change the data shown or its order."
RISK_FR = "Les actions tokenisées sont des instruments financiers complexes et risqués : vous pouvez perdre tout votre capital. Information, pas un conseil en investissement. Non destiné aux personnes américaines (US persons). L'accès dépend de votre pays et d'un test d'adéquation."
RISK_EN = "Tokenized stocks are complex, risky financial instruments: you can lose all your capital. Information, not investment advice. Not for US persons. Access depends on your country and an appropriateness test."

# Pages added by the monetization-ready work (path relative to the site root, same in FR and EN).
NEW_PAGES = ["populaires.html", "kraken.html", "okx.html", "nouveautes.html",
             "guide/acheter-actions-tokenisees.html", "guide/xstocks-vs-ondo.html", "guide/kraken-vs-okx.html",
             "confidentialite.html", "partenaires.html"]

# Only needed when an affiliate is active (inactive builds must not contain these class names at all).
ADS_CSS = (".ad-badge{display:inline-block;font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.06em;"
           "color:var(--mut);border:1px solid var(--line);border-radius:4px;padding:1px 6px;margin:0 8px 0 -2px;vertical-align:middle}"
           ".ad-box{border:1px solid var(--line);border-left:3px solid var(--warn);border-radius:8px;padding:10px 12px;"
           "margin-top:14px;font-size:12px;color:var(--mut)}.ad-box p{margin:6px 0}")

_cache = {}

def load():
    if "cfg" not in _cache:
        try:
            with open(CONFIG_PATH, encoding="utf-8") as f:
                _cache["cfg"] = json.load(f)
        except FileNotFoundError:
            _cache["cfg"] = {"newsletter": {"mode": None}, "affiliates": {}}
    return _cache["cfg"]

def _fail(msg):
    print("ERROR: monetization config: " + msg, file=sys.stderr)
    raise SystemExit(1)

def affiliate(platform):
    return load().get("affiliates", {}).get(platform, {})

def official_url(platform):
    return affiliate(platform).get("official_url") or ""

def legal(platform, lang):
    return affiliate(platform).get("legal_" + lang, "") or ""

def affiliate_state(platform):
    """"inactive" or "active"; SystemExit(1) when owner_approved is true but the config is invalid."""
    a = affiliate(platform)
    url = (a.get("url") or "").strip()
    approved = a.get("owner_approved") is True
    if not url:
        if approved:
            _fail(f"{platform}: owner_approved is true but url is empty")
        return "inactive"
    if not approved:
        print(f"WARNING: monetization: {platform} has a url but owner_approved is not true: affiliate stays inactive")
        return "inactive"
    u = urlparse(url)
    host = (u.hostname or "").lower()
    hosts = [h.lower() for h in a.get("allowed_hosts", [])]
    if u.scheme != "https":
        _fail(f"{platform}: url must use https")
    if not any(host == h or host.endswith("." + h) for h in hosts):
        _fail(f"{platform}: host '{host}' is not in allowed_hosts {hosts}")
    if not a.get("legal_fr", "").strip() or not a.get("legal_en", "").strip():
        _fail(f"{platform}: legal_fr and legal_en must both be non-empty before activation")
    return "active"

def active_platforms():
    if "active" not in _cache:
        _cache["active"] = [p for p in PLATFORMS if affiliate_state(p) == "active"]
    return _cache["active"]

def is_active(platform):
    return platform in active_platforms()

def any_active():
    return bool(active_platforms())

def newsletter():
    return load().get("newsletter", {}) or {}

def newsletter_enabled():
    n = newsletter()
    mode = n.get("mode")
    if mode is None:
        return False
    if mode == "form":
        field = "form_action"
    elif mode == "iframe":
        field = "iframe_src"
    else:
        _fail(f"newsletter.mode must be null, 'form' or 'iframe' (got {mode!r})")
    u = urlparse(n.get(field) or "")
    if u.scheme != "https" or not u.hostname:
        _fail(f"newsletter.{field} must be an https URL when mode is {mode!r}")
    if mode == "form":
        if not (n.get("email_field") or "").strip():
            _fail("newsletter.email_field must be non-empty in form mode")
        if not isinstance(n.get("hidden_fields", {}), dict):
            _fail("newsletter.hidden_fields must be an object")
    if not (n.get("provider_name") or "").strip():
        _fail("newsletter.provider_name must be non-empty when the newsletter is enabled")
    return True

def provider_name():
    return (newsletter().get("provider_name") or "").strip()

def validate_all():
    active = active_platforms()
    nl = newsletter_enabled()
    print(f"monetization: affiliates active={active} newsletter={'on' if nl else 'off'}")

if __name__ == "__main__":
    validate_all()
