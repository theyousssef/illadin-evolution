"""HTML templates for the Arabic library and reader."""
from html import escape
from urllib.parse import urlencode

from download import SITE

ARABIC_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
MONTHS = "يناير فبراير مارس أبريل مايو يونيو يوليو أغسطس سبتمبر أكتوبر نوفمبر ديسمبر".split()


def arabic_number(value):
    return str(value).translate(ARABIC_DIGITS)


def date_label(value):
    if len(value) < 10:
        return ""
    year, month, day = (int(part) for part in value[:10].split("-"))
    return f"{arabic_number(day)} {MONTHS[month - 1]} {arabic_number(year)}"


def layout(title, body, *, prefix="", active="library", scripts=()):
    library_current = ' aria-current="page"' if active == "library" else ""
    about_current = ' aria-current="page"' if active == "about" else ""
    js = "".join(f'<script src="{prefix}assets/{name}.js" defer></script>' for name in scripts)
    return f'''<!doctype html>
<html lang="ar" dir="rtl">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape(title)}</title>
  <link rel="icon" href="{prefix}assets/favicon.png">
  <link rel="stylesheet" href="{prefix}assets/fonts.css">
  <link rel="stylesheet" href="{prefix}assets/style.css">
  {js}
</head>
<body>
  <a class="skip" href="#main">انتقل إلى المحتوى</a>
  <header class="site-header">
    <div class="header-inner wrap">
      <a class="identity" href="{prefix}index.html">
        <span class="identity-icon" aria-hidden="true"><span class="book"></span></span>
        ملخصات
      </a>
      <nav class="site-nav" aria-label="التنقل الرئيسي">
        <a href="{prefix}index.html#library"{library_current}>المقالات</a>
        <a href="{prefix}about.html"{about_current}>عن المدونة</a>
      </nav>
    </div>
  </header>
  {body}
  <footer class="site-footer">
    <div class="footer-inner wrap">
      <span>ملخصات · أرشيف للقراءة دون اتصال</span>
      <a href="{SITE}" target="_blank" rel="noopener noreferrer">المدونة الأصلية على Wix</a>
    </div>
  </footer>
</body>
</html>
'''


def meta_row(post):
    date = (f'<time datetime="{escape(post["date"])}">{escape(post["dateLabel"])}</time>'
            if post["date"] else "")
    minutes = (f'<span><i class="clock" aria-hidden="true"></i>{arabic_number(post["minutes"])} دقيقة قراءة</span>'
               if post["minutes"] else "")
    return date + minutes


def card(post, lazy=True):
    picture = (f'<div class="card-picture"><img src="{escape(post["cover"])}" alt="" '
               f'loading="{"lazy" if lazy else "eager"}" decoding="async"></div>') if post["cover"] else ""
    return f'''<article class="card">
      {picture}
      <div class="card-content">
        <p class="card-series">{escape(post["series"] or "مقال")}</p>
        <h3 class="card-title"><a href="articles/{post["id"]}.html">{escape(post["title"])}</a></h3>
        <p class="card-excerpt" dir="auto">{escape(post["excerpt"])}</p>
        <div class="card-meta">{meta_row(post)}</div>
      </div>
    </article>'''


