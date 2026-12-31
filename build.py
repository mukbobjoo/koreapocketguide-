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
    "Hanok houses along Bukchon-ro 11-gil in Seoul in early-morning light"
)
HERO_CAPTION = (
    "Early-morning light on Bukchon-ro 11-gil, a hanok-lined lane in Seoul."
)

# Photo credits for the Wikimedia Commons photographs that replaced AI images
# in batch 1 (2026-12-31, Codex-reviewed #51/#52). Keys are the site image paths
# used in Markdown / front matter / build.py. Each renders as:
#   Photo: <author>, <license link>, <modification notes> · <source link>
# BY-SA adaptations carry the same licence as the original.
PHOTO_CREDITS = {
    "/assets/images/site/hero-seoul.webp": {
        "author": "Basile Morin",
        "license": "CC BY-SA 4.0",
        "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
        "source": "https://commons.wikimedia.org/wiki/File:Bukchon-ro_11-gil_street_with_hanok_houses_at_sunrise_in_Bukchon_Hanok_Village_Seoul.jpg",
        "notes": ["cropped"],
    },
    "/assets/images/guides/incheon-airport-to-seoul-arex-vs-bus/01.webp": {
        "author": "Wei-Te Wong from Taipei City, Taiwan, Republic of China",
        "license": "CC BY-SA 2.0",
        "license_url": "https://creativecommons.org/licenses/by-sa/2.0/",
        "source": "https://commons.wikimedia.org/wiki/File:Wongwt_%E9%A6%96%E7%88%BE%E6%A9%9F%E5%A0%B4%E5%BF%AB%E9%90%B5_(16508689563).jpg",
        "notes": ["cropped"],
    },
    "/assets/images/guides/kakaomap-naver-map-english/cover.webp": {
        "author": "Bgag",
        "license": "CC0",
        "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
        "source": "https://commons.wikimedia.org/wiki/File:Bukchon_Hanok_Village_07.jpg",
        "notes": ["cropped"],
    },
    "/assets/images/guides/korea-travel-apps-before-you-fly/cover.webp": {
        "author": "Narubaru7",
        "license": "CC BY 4.0",
        "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "source": "https://commons.wikimedia.org/wiki/File:%EC%9D%B8%EC%B2%9C%EA%B3%B5%ED%95%ADT2_%EC%B2%B4%ED%81%AC%EC%9D%B8F_2024.jpg",
        "notes": ["cropped"],
    },
    "/assets/images/guides/korea-travel-apps-before-you-fly/02.webp": {
        "author": "Tristan Surtel",
        "license": "CC BY-SA 4.0",
        "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
        "source": "https://commons.wikimedia.org/wiki/File:Namdaemun-ro_and_Aloft_Seoul_Myeongdong_by_night.jpg",
        "notes": ["cropped"],
    },
    "/assets/images/guides/korean-convenience-store-guide/cover.webp": {
        "author": "Choi Kwang-mo",
        "license": "CC0",
        "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
        "source": "https://commons.wikimedia.org/wiki/File:2020-07-06_things_places_in_south_korea_IMG_2734.jpg",
        "notes": ["cropped", "plate"],
    },
    "/assets/images/guides/korean-convenience-store-guide/03.webp": {
        "author": "Choi Kwang-mo",
        "license": "CC0",
        "license_url": "https://creativecommons.org/publicdomain/zero/1.0/",
        "source": "https://commons.wikimedia.org/wiki/File:20200710_023814_things_places_in_south_korea_IMG_3177.jpg",
        "notes": ["cropped"],
    },
    "/assets/images/guides/papago-translation-app-korea/02.webp": {
        "author": "kallerna",
        "license": "CC BY-SA 4.0",
        "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
        "source": "https://commons.wikimedia.org/wiki/File:Dongdaemun_Shopping_Complex,_Seoul_2.jpg",
        "notes": ["cropped"],
    },
    "/assets/images/guides/paying-in-south-korea-foreigner/01.webp": {
        "author": "kallerna",
        "license": "CC BY-SA 4.0",
        "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
        "source": "https://commons.wikimedia.org/wiki/File:Dongdaemun_Shopping_Complex,_Seoul_4.jpg",
        "notes": ["cropped"],
    },
    # Round 2 (2026-12-31, Pachat #106): remaining AI images replaced with real
    # Wikimedia Commons photographs (13 photos, kpg-real-final.md).
    "/assets/images/guides/papago-translation-app-korea/cover.webp": {
        "author": "Arumdaum",
        "license": "CC0",
        "license_url": "https://creativecommons.org/publicdomain/zero/1.0/deed.en",
        "source": "https://commons.wikimedia.org/wiki/File:Gugil_Ttaro_gukbap.jpg",
        "notes": ["cropped"],
    },
    "/assets/images/guides/korea-travel-apps-before-you-fly/03.webp": {
        "author": "LittleT889",
        "license": "CC BY 4.0",
        "license_url": "https://creativecommons.org/licenses/by/4.0",
        "source": "https://commons.wikimedia.org/wiki/File:%EC%86%8C%EB%A8%B8%EB%A6%AC%EA%B5%AD%EB%B0%A5.jpg",
        "notes": ["cropped"],
    },
    "/assets/images/guides/korean-convenience-store-guide/01.webp": {
        "author": "lazy fri13th",
        "license": "CC BY 2.0",
        "license_url": "https://creativecommons.org/licenses/by/2.0",
        "source": "https://commons.wikimedia.org/wiki/File:24_hours_Ramyeon_Ramen_convenience_store_(South_Korea).jpg",
        "notes": ["cropped"],
    },
    "/assets/images/guides/korean-convenience-store-guide/02.webp": {
        "author": "최광모",
        "license": "CC BY-SA 4.0",
        "license_url": "https://creativecommons.org/licenses/by-sa/4.0",
        "source": "https://commons.wikimedia.org/wiki/File:20150209%ED%8E%B8%EC%9D%98%EC%A0%90288.jpg",
        "notes": ["cropped"],
    },
    "/assets/images/guides/tmoney-vs-climate-card/cover.webp": {
        "author": "MNXANL",
        "license": "CC BY-SA 4.0",
        "license_url": "https://creativecommons.org/licenses/by-sa/4.0",
        "source": "https://commons.wikimedia.org/wiki/File:202403_Concourse_of_Hongik_University_Station.jpg",
        "notes": ["cropped"],
    },
    "/assets/images/guides/tmoney-vs-climate-card/01.webp": {
        "author": "Takeshi Aida from Hong Kong, Hong Kong",
        "license": "CC BY-SA 4.0",
        "license_url": "https://creativecommons.org/licenses/by-sa/4.0",
        "source": "https://commons.wikimedia.org/wiki/File:Seoul_Metro_2000_(4th-gen),_Line_2,_Gangbyeon_(20250817).jpg",
        "notes": ["cropped"],
    },
    "/assets/images/guides/tmoney-vs-climate-card/02.webp": {
        "author": "MatthieuRicard",
        "license": "CC0",
        "license_url": "https://creativecommons.org/publicdomain/zero/1.0/deed.en",
        "source": "https://commons.wikimedia.org/wiki/File:2020-03-13_19.25.30_%EA%B0%95%EC%9B%90%EB%8F%84_%EC%9B%90%EC%A3%BC%EC%8B%9C_%EB%82%A8%EC%9B%90%EB%A1%9C527%EB%B2%88%EA%B8%B8.jpg",
        "notes": ["cropped"],
    },
    "/assets/images/guides/paying-in-south-korea-foreigner/cover.webp": {
        "author": "Asacyan",
        "license": "CC BY-SA 3.0",
        "license_url": "https://creativecommons.org/licenses/by-sa/3.0",
        "source": "https://commons.wikimedia.org/wiki/File:Gwangmyeong_01.jpg",
        "notes": ["cropped"],
    },
    "/assets/images/guides/paying-in-south-korea-foreigner/02.webp": {
        "author": "Choikwangmo25",
        "license": "CC0",
        "license_url": "https://creativecommons.org/publicdomain/zero/1.0/deed.en",
        "source": "https://commons.wikimedia.org/wiki/File:2025-10-14_17.17.07_Incheon_International_Airport.jpg",
        "notes": ["cropped"],
    },
    "/assets/images/guides/kakaomap-naver-map-english/01.webp": {
        "author": "S h y numis",
        "license": "CC BY-SA 4.0",
        "license_url": "https://creativecommons.org/licenses/by-sa/4.0",
        "source": "https://commons.wikimedia.org/wiki/File:Ikseon-dong_%EC%9D%B5%EC%84%A0%EB%8F%99_October_1_2020_10.jpg",
        "notes": ["cropped"],
    },
    "/assets/images/guides/kakaomap-naver-map-english/02.webp": {
        "author": "Striker9498",
        "license": "CC0",
        "license_url": "https://creativecommons.org/publicdomain/zero/1.0/deed.en",
        "source": "https://commons.wikimedia.org/wiki/File:20250108_%EC%84%9C%EC%9A%B8%EC%97%AD.jpg",
        "notes": ["cropped"],
    },
    "/assets/images/guides/incheon-airport-to-seoul-arex-vs-bus/cover.webp": {
        "author": "MNXANL",
        "license": "CC BY-SA 4.0",
        "license_url": "https://creativecommons.org/licenses/by-sa/4.0",
        "source": "https://commons.wikimedia.org/wiki/File:202403_AREX_Outbound_Platform_of_Hongik_University_Station.jpg",
        "notes": ["cropped"],
    },
    "/assets/images/guides/incheon-airport-to-seoul-arex-vs-bus/03.webp": {
        "author": "Striker9498",
        "license": "CC0",
        "license_url": "https://creativecommons.org/publicdomain/zero/1.0/deed.en",
        "source": "https://commons.wikimedia.org/wiki/File:20241230_GTX-A_%EC%84%9C%EC%9A%B8%EC%97%AD_%ED%99%98%EC%8A%B9%ED%86%B5%EB%A1%9C2.jpg",
        "notes": ["cropped"],
    },
}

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
        "image_alt": "AREX platform at Hongik University Station with a sign toward Incheon International Airport",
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
        "image_alt": "Ticket and transit card top-up machines under a subway map",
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
        "image_alt": "Street-name sign for Bukchon-ro 11da-gil in Korean, English, Chinese and Japanese",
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
        "image_alt": "A GS25 convenience store lit up at night in Wonju, South Korea",
    },
]
CAT_BY_SLUG = {c["slug"]: c for c in CATEGORIES}

