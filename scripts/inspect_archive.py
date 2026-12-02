"""Identify link targets and image requests in the downloaded Wix HTML."""
import json
import re
from collections import Counter, defaultdict
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

from download import SOURCE, SITE, is_site_page, media_key, page_path, save_json


def soup_for(path):
    return BeautifulSoup(path.read_bytes(), "html.parser")


def meta(soup, name):
    tag = soup.find("meta", attrs={"property": name}) or soup.find("meta", attrs={"name": name})
    return tag.get("content", "") if tag else ""


def canonical(soup):
    tag = soup.find("link", rel="canonical")
    return meta(soup, "og:url") or (tag.get("href", "") if tag else "")


def article_body(soup):
    return soup.select_one('[data-hook="post-description"]')


def image_url(tag):
    wrapper = tag.find_parent("wow-image")
    if wrapper and wrapper.get("data-image-info"):
        info = json.loads(wrapper["data-image-info"]).get("imageData", {})
        uri = info.get("uri", "")
        if uri.startswith(("http://", "https://")):
            return uri
        if uri and "/" not in uri:
            return "https://static.wixstatic.com/media/" + uri
    return tag.get("data-pin-media") or tag.get("src", "")


def background_url(tag):
    match = re.search(r"""background-image\s*:\s*url\(\s*['"]?(https?://[^\s)'"<>]+)""", tag.get("style", ""))
    return match.group(1) if match else ""


def asset_urls(soup):
    for tag in soup.find_all(["img", "video"]):
        url = image_url(tag) if tag.name == "img" else tag.get("poster", "")
        if url.startswith(("https://", "http://")):
            yield url
    for tag in soup.select('[style*="background-image"]'):
        url = background_url(tag)
        if url:
            yield url
    cover = meta(soup, "og:image")
    if cover:
        yield cover


def inspect():
    media = defaultdict(set)
    links = Counter()
    hooks = Counter()
    tags = Counter()
    site_links = defaultdict(set)
    for path in [*(SOURCE / "posts").glob("*.html"), SOURCE / "home.html", SOURCE / "blog.html"]:
        soup = soup_for(path)
        url = canonical(soup) or SITE
        body = article_body(soup)
        for requested in asset_urls(soup):
            media[media_key(requested)].add(requested)
        if body is not None:
            hooks.update(tag.get("data-hook", "") for tag in body.select("figure"))
            tags.update(tag.name for tag in body.find_all())
        for tag in soup.select("a[href]"):
            href = urljoin(url, tag["href"])
            if is_site_page(href):
                site_links[page_path(href)].add(href)
            if body is not None and body in tag.parents:
                links[href] += 1
    save_json(SOURCE / "media-requests.json", {key: sorted(value) for key, value in sorted(media.items())})
    save_json(SOURCE / "discovered-links.json", {key: sorted(value) for key, value in sorted(site_links.items())})
    save_json(SOURCE / "article-links.json", dict(links.most_common()))
    print(f"Found {len(media)} unique image URLs across {len(list((SOURCE / 'posts').glob('*.html')))} cached pages")
    print("Figure types", dict(hooks))
    print("Article tags", dict(tags))


if __name__ == "__main__":
    inspect()
