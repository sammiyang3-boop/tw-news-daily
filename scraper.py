import datetime
import html
import json
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

# 核心魔法：使用 Googlebot UA 讓 Threads 主動回傳 SSR 內嵌完整 JSON
GOOGLEBOT_UA = "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"
BROWSER_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"


def fetch_google_trends():
    """抓取 Google Trends 台灣即時熱搜關鍵字"""
    url = "https://trends.google.com/trending/rss?geo=TW"
    req = urllib.request.Request(url, headers={"User-Agent": BROWSER_UA})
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
        print(f"[Trends] 抓取錯誤: {e}")

    print(f"[Trends] 成功取得 {len(trends_data)} 筆熱搜關鍵字")
    return trends_data


def fetch_google_news():
    """抓取 Google News 台灣重大要聞焦點"""
    url = "https://news.google.com/rss?hl=zh-TW&gl=TW&ceid=TW:zh-Hant"
    req = urllib.request.Request(url, headers={"User-Agent": BROWSER_UA})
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
        print(f"[News] 抓取錯誤: {e}")

    print(f"[News] 成功取得 {len(news_data)} 筆頭條焦點")
    return news_data


def _extract_threads_from_html(html_text):
    """解析 Threads SSR 頁面中隱藏的 JSON 結構（萃取自 threads-ai-radar 演算法）"""
    posts = []
    # 搜尋所有 <script type="application/json" data-sjs> 腳本塊
    pattern = (
        r'<script[^>]*type="application/json"[^>]*data-sjs[^>]*>(.*?)</script>'
    )
    matches = re.findall(pattern, html_text, re.DOTALL)

    for script_content in matches:
        if '"thread_items"' not in script_content:
            continue
        try:
            data = json.loads(script_content)

            def walk(obj):
                if isinstance(obj, dict):
                    # 判斷是否為貼文物件
                    if "post" in obj and isinstance(obj["post"], dict):
                        p = obj["post"]
                        caption = (
                            p.get("caption", {}).get("text", "")
                            if p.get("caption")
                            else ""
                        )
                        code = p.get("code", "")
                        user = p.get("user", {}).get("username", "脆友")
                        like_count = p.get("like_count", 0) or 0
                        reply_count = (
                            p.get("text_post_app_info", {})
                            .get("direct_reply_count", 0)
                            .get("count", 0)
                            if isinstance(p.get("text_post_app_info"), dict)
                            else 0
                        )

                        if caption and code:
                            # 整理貼文文字
                            clean_text = " ".join(caption.split())
                            if len(clean_text) > 85:
                                clean_text = clean_text[:82] + "..."

                            posts.append(
                                {
                                    "user": user,
                                    "text": clean_text,
                                    "url": f"https://www.threads.net/@{user}/post/{code}",
                                    "likes": like_count,
                                    "replies": reply_count,
                                }
                            )

                    for v in obj.values():
                        walk(v)
                elif isinstance(obj, list):
                    for item in obj:
                        walk(item)

            walk(data)
        except Exception:
            continue

    return posts


