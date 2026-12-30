#!/usr/bin/env python3
"""
Korea Pocket Guide - static site builder.

Usage:
    python3 build.py            # rebuild ./public from ./content + ./static
    python3 build.py --clean    # remove ./public first, then rebuild

Pure Python standard library. No pip installs, no frameworks, no build service.
Templates and Markdown rendering live in this single file so the whole site
can be rebuilt anywhere in well under a second.
"""
from __future__ import annotations

import hashlib
import html
import json
import re
import shutil
import sys
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CONTENT = ROOT / "content"
STATIC = ROOT / "static"
PUBLIC = ROOT / "public"

SITE = {
    "name": "Korea Pocket Guide",
    "url": "https://koreapocketguide.com",
    "tagline": "Practical English guides for traveling and living in South Korea \u2014 transport, money, apps, everyday tips.",
    "description": (
        "Practical English guides for traveling and living in South Korea \u2014 transport, money, "
        "apps, everyday tips. Written in Seoul, checked against official sources."
    ),
    "email": "mukbobjoo@gmail.com",
    "locale": "en_US",
    "build_date": "2026-12-28",
}

KST = timezone(timedelta(hours=9))

# Byline / author box. The avatar is a placeholder cafe still until a real photo is swapped in.
AUTHOR = {
    "name": "Mukbob Papa",
    "role": "Seoul Local \u00b7 Dad & Guide",
    "bio": (
        "Living in Seoul as a local dad and writing down the honest, everyday Korea tips I wish "
        "every first-time visitor had \u2014 from surviving subway transfers to finding the best "
        "convenience-store snacks."
    ),
    "avatar": "/assets/images/site/author-avatar.webp",
    "url": "/about/",
}

HERO_IMAGE = "/assets/images/site/hero-seoul.webp"
HERO_IMAGE_ALT = (
    "A quiet hanok-lined lane in Seoul on an overcast autumn afternoon, with Namsan Tower "
    "rising in the distance"
)
HERO_CAPTION = (
    "An overcast autumn afternoon on a hanok-lined lane in Seoul, with Namsan Tower rising behind the rooftops."
)

CATEGORIES = [
    {
        "slug": "transport-maps",
        "name": "Transport & Maps",
        "blurb": "Airport transfers, subway and bus basics, transit cards and the map apps that actually work in Korea.",
        "desc": (
            "How to get from the airport into Seoul, which transit card pays off for your trip, "
            "and how to navigate with Naver Map and KakaoMap in English."
        ),
        "image": "/assets/images/guides/incheon-airport-to-seoul-arex-vs-bus/cover.webp",
        "image_alt": "An airport express train waiting at the platform at Incheon Airport",
    },
    {
        "slug": "money-tax",
        "name": "Money & Tax",
        "blurb": "Cards, cash, prepaid cards, ATMs, tax refunds and the money rules visitors learn the hard way.",
        "desc": (
            "Paying in Korea without surprises: foreign cards, cash, WOWPASS, ATMs, tipping "
            "and how to claim your VAT refund before you fly home."
        ),
        "image": "/assets/images/guides/paying-in-south-korea-foreigner/cover.webp",
        "image_alt": "A hand tapping a card on a cafe payment terminal beside a cup of coffee",
    },
    {
        "slug": "apps-connectivity",
        "name": "Apps & Connectivity",
        "blurb": "Kakao, Naver, maps, taxis, SIMs and the apps worth installing before you land.",
        "desc": (
            "The apps that make Korea click \u2014 starting with the two map apps every visitor "
            "should install before boarding the plane."
        ),
        "image": "/assets/images/guides/kakaomap-naver-map-english/cover.webp",
        "image_alt": "A traveler checking a map on her phone on a busy Seoul street corner",
    },
    {
        "slug": "daily-life-culture",
        "name": "Daily Life & Culture",
        "blurb": "Convenience stores, caf\u00e9s, etiquette and everyday habits that make Korea make sense.",
        "desc": (
            "Everyday life in Korea, explained for newcomers: convenience stores, food, "
            "small social rules and the habits locals don't even notice anymore."
        ),
        "image": "/assets/images/guides/korean-convenience-store-guide/cover.webp",
        "image_alt": "Shelves of snacks and instant ramyeon inside a Korean convenience store",
    },
]
CAT_BY_SLUG = {c["slug"]: c for c in CATEGORIES}

SITE_WIDE_OG = "/assets/og/og-default.png"

# Google AdSense (kodrenaline@gmail.com). Site ownership verification uses the
# google-adsense-account meta tag; the async script is the standard AdSense loader.
ADSENSE_CLIENT = "ca-pub-3132612903788948"
HEAD_ADSENSE_SLOT = (
    f'<meta name="google-adsense-account" content="{ADSENSE_CLIENT}">\n'
    f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={ADSENSE_CLIENT}" crossorigin="anonymous"></script>'
)
ADS_TXT = f"google.com, pub-3132612903788948, DIRECT, f08c47fec0942fa0\n"

# Travelpayouts Drive (account: kodrenaline@gmail.com via Google, partner ID 627177).
# Manual install snippet from app.travelpayouts.com onboarding: confirms site
# ownership and lets Drive place Travelpayouts affiliate offers on the site.
TRAVELPAYOUTS_DRIVE_SLOT = """<script nowprocket data-noptimize="1" data-cfasync="false" data-wpfc-render="false" seraph-accel-crit="1" data-no-defer="1" data-cmp-ab="2">
  (function () {
      var script = document.createElement("script");
      script.async = 1;
      script.setAttribute("data-cmp-ab","2");
      script.src = 'https://emrldtp.cc/NjI3MTc3.js?t=627177';
      document.head.appendChild(script);
  })();
</script>"""
GOOGLE_FONTS_SLOT = """<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@500;600;700;800&display=swap">"""

SEARCH_ICON_SVG = (
    '<svg viewBox="0 0 24 24" width="21" height="21" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'
    '<circle cx="11" cy="11" r="7"></circle><path d="m20 20-3.6-3.6"></path></svg>'
)
IN_ARTICLE_ADSENSE_SLOT = (
    "<!-- ADSENSE_IN_ARTICLE_SLOT: replace this comment with an AdSense responsive display unit after approval. -->"
)
BELOW_ARTICLE_ADSENSE_SLOT = (
    "<!-- ADSENSE_BELOW_ARTICLE_SLOT: replace this comment with an AdSense unit after approval. -->"
)


# --------------------------------------------------------------------------
# Small utilities
# --------------------------------------------------------------------------
def asset_url(rel: str) -> str:
    """Static asset URL with a content hash so browsers pick up redesigns at once."""
    path = STATIC / rel
    try:
        v = hashlib.sha256(path.read_bytes()).hexdigest()[:8]
    except OSError:
        v = SITE["build_date"].replace("-", "")
    return f"/assets/{rel}?v={v}"


def img_url(src: str) -> str:
    """Image URL with a content hash so swapped photos bypass the 24h asset cache."""
    if src.startswith("/assets/images/"):
        path = STATIC / src[len("/assets/"):]
        try:
            v = hashlib.sha256(path.read_bytes()).hexdigest()[:8]
            return f"{src}?v={v}"
        except OSError:
            return src
    return src


def esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def slugify(s: str) -> str:
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s).lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "section"


def strip_md(text: str) -> str:
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = text.replace("**", "").replace("*", "")
    return text.strip()


def pretty_date(iso: str) -> str:
    d = datetime.strptime(iso[:10], "%Y-%m-%d")
    return f"{d.strftime('%B')} {d.day}, {d.year}"


def iso_datetime(iso: str, hour: int = 9) -> str:
    return f"{iso[:10]}T{hour:02d}:00:00+09:00"


