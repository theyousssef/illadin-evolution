"""Check short links for references to the archived Wix site."""
import json
import time
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from download import HEADERS, SOURCE, encoded_url, is_site_page, run_jobs, save_json

SHORT_HOSTS = {"t.ly", "wix.to", "bit.ly", "tinyurl.com", "goo.gl", "cutt.ly", "ow.ly", "rb.gy",
               "www.t.ly", "www.bit.ly", "www.tinyurl.com"}


class ManualRedirects(HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


def resolve(url):
    opener = build_opener(ManualRedirects())
    for _ in range(6):
        if is_site_page(url) or urlsplit(url).hostname not in SHORT_HOSTS:
            return url
        request_url = encoded_url(url)
        if request_url.startswith("http:"):
            request_url = "https:" + request_url[5:]
        for attempt in range(3):
            try:
                request = Request(request_url, headers=HEADERS)
                with opener.open(request, timeout=14):
                    return url
            except HTTPError as error:
                location = error.headers.get("Location")
                if location and 300 <= error.code < 400:
                    url = urljoin(request_url, location)
                    break
                if error.code != 429 or attempt == 2:
                    raise
                time.sleep(3 * (attempt + 1))
    raise ValueError("Too many short-link redirects")


if __name__ == "__main__":
    urls = json.loads((SOURCE / "article-links.json").read_text())
    output = SOURCE / "short-links.json"
    cached = json.loads(output.read_text()) if output.exists() else {}
    pending = {url: (url,) for url in urls if urlsplit(url).hostname in SHORT_HOSTS and url not in cached}
    results, errors = run_jobs(pending, resolve, "Short links", workers=5)
    save_json(output, {**cached, **results})
    save_json(SOURCE / "short-link-errors.json", errors)