# --------------------------------------------------------------------------
# Languages (i18n). English lives at the site root; Spanish at /es/; Japanese
# at /ja/. Translated bodies + front matter live in:
#     content/i18n/<lang>/posts/<slug>.md   (same slug as content/posts/<slug>.md)
#     content/i18n/<lang>/pages/<slug>.md   (same slug as content/pages/<slug>.md)
# The English front matter stays the source of truth for date / updated /
# category / slug / images; a translation file only overrides title,
# description, keywords, cover_alt, cover_caption and the Markdown body.
# Internal links written the English way (/guides/..., /category/..., /about/…)
# are rewritten with the language prefix automatically at render time.
# --------------------------------------------------------------------------
LANGUAGES = [
    {"code": "en", "prefix": "", "html_locale": "en", "og_locale": "en_US", "short": "EN", "name": "English"},
    {"code": "es", "prefix": "/es", "html_locale": "es", "og_locale": "es_ES", "short": "ES", "name": "Espa\u00f1ol"},
    {"code": "ja", "prefix": "/ja", "html_locale": "ja", "og_locale": "ja_JP", "short": "JA", "name": "\u65e5\u672c\u8a9e"},
]
LANG_BY_CODE = {l["code"]: l for l in LANGUAGES}
LANG_CODES = [l["code"] for l in LANGUAGES]


def lang_prefix(lang: str) -> str:
    return LANG_BY_CODE[lang]["prefix"]


CAT_I18N = {
    "es": {
        "transport-maps": {
            "name": "Transporte y mapas",
            "blurb": "Traslados desde el aeropuerto, b\u00e1sicos de metro y autob\u00fas, tarjetas de transporte y las apps de mapas que s\u00ed funcionan en Corea.",
            "desc": "C\u00f3mo ir del aeropuerto a Se\u00fal, qu\u00e9 tarjeta de transporte te conviene seg\u00fan tu viaje y c\u00f3mo moverte con Naver Map y KakaoMap en ingl\u00e9s.",
            "image_alt": "Un and\u00e9n del AREX en la estaci\u00f3n de la Universidad Hongik con un cartel hacia el Aeropuerto Internacional de Incheon",
        },
        "money-tax": {
            "name": "Dinero e impuestos",
            "blurb": "Tarjetas, efectivo, tarjetas prepago, cajeros, devoluci\u00f3n de impuestos y las reglas de dinero que los visitantes aprenden a las malas.",
            "desc": "Pagar en Corea sin sorpresas: tarjetas extranjeras, efectivo, WOWPASS, cajeros, propinas y c\u00f3mo reclamar tu reembolso de IVA antes de volar a casa.",
            "image_alt": "M\u00e1quinas expendedoras de billetes y de recarga de tarjetas de transporte bajo un mapa del metro",
        },
        "apps-connectivity": {
            "name": "Apps y conectividad",
            "blurb": "Kakao, Naver, mapas, taxis, SIM y las apps que vale la pena instalar antes de aterrizar.",
            "desc": "Las apps que hacen que Corea funcione, empezando por las dos apps de mapas que todo visitante deber\u00eda instalar antes de subir al avi\u00f3n.",
            "image_alt": "Placa con el nombre de la calle Bukchon-ro 11da-gil en coreano, ingl\u00e9s, chino y japon\u00e9s",
        },
        "daily-life-culture": {
            "name": "Vida diaria y cultura",
            "blurb": "Tiendas de conveniencia, cafeter\u00edas, etiqueta y h\u00e1bitos cotidianos que hacen que Corea tenga sentido.",
            "desc": "La vida cotidiana en Corea, explicada para reci\u00e9n llegados: tiendas de conveniencia, comida, peque\u00f1as normas sociales y h\u00e1bitos que los locales ya ni notan.",
            "image_alt": "Una tienda de conveniencia GS25 iluminada de noche en Wonju, Corea del Sur",
        },
    },
    "ja": {
        "transport-maps": {
            "name": "\u4ea4\u901a\u30fb\u5730\u56f3",
            "blurb": "\u7a7a\u6e2f\u304b\u3089\u306e\u30a2\u30af\u30bb\u30b9\u3001\u5730\u4e0b\u9244\u30fb\u30d0\u30b9\u306e\u57fa\u672c\u3001\u4ea4\u901a\u30ab\u30fc\u30c9\u3001\u305d\u3057\u3066\u97d3\u56fd\u3067\u672c\u5f53\u306b\u4f7f\u3048\u308b\u5730\u56f3\u30a2\u30d7\u30ea\u3002",
            "desc": "\u7a7a\u6e2f\u304b\u3089\u30bd\u30a6\u30eb\u3078\u306e\u884c\u304d\u65b9\u3001\u65c5\u884c\u30b9\u30bf\u30a4\u30eb\u5225\u306b\u304a\u5f97\u306a\u4ea4\u901a\u30ab\u30fc\u30c9\u3001Naver Map\u3068KakaoMap\u3092\u82f1\u8a9e\u3067\u4f7f\u3046\u30b3\u30c4\u3002",
            "image_alt": "仁川国際空港方面の案内が出た弘大入口駅のAREXホーム",
        },
        "money-tax": {
            "name": "\u304a\u91d1\u30fb\u7a0e\u91d1",
            "blurb": "カード、現金、プリペイドカード、ATM、税金還付——旅行者がつまずきがちなお金のルール。",
            "desc": "\u97d3\u56fd\u3067\u9a5a\u304b\u305a\u306b\u652f\u6255\u3046\u305f\u3081\u306b\uff1a\u6d77\u5916\u30ab\u30fc\u30c9\u3001\u73fe\u91d1\u3001WOWPASS\u3001ATM\u3001\u30c1\u30c3\u30d7\u3001\u305d\u3057\u3066\u5e30\u56fd\u524d\u306b\u53d7\u3051\u53d6\u308b\u4ed8\u52a0\u4fa1\u5024\u7a0e\u306e\u9084\u4ed8\u65b9\u6cd5\u3002",
            "image_alt": "地下鉄路線図の下に並ぶ、きっぷ販売機と交通カードのチャージ機",
        },
        "apps-connectivity": {
            "name": "\u30a2\u30d7\u30ea\u30fb\u901a\u4fe1",
            "blurb": "Kakao\u3001Naver\u3001\u5730\u56f3\u3001\u30bf\u30af\u30b7\u30fc\u3001SIM\u2014\u2014\u642d\u4e57\u524d\u306b\u30a4\u30f3\u30b9\u30c8\u30fc\u30eb\u3057\u3066\u304a\u304d\u305f\u3044\u30a2\u30d7\u30ea\u3002",
            "desc": "\u97d3\u56fd\u3092\u30b9\u30e0\u30fc\u30ba\u306b\u3059\u308b\u30a2\u30d7\u30ea\u305f\u3061\u3002\u307e\u305a\u306f\u642d\u4e57\u524d\u306b\u5fc5\u305a\u5165\u308c\u3066\u304a\u304d\u305f\u3044 2\u3064\u306e\u5730\u56f3\u30a2\u30d7\u30ea\u304b\u3089\u3002",
            "image_alt": "韓国語・英語・中国語・日本語で書かれた北村路11ダギルの道路名表示板",
        },
        "daily-life-culture": {
            "name": "\u65e5\u5e38\u30fb\u6587\u5316",
            "blurb": "\u30b3\u30f3\u30d3\u30cb\u3001\u30ab\u30d5\u30a7\u3001\u30de\u30ca\u30fc\u3001\u305d\u3057\u3066\u97d3\u56fd\u3092\u7406\u89e3\u3059\u308b\u305f\u3081\u306e\u65e5\u3005\u306e\u7fd2\u6163\u3002",
            "desc": "\u97d3\u56fd\u306e\u65e5\u5e38\u751f\u6d3b\u3092\u65b0\u751f\u6d3b\u8005\u5411\u3051\u306b\u89e3\u8aac\uff1a\u30b3\u30f3\u30d3\u30cb\u3001\u98df\u3079\u7269\u3001\u3061\u3087\u3063\u3068\u3057\u305f\u30de\u30ca\u30fc\u3001\u5730\u5143\u306e\u4eba\u304c\u5f53\u305f\u308a\u524d\u306b\u3057\u3066\u3044\u308b\u7fd2\u6163\u3002",
            "image_alt": "夜に明るく灯る韓国・原州（ウォンジュ）のGS25コンビニ",
        },
    },
}


AUTHOR_I18N = {
    "es": {
        "role": "Local de Se\u00fal \u00b7 Pap\u00e1 y gu\u00eda",
        "bio": "Vivo en Se\u00fal como pap\u00e1 local y escribo los consejos honestos y cotidianos sobre Corea que ojal\u00e1 todo primer visitante tuviera: desde sobrevivir a los transbordos del metro hasta encontrar los mejores snacks de tienda de conveniencia.",
    },
    "ja": {
        "role": "\u30bd\u30a6\u30eb\u5728\u4f4f\u30fb\u30d1\u30d1\uff06\u30ac\u30a4\u30c9",
        "bio": "\u30bd\u30a6\u30eb\u5728\u4f4f\u306e\u30d1\u30d1\u304c\u3001\u521d\u3081\u3066\u306e\u97d3\u56fd\u65c5\u884c\u3067\u77e5\u3063\u3066\u304a\u304d\u305f\u304b\u3063\u305f\u672c\u5f53\u306e\u30b3\u30c4\u3092\u66f8\u3044\u3066\u3044\u307e\u3059\u3002\u5730\u4e0b\u9244\u306e\u4e57\u308a\u63db\u3048\u304b\u3089\u30b3\u30f3\u30d3\u30cb\u306e\u304a\u83d3\u5b50\u9078\u3073\u307e\u3067\u3001\u6bce\u65e5\u306e\u66ae\u3089\u3057\u304b\u3089\u751f\u307e\u308c\u305f\u5b9f\u7528\u7684\u306a\u30ac\u30a4\u30c9\u3067\u3059\u3002",
    },
}


def author_meta(lang: str = "en") -> dict:
    a = dict(AUTHOR)
    if lang in AUTHOR_I18N:
        a.update(AUTHOR_I18N[lang])
        a["url"] = lang_prefix(lang) + "/about/"
    return a


def cat_i18n(slug: str, lang: str = "en") -> dict:
    base = CAT_BY_SLUG[slug]
    if lang == "en":
        return base
    d = CAT_I18N[lang][slug]
    return {**base, "name": d["name"], "blurb": d["blurb"], "desc": d["desc"], "image_alt": d["image_alt"]}


