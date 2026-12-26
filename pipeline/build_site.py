#!/usr/bin/env python3
"""Builds the static site in site/ from data/assets.json (FR default, EN toggle)."""
import json, os, sys, re, html, collections, datetime as dt
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import monetization

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")
D = json.load(open(os.path.join(ROOT, "data", "assets.json")))
LUX = ZoneInfo("Europe/Luxembourg")

CHAIN = {"BinanceSmartChain": "BNB Chain", "Ethereum": "Ethereum", "Solana": "Solana", "Arbitrum": "Arbitrum",
         "Mantle": "Mantle", "Ink": "Ink", "Tron": "TRON", "TRON": "TRON", "TON": "TON", "XLayer": "X Layer",
         "Optimism": "Optimism", "Monad": "Monad", "Base": "Base"}
e = html.escape

SITE_URL = "https://actions247.fr"
LANG = "fr"          # language currently being built ("fr" -> /, "en" -> /en/)
OG_IMAGE = SITE_URL + "/assets/og.png"
PUBLISHER = {"@type": "Person", "name": "Cyril-Olivier Canet", "email": "cyril@mail.grokbot.com"}

def bi(fr, en, tag="span"):
    # each page is built once per language, so only that language's text is emitted
    return fr if LANG == "fr" else en

def P():
    """root path prefix for internal page links in the current language"""
    return "/" if LANG == "fr" else "/en/"

def url_for(lang, path):
    """absolute https URL of a page; path like '' (home), 'methodologie.html', 'actif/x.html'"""
    return SITE_URL + ("/" if lang == "fr" else "/en/") + path

def jsonld(obj):
    return '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False).replace("</", "<\\/") + '</script>'

def lux_time(iso_or_ts):
    if iso_or_ts is None:
        return None
    t = dt.datetime.fromtimestamp(iso_or_ts, dt.timezone.utc) if isinstance(iso_or_ts, (int, float)) else dt.datetime.fromisoformat(iso_or_ts)
    return t.astimezone(LUX).strftime("%d/%m/%Y %H:%M")

GEN = lux_time(D["generated_at"])

monetization.validate_all()   # exits 1 on an approved-but-invalid affiliate/newsletter config

def aff_link(platform, label_fr, label_en, cls="btn"):
    """Official link when inactive (never the config url); sponsored link + "Publicité" badge when active."""
    label = bi(label_fr, label_en)
    if monetization.is_active(platform):
        url = monetization.affiliate(platform)["url"]
        return (f'<a class="{cls}" href="{e(url)}" target="_blank" rel="sponsored nofollow noopener noreferrer" '
                f'data-affiliate="{platform}">{label}</a><span class="ad-badge">{bi("Publicité", "Ad")}</span>')
    return f'<a class="{cls}" href="{e(monetization.official_url(platform))}" target="_blank" rel="noopener noreferrer">{label}</a>'

def ad_box(platforms):
    """Disclosure + legal mentions + risk text; empty string unless at least one listed platform is active."""
    act = [p for p in platforms if monetization.is_active(p)]
    if not act:
        return ""
    lg = LANG
    legal = "".join(f'<p><strong>{e(p)}</strong> : {e(monetization.legal(p, lg))}</p>' for p in act)
    disc = monetization.DISCLOSURE_FR if lg == "fr" else monetization.DISCLOSURE_EN
    risk = monetization.RISK_FR if lg == "fr" else monetization.RISK_EN
    return f'<div class="ad-box"><p>{e(disc)}</p>{legal}<p>{e(risk)}</p></div>'

def money(v):
    return f"{v:,.2f} $".replace(",", " ").replace(".", ",") if v is not None else '<span class="unk">n.d.</span>'
def money_en(v):
    return f"${v:,.2f}" if v is not None else '<span class="unk">n/a</span>'
def money_l(v):
    return money(v) if LANG == "fr" else money_en(v)
def pct(v):
    if v is None:
        return bi('<span class="unk">n.d.</span>', '<span class="unk">n/a</span>')
    cls = "pos" if v >= 0 else "neg"
    s = f"{v:+.2f}"
    return bi(f'<span class="{cls}">{s.replace(".", ",")} %</span>', f'<span class="{cls}">{s}%</span>')

def indexable(a):
    """pages with no token price and no Kraken/OKX listing are thin: noindex, out of the sitemap"""
    return a["token_price"] is not None or any(p["platform"] in ("Kraken", "OKX") for p in a["platforms"])

def newsletter_block(compact=False):
    """Real sign-up form when configured; otherwise a plain card on the home page and nothing on ticker pages."""
    on = monetization.newsletter_enabled()
    if compact and not on:
        return ""
    nl = monetization.newsletter()
    idattr = "" if compact else ' id="newsletter"'
    inner = f'<h2>{bi("La newsletter du week-end", "The weekend newsletter")}</h2>'
    if not compact:
        inner += f'<p class="small">{bi("Chaque semaine : les nouveaux tokens listés, les plus gros écarts de prix du week-end, les changements de disponibilité en Europe. Gratuit, en français.", "Every week: new listings, the biggest weekend price gaps, EU availability changes. Free.")}</p>'
    consent = bi(f"J'accepte de recevoir la newsletter et j'ai lu la <a href=\"{P()}confidentialite.html\">politique de confidentialité</a>",
                 f'I agree to receive the newsletter and I have read the <a href="{P()}confidentialite.html">privacy policy</a>')
    prov = e(monetization.provider_name())
    if not on:
        inner += f'<p>{bi("L'inscription ouvre bientôt.", "Sign-up opens soon.")}</p>'
    elif nl["mode"] == "form":
        hidden = "".join(f'<input type="hidden" name="{e(k)}" value="{e(str(v))}">' for k, v in (nl.get("hidden_fields") or {}).items())
        inner += (f'<form class="news" method="post" action="{e(nl["form_action"])}" target="_blank">'
                  f'<input type="email" name="{e(nl["email_field"])}" required autocomplete="email" placeholder="{bi("votre@email.fr", "you@example.com")}" aria-label="Email">'
                  f'{hidden}<label class="consent"><input type="checkbox" required> <span>{consent}</span></label>'
                  f'<button type="submit">{bi("Je m'inscris", "Subscribe")}</button></form>'
                  f'<p class="small">{bi("Désinscription en un clic dans chaque e-mail. Fournisseur", "One-click unsubscribe in every email. Provider")} : {prov}.</p>')
    else:
        inner += (f'<p class="small">{consent}</p>'
                  f'<iframe src="{e(nl["iframe_src"])}" loading="lazy" title="Newsletter" width="100%" height="320" style="border:0"></iframe>'
                  f'<p class="small">{bi("Fournisseur", "Provider")} : {prov}.</p>')
    return f'<section class="card"{idattr} style="margin-top:24px">{inner}</section>'

FOOTER_LINKS = [("populaires.html", "Plus recherchées", "Most searched"), ("kraken.html", "Sur Kraken", "On Kraken"),
                ("okx.html", "Sur OKX", "On OKX"), ("nouveautes.html", "Nouveautés OKX", "New on OKX"),
                ("guide/acheter-actions-tokenisees.html", "Guide : acheter", "Guide: how to buy"),
                ("guide/xstocks-vs-ondo.html", "xStocks ou Ondo", "xStocks vs Ondo"),
                ("guide/kraken-vs-okx.html", "Kraken ou OKX", "Kraken vs OKX"),
                ("partenaires.html", "Comment nous gagnons de l'argent", "How we earn money"),
                ("confidentialite.html", "Confidentialité", "Privacy"),
                ("mentions-legales.html", "Mentions légales", "Legal notice")]

