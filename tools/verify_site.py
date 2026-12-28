#!/usr/bin/env python3
"""Quick post-build sanity checks for Korea Pocket Guide.

Checks local links/images, JSON-LD, XML feeds, AdSense tags, required footer
links, figure captions, image dimensions and CSS hook classes.
Run after `python3 build.py --clean`:
    python3 tools/verify_site.py
"""
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
PUB = ROOT / "public"


class Parser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs = []
        self.imgs = []
        self.counts = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("a", "link", "script"):
            u = a.get("href") or a.get("src")
            if u:
                self.refs.append((tag, u))
        if tag == "img":
            self.imgs.append(a)
        self.counts[tag] = self.counts.get(tag, 0) + 1

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)


def main():
    errors = []
    html_files = sorted(PUB.rglob("*.html"))
    all_html = ""
    for f in html_files:
        s = f.read_text(encoding="utf-8")
        all_html += s
        rel = f.relative_to(PUB)
        p = Parser()
        p.feed(s)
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
        for m in re.finditer(r'<script type="application/ld\+json">\s*(.*?)\s*</script>', s, re.S):
            try:
                json.loads(m.group(1))
            except Exception as e:  # noqa: BLE001
                errors.append(f"{rel}: invalid JSON-LD: {e}")
        if 'name="google-adsense-account" content="ca-pub-3132612903788948"' not in s:
            errors.append(f"{rel}: missing AdSense meta tag")
        if "adsbygoogle.js?client=ca-pub-3132612903788948" not in s:
            errors.append(f"{rel}: missing AdSense loader script")
        for req in ["/about/", "/contact/", "/privacy-policy/", "/terms/", "/affiliate-disclosure/", "/rss.xml"]:
            if f'href="{req}"' not in s:
                errors.append(f"{rel}: missing link {req}")
        if s.count("<figure") != s.count("<figcaption"):
            errors.append(f"{rel}: figure/figcaption mismatch")
        if s.count("<figure") != s.count("</figure>"):
            errors.append(f"{rel}: unclosed <figure>")
        if "Korea Pocket Guide Editorial" in s:
            errors.append(f"{rel}: stale byline 'Korea Pocket Guide Editorial'")

    for x in ("sitemap.xml", "rss.xml"):
        try:
            ET.parse(PUB / x)
        except Exception as e:  # noqa: BLE001
            errors.append(f"{x}: XML error {e}")

    ads = PUB / "ads.txt"
    if not ads.exists() or ads.read_text(encoding="utf-8") != "google.com, pub-3132612903788948, DIRECT, f08c47fec0942fa0\n":
        errors.append("ads.txt missing or changed")
    for f in ("robots.txt", "_headers"):
        if not (PUB / f).exists():
            errors.append(f"{f} missing")

    for f in sorted((PUB / "guides").glob("*/index.html")):
        s = f.read_text(encoding="utf-8")
        if s.count("ADSENSE_IN_ARTICLE_SLOT") < 1:
            errors.append(f"{f.parent.name}: missing in-article AdSense slot")
        if s.count("ADSENSE_BELOW_ARTICLE_SLOT") < 1:
            errors.append(f"{f.parent.name}: missing below-article AdSense slot")
        if "Mukbob Papa" not in s:
            errors.append(f"{f.parent.name}: missing author name")
        if '"@type": "Person"' not in s:
            errors.append(f"{f.parent.name}: BlogPosting author is not a Person")

    css = (PUB / "assets/styles.css").read_text(encoding="utf-8")
    for cls in [
        ".cta-box", ".cta-eyebrow", ".cta-title", ".cta-text", ".cta-actions", ".cta-btn",
        ".cta-btn--ghost", ".cta-note", ".pick-grid", ".pick-card", ".pick-name", ".pick-desc",
        ".pick-link", ".affiliate-disclosure-line", ".author-box", ".callout", ".table-wrap",
        ".checklist", ".prose-figure", ".chip",
    ]:
        if cls not in css:
            errors.append(f"styles.css missing {cls}")

    webps = sorted((PUB / "assets/images").rglob("*.webp"))
    for w in webps:
        path = f"/assets/images/{w.relative_to(PUB / 'assets/images').as_posix()}"
        if path not in all_html:
            errors.append(f"unused image: {path}")

    total_kb = sum(w.stat().st_size for w in webps) / 1024
    print(f"html: {len(html_files)}  webp: {len(webps)} ({total_kb:.1f} KB)")
    if errors:
        print(f"FAIL ({len(errors)}):")
        for e in errors:
            print(" -", e)
        return 1
    print("OK: links, images, JSON-LD, XML, AdSense, slots and CSS hooks all pass")
    return 0


if __name__ == "__main__":
    sys.exit(main())