UI = {
    "en": {
        "lang_label": "Language",
        "skip": "Skip to content",
        "brand_home": "Korea Pocket Guide home",
        "nav_label": "Primary",
        "search_label": "Search guides",
        "about": "About",
        "tagline": SITE["tagline"],
        "site_description": SITE["description"],
        "footer_byline": "Written in Seoul by <a href=\"{about_url}\">{author}</a> &middot; {role}",
        "footer_guides": "Guides",
        "footer_site": "Site",
        "footer_about": "About",
        "footer_contact": "Contact",
        "footer_privacy": "Privacy Policy",
        "footer_terms": "Terms of Use",
        "footer_disclosure": "Affiliate Disclosure",
        "footer_rss": "RSS Feed",
        "footer_bottom": "&copy; 2026 Korea Pocket Guide. Independent guide, not affiliated with any government, airport, transit operator or brand mentioned. Details such as fares and hours change; confirm with official sources before you travel. <a href=\"{about_url}\">About this site</a> &middot; <a href=\"{privacy_url}\">Privacy</a> &middot; <a href=\"{terms_url}\">Terms</a> &middot; <a href=\"{disclosure_url}\">Affiliate Disclosure</a>",
        "breadcrumb_label": "Breadcrumb",
        "home_word": "Home",
        "author_about": "About {name} &rarr;",
        "last_updated": "Last updated:",
        "min_read": "{n} min read",
        "hero_title": "South Korea,<br>in your pocket.",
        "hero_lede": "Practical guides, hidden tips, and transit hacks for exploring Korea like a local.",
        "search_placeholder": "Search destinations, cafes, subway lines...",
        "search_results": "Search results",
        "search_empty": "No guides match \u201c{q}\u201d. Try \u201cairport\u201d, \u201ccard\u201d or \u201cconvenience\u201d.",
        "hero_tags_label": "Popular tags:",
        "hero_grid_label": "Browse guides by topic",
        "pill_seoul": "SEOUL \u00b7 5 GUIDES",
        "pill_rec": "RECOMMENDED",
        "pill_apps": "APPS & MAPS",
        "pill_transit": "TRANSIT GUIDE",
        "pill_daily": "DAILY LIFE",
        "tile_kakao": "KakaoMap & Naver Map in English",
        "tile_tmoney": "T-money vs Climate Card: Which Saves More?",
        "featured_heading": "Featured Guides for 2026",
        "filter_label": "Filter guides by category",
        "tab_all": "All",
        "filter_empty": "No guides in this category yet.",
        "behind_eyebrow": "Behind the notebook",
        "home_hi": "Hi, I&rsquo;m {name}.",
        "home_author_para": "These guides start from ordinary days in Seoul &mdash; a commute through Hongdae, a late-night run to the convenience store, a card that would not tap at the gate &mdash; and then get checked, number by number, against the official sources before they are published.",
        "browse_eyebrow": "Browse by category",
        "cats_heading": "Find your topic",
        "cats_para": "Four areas cover almost every question we get asked about traveling and living in South Korea.",
        "cat_count_one": "{count} guide",
        "cat_count_other": "{count} guides",
        "explore": "Explore {name} &rarr;",
        "how_eyebrow": "How I work",
        "why_heading": "Guides you can check.",
        "why_para": "Korea changes its fares, apps and rules quickly. Every guide on this site is dated, written in plain English by someone who lives here, and checked against official sources &mdash; not copied from other blogs.",
        "why_link": "Read more about Korea Pocket Guide &rarr;",
        "why1_title": "Checked, then dated",
        "why1_text": "I list the date I last verified fares, times and rules, so you know how fresh the numbers are.",
        "why2_title": "Written in Seoul",
        "why2_text": "Practical, on-the-ground advice &mdash; not a listicle rewritten from a press release.",
        "why3_title": "No sponsored picks",
        "why3_text": "I do not take payment to recommend a card, app or shop. When I compare options, I say who each one suits.",
        "hero_alt": HERO_IMAGE_ALT,
        "hero_caption": HERO_CAPTION,
        "credit_photo": "Photo:",
        "credit_notes": {"cropped": "cropped", "plate": "licence plate blurred"},
        "credit_source": "Wikimedia Commons",
        "sources_label": "Sources",
        "tile_kakao_alt": "Street-name sign for Bukchon-ro 11da-gil in Korean, English, Chinese and Japanese",
        "tile_tmoney_alt": "Concourse of Hongik University Station in Seoul with fare gates",
        "tile_daily_alt": "A GS25 convenience store lit up at night in Wonju, South Korea",
        "hero_tags": [
            ("Airport to Seoul", "/guides/incheon-airport-to-seoul-arex-vs-bus/"),
            ("T-money vs Climate Card", "/guides/tmoney-vs-climate-card/"),
            ("Subway & Maps", "/category/transport-maps/"),
            ("KakaoMap & Naver Map", "/guides/kakaomap-naver-map-english/"),
            ("Paying in Korea", "/guides/paying-in-south-korea-foreigner/"),
            ("Convenience Stores", "/guides/korean-convenience-store-guide/"),
        ],
        "in_this_guide": "In this guide",
        "by": "By",
        "published": "Published",
        "updated": "Updated",
        "facts_checked": "Facts checked December 2026",
        "keep_reading": "Keep reading",
        "category_eyebrow": "Category",
        "keep_exploring": "Keep exploring",
        "category_title": "{name} Guides",
    },
    "es": {
        "lang_label": "Idioma",
        "skip": "Saltar al contenido",
        "brand_home": "Inicio de Korea Pocket Guide",
        "nav_label": "Principal",
        "search_label": "Buscar gu\u00edas",
        "about": "Acerca de",
        "tagline": "Gu\u00edas pr\u00e1cticas para viajar y vivir en Corea del Sur \u2014 transporte, dinero, apps y consejos del d\u00eda a d\u00eda.",
        "site_description": "Gu\u00edas pr\u00e1cticas para viajar y vivir en Corea del Sur \u2014 transporte, dinero, apps y consejos del d\u00eda a d\u00eda. Escritas en Se\u00fal y comprobadas con fuentes oficiales.",
        "footer_byline": "Escrito en Se\u00fal por <a href=\"{about_url}\">{author}</a> &middot; {role}",
        "footer_guides": "Gu\u00edas",
        "footer_site": "Sitio",
        "footer_about": "Acerca de",
        "footer_contact": "Contacto",
        "footer_privacy": "Pol\u00edtica de privacidad",
        "footer_terms": "T\u00e9rminos de uso",
        "footer_disclosure": "Divulgaci\u00f3n de afiliaci\u00f3n",
        "footer_rss": "Feed RSS",
        "footer_bottom": "&copy; 2026 Korea Pocket Guide. Gu\u00eda independiente, no afiliada a ning\u00fan gobierno, aeropuerto, operador de transporte ni marca mencionada. Los detalles como tarifas y horarios cambian; confirma con fuentes oficiales antes de viajar. <a href=\"{about_url}\">Sobre este sitio</a> &middot; <a href=\"{privacy_url}\">Privacidad</a> &middot; <a href=\"{terms_url}\">T\u00e9rminos</a> &middot; <a href=\"{disclosure_url}\">Divulgaci\u00f3n de afiliaci\u00f3n</a>",
        "breadcrumb_label": "Migas de pan",
        "home_word": "Inicio",
        "author_about": "Acerca de {name} &rarr;",
        "last_updated": "\u00daltima actualizaci\u00f3n:",
        "min_read": "{n} min de lectura",
        "hero_title": "Corea del Sur,<br>en tu bolsillo.",
        "hero_lede": "Gu\u00edas pr\u00e1cticas, consejos que no est\u00e1n en otros blogs y trucos de transporte para recorrer Corea como un local.",
        "search_placeholder": "Busca destinos, cafeter\u00edas, l\u00edneas de metro...",
        "search_results": "Resultados de b\u00fasqueda",
        "search_empty": "Ninguna gu\u00eda coincide con \u201c{q}\u201d. Prueba con \u201caeropuerto\u201d, \u201ctarjeta\u201d o \u201cconveniencia\u201d.",
        "hero_tags_label": "Etiquetas populares:",
        "hero_grid_label": "Explorar gu\u00edas por tema",
        "pill_seoul": "SE\u00daL \u00b7 {n} GU\u00cdAS",
        "pill_rec": "RECOMENDADO",
        "pill_apps": "APPS Y MAPAS",
        "pill_transit": "GU\u00cdA DE TRANSPORTE",
        "pill_daily": "VIDA DIARIA",
        "tile_kakao": "KakaoMap y Naver Map en ingl\u00e9s",
        "tile_tmoney": "T-money o Climate Card: \u00bfcu\u00e1l ahorra m\u00e1s?",
        "featured_heading": "Gu\u00edas destacadas de 2026",
        "filter_label": "Filtrar gu\u00edas por categor\u00eda",
        "tab_all": "Todas",
        "filter_empty": "A\u00fan no hay gu\u00edas en esta categor\u00eda.",
        "behind_eyebrow": "Detr\u00e1s del cuaderno",
        "home_hi": "Hola, soy {name}.",
        "home_author_para": "Estas gu\u00edas nacen de d\u00edas normales en Se\u00fal &mdash; un trayecto por Hongdae, una salida nocturna a la tienda de conveniencia, una tarjeta que no pasaba en el torniquete &mdash; y luego se comprueban, cifra por cifra, con las fuentes oficiales antes de publicarse.",
        "browse_eyebrow": "Explorar por categor\u00eda",
        "cats_heading": "Encuentra tu tema",
        "cats_para": "Cuatro \u00e1reas cubren casi todas las preguntas que recibimos sobre viajar y vivir en Corea del Sur.",
        "cat_count_one": "{count} gu\u00eda",
        "cat_count_other": "{count} gu\u00edas",
        "explore": "Explorar {name} &rarr;",
        "how_eyebrow": "C\u00f3mo trabajo",
        "why_heading": "Gu\u00edas que puedes comprobar.",
        "why_para": "Corea cambia r\u00e1pido sus tarifas, apps y normas. Cada gu\u00eda de este sitio lleva fecha, est\u00e1 escrita en espa\u00f1ol claro por alguien que vive aqu\u00ed y se revisa con fuentes oficiales &mdash; no est\u00e1 copiada de otros blogs.",
        "why_link": "Lee m\u00e1s sobre Korea Pocket Guide &rarr;",
        "why1_title": "Comprobado y con fecha",
        "why1_text": "Indico la fecha en que verifiqu\u00e9 por \u00faltima vez tarifas, horarios y normas, para que sepas cu\u00e1n recientes son los datos.",
        "why2_title": "Escrito en Se\u00fal",
        "why2_text": "Consejos pr\u00e1cticos y de primera mano &mdash; no una lista reescrita a partir de un comunicado de prensa.",
        "why3_title": "Sin recomendaciones pagadas",
        "why3_text": "No cobro por recomendar una tarjeta, app o tienda. Cuando comparo opciones, digo a qui\u00e9n le conviene cada una.",
        "hero_alt": "Casas hanok a lo largo de Bukchon-ro 11-gil en Se\u00fal con la luz de primera hora de la ma\u00f1ana",
        "hero_caption": "Luz de primera hora de la ma\u00f1ana en Bukchon-ro 11-gil, un callej\u00f3n de hanok en Se\u00fal.",
        "credit_photo": "Foto:",
        "credit_notes": {"cropped": "recortada", "plate": "matr\u00edcula difuminada"},
        "credit_source": "Wikimedia Commons",
        "sources_label": "Fuentes",
        "tile_kakao_alt": "Placa con el nombre de la calle Bukchon-ro 11da-gil en coreano, ingl\u00e9s, chino y japon\u00e9s",
        "tile_tmoney_alt": "Vest\u00edbulo de la estaci\u00f3n de la Universidad Hongik en Se\u00fal con torniquetes",
        "tile_daily_alt": "Una tienda de conveniencia GS25 iluminada de noche en Wonju, Corea del Sur",
        "hero_tags": [
            ("Aeropuerto a Se\u00fal", "/guides/incheon-airport-to-seoul-arex-vs-bus/"),
            ("T-money o Climate Card", "/guides/tmoney-vs-climate-card/"),
            ("Metro y mapas", "/category/transport-maps/"),
            ("KakaoMap y Naver Map", "/guides/kakaomap-naver-map-english/"),
            ("Pagar en Corea", "/guides/paying-in-south-korea-foreigner/"),
            ("Tiendas de conveniencia", "/guides/korean-convenience-store-guide/"),
        ],
        "in_this_guide": "En esta gu\u00eda",
        "by": "Por",
        "published": "Publicado",
        "updated": "Actualizado",
        "facts_checked": "Datos comprobados en diciembre de 2026",
        "keep_reading": "Sigue leyendo",
        "category_eyebrow": "Categor\u00eda",
        "keep_exploring": "Sigue explorando",
        "category_title": "{name}: gu\u00edas",
    },
    "ja": {
        "lang_label": "\u8a00\u8a9e",
        "skip": "\u672c\u6587\u3078\u30b9\u30ad\u30c3\u30d7",
        "brand_home": "Korea Pocket Guide \u30db\u30fc\u30e0",
        "nav_label": "\u30e1\u30a4\u30f3\u30e1\u30cb\u30e5\u30fc",
        "search_label": "\u30ac\u30a4\u30c9\u3092\u691c\u7d22",
        "about": "\u3053\u306e\u30b5\u30a4\u30c8\u306b\u3064\u3044\u3066",
        "tagline": "\u97d3\u56fd\u3092\u65c5\u3059\u308b\u30fb\u66ae\u3089\u3059\u305f\u3081\u306e\u5b9f\u7528\u30ac\u30a4\u30c9 \u2014 \u4ea4\u901a\u3001\u304a\u91d1\u3001\u30a2\u30d7\u30ea\u3001\u6bce\u65e5\u306e\u30b3\u30c4\u3002",
        "site_description": "\u97d3\u56fd\u3092\u65c5\u3059\u308b\u30fb\u66ae\u3089\u3059\u305f\u3081\u306e\u5b9f\u7528\u30ac\u30a4\u30c9 \u2014 \u4ea4\u901a\u3001\u304a\u91d1\u3001\u30a2\u30d7\u30ea\u3001\u6bce\u65e5\u306e\u30b3\u30c4\u3002\u30bd\u30a6\u30eb\u3067\u57f7\u7b46\u3057\u3001\u516c\u5f0f\u60c5\u5831\u3067\u78ba\u8a8d\u3057\u3066\u3044\u307e\u3059\u3002",
        "footer_byline": "\u30bd\u30a6\u30eb\u5728\u4f4f\u306e <a href=\"{about_url}\">{author}</a> \u304c\u57f7\u7b46 &middot; {role}",
        "footer_guides": "\u30ac\u30a4\u30c9",
        "footer_site": "\u30b5\u30a4\u30c8",
        "footer_about": "\u3053\u306e\u30b5\u30a4\u30c8\u306b\u3064\u3044\u3066",
        "footer_contact": "\u304a\u554f\u3044\u5408\u308f\u305b",
        "footer_privacy": "\u30d7\u30e9\u30a4\u30d0\u30b7\u30fc\u30dd\u30ea\u30b7\u30fc",
        "footer_terms": "\u5229\u7528\u898f\u7d04",
        "footer_disclosure": "\u30a2\u30d5\u30a3\u30ea\u30a8\u30a4\u30c8\u958b\u793a",
        "footer_rss": "RSS\u30d5\u30a3\u30fc\u30c9",
        "footer_bottom": "&copy; 2026 Korea Pocket Guide. \u72ec\u7acb\u7cfb\u30ac\u30a4\u30c9\u3067\u3042\u308a\u3001\u8a00\u53ca\u3057\u3066\u3044\u308b\u653f\u5e9c\u6a5f\u95a2\u30fb\u7a7a\u6e2f\u30fb\u4ea4\u901a\u4e8b\u696d\u8005\u30fb\u30d6\u30e9\u30f3\u30c9\u3068\u306f\u95a2\u4fc2\u3042\u308a\u307e\u305b\u3093\u3002\u904b\u8cc3\u3084\u6642\u9593\u306a\u3069\u306e\u60c5\u5831\u306f\u5909\u308f\u308a\u307e\u3059\u3002\u65c5\u884c\u524d\u306b\u516c\u5f0f\u60c5\u5831\u3092\u3054\u78ba\u8a8d\u304f\u3060\u3055\u3044\u3002<a href=\"{about_url}\">\u3053\u306e\u30b5\u30a4\u30c8\u306b\u3064\u3044\u3066</a> &middot; <a href=\"{privacy_url}\">\u30d7\u30e9\u30a4\u30d0\u30b7\u30fc</a> &middot; <a href=\"{terms_url}\">\u5229\u7528\u898f\u7d04</a> &middot; <a href=\"{disclosure_url}\">\u30a2\u30d5\u30a3\u30ea\u30a8\u30a4\u30c8\u958b\u793a</a>",
        "breadcrumb_label": "\u30d1\u30f3\u304f\u305a\u30ea\u30b9\u30c8",
        "home_word": "\u30db\u30fc\u30e0",
        "author_about": "{name}\u306b\u3064\u3044\u3066 &rarr;",
        "last_updated": "\u6700\u7d42\u66f4\u65b0\uff1a",
        "min_read": "\u7d04{n}\u5206",
        "hero_title": "\u97d3\u56fd\u3092\u3001<br>\u30dd\u30b1\u30c3\u30c8\u306b\u3002",
        "hero_lede": "\u5730\u5143\u306e\u4eba\u306e\u3088\u3046\u306b\u97d3\u56fd\u3092\u65c5\u3059\u308b\u305f\u3081\u306e\u5b9f\u7528\u30ac\u30a4\u30c9\u3001\u88cf\u30ef\u30b6\u3001\u4ea4\u901a\u306e\u30b3\u30c4\u3092\u307e\u3068\u3081\u307e\u3057\u305f\u3002",
        "search_placeholder": "\u884c\u304d\u5148\u3001\u30ab\u30d5\u30a7\u3001\u5730\u4e0b\u9244\u306e\u8def\u7dda\u3092\u691c\u7d22...",
        "search_results": "\u691c\u7d22\u7d50\u679c",
        "search_empty": "\u300c{q}\u300d\u306b\u4e00\u81f4\u3059\u308b\u30ac\u30a4\u30c9\u306f\u3042\u308a\u307e\u305b\u3093\u3002\u300c\u7a7a\u6e2f\u300d\u300c\u30ab\u30fc\u30c9\u300d\u300c\u30b3\u30f3\u30d3\u30cb\u300d\u3067\u8a66\u3057\u3066\u307f\u3066\u304f\u3060\u3055\u3044\u3002",
        "hero_tags_label": "\u4eba\u6c17\u306e\u30bf\u30b0\uff1a",
        "hero_grid_label": "\u30c6\u30fc\u30de\u5225\u306b\u30ac\u30a4\u30c9\u3092\u898b\u308b",
        "pill_seoul": "\u30bd\u30a6\u30eb \u00b7 \u30ac\u30a4\u30c9{n}\u672c",
        "pill_rec": "\u304a\u3059\u3059\u3081",
        "pill_apps": "\u30a2\u30d7\u30ea\u30fb\u5730\u56f3",
        "pill_transit": "\u4ea4\u901a\u30ac\u30a4\u30c9",
        "pill_daily": "\u65e5\u5e38",
        "tile_kakao": "KakaoMap\u3068Naver Map\u3092\u82f1\u8a9e\u3067\u4f7f\u3046",
        "tile_tmoney": "T-money\u3068Climate Card\u3001\u304a\u5f97\u306a\u306e\u306f\uff1f",
        "featured_heading": "2026\u5e74 \u6ce8\u76ee\u30ac\u30a4\u30c9",
        "filter_label": "\u30ab\u30c6\u30b4\u30ea\u30fc\u3067\u7d5e\u308a\u8fbc\u3080",
        "tab_all": "\u3059\u3079\u3066",
        "filter_empty": "\u3053\u306e\u30ab\u30c6\u30b4\u30ea\u30fc\u306e\u30ac\u30a4\u30c9\u306f\u307e\u3060\u3042\u308a\u307e\u305b\u3093\u3002",
        "behind_eyebrow": "\u30ce\u30fc\u30c8\u306e\u88cf\u5074",
        "home_hi": "\u3053\u3093\u306b\u3061\u306f\u3001{name}\u3067\u3059\u3002",
        "home_author_para": "\u3053\u306e\u30ac\u30a4\u30c9\u306f\u3001\u30bd\u30a6\u30eb\u3067\u306e\u4f55\u6c17\u306a\u3044\u65e5\u5e38 &mdash; \u5f18\u5927\uff08\u30db\u30f3\u30c7\uff09\u306e\u901a\u52e4\u96fb\u8eca\u3001\u6df1\u591c\u306e\u30b3\u30f3\u30d3\u30cb\u3001\u6539\u672d\u3067\u53cd\u5fdc\u3057\u306a\u304b\u3063\u305f\u30ab\u30fc\u30c9 &mdash; \u304b\u3089\u751f\u307e\u308c\u3001\u516c\u958b\u524d\u306b\u516c\u5f0f\u60c5\u5831\u3068\u4e00\u3064\u305a\u3064\u7167\u3089\u3057\u5408\u308f\u305b\u3066\u3044\u307e\u3059\u3002",
        "browse_eyebrow": "\u30ab\u30c6\u30b4\u30ea\u30fc\u304b\u3089\u63a2\u3059",
        "cats_heading": "\u30c6\u30fc\u30de\u3092\u898b\u3064\u3051\u308b",
        "cats_para": "\u97d3\u56fd\u65c5\u884c\u3068\u97d3\u56fd\u66ae\u3089\u3057\u306b\u3064\u3044\u3066\u3088\u304f\u3044\u305f\u3060\u304f\u8cea\u554f\u306f\u3001\u307b\u307c4\u3064\u306e\u30ab\u30c6\u30b4\u30ea\u30fc\u3067\u30ab\u30d0\u30fc\u3067\u304d\u307e\u3059\u3002",
        "cat_count_one": "\u30ac\u30a4\u30c9{count}\u672c",
        "cat_count_other": "\u30ac\u30a4\u30c9{count}\u672c",
        "explore": "{name}\u3092\u898b\u308b &rarr;",
        "how_eyebrow": "\u66f8\u304f\u3068\u304d\u306e\u59ff\u52e2",
        "why_heading": "\u78ba\u8a8d\u3067\u304d\u308b\u30ac\u30a4\u30c9\u3092\u3002",
        "why_para": "\u97d3\u56fd\u306f\u904b\u8cc3\u30fb\u30a2\u30d7\u30ea\u30fb\u30eb\u30fc\u30eb\u306e\u5909\u5316\u304c\u65e9\u3044\u56fd\u3067\u3059\u3002\u3053\u306e\u30b5\u30a4\u30c8\u306e\u30ac\u30a4\u30c9\u306f\u3059\u3079\u3066\u65e5\u4ed8\u3092\u660e\u8a18\u3057\u3001\u73fe\u5730\u306b\u4f4f\u3080\u4eba\u9593\u304c\u308f\u304b\u308a\u3084\u3059\u3044\u8a00\u8449\u3067\u66f8\u304d\u3001\u516c\u5f0f\u60c5\u5831\u3068\u7167\u3089\u3057\u5408\u308f\u305b\u3066\u3044\u307e\u3059\u3002\u4ed6\u306e\u30d6\u30ed\u30b0\u304b\u3089\u306e\u30b3\u30d4\u30fc\u306f\u3042\u308a\u307e\u305b\u3093\u3002",
        "why_link": "Korea Pocket Guide\u306b\u3064\u3044\u3066\u3082\u3063\u3068\u8aad\u3080 &rarr;",
        "why1_title": "\u78ba\u8a8d\u3057\u3066\u304b\u3089\u65e5\u4ed8\u3092\u6dfb\u3048\u308b",
        "why1_text": "\u904b\u8cc3\u30fb\u6642\u9593\u30fb\u30eb\u30fc\u30eb\u3092\u6700\u5f8c\u306b\u78ba\u8a8d\u3057\u305f\u65e5\u3092\u8f09\u305b\u3066\u3044\u308b\u306e\u3067\u3001\u60c5\u5831\u306e\u65b0\u3057\u3055\u3092\u81ea\u5206\u3067\u5224\u65ad\u3067\u304d\u307e\u3059\u3002",
        "why2_title": "\u30bd\u30a6\u30eb\u3067\u66f8\u3044\u3066\u3044\u308b",
        "why2_text": "\u30d7\u30ec\u30b9\u30ea\u30ea\u30fc\u30b9\u3092\u66f8\u304d\u76f4\u3057\u305f\u307e\u3068\u3081\u8a18\u4e8b\u3067\u306f\u306a\u304f\u3001\u73fe\u5730\u3067\u5b9f\u969b\u306b\u5f79\u7acb\u3064\u30a2\u30c9\u30d0\u30a4\u30b9\u3002",
        "why3_title": "\u30b9\u30dd\u30f3\u30b5\u30fc\u67a0\u306f\u3042\u308a\u307e\u305b\u3093",
        "why3_text": "\u30ab\u30fc\u30c9\u3084\u30a2\u30d7\u30ea\u3001\u304a\u5e97\u3092\u7d39\u4ecb\u3059\u308b\u5bfe\u4fa1\u306f\u53d7\u3051\u53d6\u308a\u307e\u305b\u3093\u3002\u6bd4\u8f03\u3059\u308b\u3068\u304d\u306f\u3001\u305d\u308c\u305e\u308c\u8ab0\u306b\u5411\u3044\u3066\u3044\u308b\u304b\u3092\u6b63\u76f4\u306b\u66f8\u304d\u307e\u3059\u3002",
        "hero_alt": "早朝の光に照らされたソウル・北村路11ギル沿いの韓屋",
        "hero_caption": "早朝の光が差すソウルの北村路11ギル。韓屋が並ぶ路地です。",
        "credit_photo": "写真:",
        "credit_notes": {"cropped": "トリミング済み", "plate": "ナンバープレート加工あり"},
        "credit_source": "Wikimedia Commons",
        "sources_label": "出典",
        "tile_kakao_alt": "韓国語・英語・中国語・日本語で書かれた北村路11ダギルの道路名表示板",
        "tile_tmoney_alt": "改札が並ぶソウル・弘大入口駅（ホンデイック）のコンコース",
        "tile_daily_alt": "夜に明るく灯る韓国・原州（ウォンジュ）のGS25コンビニ",
        "hero_tags": [
            ("\u7a7a\u6e2f\u304b\u3089\u30bd\u30a6\u30eb\u3078", "/guides/incheon-airport-to-seoul-arex-vs-bus/"),
            ("T-money\u3068Climate Card", "/guides/tmoney-vs-climate-card/"),
            ("\u5730\u4e0b\u9244\u30fb\u5730\u56f3", "/category/transport-maps/"),
            ("KakaoMap\u30fbNaver Map", "/guides/kakaomap-naver-map-english/"),
            ("\u97d3\u56fd\u3067\u306e\u652f\u6255\u3044", "/guides/paying-in-south-korea-foreigner/"),
            ("\u30b3\u30f3\u30d3\u30cb", "/guides/korean-convenience-store-guide/"),
        ],
        "in_this_guide": "\u3053\u306e\u30ac\u30a4\u30c9\u306e\u76ee\u6b21",
        "by": "\u57f7\u7b46",
        "published": "\u516c\u958b",
        "updated": "\u66f4\u65b0",
        "facts_checked": "2026\u5e7412\u6708\u6642\u70b9\u3067\u78ba\u8a8d",
        "keep_reading": "\u3042\u308f\u305b\u3066\u8aad\u3080",
        "category_eyebrow": "\u30ab\u30c6\u30b4\u30ea\u30fc",
        "keep_exploring": "\u3082\u3063\u3068\u898b\u308b",
        "category_title": "{name}\u306e\u30ac\u30a4\u30c9",
    },
}