def page(title, body, path="", desc="", ld=None, og_type="website", robots=None):
    fr_url, en_url = url_for("fr", path), url_for("en", path)
    canon = fr_url if LANG == "fr" else en_url
    ld_html = "".join(jsonld(x) for x in (ld or []))
    robots_html = f'<meta name="robots" content="{robots}">\n' if robots else ""
    ads_css = f"<style>{monetization.ADS_CSS}</style>\n" if monetization.any_active() else ""
    ad_banner = (f'<br>{bi("Cette page contient des liens d'affiliation (publicité) : voir", "This page contains affiliate links (advertising): see")} '
                 f'<a href="{P()}partenaires.html">{bi("« Comment nous gagnons de l'argent »", "“How we earn money”")}</a>.') if monetization.any_active() else ""
    if monetization.any_active():
        footer_money = bi("Les liens marqués « Publicité » sont des liens d'affiliation : nous sommes rémunérés si vous ouvrez un compte. Cela ne change ni les données ni l'ordre d'affichage.",
                          "Links marked “Ad” are affiliate links: we are paid if you open an account. This does not change the data or the order of display.")
    else:
        footer_money = bi("Aucun lien de ce site n'est rémunéré.", "No link on this site is paid.")
    footer_links = " · ".join(f'<a href="{P()}{pth}">{bi(fr, en)}</a>' for pth, fr, en in FOOTER_LINKS)
    return f"""<!doctype html>
<html lang="{LANG}" data-lang="{LANG}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
{robots_html}<link rel="canonical" href="{canon}">
<link rel="alternate" hreflang="fr" href="{fr_url}">
<link rel="alternate" hreflang="en" href="{en_url}">
<link rel="alternate" hreflang="x-default" href="{fr_url}">
<meta property="og:site_name" content="Actions 24/7">
<meta property="og:type" content="{og_type}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{canon}">
<meta property="og:image" content="{OG_IMAGE}">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta property="og:locale" content="{'fr_FR' if LANG == 'fr' else 'en_US'}">
<meta property="og:locale:alternate" content="{'en_US' if LANG == 'fr' else 'fr_FR'}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{e(title)}">
<meta name="twitter:description" content="{e(desc)}">
<meta name="twitter:image" content="{OG_IMAGE}">
<link rel="stylesheet" href="/assets/style.css">
{ads_css}{ld_html}
</head><body>
<header class="top"><div class="wrap">
<a class="logo" href="{P()}">Actions <b>24/7</b></a>
<nav><a href="{P()}">{bi("Tableau","Table")}</a>
<a href="{P()}methodologie.html">{bi("Méthode et sources","Method &amp; sources")}</a>
<a href="{P()}#newsletter">Newsletter</a>
<span class="lang"><a class="lb{' on' if LANG == 'fr' else ''}" href="{fr_url}" hreflang="fr">FR</a><a class="lb{' on' if LANG == 'en' else ''}" href="{en_url}" hreflang="en">EN</a></span></nav>
</div></header>
<div class="wrap">
<div class="banner">{bi(
 "<strong>Information, pas un conseil en investissement.</strong> Les actions tokenisées ne sont pas des actions : elles ne donnent en général ni propriété directe ni droit de vote. Non destiné aux personnes américaines (US persons). La disponibilité dans l'UE dépend de votre pays et peut changer à tout moment.",
 "<strong>Information, not investment advice.</strong> Tokenized stocks are not shares: they generally give no direct ownership and no voting rights. Not for US persons. EU availability depends on your country and can change at any time.")}{ad_banner}</div>
{body}
</div>
<footer><div class="wrap">
<p>{bi(
 "Actions 24/7 est un site d'information indépendant. Rien ici n'est un conseil en investissement, une recommandation ou une offre. Les produits cités sont complexes et risqués ; vous pouvez perdre tout votre capital. Ils ne sont pas proposés aux résidents des États-Unis ni aux US persons. Les données proviennent de sources publiques gratuites et peuvent être incomplètes, en retard ou fausses : vérifiez toujours auprès de l'émetteur et de la plateforme.",
 "Actions 24/7 is an independent information site. Nothing here is investment advice, a recommendation or an offer. The products listed are complex and risky; you can lose all your capital. They are not offered to US residents or US persons. Data comes from free public sources and may be incomplete, delayed or wrong: always check with the issuer and the platform.")}</p>
<p>{footer_money}</p>
<p>{bi("Données mises à jour le","Data updated")} {GEN} (heure de Luxembourg / Luxembourg time).</p>
<p>{footer_links}</p>
</div></footer>
<script src="/assets/i18n.js"></script>
</body></html>"""

# ------------------------------------------------------------------ slim data for the table
def slim(a):
    return {"id": a["id"], "s": a["symbol"], "u": a["underlying"], "n": a.get("name"), "f": a["issuer_family"],
            "c": [CHAIN.get(c, c) for c in a["chains"]], "tp": a["token_price"],
            "ts": (a["token_price_source"] or {}).get("name"), "sp": a["share_price"],
            "pr": a["premium_pct"], "sg": a.get("suspect_gap"), "ll": a.get("low_liquidity"),
            "p": [p["platform"] for p in a["platforms"]], "it": a.get("instrument_type")}

os.makedirs(os.path.join(SITE, "actif"), exist_ok=True)
with open(os.path.join(SITE, "assets", "data.js"), "w") as f:
    f.write("window.A247=" + json.dumps({"g": GEN, "a": [slim(a) for a in D["assets"]]}, ensure_ascii=False, separators=(",", ":")) + ";")

OWN = {
 "xStocks": (
  "<p>Un xStock est un <strong>certificat de suivi</strong> (titre de créance au porteur) émis par <strong>Backed Assets (JE) Limited</strong>, une société de Jersey. Il suit le prix de l'action et est adossé 1:1 à des actions détenues chez des dépositaires réglementés, sur des comptes séparés.</p>"
  "<ul><li>Vous <strong>ne possédez pas l'action</strong> elle-même.</li><li><strong>Aucun droit de vote</strong>, aucun droit d'information auprès de la société.</li>"
  "<li>Les dividendes et divisions d'actions sont reflétés par un ajustement automatique du nombre de tokens (rebasing).</li>"
  "<li>Risque émetteur et risque de plateforme en plus du risque de l'action.</li>"
  "<li>Offre dans l'EEE sous un prospectus de base approuvé par la FMA du Liechtenstein, via des distributeurs agréés. Pas proposé aux États-Unis, au Canada, au Royaume-Uni ni en Australie (selon Kraken).</li></ul>",
  "<p>An xStock is a <strong>tracker certificate</strong> (bearer debt instrument) issued by <strong>Backed Assets (JE) Limited</strong>, a Jersey company. It tracks the share price and is backed 1:1 by shares held with regulated custodians in segregated accounts.</p>"
  "<ul><li>You <strong>do not own the share</strong> itself.</li><li><strong>No voting rights</strong>, no information rights towards the company.</li>"
  "<li>Dividends and stock splits are reflected by automatically adjusting token balances (rebasing).</li>"
  "<li>Issuer and platform risk on top of the stock's own risk.</li>"
  "<li>Offered in the EEA under a base prospectus approved by Liechtenstein's FMA, through licensed distributors. Not offered in the US, Canada, UK or Australia (per Kraken).</li></ul>",
  [("Documentation xStocks", "https://docs.xstocks.fi/docs/product-legal-overview"), ("Kraken : risques xStocks", "https://www.kraken.com/legal/xstocks")]),
 "Ondo Global Markets": (
  "<p>Un token Ondo (Ondo Global Markets, aujourd'hui « Ondo Stocks ») est un <strong>titre de créance</strong> de droit suisse émis par <strong>Ondo Global Markets (BVI) Limited</strong>, une société des îles Vierges britanniques. Sa valeur suit l'action, dividendes inclus, et il est adossé 1:1 (plus une marge) à des actions détenues via un courtier agréé.</p>"
  "<ul><li>Vous <strong>ne possédez pas l'action</strong> et n'avez <strong>aucun droit de vote</strong>.</li>"
  "<li>Les dividendes sont réinvestis via un <strong>multiplicateur</strong> : un token peut valoir un peu plus d'une action. Nous en tenons compte dans l'écart affiché.</li>"
  "<li>Interdit aux US persons. Dans l'EEE, certains tokens sont ouverts aux particuliers sous un prospectus approuvé au Liechtenstein, d'autres seulement aux investisseurs professionnels.</li></ul>",
  "<p>An Ondo token (Ondo Global Markets, now “Ondo Stocks”) is a Swiss-law <strong>debt security</strong> issued by <strong>Ondo Global Markets (BVI) Limited</strong>, a British Virgin Islands company. Its value tracks the share including dividends, and it is backed 1:1 (plus a buffer) by shares held through a licensed broker-dealer.</p>"
  "<ul><li>You <strong>do not own the share</strong> and have <strong>no voting rights</strong>.</li>"
  "<li>Dividends are reinvested via a <strong>multiplier</strong>: one token can be worth slightly more than one share. The gap shown accounts for it.</li>"
  "<li>Prohibited for US persons. In the EEA some tokens are open to retail investors under a Liechtenstein-approved prospectus, others only to professional investors.</li></ul>",
  [("Ondo : cadre légal", "https://docs.ondo.finance/ondo-stocks/legal-and-regulatory"), ("Ondo : éligibilité", "https://docs.ondo.finance/ondo-stocks/eligibility")]),
}

BY_UND = collections.defaultdict(list)
for _a in D["assets"]:
    BY_UND[_a["underlying"]].append(_a)

def build(lang):
    global LANG
    LANG = lang
    OUT = SITE if lang == "fr" else os.path.join(SITE, "en")
    os.makedirs(os.path.join(OUT, "actif"), exist_ok=True)
    for stale in os.listdir(os.path.join(OUT, "actif")):   # drop pages of tokens that no longer exist
        if stale.endswith(".html"):
            os.remove(os.path.join(OUT, "actif", stale))
    C = D["counts"]
    priced = C["with_premium"]

    # ------------------------------------------------------------------ home
    home = f"""
    <section class="hero">
    <h1>{bi("Toutes les actions américaines tokenisées, au même endroit","Every tokenized US stock, in one place")}</h1>
    <p>{bi("Tesla, Nvidia, l'indice S&amp;P 500… en token, échangeables 24h/24. Pour chaque token : qui l'émet, sur quelle blockchain, son prix face à la vraie action, et où un résident de l'UE peut l'acheter.",
    "Tesla, Nvidia, the S&amp;P 500… as tokens that trade around the clock. For each token: who issues it, which blockchain, its price versus the real share, and where an EU resident can buy it.")}</p>
    </section>
    <div class="stats">
    <div class="stat"><div class="n">{C['assets']}</div><div class="l">{bi("tokens suivis (xStocks + Ondo)","tokens tracked (xStocks + Ondo)")}</div></div>
    <div class="stat"><div class="n">{priced}</div><div class="l">{bi("avec écart de prix calculé","with price gap computed")}</div></div>
    <div class="stat"><div class="n">{C['on_kraken']}</div><div class="l">{bi("listés sur Kraken","listed on Kraken")}</div></div>
    <div class="stat"><div class="n">{C['on_okx']}</div><div class="l">{bi("listés sur OKX","listed on OKX")}</div></div>
    <div class="stat"><div class="n">{GEN}</div><div class="l">{bi("dernière mise à jour (Luxembourg)","last update (Luxembourg)")}</div></div>
    </div>
    <div class="controls">
    <input type="search" id="q" placeholder="Rechercher : TSLA, Nvidia, SPY…" data-ph-en="Search: TSLA, Nvidia, SPY…">
    <select id="fam"><option value="">{'Tous les émetteurs'}</option><option>xStocks</option><option>Ondo Global Markets</option></select>
    <select id="plat"><option value="">Toutes les plateformes</option><option>Kraken</option><option>OKX</option><option>Bitpanda</option></select>
    <label><input type="checkbox" id="onlyp" checked> {bi("Seulement les tokens avec un prix","Only tokens with a price")}</label>
    <span class="small" id="cnt"></span>
    </div>
    <div style="overflow-x:auto">
    <table id="t"><thead><tr>
    <th data-k="u">{bi("Action","Stock")}</th><th data-k="n" class="hide-m">{bi("Société","Company")}</th>
    <th data-k="s">Token</th><th data-k="f">{bi("Émetteur","Issuer")}</th><th data-k="c" class="hide-m">{bi("Blockchains","Chains")}</th>
    <th data-k="tp" class="num">{bi("Prix token","Token price")}</th><th data-k="sp" class="num">{bi("Prix action","Share price")}</th>
    <th data-k="pr" class="num">{bi("Écart","Gap")}</th><th data-k="p">{bi("Où l'acheter (UE)","Where to buy (EU)")}</th>
    </tr></thead><tbody></tbody></table></div>
    <p class="small">{bi(
    "Prix du token : milieu de la fourchette achat/vente du carnet d'ordres Kraken ou OKX si disponible, sinon le pool DEX le plus liquide (DexScreener). Prix de l'action : Yahoo Finance (prix du marché régulier, peut être en retard). Écart = prix du token ÷ (prix de l'action × multiplicateur de dividendes pour Ondo) − 1. ⚠ = écart supérieur à 5 %, presque toujours un artefact (division d'action non encore prise en compte, pool peu liquide, ratio ADR) : à vérifier. « n.d. » = donnée non disponible dans nos sources, jamais estimée.",
    "Token price: Kraken or OKX order-book bid/ask mid when available, otherwise the most liquid DEX pool (DexScreener). Share price: Yahoo Finance (regular market price, may be delayed). Gap = token price ÷ (share price × dividend multiplier for Ondo) − 1. ⚠ = gap above 5 %, almost always a data artefact (stock split not yet reflected, thin pool, ADR ratio): check it. “n/a” = not available in our sources, never estimated.")}</p>

    {newsletter_block()}
    <script src="/assets/data.js"></script><script src="/assets/table.js"></script>
    """
    home_title = bi("Actions tokenisées : acheter Tesla, Nvidia… en token (xStocks, Ondo) depuis l'Europe | Actions 24/7",
                    "Tokenized stocks: buy Tesla, Nvidia… as tokens (xStocks, Ondo) from Europe | Actions 24/7")
    home_desc = bi(f"Les {C['assets']} actions américaines tokenisées (xStocks, Ondo) : prix 24h/24, écart avec la vraie action, émetteur, et où les acheter depuis l'UE (Kraken, OKX). Données actualisées plusieurs fois par jour.",
                   f"All {C['assets']} tokenized US stocks (xStocks, Ondo): 24/7 prices, gap to the real share, issuer, and where to buy them from the EU (Kraken, OKX). Data refreshed several times a day.")
    website_ld = {"@context": "https://schema.org", "@type": "WebSite", "name": "Actions 24/7", "url": url_for(LANG, ""),
                  "inLanguage": LANG, "description": home_desc, "publisher": PUBLISHER}
    dataset_ld = {"@context": "https://schema.org", "@type": "Dataset",
                  "name": bi("Actions américaines tokenisées (xStocks, Ondo) : prix, écarts et disponibilité dans l'UE",
                             "Tokenized US stocks (xStocks, Ondo): prices, gaps and EU availability"),
                  "description": home_desc, "url": url_for(LANG, ""), "inLanguage": LANG,
                  "creator": PUBLISHER, "dateModified": D["generated_at"], "isAccessibleForFree": True,
                  "keywords": ["actions tokenisées", "tokenized stocks", "xStocks", "Ondo Global Markets", "Kraken", "OKX"],
                  "variableMeasured": ["token price (USD)", "share price (USD)", "premium/discount (%)", "EU platform availability"],
                  "isBasedOn": ["https://xstocks.fi", "https://ondo.finance", "https://www.kraken.com", "https://www.okx.com", "https://finance.yahoo.com", "https://dexscreener.com"],
                  "distribution": [{"@type": "DataDownload", "encodingFormat": "application/javascript", "contentUrl": SITE_URL + "/assets/data.js"}]}
    open(os.path.join(OUT, "index.html"), "w").write(page(home_title, home, "", home_desc, [website_ld, dataset_ld]))

    # ------------------------------------------------------------------ asset pages
    for a in D["assets"]:
        fam = a["issuer_family"]
        own_fr, own_en, links = OWN[fam]
        name = a.get("name") or a["underlying"]
        plats = a["platforms"]
        plat_html = ""
        for p in plats:
            if p["platform"] == "Bitpanda":
                desc = bi(f"Pas de token : Bitpanda propose la <strong>vraie action</strong> ({e(p['product'])}), avec droits économiques complets. Produit différent, utile pour comparer.",
                          f"No token: Bitpanda offers the <strong>real share</strong> ({e(p['product'])}) with full economic rights. A different product, useful for comparison.")
            elif p["platform"] == "OKX":
                desc = bi(f"Listé sous le nom <strong>{e(p['product'])}</strong> (Unified Tokenized Stock adossé aux xStocks), paires : {e(', '.join(p['pairs']))}. Prix : {money(p.get('last_usd'))}. Proposé dans l'UE via OKX Europe Markets (Malte, MiFID II), selon votre éligibilité.",
                          f"Listed as <strong>{e(p['product'])}</strong> (Unified Tokenized Stock backed by xStocks), pairs: {e(', '.join(p['pairs']))}. Price: {money_en(p.get('last_usd'))}. Offered in the EU via OKX Europe Markets (Malta, MiFID II), subject to eligibility.")
            else:
                desc = bi(f"Listé : {e(', '.join(p['pairs']))}. Prix : {money(p.get('last_usd'))}. Accessible aux particuliers dans certains pays seulement : vérifiez la liste de Kraken pour votre pays.",
                          f"Listed: {e(', '.join(p['pairs']))}. Price: {money_en(p.get('last_usd'))}. Retail access in selected countries only: check Kraken's country list.")
            plat_html += f'<div style="margin:10px 0"><span class="pl {p["platform"]}">{p["platform"]}</span> {desc}<br>{aff_link(p["platform"], "Voir sur " + p["platform"], "Open " + p["platform"], "btn ghost")}</div>'
        if not plat_html:
            plat_html = bi("<p>Aucune plateforme vérifiée dans nos sources (Kraken, OKX, Bitpanda) pour ce token. Il peut exister ailleurs (portefeuilles, DEX, autres plateformes) : non vérifié.</p>",
                           "<p>No platform verified in our sources (Kraken, OKX, Bitpanda) for this token. It may exist elsewhere (wallets, DEXs, other venues): not verified.</p>")
        dex = a.get("dex")
        flags = ""
        if a.get("suspect_gap"):
            flags += f'<p class="warn">⚠ {bi("Écart supérieur à 5 % : probablement un artefact de données (division d'action, pool peu liquide, ratio). Ne pas s'y fier sans vérifier.","Gap above 5 %: probably a data artefact (stock split, thin pool, ratio). Do not rely on it without checking.")}</p>'
        if a.get("low_liquidity"):
            flags += f'<p class="warn">⚠ {bi("Liquidité on-chain faible (moins de 10 000 $) : le prix affiché peut être peu représentatif.","Low on-chain liquidity (under $10,000): the price shown may not be representative.")}</p>'
        if a.get("trading_halted"):
            flags += f'<p class="warn">⚠ {bi("Émission/rachat suspendus chez l’émetteur selon l’API xStocks.","Issuance/redemption halted by the issuer according to the xStocks API.")}</p>'
        src = a.get("token_price_source") or {}
        mult = ""
        if a.get("multiplier"):
            mult = f"<dt>{bi('Multiplicateur (dividendes)','Multiplier (dividends)')}</dt><dd>{a['multiplier']:.6f}</dd>"
        others = [o for o in BY_UND.get(a["underlying"], []) if o["issuer_family"] != fam]
        related = ""
        if others:
            related = (f'<div class="card"><h2>{bi("Même action, autre émetteur", "Same stock, other issuer")}</h2><ul class="small" style="padding-left:18px">'
                       + "".join(f'<li><a href="{P()}actif/{e(o["id"])}.html">{e(o["symbol"])}</a> · {e(o["issuer_family"])}</li>' for o in others) + "</ul></div>")
        deps = "".join(f"<li>{e(CHAIN.get(d['network'], d['network']))} : <code>{e(d['address'] or '')}</code></li>" for d in a["deployments"][:12])
        body = f"""
    <p class="small"><a href="{P()}">← {bi("Toutes les actions tokenisées","All tokenized stocks")}</a></p>
    <h1 style="margin:6px 0">{e(a['symbol'])} <span class="small" style="font-size:18px">· {e(name)}</span></h1>
    <p><span class="tag {'x' if fam=='xStocks' else 'o'}">{e(fam)}</span> {''.join(f'<span class="tag">{e(CHAIN.get(c,c))}</span>' for c in a['chains'])}</p>
    <div class="grid"><div>
    <div class="card"><h2>{bi("Prix","Price")}</h2>
    <div style="display:flex;gap:30px;flex-wrap:wrap">
    <div><div class="small">{bi("Prix du token","Token price")}</div><div class="big">{bi(money(a['token_price']), money_en(a['token_price']))}</div><div class="small">{e(src.get('name') or '')} {e(src.get('detail') or '')} {('(' + bi('milieu achat/vente' if src.get('kind')=='mid' else 'dernier échange', 'bid/ask mid' if src.get('kind')=='mid' else 'last trade') + ')') if src.get('kind') else ''}</div></div>
    <div><div class="small">{bi("Prix de l'action","Share price")} ({e(a['underlying'] or '')})</div><div class="big">{bi(money(a['share_price']), money_en(a['share_price']))}</div><div class="small">Yahoo Finance · {e(lux_time(a.get('share_price_time')) or '')} (Lux)</div></div>
    <div><div class="small">{bi("Écart","Gap")}</div><div class="big">{pct(a['premium_pct'])}</div></div>
    </div>{flags}</div>
    <div class="card"><h2>{bi("Ce que vous détenez vraiment","What you actually own")}</h2>{bi(own_fr, own_en, "div")}
    <p class="small">{bi("Sources","Sources")} : {' · '.join(f'<a href="{u}" target="_blank" rel="noopener">{e(t)}</a>' for t,u in links)}</p></div>
    <div class="card"><h2>{bi("Où l'acheter depuis l'UE","Where to buy from the EU")}</h2>{plat_html}{ad_box([p["platform"] for p in plats])}
    <p class="small">{bi("La présence dans la liste publique d'une plateforme ne garantit pas que vous y avez accès : cela dépend de votre pays, de votre statut et du test d'adéquation.","Being in a platform's public market list does not guarantee you can access it: that depends on your country, status and appropriateness test.")}</p></div>
    </div><div>
    <div class="card"><h2>{bi("Fiche technique","Details")}</h2><dl class="kv">
    <dt>{bi("Émetteur","Issuer")}</dt><dd>{e(a['issuer_entity'])}</dd>
    <dt>{bi("Action sous-jacente","Underlying")}</dt><dd>{e(a['underlying'] or '')} {('· ' + e(a['share_exchange_name'])) if a.get('share_exchange_name') else ''}</dd>
    <dt>ISIN {bi("action","share")}</dt><dd>{e(a.get('underlying_isin') or '') or bi('<span class="unk">n.d.</span>','<span class="unk">n/a</span>')}</dd>
    <dt>ISIN token</dt><dd>{e(a.get('token_isin') or '') or bi('<span class="unk">n.d.</span>','<span class="unk">n/a</span>')}</dd>
    {mult}
    <dt>{bi("Pool DEX le plus liquide","Deepest DEX pool")}</dt><dd>{(f'<a href="{e(dex["pair_url"])}" target="_blank" rel="noopener">{e(dex["dex"])} · {e(dex["chain"])}</a> · ' + bi(f'liquidité {money(dex["liquidity_usd"])}', f'liquidity {money_en(dex["liquidity_usd"])}')) if dex else bi('<span class="unk">aucun trouvé</span>','<span class="unk">none found</span>')}</dd>
    </dl></div>{related}
    <div class="card"><h2>{bi("Contrats","Contracts")}</h2><ul class="small" style="padding-left:18px">{deps}</ul>
    <p class="small">{bi("Vérifiez toujours l'adresse sur le site de l'émetteur avant toute opération.","Always verify the address on the issuer's site before any transaction.")}</p></div>
    </div></div>
    <p class="small">{bi("Pour aller plus loin", "Read more")} : <a href="{P()}guide/acheter-actions-tokenisees.html">{bi("comment acheter une action tokenisée depuis la France", "how to buy a tokenized stock from France")}</a> · <a href="{P()}guide/xstocks-vs-ondo.html">{bi("xStocks ou Ondo", "xStocks vs Ondo")}</a> · <a href="{P()}guide/kraken-vs-okx.html">{bi("Kraken ou OKX", "Kraken vs OKX")}</a> · <a href="{P()}populaires.html">{bi("les plus recherchées", "most searched")}</a></p>
    {newsletter_block(compact=True)}
    """
        famshort = "xStocks" if fam == "xStocks" else "Ondo"
        where = ", ".join(p["platform"] for p in plats if p["platform"] != "Bitpanda")
        title = bi(f"{a['symbol']} : acheter l'action {name} tokenisée ({famshort}) depuis l'Europe | Actions 24/7",
                   f"{a['symbol']}: buy tokenized {name} stock ({famshort}) from Europe | Actions 24/7")
        desc = bi(f"{a['symbol']}, l'action {name} ({a['underlying']}) tokenisée par {famshort} : prix 24h/24, écart avec la vraie action, ce que vous détenez vraiment"
                  + (f", où l'acheter dans l'UE ({where})." if where else ", plateformes UE vérifiées."),
                  f"{a['symbol']}, tokenized {name} ({a['underlying']}) stock by {famshort}: 24/7 price, gap to the real share, what you actually own"
                  + (f", where to buy it in the EU ({where})." if where else ", verified EU platforms."))
        path = "actif/" + a["id"] + ".html"
        prod = {"@context": "https://schema.org", "@type": "FinancialProduct",
                "name": f"{a['symbol']} ({name})", "url": url_for(LANG, path), "description": desc, "inLanguage": LANG,
                "category": bi("Action tokenisée", "Tokenized stock"),
                "provider": {"@type": "Organization", "name": a["issuer_entity"]},
                "brand": {"@type": "Brand", "name": fam}}
        if a.get("token_isin"):
            prod["identifier"] = {"@type": "PropertyValue", "propertyID": "ISIN", "value": a["token_isin"]}
        crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Actions 24/7", "item": url_for(LANG, "")},
            {"@type": "ListItem", "position": 2, "name": a["symbol"], "item": url_for(LANG, path)}]}
        open(os.path.join(OUT, path), "w").write(page(title, body, path, desc, [prod, crumbs], "article",
                                                         None if indexable(a) else "noindex,follow"))
        if indexable(a):
            PAGES.append(path)

    # ------------------------------------------------------------------ methodology
    rows = "".join(f"<tr><td>{e(k)}</td><td>{'✅' if v['ok'] else '❌'}</td><td class='small' style='white-space:normal'>{e(v['detail'])}</td></tr>" for k, v in D["sources"].items())
    meth = f"""<h1>{bi("Méthode et sources","Method &amp; sources")}</h1>
    <div class="card"><h2>{bi("Sources de données (dernier passage)","Data sources (last run)")}</h2>
    <table><tr><th>Source</th><th>OK</th><th>{bi("Détail","Detail")}</th></tr>{rows}</table>
    <p class="small">{bi("Nous n'affichons que des données récupérées. Une valeur manquante est marquée « n.d. », jamais estimée. Périmètre v1 : xStocks dont l'action sous-jacente est cotée aux États-Unis, et tokens Ondo Global Markets.","We only show fetched data. A missing value is marked “n/a”, never estimated. v1 scope: xStocks whose underlying is US-listed, and Ondo Global Markets tokens.")}</p></div>
    <div class="card"><h2>{bi("Avertissements","Disclaimers")}</h2>{bi(
    "<ul><li>Ceci n'est pas un conseil en investissement. Nous ne recommandons aucun produit.</li><li>Les actions tokenisées ne sont pas des actions : pas de propriété directe, pas de droit de vote, risque émetteur et risque de plateforme.</li><li>Produits interdits aux US persons et aux résidents américains.</li><li>La disponibilité dans l'UE dépend de chaque plateforme, de votre pays et de votre profil ; elle peut changer sans préavis.</li><li>Les prix peuvent être en retard ; l'action sous-jacente ne cote pas la nuit ni le week-end, alors que le token, lui, continue de s'échanger.</li></ul>",
    "<ul><li>This is not investment advice. We recommend no product.</li><li>Tokenized stocks are not shares: no direct ownership, no voting rights, issuer and platform risk.</li><li>Not for US persons or US residents.</li><li>EU availability depends on each platform, your country and profile; it can change without notice.</li><li>Prices may be delayed; the underlying share does not trade at night or on weekends, while the token keeps trading.</li></ul>","div")}</div>"""
    open(os.path.join(OUT, "methodologie.html"), "w").write(page(
        bi("Méthode et sources des données sur les actions tokenisées | Actions 24/7", "Tokenized stock data: method and sources | Actions 24/7"), meth, "methodologie.html",
        bi("Comment Actions 24/7 calcule les prix et écarts des actions tokenisées xStocks et Ondo : sources (Kraken, OKX, DexScreener, Yahoo Finance), règles et limites.",
           "How Actions 24/7 computes prices and gaps for xStocks and Ondo tokenized stocks: sources (Kraken, OKX, DexScreener, Yahoo Finance), rules and limits.")))

    # ------------------------------------------------------------------ legal notice (mentions légales)
    legal_nl = ""
    if monetization.newsletter_enabled():
        legal_nl = (f'<div class="card"><h2>Newsletter</h2><p>{bi("Si vous vous inscrivez à la newsletter, votre adresse e-mail est traitée par", "If you subscribe to the newsletter, your email address is processed by")} '
                    f'{e(monetization.provider_name())} : <a href="{P()}confidentialite.html">{bi("voir la politique de confidentialité", "see the privacy policy")}</a>.</p></div>')
    legal = f"""<h1>{bi("Mentions légales","Legal notice")}</h1>
    <div class="card"><h2>{bi("Éditeur du site","Publisher")}</h2>
    <p>{bi("Le site actions247.fr est édité à titre personnel par Cyril-Olivier Canet, particulier résidant au Luxembourg.",
    "The website actions247.fr is published in a personal capacity by Cyril-Olivier Canet, a private individual resident in Luxembourg.")}</p>
    <p>{bi("Directeur de la publication : Cyril-Olivier Canet.","Publication director: Cyril-Olivier Canet.")}</p>
    <p>Contact : <a href="mailto:cyril@mail.grokbot.com">cyril@mail.grokbot.com</a></p></div>
    <div class="card"><h2>{bi("Hébergement","Hosting")}</h2>
    <p>GitHub Inc. (GitHub Pages)<br>88 Colin P Kelly Jr St<br>San Francisco, CA 94107<br>{bi("États-Unis","USA")}<br><a href="https://github.com" rel="noopener">github.com</a></p></div>
    <div class="card"><h2>{bi("Données personnelles et cookies","Personal data and cookies")}</h2>
    <p>{bi("Le site ne dépose aucun cookie et n'utilise aucun outil de mesure d'audience ni de publicité. L'hébergeur peut conserver des journaux techniques (dont l'adresse IP) pour assurer la sécurité du service. Pour toute question : cyril@mail.grokbot.com.",
    "The site sets no cookies and uses no analytics or advertising tools. The host may keep technical logs (including IP addresses) for security purposes. Questions: cyril@mail.grokbot.com.")}</p></div>
    {legal_nl}
    <div class="card"><h2>{bi("Contenu et responsabilité","Content and liability")}</h2>
    <p>{bi("Les informations publiées sont fournies à titre informatif uniquement et ne constituent pas un conseil en investissement. Les données proviennent de sources publiques tierces (voir « Méthode et sources ») et peuvent être incomplètes, en retard ou erronées. Les noms et marques cités appartiennent à leurs propriétaires respectifs.",
    "Published information is for information only and is not investment advice. Data comes from third-party public sources (see “Method &amp; sources”) and may be incomplete, delayed or wrong. Names and trademarks mentioned belong to their respective owners.")}</p></div>"""
    open(os.path.join(OUT, "mentions-legales.html"), "w").write(page(
        bi("Mentions légales | Actions 24/7", "Legal notice | Actions 24/7"), legal, "mentions-legales.html",
        bi("Mentions légales du site actions247.fr : éditeur, hébergeur, données personnelles et responsabilité.",
           "Legal notice for actions247.fr: publisher, host, personal data and liability.")))
    build_extra(OUT)


