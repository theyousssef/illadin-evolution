"""Build a self-contained Arabic reading app from the cached Wix pages."""
import json
import re
import shutil
import subprocess
import unicodedata
from collections import Counter, defaultdict
from html import escape
from urllib.parse import quote, unquote, urljoin, urlsplit

from download import DIST, SITE, SOURCE, is_site_page, media_key, page_file, page_path, save_json, sitemap_posts, write
from inspect_archive import article_body, background_url, canonical, image_url, meta, soup_for
from render import about_page, all_posts, article_page, date_label, library, tag_page

SERIES = (
    "أيقونات التطور", "شهادة الأحافير", "تفنيد أركان الداروينية", "تصميم الحياة",
    "الفطرة الحيوانية", "تشابه المكونات", "العلم و حقائقه",
)
HOME_ANCHORS = {
    "adi_page1002_1_114": "index.html#library",
    "adi_page1002_1_116": "about.html",
    "adi_page1002_1_102": "about.html#contact",
}
BLOCKS = {"p", "pre", "li", "blockquote", "figcaption", "h2", "h3", "h4", "h5", "h6"}
KEEP = BLOCKS | {"a", "b", "br", "code", "del", "em", "figure", "img", "ol", "s", "strong", "sub",
                 "sup", "table", "tbody", "td", "th", "thead", "tr", "u", "ul", "video", "hr"}
ARABIC = re.compile(r"[\u0620-\u063F\u0641-\u064A\u066E-\u066F\u0671-\u06D3]")
LATIN = re.compile(r"[A-Za-zÀ-ɏ]")
YOUTUBE = re.compile(r"/(?:vi|vi_webp)/([\w-]{11})(?:/|$)")
VIDEO_PREVIEW = re.compile(r"^https?://(?:i\.ytimg\.com|img\.youtube\.com)/")
URL_LABEL = re.compile(r"^(?:https?://|www\.|(?:t\.ly|wix\.to)/)\S+$", re.I)
COLOR = re.compile(r"#[\da-f]{3}(?:[\da-f]{3})?|rgba?\([\d ,.]+\)", re.I)


def read_json(name):
    path = SOURCE / (name + ".json")
    return json.loads(path.read_text()) if path.exists() else {}


def compact(text):
    return " ".join(text.split())


def block_direction(text):
    arabic = len(ARABIC.findall(text))
    latin = len(LATIN.findall(text))
    if arabic and arabic >= latin * 0.5:
        return "rtl"
    return "ltr" if latin else "rtl"


def safe_href(url):
    return urlsplit(url).scheme.lower() in {"https", "http", "mailto", "tel"}


def sidebar_heading(tag, text):
    if not 4 <= len(text) <= 135:
        return False
    if tag.name in ("h2", "h3", "h4"):
        return True
    if tag.name != "p":
        return False
    if re.match(r"^(?:المبحث|الفصل|القسم|المحور)\s+\S+", text) and len(text) < 106:
        return True
    if not ARABIC.search(text):
        return False
    for strong in tag.find_all(["strong", "b"]):
        if strong.find("u") and compact(strong.get_text()) == text:
            return True
    return False


def emphasis_style(tag):
    styles = []
    for declaration in tag.get("style", "").split(";"):
        key, _, value = declaration.strip().partition(":")
        if key in {"color", "background-color"} and COLOR.fullmatch(value.strip()):
            styles.append(f"{key}:{value.strip()}")
    return ";".join(styles)


def photos_for(media):
    soup = soup_for(SOURCE / "home.html")
    landing = soup.select_one("#comp-mkt60ogd")
    if not landing:
        raise ValueError("Homepage introduction was missing")
    photos = [(media.get(media_key(image_url(tag))), tag.get("alt", ""))
              for tag in landing.find_all("img") if image_url(tag)]
    paragraphs = [tag.get_text(" ", strip=True) for tag in landing.find_all("p")]
    return [item for item in photos if item[0]], paragraphs[0], paragraphs[1]


def post_id(url):
    return page_file(url).stem


