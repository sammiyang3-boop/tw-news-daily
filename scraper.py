import datetime
import html
import json
import re
import urllib.request
import xml.etree.ElementTree as ET

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"


def fetch_google_trends():
    """抓取 Google Trends 台灣熱門搜尋榜與關聯新聞"""
    url = "https://trends.google.com/trending/rss?geo=TW"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    trends_data = []

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            root = ET.fromstring(resp.read().decode("utf-8"))

        ns = {"ht": "https://trends.google.com/trending/rss"}

        for item in root.findall(".//item")[:8]:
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
                    "news": news_items[:1],  # 保留最關鍵的 1 篇報導縮短版面
                }
            )
    except Exception as e:
        print(f"Error fetching Google Trends: {e}")

    return trends_data


def fetch_google_news():
    """抓取 Google News 台灣焦點頭條新聞"""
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


def fetch_ptt_hot():
    """抓取 PTT Gossiping（八卦板）即時熱門討論"""
    url = "https://www.ptt.cc/bbs/Gossiping/index.html"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Cookie": "over18=1",  # 略過年齡確認
        },
    )
    ptt_topics = []

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            html_content = resp.read().decode("utf-8", errors="ignore")

        # 解析文章區塊：提取推文數、連結、標題
        pattern = r'<div class="r-ent">.*?<div class="nrec">(.*?)</div>.*?<div class="title">\s*<a href="([^"]+)">(.*?)</a>'
        matches = re.findall(pattern, html_content, re.DOTALL)

        for nrec, link, title in matches:
            clean_title = html.unescape(title.strip())
            # 濾掉置底板規與公告
            if clean_title.startswith("[公告]") or "板規" in clean_title:
                continue

            push_count = re.sub(r"<.*?>", "", nrec).strip() or "0"
            ptt_topics.append(
                {
                    "title": clean_title,
                    "url": f"https://www.ptt.cc{link}",
                    "push": push_count,
                }
            )
            if len(ptt_topics) >= 10:
                break
    except Exception as e:
        print(f"Error fetching PTT: {e}")

    return ptt_topics


def fetch_dcard_popular():
    """抓取 Dcard 當日全站熱門排行榜"""
    url = "https://www.dcard.tw/service/api/v2/popular?limit=10"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    dcard_topics = []

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            posts = json.loads(resp.read().decode("utf-8"))

        for post in posts:
            dcard_topics.append(
                {
                    "title": html.unescape(post.get("title", "")),
                    "forum": post.get("forumName", "熱門"),
                    "likes": post.get("likeCount", 0),
                    "url": f"https://www.dcard.tw/f/{post.get('forumAlias')}/p/{post.get('id')}",
                }
            )
    except Exception as e:
        print(f"Error fetching Dcard: {e}")

    return dcard_topics


def generate_html(trends, news, ptt, dcard):
    """產出雙欄響應式現代暗黑/亮色介面"""
    now_tw = datetime.datetime.now(
        datetime.timezone(datetime.timedelta(hours=8))
    )
    time_str = now_tw.strftime("%Y-%m-%d %H:%M:%S")

    # 1. 趨勢卡片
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
        <div class="card card-compact">
            <div class="card-header">
                <span class="rank-num">#{idx}</span>
                <span class="card-title">{t['title']}</span>
                <span class="traffic-tag">🔥 {t['traffic']}</span>
            </div>
            {rel_news}
        </div>
        """

    # 2. 新聞列表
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

    # 3. PTT 列表
    ptt_html = ""
    for p in ptt:
        push_badge = (
            "badge-accent"
            if p["push"] in ["爆", "HOT"] or p["push"].isdigit()
            else "badge-gray"
        )
        ptt_html += f"""
        <div class="list-item">
            <div class="social-row">
                <span class="badge {push_badge}">推 {p['push']}</span>
                <a href="{p['url']}" target="_blank" rel="noopener noreferrer" class="main-link">{p['title']}</a>
            </div>
        </div>
        """

    # 4. Dcard 列表
    dcard_html = ""
    for d in dcard:
        dcard_html += f"""
        <div class="list-item">
            <a href="{d['url']}" target="_blank" rel="noopener noreferrer" class="main-link">{d['title']}</a>
            <div class="meta-row">
                <span class="badge badge-indigo">{d['forum']}</span>
                <span class="meta-text">❤️ {d['likes']} 個愛心</span>
            </div>
        </div>
        """

    html_page = f"""<!DOCTYPE html>