def asset_path(src: str):
    """Map a site path like /assets/images/x.webp to the file under static/."""
    if src.startswith("/assets/"):
        p = STATIC / src[len("/assets/"):]
        if p.is_file():
            return p
    return None


def image_size(src: str):
    """Read (width, height) from the header of a WebP file using only the stdlib."""
    p = asset_path(src)
    if p is None:
        return None
    try:
        with p.open("rb") as fh:
            head = fh.read(40)
    except OSError:
        return None
    if len(head) < 30 or head[:4] != b"RIFF" or head[8:12] != b"WEBP":
        return None
    chunk = head[12:16]
    try:
        if chunk == b"VP8 ":
            w = int.from_bytes(head[26:28], "little") & 0x3FFF
            h = int.from_bytes(head[28:30], "little") & 0x3FFF
            return (w, h) if w and h else None
        if chunk == b"VP8L":
            bits = int.from_bytes(head[21:25], "little")
            return ((bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1)
        if chunk == b"VP8X":
            w = int.from_bytes(head[24:27], "little") + 1
            h = int.from_bytes(head[27:30], "little") + 1
            return (w, h)
    except IndexError:
        return None
    return None


def dim_attrs(src: str) -> str:
    size = image_size(src)
    if not size:
        return ""
    return f' width="{size[0]}" height="{size[1]}"'


def figure_html(alt: str, src: str, caption: str = "", *, css_class: str = "prose-figure",
                loading: str = "lazy", fetchpriority: str = "") -> str:
    cap = caption or alt
    alt_attr = alt or cap
    extra = f' fetchpriority="{fetchpriority}"' if fetchpriority else ""
    figcap = f'<figcaption>{inline(cap)}</figcaption>' if cap else ""
    return (
        f'<figure class="{css_class}">'
        f'<img src="{esc(img_url(src))}" alt="{esc(alt_attr)}"{dim_attrs(src)} loading="{loading}" decoding="async"{extra}>'
        f'{figcap}</figure>'
    )


def jsonld_script(data) -> str:
    raw = json.dumps(data, ensure_ascii=False, indent=2).replace("</", "<\\/")
    return f'<script type="application/ld+json">\n{raw}\n</script>'


def count_words(md: str) -> int:
    text = re.sub(r"```.*?```", " ", md, flags=re.S)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"[#*_>`|~]", " ", text)
    words = re.findall(r"[A-Za-z0-9]+(?:[\u2019'\-][A-Za-z0-9]+)*", text)
    return len(words)


# --------------------------------------------------------------------------
# Front matter + Markdown (a deliberately small, predictable subset)
# --------------------------------------------------------------------------
def parse_front_matter(text: str):
    lines = text.replace("\r\n", "\n").split("\n")
    if not lines or lines[0].strip() != "---":
        return {}, text
    meta_lines = []
    i = 1
    while i < len(lines) and lines[i].strip() != "---":
        meta_lines.append(lines[i])
        i += 1
    body = "\n".join(lines[i + 1:]).strip() + "\n"
    meta = {}
    for line in meta_lines:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        k = k.strip()
        v = v.strip()
        if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
            v = v[1:-1]
        if v.lower() in ("true", "false"):
            meta[k] = v.lower() == "true"
        else:
            meta[k] = v
    return meta, body


def inline(text: str) -> str:
    t = html.escape(text, quote=False)
    codes: list[str] = []

    def stash(m):
        codes.append(m.group(1))
        return f"\x00{len(codes) - 1}\x00"

    t = re.sub(r"`([^`]+)`", stash, t)

    def link(m):
        label, url = m.group(1), m.group(2)
        url_esc = html.escape(url, quote=True)
        attrs = ""
        if re.match(r"^https?://", url):
            attrs = ' target="_blank" rel="noopener"'
        return f'<a href="{url_esc}"{attrs}>{label}</a>'

    t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<em>\1</em>", t)

    def unstash(m):
        return f"<code>{codes[int(m.group(1))]}</code>"

    t = re.sub(r"\x00(\d+)\x00", unstash, t)
    return t


HEADING_RE = re.compile(r"^(#{1,4})\s+(.+?)\s*#*\s*$")
UL_RE = re.compile(r"^[-*+]\s+")
OL_RE = re.compile(r"^\d+[.)]\s+")
# Standalone image line: ![alt text](/assets/images/photo.webp "Optional caption")
IMG_RE = re.compile(r'^!\[([^\]]*)\]\(([^)\s]+)(?:\s+["\u201c\u201d]([^"\u201c\u201d]*)["\u201c\u201d])?\)\s*$')


def split_row(line: str):
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    cells = re.split(r"(?<!\\)\|", line)
    return [c.strip().replace("\\|", "|") for c in cells]


def render_table(header, aligns, rows) -> str:
    def cell(tag, text, idx):
        align = aligns[idx] if idx < len(aligns) else ""
        style = f' style="text-align:{align}"' if align else ""
        scope = ' scope="col"' if tag == "th" else ""
        return f"<{tag}{scope}{style}>{inline(text)}</{tag}>"

    thead = "<tr>" + "".join(cell("th", c, i) for i, c in enumerate(header)) + "</tr>"
    tbody_rows = []
    for r in rows:
        r = r + [""] * (len(header) - len(r))
        tbody_rows.append("<tr>" + "".join(cell("td", c, i) for i, c in enumerate(r[:len(header)])) + "</tr>")
    tbody = "".join(tbody_rows)
    return (
        '<div class="table-wrap"><table><thead>' + thead + "</thead>"
        "<tbody>" + tbody + "</tbody></table></div>"
    )


def parse_list(lines, i):
    n = len(lines)
    ordered = bool(OL_RE.match(lines[i].strip()))
    pattern = OL_RE if ordered else UL_RE
    items = []  # [text, task_state or None]
    while i < n:
        s = lines[i].strip()
        if not s:
            nxt = lines[i + 1].strip() if i + 1 < n else ""
            if nxt and pattern.match(nxt):
                i += 1
                continue
            break
        m = pattern.match(s)
        if m:
            text = s[m.end():].strip()
            task = None
            tm = re.match(r"^\[([ xX])\]\s*(.*)$", text)
            if tm:
                task = tm.group(1).lower() == "x"
                text = tm.group(2)
            items.append([text, task])
            i += 1
        elif items and lines[i].startswith((" ", "\t")):
            items[-1][0] += " " + s
            i += 1
        else:
            break
    if items and all(t is not None for _, t in items):
        lis = []
        for text, done in items:
            cls = "task task--done" if done else "task"
            lis.append(f'<li class="{cls}">{inline(text)}</li>')
        return '<ul class="checklist">' + "".join(lis) + "</ul>", i
    tag = "ol" if ordered else "ul"
    lis = "".join(f"<li>{inline(t)}</li>" for t, _ in items)
    return f"<{tag}>{lis}</{tag}>", i


