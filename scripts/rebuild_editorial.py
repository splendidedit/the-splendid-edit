#!/usr/bin/env python3
"""Rebuild The Splendid Edit onto one editorial design system.

Preserves every article slug and its body copy. Rewrites chrome, homepage,
category pages, and known broken internal links.
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

from bs4 import BeautifulSoup, NavigableString, Tag

ROOT = Path(__file__).resolve().parents[1]
TODAY = "2026-12-18"
SITE = "https://splendidedit.com"

BEAUTY = {
    "gucci-loreal-beauty-license",
    "seoul-beauty-fashion-week-ready",
    "myeongdong-lienjang-skin",
    "gucci-beauty-and-the-bag-ceretti-fw26",
}
CULTURE_BITS = (
    "museum", "exhibition", "met-gala", "ballet", "fondation", "guggenheim",
    "frick", "arts-decoratifs", "costume-art", "bowes-museum", "gallery",
)
CITIES = [
    ("paris", "Paris", "Shows, hotels, the city that sets the rules."),
    ("milan", "Milan", "The houses, the courtyards, the long lunch."),
    ("london", "London", "Mayfair rooms and a fashion week that walks."),
    ("new-york", "New York", "The week, the museums, the late tables."),
    ("tokyo", "Tokyo", "Between the shows, above the street."),
    ("seoul", "Seoul", "A capital that dresses differently."),
    ("shanghai", "Shanghai", "The new rooms and the new guard."),
    ("sydney", "Sydney", "The harbour week, and what follows it."),
    ("monaco", "Monaco", "The season on the rock."),
    ("copenhagen", "Copenhagen", "Stores, shows, and a quieter week."),
]
CATS = {
    "fashion": ("Style", "/fashion/", "The season, edited. Houses, debuts, and the clothes worth crossing a city for."),
    "beauty": ("Beauty", "/beauty/", "Fragrance, skin, and the faces that frame the season."),
    "travel": ("Travel", "/travel/", "The stay. Rooms, tables, and the hotels that hold a week."),
    "culture": ("Culture", "/culture/", "Exhibitions, evenings, and where fashion meets the rest of the arts."),
}
MONTHS = {m: i for i, m in enumerate(
    "January February March April May June July August September October November December".split(), 1
)}
PAGE_DIRS = {
    "about", "contact", "privacy-policy", "editorial-policy", "terms-of-use",
    "cookie-policy", "masthead",
}
SKIP_FILES = {"index.html", "_template.html", "the-splendid-edit-v5.html", "404.html"}

NAV = [
    ("fashion", "Style", "/fashion/"),
    ("beauty", "Beauty", "/beauty/"),
    ("travel", "Travel", "/travel/"),
    ("culture", "Culture", "/culture/"),
    ("destinations", "Cities", "/destinations/"),
    ("archive", "Archive", "/archive/"),
]


def esc(value: str | None) -> str:
    text = value or ""
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def date_key(value: str) -> tuple:
    text = value or ""
    match = re.search(r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})", text)
    if match and match.group(2) in MONTHS:
        return (int(match.group(3)), MONTHS[match.group(2)], int(match.group(1)))
    match = re.search(r"([A-Za-z]+)\s+(\d{4})", text)
    if match and match.group(1) in MONTHS:
        return (int(match.group(2)), MONTHS[match.group(1)], 1)
    return (0, 0, 0)


def image_size(path: Path) -> tuple[int, int] | None:
    try:
        data = path.read_bytes()[:65536]
    except OSError:
        return None
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
        return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
    if data[:2] != b"\xff\xd8":
        return None
    blob = path.read_bytes()
    i = 2
    while i + 9 < len(blob):
        if blob[i] != 0xFF:
            i += 1
            continue
        marker = blob[i + 1]
        if marker in (0xC0, 0xC1, 0xC2) and i + 9 < len(blob):
            height = int.from_bytes(blob[i + 5:i + 7], "big")
            width = int.from_bytes(blob[i + 7:i + 9], "big")
            if width and height:
                return width, height
        if marker in (0xD8, 0xD9) or marker == 0x01:
            i += 2
            continue
        if i + 4 > len(blob):
            break
        seglen = int.from_bytes(blob[i + 2:i + 4], "big")
        if seglen < 2:
            break
        i += 2 + seglen
    return None


def normalize_src(src: str) -> str:
    if not src or src.startswith(("http://", "https://", "data:")):
        return src
    src = src.split("?")[0].split("#")[0]
    src = re.sub(r"^(\./|\.\./)+", "", src)
    if src.startswith("images/"):
        return "/" + src
    if src.startswith("/images/"):
        return src
    return src


def src_exists(src: str) -> bool:
    if not src or src.startswith(("http://", "https://", "data:")):
        return bool(src)
    rel = src.lstrip("/")
    return (ROOT / rel).is_file()


def fix_href(href: str | None) -> str | None:
    if not href:
        return href
    href = href.strip()
    if href.startswith(("mailto:", "tel:", "javascript:")):
        return href
    if href.startswith(("http://", "https://")):
        return href
    hash_part = ""
    path = href
    if "#" in path:
        path, hash_part = path.split("#", 1)
        hash_part = "#" + hash_part
    path = re.sub(r"([^/#?]+)\.html", r"\1/", path)
    path = re.sub(r"six-senses-london-whiteley(?!-)", "six-senses-london-whiteley-bayswater", path)
    path = path.replace("capella-kyoto-opening", "capella-kyoto-kengo-kuma")
    path = path.replace("airelles-palladio-venezia", "airelles-palladio-venice")
    path = path.replace("aman-nyc-wellness-programme", "aman-new-york-crown-building")
    path = path.replace("edition-tokyo-ginza-aman", "aman-tokyo-otemachi")
    path = path.replace("the-splendid-edit-v5/", "")
    path = path.replace("the-splendid-edit-v5", "")
    while path.startswith("../") or path.startswith("./"):
        path = path[3:] if path.startswith("../") else path[2:]
    if hash_part in ("#the-stay",):
        return "/travel/"
    if hash_part in ("#features",):
        return "/fashion/"
    if hash_part in ("#cities",):
        return "/destinations/"
    if hash_part in ("#newsletter",) and path in ("", "/"):
        return "/#newsletter"
    if hash_part in ("#about",) and path in ("", "/"):
        return "/about/"
    city = re.match(r"/?destinations/(paris|milan|london|new-york|tokyo|seoul|shanghai|sydney|monaco|copenhagen)/?$", path)
    if city:
        path = f"city/{city.group(1)}/"
    if path in ("", "/"):
        return "/" if not hash_part else "/" + hash_part
    if not path.startswith("/"):
        path = "/" + path
    if not path.endswith("/") and "." not in path.rsplit("/", 1)[-1]:
        path += "/"
    return path + hash_part


def plain_text(node: Tag | None) -> str:
    if not node:
        return ""
    return re.sub(r"\s+", " ", node.get_text(" ", strip=True)).strip()


def title_html(h1: Tag) -> str:
    parts: list[str] = []
    for child in h1.children:
        if isinstance(child, NavigableString):
            parts.append(esc(str(child)))
        elif isinstance(child, Tag) and child.name in ("em", "i"):
            parts.append(f"<em>{esc(child.get_text())}</em>")
        elif isinstance(child, Tag):
            parts.append(esc(child.get_text()))
    return "".join(parts).strip() or esc(h1.get_text())


def classify(slug: str, genre: str, kicker: str, title: str) -> str:
    if slug in BEAUTY or "beauty" in slug:
        return "beauty"
    blob = f"{slug} {title}".lower()
    if any(bit in blob for bit in CULTURE_BITS) or "met gala" in title.lower():
        return "culture"
    genre_l = (genre or "").lower()
    kicker_l = (kicker or "").lower()
    if genre_l == "beauty":
        return "beauty"
    if genre_l == "design":
        return "culture"
    if "the stay" in kicker_l or genre_l in ("travel", "hotel review", "travel & hotels", "travel commentary"):
        return "travel"
    if genre_l in ("fashion", "fashion commentary", "watches"):
        return "fashion"
    if any(bit in slug for bit in ("hotel", "aman", "belmond", "rosewood", "capella", "peninsula", "mandarin", "four-seasons", "hyatt", "waldorf")):
        return "travel"
    return "fashion"


def head_bits(soup: BeautifulSoup, slug: str, depth_fallback_title: str) -> dict:
    title = plain_text(soup.find("title")) or depth_fallback_title
    desc = ""
    desc_tag = soup.find("meta", attrs={"name": "description"})
    if desc_tag and desc_tag.get("content"):
        desc = desc_tag["content"].strip()
    canonical = ""
    can = soup.find("link", rel="canonical")
    if can and can.get("href"):
        canonical = can["href"].strip()
    if not canonical and slug:
        canonical = f"{SITE}/{slug}/"
    metas = []
    for tag in soup.find_all("meta"):
        key = (tag.get("property") or tag.get("name") or "").lower()
        if key.startswith("og:") or key.startswith("twitter:"):
            content = tag.get("content") or ""
            attr = "property" if tag.get("property") else "name"
            metas.append(f'  <meta {attr}="{esc(tag.get(attr))}" content="{esc(content)}" />')
    ld = []
    genre = ""
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        raw = script.string or script.get_text() or ""
        raw = raw.strip()
        if not raw:
            continue
        ld.append(raw)
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if isinstance(data, dict) and data.get("genre"):
            genre = str(data["genre"])
    return {
        "title": title,
        "description": desc,
        "canonical": canonical,
        "metas": "\n".join(metas),
        "ld": ld,
        "genre": genre,
    }


def author_date(soup: BeautifulSoup) -> tuple[str, str | None, str]:
    meta = soup.select_one(".article-meta, .byline, .article-byline")
    author = "The Splendid Edit"
    author_href = None
    date = ""
    if not meta:
        return author, author_href, date
    link = meta.find("a", href=re.compile(r"author/"))
    if link:
        author = plain_text(link) or author
        author_href = link.get("href")
    for span in meta.find_all(["span", "time"]):
        text = plain_text(span)
        if not date and re.search(r"\d{4}", text):
            match = re.search(r"(\d{1,2}\s+[A-Za-z]+\s+\d{4}|[A-Za-z]+\s+\d{4})", text)
            if match:
                date = match.group(1)
        if author == "The Splendid Edit" and text.lower().startswith("by ") and len(text) < 80:
            author = re.sub(r"^by\s+", "", text, flags=re.I).strip()
    author = re.sub(r"\s+", " ", author).strip()
    if author.lower().startswith("by "):
        author = author[3:].strip()
    return author or "The Splendid Edit", author_href, date


def hero_image(soup: BeautifulSoup) -> tuple[str, str]:
    hero = soup.select_one(".article-hero, .hero-image")
    if hero:
        image = hero.find("img")
        if image and image.get("src"):
            return image["src"], image.get("alt") or ""
        style = hero.get("style") or ""
        match = re.search(r"url\((['\"]?)([^)'\"]+)\1\)", style)
        if match:
            return match.group(2), ""
    image = soup.select_one("article img, .article-content img, .content img")
    if image and image.get("src"):
        return image["src"], image.get("alt") or ""
    return "", ""


def story_node(soup: BeautifulSoup) -> Tag | None:
    for selector in (".article-body", ".article-content", ".content", ".page-body"):
        node = soup.select_one(selector)
        if node:
            return node
    return soup.find("article")


def clean_story(node: Tag) -> str:
    for selector in (
        ".article-back", ".related-articles", ".related-section", ".article-header",
        ".hero-image", ".article-hero", "header", "footer", "nav",
    ):
        for el in node.select(selector):
            el.decompose()
    h1 = node.find("h1")
    if h1:
        h1.decompose()
    for el in list(node.find_all(True)):
        if el.has_attr("style"):
            del el["style"]
        if el.has_attr("onclick"):
            del el["onclick"]
        if el.name == "a" and el.get("href"):
            fixed = fix_href(el["href"])
            if fixed:
                el["href"] = fixed
        if el.name == "img":
            src = normalize_src(el.get("src") or "")
            el["src"] = src
            el["loading"] = "lazy"
            el["decoding"] = "async"
            if el.has_attr("fetchpriority"):
                del el["fetchpriority"]
            if el.has_attr("class"):
                # keep, but drop cover-img crop hooks by leaving class; CSS overrides
                pass
            size = None
            if src.startswith("/images/"):
                size = image_size(ROOT / src.lstrip("/"))
            if size:
                el["width"], el["height"] = str(size[0]), str(size[1])
            if not src_exists(src):
                el.decompose()
    return node.decode_contents().strip()


def related_links(soup: BeautifulSoup) -> list[tuple[str, str]]:
    found = []
    seen = set()
    for box in soup.select(".related-articles, .related-section"):
        for link in box.find_all("a"):
            href = fix_href(link.get("href"))
            label = plain_text(link)
            if not href or not label or href in seen:
                continue
            if not href.startswith("/") or href.startswith("/images/"):
                continue
            seen.add(href)
            found.append((label, href))
    return found[:4]


def font_links() -> str:
    return """  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:ital,wght@0,400;0,500;0,600;0,700;1,400&family=Cormorant+Garamond:ital,wght@0,500;0,600;0,700;1,500;1,600&family=Source+Serif+4:ital,opsz,wght@0,8..60,400;0,8..60,600;1,8..60,400;1,8..60,500&display=swap" rel="stylesheet" />"""