def library(posts, series, photos, subtitle):
    chips = ['<button type="button" class="chip" data-series="" aria-pressed="true">الكل</button>']
    chips.extend(f'<button type="button" class="chip" data-series="{escape(key)}" aria-pressed="false">{escape(key)}</button>'
                 for key in series)
    hero_image = f'<img src="{escape(photos[0][0])}" alt="" fetchpriority="high">' if photos else ""
    cards = "\n".join(card(post, index >= 3) for index, post in enumerate(posts[:12]))
    main = f'''<main id="main" class="wrap">
    <section class="hero" aria-labelledby="site-title">
      <div class="hero-visual" aria-hidden="true">{hero_image}</div>
      <div class="hero-copy">
        <p class="archive-label">الأرشيف المحلي</p>
        <h1 id="site-title">ملخصات</h1>
        <p>{escape(subtitle)}</p>
        <span class="hero-count">{arabic_number(len(posts))} مقالاً في الأرشيف</span>
      </div>
    </section>
    <section id="library" class="library" aria-labelledby="library-title">
      <form class="finder" id="finder" action="index.html#library" role="search">
        <div class="search-field">
          <i class="search-icon" aria-hidden="true"></i>
          <input type="search" name="q" id="query" dir="auto" placeholder="ابحث في العناوين والنصوص…" aria-label="ابحث في عناوين المقالات ونصوصها">
          <button type="button" class="clear-button" id="clear-query" hidden>مسح</button>
          <button type="submit" class="search-button">بحث</button>
        </div>
        <label class="sort"><span>ترتيب</span><select id="sort">
          <option value="default">تلقائي</option>
          <option value="new">الأحدث</option>
          <option value="old">الأقدم</option>
        </select></label>
      </form>
      <div class="series" id="series" role="group" aria-label="تصفية حسب سلسلة المقالات">
        {" ".join(chips)}
      </div>
      <div class="library-heading">
        <h2 id="library-title" tabindex="-1">أحدث المقالات</h2>
        <p class="result-count" id="result-count" aria-live="polite">{arabic_number(len(posts))} مقالاً</p>
      </div>
      <div class="post-grid" id="posts">{cards}</div>
      <p id="empty" class="empty" hidden>لا توجد مقالات مطابقة. جرّب عبارة بحث أخرى أو أزل التصفية.</p>
      <nav class="pagination" id="pagination" aria-label="صفحات المقالات" hidden>
        <button type="button" class="plain-button" id="previous-page">السابق</button>
        <span id="page-label"></span>
        <button type="button" class="plain-button" id="next-page">التالي</button>
      </nav>
      <noscript><p>يتطلب البحث وتصفّح النتائج تفعيل JavaScript. <a href="all.html">عرض جميع المقالات</a></p></noscript>
    </section>
  </main>'''
    return layout("ملخصات | أرشيف المقالات", main, scripts=("catalog", "library"))


def all_posts(posts):
    cards = "\n".join(card(post, index >= 3) for index, post in enumerate(posts))
    return layout("جميع المقالات | ملخصات", f'''<main id="main" class="wrap library">
      <div class="library-heading"><h1>جميع المقالات</h1></div>
      <div class="post-grid">{cards}</div>
    </main>''')


def about_page(photos, subtitle, description):
    gallery = "".join(f'<img src="{escape(path)}" alt="{escape(alt)}" loading="lazy">' for path, alt in photos)
    return layout("عن المدونة | ملخصات", f'''<main id="main" class="about wrap">
      <h1>عن مدونة ملخصات</h1>
      <p>{escape(subtitle)}</p>
      <p>{escape(description)}</p>
      <div class="about-gallery">{gallery}</div>
      <section id="contact">
        <h2>التواصل</h2>
        <p><a href="mailto:illadin.stormrage@gmail.com" dir="ltr">illadin.stormrage@gmail.com</a></p>
      </section>
    </main>''', active="about")


def article_page(post, content, outline):
    series = post["series"]
    series_url = f'../index.html?{urlencode({"series": series})}#library'
    chip = f'<a class="chip" href="{series_url}">{escape(series)}</a>' if series else ""
    items = "".join(f'<li><a href="#{escape(identity)}" dir="auto">{escape(title)}</a></li>'
                    for identity, title in outline)
    sidebar = (f'<aside class="reading-tools"><nav aria-label="محتويات المقال">'
               f'<h2>في هذا المقال</h2><ol>{items}</ol></nav></aside>') if items else ""
    layout_style = "" if items else " no-outline"
    main = f'''<main id="main" class="reader wrap">
    <nav class="reader-nav" aria-label="مسار الصفحة">
      <a href="../index.html#library">جميع المقالات</a>
      {f'<span aria-hidden="true">/</span><a href="{series_url}">{escape(series)}</a>' if series else ""}
    </nav>
    <article>
      <header class="reader-head">
        {chip}
        <h1 dir="rtl">{escape(post["title"])}</h1>
        <p class="reader-meta"><bdi>{escape(post["author"])}</bdi>{meta_row(post)}</p>
      </header>
      <div class="reader-layout{layout_style}">
        <div class="article-body">{content}</div>
        {sidebar}
      </div>
    </article>
    <div class="reader-end">
      <a class="plain-button" href="../index.html#library">جميع المقالات</a>
      <a class="plain-button" href="#main">أعلى المقال</a>
    </div>
  </main>'''
    return layout(f'{post["title"]} | ملخصات', main, prefix="../", active="")


def tag_page(tag, posts):
    cards = "\n".join(card(post) for post in posts)
    return layout(f"#{tag} | ملخصات", f'''<main id="main" class="wrap library">
      <div class="library-heading"><h1>المقالات الموسومة بـ <bdi>#{escape(tag)}</bdi></h1></div>
      <div class="post-grid">{cards}</div>
      <p><a href="index.html#library">جميع المقالات</a></p>
    </main>''')
