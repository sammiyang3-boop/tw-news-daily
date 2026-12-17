"""
台灣輿情雷達：產生兩頁
  index.html  熱門話題（Google Trends + Google 新聞頭條 + Threads 熱門串）
  labor.html  勞動部輿情（依 keywords.txt 蒐集 Google 新聞、Threads、PTT）

執行：python scraper.py
只用 Python 標準函式庫，GitHub Actions 不需要安裝任何套件。
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import random
import re
import time

import render
import sources as S

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HERE, "data")
SEEN_FILE = os.path.join(DATA_DIR, "seen.json")

# ---------------- 可調整的設定 ----------------
NEWS_DAYS = 2                 # 勞動部新聞只抓最近幾天
NEWS_PER_KEYWORD = 30         # 每個關鍵字最多取幾則新聞
PTT_BOARDS = ["Salary", "Gossiping", "Tech_Job", "job"]   # 薪水版、八卦版、科技業版、求職版
PTT_DAYS = 7                  # PTT 只留最近幾天的文章
THREADS_DAYS = 7              # Threads 只留最近幾天的貼文（搜尋結果常混入一兩年前的熱門舊文）
HOT_THREADS_QUERIES = ["台灣 推薦", "爆紅 傻眼", "網友 討論"]
HOT_THREADS_MIN = 30          # 熱門頁 Threads：讚/回覆/轉發任一項 ≥ 此值才列入
SEEN_KEEP_DAYS = 14           # 「新」標記的記憶保留天數
# ---------------------------------------------

_CJK = re.compile(r"[\u4e00-\u9fff]")


def _id(*parts: str) -> str:
    return hashlib.md5("|".join(parts).encode("utf-8")).hexdigest()[:12]


def _pause(a=1.0, b=2.0):
    time.sleep(random.uniform(a, b))


# ------------------------------------------------------------------
# 熱門話題頁
# ------------------------------------------------------------------
def build_hot() -> dict:
    trends, st_trends = S.fetch_google_trends()
    print(f"[Trends] {len(trends)} 筆 {st_trends}")
    news, st_news = S.fetch_google_news_top()
    print(f"[頭條] {len(news)} 筆 {st_news}")

    merged: dict[str, dict] = {}
    statuses = []
    for q in HOT_THREADS_QUERIES:
        posts, st = S.search_threads(q, variants=("base", "recent"))
        statuses.append(f"{q}：{st}")
        for p in posts:
            merged.setdefault(p["code"], p)
        _pause(2, 4)
    posts = [p for p in merged.values()
             if _CJK.search(p["text"])
             and max(p["likes"], p["replies"], p["reposts"]) >= HOT_THREADS_MIN]
    for p in posts:
        p["score"] = S.viral_score(p)
    posts.sort(key=lambda p: p["score"], reverse=True)
    threads_ok = bool(posts)
    print(f"[Threads 熱門] {len(posts)} 則；{' / '.join(statuses)}")

    fallback = []
    if not threads_ok:
        # Threads 擋機房 IP 時，改列「新聞報導中的 Threads 熱議」，並在頁面上清楚標示
        try:
            items = S._parse_news_rss(S.http_get(
                "https://news.google.com/rss/search?q="
                + S.urllib.parse.quote("Threads 網友 when:2d")
                + "&hl=zh-TW&gl=TW&ceid=TW:zh-Hant"))
            seen = set()
            for it in items:
                k = S.norm_title(it["title"])
                if k not in seen:
                    seen.add(k)
                    fallback.append(it)
        except Exception as e:  # noqa: BLE001
            print(f"[Threads 備援] 失敗 {e}")
    return {
        "trends": trends, "news": news,
        "threads": posts[:15], "threads_fallback": fallback[:10],
        "status": {
            "Google Trends": st_trends,
            "Google 新聞": st_news,
            "Threads": "ok" if threads_ok else "未取得（" + "；".join(statuses)[:160] + "）",
        },
    }


# ------------------------------------------------------------------
# 勞動部輿情頁
# ------------------------------------------------------------------
def _add(items: dict, item: dict, kws: list[dict]) -> None:
    """合併同一則內容（不同關鍵字搜到同一篇）。"""
    old = items.get(item["id"])
    if old:
        for k in kws:
            if k["label"] not in old["keywords"]:
                old["keywords"].append(k["label"])
                if k["group"] not in old["groups"]:
                    old["groups"].append(k["group"])
        return
    item["keywords"] = [k["label"] for k in kws]
    item["groups"] = list(dict.fromkeys(k["group"] for k in kws))
    items[item["id"]] = item


def _ptt_date(md: str) -> dt.datetime | None:
    try:
        m, d = (int(x) for x in md.split("/"))
    except ValueError:
        return None
    now = dt.datetime.now(S.TZ)
    year = now.year if m <= now.month else now.year - 1
    try:
        return dt.datetime(year, m, d, tzinfo=S.TZ)
    except ValueError:
        return None


def build_labor() -> dict:
    keywords = S.load_keywords(os.path.join(HERE, "keywords.txt"))
    blocklist = S.load_list(os.path.join(HERE, "blocklist.txt"))
    primary = [k for k in keywords if k["primary"]]
    items: dict[str, dict] = {}
    status = {}
    now = dt.datetime.now(S.TZ)

    # 1) Google 新聞：每個關鍵字都搜
    ok = fail = 0
    for kw in keywords:
        try:
            res = S.search_google_news(kw, NEWS_DAYS)[:NEWS_PER_KEYWORD]
            ok += 1
        except Exception as e:  # noqa: BLE001
            print(f"[新聞] {kw['label']} 失敗 {e}")
            fail += 1
            continue
        for it in res:
            if S.is_blocked(it["title"], blocklist):
                continue
            hit = S.match_keywords(it["title"], keywords)
            if kw["strict"] and kw not in hit:
                continue  # 組合關鍵字：標題沒同時出現兩組條件就不收
            kws = hit if kw in hit else [kw] + hit
            _add(items, {
                "id": _id("news", S.norm_title(it["title"])),
                "kind": "news", "title": it["title"], "url": it["url"],
                "source": it["source"], "time": it["time"], "metric": "",
                "heat": 0,
            }, kws)
        _pause(0.5, 1.2)
    status["Google 新聞"] = "ok" if not fail else f"{ok} 成功／{fail} 失敗"

    # 2) Threads：只搜重點詞，內文必須真的命中關鍵字
    t_count, t_status = 0, []
    t_queries = list(dict.fromkeys(q for kw in primary for q in S.seeds(kw)))
    print(f"[Threads] 搜尋 {len(t_queries)} 個詞：{'、'.join(t_queries)}")
    for q in t_queries:
        posts, st = S.search_threads(q)
        if st != "ok":
            t_status.append(f"{q}：{st}")
        for p in posts:
            if not p["time"] or (now - p["time"]).days > THREADS_DAYS:
                continue
            text = p["text"]
            if not _CJK.search(text) or S.is_blocked(text, blocklist):
                continue
            if p["likes"] + p["replies"] + p["reposts"] + p["quotes"] == 0:
                continue
            hit = S.match_keywords(text, keywords)
            if not hit:
                continue  # Threads 搜尋是語意相關，不一定真的提到
            t_count += 1
            _add(items, {
                "id": _id("threads", p["code"]),
                "kind": "threads", "title": text, "url": p["url"],
                "source": "@" + p["user"], "time": p["time"],
                "metric": f"❤️ {p['likes']}　💬 {p['replies']}　🔁 {p['reposts']}",
                "heat": S.viral_score(p),
            }, hit)
        _pause(2, 4)
    status["Threads"] = ("ok" if not t_status else
                         ("部分失敗：" if t_count else "未取得：") + "；".join(t_status)[:200])

    # 3) PTT：重點詞 × 看板，標題必須命中關鍵字
    p_fail = 0
    for q in t_queries:
        for board in PTT_BOARDS:
            try:
                res = S.search_ptt(board, q)
            except Exception as e:  # noqa: BLE001
                p_fail += 1
                print(f"[PTT] {board}/{q} 失敗 {e}")
                continue
            for a in res:
                t = a["time"] or _ptt_date(a["date"])
                if not t or (now - t).days > PTT_DAYS:
                    continue
                if S.is_blocked(a["title"], blocklist):
                    continue
                hit = S.match_keywords(a["title"], keywords)
                if not hit:
                    continue
                _add(items, {
                    "id": _id("ptt", a["url"]),
                    "kind": "ptt", "title": a["title"], "url": a["url"],
                    "source": f"PTT {a['board']}", "time": t, "date_only": True,
                    "metric": f"推 {a['push']}", "heat": a["push_n"],
                }, hit)
            _pause(0.8, 1.5)
    total_ptt = len(t_queries) * len(PTT_BOARDS)
    status["PTT"] = "ok" if not p_fail else f"{total_ptt - p_fail} 成功／{p_fail} 失敗"

    # 標記：需留意、桃竹苗、新出現
    for it in items.values():
        it["alerts"] = S.alert_terms(it["title"], it["kind"])
        it["local"] = S.is_local(it["title"])
    mark_new(items)

    feed = sorted(items.values(),
                  key=lambda x: (x["time"] or dt.datetime.min.replace(tzinfo=S.TZ)),
                  reverse=True)
    print(f"[勞動部輿情] 共 {len(feed)} 則；{status}")
    return {"items": feed, "keywords": keywords, "status": status}


def mark_new(items: dict) -> None:
    """跟上一次執行比對，第一次出現的內容標記為「新」。"""
    os.makedirs(DATA_DIR, exist_ok=True)
    first_run = not os.path.exists(SEEN_FILE)
    try:
        with open(SEEN_FILE, encoding="utf-8") as f:
            seen = json.load(f)
    except Exception:  # noqa: BLE001
        seen = {}
    now = dt.datetime.now(S.TZ)
    for i, it in items.items():
        it["new"] = (not first_run) and i not in seen
        seen.setdefault(i, now.isoformat(timespec="minutes"))
    cutoff = now - dt.timedelta(days=SEEN_KEEP_DAYS)
    seen = {k: v for k, v in seen.items()
            if dt.datetime.fromisoformat(v) >= cutoff}
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(seen, f, ensure_ascii=False, indent=0)


if __name__ == "__main__":
    updated = dt.datetime.now(S.TZ)
    hot = build_hot()
    labor = build_labor()
    render.write_pages(hot, labor, updated, HERE)
