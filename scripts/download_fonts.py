"""Keep the archive typography available offline."""
import re
from pathlib import Path

from download import DIST, fetch, write

FONT_CSS = (
    "https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Arabic:wght@400;500;600;700"
    "&family=Noto+Naskh+Arabic:wght@400..700&display=swap"
)
CHROME = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/125.0.0.0 Safari/537.36"


def local_font(match):
    url = match.group(1)
    filename = Path(url).name
    path = DIST / "assets" / "fonts" / filename
    if not path.exists():
        data, mime, _ = fetch(url)
        if not data.startswith(b"wOF2"):
            raise ValueError(f"Unexpected font content type {mime}")
        write(path, data)
    return f"url(fonts/{filename})"


if __name__ == "__main__":
    import sys

    from download import HEADERS

    HEADERS["User-Agent"] = CHROME
    raw = Path(sys.argv[1]).read_text() if len(sys.argv) > 1 else fetch(FONT_CSS)[0].decode()
    subsets = {"arabic", "latin", "latin-ext"}
    faces = re.findall(r"/\* ([\w-]+) \*/\s*(@font-face\s*\{[^}]+\})", raw)
    css = "\n\n".join(face for subset, face in faces if subset in subsets)
    write(DIST / "assets" / "fonts.css", (re.sub(r"url\((https://[^)]+)\)", local_font, css) + "\n").encode())
    for family in ("ibmplexsansarabic", "notonaskharabic"):
        license_url = f"https://raw.githubusercontent.com/google/fonts/main/ofl/{family}/OFL.txt"
        data, _, _ = fetch(license_url)
        write(DIST / "assets" / "fonts" / f"{family}-OFL.txt", data)