def gtag() -> str:
    return """  <script async src="https://www.googletagmanager.com/gtag/js?id=G-8SE4EEVRDY"></script>
  <script>
    window.dataLayer = window.dataLayer || [];
    function gtag(){dataLayer.push(arguments);}
    gtag('js', new Date());
    gtag('config', 'G-8SE4EEVRDY');
  </script>"""


def masthead(active: str | None = None) -> str:
    items = []
    for key, label, href in NAV:
        current = ' aria-current="page"' if active == key else ""
        items.append(f'<li><a href="{href}"{current}>{label}</a></li>')
    overlay = []
    for key, label, href in NAV:
        overlay.append(f'<a href="{href}">{label}</a>')
    overlay.append('<a href="/about/">About</a>')
    overlay.append('<a href="/#newsletter">Subscribe</a>')
    return f"""<a class="skip" href="#content">Skip to content</a>
<header class="masthead">
  <a class="wordmark" href="/">The Splendid <em>Edit</em></a>
  <ul class="mast-nav">
    {''.join(items)}
  </ul>
  <div class="mast-tools">
    <a class="mast-subscribe" href="/#newsletter">Subscribe</a>
    <button class="nav-toggle" type="button" data-nav-toggle aria-expanded="false" aria-controls="site-menu">Menu</button>
  </div>
</header>
<div class="nav-overlay" id="site-menu" data-nav-menu aria-hidden="true">
  <div class="nav-overlay-bar">
    <a class="wordmark" href="/">The Splendid <em>Edit</em></a>
    <button class="nav-toggle" type="button" data-nav-close>Close</button>
  </div>
  <nav>
    {''.join(overlay)}
  </nav>
</div>"""