# ------------------------------------------------------------------ extra pages (monetization-ready work)
POPULAR = ["TSLA", "NVDA", "AAPL", "MSFT", "AMZN", "GOOGL", "META", "SPY", "QQQ", "MSTR", "COIN", "CRCL", "HOOD", "PLTR", "AMD",
           "NFLX", "AVGO", "TSM", "BABA", "DIS", "V", "JPM", "GLD", "IWM", "ARKK", "SMCI", "UBER", "ABNB", "PYPL", "SQ"]
FAM_SHORT = {"xStocks": "xStocks", "Ondo Global Markets": "Ondo"}

def has_platform(a, name):
    return any(p["platform"] == name for p in a["platforms"])

def risk_html():
    return f'<p class="small">{e(monetization.RISK_FR if LANG == "fr" else monetization.RISK_EN)}</p>'

def asset_link(a):
    return f'<a href="{P()}actif/{e(a["id"])}.html">{e(a["symbol"])}</a>'

def table_html(head, rows):
    th = "".join(f'<th class="{c}">{h}</th>' if c else f"<th>{h}</th>" for h, c in head)
    trs = "".join("<tr>" + "".join(f'<td class="{c}">{v}</td>' if c else f"<td>{v}</td>" for v, (_, c) in zip(r, head)) + "</tr>" for r in rows)
    return f'<div style="overflow-x:auto"><table><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table></div>'