def localize_url(url: str, lang: str) -> str:
    """Prefix a root-relative site path with the language prefix (es/ja only)."""
    prefix = lang_prefix(lang)
    if not prefix or not url.startswith("/") or url.startswith("//"):
        return url
    if url.startswith("/assets/") or url.startswith("/rss.xml") or url.startswith("/ads.txt") or url.startswith("/sitemap.xml"):
        return url
    for l in LANGUAGES:
        if l["prefix"] and (url == l["prefix"] or url.startswith(l["prefix"] + "/") or url.startswith(l["prefix"] + "#")):
            return url
    return prefix + url


def localize_html(body: str, lang: str) -> str:
    """Rewrite internal href=\"/…\" links inside rendered Markdown for es/ja."""
    if lang == "en":
        return body
    return re.sub(r'href="(/[^"]*)"', lambda m: f'href="{localize_url(m.group(1), lang)}"', body)


def alternates_for(logical_path: str) -> dict:
    out = {}
    for l in LANGUAGES:
        out[l["code"]] = SITE["url"] + l["prefix"] + logical_path
    out["x-default"] = out["en"]
    return out


def lang_switch_html(lang: str, logical_path: str) -> str:
    parts = []
    for l in LANGUAGES:
        href = l["prefix"] + logical_path
        cur = ' aria-current="true"' if l["code"] == lang else ""
        parts.append(
            f'<a href="{href}" hreflang="{l["html_locale"]}" lang="{l["html_locale"]}"{cur}>{l["short"]}</a>'
        )
    return f'<nav class="lang-switch" aria-label="{esc(UI[lang]["lang_label"])}">' + "".join(parts) + "</nav>"