def footer() -> str:
    cities = "\n".join(
        f'<a href="/city/{slug}/">{name}</a>' for slug, name, _ in CITIES[:8]
    )
    return f"""<footer class="site-footer">
  <div class="footer-grid">
    <div class="footer-brand">
      <a class="footer-word" href="/">The Splendid Edit</a>
      <p class="footer-tag">Luxury stays. Fashion weeks.<br>Perfectly edited.</p>
    </div>
    <div class="footer-col">
      <h2>The Edit</h2>
      <a href="/fashion/">Style</a>
      <a href="/beauty/">Beauty</a>
      <a href="/travel/">Travel</a>
      <a href="/culture/">Culture</a>
      <a href="/archive/">Archive</a>
    </div>
    <div class="footer-col">
      <h2>City Guides</h2>
      {cities}
    </div>
    <div class="footer-col">
      <h2>The Desk</h2>
      <a href="/about/">About</a>
      <a href="/masthead/">Masthead</a>
      <a href="/contact/">Contact</a>
      <a href="/editorial-policy/">Editorial Policy</a>
    </div>
    <div class="footer-col">
      <h2>Splendid</h2>
      <a href="https://worldofsplendid.com/" target="_blank" rel="noopener">worldofsplendid.com</a>
      <a href="https://studio.worldofsplendid.com/" target="_blank" rel="noopener">Studio Splendid</a>
    </div>
  </div>
  <div class="footer-base">
    <p>&copy; 2026 The Splendid Edit · A Splendid Media Publication</p>
    <nav>
      <a href="/privacy-policy/">Privacy</a>
      <a href="/cookie-policy/">Cookies</a>
      <a href="/terms-of-use/">Terms</a>
    </nav>
  </div>
</footer>
<script src="/assets/site.js" defer></script>"""


def newsletter_form(stacked: bool = True) -> str:
    if stacked:
        return """<form class="rail-form" data-newsletter>
        <input type="email" name="email" placeholder="Email address" aria-label="Email address" required />
        <button type="submit">Subscribe</button>
        <p class="form-msg" data-newsletter-msg></p>
      </form>"""
    return """<form class="inline-form" data-newsletter>
      <input type="email" name="email" placeholder="Email address" aria-label="Email address" required />
      <button type="submit">Subscribe</button>
    </form>
    <p class="form-msg" data-newsletter-msg></p>"""


