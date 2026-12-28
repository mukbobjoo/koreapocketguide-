#!/usr/bin/env python3
"""
Generate Open Graph images (1200x630) and the 512px logo for Korea Pocket Guide.

Clean modern palette: white / soft cool grey / coral #FF5A5F / sky #0EA5E9
on deep slate #0F172A, geometric sans-serif type.

Run once whenever a post is added or its title changes:
    python3 tools/make_og.py

Needs Pillow (pip install pillow). The generated PNGs are committed under
static/og/ so the normal build (build.py) does not need Pillow.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import build  # noqa: E402

STATIC = ROOT / "static"
OG_DIR = STATIC / "og"
OG_DIR.mkdir(parents=True, exist_ok=True)

FONT_DIR = Path("/usr/share/fonts/truetype/liberation")
SANS = FONT_DIR / "LiberationSans-Regular.ttf"
SANS_BOLD = FONT_DIR / "LiberationSans-Bold.ttf"

SLATE = (15, 23, 42)       # deep slate ink  #0F172A
MUTED = (71, 85, 105)      # slate 600       #475569
WHITE = (255, 255, 255)    # crisp white     #FFFFFF
SOFT = (247, 248, 250)     # cool grey       #F7F8FA
CORAL = (255, 90, 95)      # coral           #FF5A5F
SKY = (14, 165, 233)       # sky blue        #0EA5E9
LINE = (229, 231, 235)     # border          #E5E7EB

W, H = 1200, 630


def font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(path), size)


def draw_spaced(draw: ImageDraw.ImageDraw, xy, text: str, fnt, fill, spacing: int = 2):
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=fnt, fill=fill)
        x += draw.textlength(ch, font=fnt) + spacing
    return x


def wrap(draw: ImageDraw.ImageDraw, text: str, fnt, max_width: int):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if draw.textlength(trial, font=fnt) <= max_width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def rounded_pill(draw: ImageDraw.ImageDraw, xy, text: str, fnt, fill):
    x, y = xy
    tw = draw.textlength(text, font=fnt)
    pad_x, pad_y = 20, 10
    box = [x, y, x + tw + pad_x * 2, y + fnt.size + pad_y * 2 + 4]
    draw.rounded_rectangle(box, radius=999, fill=fill)
    draw.text((x + pad_x, y + pad_y - 1), text, font=fnt, fill=WHITE)
    return box


def make_logo_png(path: Path, size: int = 512):
    """Line-style pocket notebook with a small taegeuk (matches logo.svg)."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    s = size / 64.0
    ink = SLATE + (255,)
    white = (255, 255, 255, 255)
    w = max(3, int(round(3.2 * s)))
    r = w / 2.0

    # Pocket notebook body
    x0, y0, x1, y1 = 11 * s, 19 * s, 53 * s, 56 * s
    d.rounded_rectangle([x0, y0, x1, y1], radius=6.5 * s, fill=white, outline=ink, width=w)

    # Folded top page / cover flap
    flap = [(11 * s, 19 * s), (41 * s, 8.3 * s), (45.5 * s, 11.7 * s), (45.5 * s, 19 * s)]
    d.polygon(flap, fill=white)
    d.line(flap + [flap[0]], fill=ink, width=w, joint="curve")
    for cx, cy in flap:
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=ink)

    # Taegeuk: red top, blue bottom
    cx, cy, rad = 32 * s, 38.5 * s, 7.2 * s
    d.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=(232, 69, 76, 255))
    d.pieslice([cx - rad, cy - rad, cx + rad, cy + rad], start=0, end=180, fill=(29, 91, 216, 255))

    # Four small trigram marks around the taegeuk
    for mx, my in ((21, 31.5), (43, 31.5), (21, 45.5), (43, 45.5)):
        px, py, k = mx * s, my * s, 3.0 * s
        d.polygon([(px, py - k), (px + k, py), (px, py + k), (px - k, py)], fill=ink)

    img.save(path)