def logical_from_path(path: str, lang: str) -> str:
    prefix = lang_prefix(lang)
    if prefix and path.startswith(prefix):
        rest = path[len(prefix):]
        return rest if rest.startswith("/") else "/" + rest
    return path


def out_path(lang: str, logical: str) -> str:
    """public/-relative output path for a logical path in a language."""
    rel = logical.lstrip("/")
    prefix = lang_prefix(lang).lstrip("/")
    full = f"{prefix}/{rel}" if prefix else rel
    if full == "":
        return "index.html"
    return full + "index.html" if full.endswith("/") else full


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


ES_MONTHS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


def pretty_date(iso: str, lang: str = "en") -> str:
    d = datetime.strptime(iso[:10], "%Y-%m-%d")
    if lang == "es":
        return f"{d.day} de {ES_MONTHS[d.month - 1]} de {d.year}"
    if lang == "ja":
        return f"{d.year}\u5e74{d.month}\u6708{d.day}\u65e5"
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


def credit_html(src: str, lang: str = "en") -> str:
    """Attribution line for a credited photo in the standard form
    `Photo: <author> / Wikimedia Commons (<licence>), <modifications>`:
    the source name links to the Commons file page and the licence label links
    to the Creative Commons deed. Rendered inside the figure's figcaption, the
    category banner and (overlaid bottom-left) the homepage hero photo card."""
    c = PHOTO_CREDITS.get(src)
    if not c:
        return ""
    t = UI[lang]
    notes = [t["credit_notes"][n] for n in c.get("notes", ()) if n in t["credit_notes"]]
    tail = ", " + ", ".join(notes) if notes else ""
    return (
        f'<span class="photo-credit">{esc(t["credit_photo"])} {esc(c["author"])} / '
        f'<a href="{esc(c["source"])}" target="_blank" rel="noopener">{esc(t["credit_source"])}</a> '
        f'(<a href="{esc(c["license_url"])}" target="_blank" rel="noopener license">{esc(c["license"])}</a>)'
        f'{esc(tail)}</span>'
    )


def figure_html(alt: str, src: str, caption: str = "", *, css_class: str = "prose-figure",
                loading: str = "lazy", fetchpriority: str = "", lang: str = "en") -> str:
    cap = caption or alt
    alt_attr = alt or cap
    extra = f' fetchpriority="{fetchpriority}"' if fetchpriority else ""
    credit = credit_html(src, lang)
    figcap = f'<figcaption>{inline(cap)}{credit}</figcaption>' if (cap or credit) else ""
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


def render_markdown(md: str, lang: str = "en"):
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
            out.append(figure_html(im.group(1), im.group(2), im.group(3) or "", lang=lang))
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
I18N_OVERRIDE_KEYS = ("title", "description", "keywords", "cover_alt", "cover_caption", "date", "updated", "sources")


def _translation_path(lang: str, kind: str, slug: str) -> Path:
    return CONTENT / "i18n" / lang / kind / f"{slug}.md"


