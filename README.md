# ملخصات · Local archive

Open [dist/index.html](dist/index.html) in your browser. The `dist` folder is the complete reading app. Keep its files together if you move it to another computer. Search, articles, Arabic fonts, and local media work directly from the folder without a server or an internet connection.

Search in Arabic or English by title or article text. The search accepts Arabic diacritics, common letter variants, and both Arabic and Western digits. The library also has filters for article series and chronological sorting. In the reader, select an image to open its full-size local copy. Section links are available for articles with identifiable headings.

## Source coverage

The archive includes every article in the Wix blog-post sitemap, the homepage and blog listing, and the five hashtag pages linked from articles. The original homepage and listing are represented by the library and the about page. The cached source HTML and sitemaps are in `archive-source`.

Article links to known Wix destinations open the local copy. External references and YouTube video links remain web links. The twelve directly embedded MP4s are included. A Google profile image and five YouTube thumbnails were unavailable at their source URLs. One Vimeo embed had a downloadable preview and no recoverable video URL in the cached page. T.LY blocked redirect lookups. Shortened links with recoverable destinations were localized, and the remaining T.LY URLs were preserved as written. The [archive report](archive-source/archive-report.json) lists the remaining link and media exceptions.

## Rebuild from the cached source

The app is already built. The Python rebuild requires Beautiful Soup 4.

```sh
python3 -B scripts/build.py
```

The build reads the cached HTML and media maps from `archive-source` and reuses the files in `dist/media` and `dist/video`. The download scripts can re-fetch those assets if needed.