def shell(head_inner: str, body: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
{gtag()}
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
{head_inner}
  <link rel="icon" href="/favicon.ico?v=2" sizes="any" />
  <link rel="icon" type="image/svg+xml" href="/favicon.svg?v=2" />
  <link rel="icon" type="image/png" sizes="32x32" href="/favicon-32x32.png?v=2" />
  <link rel="apple-touch-icon" href="/apple-touch-icon.png?v=2" />
{font_links()}
  <link rel="stylesheet" href="/assets/site.css" />
</head>
<body>
{masthead_placeholder(body)}
</body>
</html>
"""


def masthead_placeholder(body: str) -> str:
    return body


def document(title: str, description: str, canonical: str, extra_head: str, main: str, active: str | None, robots: str = "") -> str:
    robots_tag = f"  <meta name=\"robots\" content=\"{robots}\" />\n" if robots else ""
    desc_tag = f'  <meta name="description" content="{esc(description)}" />\n' if description else ""
    can_tag = f'  <link rel="canonical" href="{esc(canonical)}" />\n' if canonical else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
{gtag()}
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{esc(title)}</title>
{desc_tag}{can_tag}{robots_tag}{extra_head}
  <link rel="icon" href="/favicon.ico?v=2" sizes="any" />
  <link rel="icon" type="image/svg+xml" href="/favicon.svg?v=2" />
  <link rel="icon" type="image/png" sizes="32x32" href="/favicon-32x32.png?v=2" />
  <link rel="apple-touch-icon" href="/apple-touch-icon.png?v=2" />
{font_links()}
  <link rel="stylesheet" href="/assets/site.css" />
</head>
<body>
{masthead(active)}
{main}
{footer()}
</body>
</html>
"""


def rail(related_html: str) -> str:
    return f"""<aside class="story-rail">
    <div class="rail-block">
      <h2>The Edit</h2>
      <p class="rail-note">The dispatch, direct to your inbox.</p>
      {newsletter_form(True)}
    </div>
    <div class="rail-block">
      <h2>You’ll also like</h2>
      <ul class="rail-list">
        {related_html}
      </ul>
    </div>
  </aside>"""


def trim_deck(text: str, limit: int = 168) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0]
    return cut + "…"


def card_html(item: dict, eager: bool = False) -> str:
    media = '<figure class="no-photo"></figure>'
    if item.get("image"):
        loading = "eager" if eager else "lazy"
        fetch = ' fetchpriority="high"' if eager else ""
        dims = ""
        if item.get("width"):
            dims = f' width="{item["width"]}" height="{item["height"]}"'
        media = f'<figure><img src="{esc(item["image"])}" alt="{esc(item["title_plain"])}" loading="{loading}" decoding="async"{fetch}{dims}></figure>'
    cat = CATS.get(item["category"], ("The Edit", "/", ""))[0]
    date = f' <span>{esc(item["date"])}</span>' if item.get("date") else ""
    deck = trim_deck(item.get("deck") or "")
    return f"""<a class="portrait-card" href="/{esc(item["slug"])}/">
      {media}
      <h3>{esc(item["title_plain"])}</h3>
      <p class="card-deck">{esc(deck)}</p>
      <p class="card-meta"><em>{esc(cat)}</em>{date}</p>
    </a>"""


def parse_article(path: Path) -> dict | None:
    slug = path.parent.name
    if path.parent == ROOT or slug in PAGE_DIRS or path.parent.parent.name in ("author", "city"):
        return None
    raw = path.read_text(encoding="utf-8", errors="replace")
    original_len = len(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", raw)))
    soup = BeautifulSoup(raw, "html.parser")
    node = story_node(soup)
    if node is None or node.name == "body":
        return None
    # Policies accidentally? page-body handled elsewhere.
    if node.get("class") and "page-body" in node.get("class", []):
        return None
    bits = head_bits(soup, slug, slug)
    h1 = soup.find("h1")
    title_plain = plain_text(h1) or slug.replace("-", " ")
    kicker_el = soup.select_one(".article-kicker, .kicker")
    kicker = plain_text(kicker_el)
    author, author_href, date = author_date(soup)
    src, alt = hero_image(soup)
    src = normalize_src(src)
    if not src_exists(src):
        src = ""
    before = plain_text(node)
    related = related_links(soup)
    body = clean_story(node)
    after = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body))
    category = classify(slug, bits["genre"], kicker, title_plain)
    width = height = None
    if src.startswith("/images/"):
        size = image_size(ROOT / src.lstrip("/"))
        if size:
            width, height = size
    return {
        "slug": slug,
        "path": path,
        "title_tag": bits["title"],
        "title_plain": title_plain,
        "title_html": title_html(h1) if h1 else esc(title_plain),
        "deck": bits["description"],
        "canonical": bits["canonical"] or f"{SITE}/{slug}/",
        "metas": bits["metas"],
        "ld": bits["ld"],
        "kicker": kicker,
        "author": author,
        "author_href": fix_href(author_href) if author_href else None,
        "date": date,
        "image": src,
        "alt": alt or title_plain,
        "width": width,
        "height": height,
        "body": body,
        "related": related,
        "category": category,
        "before_len": len(before),
        "after_len": len(after),
        "raw_len": original_len,
    }


