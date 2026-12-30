# Korea Pocket Guide

Practical English guides for traveling and living in South Korea — transport, money, apps, everyday tips.

- **Live site:** https://koreapocketguide.com (Cloudflare Pages)
- **Repo:** https://github.com/mukbobjoo/koreapocketguide (public)
- **Contact:** mukbobjoo@gmail.com

This is a pure static site. There is no framework, no npm, no CI. `build.py` turns Markdown files in `content/` into finished HTML pages in `public/`, and the whole `public/` folder is committed so Cloudflare Pages can serve it as-is.

---

## Repository layout

```
koreapocketguide/
├── build.py                 # static site generator (Python 3 standard library only)
├── content/
│   ├── posts/               # one Markdown file per guide (with front matter) — English source
│   ├── pages/               # static pages: about, contact, privacy, terms, affiliate disclosure
│   └── i18n/                # translations (same slug as the English source)
│       ├── es/posts/  es/pages/   # Spanish (served under /es/...)
│       └── ja/posts/  ja/pages/   # Japanese (served under /ja/...)
├── static/                  # copied to public/assets/ by the build
│   ├── styles.css
│   ├── favicon.svg
│   ├── logo.svg
│   ├── logo-512.png
│   ├── images/              # WebP editorial photos (site hero, author avatar, guide covers & body photos)
│   └── og/                  # 1200×630 Open Graph images
├── tools/
│   ├── make_og.py           # regenerates OG images + logo-512.png (needs Pillow)
│   └── verify_site.py       # post-build checks: links, images, JSON-LD, XML, AdSense tags, slots
└── public/                  # ← Cloudflare Pages output directory (committed)
    ├── index.html
    ├── guides/<slug>/index.html
    ├── category/<slug>/index.html
    ├── about/, contact/, privacy-policy/, terms/, affiliate-disclosure/
    ├── assets/
    ├── sitemap.xml
    ├── robots.txt
    ├── ads.txt
    ├── rss.xml
    ├── 404.html
    └── _headers
```

## Guide images, covers and author box

- **Cover photo:** add `cover:`, `cover_alt:` and `cover_caption:` in a post's front matter (paths look like `/assets/images/guides/<slug>/cover.webp`, files live in `static/images/guides/<slug>/`).
- **In-article photos:** put a standalone line in the Markdown — `![Alt text describing the photo](/assets/images/guides/<slug>/01.webp "Warm one-line caption")`. It renders as `<figure>` + `<figcaption>` with automatic WebP dimensions.
- **Author:** name, role, bio and avatar are set once in `AUTHOR` at the top of `build.py` and used by the byline, the author box and the `BlogPosting` JSON-LD (`Person`).
- **Verify after building:** `python3 build.py --clean && python3 tools/verify_site.py`.

## Build locally

```bash
python3 build.py --clean     # wipes public/ and rebuilds everything (~0.1 s)
```

Preview the result with any static file server:

```bash
python3 -m http.server 8000 --directory public
# open http://localhost:8000
```

`build.py` uses only the Python standard library. `tools/make_og.py` needs Pillow and is only needed when you add a new post or change a title.

## Multilingual site (English / Español / 日本語)

The site is built in three languages from one English source:

| Language | URL | Source body |
|---|---|---|
| English (default) | `/`, `/guides/<slug>/`, `/category/<cat>/`, `/about/` … | `content/posts/`, `content/pages/` |
| Spanish | `/es/`, `/es/guides/<slug>/`, `/es/category/<cat>/`, `/es/about/` … | `content/i18n/es/posts/`, `content/i18n/es/pages/` |
| Japanese | `/ja/`, `/ja/guides/<slug>/`, `/ja/category/<cat>/`, `/ja/about/` … | `content/i18n/ja/posts/`, `content/i18n/ja/pages/` |