def cover_thumbnail(cover):
    if not cover:
        return ""
    source = DIST / cover
    destination = DIST / "thumbs" / (source.stem + ".jpg")
    if destination.exists():
        return destination.relative_to(DIST).as_posix()
    if shutil.which("sips") and source.suffix.lower() not in {".svg", ".gif"}:
        destination.parent.mkdir(parents=True, exist_ok=True)
        command = ["sips", "-Z", "780", "-s", "format", "jpeg", "-s", "formatOptions", "82",
                   str(source), "--out", str(destination)]
        subprocess.run(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    return destination.relative_to(DIST).as_posix() if destination.is_file() and destination.stat().st_size else cover


def extract_post(soup, submitted, media):
    body = article_body(soup)
    title_element = soup.select_one('[data-hook="post-title"] h1, h1[data-hook="post-title"]')
    title = title_element.get_text(" ", strip=True) if title_element else meta(soup, "og:title")
    if not title or not body or not body.get_text(strip=True):
        raise ValueError(f"No article title or body found in {submitted}")
    date = meta(soup, "article:published_time")[:10]
    read = soup.select_one('[data-hook="time-to-read"]')
    minutes = re.search(r"\d+", read.get_text()) if read else None
    local_image = ""
    cover_urls = [meta(soup, "og:image"), *(image_url(tag) for tag in body.find_all("img", limit=4))]
    for url in filter(None, cover_urls):
        local_image = media.get(media_key(url), "")
        if local_image:
            break
    opening = [compact(tag.get_text()) for tag in body.select("p, blockquote") if tag.get_text(strip=True)]
    description = next((text for text in opening[:12] if len(text) >= 70 and block_direction(text) == "rtl"), "")
    description = description or meta(soup, "og:description") or (opening[0] if opening else "")
    if len(description) > 210:
        description = description[:205].rsplit(" ", 1)[0] + "…"
    return {
        "id": post_id(submitted), "title": title, "url": canonical(soup) or submitted,
        "author": meta(soup, "article:author"), "date": date, "dateLabel": date_label(date),
        "minutes": int(minutes.group()) if minutes else 0,
        "cover": cover_thumbnail(local_image), "excerpt": description,
        "series": next((group for group in SERIES if title.startswith(group)), ""),
    }


def clean_article(soup, post, local_pages, short_links, media, videos, warnings, stats):
    body = article_body(soup)
    origin = post["url"]

    for embedded in body.find_all("figure", attrs={"data-hook": "figure-VIDEO"}):
        native = embedded.find("video")
        preview = next((url for url in (background_url(item) for item in embedded.find_all(style=True))
                        if url), "")
        video_id = YOUTUBE.search(urlsplit(preview).path) if VIDEO_PREVIEW.match(preview) else None
        if native and safe_href(native.get("src", "")):
            remote = native["src"]
            native.attrs = {"controls": "", "preload": "none"}
            if remote in videos:
                native["src"] = "../" + videos[remote]
                stats["localVideoEmbeds"] += 1
            else:
                native["src"] = remote
            continue
        caption = embedded.find("figcaption")
        caption_link = caption.find("a", href=True) if caption else None
        remote_link = f"https://www.youtube.com/watch?v={video_id.group(1)}" if video_id else ""
        if not remote_link and caption_link:
            proposed = urlsplit(caption_link["href"])
            if proposed.hostname in {"www.youtube.com", "youtu.be", "vimeo.com", "player.vimeo.com"}:
                remote_link = caption_link["href"]
        preview_path = media.get(media_key(preview)) if preview else ""
        if not remote_link:
            warnings["unidentified_embeds"].append({"article": origin, "preview": preview})
            if preview_path:
                embedded["class"] = "video-card"
                embedded.insert(0, soup.new_tag("img", src="../" + preview_path,
                                                alt="معاينة الفيديو", loading="lazy"))
            continue
        if caption:
            caption.extract()
        embedded.clear()
        embedded["class"] = "video-card"
        link = soup.new_tag("a", href=remote_link)
        if preview_path:
            local = "../" + preview_path
            link.append(soup.new_tag("img", src=local, alt="", loading="lazy", decoding="async"))
        elif preview:
            warnings["missing_video_previews"].append(preview)
        link.append("شاهد الفيديو")
        embedded.append(link)
        if caption:
            embedded.append(caption)

    for item in body.find_all(["button", "script", "style", "svg", "noscript", "iframe"]):
        if item.name:
            item.decompose()

    for tag in body.find_all(True):
        if not tag.name:
            continue
        attrs = {}
        identity = tag.get("id")
        if identity and tag.name in BLOCKS and re.fullmatch(r"[\w:.-]+", identity):
            attrs["id"] = identity
        if tag.name == "a":
            raw = tag.get("href", "")
            href = urljoin(origin, raw)
            target = short_links.get(href, href)
            if raw.startswith("#"):
                attrs["href"] = raw
            elif is_site_page(target):
                destination = local_pages.get(page_path(target))
                fragment = unquote(urlsplit(target).fragment)
                if page_path(target) in {"/molakhasat", "/molakhasat/blog"} and fragment in HOME_ANCHORS:
                    destination, fragment = HOME_ANCHORS[fragment], ""
                if destination:
                    if fragment:
                        destination = destination.split("#", 1)[0] + "#" + quote(fragment, safe=":._-")
                    attrs["href"] = "../" + destination
                    stats["rewrittenInternalLinks"] += 1
                else:
                    warnings["unmapped_internal_links"].append(target)
                    attrs["href"] = "../index.html#library"
            elif raw and safe_href(href):
                attrs["href"] = href
                if urlsplit(href).scheme in {"http", "https"}:
                    attrs.update(target="_blank", rel="noopener noreferrer")
            if URL_LABEL.fullmatch(compact(tag.get_text())):
                attrs["dir"] = "ltr"
            if "href" not in attrs:
                tag.unwrap()
                continue
        elif tag.name == "img":
            raw = image_url(tag)
            if raw.startswith("../media/"):
                local = raw
            else:
                local = media.get(media_key(raw), "") if raw else ""
                if local:
                    local = "../" + local
            if not local:
                warnings["missing_article_images"].append({"article": origin, "image": raw})
                tag.decompose()
                continue
            alt = tag.get("alt", "")
            attrs = dict(src=local, alt=alt, loading="lazy", decoding="async")
            stats["articleImagePlacements"] += 1
            if raw and not raw.startswith("../") and not tag.find_parent("a"):
                if alt:
                    label = f"عرض الصورة بالحجم الكامل: {alt}"
                else:
                    label = "عرض الصورة بالحجم الكامل"
                tag.wrap(soup.new_tag("a", href=local, **{"aria-label": label}))
        elif tag.name == "figure" and "video-card" in tag.get("class", []):
            attrs["class"] = "video-card"
        elif tag.name == "video":
            attrs = {key: tag[key] for key in ("controls", "preload", "src") if key in tag.attrs}
        if tag.name in {"td", "th"}:
            for name in ("colspan", "rowspan"):
                if str(tag.get(name, "")).isdigit():
                    attrs[name] = tag[name]
        if tag.name in {"span", "p", "strong", "em"}:
            style = emphasis_style(tag)
            if style:
                attrs["style"] = style
        if tag.name in KEEP or (tag.name == "span" and attrs):
            tag.attrs = attrs
        else:
            tag.unwrap()

    outline = []
    text_blocks = []
    for block in body.find_all(list(BLOCKS)):
        # Count only the innermost text block so searchable text isn't repeated.
        if block.find(list(BLOCKS)):
            continue
        text = compact(block.get_text(" "))
        if not text:
            if block.name == "p":
                block["class"] = "blank"
            continue
        block["dir"] = block_direction(text)
        if block["dir"] == "ltr" and not ARABIC.search(text):
            block["lang"] = "en"
        text_blocks.append(text)
        if sidebar_heading(block, text):
            if block.name == "p":
                block.name = "h2"
            identity = block.get("id", f"section-{len(outline) + 1}")
            block["id"] = identity
            outline.append((identity, text))

    return body.decode_contents(), outline, "\n".join(text_blocks)


def script_data(filename, name, data):
    js = "window." + name + " = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n"
    write(DIST / "assets" / filename, js.encode())


def local_title_aliases(posts, source_links, short_links):
    """Match blocked short URLs by an exact title or an identical known citation label."""
    labels = defaultdict(set)
    candidates = defaultdict(set)
    by_path = {page_path(post["url"]): post["url"] for post in posts}
    title_labels = defaultdict(set)
    for post in posts:
        title_labels[normalized_label(post["title"])].add(post["url"])
    series_labels = [normalized_label(group) for group in SERIES]
    for soup, post in source_links:
        url = post["url"]
        for link in article_body(soup).select("a[href]"):
            href = urljoin(url, link["href"])
            text = normalized_label(link.get_text())
            if len(text) < 16:
                continue
            target = short_links.get(href, href)
            if is_site_page(target) and page_path(target) in by_path:
                if any(group in text for group in series_labels):
                    labels[text].add(by_path[page_path(target)])
            elif href not in short_links and urlsplit(href).hostname == "t.ly":
                candidates[href].add(text)
    aliases = {}
    for short, texts in candidates.items():
        matches = set().union(*(labels[text] | title_labels[text] for text in texts))
        if len(matches) == 1:
            aliases[short] = next(iter(matches))
    return aliases


def normalized_label(text):
    text = unicodedata.normalize("NFKC", text).casefold().translate(
        str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه"}))
    label = " ".join(re.findall(r"[^\W_]+", text))
    return re.sub(r"^(?:راجع |انظر |مراجعه )?(?:مقال |مقاله )", "", label)


def tag_pages(posts, local_pages, discovered):
    tags = {}
    for path in discovered:
        if not path.startswith("/molakhasat/blog/hashtags/"):
            continue
        label = path.rsplit("/", 1)[-1]
        filename = f"tag-{quote(label, safe='')}.html"
        tags[label] = filename
        local_pages[path] = filename
    return tags


def build():
    media = read_json("media-map")
    videos = read_json("video-map")
    short_links = read_json("short-links")
    discovered = read_json("discovered-links")
    fetched = [(url, soup_for(page_file(url))) for url in sitemap_posts()]
    posts_by_url = {url: extract_post(soup, url, media) for url, soup in fetched}
    posts = sorted(posts_by_url.values(), key=lambda item: item["date"], reverse=True)
    local_pages = {"/molakhasat": "index.html", "/molakhasat/blog": "index.html#library"}
    for submitted, post in posts_by_url.items():
        article_path = f'articles/{post["id"]}.html'
        local_pages[page_path(submitted)] = article_path
        local_pages[page_path(post["url"])] = article_path

    linked_tags = tag_pages(posts, local_pages, discovered)
    aliases = local_title_aliases(posts, [(soup, posts_by_url[url]) for url, soup in fetched], short_links)
    short_links.update(aliases)
    warnings = defaultdict(list)
    stats = Counter()
    full_text = {}
    tag_members = defaultdict(set)
    for submitted, soup in fetched:
        post = posts_by_url[submitted]
        body = article_body(soup)
        for tag in body.select("a[href]"):
            href = urljoin(post["url"], tag["href"])
            path = page_path(href)
            if is_site_page(href) and path.startswith("/molakhasat/blog/hashtags/"):
                tag_members[path.rsplit("/", 1)[-1]].add(post["id"])
        html, outline, search_text = clean_article(soup, post, local_pages, short_links, media, videos, warnings, stats)
        full_text[post["id"]] = search_text
        write(DIST / "articles" / (post["id"] + ".html"), article_page(post, html, outline).encode())

    for label, filename in linked_tags.items():
        members = tag_members[label]
        source_tag_file = SOURCE / "hashtags" / f"{label}.html"
        if source_tag_file.is_file():
            for anchor in soup_for(source_tag_file).select('a[href*="/post/"]'):
                target = local_pages.get(page_path(urljoin(SITE, anchor["href"])))
                if target:
                    members.add(target.rsplit("/", 1)[-1].removesuffix(".html"))
        write(DIST / filename, tag_page(label, [post for post in posts if post["id"] in members]).encode())

    photos, subtitle, description = photos_for(media)
    script_data("catalog.js", "archiveCatalog", [{key: val for key, val in item.items() if key not in {"url", "author"}}
                                                 for item in posts])
    script_data("search-index.js", "archiveText", full_text)
    present_series = [group for group in SERIES if any(post["series"] == group for post in posts)]
    write(DIST / "index.html", library(posts, present_series, photos, subtitle).encode())
    write(DIST / "all.html", all_posts(posts).encode())
    write(DIST / "about.html", about_page(photos, subtitle, description).encode())
    save_json(SOURCE / "archive-report.json", {
        "articles": len(posts), "linkedHashtagPages": len(linked_tags), "downloadedImages": len(media),
        "shortLinksMappedByCitation": aliases,
        "unresolvedShortLinks": sorted(set(read_json("short-link-errors")) - short_links.keys()),
        **stats, **warnings,
    })
    print(f"Built {len(posts)} articles, {len(media)} local images, and {stats['rewrittenInternalLinks']} localized links")
    if warnings:
        print("Build exceptions:", {name: len(items) for name, items in warnings.items()})


if __name__ == "__main__":
    build()