def fetch_threads_posts():
    """模擬 Googlebot 深度抓取 Threads 台灣即時爆款串"""
    search_keywords = ["台灣 推薦", "爆紅 傻眼", "網友 討論"]
    all_posts = []
    seen_urls = set()

    for kw in search_keywords:
        encoded_kw = urllib.parse.quote(kw)
        url = f"https://www.threads.net/search?q={encoded_kw}&serp_type=default"
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": GOOGLEBOT_UA,
                "Accept-Language": "zh-TW,zh;q=0.9,en-US;q=0.8",
            },
        )

        try:
            with urllib.request.urlopen(req, timeout=12) as resp:
                html_text = resp.read().decode("utf-8", errors="ignore")
                extracted = _extract_threads_from_html(html_text)

                for item in extracted:
                    if item["url"] not in seen_urls:
                        seen_urls.add(item["url"])
                        all_posts.append(item)

            time.sleep(1.5)  # 禮貌冷卻
        except Exception as e:
            print(f"[Threads雷達] 查詢 '{kw}' 遭防護或超時: {e}")

    # 依照按讚數由大到小排序熱門度
    all_posts.sort(key=lambda x: x["likes"], reverse=True)
    selected_posts = all_posts[:12]

    # 保底機制：如果機房 IP 剛好被 Meta 阻擋，自動抓取 Threads 當前時事焦點報導，絕不留白
    if not selected_posts:
        print("[Threads雷達] 啟動熱門報導保底備援...")
        query = "Threads 網友 OR 脆友熱議"
        fallback_url = f"https://news.google.com/rss/search?q={urllib.parse.quote(query)}&hl=zh-TW&gl=TW&ceid=TW:zh-Hant"
        req = urllib.request.Request(
            fallback_url, headers={"User-Agent": BROWSER_UA}
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                root = ET.fromstring(resp.read().decode("utf-8"))
            for item in root.findall(".//item")[:10]:
                title = item.findtext("title", "").split(" - ")[0]
                link = item.findtext("link", "")
                selected_posts.append(
                    {
                        "user": "脆熱門時事",
                        "text": title,
                        "url": link,
                        "likes": "HOT",
                        "replies": "焦點",
                    }
                )
        except Exception:
            pass

    print(f"[Threads雷達] 最終產出 {len(selected_posts)} 則爆款話題")
    return selected_posts


def generate_html(trends, news, threads_posts):
    """產生現代雙欄視覺化儀表板"""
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

    # 3. Threads 爆款即時串（帶有讚數、作者與連結）
    threads_html = ""
    for post in threads_posts:
        likes_display = (
            f"❤️ {post['likes']}"
            if isinstance(post["likes"], int)
            else f"🔥 {post['likes']}"
        )
        replies_display = (
            f"💬 {post['replies']} 則回覆"
            if isinstance(post["replies"], int)
            else post["replies"]
        )

        threads_html += f"""
        <div class="list-item thread-card">
            <div class="thread-user-row">
                <span class="thread-logo">🧵</span>
                <strong class="user-handle">@{post['user']}</strong>
            </div>
            <a href="{post['url']}" target="_blank" rel="noopener noreferrer" class="main-link thread-text">
                {post['text']}
            </a>
            <div class="meta-row thread-stats">
                <span class="stat-pill">{likes_display}</span>
                <span class="stat-pill">{replies_display}</span>
                <a href="{post['url']}" target="_blank" rel="noopener noreferrer" class="open-link">前往脆看討論 ↗</a>
            </div>
        </div>
        """

    html_page = f"""<!DOCTYPE html>
<html lang="zh-TW">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>台灣焦點時事 ＆ Threads 爆款雷達</title>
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
            grid-template-columns: 1fr 1.15fr;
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
        .card-header {{ display: flex; align-items: center; gap: 0.6rem; }}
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
        .list-item:hover {{ border-color: var(--primary); }}
        .main-link {{
            color: var(--text);
            text-decoration: none;
            font-size: 0.95rem;
            font-weight: 500;
            display: block;
        }}
        .main-link:hover, .sub-news a:hover, .open-link:hover {{
            color: var(--primary);
            text-decoration: underline;
        }}
        .sub-news a {{ color: var(--text-sub); text-decoration: none; }}
        .meta-row {{
            margin-top: 0.45rem;
            display: flex;
            align-items: center;
            gap: 0.6rem;
            font-size: 0.8rem;
        }}
        .thread-card {{
            border-left: 3px solid #0284c7;
            background: var(--surface);
        }}
        .thread-user-row {{
            display: flex;
            align-items: center;
            gap: 0.4rem;
            margin-bottom: 0.35rem;
        }}
        .user-handle {{ font-size: 0.85rem; color: var(--primary); }}
        .thread-text {{ line-height: 1.5; font-size: 0.93rem; }}
        .thread-stats {{
            margin-top: 0.6rem;
            display: flex;
            gap: 0.75rem;
            align-items: center;
        }}
        .stat-pill {{
            background: var(--border);
            padding: 2px 8px;
            border-radius: 6px;
            font-size: 0.75rem;
            font-weight: 600;
        }}
        .open-link {{
            margin-left: auto;
            color: var(--text-sub);
            font-size: 0.75rem;
            text-decoration: none;
        }}
        .badge {{
            font-size: 0.7rem;
            padding: 2px 7px;
            border-radius: 4px;
            font-weight: 600;
            white-space: nowrap;
        }}
        .badge-blue {{ background: rgba(37, 99, 235, 0.12); color: var(--primary); }}
        .badge-gray {{ background: var(--border); color: var(--text-sub); }}
        .meta-text {{ color: var(--text-sub); font-size: 0.75rem; }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <div>
                <h1>🇹🇼 台灣焦點時事 ＆ Threads 爆款雷達</h1>
                <p class="updated-tag">零外部依賴・萃取自 threads-ai-radar 核心演算法・即時輿論風向</p>
            </div>
            <div class="updated-tag">🕒 自動同步時間：<strong>{time_str}</strong> (UTC+8)</div>
        </header>

        <div class="main-grid">
            <!-- 左欄：搜尋趨勢與頭條新聞 -->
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

            <!-- 右欄：Threads 爆款串雷達 -->
            <div class="column">
                <section>
                    <div class="section-header">🧵 Threads 台灣熱門爆款串（按讚排行）</div>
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
    print(f"[{time_str}] 成功編譯雙欄 Threads 雷達儀表板至 index.html！")


if __name__ == "__main__":
    t_data = fetch_google_trends()
    n_data = fetch_google_news()
    th_data = fetch_threads_posts()
    generate_html(t_data, n_data, th_data)