- **A translation file** uses the same filename/slug as the English file and has front matter overriding `title`, `description`, `keywords`, `cover_alt`, `cover_caption` (and optionally `date` / `updated`). Everything else — `category`, `slug`, `cover`, `og`, published date — is read from the English source, so images and OG cards are shared across languages (no duplicated assets).
- **Internal links stay English-style** in translated Markdown: write `[text](/guides/<slug>/)`, `/category/<cat>/`, `/about/` etc. The builder rewrites them to `/es/...` or `/ja/...` at render time (`localize_html`). Links to `/assets/`, `/rss.xml` are left untouched.
- **FAQ schema:** the FAQ section's `##` heading must contain `Preguntas frecuentes` (ES) or `よくある質問` (JA) so the FAQPage JSON-LD is emitted (English matches `FAQ` / `Frequently Asked`).
- **Generated per language automatically:** `<html lang>`, localized header/nav/footer, language switcher `EN | ES | JA` (links to the same slug in each language), `hreflang` alternates (`en`, `es`, `ja`, `x-default`) + `canonical`, `og:locale`, JSON-LD `inLanguage`, localized category names/descriptions, home search index, date formats and read-time.
- **Sitemap** lists every EN/ES/JA URL with `xhtml:link` alternates. `ads.txt`, AdSense, the Travelpayouts Drive script and affiliate links (`rel="sponsored nofollow noopener"`) are rendered on every language; the affiliate disclosure line (`.affiliate-disclosure-line`) must be translated in each translated article that has affiliate links.
- **UI strings** (header, footer, home, category, article meta) live in `UI` in `build.py`; category names/blurbs in `CAT_I18N`; author role/bio in `AUTHOR_I18N`.
- **If a translation file is missing**, that guide is simply not built in that language (so add the ES/JA files in the same change as a new English guide, before deploying).
- **Verify:** `python3 build.py --clean && python3 tools/verify_site.py` checks links, images, JSON-LD, hreflang, canonical, language switcher, localized footer links, affiliate `rel` and the multilingual sitemap.

### Adding a new guide in all three languages

1. Write the English post in `content/posts/<slug>.md` as usual (front matter + body).
2. Create `content/i18n/es/posts/<slug>.md` and `content/i18n/ja/posts/<slug>.md` with the same front matter keys (`title`, `description`, `date`, `updated`, `category`, `slug`, `keywords`, `cover`, `cover_alt`, `cover_caption`) and the translated body. Keep tables, checklist items, `<!--html-->` affiliate boxes and image lines (`![alt](/assets/images/guides/<slug>/01.webp "caption")`) intact; translate only the text.
3. `python3 build.py --clean && python3 tools/verify_site.py`, then commit, push and deploy `public/` as usual.

## Add a new guide (the regular publishing loop)

1. Create `content/posts/<slug>.md`:

```markdown
---
title: "Your Guide Title"
description: "One-sentence summary used for meta description, cards and RSS (about 140–160 characters)."
date: 2027-01-05
updated: 2027-01-05
category: transport-maps          # transport-maps | money-tax | apps-connectivity | daily-life-culture
slug: your-guide-slug             # becomes /guides/your-guide-slug/
keywords: "keyword one, keyword two"
---

Opening paragraphs…

> **The short answer:** callout box text.

## First section

Body text with **bold**, *italic*, `code`, and [internal links](/guides/kakaomap-naver-map-english/).

| Column | Column |
|---|---:|
| Row | ₩1,550 |

- [ ] Checklist item
- [x] Done item

## Frequently Asked Questions

### A question?

An answer. #### (Use h3 questions under the FAQ h2 to get FAQPage structured data automatically.)
```

Supported Markdown: `##`–`####` headings (auto IDs + TOC from h2s), paragraphs, `**bold**`, `*italic*`, `` `code` ``, `[links](url)`, unordered/ordered lists, task checklists (`- [ ]`), tables, blockquotes (styled callout boxes), fenced code, `---` rules. That's all you need — keep it simple and predictable.

2. (Optional, for a custom social image) regenerate OG images:

```bash
python3 tools/make_og.py
```

3. Rebuild and publish:

```bash
python3 build.py --clean
git add -A
git commit -m "Add guide: Your Guide Title"
git push
```

Cloudflare Pages detects the push and redeploys automatically. Every rebuild regenerates `sitemap.xml`, `rss.xml`, category pages, related-post boxes, table of contents and JSON-LD.

## Cloudflare Pages settings

When you connect the GitHub repo to Cloudflare Pages:

| Setting | Value |
|---|---|
| Framework preset | None |
| Production branch | `main` |
| **Build command** | *(leave empty)* |
| **Build output directory** | `public` |
| Root directory | `/` (leave default) |
| Environment variables | none needed |

Then add the custom domain `koreapocketguide.com` (and `www.koreapocketguide.com` if desired) under **Custom domains**. Because `public/` is committed, the build step takes no time and cannot fail.

## AdSense slots

There is no AdSense code on the site yet (the domain is not approved). Ready-to-fill HTML comments are already in every page:

- `ADSENSE_HEAD_SLOT` inside `<head>` — paste the AdSense verification script and `<meta name="google-adsense-account">` here.
- `ADSENSE_IN_ARTICLE_SLOT` — in each guide, before the second `<h2>`.
- `ADSENSE_BELOW_ARTICLE_SLOT` — at the end of each guide, after the author box.

