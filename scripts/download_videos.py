"""Archive native video files embedded in the article HTML."""
import hashlib

from download import DIST, SOURCE, fetch, run_jobs, save_json, write
from inspect_archive import article_body, soup_for


def save_video(url):
    filename = f"video/{hashlib.sha256(url.encode()).hexdigest()[:20]}.mp4"
    path = DIST / filename
    if not path.exists():
        data, mime, _ = fetch(url, timeout=35)
        if mime not in {"video/mp4", "application/octet-stream"} or data[4:8] != b"ftyp":
            raise ValueError(f"Unexpected video content type {mime}")
        write(path, data)
    return filename


if __name__ == "__main__":
    urls = set()
    for path in (SOURCE / "posts").glob("*.html"):
        for tag in article_body(soup_for(path)).select("video[src]"):
            urls.add(tag["src"])
    videos, errors = run_jobs({url: (url,) for url in urls}, save_video, "Embedded video files", workers=4)
    save_json(SOURCE / "video-map.json", videos)
    save_json(SOURCE / "video-errors.json", errors)