def load_posts(lang: str = "en"):
    posts = []
    prefix = lang_prefix(lang)
    for path in sorted((CONTENT / "posts").glob("*.md")):
        meta, body = parse_front_matter(path.read_text(encoding="utf-8"))
        slug = str(meta.get("slug") or path.stem).strip()
        cat = str(meta.get("category", "")).strip()
        if cat not in CAT_BY_SLUG:
            raise SystemExit(f"[build] {path.name}: unknown category '{cat}'")
        src_meta, src_body = meta, body
        if lang != "en":
            tpath = _translation_path(lang, "posts", slug)
            if not tpath.exists():
                continue  # translation not ready yet — skip this guide in this language
            tmeta, tbody = parse_front_matter(tpath.read_text(encoding="utf-8"))
            src_meta = dict(meta)
            for k in I18N_OVERRIDE_KEYS:
                v = tmeta.get(k)
                if v is not None and str(v).strip():
                    src_meta[k] = v
            src_body = tbody
        views, headings = render_markdown(src_body, lang=lang)
        views = localize_html(views, lang)
        plain_text = html.unescape(re.sub(r"<[^>]+>", " ", views))
        words = len(plain_text.split())
        if lang == "ja":
            # Japanese is written without spaces: count characters (~600 chars/min).
            read_min = max(1, round(len(re.sub(r"\s+", "", plain_text)) / 600))
        else:
            read_min = max(1, round(words / (240 if lang == "es" else 220)))
        post = {
            "slug": slug,
            "lang": lang,
            "title": str(src_meta["title"]),
            "description": str(src_meta["description"]),
            "date": str(src_meta.get("date", SITE["build_date"])),
            "updated": str(src_meta.get("updated", src_meta.get("date", SITE["build_date"]))),
            "category": cat,
            "category_slug": cat,
            "category_name": cat_i18n(cat, lang)["name"],
            "keywords": str(src_meta.get("keywords", "")),
            "og": str(src_meta.get("og") or f"/assets/og/{slug}.png"),
            "cover": str(src_meta.get("cover") or ""),
            "cover_alt": str(src_meta.get("cover_alt") or src_meta["title"]),
            "cover_caption": str(src_meta.get("cover_caption") or ""),
            "sources": str(src_meta.get("sources", "")).strip(),
            "body": views,
            "headings": headings,
            "words": words,
            "read_min": read_min,
            "url": f"{prefix}/guides/{slug}/",
            "abs_url": SITE["url"] + f"{prefix}/guides/{slug}/",
            "source_file": path.name,
        }
        posts.append(post)
    posts.sort(key=lambda p: (p["date"], p["slug"]), reverse=True)
    if len({p["slug"] for p in posts}) != len(posts):
        raise SystemExit("[build] duplicate post slug found")
    return posts


def load_pages(lang: str = "en"):
    pages = []
    prefix = lang_prefix(lang)
    for path in sorted((CONTENT / "pages").glob("*.md")):
        meta, body = parse_front_matter(path.read_text(encoding="utf-8"))
        slug = str(meta.get("slug") or path.stem).strip()
        src_meta, src_body = meta, body
        if lang != "en":
            tpath = _translation_path(lang, "pages", slug)
            if not tpath.exists():
                continue
            tmeta, tbody = parse_front_matter(tpath.read_text(encoding="utf-8"))
            src_meta = dict(meta)
            for k in I18N_OVERRIDE_KEYS:
                v = tmeta.get(k)
                if v is not None and str(v).strip():
                    src_meta[k] = v
            src_body = tbody
        views, headings = render_markdown(src_body, lang=lang)
        views = localize_html(views, lang)
        pages.append({
            "slug": slug,
            "lang": lang,
            "title": str(src_meta["title"]),
            "description": str(src_meta["description"]),
            "updated": str(src_meta.get("updated", SITE["build_date"])),
            "body": views,
            "url": f"{prefix}/{slug}/",
            "abs_url": SITE["url"] + f"{prefix}/{slug}/",
            "source_file": path.name,
        })
    return pages


# --------------------------------------------------------------------------
# Shared layout pieces
# --------------------------------------------------------------------------
def nav_html(lang: str = "en", logical_path: str = "") -> str:
    prefix = lang_prefix(lang)
    links = []
    for c in CATEGORIES:
        logical = f"/category/{c['slug']}/"
        href = prefix + logical
        cur = ' aria-current="page"' if logical_path == logical else ""
        links.append(f'<a href="{href}"{cur}>{esc(cat_i18n(c["slug"], lang)["name"])}</a>')
    return "\n        ".join(links)


def header_html(lang: str = "en", logical_path: str = "/") -> str:
    t = UI[lang]
    prefix = lang_prefix(lang)
    about_cur = ' aria-current="page"' if logical_path == "/about/" else ""
    return f"""<a class="skip-link" href="#main">{esc(t["skip"])}</a>
  <header class="site-header">
    <div class="wrap header-inner">
      <a class="brand" href="{prefix}/" aria-label="{esc(t["brand_home"])}">
        <img class="brand-mark" src="{asset_url('logo.svg')}" alt="" width="36" height="36">
        <span class="brand-text">Korea Pocket Guide</span>
      </a>
      <nav class="site-nav" aria-label="{esc(t["nav_label"])}">
        {nav_html(lang, logical_path)}
      </nav>
      <div class="header-actions">
        <a class="header-search" href="{prefix}/#hero-search" data-header-search aria-label="{esc(t["search_label"])}">{SEARCH_ICON_SVG}</a>
        {lang_switch_html(lang, logical_path)}
        <a class="nav-cta" href="{prefix}/about/"{about_cur}>{esc(t["about"])}</a>
      </div>
    </div>
  </header>"""


def footer_html(lang: str = "en") -> str:
    t = UI[lang]
    prefix = lang_prefix(lang)
    a = author_meta(lang)
    cat_links = "".join(
        f'<li><a href="{prefix}/category/{c["slug"]}/">{esc(cat_i18n(c["slug"], lang)["name"])}</a></li>' for c in CATEGORIES
    )
    byline = t["footer_byline"].format(about_url=f"{prefix}/about/", author=esc(a["name"]), role=esc(a["role"]))
    bottom = t["footer_bottom"].format(
        about_url=f"{prefix}/about/",
        privacy_url=f"{prefix}/privacy-policy/",
        terms_url=f"{prefix}/terms/",
        disclosure_url=f"{prefix}/affiliate-disclosure/",
    )
    return f"""<footer class="site-footer">
    <div class="wrap footer-grid">
      <div class="footer-about">
        <p class="footer-brand">Korea Pocket Guide</p>
        <p>{esc(t["tagline"])}</p>
        <p class="footer-byline">{byline}</p>
      </div>
      <div>
        <h2 class="footer-heading">{esc(t["footer_guides"])}</h2>
        <ul class="footer-list">{cat_links}</ul>
      </div>
      <div>
        <h2 class="footer-heading">{esc(t["footer_site"])}</h2>
        <ul class="footer-list">
          <li><a href="{prefix}/about/">{esc(t["footer_about"])}</a></li>
          <li><a href="{prefix}/contact/">{esc(t["footer_contact"])}</a></li>
          <li><a href="{prefix}/privacy-policy/">{esc(t["footer_privacy"])}</a></li>
          <li><a href="{prefix}/terms/">{esc(t["footer_terms"])}</a></li>
          <li><a href="{prefix}/affiliate-disclosure/">{esc(t["footer_disclosure"])}</a></li>
          <li><a href="/rss.xml">{esc(t["footer_rss"])}</a></li>
        </ul>
      </div>
    </div>
    <div class="wrap footer-bottom">
      <p>{bottom}</p>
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
    lang: str = "en",
    logical_path: str | None = None,
) -> str:
    lmeta = LANG_BY_CODE[lang]
    t = UI[lang]
    canonical = SITE["url"] + path if path else SITE["url"] + "/"
    logical = logical_path if logical_path is not None else logical_from_path(path, lang)
    full_title = f"{title} | {SITE['name']}" if title != SITE["name"] else f"{SITE['name']} \u2014 {t['tagline'][:70]}"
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
    alt_tag = ""
    if not noindex:
        alts = alternates_for(logical)
        lines = [
            f'<link rel="alternate" hreflang="{code}" href="{esc(url)}">'
            for code, url in alts.items() if code != "x-default"
        ]
        lines.append(f'<link rel="alternate" hreflang="x-default" href="{esc(alts["x-default"])}">')
        alt_tag = "\n" + "\n".join(lines)
    locale_alts = "".join(
        f'\n<meta property="og:locale:alternate" content="{l["og_locale"]}">'
        for l in LANGUAGES if l["code"] != lang
    )
    ld = jsonld_script(jsonld) if jsonld else ""
    header = header_html(lang, logical)
    footer = footer_html(lang)
    return f"""<!doctype html>
<html lang="{lmeta["html_locale"]}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(description)}">
<meta name="robots" content="{robots}">{canonical_tag}{alt_tag}
<meta name="theme-color" content="#0F172A">
<meta property="og:site_name" content="{esc(SITE['name'])}">
<meta property="og:locale" content="{lmeta["og_locale"]}">{locale_alts}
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