Search for them in `public/**/*.html` or better: edit the constants at the top of `build.py` (`HEAD_ADSENSE_SLOT`, `IN_ARTICLE_ADSENSE_SLOT`, `BELOW_ARTICLE_ADSENSE_SLOT`) so the next rebuild keeps the code. After approval, also add an `ads.txt` with your `google.com, pub-XXXXXXXXXXXXXXXX, DIRECT, f08c47fec0942fa0` line.

## Affiliate links (Travelpayouts: Klook, Agoda, Trip.com, GetYourGuide, Airalo …)

**No affiliate links are live yet** — there are no partner IDs, and no placeholder links are rendered anywhere. When a real Travelpayouts link is issued:

1. Put the real URL in the article. Every affiliate link must carry `rel="sponsored nofollow noopener"` and open in a new tab.
2. Use the ready-made CTA classes (already in `static/styles.css`) so boxes look consistent with the site:

```html
<div class="cta-box">
  <p class="cta-eyebrow">Partner offer</p>
  <p class="cta-title">Book your airport transfer or eSIM before you fly</p>
  <p class="cta-text">Short, honest description of what the service is good for.</p>
  <div class="cta-actions">
    <a class="cta-btn" href="https://REAL-AFFILIATE-URL" rel="sponsored nofollow noopener" target="_blank">Check prices on Klook</a>
    <a class="cta-btn cta-btn--ghost" href="https://REAL-AFFILIATE-URL" rel="sponsored nofollow noopener" target="_blank">Compare eSIM plans</a>
  </div>
  <p class="cta-note">Affiliate link — we may earn a commission at no extra cost to you. <a href="/affiliate-disclosure/">How this works</a>.</p>
</div>
```

Or build the same box in Python with the helper functions in `build.py` (currently unused):

```python
from build import cta_box

html = cta_box(
    eyebrow="Partner offer",
    title="Skip the airport queue",
    text="Klook sells AREX Express tickets and airport transfers in English.",
    buttons=[("Check prices on Klook", "https://REAL-AFFILIATE-URL")],
    # optional grid: picks=[("Klook", "Tours & transport passes", "View on Klook", "https://…"), …]
)
```

3. In any article that contains affiliate links, add a short disclosure line **before** the first link (note that "above the fold / before the link" is what the FTC looks for). The class is ready:

```html
<p class="affiliate-disclosure-line">This guide contains affiliate links. If you book through one, we may earn a small commission at no extra cost to you. <a href="/affiliate-disclosure/">Learn more</a>.</p>
```

4. The full policy lives at `/affiliate-disclosure/` (`content/pages/affiliate-disclosure.md`) and is linked from the footer, Privacy Policy, Terms and About pages. Update it if the partner list changes.

CSS classes available: `.cta-box`, `.cta-eyebrow`, `.cta-title`, `.cta-text`, `.cta-actions`, `.cta-btn`, `.cta-btn--ghost`, `.cta-note`, `.pick-grid`, `.pick-card`, `.pick-name`, `.pick-desc`, `.pick-link`, `.affiliate-disclosure-line`.

## SEO checklist already built in

- Per-page `<title>`, meta description, canonical, robots directives
- Open Graph + Twitter Card (1200×630 PNG per guide in `public/assets/og/`)
- JSON-LD: `BlogPosting` (+ `FAQPage` when a guide has an FAQ section), `BreadcrumbList`, `WebSite`/`Organization` on the home page, `CollectionPage` on categories
- `sitemap.xml`, `robots.txt` (with sitemap pointer), `rss.xml`, `ads.txt` (AdSense publisher `pub-3132612903788948`)
- Google AdSense: `google-adsense-account` verification meta tag + async `adsbygoogle.js` loader in every page's `<head>`
- Semantic headings, breadcrumbs, visible "last checked" dates, tables, internal links between guides
- Cloudflare `_headers` with sensible security headers and caching (no CSP, so AdSense/affiliate scripts will load later)

## Notes

- The site uses system fonts only — no Google Fonts requests, no trackers. Pages are tiny and fast.
- The only JavaScript is the Google AdSense loader (`adsbygoogle.js`, client `ca-pub-3132612903788948`) in `<head>`; in-article / below-article ad unit slots are still HTML comments until ad units are created in AdSense.
- `public/` is generated — don't hand-edit files inside it; edit `content/`, `static/` or `build.py` and rebuild.
- When a fare or schedule changes, update the article, bump `updated:` in its front matter, rebuild, push.
