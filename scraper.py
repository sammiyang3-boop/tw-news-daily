import datetime
import html
import urllib.request
import xml.etree.ElementTree as ET

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0"


def fetch_google_trends():
    """抓取 Google Trends 台灣熱門搜尋榜與關聯新聞"""
    url = "https://trends.google.com/trending/rss?geo=TW"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    trends_data = []

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            root = ET.fromstring(resp.read().decode("utf-8"))

        ns = {"ht": "https://trends.google.com/trending/rss"}

        for item in root.findall(".//item"):
            title = item.findtext("title", "")
            traffic = item.findtext("ht:approx_traffic", "", ns)

            news_items = []
            for n_item in item.findall("ht:news_item", ns):
                n_title = n_item.findtext("ht:news_item_title", "", ns)
                n_snippet = n_item.findtext("ht:news_item_snippet", "", ns)
                n_url = n_item.findtext("ht:news_item_url", "", ns)
                n_source = n_item.findtext("ht:news_item_source", "", ns)
                news_items.append(
                    {
                        "title": html.unescape(n_title),
                        "snippet": html.unescape(n_snippet),
                        "url": n_url,
                        "source": n_source,
                    }
                )

            trends_data.append(
                {
                    "title": html.unescape(title),
                    "traffic": traffic,
                    "news": news_items[:2],  # 保留前2篇關聯報導
                }
            )
    except Exception as e:
        print(f"Error fetching Trends: {e}")

    return trends_data


def fetch_google_news():
    """抓取 Google News 台灣即時焦點新聞"""
    url = "https://news.google.com/rss?hl=zh-TW&gl=TW&ceid=TW:zh-Hant"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    news_data = []

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            root = ET.fromstring(resp.read().decode("utf-8"))

        for item in root.findall(".//item")[:15]:
            full_title = item.findtext("title", "")
            link = item.findtext("link", "")
            pub_date = item.findtext("pubDate", "")

            # 分離標題與媒體來源 (格式通常為: 標題 - 媒體名稱)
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