def post_card(p, heading_tag="h3", featured=False, lang="en") -> str:
    t = UI[lang]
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
          <p class="card-meta"><time datetime="{p['updated']}">{pretty_date(p['updated'], lang)}</time> &middot; {t['min_read'].format(n=p['read_min'])}</p>
        </div>
      </article>"""


def author_box_html(extra_class: str = "", heading_tag: str = "p", lang: str = "en") -> str:
    cls = f"author-box {extra_class}".strip()
    a = author_meta(lang)
    t = UI[lang]
    return f"""<div class="{cls}">
          <img class="author-avatar" src="{a['avatar']}" alt="{esc(a['name'])}" width="84" height="84" loading="lazy" decoding="async">
          <div class="author-body">
            <{heading_tag} class="author-name">{esc(a['name'])}</{heading_tag}>
            <p class="author-role">{esc(a['role'])}</p>
            <p class="author-bio">{esc(a['bio'])}</p>
            <p class="author-more"><a href="{a['url']}">{t['author_about'].format(name=esc(a['name']))}</a></p>
          </div>
        </div>"""


def breadcrumb_html(items, lang: str = "en") -> str:
    parts = []
    for i, (name, url) in enumerate(items):
        if i == len(items) - 1 or not url:
            parts.append(f'<span aria-current="page">{esc(name)}</span>')
        else:
            parts.append(f'<a href="{url}">{esc(name)}</a>')
    return f'<nav class="breadcrumb" aria-label="{esc(UI[lang]["breadcrumb_label"])}">' + '<span class="sep" aria-hidden="true">/</span>'.join(parts) + "</nav>"


def home_js(lang: str = "en") -> str:
    before, after = UI[lang]["search_empty"].split("{q}")
    return HOME_JS.replace("__SEARCH_EMPTY_BEFORE__", json.dumps(before, ensure_ascii=False)).replace(
        "__SEARCH_EMPTY_AFTER__", json.dumps(after, ensure_ascii=False)
    )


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
    m = re.search(r"<h2[^>]*>(?:(?!</h2>).)*(?:FAQ|Frequently Asked|Preguntas frecuentes|\u3088\u304f\u3042\u308b\u8cea\u554f)(?:(?!</h2>).)*</h2>(.*?)(?=<h2\b|\Z)", body_html, re.S | re.I)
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
def guide_card(p, lang: str = "en") -> str:
    """Compact horizontal card used in the home 'Featured Guides' grid."""
    t = UI[lang]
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
          <p class="gcard-meta"><time datetime="{p['updated']}">{pretty_date(p['updated'], lang)}</time> &middot; {t['min_read'].format(n=p['read_min'])}</p>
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
      empty.textContent = __SEARCH_EMPTY_BEFORE__ + raw.trim() + __SEARCH_EMPTY_AFTER__;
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


def build_home(posts, lang="en"):
    t = UI[lang]
    prefix = lang_prefix(lang)
    lmeta = LANG_BY_CODE[lang]
    # Hero 2x2 photo grid: perfectly aligned, equal-height tiles. Two full-bleed
    # tiles (top-left, bottom-right) and two boxed tiles (top-right, bottom-left),
    # following concept 1 ("clean modern") exactly.
    HERO_TILES = [
        {
            "kind": "full",
            "href": "#featured",
            "image": HERO_IMAGE,
            "alt": t["hero_alt"],
            "pills": [(t["pill_seoul"].replace("{n}", str(len(posts))), "pill--coral"), (t["pill_rec"], "pill--sky")],
        },
        {
            "kind": "boxed",
            "href": f"{prefix}/guides/kakaomap-naver-map-english/",
            "image": "/assets/images/guides/kakaomap-naver-map-english/cover.webp",
            "alt": t["tile_kakao_alt"],
            "pills": [(t["pill_apps"], "pill--sky")],
            "title": t["tile_kakao"],
        },
        {
            "kind": "boxed",
            "href": f"{prefix}/guides/tmoney-vs-climate-card/",
            "image": "/assets/images/guides/tmoney-vs-climate-card/cover.webp",
            "alt": t["tile_tmoney_alt"],
            "pills": [(t["pill_transit"], "pill--coral")],
            "title": t["tile_tmoney"],
        },
        {
            "kind": "full",
            "href": f"{prefix}/guides/korean-convenience-store-guide/",
            "image": "/assets/images/guides/korean-convenience-store-guide/cover.webp",
            "alt": t["tile_daily_alt"],
            "pills": [(t["pill_daily"], "pill--coral")],
        },
    ]
    tiles = []
    for i, tile in enumerate(HERO_TILES):
        loading = "eager" if i < 2 else "lazy"
        badges = "".join(f'<span class="pill {cls}">{esc(label)}</span>' for label, cls in tile["pills"])
        if tile["kind"] == "full":
            credit = credit_html(tile["image"], lang)
            if credit:
                # Credited photo: <a> cannot nest inside <a>, so the card is a
                # wrapper <div> holding the overlay link plus a sibling credit
                # line pinned to the bottom-left corner of the photo.
                tiles.append(
                    f"""<div class="hero-tile hero-tile--full hero-tile--credited">
        <a class="hero-tile-link" href="{tile['href']}">
          <img class="tile-img" src="{esc(img_url(tile['image']))}" alt="{esc(tile['alt'])}"{dim_attrs(tile['image'])} loading="{loading}" decoding="async">
          <span class="tile-badges">{badges}</span>
        </a>
        <p class="hero-credit">{credit}</p>
      </div>"""
                )
            else:
                tiles.append(
                    f"""<a class="hero-tile hero-tile--full" href="{tile['href']}">
        <img class="tile-img" src="{esc(img_url(tile['image']))}" alt="{esc(tile['alt'])}"{dim_attrs(tile['image'])} loading="{loading}" decoding="async">
        <span class="tile-badges">{badges}</span>
      </a>"""
                )
        else:
            tiles.append(
                f"""<a class="hero-tile hero-tile--boxed" href="{tile['href']}">
        <span class="tile-media">
          <img src="{esc(img_url(tile['image']))}" alt="{esc(tile['alt'])}"{dim_attrs(tile['image'])} loading="{loading}" decoding="async">
          <span class="tile-badges">{badges}</span>
        </span>
        <span class="tile-body">
          <span class="tile-title">{esc(tile['title'])}</span>
        </span>
      </a>"""
            )
    hero_tiles = "\n      ".join(tiles)

    POPULAR_TAGS = [(label, localize_url(url, lang)) for label, url in t["hero_tags"]]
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

    featured_cards = "\n      ".join(guide_card(p, lang) for p in posts)
    tabs = [f'<button class="filter-tab is-active" type="button" role="tab" aria-selected="true" data-filter="all">{esc(t["tab_all"])}</button>']
    for c in CATEGORIES:
        tabs.append(
            f'<button class="filter-tab" type="button" role="tab" aria-selected="false" data-filter="{esc(c["slug"])}">{esc(cat_i18n(c["slug"], lang)["name"])}</button>'
        )
    tabs_html = "\n          ".join(tabs)

    cat_tiles_parts = []
    for i, c in enumerate(CATEGORIES):
        cl = cat_i18n(c["slug"], lang)
        count = sum(1 for p in posts if p["category"] == c["slug"])
        count_label = (t["cat_count_one"] if count == 1 else t["cat_count_other"]).format(count=count)
        cat_tiles_parts.append(
            f"""<a class="cat-tile" href="{prefix}/category/{c['slug']}/">
        <span class="cat-media"><img src="{esc(img_url(c['image']))}" alt=""{dim_attrs(c['image'])} loading="lazy" decoding="async"></span>
        <span class="cat-body">
          <span class="cat-num">{i + 1:02d} &middot; {esc(count_label)}</span>
          <span class="cat-name">{esc(cl['name'])}</span>
          <span class="cat-desc">{esc(cl['blurb'])}</span>
          <span class="cat-more">{t['explore'].format(name=esc(cl['name']))}</span>
        </span>
      </a>"""
        )
    cat_tiles = "\n      ".join(cat_tiles_parts)
    body = f"""<section class="home-hero" aria-labelledby="hero-heading">
    <div class="wrap home-hero-inner">
      <div class="hero-copy">
        <h1 class="hero-title" id="hero-heading">{t['hero_title']}</h1>
        <p class="hero-lede">{esc(t['hero_lede'])}</p>
        <form class="hero-search" id="hero-search" role="search" action="{prefix}/" method="get" autocomplete="off">
          <svg class="search-icon" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><circle cx="11" cy="11" r="7"></circle><path d="m20 20-3.6-3.6"></path></svg>
          <label class="sr-only" for="hero-search-input">{esc(t['search_label'])}</label>
          <input id="hero-search-input" name="q" type="search" placeholder="{esc(t['search_placeholder'])}" autocomplete="off" spellcheck="false" aria-controls="search-results" aria-expanded="false">
          <div class="search-results" id="search-results" role="listbox" aria-label="{esc(t['search_results'])}" hidden></div>
        </form>
        <p class="hero-tags-label">{esc(t['hero_tags_label'])}</p>
        <ul class="tag-list">
          {tag_chips}
        </ul>
      </div>
      <div class="hero-grid" role="group" aria-label="{esc(t['hero_grid_label'])}">
      {hero_tiles}
      </div>
    </div>
  </section>

  <section class="section section-featured" id="featured" aria-labelledby="featured-heading">
    <div class="wrap">
      <div class="featured-head">
        <h2 id="featured-heading">{esc(t['featured_heading'])}</h2>
        <div class="filter-tabs" role="tablist" aria-label="{esc(t['filter_label'])}">
          {tabs_html}
        </div>
      </div>
      <div class="post-grid post-grid--feature" id="featured-grid" aria-live="polite">
      {featured_cards}
      </div>
      <p class="filter-empty" id="filter-empty" hidden>{esc(t['filter_empty'])}</p>
    </div>
  </section>

  <section class="section section-soft" aria-labelledby="author-heading">
    <div class="wrap home-author">
      <figure class="home-photo">
        <img src="{esc(img_url(HERO_IMAGE))}" alt="{esc(t['hero_alt'])}"{dim_attrs(HERO_IMAGE)} loading="lazy" decoding="async">
        <figcaption>{esc(t['hero_caption'])}{credit_html(HERO_IMAGE, lang)}</figcaption>
      </figure>
      <div class="home-author-intro">
        <p class="eyebrow">{esc(t['behind_eyebrow'])}</p>
        <h2 id="author-heading">{t['home_hi'].format(name=esc(AUTHOR['name']))}</h2>
        <p>{t['home_author_para']}</p>
        {author_box_html("author-box--home", lang=lang)}
      </div>
    </div>
  </section>

  <section class="section" aria-labelledby="cats-heading">
    <div class="wrap">
      <div class="section-head">
        <p class="eyebrow">{esc(t['browse_eyebrow'])}</p>
        <h2 id="cats-heading">{esc(t['cats_heading'])}</h2>
        <p>{esc(t['cats_para'])}</p>
      </div>
      <div class="cat-grid">
      {cat_tiles}
      </div>
    </div>
  </section>

  <section class="section section-soft" aria-labelledby="why-heading">
    <div class="wrap why-grid">
      <div class="why-intro">
        <p class="eyebrow">{esc(t['how_eyebrow'])}</p>
        <h2 id="why-heading">{esc(t['why_heading'])}</h2>
        <p>{t['why_para']}</p>
        <p><a class="text-link" href="{prefix}/about/">{t['why_link']}</a></p>
      </div>
      <div class="why-points">
        <div class="why-point">
          <span class="why-num">01</span>
          <div>
            <h3>{esc(t['why1_title'])}</h3>
            <p>{t['why1_text']}</p>
          </div>
        </div>
        <div class="why-point">
          <span class="why-num">02</span>
          <div>
            <h3>{esc(t['why2_title'])}</h3>
            <p>{t['why2_text']}</p>
          </div>
        </div>
        <div class="why-point">
          <span class="why-num">03</span>
          <div>
            <h3>{esc(t['why3_title'])}</h3>
            <p>{t['why3_text']}</p>
          </div>
        </div>
      </div>
    </div>
  </section>
  <script type="application/json" id="search-index">{search_json}</script>
  {home_js(lang)}"""

    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "WebSite",
            "@id": SITE["url"] + (prefix or "") + "/#website",
            "name": SITE["name"],
            "url": SITE["url"] + (prefix or "") + "/",
            "description": t["site_description"],
            "inLanguage": lmeta["html_locale"],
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
        path=f"{prefix}/",
        title=SITE["name"],
        description=t["site_description"],
        body=body,
        jsonld=jsonld,
        body_class="page-home",
        lang=lang,
        logical_path="/",
    )


def build_category(cat, posts, lang="en"):
    t = UI[lang]
    prefix = lang_prefix(lang)
    lmeta = LANG_BY_CODE[lang]
    cl = cat_i18n(cat["slug"], lang)
    web_id = SITE["url"] + (prefix or "") + "/#website"
    cat_posts = [p for p in posts if p["category"] == cat["slug"]]
    cards = "\n      ".join(post_card(p, lang=lang) for p in cat_posts)
    other = [c for c in CATEGORIES if c["slug"] != cat["slug"]]
    other_links = "".join(
        f'<li><a href="{prefix}/category/{c["slug"]}/">{esc(cat_i18n(c["slug"], lang)["name"])}</a></li>' for c in other
    )
    crumb = breadcrumb_html([(t["home_word"], f"{prefix}/"), (cl["name"], None)], lang)
    body = f"""<header class="page-head page-head--category">
      <div class="wrap">
        {crumb}
        <p class="eyebrow">{esc(t['category_eyebrow'])}</p>
        <h1>{esc(cl['name'])}</h1>
        <p class="lede">{esc(cl['desc'])}</p>
      </div>
      <div class="wrap">
        <figure class="category-banner">
          <img src="{esc(img_url(cl['image']))}" alt="{esc(cl['image_alt'])}"{dim_attrs(cl['image'])} loading="eager" decoding="async">
          <figcaption>{esc(cl['image_alt'])}.{credit_html(cl['image'], lang)}</figcaption>
        </figure>
      </div>
    </header>
    <section class="wrap section-tight">
      <div class="post-grid">
      {cards}
      </div>
      <div class="category-foot">
        <h2>{esc(t['keep_exploring'])}</h2>
        <ul class="inline-links">{other_links}</ul>
      </div>
    </section>"""
    jsonld = [
        {
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "name": f"{cl['name']} \u2014 {SITE['name']}",
            "url": SITE["url"] + f"{prefix}/category/{cat['slug']}/",
            "description": cl["desc"],
            "isPartOf": {"@id": web_id},
            "inLanguage": lmeta["html_locale"],
        },
        breadcrumb_schema([(t["home_word"], f"{prefix}/"), (cl["name"], f"{prefix}/category/{cat['slug']}/")]),
    ]
    return page_shell(
        path=f"{prefix}/category/{cat['slug']}/",
        title=t["category_title"].format(name=cl["name"]),
        description=cl["desc"],
        body=body,
        jsonld=jsonld,
        body_class="page-category",
        lang=lang,
        logical_path=f"/category/{cat['slug']}/",
    )


def build_post(p, posts, lang="en"):
    t = UI[lang]
    prefix = lang_prefix(lang)
    lmeta = LANG_BY_CODE[lang]
    a = author_meta(lang)
    web_id = SITE["url"] + (prefix or "") + "/#website"
    cat = cat_i18n(p["category"], lang)
    crumb_items = [(t["home_word"], f"{prefix}/"), (cat["name"], f"{prefix}/category/{cat['slug']}/"), (p["title"], p["url"])]
    crumb = breadcrumb_html(crumb_items, lang)

    # Table of contents: h2 entries only
    toc_items = [h for h in p["headings"] if h[0] == 2]
    toc = ""
    if len(toc_items) >= 3:
        lis = "".join(f'<li><a href="#{hid}">{esc(text)}</a></li>' for _, hid, text in toc_items)
        toc = f"""<aside class="toc-col" aria-label="{esc(t['in_this_guide'])}">
        <nav class="toc">
          <p class="toc-title">{esc(t['in_this_guide'])}</p>
          <ol>{lis}</ol>
        </nav>
      </aside>"""

    # Put an ad-slot comment before the second h2 (roughly after the opening section)
    body_html = p["body"]
    h2_positions = [m.start() for m in re.finditer(r"<h2\b", body_html)]
    if len(h2_positions) >= 2:
        pos = h2_positions[1]
        body_html = body_html[:pos] + f"\n{IN_ARTICLE_ADSENSE_SLOT}\n" + body_html[pos:]

    # Collapsible plain-text attribution at the very bottom of the guide body
    # (Pachat #101 + #52788): closed by default it shows only the tiny word
    # "Sources" (ES "Fuentes", JA "出典"); clicking reveals the org list, no links.
    if p.get("sources"):
        src_label = UI[lang]["sources_label"]
        body_html = body_html.rstrip() + (
            f'\n<details class="guide-sources"><summary>{esc(src_label)}</summary>'
            f'<p>{esc(p["sources"])}</p></details>'
        )

    qas = extract_faq(p["body"])
    faq_ld = faq_schema(qas) if qas else None

    # Related: same category first, then latest others
    related = [x for x in posts if x["category"] == p["category"] and x["slug"] != p["slug"]]
    for x in posts:
        if x["slug"] != p["slug"] and x not in related:
            related.append(x)
    related = related[:3]
    related_cards = "\n        ".join(post_card(r, lang=lang) for r in related)

    meta_parts = [f'<span>{esc(t["by"])} <a href="{a["url"]}">{esc(a["name"])}</a></span>']
    meta_parts.append(f'<span>{esc(t["published"])} <time datetime="{p["date"]}">{pretty_date(p["date"], lang)}</time></span>')
    if p["updated"] != p["date"]:
        meta_parts.append(f'<span>{esc(t["updated"])} <time datetime="{p["updated"]}">{pretty_date(p["updated"], lang)}</time></span>')
    meta_parts.append(f"<span>{t['min_read'].format(n=p['read_min'])}</span>")
    meta_parts.append(f"<span>{esc(t['facts_checked'])}</span>")
    meta_line = " ".join(meta_parts)

    cover_html = ""
    if p.get("cover"):
        cover_cap = p.get("cover_caption") or p.get("cover_alt") or ""
        cover_credit = credit_html(p["cover"], lang)
        cover_html = f"""<figure class="article-cover">
      <div class="wrap">
        <img src="{esc(img_url(p['cover']))}" alt="{esc(p['cover_alt'])}"{dim_attrs(p['cover'])} loading="eager" fetchpriority="high" decoding="async">
        <figcaption>{inline(cover_cap)}{cover_credit}</figcaption>
      </div>
    </figure>"""

    body = f"""<header class="article-head">
      <div class="wrap">
        {crumb}
        <p class="article-kicker"><a class="chip chip--{esc(cat['slug'])}" href="{prefix}/category/{cat['slug']}/">{esc(cat['name'])}</a></p>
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
        {author_box_html("author-box--article", lang=lang)}
        {BELOW_ARTICLE_ADSENSE_SLOT}
      </article>
    </div>
    <section class="wrap related" aria-labelledby="related-heading">
      <h2 id="related-heading">{esc(t['keep_reading'])}</h2>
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
            "name": a["name"],
            "jobTitle": a["role"],
            "url": SITE["url"] + a["url"],
        },
        "publisher": organization_ref(),
        "mainEntityOfPage": {"@type": "WebPage", "@id": p["abs_url"]},
        "articleSection": cat["name"],
        "inLanguage": lmeta["html_locale"],
        "wordCount": p["words"],
        "isPartOf": {"@id": web_id},
    }
    if p["keywords"]:
        article_ld["keywords"] = p["keywords"]
    jsonld = [article_ld, breadcrumb_schema(crumb_items)]
    if faq_ld:
        jsonld.append(faq_ld)

    tags = [x.strip() for x in p["keywords"].split(",") if x.strip()]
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
        lang=lang,
        logical_path=f"/guides/{p['slug']}/",
    )


