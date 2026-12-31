#!/usr/bin/env python3
"""Quick post-build sanity checks for Korea Pocket Guide (EN / ES / JA).

Checks local links/images, JSON-LD, XML feeds, AdSense tags, required footer
links, figure captions, image dimensions, CSS hook classes, and for every
localized page: <html lang>, canonical, hreflang alternates (en/es/ja/x-default),
language switcher links, og:locale, JSON-LD inLanguage, localized footer links,
affiliate rel attributes and the multilingual sitemap.

Run after `python3 build.py --clean`:
    python3 tools/verify_site.py
"""
import hashlib
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
PUB = ROOT / "public"
SITE_URL = "https://koreapocketguide.com"
LANGS = {
    "en": {"prefix": "", "html": "en", "og": "en_US"},
    "es": {"prefix": "/es", "html": "es", "og": "es_ES"},
    "ja": {"prefix": "/ja", "html": "ja", "og": "ja_JP"},
}
REQUIRED_PAGES = ["about", "contact", "privacy-policy", "terms", "affiliate-disclosure"]


class Parser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs = []
        self.imgs = []
        self.counts = {}
        self.anchors = []
        self.anchor_depth = 0
        self.nested_anchors = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("a", "link", "script"):
            u = a.get("href") or a.get("src")
            if u:
                self.refs.append((tag, u))
        if tag == "a":
            if self.anchor_depth > 0:
                self.nested_anchors += 1
            self.anchor_depth += 1
            self.anchors.append(a)
        if tag == "img":
            self.imgs.append(a)
        self.counts[tag] = self.counts.get(tag, 0) + 1

    def handle_endtag(self, tag):
        if tag == "a" and self.anchor_depth > 0:
            self.anchor_depth -= 1

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)


def page_lang(rel: Path):
    parts = rel.parts
    if parts and parts[0] in ("es", "ja"):
        return parts[0]
    return "en"


def logical_path(rel: Path, lang: str) -> str:
    posix = rel.as_posix()
    if rel.name != "index.html":
        return "/" + posix
    base = posix[: -len("index.html")]
    if lang != "en" and base.startswith(lang + "/"):
        base = base[len(lang) + 1:]
    return "/" + base