def generate_html(trends, news):
    """產生 RWD 單頁式 HTML 儀表板"""
    # 轉換當前台灣時間 UTC+8
    now_tw = datetime.datetime.now(
        datetime.timezone(datetime.timedelta(hours=8))
    )
    time_str = now_tw.strftime("%Y-%m-%d %H:%M:%S")

    trends_cards = ""
    for idx, t in enumerate(trends, 1):
        news_html = ""
        for n in t["news"]:
            news_html += f"""
            <div class="news-item">
                <a href="{n['url']}" target="_blank" rel="noopener noreferrer">📌 {n['title']}</a>
                <span class="source-tag">{n['source']}</span>
            </div>
            """

        trends_cards += f"""
        <div class="card">
            <div class="card-header">
                <span class="rank-badge">#{idx}</span>
                <span class="trend-title">{t['title']}</span>
                <span class="traffic-pill">🔥 {t['traffic']} 搜尋</span>
            </div>
            <div class="card-body">
                {news_html if news_html else '<p class="text-muted">暫無關聯新聞摘要</p>'}
            </div>
        </div>
        """

    news_cards = ""
    for n in news:
        news_cards += f"""
        <div class="news-list-item">
            <a href="{n['link']}" target="_blank" rel="noopener noreferrer" class="headline-link">{n['title']}</a>
            <div class="meta-info">
                <span class="media-tag">{n['source']}</span>
                <span class="time-tag">{n['pubDate']}</span>
            </div>
        </div>
        """

    html_content = f"""<!DOCTYPE html>
<html lang="zh-TW">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>即時熱門新聞與趨勢儀表板</title>
    <style>
        :root {{
            --bg-color: #f8fafc;
            --card-bg: #ffffff;
            --text-main: #0f172a;
            --text-muted: #64748b;
            --primary: #2563eb;
            --accent: #ef4444;
            --border: #e2e8f0;
        }}
        @media (prefers-color-scheme: dark) {{
            :root {{
                --bg-color: #0b0f19;
                --card-bg: #1e293b;
                --text-main: #f1f5f9;
                --text-muted: #94a3b8;
                --primary: #3b82f6;
                --accent: #f87171;
                --border: #334155;
            }}
        }}
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            background-color: var(--bg-color);
            color: var(--text-main);
            padding: 1.5rem;
            line-height: 1.6;
        }}
        .container {{ max-width: 1100px; margin: 0 auto; }}
        header {{
            margin-bottom: 2rem;
            padding-bottom: 1rem;
            border-bottom: 1px solid var(--border);
            display: flex;
            justify-content: space-between;
            align-items: flex-end;
            flex-wrap: wrap;
            gap: 1rem;
        }}
        h1 {{ font-size: 1.8rem; font-weight: 800; }}
        .updated-at {{ color: var(--text-muted); font-size: 0.9rem; }}
        .grid {{
            display: grid;
            grid-template-columns: 1.2fr 1fr;
            gap: 2rem;
        }}
        @media (max-width: 850px) {{
            .grid {{ grid-template-columns: 1fr; }}
        }}
        .section-title {{
            font-size: 1.25rem;
            font-weight: 700;
            margin-bottom: 1rem;
            display: flex;
            align-items: center;
            gap: 0.5rem;
        }}
        .card {{
            background: var(--card-bg);
            border: 1px solid var(--border);
            border-radius: 12px;
            padding: 1rem;
            margin-bottom: 1rem;
            box-shadow: 0 2px 4px rgba(0,0,0,0.02);
        }}
        .card-header {{
            display: flex;
            align-items: center;
            gap: 0.75rem;
            margin-bottom: 0.5rem;
            flex-wrap: wrap;
        }}
        .rank-badge {{
            background: var(--primary);
            color: #fff;
            font-size: 0.75rem;
            font-weight: bold;
            padding: 2px 8px;
            border-radius: 20px;
        }}
        .trend-title {{ font-size: 1.1rem; font-weight: 700; }}
        .traffic-pill {{
            margin-left: auto;
            color: var(--accent);
            font-size: 0.8rem;
            font-weight: 600;
        }}
        .news-item {{
            margin-top: 0.5rem;
            font-size: 0.9rem;
            display: flex;
            justify-content: space-between;
            align-items: flex-start;
            gap: 0.5rem;
        }}
        .news-item a, .headline-link {{
            color: var(--text-main);
            text-decoration: none;
        }}
        .news-item a:hover, .headline-link:hover {{
            color: var(--primary);
            text-decoration: underline;
        }}
        .source-tag, .media-tag {{
            background: var(--border);
            color: var(--text-muted);
            font-size: 0.75rem;
            padding: 2px 6px;
            border-radius: 4px;
            white-space: nowrap;
        }}
        .news-list-item {{
            background: var(--card-bg);
            border: 1px solid var(--border);
            border-radius: 10px;
            padding: 0.85rem 1rem;
            margin-bottom: 0.75rem;
        }}
        .meta-info {{
            margin-top: 0.4rem;
            display: flex;
            gap: 0.75rem;
            align-items: center;
            font-size: 0.8rem;
            color: var(--text-muted);
        }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <div>
                <h1>🇹🇼 台灣即時熱門新聞與議題儀表板</h1>
                <p style="color: var(--text-muted); font-size: 0.95rem;">自動整合 Google 搜尋趨勢與台灣重大要聞</p>
            </div>
            <div class="updated-at">最後更新時間：<strong>{time_str}</strong> (UTC+8)</div>
        </header>

        <div class="grid">
            <section>
                <div class="section-title">🔥 台灣熱門搜尋話題榜</div>
                {trends_cards}
            </section>
            <section>
                <div class="section-title">📰 即時重大焦點新聞</div>
                {news_cards}
            </section>
        </div>
    </div>
</body>
</html>
"""
    with open("index.html", "w", encoding="utf-8") as f:
        f.write(html_content)
    print(f"[{time_str}] Successfully generated index.html")


if __name__ == "__main__":
    trends = fetch_google_trends()
    news = fetch_google_news()
    generate_html(trends, news)