def render_markdown(md: str):
    lines = md.replace("\r\n", "\n").split("\n")
    out: list[str] = []
    headings: list[tuple[int, str, str]] = []
    used: dict[str, int] = {}
    para: list[str] = []
    i = 0
    n = len(lines)

    def make_id(text: str) -> str:
        base = slugify(strip_md(text))
        cnt = used.get(base, 0)
        used[base] = cnt + 1
        return base if cnt == 0 else f"{base}-{cnt + 1}"

    def flush_para():
        nonlocal para
        if para:
            out.append(f"<p>{inline(' '.join(x.strip() for x in para))}</p>")
            para = []

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            flush_para()
            i += 1
            continue

        if stripped.startswith("```"):
            flush_para()
            i += 1
            buf = []
            while i < n and not lines[i].strip().startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1
            out.append("<pre><code>" + html.escape("\n".join(buf)) + "</code></pre>")
            continue

        # Raw HTML passthrough for hand-built components (CTA boxes, disclosure
        # lines). Lines between <!--html--> and <!--/html--> are emitted as-is.
        if stripped == "<!--html-->":
            flush_para()
            i += 1
            buf = []
            while i < n and lines[i].strip() != "<!--/html-->":
                buf.append(lines[i])
                i += 1
            i += 1
            out.append("\n".join(buf))
            continue

        im = IMG_RE.match(stripped)
        if im:
            flush_para()
            out.append(figure_html(im.group(1), im.group(2), im.group(3) or ""))
            i += 1
            continue

        m = HEADING_RE.match(stripped)
        if m:
            flush_para()
            level = len(m.group(1))
            text = m.group(2)
            hid = make_id(text)
            if level >= 2:
                headings.append((level, hid, strip_md(text)))
            out.append(f'<h{level} id="{hid}">{inline(text)}</h{level}>')
            i += 1
            continue

        if re.match(r"^(?:-{3,}|\*{3,}|_{3,})\s*$", stripped):
            flush_para()
            out.append("<hr>")
            i += 1
            continue

        if stripped.startswith("|") and i + 1 < n and re.match(r"^\|?\s*:?-{2,}", lines[i + 1].strip()):
            flush_para()
            header = split_row(stripped)
            sep = split_row(lines[i + 1].strip())
            aligns = []
            for s in sep:
                s = s.strip()
                if s.startswith(":") and s.endswith(":"):
                    aligns.append("center")
                elif s.endswith(":"):
                    aligns.append("right")
                else:
                    aligns.append("")
            i += 2
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                rows.append(split_row(lines[i].strip()))
                i += 1
            out.append(render_table(header, aligns, rows))
            continue

        if stripped.startswith(">"):
            flush_para()
            buf = []
            while i < n and lines[i].strip().startswith(">"):
                buf.append(re.sub(r"^>\s?", "", lines[i].strip()))
                i += 1
            paras, cur = [], []
            for b in buf:
                if b.strip():
                    cur.append(b.strip())
                elif cur:
                    paras.append(" ".join(cur))
                    cur = []
            if cur:
                paras.append(" ".join(cur))
            inner = "".join(f"<p>{inline(p)}</p>" for p in paras)
            out.append(f'<div class="callout">{inner}</div>')
            continue

        if UL_RE.match(stripped) or OL_RE.match(stripped):
            flush_para()
            list_html, i = parse_list(lines, i)
            out.append(list_html)
            continue

        para.append(line)
        i += 1

    flush_para()
    return "\n".join(out), headings


# --------------------------------------------------------------------------
# Content loading
# --------------------------------------------------------------------------
def load_posts():
    posts = []
    for path in sorted((CONTENT / "posts").glob("*.md")):
        meta, body = parse_front_matter(path.read_text(encoding="utf-8"))
        slug = str(meta.get("slug") or path.stem).strip()
        cat = str(meta.get("category", "")).strip()
        if cat not in CAT_BY_SLUG:
            raise SystemExit(f"[build] {path.name}: unknown category '{cat}'")
        views, headings = render_markdown(body)
        words = len(html.unescape(re.sub(r"<[^>]+>", " ", views)).split())
        post = {
            "slug": slug,
            "title": str(meta["title"]),
            "description": str(meta["description"]),
            "date": str(meta.get("date", SITE["build_date"])),
            "updated": str(meta.get("updated", meta.get("date", SITE["build_date"]))),
            "category": cat,
            "category_slug": cat,
            "category_name": CAT_BY_SLUG[cat]["name"],
            "keywords": str(meta.get("keywords", "")),
            "og": str(meta.get("og") or f"/assets/og/{slug}.png"),
            "cover": str(meta.get("cover") or ""),
            "cover_alt": str(meta.get("cover_alt") or meta["title"]),
            "cover_caption": str(meta.get("cover_caption") or ""),
            "body": views,
            "headings": headings,
            "words": words,
            "read_min": max(1, round(words / 220)),
            "url": f"/guides/{slug}/",
            "abs_url": SITE["url"] + f"/guides/{slug}/",
            "source_file": path.name,
        }
        posts.append(post)
    posts.sort(key=lambda p: (p["date"], p["slug"]), reverse=True)
    if len({p["slug"] for p in posts}) != len(posts):
        raise SystemExit("[build] duplicate post slug found")
    return posts


def load_pages():
    pages = []
    for path in sorted((CONTENT / "pages").glob("*.md")):
        meta, body = parse_front_matter(path.read_text(encoding="utf-8"))
        slug = str(meta.get("slug") or path.stem).strip()
        views, headings = render_markdown(body)
        pages.append({
            "slug": slug,
            "title": str(meta["title"]),
            "description": str(meta["description"]),
            "updated": str(meta.get("updated", SITE["build_date"])),
            "body": views,
            "url": f"/{slug}/",
            "abs_url": SITE["url"] + f"/{slug}/",
            "source_file": path.name,
        })
    return pages


# --------------------------------------------------------------------------
# Shared layout pieces
# --------------------------------------------------------------------------
def nav_html(current_path: str = "") -> str:
    links = []
    for c in CATEGORIES:
        href = f"/category/{c['slug']}/"
        cur = ' aria-current="page"' if current_path == href else ""
        links.append(f'<a href="{href}"{cur}>{esc(c["name"])}</a>')
    return "\n        ".join(links)


def header_html(current_path: str = "") -> str:
    about_cur = ' aria-current="page"' if current_path == "/about/" else ""
    return f"""<a class="skip-link" href="#main">Skip to content</a>
  <header class="site-header">
    <div class="wrap header-inner">
      <a class="brand" href="/" aria-label="Korea Pocket Guide home">
        <img class="brand-mark" src="{asset_url('logo.svg')}" alt="" width="36" height="36">
        <span class="brand-text">Korea Pocket Guide</span>
      </a>
      <nav class="site-nav" aria-label="Primary">
        {nav_html(current_path)}
      </nav>
      <div class="header-actions">
        <a class="header-search" href="/#hero-search" data-header-search aria-label="Search guides">{SEARCH_ICON_SVG}</a>
        <a class="nav-cta" href="/about/"{about_cur}>About</a>
      </div>
    </div>
  </header>"""


def footer_html() -> str:
    cat_links = "".join(
        f'<li><a href="/category/{c["slug"]}/">{esc(c["name"])}</a></li>' for c in CATEGORIES
    )
    return f"""<footer class="site-footer">
    <div class="wrap footer-grid">
      <div class="footer-about">
        <p class="footer-brand">Korea Pocket Guide</p>
        <p>{esc(SITE["tagline"])}</p>
        <p class="footer-byline">Written in Seoul by <a href="/about/">{esc(AUTHOR["name"])}</a> &middot; {esc(AUTHOR["role"])}</p>
      </div>
      <div>
        <h2 class="footer-heading">Guides</h2>
        <ul class="footer-list">{cat_links}</ul>
      </div>
      <div>
        <h2 class="footer-heading">Site</h2>
        <ul class="footer-list">
          <li><a href="/about/">About</a></li>
          <li><a href="/contact/">Contact</a></li>
          <li><a href="/privacy-policy/">Privacy Policy</a></li>
          <li><a href="/terms/">Terms of Use</a></li>
          <li><a href="/affiliate-disclosure/">Affiliate Disclosure</a></li>
          <li><a href="/rss.xml">RSS Feed</a></li>
        </ul>
      </div>
    </div>
    <div class="wrap footer-bottom">
      <p>&copy; 2026 Korea Pocket Guide. Independent guide, not affiliated with any government, airport, transit operator or brand mentioned. Details such as fares and hours change; confirm with official sources before you travel. <a href="/about/">About this site</a> &middot; <a href="/privacy-policy/">Privacy</a> &middot; <a href="/terms/">Terms</a> &middot; <a href="/affiliate-disclosure/">Affiliate Disclosure</a></p>
    </div>
  </footer>"""