def build_static_page(pg, lang="en"):
    t = UI[lang]
    prefix = lang_prefix(lang)
    lmeta = LANG_BY_CODE[lang]
    title_plain = pg["title"]
    crumb = breadcrumb_html([(t["home_word"], f"{prefix}/"), (title_plain, None)], lang)
    body = f"""<header class="wrap page-head">
      {crumb}
      <h1>{esc(title_plain)}</h1>
      <p class="lede">{esc(pg['description'])}</p>
      <p class="page-updated">{esc(t['last_updated'])} <time datetime="{pg['updated']}">{pretty_date(pg['updated'], lang)}</time></p>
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
            "isPartOf": {"@id": SITE["url"] + (prefix or "") + "/#website"},
            "inLanguage": lmeta["html_locale"],
            "publisher": organization_ref(),
        },
        breadcrumb_schema([(t["home_word"], f"{prefix}/"), (title_plain, pg["url"])]),
    ]
    return page_shell(
        path=pg["url"],
        title=title_plain,
        description=pg["description"],
        body=body,
        jsonld=jsonld,
        body_class="page-static",
        lang=lang,
        logical_path=f"/{pg['slug']}/",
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
        logical_path="/",
    )


# --------------------------------------------------------------------------
# Feeds
# --------------------------------------------------------------------------
def build_sitemap(posts_by_lang, pages_by_lang):
    posts = posts_by_lang["en"]
    pages = pages_by_lang["en"]
    entries = [("/", SITE["build_date"])]
    for c in CATEGORIES:
        cat_posts = [p for p in posts if p["category"] == c["slug"]]
        last = max([p["updated"] for p in cat_posts], default=SITE["build_date"])
        entries.append((f"/category/{c['slug']}/", last))
    for p in posts:
        entries.append((f"/guides/{p['slug']}/", p["updated"]))
    for pg in pages:
        entries.append((f"/{pg['slug']}/", pg["updated"]))
    urls = []
    for logical, last in entries:
        alts = alternates_for(logical)
        alt_links = "\n".join(
            f'    <xhtml:link rel="alternate" hreflang="{code}" href="{esc(url)}"/>'
            for code, url in alts.items()
        )
        for l in LANGUAGES:
            loc = esc(SITE["url"] + l["prefix"] + logical)
            urls.append(f"  <url>\n    <loc>{loc}</loc>\n    <lastmod>{last}</lastmod>\n{alt_links}\n  </url>")
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
        + "\n".join(urls)
        + "\n</urlset>\n"
    )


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

/es/*
  Cache-Control: public, max-age=300, must-revalidate

/ja/*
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

    posts_by_lang = {lang: load_posts(lang) for lang in LANG_CODES}
    pages_by_lang = {lang: load_pages(lang) for lang in LANG_CODES}
    copy_static()

    for lang in LANG_CODES:
        posts = posts_by_lang[lang]
        pages = pages_by_lang[lang]
        write_text(out_path(lang, "/"), build_home(posts, lang))
        for c in CATEGORIES:
            write_text(out_path(lang, f"/category/{c['slug']}/"), build_category(c, posts, lang))
        for p in posts:
            write_text(out_path(lang, f"/guides/{p['slug']}/"), build_post(p, posts, lang))
        for pg in pages:
            write_text(out_path(lang, f"/{pg['slug']}/"), build_static_page(pg, lang))

    en_posts = posts_by_lang["en"]
    en_pages = pages_by_lang["en"]

    # Extras
    write_text("404.html", build_404(en_posts))
    write_text("sitemap.xml", build_sitemap(posts_by_lang, pages_by_lang))
    write_text("rss.xml", build_rss(en_posts))
    write_text("robots.txt", build_robots())
    write_text("ads.txt", build_ads_txt())
    write_text("_headers", build_headers())

    print("Korea Pocket Guide built ->", PUBLIC)
    for lang in LANG_CODES:
        posts = posts_by_lang[lang]
        pages = pages_by_lang[lang]
        print(f"  [{lang}] posts: {len(posts)}  pages: {len(pages)}  categories: {len(CATEGORIES)}")
        for p in posts:
            print(f"  - {p['url']:<48} {p['words']:>5} words  {p['read_min']} min  [{p['category']}]")
        for pg in pages:
            print(f"  - {pg['url']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