def make_post_og(slug: str, title: str, category_name: str, updated: str):
    img = Image.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)

    # top coral hairline + soft grey footer band
    d.rectangle([0, 0, W, 10], fill=CORAL)
    d.rectangle([0, H - 96, W, H], fill=SOFT)
    d.line([(0, H - 96), (W, H - 96)], fill=LINE, width=2)

    # brand row: logo mark + wordmark
    logo = Image.open(STATIC / "logo-512.png").convert("RGBA").resize((56, 56), Image.LANCZOS)
    img.paste(logo, (64, 52), logo)
    d.text((132, 65), "Korea Pocket Guide", font=font(SANS_BOLD, 26), fill=SLATE)

    # category pill top right
    cf = font(SANS_BOLD, 20)
    label = category_name.upper()
    tw = d.textlength(label, font=cf)
    pill_fill = SKY if "money" in category_name.lower() or "daily" in category_name.lower() else CORAL
    rounded_pill(d, (W - 64 - tw - 40, 62), label, cf, pill_fill)

    # title, auto-fit
    max_w = W - 64 - 64
    size = 66
    while size >= 40:
        f = font(SANS_BOLD, size)
        lines = wrap(d, title, f, max_w)
        line_h = int(size * 1.14)
        if len(lines) <= 4 and len(lines) * line_h <= 320:
            break
        size -= 2
    y = 186
    for ln in lines[:5]:
        d.text((64, y), ln, font=f, fill=SLATE)
        y += line_h

    # underline accent
    d.rounded_rectangle([64, y + 10, 64 + 92, y + 18], radius=4, fill=CORAL)

    # bottom row
    d.text((64, H - 64), "koreapocketguide.com", font=font(SANS_BOLD, 22), fill=SLATE)
    right = f"Checked {build.pretty_date(updated)}"
    rw = d.textlength(right, font=font(SANS, 20))
    d.text((W - 64 - rw, H - 62), right, font=font(SANS, 20), fill=MUTED)

    out = OG_DIR / f"{slug}.png"
    img.save(out, optimize=True)
    return out


def make_default_og():
    img = Image.new("RGB", (W, H), WHITE)
    d = ImageDraw.Draw(img)

    # coral top bar + soft grey diagonal-ish footer band
    d.rectangle([0, 0, W, 10], fill=CORAL)
    d.rectangle([0, H - 108, W, H], fill=SOFT)
    d.line([(0, H - 108), (W, H - 108)], fill=LINE, width=2)

    logo = Image.open(STATIC / "logo-512.png").convert("RGBA").resize((60, 60), Image.LANCZOS)
    img.paste(logo, (64, 52), logo)
    d.text((138, 66), "Korea Pocket Guide", font=font(SANS_BOLD, 28), fill=SLATE)

    # two-tone badge
    rounded_pill(d, (W - 64 - 176, 60), "SEOUL  \u00b7  ENGLISH", font(SANS_BOLD, 18), SKY)

    f = font(SANS_BOLD, 84)
    d.text((64, 188), "South Korea,", font=f, fill=SLATE)
    d.text((64, 282), "in your pocket.", font=f, fill=SLATE)
    d.rounded_rectangle([64, 396, 64 + 96, 404], radius=4, fill=CORAL)

    sub = font(SANS, 26)
    lines = wrap(
        d,
        "Practical English guides for traveling and living in South Korea \u2014 transport, money, apps, everyday tips.",
        sub,
        W - 128,
    )
    y = 430
    for ln in lines[:2]:
        d.text((64, y), ln, font=sub, fill=MUTED)
        y += 36

    d.text((64, H - 66), "koreapocketguide.com", font=font(SANS_BOLD, 22), fill=SLATE)
    out = OG_DIR / "og-default.png"
    img.save(out, optimize=True)
    return out


def main():
    make_logo_png(STATIC / "logo-512.png")
    outs = [make_default_og()]
    for path in sorted((build.CONTENT / "posts").glob("*.md")):
        meta, _ = build.parse_front_matter(path.read_text(encoding="utf-8"))
        slug = str(meta.get("slug") or path.stem)
        cat = build.CAT_BY_SLUG[str(meta["category"])]
        outs.append(make_post_og(slug, str(meta["title"]), cat["name"], str(meta.get("updated", meta.get("date", "2026-12-28")))))
    for o in outs:
        print("wrote", o.relative_to(ROOT))


if __name__ == "__main__":
    main()