def page_shell(
    *,
    path: str,
    title: str,
    description: str,
    body: str,
    jsonld=None,
    og_type: str = "website",
    og_image: str = SITE_WIDE_OG,
    og_image_alt: str = "",
    noindex: bool = False,
    published: str | None = None,
    modified: str | None = None,
    section: str | None = None,
    article_tags: list[str] | None = None,
    body_class: str = "",
) -> str:
    canonical = SITE["url"] + path if path else SITE["url"] + "/"
    full_title = f"{title} | {SITE['name']}" if title != SITE["name"] else f"{SITE['name']} \u2014 {SITE['tagline'][:70]}"
    og_img_abs = SITE["url"] + og_image
    og_img_alt = og_image_alt or title
    robots = "noindex, follow" if noindex else "index, follow, max-image-preview:large, max-snippet:-1"
    og_extras = ""
    if og_type == "article":
        if published:
            og_extras += f'\n<meta property="article:published_time" content="{esc(iso_datetime(published))}">'
        if modified:
            og_extras += f'\n<meta property="article:modified_time" content="{esc(iso_datetime(modified))}">'
        if section:
            og_extras += f'\n<meta property="article:section" content="{esc(section)}">'
        for tag in article_tags or []:
            og_extras += f'\n<meta property="article:tag" content="{esc(tag)}">'
    canonical_tag = f'\n<link rel="canonical" href="{esc(canonical)}">' if not noindex else ""
    ld = jsonld_script(jsonld) if jsonld else ""
    header = header_html(path)
    footer = footer_html()
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(description)}">
<meta name="robots" content="{robots}">{canonical_tag}
<meta name="theme-color" content="#0F172A">
<meta property="og:site_name" content="{esc(SITE['name'])}">
<meta property="og:locale" content="en_US">
<meta property="og:type" content="{og_type}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{esc(canonical)}">
<meta property="og:image" content="{esc(og_img_abs)}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{esc(og_img_alt)}">{og_extras}
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(description)}">
<meta name="twitter:image" content="{esc(og_img_abs)}">
<link rel="icon" href="{asset_url('favicon.svg')}" type="image/svg+xml">
{GOOGLE_FONTS_SLOT}
<link rel="stylesheet" href="{asset_url('styles.css')}">
<link rel="alternate" type="application/rss+xml" title="{esc(SITE['name'])} RSS" href="/rss.xml">
{HEAD_ADSENSE_SLOT}
{TRAVELPAYOUTS_DRIVE_SLOT}
{ld}
</head>
<body class="{body_class}">
  {header}
  <main id="main">
{body}
  </main>
  {footer}
