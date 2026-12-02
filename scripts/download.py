"""Download the public Wix pages and media used by the local archive."""
import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote, unquote, urlsplit, urlunsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "archive-source"
DIST = ROOT / "dist"
SITE = "https://illadinstormrage.wixsite.com/molakhasat"
HOST = urlsplit(SITE).hostname
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; PersonalArchive/1.0)"}


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".part")
    temporary.write_bytes(content)
    temporary.replace(path)


def save_json(path, data):
    write(path, (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode())


def encoded_url(url):
    parts = urlsplit(url)
    return urlunsplit(parts._replace(path=quote(parts.path, safe="/%:@!$&'()*+,;=-._~"),
                                      query=quote(parts.query, safe="%=&?/:+,;@-._~")))


def page_path(url):
    parts = urlsplit(url)
    return unquote(parts.path).rstrip("/") or "/"


def is_site_page(url):
    parts = urlsplit(url)
    path = page_path(url)
    return parts.hostname == HOST and (path == "/molakhasat" or path.startswith("/molakhasat/"))


def page_file(url):
    return SOURCE / "posts" / (hashlib.sha256(page_path(url).encode()).hexdigest()[:16] + ".html")


def sitemap_posts():
    tree = ElementTree.parse(SOURCE / "blog-posts-sitemap.xml")
    return [entry.text for entry in tree.findall("{*}url/{*}loc")]


def fetch(url, timeout=30):
    for attempt in range(3):
        try:
            with urlopen(Request(encoded_url(url), headers=HEADERS), timeout=timeout) as response:
                return response.read(), response.headers.get_content_type(), response.url
        except HTTPError as error:
            if error.code in (400, 401, 403, 404, 410) or attempt == 2:
                raise
        except OSError:
            if attempt == 2:
                raise
        time.sleep(attempt + 1)


def download_page(url):
    path = page_file(url)
    if not path.exists():
        time.sleep(1.4)
        data, mime, _ = fetch(url)
        if mime != "text/html":
            raise ValueError(f"Unexpected page content type {mime}")
        write(path, data)
    return path


def media_candidates(url):
    parts = urlsplit(url)
    if parts.hostname == "static.wixstatic.com" and parts.path.startswith("/media/"):
        original = parts._replace(path=parts.path.split("/v1/", 1)[0], query="", fragment="")
        yield urlunsplit(original)
    if parts.hostname in {"i.ytimg.com", "img.youtube.com"}:
        basename = parts.path.rsplit("/", 1)[0]
        for rendition in ("maxresdefault.jpg", "hqdefault.jpg", "mqdefault.jpg", "default.jpg"):
            yield urlunsplit(parts._replace(path=f"{basename}/{rendition}", query="", fragment=""))
    yield urlunsplit(parts._replace(fragment=""))


def media_key(url):
    return next(media_candidates(url))


def download_media(key, alternatives):
    extensions = {
        "image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/gif": ".gif",
        "image/avif": ".avif", "image/svg+xml": ".svg", "image/bmp": ".bmp",
        "image/x-icon": ".ico", "image/tiff": ".tif",
        "font/woff2": ".woff2", "font/woff": ".woff",
    }
    stem = hashlib.sha256(key.encode()).hexdigest()[:20]
    for existing in (DIST / "media").glob(stem + ".*"):
        if existing.suffix != ".part" and existing.stat().st_size:
            return f"media/{existing.name}"
    candidates = dict.fromkeys(candidate for url in [key, *alternatives] for candidate in media_candidates(url))
    last_error = None
    for candidate in candidates:
        try:
            content, mime, _ = fetch(candidate, timeout=22)
            if mime not in extensions or not content:
                raise ValueError(f"Unexpected media content type {mime}")
            filename = stem + extensions[mime]
            write(DIST / "media" / filename, content)
            return f"media/{filename}"
        except (OSError, ValueError) as error:
            last_error = error
    raise RuntimeError(last_error)


def run_jobs(items, operation, label, workers=10):
    results, errors = {}, {}
    completed = 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(operation, *args): key for key, args in items.items()}
        for future in as_completed(futures):
            key = futures[future]
            try:
                results[key] = future.result()
            except (OSError, ValueError, RuntimeError) as error:
                errors[key] = str(error)
            completed += 1
            if completed % 25 == 0 or completed == len(items):
                print(f"{label}: {completed}/{len(items)}, {len(errors)} failed", flush=True)
    return results, errors


if __name__ == "__main__":
    import sys

    command = sys.argv[1] if len(sys.argv) > 1 else "posts"
    if command == "posts":
        urls = list(dict.fromkeys(sitemap_posts()))
        download_page_errors = run_jobs({url: (url,) for url in urls}, download_page, "Article pages", workers=1)[1]
        save_json(SOURCE / "page-errors.json", download_page_errors)
        raise SystemExit(bool(download_page_errors))
    if command == "media":
        requested = json.loads((SOURCE / "media-requests.json").read_text())
        results, errors = run_jobs({key: (key, urls) for key, urls in requested.items()},
                                   download_media, "Media files", workers=14)
        save_json(SOURCE / "media-map.json", results)
        save_json(SOURCE / "media-errors.json", errors)
        raise SystemExit(bool(errors))
    raise SystemExit(f"Unknown command: {command}")