def render_article(item: dict, catalog: dict[str, dict]) -> str:
    label, href, _ = CATS[item["category"]]
    crumbs = f'<p class="crumbs"><a href="/">Home</a> <span>/</span> <a href="{href}">{esc(label)}</a></p>'
    kicker = item["kicker"] or label
    byline_name = item["author"]
    if item["author_href"]:
        byline = f'<p class="story-byline">by <a href="{esc(item["author_href"])}">{esc(byline_name)}</a></p>'
    else:
        byline = f'<p class="story-byline">by {esc(byline_name)}</p>'
    date = f'<p class="story-date">{esc(item["date"])}</p>' if item["date"] else ""
    media = ""
    if item["image"]:
        dims = ""
        if item.get("width"):
            dims = f' width="{item["width"]}" height="{item["height"]}"'
        media = f"""<figure class="story-hero-media">
      <img src="{esc(item["image"])}" alt="{esc(item["alt"])}" fetchpriority="high" decoding="async"{dims}>
    </figure>"""
    hero_class = "story-hero" if media else "story-hero story-hero-textonly"
    related_items = []
    used = {item["slug"]}
    for label_text, link in item["related"]:
        slug = link.strip("/").split("/")[-1]
        if slug in catalog and slug not in used:
            used.add(slug)
            rel = catalog[slug]
            cat = CATS[rel["category"]][0]
            related_items.append(
                f'<li><a href="/{esc(rel["slug"])}/"><span class="mini-kicker">{esc(cat)}</span><strong>{esc(rel["title_plain"])}</strong></a></li>'
            )
    if len(related_items) < 3:
        pool = [c for c in catalog.values() if c["category"] == item["category"] and c["slug"] not in used]
        pool.sort(key=lambda c: date_key(c["date"]), reverse=True)
        for rel in pool:
            if len(related_items) >= 4:
                break
            used.add(rel["slug"])
            cat = CATS[rel["category"]][0]
            related_items.append(
                f'<li><a href="/{esc(rel["slug"])}/"><span class="mini-kicker">{esc(cat)}</span><strong>{esc(rel["title_plain"])}</strong></a></li>'
            )
    ld = "\n".join(f'  <script type="application/ld+json">\n  {block}\n  </script>' for block in item["ld"])
    extra = ""
    if item["metas"]:
        extra += item["metas"] + "\n"
    if ld:
        extra += ld + "\n"
    main = f"""<main id="content">
  <header class="{hero_class}">
    <div class="story-hero-text">
      {crumbs}
      <p class="kicker">{esc(kicker)}</p>
      <h1 class="story-title">{item["title_html"]}</h1>
      {byline}
      {date}
    </div>
    {media}
  </header>
  <div class="story-layout">
    {rail("".join(related_items))}
    <article class="prose story-body">
      {item["body"]}
    </article>
  </div>
</main>"""
    return document(item["title_tag"], item["deck"], item["canonical"], extra, main, None)


def render_page(path: Path, active: str | None = None) -> str:
    raw = path.read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(raw, "html.parser")
    slug = str(path.parent.relative_to(ROOT)).replace("\\", "/")
    bits = head_bits(soup, slug, plain_text(soup.find("h1")) or slug)
    h1 = soup.find("h1")
    kicker_el = soup.select_one(".page-kicker, .article-kicker, .kicker")
    node = soup.select_one(".page-body") or soup.select_one(".content-wrapper") or soup.find("article")
    body = ""
    if node:
        body = clean_story(node)
    title_h = title_html(h1) if h1 else esc(bits["title"])
    kicker = plain_text(kicker_el)
    kicker_html = f'<p class="kicker">{esc(kicker)}</p>' if kicker else ""
    crumbs = '<p class="crumbs"><a href="/">Home</a></p>'
    ld = "\n".join(f'  <script type="application/ld+json">\n  {block}\n  </script>' for block in bits["ld"])
    extra = (bits["metas"] + "\n") if bits["metas"] else ""
    if ld:
        extra += ld + "\n"
    main = f"""<main id="content" class="page-wrap prose">
    {crumbs}
    {kicker_html}
    <h1 class="page-title">{title_h}</h1>
    {body}
  </main>"""
    return document(bits["title"], bits["description"], bits["canonical"], extra, main, active)


def render_city(path: Path, catalog: dict[str, dict]) -> str:
    raw = path.read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(raw, "html.parser")
    slug = path.parent.name
    bits = head_bits(soup, f"city/{slug}", slug)
    h1 = plain_text(soup.find("h1")) or slug
    tag = plain_text(soup.select_one(".city-hero-tagline"))
    cards = []
    for card in soup.select(".article-card"):
        link = card.select_one("a[href]")
        href = fix_href(link.get("href") if link else "")
        title = plain_text(card.select_one(".article-card-title")) or (plain_text(link) if link else "")
        desc = plain_text(card.select_one(".article-card-desc"))
        cat = plain_text(card.select_one(".article-card-category")) or "The Edit"
        image = card.find("img")
        src = normalize_src(image.get("src") if image else "") if image else ""
        if not src_exists(src):
            src = ""
        art_slug = ""
        if href:
            art_slug = href.strip("/").split("/")[-1]
        if art_slug in catalog and catalog[art_slug].get("date"):
            date = catalog[art_slug]["date"]
        else:
            date = ""
        item = {
            "slug": art_slug,
            "title_plain": title,
            "deck": desc,
            "image": src or (catalog.get(art_slug, {}).get("image") if art_slug in catalog else ""),
            "category": "travel" if cat.lower().startswith("travel") else "fashion",
            "date": date,
            "width": None,
            "height": None,
        }
        if item["image"] and item["image"].startswith("/images/"):
            size = image_size(ROOT / item["image"].lstrip("/"))
            if size:
                item["width"], item["height"] = size
        if href and title:
            cards.append(card_html(item))
    grid = "\n".join(cards)
    ld = "\n".join(f'  <script type="application/ld+json">\n  {block}\n  </script>' for block in bits["ld"])
    extra = (bits["metas"] + "\n") if bits["metas"] else ""
    if ld:
        extra += ld + "\n"
    main = f"""<main id="content">
    <header class="section-intro">
      <p class="crumbs"><a href="/">Home</a> <span>/</span> <a href="/destinations/">City Guides</a></p>
      <p class="kicker">City Guide</p>
      <h1>{esc(h1)}</h1>
      <p class="dek">{esc(tag)}</p>
    </header>
    <section class="band">
      <div class="portrait-grid">
        {grid}
      </div>
    </section>
  </main>"""
    return document(bits["title"], bits["description"], bits["canonical"], extra, main, "destinations")


def listing_page(key: str, title: str, dek: str, items: list[dict], canonical_path: str, active: str) -> str:
    cards = "\n".join(card_html(item, eager=(i < 1)) for i, item in enumerate(items))
    count = f'<p class="archive-note">{len(items)} stories</p>' if key == "archive" else ""
    main = f"""<main id="content">
    <header class="section-intro">
      <p class="crumbs"><a href="/">Home</a> <span>/</span> {esc(title)}</p>
      <p class="kicker">The Splendid Edit</p>
      <h1>{esc(title)}</h1>
      <p class="dek">{esc(dek)}</p>
    </header>
    {count}
    <section class="band">
      <div class="portrait-grid">
        {cards}
      </div>
    </section>
  </main>"""
    description = dek
    canonical = f"{SITE}{canonical_path}"
    return document(f"{title} — The Splendid Edit", description, canonical, "", main, active)