</body>
</html>
"""


# --------------------------------------------------------------------------
# Cards, breadcrumbs and schema helpers
# --------------------------------------------------------------------------
def category_chip(slug: str, name: str) -> str:
    return f'<span class="chip chip--{esc(slug)}">{esc(name)}</span>'


def post_card(p, heading_tag="h3", featured=False) -> str:
    cls = "card card--feature" if featured else "card"
    media = ""
    if p.get("cover"):
        media = (
            f'\n        <a class="card-media" href="{p["url"]}" tabindex="-1" aria-hidden="true">'
            f'<img src="{esc(img_url(p["cover"]))}" alt=""{dim_attrs(p["cover"])} loading="lazy" decoding="async"></a>'
        )
    body_open = '\n        <div class="card-body">' if media else '\n        <div class="card-body">'
    tag_slug = p.get("category_slug") or p.get("category") or ""
    return f"""<article class="{cls}">{media}{body_open}
          <p class="card-tag">{category_chip(tag_slug, p['category_name'])}</p>
          <{heading_tag} class="card-title"><a href="{p['url']}">{esc(p['title'])}</a></{heading_tag}>
          <p class="card-desc">{esc(p['description'])}</p>
          <p class="card-meta"><time datetime="{p['updated']}">{pretty_date(p['updated'])}</time> &middot; {p['read_min']} min read</p>
        </div>
      </article>"""


def author_box_html(extra_class: str = "", heading_tag: str = "p") -> str:
    cls = f"author-box {extra_class}".strip()
    return f"""<div class="{cls}">
          <img class="author-avatar" src="{AUTHOR['avatar']}" alt="{esc(AUTHOR['name'])}" width="84" height="84" loading="lazy" decoding="async">
          <div class="author-body">
            <{heading_tag} class="author-name">{esc(AUTHOR['name'])}</{heading_tag}>
            <p class="author-role">{esc(AUTHOR['role'])}</p>
            <p class="author-bio">{esc(AUTHOR['bio'])}</p>
            <p class="author-more"><a href="{AUTHOR['url']}">About {esc(AUTHOR['name'])} &rarr;</a></p>
          </div>
        </div>"""


def breadcrumb_html(items) -> str:
    parts = []
    for i, (name, url) in enumerate(items):
        if i == len(items) - 1 or not url:
            parts.append(f'<span aria-current="page">{esc(name)}</span>')
        else:
            parts.append(f'<a href="{url}">{esc(name)}</a>')
    return '<nav class="breadcrumb" aria-label="Breadcrumb">' + '<span class="sep" aria-hidden="true">/</span>'.join(parts) + "</nav>"


def breadcrumb_schema(items):
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": name, "item": SITE["url"] + url}
            for i, (name, url) in enumerate(items)
        ],
    }


def organization_ref():
    return {
        "@type": "Organization",
        "name": SITE["name"],
        "url": SITE["url"] + "/",
        "logo": {"@type": "ImageObject", "url": SITE["url"] + "/assets/logo-512.png", "width": 512, "height": 512},
        "email": SITE["email"],
    }


def extract_faq(body_html: str):
    """Pull Q/A pairs from the FAQ section (h2 mentioning FAQ / Frequently Asked, with h3 questions)."""
    m = re.search(r"<h2[^>]*>(?:(?!</h2>).)*(?:FAQ|Frequently Asked)(?:(?!</h2>).)*</h2>(.*?)(?=<h2\b|\Z)", body_html, re.S | re.I)
    if not m:
        return []
    section = m.group(1)
    qas = re.findall(r"<h3[^>]*>(.*?)</h3>\s*(.*?)(?=<h3\b|\Z)", section, re.S)
    out = []
    for q, a in qas:
        q_plain = html.unescape(re.sub(r"<[^>]+>", "", q)).strip()
        a_plain = html.unescape(re.sub(r"<[^>]+>", " ", a))
        a_plain = re.sub(r"\s+", " ", a_plain).strip()
        if q_plain and a_plain:
            out.append((q_plain, a_plain))
    return out


def faq_schema(qas):
    return {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
            for q, a in qas
        ],
    }


# --------------------------------------------------------------------------
# Affiliate CTA components (ready for Travelpayouts / Klook / Agoda / Trip.com /
# GetYourGuide / Airalo and similar partners).
#
# NOTHING here is called by the current pages: there are no partner IDs yet and
# this site must never render a fake affiliate link. When a real affiliate URL
# is available, call these helpers from a post or insert the equivalent HTML
# shown in README.md. Every affiliate link carries rel="sponsored nofollow noopener".
# --------------------------------------------------------------------------
def affiliate_link(url: str, label: str, css_class: str = "cta-btn") -> str:
    """Return an affiliate anchor with the required rel attributes and new-tab target."""
    if not re.match(r"^https://", url):
        raise ValueError("Affiliate links must use https://")
    return (
        f'<a class="{esc(css_class)}" href="{esc(url)}" '
        f'rel="sponsored nofollow noopener" target="_blank">{esc(label)}</a>'
    )


def cta_box(
    *,
    title: str,
    text: str,
    buttons: list[tuple[str, str]],
    eyebrow: str = "Partner offer",
    picks: list[tuple[str, str, str, str]] | None = None,
    note: str | None = None,
) -> str:
    """
    Render a labelled recommendation / CTA box.

    buttons: list of (label, url) pairs -> rendered with rel="sponsored nofollow noopener".
    picks:   optional list of (name, description, link_label, url) rendered as pick cards.
    note:    override the default affiliate disclosure note (which links to /affiliate-disclosure/).
    """
    note_html = note or (
        'Affiliate link &mdash; we may earn a commission at no extra cost to you. '
        '<a href="/affiliate-disclosure/">How this works</a>.'
    )
    parts = [
        '<div class="cta-box">',
        f'  <p class="cta-eyebrow">{esc(eyebrow)}</p>',
        f'  <p class="cta-title">{esc(title)}</p>',
        f'  <p class="cta-text">{esc(text)}</p>',
    ]
    if picks:
        parts.append('  <div class="pick-grid">')
        for name, desc, label, url in picks:
            parts.append(
                '    <div class="pick-card">'
                f'<strong class="pick-name">{esc(name)}</strong>'
                f'<span class="pick-desc">{esc(desc)}</span>'
                f'{affiliate_link(url, label, "pick-link")}'
                '</div>'
            )
        parts.append('  </div>')
    else:
        parts.append('  <div class="cta-actions">')
        for label, url in buttons:
            parts.append('    ' + affiliate_link(url, label, "cta-btn"))
        parts.append('  </div>')
    if note_html:
        parts.append(f'  <p class="cta-note">{note_html}</p>')
    parts.append('</div>')
    return "\n".join(parts)


# --------------------------------------------------------------------------
# Page builders
# --------------------------------------------------------------------------
def guide_card(p) -> str:
    """Compact horizontal card used in the home 'Featured Guides' grid."""
    media = ""
    if p.get("cover"):
        media = (
            f'<a class="gcard-thumb" href="{p["url"]}" tabindex="-1" aria-hidden="true">'
            f'<img src="{esc(img_url(p["cover"]))}" alt=""{dim_attrs(p["cover"])} loading="lazy" decoding="async"></a>'
        )
    return f"""<article class="gcard" data-category="{esc(p['category_slug'])}">
        {media}
        <div class="gcard-body">
          <p class="gcard-cat">{esc(p['category_name'])}</p>
          <h3 class="gcard-title"><a href="{p['url']}">{esc(p['title'])}</a></h3>
          <p class="gcard-meta"><time datetime="{p['updated']}">{pretty_date(p['updated'])}</time> &middot; {p['read_min']} min read</p>
        </div>
      </article>"""


HOME_JS = """<script>
(function () {
  "use strict";
  var indexEl = document.getElementById("search-index");
  var posts = [];
  try { posts = JSON.parse(indexEl ? indexEl.textContent : "[]"); } catch (e) { posts = []; }

  /* ---------- Hero search (instant dropdown) ---------- */
  var form = document.getElementById("hero-search");
  var input = document.getElementById("hero-search-input");
  var panel = document.getElementById("search-results");

  function resultNode(p) {
    var a = document.createElement("a");
    a.className = "search-result";
    a.href = p.url;
    a.setAttribute("role", "option");
    var t = document.createElement("span");
    t.className = "search-result-title";
    t.textContent = p.title;
    a.appendChild(t);
    var m = document.createElement("span");
    m.className = "search-result-meta";
    m.textContent = p.category;
    a.appendChild(m);
    var d = document.createElement("span");
    d.className = "search-result-desc";
    d.textContent = p.desc;
    a.appendChild(d);
    return a;
  }

  function closePanel() {
    if (!panel) return;
    panel.hidden = true;
    input.setAttribute("aria-expanded", "false");
  }

  function runSearch(raw) {
    if (!panel) return;
    var q = (raw || "").trim().toLowerCase();
    if (!q) { closePanel(); return; }
    var terms = q.split(/\\s+/);
    var hits = posts.filter(function (p) {
      var hay = (p.title + " " + p.desc + " " + p.category + " " + (p.keys || "")).toLowerCase();
      return terms.every(function (t) { return hay.indexOf(t) !== -1; });
    }).slice(0, 6);
    while (panel.firstChild) panel.removeChild(panel.firstChild);
    if (!hits.length) {
      var empty = document.createElement("p");
      empty.className = "search-empty";
      empty.textContent = "No guides match \u201c" + raw.trim() + "\u201d. Try \u201cairport\u201d, \u201ccard\u201d or \u201cconvenience\u201d.";
      panel.appendChild(empty);
    } else {
      hits.forEach(function (p) { panel.appendChild(resultNode(p)); });
    }
    panel.hidden = false;
    input.setAttribute("aria-expanded", "true");
  }

  function openFirst() {
    if (panel && !panel.hidden) {
      var first = panel.querySelector("a.search-result");
      if (first) { window.location.href = first.getAttribute("href"); return true; }
    }
    return false;
  }

  if (form && input && panel) {
    input.addEventListener("input", function () { runSearch(input.value); });
    input.addEventListener("focus", function () { if (input.value.trim()) runSearch(input.value); });
    input.addEventListener("keydown", function (e) {
      if (e.key === "Escape") { closePanel(); input.blur(); }
      if (e.key === "Enter") {
        if (openFirst()) e.preventDefault();
      }
    });
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      if (!openFirst()) runSearch(input.value);
    });
    document.addEventListener("click", function (e) {
      if (form && !form.contains(e.target)) closePanel();
    });
    try {
      var q0 = new URLSearchParams(window.location.search).get("q");
      if (q0) { input.value = q0; runSearch(q0); }
    } catch (e2) {}

    /* Header magnifier icon: jump to and focus this search box */
    var headSearch = document.querySelector("[data-header-search]");
    if (headSearch) {
      headSearch.addEventListener("click", function (e) {
        e.preventDefault();
        if (form.scrollIntoView) form.scrollIntoView({ behavior: "smooth", block: "center" });
        window.setTimeout(function () { input.focus(); input.select(); }, 260);
      });
    }
  }

  /* ---------- Featured guides category tabs ---------- */
  var tablist = document.querySelector(".filter-tabs");
  var grid = document.getElementById("featured-grid");
  if (tablist && grid) {
    var tabs = Array.prototype.slice.call(tablist.querySelectorAll(".filter-tab"));
    var cards = Array.prototype.slice.call(grid.querySelectorAll(".gcard"));
    var emptyMsg = document.getElementById("filter-empty");
    tabs.forEach(function (tab) {
      tab.addEventListener("click", function () {
        var f = tab.getAttribute("data-filter");
        tabs.forEach(function (t) {
          var on = t === tab;
          t.classList.toggle("is-active", on);
          t.setAttribute("aria-selected", on ? "true" : "false");
        });
        var shown = 0;
        cards.forEach(function (c) {
          var on = (f === "all") || c.getAttribute("data-category") === f;
          c.hidden = !on;
          if (on) shown++;
        });
        if (emptyMsg) emptyMsg.hidden = shown !== 0;
      });
    });
  }
})();
</script>"""


def build_home(posts):
    # Hero 2x2 photo grid: perfectly aligned, equal-height tiles. Two full-bleed
    # tiles (top-left, bottom-right) and two boxed tiles (top-right, bottom-left),
    # following concept 1 ("clean modern") exactly.
    HERO_TILES = [
        {
            "kind": "full",
            "href": "#featured",
            "image": HERO_IMAGE,
            "alt": HERO_IMAGE_ALT,
            "pills": [("SEOUL \u00b7 5 GUIDES", "pill--coral"), ("RECOMMENDED", "pill--sky")],
        },
        {
            "kind": "boxed",
            "href": "/guides/kakaomap-naver-map-english/",
            "image": "/assets/images/guides/kakaomap-naver-map-english/cover.webp",
            "alt": "A traveler checking a map on her phone on a busy Seoul street corner",
            "pills": [("APPS & MAPS", "pill--sky")],
            "title": "KakaoMap & Naver Map in English",
        },
        {
            "kind": "boxed",
            "href": "/guides/tmoney-vs-climate-card/",
            "image": "/assets/images/guides/tmoney-vs-climate-card/cover.webp",
            "alt": "A hand tapping a transit card on a Seoul subway turnstile reader",
            "pills": [("TRANSIT GUIDE", "pill--coral")],
            "title": "T-money vs Climate Card: Which Saves More?",
        },
        {
            "kind": "full",
            "href": "/guides/korean-convenience-store-guide/",
            "image": "/assets/images/guides/korean-convenience-store-guide/cover.webp",
            "alt": "Shelves packed with colorful snacks, drinks and instant ramyeon inside a Korean convenience store",
            "pills": [("DAILY LIFE", "pill--coral")],
        },
    ]
    tiles = []
    for i, t in enumerate(HERO_TILES):
        loading = "eager" if i < 2 else "lazy"
        badges = "".join(f'<span class="pill {cls}">{esc(label)}</span>' for label, cls in t["pills"])
        if t["kind"] == "full":
            tiles.append(
                f"""<a class="hero-tile hero-tile--full" href="{t['href']}">
        <img class="tile-img" src="{esc(img_url(t['image']))}" alt="{esc(t['alt'])}"{dim_attrs(t['image'])} loading="{loading}" decoding="async">
        <span class="tile-badges">{badges}</span>
      </a>"""
            )
        else:
            tiles.append(
                f"""<a class="hero-tile hero-tile--boxed" href="{t['href']}">
        <span class="tile-media">
          <img src="{esc(img_url(t['image']))}" alt="{esc(t['alt'])}"{dim_attrs(t['image'])} loading="{loading}" decoding="async">
          <span class="tile-badges">{badges}</span>
        </span>
        <span class="tile-body">
          <span class="tile-title">{esc(t['title'])}</span>
        </span>
      </a>"""
            )
    hero_tiles = "\n      ".join(tiles)

    POPULAR_TAGS = [
        ("Airport to Seoul", "/guides/incheon-airport-to-seoul-arex-vs-bus/"),
        ("T-money vs Climate Card", "/guides/tmoney-vs-climate-card/"),
        ("Subway & Maps", "/category/transport-maps/"),
        ("KakaoMap & Naver Map", "/guides/kakaomap-naver-map-english/"),
        ("Paying in Korea", "/guides/paying-in-south-korea-foreigner/"),
        ("Convenience Stores", "/guides/korean-convenience-store-guide/"),
    ]
    tag_chips = "\n          ".join(
        f'<li><a class="tag-chip" href="{url}">{esc(label)}</a></li>' for label, url in POPULAR_TAGS
    )

    search_index = [
        {
            "title": p["title"],
            "url": p["url"],
            "category": p["category_name"],
            "desc": p["description"],
            "keys": p["keywords"],
        }
        for p in posts
    ]
    search_json = json.dumps(search_index, ensure_ascii=False).replace("</", "<\\/")

    featured_cards = "\n      ".join(guide_card(p) for p in posts)
    tabs = ['<button class="filter-tab is-active" type="button" role="tab" aria-selected="true" data-filter="all">All</button>']
    for c in CATEGORIES:
        tabs.append(
            f'<button class="filter-tab" type="button" role="tab" aria-selected="false" data-filter="{esc(c["slug"])}">{esc(c["name"])}</button>'
        )
    tabs_html = "\n          ".join(tabs)

    cat_tiles = "\n      ".join(
        f"""<a class="cat-tile" href="/category/{c['slug']}/">
        <span class="cat-media"><img src="{esc(img_url(c['image']))}" alt=""{dim_attrs(c['image'])} loading="lazy" decoding="async"></span>
        <span class="cat-body">
          <span class="cat-num">{i + 1:02d} &middot; {sum(1 for p in posts if p['category'] == c['slug'])} {('guide' if sum(1 for p in posts if p['category'] == c['slug']) == 1 else 'guides')}</span>
          <span class="cat-name">{esc(c['name'])}</span>
          <span class="cat-desc">{esc(c['blurb'])}</span>
          <span class="cat-more">Explore {esc(c['name'])} &rarr;</span>
        </span>
      </a>"""
        for i, c in enumerate(CATEGORIES)
    )
    body = f"""<section class="home-hero" aria-labelledby="hero-heading">
    <div class="wrap home-hero-inner">
      <div class="hero-copy">
        <h1 class="hero-title" id="hero-heading">South Korea,<br>in your pocket.</h1>
        <p class="hero-lede">Practical guides, hidden tips, and transit hacks for exploring Korea like a local.</p>
        <form class="hero-search" id="hero-search" role="search" action="/" method="get" autocomplete="off">
          <svg class="search-icon" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><circle cx="11" cy="11" r="7"></circle><path d="m20 20-3.6-3.6"></path></svg>
          <label class="sr-only" for="hero-search-input">Search guides</label>
          <input id="hero-search-input" name="q" type="search" placeholder="Search destinations, cafes, subway lines..." autocomplete="off" spellcheck="false" aria-controls="search-results" aria-expanded="false">
          <div class="search-results" id="search-results" role="listbox" aria-label="Search results" hidden></div>
        </form>
        <p class="hero-tags-label">Popular tags:</p>
        <ul class="tag-list">
          {tag_chips}
        </ul>
      </div>
      <div class="hero-grid" role="group" aria-label="Browse guides by topic">
      {hero_tiles}
      </div>
    </div>
  </section>

  <section class="section section-featured" id="featured" aria-labelledby="featured-heading">
    <div class="wrap">
      <div class="featured-head">
        <h2 id="featured-heading">Featured Guides for 2026</h2>
        <div class="filter-tabs" role="tablist" aria-label="Filter guides by category">
          {tabs_html}
        </div>
      </div>
      <div class="post-grid post-grid--feature" id="featured-grid" aria-live="polite">
      {featured_cards}
      </div>
      <p class="filter-empty" id="filter-empty" hidden>No guides in this category yet.</p>
    </div>
  </section>

  <section class="section section-soft" aria-labelledby="author-heading">
    <div class="wrap home-author">
      <figure class="home-photo">
        <img src="{esc(img_url(HERO_IMAGE))}" alt="{esc(HERO_IMAGE_ALT)}"{dim_attrs(HERO_IMAGE)} loading="lazy" decoding="async">
        <figcaption>{esc(HERO_CAPTION)}</figcaption>
      </figure>
      <div class="home-author-intro">
        <p class="eyebrow">Behind the notebook</p>
        <h2 id="author-heading">Hi, I&rsquo;m {esc(AUTHOR['name'])}.</h2>
        <p>These guides start from ordinary days in Seoul &mdash; a commute through Hongdae, a late-night run to the convenience store, a card that would not tap at the gate &mdash; and then get checked, number by number, against the official sources before they are published.</p>
        {author_box_html("author-box--home")}
      </div>
    </div>
  </section>

  <section class="section" aria-labelledby="cats-heading">
    <div class="wrap">
      <div class="section-head">
        <p class="eyebrow">Browse by category</p>
        <h2 id="cats-heading">Find your topic</h2>
        <p>Four areas cover almost every question we get asked about traveling and living in South Korea.</p>
      </div>
      <div class="cat-grid">
      {cat_tiles}
      </div>
    </div>
  </section>

  <section class="section section-soft" aria-labelledby="why-heading">
    <div class="wrap why-grid">
      <div class="why-intro">
        <p class="eyebrow">How I work</p>
        <h2 id="why-heading">Guides you can check.</h2>
        <p>Korea changes its fares, apps and rules quickly. Every guide on this site is dated, written in plain English by someone who lives here, and checked against official sources &mdash; not copied from other blogs.</p>
        <p><a class="text-link" href="/about/">Read more about Korea Pocket Guide &rarr;</a></p>
      </div>
      <div class="why-points">
        <div class="why-point">
          <span class="why-num">01</span>
          <div>
            <h3>Checked, then dated</h3>
            <p>I list the date I last verified fares, times and rules, so you know how fresh the numbers are.</p>
          </div>
        </div>
        <div class="why-point">
          <span class="why-num">02</span>
          <div>
            <h3>Written in Seoul</h3>
            <p>Practical, on-the-ground advice &mdash; not a listicle rewritten from a press release.</p>
          </div>
        </div>
        <div class="why-point">
          <span class="why-num">03</span>
          <div>
            <h3>No sponsored picks</h3>
            <p>I do not take payment to recommend a card, app or shop. When I compare options, I say who each one suits.</p>
          </div>
        </div>
      </div>
    </div>
  </section>
  <script type="application/json" id="search-index">{search_json}</script>
  {HOME_JS}"""

    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "WebSite",
            "@id": SITE["url"] + "/#website",
            "name": SITE["name"],
            "url": SITE["url"] + "/",
            "description": SITE["description"],
            "inLanguage": "en",
            "publisher": {"@id": SITE["url"] + "/#organization"},
        },
        {
            "@context": "https://schema.org",
            "@type": "Organization",
            "@id": SITE["url"] + "/#organization",
            "name": SITE["name"],
            "url": SITE["url"] + "/",
            "logo": {"@type": "ImageObject", "url": SITE["url"] + "/assets/logo-512.png", "width": 512, "height": 512},
            "email": SITE["email"],
            "description": SITE["description"],
        },
        {
            "@context": "https://schema.org",
            "@type": "ItemList",
            "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "url": p["abs_url"], "name": p["title"]}
                for i, p in enumerate(posts)
            ],
        },
    ]
    return page_shell(
        path="/",
        title=SITE["name"],
        description=SITE["description"],
        body=body,
        jsonld=jsonld,
        body_class="page-home",
    )


def build_category(cat, posts):
    cat_posts = [p for p in posts if p["category"] == cat["slug"]]
    cards = "\n      ".join(post_card(p) for p in cat_posts)
    other = [c for c in CATEGORIES if c["slug"] != cat["slug"]]
    other_links = "".join(f'<li><a href="/category/{c["slug"]}/">{esc(c["name"])}</a></li>' for c in other)
    crumb = breadcrumb_html([("Home", "/"), (cat["name"], None)])
    body = f"""<header class="page-head page-head--category">
      <div class="wrap">
        {crumb}
        <p class="eyebrow">Category</p>
        <h1>{esc(cat['name'])}</h1>
        <p class="lede">{esc(cat['desc'])}</p>
      </div>
      <div class="wrap">
        <figure class="category-banner">
          <img src="{esc(img_url(cat['image']))}" alt="{esc(cat['image_alt'])}"{dim_attrs(cat['image'])} loading="eager" decoding="async">
          <figcaption>{esc(cat['image_alt'])}.</figcaption>
        </figure>
      </div>
    </header>
    <section class="wrap section-tight">
      <div class="post-grid">
      {cards}
      </div>
      <div class="category-foot">
        <h2>Keep exploring</h2>
        <ul class="inline-links">{other_links}</ul>
      </div>
    </section>"""
    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "name": f"{cat['name']} \u2014 {SITE['name']}",
            "url": SITE["url"] + f"/category/{cat['slug']}/",
            "description": cat["desc"],
            "isPartOf": {"@id": SITE["url"] + "/#website"},
            "inLanguage": "en",
        },
        breadcrumb_schema([("Home", "/"), (cat["name"], f"/category/{cat['slug']}/")]),
    ]
    return page_shell(
        path=f"/category/{cat['slug']}/",
        title=f"{cat['name']} Guides",
        description=cat["desc"],
        body=body,
        jsonld=jsonld,
        body_class="page-category",
    )


def build_post(p, posts):
    cat = CAT_BY_SLUG[p["category"]]
    crumb_items = [("Home", "/"), (cat["name"], f"/category/{cat['slug']}/"), (p["title"], p["url"])]
    crumb = breadcrumb_html(crumb_items)

    # Table of contents: h2 entries only
    toc_items = [h for h in p["headings"] if h[0] == 2]
    toc = ""
    if len(toc_items) >= 3:
        lis = "".join(f'<li><a href="#{hid}">{esc(text)}</a></li>' for _, hid, text in toc_items)
        toc = f"""<aside class="toc-col" aria-label="In this guide">
        <nav class="toc">
          <p class="toc-title">In this guide</p>
          <ol>{lis}</ol>
        </nav>
      </aside>"""

    # Put an ad-slot comment before the second h2 (roughly after the opening section)
    body_html = p["body"]
    h2_positions = [m.start() for m in re.finditer(r"<h2\b", body_html)]
    if len(h2_positions) >= 2:
        pos = h2_positions[1]
        body_html = body_html[:pos] + f"\n{IN_ARTICLE_ADSENSE_SLOT}\n" + body_html[pos:]

    qas = extract_faq(p["body"])
    faq_ld = faq_schema(qas) if qas else None

    # Related: same category first, then latest others
    related = [x for x in posts if x["category"] == p["category"] and x["slug"] != p["slug"]]
    for x in posts:
        if x["slug"] != p["slug"] and x not in related:
            related.append(x)
    related = related[:3]
    related_cards = "\n        ".join(post_card(r) for r in related)

    meta_parts = [f'<span>By <a href="{AUTHOR["url"]}">{esc(AUTHOR["name"])}</a></span>']
    meta_parts.append(f'<span>Published <time datetime="{p["date"]}">{pretty_date(p["date"])}</time></span>')
    if p["updated"] != p["date"]:
        meta_parts.append(f'<span>Updated <time datetime="{p["updated"]}">{pretty_date(p["updated"])}</time></span>')
    meta_parts.append(f"<span>{p['read_min']} min read</span>")
    meta_parts.append("<span>Facts checked December 2026</span>")
    meta_line = " ".join(meta_parts)

    cover_html = ""
    if p.get("cover"):
        cover_cap = p.get("cover_caption") or p.get("cover_alt") or ""
        cover_html = f"""<figure class="article-cover">
      <div class="wrap">
        <img src="{esc(img_url(p['cover']))}" alt="{esc(p['cover_alt'])}"{dim_attrs(p['cover'])} loading="eager" fetchpriority="high" decoding="async">
        <figcaption>{inline(cover_cap)}</figcaption>
      </div>
    </figure>"""

    body = f"""<header class="article-head">
      <div class="wrap">
        {crumb}
        <p class="article-kicker"><a class="chip chip--{esc(cat['slug'])}" href="/category/{cat['slug']}/">{esc(cat['name'])}</a></p>
        <h1>{esc(p['title'])}</h1>
        <p class="lede">{esc(p['description'])}</p>
        <div class="article-meta">{meta_line}</div>
      </div>
    </header>
    {cover_html}
    <div class="wrap article-grid">
      {toc}
      <article class="prose">
{body_html}
        {author_box_html("author-box--article")}
        {BELOW_ARTICLE_ADSENSE_SLOT}
      </article>
    </div>
    <section class="wrap related" aria-labelledby="related-heading">
      <h2 id="related-heading">Keep reading</h2>
      <div class="post-grid">
        {related_cards}
      </div>
    </section>"""

    article_ld = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": p["title"],
        "description": p["description"],
        "image": [SITE["url"] + p["og"]] + ([SITE["url"] + p["cover"]] if p.get("cover") else []),
        "datePublished": iso_datetime(p["date"]),
        "dateModified": iso_datetime(p["updated"]),
        "author": {
            "@type": "Person",
            "name": AUTHOR["name"],
            "jobTitle": AUTHOR["role"],
            "url": SITE["url"] + AUTHOR["url"],
        },
        "publisher": organization_ref(),
        "mainEntityOfPage": {"@type": "WebPage", "@id": p["abs_url"]},
        "articleSection": cat["name"],
        "inLanguage": "en",
        "wordCount": p["words"],
        "isPartOf": {"@id": SITE["url"] + "/#website"},
    }
    if p["keywords"]:
        article_ld["keywords"] = p["keywords"]
    jsonld = [article_ld, breadcrumb_schema(crumb_items)]
    if faq_ld:
        jsonld.append(faq_ld)

    tags = [t.strip() for t in p["keywords"].split(",") if t.strip()]
    return page_shell(
        path=p["url"],
        title=p["title"],
        description=p["description"],
        body=body,
        jsonld=jsonld,
        og_type="article",
        og_image=p["og"],
        og_image_alt=p["title"],
        published=p["date"],
        modified=p["updated"],
        section=cat["name"],
        article_tags=tags,
        body_class="page-article",
    )


def build_static_page(pg):
    title_plain = pg["title"]
    crumb = breadcrumb_html([("Home", "/"), (title_plain, None)])
    body = f"""<header class="wrap page-head">
      {crumb}
      <h1>{esc(title_plain)}</h1>
      <p class="lede">{esc(pg['description'])}</p>
      <p class="page-updated">Last updated: <time datetime="{pg['updated']}">{pretty_date(pg['updated'])}</time></p>
    </header>
    <section class="wrap section-tight">
      <article class="prose prose-page">
{pg['body']}
      </article>
    </section>"""
    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "WebPage",
            "name": title_plain,
            "url": pg["abs_url"],
            "description": pg["description"],
            "dateModified": iso_datetime(pg["updated"]),
            "isPartOf": {"@id": SITE["url"] + "/#website"},
            "inLanguage": "en",
            "publisher": organization_ref(),
        },
        breadcrumb_schema([("Home", "/"), (title_plain, pg["url"])]),
    ]
    return page_shell(
        path=pg["url"],
        title=title_plain,
        description=pg["description"],
        body=body,
        jsonld=jsonld,
        body_class="page-static",
    )


def build_404(posts):
    cards = "\n      ".join(post_card(p) for p in posts[:3])
    body = f"""<header class="wrap page-head">
      <p class="eyebrow">404</p>
      <h1>That page took a wrong turn.</h1>
      <p class="lede">The page you were looking for does not exist or has moved. Try one of our guides instead.</p>
      <p><a class="btn btn-primary" href="/">Back to the home page</a></p>
    </header>
    <section class="wrap section-tight">
      <div class="post-grid">
      {cards}
      </div>
    </section>"""
    return page_shell(
        path="/404.html",
        title="Page not found",
        description="The page you were looking for does not exist or has moved.",
        body=body,
        noindex=True,
        body_class="page-404",
    )


# --------------------------------------------------------------------------
# Feeds
# --------------------------------------------------------------------------
def build_sitemap(posts, pages):
    entries = [
        (SITE["url"] + "/", SITE["build_date"]),
    ]
    for c in CATEGORIES:
        cat_posts = [p for p in posts if p["category"] == c["slug"]]
        last = max([p["updated"] for p in cat_posts], default=SITE["build_date"])
        entries.append((SITE["url"] + f"/category/{c['slug']}/", last))
    for p in posts:
        entries.append((p["abs_url"], p["updated"]))
    for pg in pages:
        entries.append((pg["abs_url"], pg["updated"]))
    urls = "\n".join(
        f"  <url>\n    <loc>{esc(loc)}</loc>\n    <lastmod>{last}</lastmod>\n  </url>"
        for loc, last in entries
    )
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}\n</urlset>\n'


def build_rss(posts):
    now = datetime(2026, 12, 28, 9, 0, tzinfo=KST)
    items = []
    for p in posts[:20]:
        pub = datetime.strptime(p["date"][:10], "%Y-%m-%d").replace(hour=9, tzinfo=KST)
        items.append(f"""    <item>
      <title>{esc(p['title'])}</title>
      <link>{esc(p['abs_url'])}</link>
      <guid isPermaLink="true">{esc(p['abs_url'])}</guid>
      <pubDate>{format_datetime(pub)}</pubDate>
      <category>{esc(p['category_name'])}</category>
      <description>{esc(p['description'])}</description>
    </item>""")
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>{esc(SITE['name'])}</title>
    <link>{esc(SITE['url'])}/</link>
    <atom:link href="{esc(SITE['url'])}/rss.xml" rel="self" type="application/rss+xml" />
    <description>{esc(SITE['tagline'])}</description>
    <language>en-us</language>
    <lastBuildDate>{format_datetime(now)}</lastBuildDate>
{chr(10).join(items)}
  </channel>
</rss>
"""


