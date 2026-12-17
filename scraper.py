import datetime
import html
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"


def fetch_google_trends():
    """抓取 Google Trends 台灣即時熱門搜尋關鍵字"""
    url = "https://trends.google.com/trending/rss?geo=TW"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    trends_data = []

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            root = ET.fromstring(resp.read().decode("utf-8"))

        ns = {"ht": "https://trends.google.com/trending/rss"}

        for item in root.findall(".//item")[:10]:
            title = item.findtext("title", "")
            traffic = item.findtext("ht:approx_traffic", "", ns)

            news_items = []
            for n_item in item.findall("ht:news_item", ns):
                n_title = n_item.findtext("ht:news_item_title", "", ns)
                n_url = n_item.findtext("ht:news_item_url", "", ns)
                n_source = n_item.findtext("ht:news_item_source", "", ns)
                news_items.append(
                    {
                        "title": html.unescape(n_title),
                        "url": n_url,
                        "source": n_source,
                    }
                )

            trends_data.append(
                {
                    "title": html.unescape(title),
                    "traffic": traffic,
                    "news": news_items[:1],
                }
            )
    except Exception as e:
        print(f"Error fetching Google Trends: {e}")

    return trends_data


def fetch_google_news():
    """抓取 Google News 台灣重大焦點頭條"""
    url = "https://news.google.com/rss?hl=zh-TW&gl=TW&ceid=TW:zh-Hant"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    news_data = []

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            root = ET.fromstring(resp.read().decode("utf-8"))

        for item in root.findall(".//item")[:10]:
            full_title = item.findtext("title", "")
            link = item.findtext("link", "")
            pub_date = item.findtext("pubDate", "")

            source = "焦點要聞"
            title = full_title
            if " - " in full_title:
                parts = full_title.rsplit(" - ", 1)
                title = parts[0]
                source = parts[1]

            news_data.append(
                {
                    "title": html.unescape(title),
                    "link": link,
                    "source": source,
                    "pubDate": pub_date[:16] if pub_date else "",
                }
            )
    except Exception as e:
        print(f"Error fetching Google News: {e}")

    return news_data


def fetch_threads_hot_topics():
    """透過關鍵字雷達抓取台灣 Threads（脆）熱門輿論與爆紅話題（防封鎖、高精準度）"""
    # 搜尋各大媒體針對 Threads / 脆 網友爆紅、熱議、傻眼事件的即時報導
    query = '(Threads OR "脆") (網友熱議 OR 爆紅 OR 瘋傳 OR 傻眼 OR 砲轟 OR 討論)'
    url = f"https://news.google.com/rss/search?q={urllib.parse.quote(query)}&hl=zh-TW&gl=TW&ceid=TW:zh-Hant"

    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    threads_posts = []

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            root = ET.fromstring(resp.read().decode("utf-8"))

        for item in root.findall(".//item")[:15]:
            full_title = item.findtext("title", "")
            link = item.findtext("link", "")
            pub_date = item.findtext("pubDate", "")

            # 清理標題，讓視覺更好看
            clean_title = full_title
            source = "脆友熱議"
            if " - " in full_title:
                parts = full_title.rsplit(" - ", 1)
                clean_title = parts[0]
                source = parts[1]

            # 縮短太長的標題
            if len(clean_title) > 60:
                clean_title = clean_title[:57] + "..."

            threads_posts.append(
                {
                    "title": html.unescape(clean_title),
                    "url": link,
                    "source": source,
                    "date": pub_date[:16] if pub_date else "",
                }
            )
    except Exception as e:
        print(f"Error fetching Threads: {e}")

    return threads_posts