def pick(catalog: dict[str, dict], slugs: list[str], category: str | None, n: int, used: set[str]) -> list[dict]:
    chosen = []
    for slug in slugs:
        item = catalog.get(slug)
        if item and slug not in used and item.get("image"):
            used.add(slug)
            chosen.append(item)
        if len(chosen) >= n:
            return chosen
    pool = [c for c in catalog.values() if c["slug"] not in used and c.get("image")]
    if category:
        pool = [c for c in pool if c["category"] == category]
    pool.sort(key=lambda c: date_key(c["date"]), reverse=True)
    for item in pool:
        if len(chosen) >= n:
            break
        used.add(item["slug"])
        chosen.append(item)
    return chosen


def render_home(catalog: dict[str, dict]) -> str:
    used: set[str] = set()
    lead = pick(catalog, ["chanel-metiers-dart-2027-rome-palazzo-farnese", "chanel-aw26-blazy-grand-palais", "cannes-2026-best-dressed-red-carpet"], "fashion", 1, used)[0]
    sides = pick(catalog, ["alexander-mcqueen-virginia-burlina-creative-director", "villa-sant-andrea-casa-marina-taormina", "schiaparelli-va-fashion-becomes-art", "hinoki-silence-tokyo"], None, 2, used)
    bands = [
        ("Style", "/fashion/", "fashion", ["dior-anderson-tuileries-aw26", "saint-laurent-winter-2026-vaccarello-paris", "prada-ss27-clarity-milan"]),
        ("Beauty", "/beauty/", "beauty", ["gucci-loreal-beauty-license", "seoul-beauty-fashion-week-ready", "myeongdong-lienjang-skin"]),
        ("The Stay", "/travel/", "travel", ["hinoki-silence-tokyo", "capella-kyoto-kengo-kuma", "six-senses-london-whiteley-bayswater"]),
        ("Culture", "/culture/", "culture", ["costume-art-mannequins-met", "vivienne-westwood-bowes-museum", "alaia-dior-fondation-paris-extended"]),
    ]
    sections = []
    for label, href, cat, slugs in bands:
        items = pick(catalog, slugs, cat, 3, used)
        cards = "\n".join(card_html(item) for item in items)
        sections.append(f"""<section class="band">
      <div class="band-head">
        <h2>{label}</h2>
        <a href="{href}">All stories</a>
      </div>
      <div class="portrait-grid">{cards}</div>
    </section>""")
    side_html = []
    for item in sides:
        dims = f' width="{item["width"]}" height="{item["height"]}"' if item.get("width") else ""
        side_html.append(f"""<a class="side-card" href="/{esc(item["slug"])}/">
        <figure><img src="{esc(item["image"])}" alt="{esc(item["title_plain"])}" loading="lazy" decoding="async"{dims}></figure>
        <p class="kicker">{esc(item["kicker"] or CATS[item["category"]][0])}</p>
        <h3>{item["title_html"]}</h3>
      </a>""")
    lead_dims = f' width="{lead["width"]}" height="{lead["height"]}"' if lead.get("width") else ""
    cities = "\n".join(
        f'<li><a href="/city/{slug}/"><strong>{name}</strong><span>{esc(blurb)}</span></a></li>'
        for slug, name, blurb in CITIES
    )
    section_links = "\n".join(f'<a href="{href}">{label}</a>' for _, label, href in NAV)
    ld = """  <script type="application/ld+json">
  {
    "@context": "https://schema.org",
    "@graph": [
      {
        "@type": "WebSite",
        "@id": "https://splendidedit.com/#website",
        "url": "https://splendidedit.com/",
        "name": "The Splendid Edit",
        "description": "Luxury hotel stays, fashion week coverage and perfectly curated travel.",
        "publisher": { "@id": "https://splendidedit.com/#organization" },
        "inLanguage": "en-AU"
      },
      {
        "@type": "Organization",
        "@id": "https://splendidedit.com/#organization",
        "name": "The Splendid Edit",
        "url": "https://splendidedit.com/",
        "logo": { "@type": "ImageObject", "url": "https://splendidedit.com/favicon.svg" },
        "parentOrganization": { "@type": "Organization", "name": "Splendid Media Pty Ltd", "url": "https://worldofsplendid.com/" }
      }
    ]
  }
  </script>"""
    main = f"""<main id="content">
  <section class="home-hero">
    <nav class="home-sections" aria-label="Sections">
      {section_links}
      <a href="/about/">About</a>
    </nav>
    <a class="home-lead" href="/{esc(lead["slug"])}/">
      <figure><img src="{esc(lead["image"])}" alt="{esc(lead["title_plain"])}" fetchpriority="high" decoding="async"{lead_dims}></figure>
      <p class="kicker">{esc(lead["kicker"] or "From the magazine")}</p>
      <h2>{lead["title_html"]}</h2>
      <p class="card-deck">{esc(trim_deck(lead["deck"], 180))}</p>
      <p class="card-meta"><em>by {esc(lead["author"])}</em> <span>{esc(lead["date"])}</span></p>
    </a>
    <div class="side-stack">
      {''.join(side_html)}
    </div>
  </section>
  {''.join(sections)}
  <section class="band">
    <div class="band-head">
      <h2>City Guides</h2>
      <a href="/destinations/">All cities</a>
    </div>
    <ul class="city-list">{cities}</ul>
  </section>
  <section class="newsletter-band" id="newsletter">
    <div>
      <p class="kicker">Newsletter</p>
      <h2>The edit, direct to your inbox.</h2>
    </div>
    <div>
      {newsletter_form(False)}
    </div>
  </section>
</main>"""
    extra = f"""  <meta property="og:title" content="The Splendid Edit — Luxury stays. Fashion weeks. Perfectly edited." />
  <meta property="og:description" content="Luxury hotel stays, fashion week coverage and perfectly curated travel." />
  <meta property="og:image" content="{SITE}{lead["image"]}" />
  <meta property="og:url" content="{SITE}/" />
  <meta property="og:type" content="website" />
  <meta property="og:site_name" content="The Splendid Edit" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="The Splendid Edit" />
  <meta name="twitter:description" content="Luxury hotel stays, fashion week coverage and perfectly curated travel." />
  <meta name="twitter:image" content="{SITE}{lead["image"]}" />
{ld}
"""
    page = document(
        "The Splendid Edit — Luxury stays. Fashion weeks. Perfectly edited.",
        "The Splendid Edit — luxury hotel stays, fashion week coverage and perfectly curated travel. An Australian editorial publication by Splendid Media.",
        f"{SITE}/",
        extra,
        main,
        None,
    )
    return page, [lead["slug"]] + [s["slug"] for s in sides] + sorted(used)