def build_robots():
    return f"""User-agent: *
Allow: /

Sitemap: {SITE['url']}/sitemap.xml
"""


def build_ads_txt():
    return ADS_TXT


def build_headers():
    return """/*
  X-Content-Type-Options: nosniff
  X-Frame-Options: SAMEORIGIN
  Referrer-Policy: strict-origin-when-cross-origin
  Permissions-Policy: camera=(), microphone=(), geolocation=()

/assets/*
  Cache-Control: public, max-age=86400

/guides/*
  Cache-Control: public, max-age=300, must-revalidate

/category/*
  Cache-Control: public, max-age=300, must-revalidate
"""


# --------------------------------------------------------------------------
# Write helpers + main
# --------------------------------------------------------------------------
def write_text(rel_path: str, content: str):
    path = PUBLIC / rel_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def copy_static():
    if not STATIC.exists():
        return
    for src in STATIC.rglob("*"):
        if src.is_dir():
            continue
        rel = src.relative_to(STATIC)
        dest = PUBLIC / "assets" / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)


def main():
    if "--clean" in sys.argv and PUBLIC.exists():
        shutil.rmtree(PUBLIC)
    PUBLIC.mkdir(parents=True, exist_ok=True)

    posts = load_posts()
    pages = load_pages()
    copy_static()

    # Core pages
    write_text("index.html", build_home(posts))
    for c in CATEGORIES:
        write_text(f"category/{c['slug']}/index.html", build_category(c, posts))
    for p in posts:
        write_text(f"guides/{p['slug']}/index.html", build_post(p, posts))
    for pg in pages:
        write_text(f"{pg['slug']}/index.html", build_static_page(pg))

    # Extras
    write_text("404.html", build_404(posts))
    write_text("sitemap.xml", build_sitemap(posts, pages))
    write_text("rss.xml", build_rss(posts))
    write_text("robots.txt", build_robots())
    write_text("ads.txt", build_ads_txt())
    write_text("_headers", build_headers())

    print("Korea Pocket Guide built ->", PUBLIC)
    print(f"  posts: {len(posts)}  pages: {len(pages)}  categories: {len(CATEGORIES)}")
    for p in posts:
        print(f"  - {p['slug']:<38} {p['words']:>5} words  {p['read_min']} min  [{p['category']}]")
    for pg in pages:
        print(f"  - /{pg['slug']}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