def generate_html(trends, news, threads):
    """產生整合 Threads 與時事焦點的雙欄儀表板"""
    now_tw = datetime.datetime.now(
        datetime.timezone(datetime.timedelta(hours=8))
    )
    time_str = now_tw.strftime("%Y-%m-%d %H:%M:%S")

    # 1. 搜尋趨勢卡片
    trends_html = ""
    for idx, t in enumerate(trends, 1):
        rel_news = ""
        if t["news"]:
            n = t["news"][0]
            rel_news = f"""
            <div class="sub-news">
                <a href="{n['url']}" target="_blank" rel="noopener noreferrer">📌 {n['title']}</a>
                <span class="badge badge-gray">{n['source']}</span>
            </div>
            """
        trends_html += f"""
        <div class="card">
            <div class="card-header">
                <span class="rank-num">#{idx}</span>
                <span class="card-title">{t['title']}</span>
                <span class="traffic-tag">🔥 {t['traffic']}</span>
            </div>
            {rel_news}
        </div>
        """

    # 2. 焦點頭條
    news_html = ""
    for n in news:
        news_html += f"""
        <div class="list-item">
            <a href="{n['link']}" target="_blank" rel="noopener noreferrer" class="main-link">{n['title']}</a>
            <div class="meta-row">
                <span class="badge badge-blue">{n['source']}</span>
                <span class="meta-text">{n['pubDate']}</span>
            </div>
        </div>
        """

    # 3. Threads 脆友熱議榜
    threads_html = ""
    for idx, th in enumerate(threads, 1):
        threads_html += f"""
        <div class="list-item thread-card">
            <div class="thread-header">
                <span class="thread-icon">🧵</span>
                <a href="{th['url']}" target="_blank" rel="noopener noreferrer" class="main-link">{th['title']}</a>
            </div>
            <div class="meta-row">
                <span class="badge badge-threads">Threads 脆熱門</span>
                <span class="badge badge-gray">{th['source']}</span>
                <span class="meta-text">{th['date']}</span>
            </div>
        </div>
        """

    html_page = f"""<!DOCTYPE html>
<html lang="zh-TW">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>台灣即時焦點 ＆ Threads 社群熱門儀表板</title>
    <style>
        :root {{
            --bg: #f8fafc;
            --surface: #ffffff;
            --text: #0f172a;
            --text-sub: #64748b;
            --border: #e2e8f0;
            --primary: #2563eb;
            --accent: #ef4444;
            --threads: #000000;
            --threads-badge: #111827;
        }}
        @media (prefers-color-scheme: dark) {{
            :root {{
                --bg: #0b0f19;
                --surface: #172033;
                --text: #f8fafc;
                --text-sub: #94a3b8;
                --border: #23304a;
                --primary: #3b82f6;
                --accent: #f87171;
                --threads: #ffffff;
                --threads-badge: #374151;
            }}
        }}
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
            background: var(--bg);
            color: var(--text);
            padding: 1.5rem;
            line-height: 1.6;
        }}
        .container {{ max-width: 1200px; margin: 0 auto; }}
        header {{
            display: flex;
            justify-content: space-between;
            align-items: flex-end;
            padding-bottom: 1.25rem;
            margin-bottom: 1.5rem;
            border-bottom: 1px solid var(--border);
            flex-wrap: wrap;
            gap: 1rem;
        }}
        h1 {{ font-size: 1.6rem; font-weight: 800; }}
        .updated-tag {{ font-size: 0.85rem; color: var(--text-sub); }}
        .main-grid {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 2rem;
        }}
        @media (max-width: 880px) {{
            .main-grid {{ grid-template-columns: 1fr; }}
        }}
        .column {{ display: flex; flex-direction: column; gap: 1.75rem; }}
        .section-header {{
            font-size: 1.2rem;
            font-weight: 700;
            margin-bottom: 0.9rem;
            display: flex;
            align-items: center;
            gap: 0.5rem;
        }}
        .card {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 12px;
            padding: 0.95rem;
            margin-bottom: 0.75rem;
        }}
        .card-header {{
            display: flex;
            align-items: center;
            gap: 0.6rem;
        }}
        .rank-num {{
            background: var(--primary);
            color: #fff;
            font-size: 0.75rem;
            font-weight: bold;
            padding: 2px 8px;
            border-radius: 12px;
        }}
        .card-title {{ font-weight: 700; font-size: 1.05rem; }}
        .traffic-tag {{
            margin-left: auto;
            color: var(--accent);
            font-size: 0.8rem;
            font-weight: 600;
        }}
        .sub-news {{
            margin-top: 0.5rem;
            padding-top: 0.5rem;
            border-top: 1px dashed var(--border);
            font-size: 0.85rem;
            display: flex;
            justify-content: space-between;
            gap: 0.5rem;
        }}
        .list-item {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 10px;
            padding: 0.9rem;
            margin-bottom: 0.75rem;
            transition: transform 0.1s ease;
        }}
        .list-item:hover {{
            border-color: var(--primary);
        }}
        .main-link {{
            color: var(--text);
            text-decoration: none;
            font-size: 0.95rem;
            font-weight: 500;
            display: block;
        }}
        .main-link:hover, .sub-news a:hover {{
            color: var(--primary);
            text-decoration: underline;
        }}
        .sub-news a {{
            color: var(--text-sub);
            text-decoration: none;
        }}
        .meta-row {{
            margin-top: 0.45rem;
            display: flex;
            align-items: center;
            gap: 0.6rem;
            font-size: 0.8rem;
        }}
        .thread-card {{
            border-left: 3px solid var(--threads);
        }}
        .thread-header {{
            display: flex;
            align-items: flex-start;
            gap: 0.5rem;
        }}
        .thread-icon {{ font-size: 1.1rem; }}
        .badge {{
            font-size: 0.7rem;
            padding: 2px 7px;
            border-radius: 4px;
            font-weight: 600;
            white-space: nowrap;
        }}
        .badge-blue {{ background: rgba(37, 99, 235, 0.12); color: var(--primary); }}
        .badge-threads {{ background: var(--threads-badge); color: #fff; }}
        .badge-gray {{ background: var(--border); color: var(--text-sub); }}
        .meta-text {{ color: var(--text-sub); font-size: 0.75rem; }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <div>
                <h1>🇹🇼 台灣焦點要聞 ＆ Threads 爆款話題儀表板</h1>
                <p class="updated-tag">零外部套件依賴・自動彙整搜尋暴增詞、頭條焦點與脆友即時討論</p>
            </div>
            <div class="updated-tag">🕒 自動同步時間：<strong>{time_str}</strong> (UTC+8)</div>
        </header>

        <div class="main-grid">
            <!-- 左欄：官方搜尋趨勢與權威頭條 -->
            <div class="column">
                <section>
                    <div class="section-header">🔥 今日搜尋暴增關鍵字 (Google Trends)</div>
                    {trends_html}
                </section>

                <section>
                    <div class="section-header">📰 重大焦點頭條 (Google News)</div>
                    {news_html}
                </section>
            </div>

            <!-- 右欄：台灣最前線社群 Threads 熱搜討論 -->
            <div class="column">
                <section>
                    <div class="section-header">🧵 Threads 台灣熱門話題討論串</div>
                    {threads_html}
                </section>
            </div>
        </div>
    </div>
</body>
</html>
"""
    with open("index.html", "w", encoding="utf-8") as f:
        f.write(html_page)
    print(
        f"[{time_str}] Successfully compiled Threads & News dashboard to index.html"
    )


if __name__ == "__main__":
    t_data = fetch_google_trends()
    n_data = fetch_google_news()
    th_data = fetch_threads_hot_topics()
    generate_html(t_data, n_data, th_data)