def render_404() -> str:
    main = """<main id="content" class="miss">
    <p class="kicker">404</p>
    <h1>This page has left the issue.</h1>
    <p>The story you asked for is not on the desk. The current edition is on the front, filed by section.</p>
    <div class="miss-links">
      <a href="/">Home</a>
      <a href="/fashion/">Style</a>
      <a href="/beauty/">Beauty</a>
      <a href="/travel/">Travel</a>
      <a href="/culture/">Culture</a>
      <a href="/archive/">Archive</a>
    </div>
  </main>"""
    return document("Page not found — The Splendid Edit", "The page you requested is not part of this issue.", f"{SITE}/404.html", "", main, None, robots="noindex")


def render_redirect(target: str, title: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>{esc(title)} — The Splendid Edit</title>
  <link rel="canonical" href="{SITE}{target}" />
  <meta http-equiv="refresh" content="0;url={target}" />
  <link rel="stylesheet" href="/assets/site.css" />
  <script>location.replace("{target}");</script>
</head>
<body>
  <main class="page-wrap">
    <p class="kicker">The Splendid Edit</p>
    <h1 class="page-title">{esc(title)}</h1>
    <p><a href="{target}">Continue to {esc(title)}</a></p>
  </main>
</body>
</html>
"""


def load_lastmod() -> dict[str, str]:
    last = {}
    sitemap = ROOT / "sitemap.xml"
    if not sitemap.exists():
        return last
    text = sitemap.read_text(encoding="utf-8", errors="replace")
    for loc, mod in re.findall(r"<loc>(.*?)</loc>\s*<lastmod>(.*?)</lastmod>", text):
        last[loc] = mod
    return last


def write_sitemap(urls: list[tuple[str, str, str]]) -> None:
    lastmods = load_lastmod()
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, freq, priority in urls:
        mod = lastmods.get(loc, TODAY)
        lines.append("  <url>")
        lines.append(f"    <loc>{loc}</loc>")
        lines.append(f"    <lastmod>{mod}</lastmod>")
        lines.append(f"    <changefreq>{freq}</changefreq>")
        lines.append(f"    <priority>{priority}</priority>")
        lines.append("  </url>")
    lines.append("</urlset>")
    (ROOT / "sitemap.xml").write_text("\n".join(lines) + "\n", encoding="utf-8")


def fix_news_sitemap() -> None:
    path = ROOT / "sitemap-news.xml"
    if not path.exists():
        return
    text = path.read_text(encoding="utf-8")
    text = text.replace("capella-kyoto-opening/", "capella-kyoto-kengo-kuma/")
    text = text.replace("airelles-palladio-venezia/", "airelles-palladio-venice/")
    text = re.sub(r"six-senses-london-whiteley(?!-)", "six-senses-london-whiteley-bayswater", text)
    path.write_text(text, encoding="utf-8")


def check_links() -> list[str]:
    broken = []
    for path in ROOT.rglob("*.html"):
        if any(part.startswith(".") for part in path.parts):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for href in re.findall(r'href="(/[^"]*)"', text):
            clean = href.split("#")[0].split("?")[0]
            if clean in ("", "/"):
                continue
            if clean.endswith((".jpg", ".jpeg", ".png", ".svg", ".webp", ".css", ".js")):
                target = ROOT / clean.lstrip("/")
                if not target.is_file():
                    broken.append(f"{path.relative_to(ROOT)} -> {href}")
                continue
            folder = ROOT / clean.strip("/")
            if clean.endswith(".html"):
                if not (ROOT / clean.lstrip("/")).is_file():
                    broken.append(f"{path.relative_to(ROOT)} -> {href}")
                continue
            if not (folder / "index.html").is_file() and not folder.is_file():
                broken.append(f"{path.relative_to(ROOT)} -> {href}")
        for src in re.findall(r'src="(/images/[^"]+)"', text):
            if not (ROOT / src.lstrip("/")).is_file():
                broken.append(f"{path.relative_to(ROOT)} img {src}")
    return broken


def main() -> None:
    catalog: dict[str, dict] = {}
    warnings = []
    article_paths = sorted(ROOT.glob("*/index.html"))
    for path in article_paths:
        item = parse_article(path)
        if not item:
            continue
        if item["before_len"] and item["after_len"] < item["before_len"] * 0.75:
            warnings.append(f"shrink {item['slug']}: {item['before_len']} -> {item['after_len']}")
        catalog[item["slug"]] = item

    for slug, item in catalog.items():
        path = item["path"]
        path.write_text(render_article(item, catalog), encoding="utf-8")

    for directory in sorted(PAGE_DIRS):
        path = ROOT / directory / "index.html"
        if path.exists():
            active = "about" if directory == "about" else None
            path.write_text(render_page(path, active), encoding="utf-8")

    for path in sorted((ROOT / "author").glob("*/index.html")):
        path.write_text(render_page(path), encoding="utf-8")

    for path in sorted((ROOT / "city").glob("*/index.html")):
        path.write_text(render_city(path, catalog), encoding="utf-8")

    by_cat: dict[str, list[dict]] = {key: [] for key in CATS}
    for item in catalog.values():
        by_cat[item["category"]].append(item)
    for key, items in by_cat.items():
        items.sort(key=lambda c: date_key(c["date"]), reverse=True)

    label, _, dek = CATS["fashion"]
    (ROOT / "fashion").mkdir(exist_ok=True)
    (ROOT / "fashion" / "index.html").write_text(listing_page("fashion", "Style", dek, by_cat["fashion"], "/fashion/", "fashion"), encoding="utf-8")
    (ROOT / "beauty").mkdir(exist_ok=True)
    (ROOT / "beauty" / "index.html").write_text(listing_page("beauty", "Beauty", CATS["beauty"][2], by_cat["beauty"], "/beauty/", "beauty"), encoding="utf-8")
    (ROOT / "travel").mkdir(exist_ok=True)
    (ROOT / "travel" / "index.html").write_text(listing_page("travel", "Travel", CATS["travel"][2], by_cat["travel"], "/travel/", "travel"), encoding="utf-8")
    (ROOT / "culture").mkdir(exist_ok=True)
    (ROOT / "culture" / "index.html").write_text(listing_page("culture", "Culture", CATS["culture"][2], by_cat["culture"], "/culture/", "culture"), encoding="utf-8")
    (ROOT / "design").mkdir(exist_ok=True)
    (ROOT / "design" / "index.html").write_text(listing_page("design", "Design", "Rooms, objects, and the design stories filed with Culture.", by_cat["culture"], "/design/", "culture"), encoding="utf-8")
    (ROOT / "art").mkdir(exist_ok=True)
    (ROOT / "art" / "index.html").write_text(listing_page("art", "Art", "Exhibitions and the art stories filed with Culture.", by_cat["culture"], "/art/", "culture"), encoding="utf-8")

    archive_items = sorted(catalog.values(), key=lambda c: date_key(c["date"]), reverse=True)
    (ROOT / "archive").mkdir(exist_ok=True)
    (ROOT / "archive" / "index.html").write_text(
        listing_page("archive", "Archive", "Every story in The Splendid Edit, newest first.", archive_items, "/archive/", "archive"),
        encoding="utf-8",
    )

    city_cards = []
    for slug, name, blurb in CITIES:
        city_cards.append(f'<li><a href="/city/{slug}/"><strong>{name}</strong><span>{esc(blurb)}</span></a></li>')
    destinations_main = f"""<main id="content">
    <header class="section-intro">
      <p class="crumbs"><a href="/">Home</a> <span>/</span> City Guides</p>
      <p class="kicker">Destinations</p>
      <h1>City Guides</h1>
      <p class="dek">Ten cities. The weeks we return for, and the rooms we book before the schedule is out.</p>
    </header>
    <section class="band">
      <ul class="city-list">{''.join(city_cards)}</ul>
    </section>
  </main>"""
    (ROOT / "destinations").mkdir(exist_ok=True)
    (ROOT / "destinations" / "index.html").write_text(
        document("City Guides — The Splendid Edit", "Ten city guides from The Splendid Edit.", f"{SITE}/destinations/", "", destinations_main, "destinations"),
        encoding="utf-8",
    )
    for slug, name, _ in CITIES:
        folder = ROOT / "destinations" / slug
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "index.html").write_text(render_redirect(f"/city/{slug}/", name), encoding="utf-8")

    home, featured = render_home(catalog)
    (ROOT / "index.html").write_text(home, encoding="utf-8")
    (ROOT / "404.html").write_text(render_404(), encoding="utf-8")

    # Template: a faithful article shell, noindexed, for the next story.
    template_item = catalog.get("celine-winter-2026-rider-paris") or next(iter(catalog.values()))
    template = render_article(template_item, catalog)
    template = template.replace(
        "<head>",
        "<head>\n  <!-- Article template. Copy into /your-slug/index.html and replace the story. Root-relative assets work on splendidedit.com. -->\n  <meta name=\"robots\" content=\"noindex\" />",
        1,
    )
    (ROOT / "_template.html").write_text(template, encoding="utf-8")

    moved = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>The Splendid Edit</title>
  <link rel="canonical" href="https://splendidedit.com/" />
  <meta http-equiv="refresh" content="0;url=/" />
  <link rel="stylesheet" href="/assets/site.css" />
</head>
<body>
  <main class="page-wrap">
    <p class="kicker">The Splendid Edit</p>
    <h1 class="page-title">The current issue is on the front.</h1>
    <p><a href="/">Continue to The Splendid Edit</a></p>
  </main>
</body>
</html>
"""
    (ROOT / "the-splendid-edit-v5.html").write_text(moved, encoding="utf-8")

    urls = [(f"{SITE}/", "daily", "1.0")]
    section_paths = [
        "/fashion/", "/beauty/", "/travel/", "/culture/", "/destinations/",
        "/archive/", "/design/", "/art/", "/about/", "/contact/", "/masthead/",
        "/privacy-policy/", "/editorial-policy/", "/terms-of-use/", "/cookie-policy/",
    ]
    for path in section_paths:
        freq = "weekly" if path in ("/fashion/", "/beauty/", "/travel/", "/culture/", "/archive/", "/destinations/") else "monthly"
        priority = "0.7" if freq == "weekly" else "0.5"
        urls.append((f"{SITE}{path}", freq, priority))
    for slug, name, _ in CITIES:
        urls.append((f"{SITE}/city/{slug}/", "monthly", "0.6"))
    for author in sorted((ROOT / "author").glob("*/index.html")):
        urls.append((f"{SITE}/author/{author.parent.name}/", "monthly", "0.4"))
    for slug in sorted(catalog):
        urls.append((f"{SITE}/{slug}/", "yearly", "0.8"))
    write_sitemap(urls)
    fix_news_sitemap()

    broken = check_links()
    counts = {key: len(items) for key, items in by_cat.items()}
    print("articles", len(catalog))
    print("categories", counts)
    print("homepage stories", len(set(featured)))
    print("warnings", len(warnings))
    for line in warnings[:30]:
        print(" ", line)
    print("broken", len(broken))
    for line in broken[:40]:
        print(" ", line)


if __name__ == "__main__":
    main()