def main():
    errors = []
    html_files = sorted(PUB.rglob("*.html"))
    all_html = ""
    checked_alt = 0
    for f in html_files:
        s = f.read_text(encoding="utf-8")
        all_html += s
        rel = f.relative_to(PUB)
        lang = page_lang(rel)
        cfg = LANGS[lang]
        prefix = cfg["prefix"]
        is_404 = rel.as_posix() == "404.html"
        p = Parser()
        p.feed(s)
        if p.nested_anchors:
            errors.append(f"{rel}: nested <a> inside <a> ({p.nested_anchors})")
        p.close()
        if p.anchor_depth:
            errors.append(f"{rel}: unclosed <a> ({p.anchor_depth})")

        # --- links & images ---
        for tag, u in p.refs:
            if u.startswith("/") and not u.startswith("//"):
                path = u.split("#")[0].split("?")[0]
                if not path:
                    continue
                cand = PUB / path.lstrip("/")
                if path.endswith("/"):
                    cand = cand / "index.html"
                if not cand.exists():
                    errors.append(f"{rel}: broken {tag} {u}")
        for img in p.imgs:
            src = img.get("src", "")
            if "alt" not in img:
                errors.append(f"{rel}: img without alt {src}")
            if src.startswith("/assets/images/") and (not img.get("width") or not img.get("height")):
                errors.append(f"{rel}: img without dimensions {src}")

        # --- JSON-LD validity ---
        ld_blocks = re.findall(r'<script type="application/ld\+json">\s*(.*?)\s*</script>', s, re.S)
        lds = []
        for block in ld_blocks:
            try:
                lds.append(json.loads(block))
            except Exception as e:  # noqa: BLE001
                errors.append(f"{rel}: invalid JSON-LD: {e}")

        # --- AdSense / Travelpayouts / ads.txt ---
        if 'name="google-adsense-account" content="ca-pub-3132612903788948"' not in s:
            errors.append(f"{rel}: missing AdSense meta tag")
        if "adsbygoogle.js?client=ca-pub-3132612903788948" not in s:
            errors.append(f"{rel}: missing AdSense loader script")
        if "emrldtp.cc/NjI3MTc3.js?t=627177" not in s:
            errors.append(f"{rel}: missing Travelpayouts Drive script")

        # --- required footer links (language-aware) ---
        reqs = [f"{prefix}/{slug}/" for slug in REQUIRED_PAGES] + ["/rss.xml"]
        for req in reqs:
            if f'href="{req}"' not in s:
                errors.append(f"{rel}: missing link {req}")

        # --- figures ---
        if s.count("<figure") != s.count("<figcaption"):
            errors.append(f"{rel}: figure/figcaption mismatch")
        if s.count("<figure") != s.count("</figure>"):
            errors.append(f"{rel}: unclosed <figure>")
        if "Korea Pocket Guide Editorial" in s:
            errors.append(f"{rel}: stale byline 'Korea Pocket Guide Editorial'")

        # --- affiliate links carry rel="sponsored nofollow noopener" ---
        for a in p.anchors:
            href = a.get("href", "")
            if "tpk.lv" in href:
                if a.get("rel") != "sponsored nofollow noopener":
                    errors.append(f"{rel}: affiliate link without rel: {href}")
                if a.get("target") != "_blank":
                    errors.append(f"{rel}: affiliate link without target=_blank: {href}")

        # --- html lang ---
        m = re.search(r'<html lang="([^"]+)"', s)
        if not m or m.group(1) != cfg["html"]:
            errors.append(f"{rel}: <html lang> is {m.group(1) if m else None}, expected {cfg['html']}")

        # --- JSON-LD inLanguage ---
        for ld in lds:
            items = ld if isinstance(ld, list) else [ld]
            for item in items:
                if isinstance(item, dict) and "inLanguage" in item and item["inLanguage"] != cfg["html"]:
                    errors.append(f"{rel}: JSON-LD inLanguage {item['inLanguage']} != {cfg['html']}")

        if is_404:
            continue

        # --- canonical / hreflang / language switcher / og:locale ---
        logical = logical_path(rel, lang)
        expected_canonical = SITE_URL + prefix + logical
        mc = re.search(r'<link rel="canonical" href="([^"]+)">', s)
        if not mc:
            errors.append(f"{rel}: missing canonical")
        elif mc.group(1) != expected_canonical:
            errors.append(f"{rel}: canonical {mc.group(1)} != {expected_canonical}")

        alts = dict(re.findall(r'<link rel="alternate" hreflang="([^"]+)" href="([^"]+)">', s))
        expected_alts = {
            "en": SITE_URL + logical,
            "es": SITE_URL + "/es" + logical,
            "ja": SITE_URL + "/ja" + logical,
            "x-default": SITE_URL + logical,
        }
        for code, url in expected_alts.items():
            if alts.get(code) != url:
                errors.append(f"{rel}: hreflang {code} is {alts.get(code)!r}, expected {url}")
        extra_alts = set(alts) - set(expected_alts)
        if extra_alts:
            errors.append(f"{rel}: unexpected hreflang {extra_alts}")
        checked_alt += 1

        # language switcher links: EN | ES | JA to the same logical page
        sw = re.search(r'<nav class="lang-switch"[^>]*>(.*?)</nav>', s, re.S)
        if not sw:
            errors.append(f"{rel}: missing language switcher")
        else:
            sw_links = dict(re.findall(r'<a href="([^"]+)" hreflang="([^"]+)"', sw.group(1)))
            sw_by_code = {v: k for k, v in sw_links.items()}
            for code, cfg2 in LANGS.items():
                want = cfg2["prefix"] + logical
                if sw_by_code.get(code) != want:
                    errors.append(f"{rel}: language switcher {code} -> {sw_by_code.get(code)!r}, expected {want}")
            if f'aria-current="true"' not in sw.group(1):
                errors.append(f"{rel}: language switcher has no current-language marker")

        if f'<meta property="og:locale" content="{cfg["og"]}">' not in s:
            errors.append(f"{rel}: wrong og:locale (expected {cfg['og']})")

        # localized pages must not link to un-prefixed English internal paths
        # (language-switcher anchors carry hreflang and are allowed to cross languages)
        if lang != "en":
            for a in p.anchors:
                if a.get("hreflang"):
                    continue
                href = a.get("href", "")
                if href.startswith("/") and not href.startswith("//"):
                    if href.startswith(("/assets/", "/rss.xml", "/ads.txt", "/sitemap.xml")):
                        continue
                    if not (href.startswith(prefix + "/") or href == prefix):
                        errors.append(f"{rel}: un-localized link {href}")

    # --- XML feeds ---
    for x in ("sitemap.xml", "rss.xml"):
        try:
            ET.parse(PUB / x)
        except Exception as e:  # noqa: BLE001
            errors.append(f"{x}: XML error {e}")

    # sitemap: every localized URL + xhtml:link alternates
    try:
        ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9", "xhtml": "http://www.w3.org/1999/xhtml"}
        root = ET.parse(PUB / "sitemap.xml").getroot()
        locs = [u.find("sm:loc", ns).text for u in root.findall("sm:url", ns)]
        alt_links = [u.findall("xhtml:link", ns) for u in root.findall("sm:url", ns)]
        for loc, links in zip(locs, alt_links):
            codes = {l.get("hreflang") for l in links}
            if codes != {"en", "es", "ja", "x-default"}:
                errors.append(f"sitemap.xml: {loc} missing alternates: {codes}")
            for l in links:
                if l.get("rel") != "alternate" or not l.get("href"):
                    errors.append(f"sitemap.xml: {loc} malformed xhtml:link")
        if len(locs) < 3 * (1 + 4 + 7 + 5):
            errors.append(f"sitemap.xml: expected >= 51 URL entries, got {len(locs)}")
        for need in (SITE_URL + "/", SITE_URL + "/es/", SITE_URL + "/ja/",
                     SITE_URL + "/es/guides/papago-translation-app-korea/",
                     SITE_URL + "/ja/guides/korea-travel-apps-before-you-fly/"):
            if need not in locs:
                errors.append(f"sitemap.xml: missing {need}")
    except Exception as e:  # noqa: BLE001
        errors.append(f"sitemap.xml: alt check failed: {e}")

    # ads.txt / robots / headers
    ads = PUB / "ads.txt"
    if not ads.exists() or ads.read_text(encoding="utf-8") != "google.com, pub-3132612903788948, DIRECT, f08c47fec0942fa0\n":
        errors.append("ads.txt missing or changed")
    for f in ("robots.txt", "_headers"):
        if not (PUB / f).exists():
            errors.append(f"{f} missing")

    # guide pages (all languages): ad slots, author, FAQ page schema, affiliate disclosure
    guide_count = 0
    for base in [PUB, PUB / "es", PUB / "ja"]:
        for f in sorted((base / "guides").glob("*/index.html")):
            guide_count += 1
            s = f.read_text(encoding="utf-8")
            rel = f.relative_to(PUB)
            if s.count("ADSENSE_IN_ARTICLE_SLOT") < 1:
                errors.append(f"{rel}: missing in-article AdSense slot")
            if s.count("ADSENSE_BELOW_ARTICLE_SLOT") < 1:
                errors.append(f"{rel}: missing below-article AdSense slot")
            if "Mukbob Papa" not in s:
                errors.append(f"{rel}: missing author name")
            if '"@type": "Person"' not in s:
                errors.append(f"{rel}: BlogPosting author is not a Person")
            if '"@type": "FAQPage"' not in s:
                errors.append(f"{rel}: missing FAQPage JSON-LD")
            if "tpk.lv" in s and 'class="affiliate-disclosure-line"' not in s:
                errors.append(f"{rel}: affiliate links without disclosure line")

    # localized sections exist
    for lang in ("es", "ja"):
        prefix = LANGS[lang]["prefix"]
        for slug in (
            ["", "about/", "contact/", "privacy-policy/", "terms/", "affiliate-disclosure/"]
            + [f"category/{c}/" for c in ("transport-maps", "money-tax", "apps-connectivity", "daily-life-culture")]
            + [f"guides/{g}/" for g in (
                "kakaomap-naver-map-english", "tmoney-vs-climate-card", "paying-in-south-korea-foreigner",
                "korean-convenience-store-guide", "incheon-airport-to-seoul-arex-vs-bus",
                "korea-travel-apps-before-you-fly", "papago-translation-app-korea")]
        ):
            target = PUB / (prefix.lstrip("/") + "/" + slug) / "index.html"
            if not target.exists():
                errors.append(f"missing localized page {prefix}/{slug}")

    # search index JSON on each home page has localized posts
    for lang in ("en", "es", "ja"):
        home = PUB / LANGS[lang]["prefix"].lstrip("/") / "index.html" if lang != "en" else PUB / "index.html"
        s = home.read_text(encoding="utf-8")
        m = re.search(r'<script type="application/json" id="search-index">(.*?)</script>', s, re.S)
        if not m:
            errors.append(f"{home.relative_to(PUB)}: missing search index")
        else:
            try:
                idx = json.loads(m.group(1))
                if len(idx) != 7:
                    errors.append(f"{home.relative_to(PUB)}: search index has {len(idx)} entries, expected 7")
                for item in idx:
                    if not item["url"].startswith(LANGS[lang]["prefix"] + "/guides/"):
                        errors.append(f"{home.relative_to(PUB)}: search index URL not localized: {item['url']}")
            except Exception as e:  # noqa: BLE001
                errors.append(f"{home.relative_to(PUB)}: bad search index JSON: {e}")

    # credited photos (batch-1 Wikimedia Commons replacements): every
    # photo-credit line uses the standard form
    #   Photo: <author> / Wikimedia Commons (<licence>), <modifications>
    # with Wikimedia Commons linking to the file page and the licence label
    # linking to the Creative Commons deed; the homepage hero credit sits inside
    # the top-left Bukchon photo card (not below the grid) and no <a> nests in <a>.
    credited = [
        "/assets/images/site/hero-seoul.webp",
        "/assets/images/guides/incheon-airport-to-seoul-arex-vs-bus/01.webp",
        "/assets/images/guides/kakaomap-naver-map-english/cover.webp",
        "/assets/images/guides/korea-travel-apps-before-you-fly/cover.webp",
        "/assets/images/guides/korea-travel-apps-before-you-fly/02.webp",
        "/assets/images/guides/korean-convenience-store-guide/cover.webp",
        "/assets/images/guides/korean-convenience-store-guide/03.webp",
        "/assets/images/guides/papago-translation-app-korea/02.webp",
        "/assets/images/guides/paying-in-south-korea-foreigner/01.webp",
    ]
    credit_re = re.compile(
        r'<span class="photo-credit">(?:Photo|Foto|写真): [^<]+? / '
        r'<a href="https://commons\.wikimedia\.org/[^"]+" target="_blank" rel="noopener">Wikimedia Commons</a> '
        r'\(<a href="https://creativecommons\.org/[^"]+" target="_blank" rel="noopener license">'
        r'(?:CC BY-SA 4\.0|CC BY-SA 2\.0|CC BY 4\.0|CC0)</a>\)(?:, [^<]+)?</span>'
    )
    for f in html_files:
        s = f.read_text(encoding="utf-8")
        rel = f.relative_to(PUB)
        spans = re.findall(r'<span class="photo-credit">.*?</span>', s, re.S)
        for span in spans:
            if not credit_re.fullmatch(span):
                errors.append(f"{rel}: photo-credit not in standard format: {span[:120]!r}")
        for fig in re.findall(r"<figure\b.*?</figure>", s, re.S):
            if any(path + "?v=" in fig for path in credited):
                if 'class="photo-credit"' not in fig:
                    errors.append(f"{rel}: credited photo figure without photo-credit line")
                if "creativecommons.org" not in fig or "commons.wikimedia.org" not in fig:
                    errors.append(f"{rel}: photo credit missing license or source link")
        if rel.as_posix() in ("index.html", "es/index.html", "ja/index.html"):
            if 'class="hero-credit"' not in s or "hero-seoul.webp" not in s:
                errors.append(f"{rel}: missing homepage hero photo credit")
            if "hero-credit-row" in s:
                errors.append(f"{rel}: old .hero-credit-row below the hero grid is still present")
            mcard = re.search(r'<div class="hero-tile hero-tile--full hero-tile--credited">(.*?)</div>', s, re.S)
            if not mcard:
                errors.append(f"{rel}: hero photo card wrapper for the credited Bukchon photo is missing")
            else:
                card = mcard.group(1)
                if "hero-seoul.webp" not in card:
                    errors.append(f"{rel}: credited hero card does not contain hero-seoul.webp")
                if '<p class="hero-credit">' not in card:
                    errors.append(f"{rel}: hero credit is not inside the Bukchon photo card")
                if '<span class="photo-credit">' not in card or "Basile Morin" not in card:
                    errors.append(f"{rel}: hero credit inside the card lacks the Basile Morin credit")
                before, _, after = card.partition('<p class="hero-credit">')
                if before.count("<a ") != 1 or "</a>" not in before:
                    errors.append(f"{rel}: hero card overlay link structure changed unexpectedly")
                if after.count("<a ") != 2:
                    errors.append(f"{rel}: hero credit should link to Wikimedia Commons and the licence (2 links)")
    for path in credited:
        fp = PUB / "assets" / path[len("/assets/"):]
        if not fp.exists():
            errors.append(f"missing credited image {path}")
            continue
        h = hashlib.sha256(fp.read_bytes()).hexdigest()[:8]
        if f"{path}?v={h}" not in all_html:
            errors.append(f"{path}: HTML does not reference current content hash ?v={h}")

    # AREX guide Sources section (EN/ES/JA): new heading, a TOC entry with the
    # matching anchor, one linked "name – page title" per line and the closing
    # "Checked December 2026. Prices and rules can change." sentence.
    sources_expect = {
        "": {"heading": "Sources", "sentence": "Checked December 2026. Prices and rules can change.", "links": 5,
             "old": "Sources and how we checked"},
        "es": {"heading": "Fuentes", "sentence": "Comprobado en diciembre de 2026. Los precios y las normas pueden cambiar.", "links": 5,
               "old": "Fuentes y cómo lo comprobamos"},
        "ja": {"heading": "出典", "sentence": "2026年12月確認。料金やルールは変わる場合があります。", "links": 5,
               "old": "出典と確認方法"},
    }
    for prefix, exp in sources_expect.items():
        sp = PUB / ((prefix + "/") if prefix else "") / "guides" / "incheon-airport-to-seoul-arex-vs-bus" / "index.html"
        rel2 = sp.relative_to(PUB)
        s2 = sp.read_text(encoding="utf-8")
        mh = re.search(r'<h2 id="([^"]+)">' + re.escape(exp["heading"]) + r'</h2>', s2)
        if not mh:
            errors.append(f"{rel2}: Sources heading '{exp['heading']}' missing")
            continue
        hid = mh.group(1)
        if f'href="#{hid}">{exp["heading"]}</a>' not in s2:
            errors.append(f"{rel2}: TOC link for '{exp['heading']}' missing or anchor mismatch (#{hid})")
        if exp["old"] in s2:
            errors.append(f"{rel2}: old Sources heading '{exp['old']}' is still present")
        block = s2[mh.end():]
        for cut in ("<h2", "</article>"):
            pos = block.find(cut)
            if pos != -1:
                block = block[:pos]
        ul = re.search(r'<ul>(.*?)</ul>', block, re.S)
        if not ul:
            errors.append(f"{rel2}: Sources list missing")
        else:
            items = re.findall(r'<li>(.*?)</li>', ul.group(1), re.S)
            if len(items) < exp["links"]:
                errors.append(f"{rel2}: Sources list has {len(items)} links, expected >= {exp['links']}")
            for it in items:
                if not re.fullmatch(r'<a href="https://[^"]+" target="_blank" rel="noopener">[^<]+</a>', it):
                    errors.append(f"{rel2}: Sources line is not a single linked name – page title: {it[:90]!r}")
            for need_host in ("airportrailroad.com", "airportlimousine.co.kr", "airport.kr", "english.seoul.go.kr"):
                if need_host not in ul.group(1):
                    errors.append(f"{rel2}: Sources list missing link to {need_host}")
        if exp["sentence"] not in block:
            errors.append(f"{rel2}: Sources closing sentence missing ({exp['sentence']!r})")

    # CSS hooks
    css = (PUB / "assets/styles.css").read_text(encoding="utf-8")
    for cls in [
        ".cta-box", ".cta-eyebrow", ".cta-title", ".cta-text", ".cta-actions", ".cta-btn",
        ".cta-btn--ghost", ".cta-note", ".pick-grid", ".pick-card", ".pick-name", ".pick-desc",
        ".pick-link", ".affiliate-disclosure-line", ".author-box", ".callout", ".table-wrap",
        ".checklist", ".prose-figure", ".chip", ".lang-switch",
        ".photo-credit", ".hero-credit", ".hero-tile-link",
    ]:
        if cls not in css:
            errors.append(f"styles.css missing {cls}")

    webps = sorted((PUB / "assets/images").rglob("*.webp"))
    for w in webps:
        path = f"/assets/images/{w.relative_to(PUB / 'assets/images').as_posix()}"
        if path not in all_html:
            errors.append(f"unused image: {path}")

    total_kb = sum(w.stat().st_size for w in webps) / 1024
    print(f"html: {len(html_files)}  guides: {guide_count}  hreflang-checked: {checked_alt}  webp: {len(webps)} ({total_kb:.1f} KB)")
    if errors:
        print(f"FAIL ({len(errors)}):")
        for e in errors:
            print(" -", e)
        return 1
    print("OK: links, images, JSON-LD, XML, AdSense, Drive, affiliate rel, hreflang, canonical, switcher, sitemap and CSS hooks all pass")
    return 0


if __name__ == "__main__":
    sys.exit(main())
