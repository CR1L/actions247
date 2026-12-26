# Activation checklist (nothing here is live; the committed config stays empty)

This file is documentation only. It changes nothing on the site.
Do not fill `config/monetization.json` until every box below is ticked by Cyril.

## Before any affiliate link goes live
- [ ] Cyril has the affiliate link issued by the platform (Kraken via Impact, or OKX affiliate area). Paste it exactly as issued.
- [ ] Legal check done: a lawyer (or written answer) confirmed that a paid link on this site is allowed for tokenized stocks, which are MiFID instruments, under loi n° 2023-451 and AMF rules, and which mentions are required.
- [ ] The legal strings below were re-checked against the ESMA register (CASPS file) and the AMF white list on the day of activation.
- [ ] Cyril sets `owner_approved` to `true` himself, in a separate pull request that he reviews.

## Template to paste into `config/monetization.json` (replace the placeholders, keep the rest)
```json
"Kraken": {
  "url": "<PASTE_KRAKEN_AFFILIATE_LINK_HERE>",
  "owner_approved": false
}
```
```json
"OKX": {
  "url": "<PASTE_OKX_AFFILIATE_LINK_HERE>",
  "owner_approved": false
}
```
Only `url` and `owner_approved` change. Leave `official_url`, `allowed_hosts`, `legal_fr`, `legal_en` as they are unless the register check says otherwise.
Allowed hosts: Kraken `kraken.com`, `kraken.pxf.io`; OKX `okx.com`. Any other host makes the build fail.

## Newsletter (beehiiv or other provider)
```json
"newsletter": {
  "mode": "iframe",
  "iframe_src": "<PASTE_PROVIDER_EMBED_URL_HERE>",
  "provider_name": "<PROVIDER_NAME>"
}
```
Use `"mode": "form"` with `form_action` instead if the provider gives a plain form endpoint. Check the provider's embed code before choosing.
Before enabling: privacy page reviewed, double opt-in on at the provider.

## Checks after editing, before merging
```bash
python3 pipeline/build_site.py
python3 pipeline/check_monetization.py
```
Expected when a link is active: the build prints `affiliates active=[...]`, the link shows a "Publicité" badge, and the disclosure, legal and risk texts appear under the buy card.
Expected while `owner_approved` is false: a `WARNING` line and no affiliate link.
