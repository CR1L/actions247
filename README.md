# Actions 24/7

Live at https://actions247.fr (GitHub Pages). The workflow in `.github/workflows/update-and-deploy.yml` runs `fetch_data.py`, `check_data.py` and `build_site.py` on a schedule and on every push to `main`, then publishes `site/` to `gh-pages`. All validation must therefore live inside `build_site.py` (it also runs `check_monetization.py` at its end).

**GitHub disables scheduled workflows of a public repo after 60 days without repository activity.** A merged PR or any push to `main` resets the counter; watch it when the repo is quiet.

Tracker of tokenized US stocks for EU residents (FR default, EN toggle).

## Run
```bash
cd /workspace/actions247
python3 pipeline/fetch_data.py       # ~4 min, pulls real data -> data/assets.json (+ data/history/YYYY-MM-DD.json)
python3 pipeline/build_site.py       # static site -> site/ (index, methodologie, actif/<token>.html)
python3 pipeline/build_newsletter.py # French draft -> newsletter/numero-001-brouillon.md (ISSUE=2 for the next one)
cd site && python3 -m http.server 8247 --bind 127.0.0.1   # http://127.0.0.1:8247/
.venv/bin/python pipeline/screenshots.py                 # full-page screenshots -> screenshots/
```
Python stdlib only for the pipeline (no keys). Playwright (in .venv) only for screenshots, using /usr/bin/google-chrome.

## Data sources (all free, keyless)
| Source | Use | Status |
|---|---|---|
| xStocks public API `api.xstocks.fi/api/v2/public/assets` | token list, ISINs, chains, contracts | works (1460 assets; v1 keeps the US-listed ones) |
| Binance public RWA list (type=1 = Ondo) | Ondo Global Markets token list + dividend multiplier | works (Ondo's own API needs a key) |
| DexScreener `tokens/v1` | on-chain token prices, deepest pool, liquidity | works |
| Yahoo Finance chart `v8/finance/chart` | real share price | works (v7 quote endpoint is blocked) |
| Stooq CSV | fallback share price | failed (404), not used |
| Kraken `AssetPairs?aclass_base=tokenized_asset` + `Ticker?asset_class=tokenized_asset` | availability + bid/ask | works |
| OKX `public/instruments` (instCategory 3) + `market/tickers` | availability + bid/ask + listing dates | works |
| Bitpanda `v3/currencies` | real stocks/ETFs by ISIN (Bitpanda has no tokens) | works |

## Rules baked in
- Only fetched numbers are shown; unknowns are "n.d." / "n/a".
- Token price = Kraken/OKX bid/ask mid if available, else deepest DEX pool. Gap > 5 % flagged ⚠ (data artefact likely); DEX pools < $10k flagged.
- Ondo gap uses the dividend multiplier.
- Affiliate links and the newsletter form are driven by `config/monetization.json` (see below). With the committed defaults nothing monetary is rendered.

## SEO (build_site.py)
- FR pages at `/`, EN pages at `/en/` (same paths), each with canonical + hreflang fr/en/x-default, unique title/description, Open Graph + Twitter card (`site/assets/og.png`), JSON-LD (WebSite + Dataset on home, FinancialProduct + BreadcrumbList on token pages).
- `sitemap.xml` (all FR/EN URLs with alternates) and `robots.txt` generated on every build. Site URL constant: `SITE_URL = "https://actions247.fr"`.

## Monetization config (`config/monetization.json`)
Nothing monetary is rendered by default: every affiliate `url` is `""`, `owner_approved` is `false` and `newsletter.mode` is `null`.

- `affiliates.<Kraken|OKX|Bitpanda>`: `url`, `owner_approved`, `official_url`, `allowed_hosts`, `legal_fr`, `legal_en`.
  - A platform is **active** only if `url` is set, `owner_approved` is `true`, the scheme is `https`, the host equals or is a subdomain of an `allowed_hosts` entry, and both legal strings are non-empty.
  - `url` set but `owner_approved: false` -> stays inactive, the build prints a `WARNING`.
  - `owner_approved: true` with any other condition failing -> the build exits 1 (CI refuses to publish).
  - Inactive: buttons point to `official_url` (no `sponsored`, no badge). Active: sponsored link + « Publicité » badge, an `ad-box` (disclosure, `legal_<lang>`, risk text) under the buy card, a second banner line, and the footer wording switches to the paid-links version.
- `newsletter`: `mode` is `null` (home card says "sign-up opens soon", nothing on ticker pages), `"form"` (needs https `form_action`, `email_field`, optional `hidden_fields`, `provider_name`) or `"iframe"` (https `iframe_src`, `provider_name`). The form has a required consent checkbox and works without JavaScript.
- `python3 pipeline/check_monetization.py` checks the built `site/` (no affiliate markup while inactive, US-persons wording in every banner, canonical + hreflang, `noindex` pages absent from the sitemap, new pages present, forbidden words). It runs automatically at the end of `build_site.py`.
- Tokens with no price and no Kraken/OKX listing get `noindex,follow` and are left out of `sitemap.xml` (the pages are still built).