<html lang="zh-TW">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>台灣即時時事與社群熱門儀表板</title>
    <style>
        :root {{
            --bg: #f8fafc;
            --surface: #ffffff;
            --text: #0f172a;
            --text-sub: #64748b;
            --border: #e2e8f0;
            --primary: #2563eb;
            --accent: #e11d48;
            --indigo: #4f46e5;
        }}
        @media (prefers-color-scheme: dark) {{
            :root {{
                --bg: #090d16;
                --surface: #131c2e;
                --text: #f8fafc;
                --text-sub: #94a3b8;
                --border: #1e293b;
                --primary: #3b82f6;
                --accent: #fb7185;
                --indigo: #818cf8;
            }}
        }}
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
            background: var(--bg);
            color: var(--text);
            padding: 1.5rem;
            line-height: 1.5;
        }}
        .container {{ max-width: 1280px; margin: 0 auto; }}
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
            gap: 1.75rem;
        }}
        @media (max-width: 900px) {{
            .main-grid {{ grid-template-columns: 1fr; }}
        }}
        .column {{ display: flex; flex-direction: column; gap: 1.75rem; }}
        .section-header {{
            font-size: 1.15rem;
            font-weight: 700;
            margin-bottom: 0.85rem;
            display: flex;
            align-items: center;
            gap: 0.4rem;
        }}
        .card {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 10px;
            padding: 0.9rem;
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
            padding: 1px 7px;
            border-radius: 12px;
        }}
        .card-title {{ font-weight: 700; font-size: 1rem; }}
        .traffic-tag {{
            margin-left: auto;
            color: var(--accent);
            font-size: 0.8rem;
            font-weight: 600;
        }}
        .sub-news {{
            margin-top: 0.45rem;
            padding-top: 0.45rem;
            border-top: 1px dashed var(--border);
            font-size: 0.85rem;
            display: flex;
            justify-content: space-between;
            gap: 0.5rem;
        }}
        .list-item {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 8px;
            padding: 0.8rem;
            margin-bottom: 0.65rem;
        }}
        .main-link {{
            color: var(--text);
            text-decoration: none;
            font-size: 0.95rem;
            font-weight: 500;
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
            margin-top: 0.4rem;
            display: flex;
            align-items: center;
            gap: 0.5rem;
            font-size: 0.8rem;
        }}
        .social-row {{
            display: flex;
            align-items: center;
            gap: 0.6rem;
        }}
        .badge {{
            font-size: 0.7rem;
            padding: 2px 6px;
            border-radius: 4px;
            font-weight: 600;
            white-space: nowrap;
        }}
        .badge-blue {{ background: rgba(37, 99, 235, 0.15); color: var(--primary); }}
        .badge-accent {{ background: rgba(225, 29, 72, 0.15); color: var(--accent); }}
        .badge-indigo {{ background: rgba(79, 70, 229, 0.15); color: var(--indigo); }}
        .badge-gray {{ background: var(--border); color: var(--text-sub); }}
        .meta-text {{ color: var(--text-sub); font-size: 0.75rem; }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <div>
                <h1>🇹🇼 台灣即時熱門話題 ＆ 社群輿論儀表板</h1>
                <p class="updated-tag">整合 Google 趨勢、焦點頭條、PTT 鄉民熱議與 Dcard 話題榜</p>
            </div>
            <div class="updated-tag">🕒 最後自動同步：<strong>{time_str}</strong> (UTC+8)</div>
        </header>

        <div class="main-grid">
            <!-- 左欄：官方搜尋趨勢與權威新聞 -->
            <div class="column">
                <section>
                    <div class="section-header">🔥 搜尋暴增關鍵字 (Google Trends)</div>
                    {trends_html}
                </section>

                <section>
                    <div class="section-header">📰 重大焦點頭條 (Google News)</div>
                    {news_html}
                </section>
            </div>

            <!-- 右欄：社群焦點與網友輿論風向 -->
            <div class="column">
                <section>
                    <div class="section-header">💬 PTT 八卦板熱門爆文 (Gossiping)</div>
                    {ptt_html}
                </section>

                <section>
                    <div class="section-header">🎓 Dcard 今日全站熱門 (Dcard Popular)</div>
                    {dcard_html}
                </section>
            </div>
        </div>
    </div>
</body>
</html>
"""
    with open("index.html", "w", encoding="utf-8") as f:
        f.write(html_page)
    print(f"[{time_str}] Successfully compiled dual-column dashboard to index.html")


if __name__ == "__main__":
    t_data = fetch_google_trends()
    n_data = fetch_google_news()
    p_data = fetch_ptt_hot()
    d_data = fetch_dcard_popular()
    generate_html(t_data, n_data, p_data, d_data)
