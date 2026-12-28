#!/usr/bin/env python3
"""
Generate Open Graph images (1200x630) and the 512px logo for Korea Pocket Guide.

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
SERIF_BOLD = FONT_DIR / "LiberationSerif-Bold.ttf"
SANS = FONT_DIR / "LiberationSans-Regular.ttf"
SANS_BOLD = FONT_DIR / "LiberationSans-Bold.ttf"

NAVY = (31, 58, 50)        # forest green
INK = (44, 38, 32)        # warm charcoal
MUTED = (111, 100, 87)     # warm muted brown
PAPER = (246, 240, 228)    # cream paper
ACCENT = (191, 90, 55)     # terracotta
LINE = (226, 215, 195)     # warm line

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


def make_logo_png(path: Path, size: int = 512):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    s = size / 64.0
    d.rounded_rectangle([0, 0, size - 1, size - 1], radius=int(12 * s), fill=NAVY)
    # frame
    d.rounded_rectangle(
        [11 * s, 11 * s, 53 * s, 53 * s], radius=int(3 * s),
        outline=(255, 255, 255, 72), width=max(2, int(2 * s)),
    )
    # K strokes
    w = max(3, int(5 * s))
    d.line([(22.5 * s, 19.5 * s), (22.5 * s, 44.5 * s)], fill="white", width=w)
    d.line([(22.5 * s, 32.5 * s), (38 * s, 19.5 * s)], fill="white", width=w)
    d.line([(29.5 * s, 26.5 * s), (40.5 * s, 44.5 * s)], fill="white", width=w)
    # accent dot
    r = 3.6 * s
    cx, cy = 43.5 * s, 20.5 * s
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=ACCENT)
    img.save(path)


def make_post_og(slug: str, title: str, category_name: str, updated: str):
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)

    # left navy bar + subtle bottom band
    d.rectangle([0, 0, 16, H], fill=NAVY)
    d.rectangle([16, H - 92, W, H], fill=(236, 226, 208))
    d.line([(16, H - 92), (W, H - 92)], fill=LINE, width=2)

    # brand row
    d.rectangle([64, 62, 78, 76], fill=ACCENT)
    draw_spaced(d, (92, 57), "KOREA POCKET GUIDE", font(SANS_BOLD, 21), NAVY, spacing=3)

    # logo mark top right
    logo = Image.open(STATIC / "logo-512.png").convert("RGBA").resize((64, 64), Image.LANCZOS)
    img.paste(logo, (W - 64 - 64, 44), logo)

    # category label
    d.text((64, 126), category_name.upper(), font=font(SANS_BOLD, 22), fill=ACCENT)

    # title, auto-fit
    max_w = W - 64 - 64
    size = 64
    while size >= 40:
        f = font(SERIF_BOLD, size)
        lines = wrap(d, title, f, max_w)
        line_h = int(size * 1.16)
        if len(lines) <= 4 and len(lines) * line_h <= 300:
            break
        size -= 2
    y = 172
    for ln in lines[:5]:
        d.text((64, y), ln, font=f, fill=NAVY)
        y += line_h

    # bottom row
    d.text((64, H - 62), "koreapocketguide.com", font=font(SANS_BOLD, 21), fill=NAVY)
    right = f"Checked {build.pretty_date(updated)}"
    rw = d.textlength(right, font=font(SANS, 20))
    d.text((W - 64 - rw, H - 60), right, font=font(SANS, 20), fill=MUTED)

    out = OG_DIR / f"{slug}.png"
    img.save(out, optimize=True)
    return out


def make_default_og():
    img = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 18, H], fill=ACCENT)

    logo = Image.open(STATIC / "logo-512.png").convert("RGBA").resize((76, 76), Image.LANCZOS)
    img.paste(logo, (64, 58), logo)
    draw_spaced(d, (158, 78), "KOREA POCKET GUIDE", font(SANS_BOLD, 23), (255, 255, 255), spacing=3)

    f = font(SERIF_BOLD, 88)
    d.text((64, 190), "Korea, without", font=f, fill="white")
    d.text((64, 292), "the guesswork.", font=f, fill="white")

    d.line([(64, 416), (160, 416)], fill=ACCENT, width=5)
    sub = font(SANS, 26)
    lines = wrap(d, "Practical English guides for traveling and living in South Korea \u2014 transport, money, apps, everyday tips.", sub, W - 128)
    y = 444
    for ln in lines[:3]:
        d.text((64, y), ln, font=sub, fill=(216, 208, 190))
        y += 36

    d.text((64, H - 54), "koreapocketguide.com", font=font(SANS_BOLD, 21), fill="white")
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