def write_page(OUT, path, title, desc, body):
    full = os.path.join(OUT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    open(full, "w").write(page(title, body, path, desc))

def back_home():
    return f'<p class="small"><a href="{P()}">← {bi("Toutes les actions tokenisées", "All tokenized stocks")}</a></p>'

def build_extra(OUT):
    C = D["counts"]
    A = D["assets"]
    gen_dt = dt.datetime.fromisoformat(D["generated_at"])
    num = {"class": "num"}
    head_tok = [(bi("Action", "Stock"), ""), ("Token", ""), (bi("Prix token", "Token price"), "num"),
                (bi("Écart", "Gap"), "num"), (bi("Plateformes (UE)", "Platforms (EU)"), "")]

    def plat_tags(a):
        return " ".join(f'<span class="pl {p["platform"]}">{p["platform"]}</span>' for p in a["platforms"]) or "–"

    # ---- populaires
    order = {u: i for i, u in enumerate(POPULAR)}
    pop = sorted((a for a in A if a["underlying"] in order), key=lambda a: (order[a["underlying"]], a["symbol"]))
    rows = [[e(a["underlying"]), asset_link(a), money_l(a["token_price"]), pct(a["premium_pct"]), plat_tags(a)] for a in pop]
    body = (f'{back_home()}<h1>{bi("Actions tokenisées les plus recherchées", "Most searched tokenized stocks")}</h1>'
            f'<p>{bi(f"Une sélection fixe de {len(order)} actions et ETF américains souvent recherchés, avec leurs tokens xStocks ou Ondo suivis ici ({len(pop)} tokens). Données du {GEN} (heure de Luxembourg).", f"A fixed selection of {len(order)} frequently searched US stocks and ETFs, with the xStocks or Ondo tokens tracked here ({len(pop)} tokens). Data as of {GEN} (Luxembourg time).")}</p>'
            f'{table_html(head_tok, rows)}'
            f'<p class="small">{bi("La liste est fixe : elle ne reflète ni un classement de qualité ni une recommandation. « n.d. » = donnée non disponible dans nos sources. Écart = prix du token par rapport à la vraie action ; voir la méthode.", "The list is fixed: it is neither a quality ranking nor a recommendation. “n/a” = not available in our sources. Gap = token price versus the real share; see the method.")} <a href="{P()}methodologie.html">{bi("Méthode et sources", "Method &amp; sources")}</a>.</p>'
            f'{risk_html()}')
    write_page(OUT, "populaires.html",
               bi("Actions tokenisées les plus recherchées : Tesla, Nvidia, Apple… | Actions 24/7", "Most searched tokenized stocks: Tesla, Nvidia, Apple… | Actions 24/7"),
               bi(f"Prix, écart avec la vraie action et plateformes UE pour {len(pop)} tokens d'actions américaines très recherchées (Tesla, Nvidia, Apple, SPY…).",
                  f"Price, gap to the real share and EU platforms for {len(pop)} tokens of heavily searched US stocks (Tesla, Nvidia, Apple, SPY…)."), body)

    # ---- kraken / okx
    for plat, fname, counts_key in (("Kraken", "kraken.html", "on_kraken"), ("OKX", "okx.html", "on_okx")):
        lst = sorted((a for a in A if has_platform(a, plat)), key=lambda a: a["symbol"])
        rows = [[asset_link(a), e(a.get("name") or a["underlying"] or ""), money_l(a["token_price"]), pct(a["premium_pct"]),
                 f'<a href="{P()}actif/{e(a["id"])}.html">{bi("Fiche", "Details")}</a>'] for a in lst]
        head = [("Token", ""), (bi("Société", "Company"), ""), (bi("Prix token", "Token price"), "num"), (bi("Écart", "Gap"), "num"), ("", "")]
        if plat == "Kraken":
            caveat = bi("Sur Kraken, l'accès aux xStocks dépend de votre pays de résidence : consultez la liste des pays sur le site de Kraken. Un questionnaire d'adéquation est demandé aux clients de l'Espace économique européen.",
                        "On Kraken, access to xStocks depends on your country of residence: check the country list on Kraken's site. A suitability questionnaire is required for clients in the European Economic Area.")
        else:
            caveat = bi("Sur OKX, l'offre dans l'UE passe par OKX Europe Markets et dépend de votre pays et de votre profil. Un test d'adéquation est demandé dans l'Espace économique européen.",
                        "On OKX, the EU offer goes through OKX Europe Markets and depends on your country and profile. An appropriateness test is required in the European Economic Area.")
        body = (f'{back_home()}<h1>{bi(f"Actions tokenisées disponibles sur {plat}", f"Tokenized stocks available on {plat}")}</h1>'
                f'<p>{bi(f"Au {GEN} (heure de Luxembourg), {len(lst)} tokens sont listés sur {plat} d&apos;après sa liste publique de marchés. Cette page est générée à partir de données publiques et mise à jour automatiquement.", f"As of {GEN} (Luxembourg time), {len(lst)} tokens are listed on {plat} according to its public market list. This page is generated from public data and updated automatically.")}</p>'
                f'<div class="card"><h2>{bi("Avant de regarder la liste", "Before you look at the list")}</h2><p>{caveat}</p>'
                f'<p>{bi("Figurer dans la liste ne signifie pas que vous pouvez acheter : cela dépend de votre pays, de votre statut et du test d&apos;adéquation.", "Being in the list does not mean you can buy: that depends on your country, your status and the appropriateness test.")}</p>'
                f'<p>{aff_link(plat, f"Voir {plat}", f"Open {plat}")}</p>{ad_box([plat])}</div>'
                f'{table_html(head, rows)}{risk_html()}')
        write_page(OUT, fname,
                   bi(f"Actions tokenisées sur {plat} : liste de {len(lst)} tokens (xStocks, Ondo) | Actions 24/7", f"Tokenized stocks on {plat}: list of {len(lst)} tokens (xStocks, Ondo) | Actions 24/7"),
                   bi(f"Les {len(lst)} actions tokenisées listées sur {plat} au {GEN} : prix du token, écart avec la vraie action, conditions d'accès depuis l'UE.",
                      f"The {len(lst)} tokenized stocks listed on {plat} as of {GEN}: token price, gap to the real share, access conditions from the EU."), body)

    # ---- nouveautes (recent OKX listings)
    cutoff = (gen_dt - dt.timedelta(days=60)).timestamp() * 1000
    okx_by_symbol, by_und_any = {}, {}
    for a in A:
        for p in a["platforms"]:
            if p["platform"] == "OKX":
                okx_by_symbol[p["product"]] = a
        by_und_any.setdefault(a["underlying"], a)
    recent = sorted((l for l in D.get("okx_listings", []) if l.get("state") == "live" and l.get("list_time") and l["list_time"] >= cutoff),
                    key=lambda l: -l["list_time"])
    rows = []
    for l in recent:
        a = okx_by_symbol.get(l["okx_symbol"]) or by_und_any.get(l["underlying"])
        rows.append([lux_time(l["list_time"] / 1000)[:10], e(l["okx_symbol"]), e(l["underlying"] or ""),
                     e((a.get("name") if a else "") or "–"), asset_link(a) if a else "–"])
    head = [("Date", ""), ("OKX", ""), (bi("Action", "Stock"), ""), (bi("Société", "Company"), ""), ("Token", "")]
    listing = table_html(head, rows) if rows else f'<p>{bi("Aucune nouvelle cotation OKX au cours des 60 derniers jours dans nos données.", "No new OKX listing in the last 60 days in our data.")}</p>'
    body = (f'{back_home()}<h1>{bi("Nouveautés : actions tokenisées listées récemment sur OKX", "New: tokenized stocks recently listed on OKX")}</h1>'
            f'<p>{bi(f"Cotations OKX actives des 60 derniers jours avant le {GEN} (heure de Luxembourg). Source : liste publique des instruments d&apos;OKX.", f"Live OKX listings from the 60 days before {GEN} (Luxembourg time). Source: OKX public instrument list.")}</p>'
            f'{listing}{risk_html()}')
    write_page(OUT, "nouveautes.html",
               bi("Nouvelles actions tokenisées listées sur OKX (60 derniers jours) | Actions 24/7", "New tokenized stocks listed on OKX (last 60 days) | Actions 24/7"),
               bi(f"{len(rows)} cotations OKX d'actions tokenisées sur les 60 derniers jours, de la plus récente à la plus ancienne, avec lien vers la fiche de chaque token.",
                  f"{len(rows)} OKX tokenized stock listings over the last 60 days, newest first, with a link to each token page."), body)

    # ---- guide: how to buy
    def lk(path, fr, en):
        return f'<a href="{P()}{path}">{bi(fr, en)}</a>'
    tax = bi('Le traitement fiscal dépend de votre situation et de votre pays de résidence. Pour la France, consultez <a href="https://www.impots.gouv.fr/" rel="noopener">impots.gouv.fr</a> et <a href="https://www.service-public.fr/" rel="noopener">service-public.fr</a>, ou demandez à un professionnel. Ce n'+"'"+'est pas un conseil.',
             'Tax treatment depends on your situation and your country of residence. For France, see <a href="https://www.impots.gouv.fr/" rel="noopener">impots.gouv.fr</a> and <a href="https://www.service-public.fr/" rel="noopener">service-public.fr</a>, or ask a professional. This is not advice.')
    guide = f"""{back_home()}<h1>{bi("Comment acheter une action tokenisée depuis la France", "How to buy a tokenized stock from France")}</h1>
    <p>{bi("Ce guide explique, de façon factuelle, ce qu'est une action tokenisée et ce qu'il faut vérifier avant d'en acheter. Il ne recommande aucun produit ni aucune plateforme.", "This guide explains, factually, what a tokenized stock is and what to check before buying one. It recommends no product and no platform.")}</p>
    <div class="card"><h2>{bi("Ce que c'est", "What it is")}</h2>
    <p>{bi("Une action tokenisée est un jeton (token) émis sur une blockchain, dont le prix suit celui d'une action ou d'un ETF coté, par exemple Tesla ou le S&amp;P 500. Il se négocie 24h/24 sur certaines plateformes, y compris quand la Bourse est fermée.", "A tokenized stock is a token issued on a blockchain whose price follows that of a listed stock or ETF, for example Tesla or the S&amp;P 500. It trades around the clock on some platforms, including when the stock market is closed.")}</p></div>
    <div class="card"><h2>{bi("Ce que vous ne possédez pas", "What you do not own")}</h2>
    <ul><li>{bi("Vous ne possédez pas l'action elle-même : vous détenez un titre émis par une société tierce (l'émetteur).", "You do not own the share itself: you hold a security issued by a third-party company (the issuer).")}</li>
    <li>{bi("En général, aucun droit de vote ni droit d'information auprès de la société.", "Generally no voting rights and no information rights towards the company.")}</li>
    <li>{bi("Vous cumulez le risque de l'action, le risque de l'émetteur et le risque de la plateforme.", "You add issuer risk and platform risk to the stock's own risk.")}</li></ul></div>
    <div class="card"><h2>xStocks, Ondo</h2>
    <p>{bi("Deux familles de tokens sont suivies sur ce site, avec des émetteurs, des cadres juridiques et un traitement des dividendes différents.", "Two families of tokens are tracked on this site, with different issuers, legal frameworks and dividend handling.")} {lk("guide/xstocks-vs-ondo.html", "Voir la comparaison xStocks et Ondo.", "See the xStocks and Ondo comparison.")}</p></div>
    <div class="card"><h2>{bi("Où c'est proposé", "Where it is offered")}</h2>
    <p>{bi(f"Dans nos sources, {C['on_kraken']} tokens sont listés sur Kraken et {C['on_okx']} sur OKX. L'accès dépend de votre pays, de votre statut et d'un test d'adéquation.", f"In our sources, {C['on_kraken']} tokens are listed on Kraken and {C['on_okx']} on OKX. Access depends on your country, your status and an appropriateness test.")}</p>
    <p>{lk("kraken.html", "Liste Kraken", "Kraken list")} · {lk("okx.html", "Liste OKX", "OKX list")} · {lk("guide/kraken-vs-okx.html", "Kraken et OKX côte à côte", "Kraken and OKX side by side")}</p>
    <p>{aff_link("Kraken", "Voir Kraken", "Open Kraken")} {aff_link("OKX", "Voir OKX", "Open OKX")}</p>{ad_box(["Kraken", "OKX"])}</div>
    <div class="card"><h2>{bi("Le test d'adéquation", "The appropriateness test")}</h2>
    <p>{bi("Dans l'Espace économique européen, les plateformes agréées demandent un questionnaire ou un test d'adéquation avant de donner accès à ces produits. Il évalue vos connaissances et votre expérience. Si le résultat est négatif, l'accès peut être refusé ou accompagné d'un avertissement.", "In the European Economic Area, authorised platforms ask for a questionnaire or appropriateness test before giving access to these products. It assesses your knowledge and experience. If the result is negative, access may be refused or come with a warning.")}</p>
    <p>{bi("Vérifiez toujours l'agrément de la plateforme sur le registre de l'ESMA.", "Always check the platform's authorisation on the ESMA register.")}</p></div>
    <div class="card"><h2>{bi("Les risques", "The risks")}</h2>
    <ul><li>{bi("Perte possible de la totalité du capital.", "You can lose all your capital.")}</li>
    <li>{bi("Écart entre le prix du token et celui de l'action, surtout la nuit et le week-end.", "Gap between the token price and the stock price, especially at night and at weekends.")}</li>
    <li>{bi("Liquidité parfois faible, notamment sur les pools décentralisés.", "Liquidity can be low, notably on decentralised pools.")}</li>
    <li>{bi("Disponibilité susceptible de changer sans préavis selon les pays.", "Availability can change without notice depending on the country.")}</li></ul></div>
    <div class="card"><h2>{bi("Fiscalité", "Tax")}</h2>
    <p>{tax}</p></div>
    {risk_html()}<p>{lk("", "Voir le tableau de tous les tokens", "See the table of all tokens")}</p>"""
    write_page(OUT, "guide/acheter-actions-tokenisees.html",
               bi("Comment acheter une action tokenisée depuis la France : guide factuel | Actions 24/7", "How to buy a tokenized stock from France: factual guide | Actions 24/7"),
               bi("Ce qu'est une action tokenisée, ce que vous ne possédez pas, où elle est proposée (Kraken, OKX), le test d'adéquation, les risques et la fiscalité.",
                  "What a tokenized stock is, what you do not own, where it is offered (Kraken, OKX), the appropriateness test, risks and tax."), guide)

    # ---- guide: xStocks vs Ondo
    fam_count = collections.Counter(a["issuer_family"] for a in A)
    nx, no = fam_count["xStocks"], fam_count["Ondo Global Markets"]
    intro = bi(f"Comparaison factuelle des deux familles de tokens suivies ici : {nx} tokens xStocks et {no} tokens Ondo dans nos données. Aucune n'est classée au-dessus de l'autre : leurs cadres juridiques diffèrent.",
               f"Factual comparison of the two token families tracked here: {nx} xStocks tokens and {no} Ondo tokens in our data. Neither is ranked above the other: their legal frameworks differ.")
    cmp_rows = [
        [bi("Émetteur", "Issuer"), "Backed Assets (JE) Limited", "Ondo Global Markets (BVI) Limited"],
        [bi("Juridiction", "Jurisdiction"), bi("Jersey", "Jersey"), bi("Îles Vierges britanniques ; titre de créance de droit suisse", "British Virgin Islands; Swiss-law debt security")],
        [bi("Nature du titre", "Nature of the security"), bi("Certificat de suivi (titre de créance au porteur)", "Tracker certificate (bearer debt instrument)"),
         bi("Titre de créance", "Debt security")],
        [bi("Adossement", "Backing"), bi("1:1, actions détenues chez des dépositaires réglementés, comptes séparés", "1:1, shares held with regulated custodians in segregated accounts"),
         bi("1:1 avec une réserve supplémentaire, actions détenues via un courtier agréé", "1:1 with an additional buffer, shares held through a licensed broker-dealer")],
        [bi("Dividendes", "Dividends"), bi("Ajustement automatique du nombre de tokens (rebasing)", "Automatic adjustment of the number of tokens (rebasing)"),
         bi("Réinvestis via un multiplicateur : un token peut valoir un peu plus d'une action", "Reinvested via a multiplier: one token can be worth slightly more than one share")],
        [bi("US persons", "US persons"), bi("Non proposé aux États-Unis, au Canada, au Royaume-Uni ni en Australie (selon Kraken)", "Not offered in the US, Canada, the UK or Australia (per Kraken)"),
         bi("Interdit aux US persons", "Prohibited for US persons")],
        [bi("Disponibilité dans l'EEE", "EEA availability"), bi("Prospectus de base approuvé par la FMA du Liechtenstein, via des distributeurs agréés", "Base prospectus approved by Liechtenstein's FMA, through licensed distributors"),
         bi("Certains tokens ouverts aux particuliers (prospectus approuvé au Liechtenstein), d'autres réservés aux investisseurs professionnels", "Some tokens open to retail investors (Liechtenstein-approved prospectus), others for professional investors only")],
        [bi("Tokens suivis ici", "Tokens tracked here"), str(nx), str(no)]]
    srcs = " · ".join(f'<a href="{u}" target="_blank" rel="noopener">{e(t)}</a>' for fam in ("xStocks", "Ondo Global Markets") for t, u in OWN[fam][2])
    body = (f'{back_home()}<h1>{bi("xStocks ou Ondo : les différences", "xStocks vs Ondo: the differences")}</h1><p>{intro}</p>'
            f'{table_html([("", ""), ("xStocks", ""), ("Ondo Global Markets", "")], cmp_rows)}'
            f'<p class="small">{bi("Sources", "Sources")} : {srcs}</p>{risk_html()}'
            f'<p>{lk("guide/acheter-actions-tokenisees.html", "Guide : comment acheter", "Guide: how to buy")} · {lk("", "Tableau de tous les tokens", "Table of all tokens")}</p>')
    write_page(OUT, "guide/xstocks-vs-ondo.html",
               bi("xStocks ou Ondo : émetteur, droit applicable, dividendes, accès UE | Actions 24/7", "xStocks vs Ondo: issuer, governing law, dividends, EU access | Actions 24/7"),
               bi("Tableau factuel : émetteur, juridiction, adossement, traitement des dividendes et disponibilité dans l'EEE des tokens xStocks et Ondo.",
                  "Factual table: issuer, jurisdiction, backing, dividend handling and EEA availability of xStocks and Ondo tokens."), body)

    # ---- guide: Kraken vs OKX
    both = sum(1 for a in A if has_platform(a, "Kraken") and has_platform(a, "OKX"))
    def quotes(plat):
        c = collections.Counter(pair.split("/")[-1].split("-")[-1] for a in A for p in a["platforms"] if p["platform"] == plat for pair in p.get("pairs", []))
        return ", ".join(k for k, _ in c.most_common(3)) or "n.d."
    def legal_cell(plat):
        t = monetization.legal(plat, LANG)
        return e(t) if t else bi("n.d.", "n/a")
    rows = [
        [bi("Tokens listés dans nos données", "Tokens listed in our data"), str(C["on_kraken"]), str(C["on_okx"])],
        [bi("Listés sur les deux", "Listed on both"), str(both), str(both)],
        [bi("Devises de cotation les plus fréquentes", "Most frequent quote currencies"), e(quotes("Kraken")), e(quotes("OKX"))],
        [bi("Entité et agrément (à vérifier sur le registre de l'ESMA)", "Entity and authorisation (check the ESMA register)"), legal_cell("Kraken"), legal_cell("OKX")],
        [bi("Test d'adéquation", "Appropriateness test"), bi("Oui, selon la plateforme, pour les clients de l'EEE", "Yes, according to the platform, for EEA clients"),
         bi("Oui, selon la plateforme, dans l'EEE", "Yes, according to the platform, in the EEA")],
        [bi("Dépôt en euros ou en crypto", "Funding in euros or crypto"), bi("Selon votre pays et votre profil : voir l'aide de la plateforme", "Depends on your country and profile: see the platform's help pages"),
         bi("Selon votre pays et votre profil : voir l'aide de la plateforme", "Depends on your country and profile: see the platform's help pages")],
        [bi("Liste complète", "Full list"), lk("kraken.html", "Tokens sur Kraken", "Tokens on Kraken"), lk("okx.html", "Tokens sur OKX", "Tokens on OKX")]]
    body = (f'{back_home()}<h1>{bi("Kraken ou OKX : comparaison côte à côte", "Kraken vs OKX: side by side")}</h1>'
            f'<p>{bi("Comparaison factuelle de ce que les deux plateformes listent et exigent pour les actions tokenisées. Il n'y a ni classement ni gagnant : le choix dépend de votre pays, de votre profil et de vos besoins.", "Factual comparison of what the two platforms list and require for tokenized stocks. There is no ranking and no winner: the choice depends on your country, your profile and your needs.")}</p>'
            f'{table_html([("", ""), ("Kraken", ""), ("OKX", "")], rows)}'
            f'<p>{aff_link("Kraken", "Voir Kraken", "Open Kraken")} {aff_link("OKX", "Voir OKX", "Open OKX")}</p>{ad_box(["Kraken", "OKX"])}'
            f'{risk_html()}<p>{lk("guide/acheter-actions-tokenisees.html", "Guide : comment acheter", "Guide: how to buy")} · {lk("", "Tableau de tous les tokens", "Table of all tokens")}</p>')
    write_page(OUT, "guide/kraken-vs-okx.html",
               bi("Kraken ou OKX pour les actions tokenisées : comparaison factuelle | Actions 24/7", "Kraken vs OKX for tokenized stocks: factual comparison | Actions 24/7"),
               bi(f"Kraken ({C['on_kraken']} tokens) et OKX ({C['on_okx']} tokens) côte à côte : entité, agrément, test d'adéquation, listes. Sans classement.",
                  f"Kraken ({C['on_kraken']} tokens) and OKX ({C['on_okx']} tokens) side by side: entity, authorisation, appropriateness test, lists. No ranking."), body)

    # ---- confidentialité
    prov = monetization.provider_name()
    processor = (bi(f"{e(prov)} (service d'envoi de la newsletter)", f"{e(prov)} (newsletter delivery service)") if monetization.newsletter_enabled()
                 else bi("aucun pour l'instant", "none for now"))
    body = f"""<h1>{bi("Politique de confidentialité", "Privacy policy")}</h1>
    <div class="card"><h2>{bi("Responsable du traitement", "Data controller")}</h2>
    <p>Cyril-Olivier Canet, {bi("particulier résidant au Luxembourg, éditeur du site actions247.fr.", "private individual resident in Luxembourg, publisher of actions247.fr.")} Contact : <a href="mailto:cyril@mail.grokbot.com">cyril@mail.grokbot.com</a></p></div>
    <div class="card"><h2>{bi("Données collectées", "Data collected")}</h2>
    <p>{bi("Une seule donnée : l'adresse e-mail que vous saisissez dans le formulaire de la newsletter, si vous choisissez de vous inscrire. Le site ne dépose aucun cookie et n'utilise aucun outil de mesure d'audience.", "Only one item: the email address you type in the newsletter form, if you choose to subscribe. The site sets no cookies and uses no analytics.")}</p>
    <p>{bi("Cette adresse est enregistrée chez le prestataire d'envoi et non sur ce site : le site ne stocke aucune donnée de visiteur.", "This address is stored with the delivery provider and not on this site: the site stores no visitor data.")}</p></div>
    <div class="card"><h2>{bi("Finalité et base légale", "Purpose and legal basis")}</h2>
    <p>{bi("Finalité : vous envoyer la newsletter. Base légale : votre consentement, que vous donnez en cochant la case du formulaire.", "Purpose: sending you the newsletter. Legal basis: your consent, given by ticking the box in the form.")}</p></div>
    <div class="card"><h2>{bi("Sous-traitant", "Processor")}</h2><p>{processor}</p></div>
    <div class="card"><h2>{bi("Durée de conservation", "Retention")}</h2>
    <p>{bi("Jusqu'à votre désinscription, possible en un clic dans chaque e-mail.", "Until you unsubscribe, which is possible in one click in every email.")}</p></div>
    <div class="card"><h2>{bi("Vos droits", "Your rights")}</h2>
    <p>{bi("Vous disposez des droits d'accès, de rectification, d'effacement et d'opposition. Pour les exercer, écrivez à cyril@mail.grokbot.com. Vous pouvez aussi introduire une réclamation auprès de la CNIL (cnil.fr).", "You have the rights of access, rectification, erasure and objection. To exercise them, write to cyril@mail.grokbot.com. You may also lodge a complaint with the CNIL (cnil.fr).")}</p></div>
    <div class="card"><h2>Cookies</h2><p>{bi("Aucun cookie n'est déposé par ce site.", "This site sets no cookies.")}</p></div>"""
    write_page(OUT, "confidentialite.html",
               bi("Politique de confidentialité | Actions 24/7", "Privacy policy | Actions 24/7"),
               bi("Données collectées (uniquement l'e-mail de la newsletter), finalité, base légale, conservation, droits et réclamation CNIL. Aucun cookie.",
                  "Data collected (only the newsletter email), purpose, legal basis, retention, rights and CNIL complaint. No cookies."), body)

    # ---- partenaires
    items = ""
    for plat in monetization.PLATFORMS:
        st = (bi("Lien d'affiliation actif : nous sommes rémunérés si vous ouvrez un compte", "Active affiliate link: we are paid if you open an account")
              if monetization.is_active(plat) else bi("Aucun lien rémunéré à ce jour", "No paid link at this time"))
        items += f"<li><strong>{plat}</strong> : {st}</li>"
    disc = monetization.DISCLOSURE_FR if LANG == "fr" else monetization.DISCLOSURE_EN
    body = f"""<h1>{bi("Comment nous gagnons de l'argent", "How we earn money")}</h1>
    <div class="card"><p>{bi("Actions 24/7 est un site d'information indépendant. Les données et leur ordre d'affichage ne sont jamais influencés par un partenaire.", "Actions 24/7 is an independent information site. The data and the order in which it is displayed are never influenced by a partner.")}</p></div>
    <div class="card"><h2>{bi("Statut des plateformes", "Platform status")}</h2><ul>{items}</ul></div>
    <div class="card"><h2>{bi("Mention de publicité", "Advertising disclosure")}</h2><p class="small">{e(disc)}</p></div>
    {risk_html()}"""
    write_page(OUT, "partenaires.html",
               bi("Comment nous gagnons de l'argent | Actions 24/7", "How we earn money | Actions 24/7"),
               bi("Transparence : statut de chaque lien de plateforme (Kraken, OKX, Bitpanda), mention de publicité et indépendance des données.",
                  "Transparency: status of each platform link (Kraken, OKX, Bitpanda), advertising disclosure and data independence."), body)


PAGES = []   # asset page paths (filled by the FR build)
build("fr")
asset_paths = list(PAGES)
build("en")

# ------------------------------------------------------------------ sitemap.xml + robots.txt
lastmod = dt.datetime.fromisoformat(D["generated_at"]).date().isoformat()
paths = ["", "methodologie.html", "mentions-legales.html"] + monetization.NEW_PAGES + asset_paths
xml = ['<?xml version="1.0" encoding="UTF-8"?>',
       '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">']
for pth in paths:
    alts = (f'<xhtml:link rel="alternate" hreflang="fr" href="{url_for("fr", pth)}"/>'
            f'<xhtml:link rel="alternate" hreflang="en" href="{url_for("en", pth)}"/>'
            f'<xhtml:link rel="alternate" hreflang="x-default" href="{url_for("fr", pth)}"/>')
    for lg in ("fr", "en"):
        xml.append(f'<url><loc>{url_for(lg, pth)}</loc><lastmod>{lastmod}</lastmod>{alts}</url>')
xml.append("</urlset>")
open(os.path.join(SITE, "sitemap.xml"), "w").write("\n".join(xml) + "\n")
open(os.path.join(SITE, "robots.txt"), "w").write(f"User-agent: *\nAllow: /\n\nSitemap: {SITE_URL}/sitemap.xml\n")

# ------------------------------------------------------------------ GitHub Pages: custom domain + no Jekyll
open(os.path.join(SITE, "CNAME"), "w").write("actions247.fr\n")
open(os.path.join(SITE, ".nojekyll"), "w").write("")
print(f"built {len(D['assets'])} asset pages x 2 languages ({len(asset_paths)} indexable, {len(D['assets']) - len(asset_paths)} noindex), "
      f"{len(monetization.NEW_PAGES)} new pages x 2 languages, {2 * len(paths)} sitemap URLs")

# ------------------------------------------------------------------ post-build safety net (same checks as CI would run)
import check_monetization
check_monetization.main()
