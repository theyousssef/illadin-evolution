"""Keep source copies of hashtag pages linked from the blog."""
import json

from download import SITE, SOURCE, fetch, run_jobs, write


def download_tag(tag):
    destination = SOURCE / "hashtags" / f"{tag}.html"
    if not destination.exists():
        url = SITE + "/blog/hashtags/" + tag
        data, mime, _ = fetch(url)
        if mime != "text/html":
            raise ValueError(f"Unexpected hashtag page content type {mime}")
        write(destination, data)
    return destination


if __name__ == "__main__":
    links = json.loads((SOURCE / "discovered-links.json").read_text())
    tags = [path.rsplit("/", 1)[-1] for path in links if path.startswith("/molakhasat/blog/hashtags/")]
    run_jobs({tag: (tag,) for tag in tags}, download_tag, "Hashtag pages", workers=2)
