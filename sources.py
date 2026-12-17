"""
資料來源：Google Trends、Google News、Threads、PTT。
全部只用 Python 標準函式庫，GitHub Actions 不必 pip install。

Threads 抓法沿用 threads-ai-radar：
  用 Googlebot UA 請求搜尋頁 → 拿到伺服器端渲染的 HTML
  → 從 <script type="application/json"> 抽 JSON → 遞迴找貼文物件。
  貼文物件判定必須同時有 code + like_count + text_post_app_info，
  回覆數在 text_post_app_info.direct_reply_count（是數字，不是 dict）。
"""
from __future__ import annotations

import datetime as dt
import html
import json
import math
import random
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

TZ = dt.timezone(dt.timedelta(hours=8))
GOOGLEBOT_UA = "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"
BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")


# ------------------------------------------------------------------
# 共用工具
# ------------------------------------------------------------------
def http_get(url: str, ua: str = BROWSER_UA, timeout: int = 15, retries: int = 1,
             extra_headers: dict | None = None) -> str:
    """GET 一個網址，429/5xx 會退避重試一次。失敗丟出例外。"""
    headers = {"User-Agent": ua, "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8"}
    if extra_headers:
        headers.update(extra_headers)
    last = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", "ignore")
        except urllib.error.HTTPError as e:
            last = e
            if e.code not in (429, 500, 502, 503, 504):
                break
        except Exception as e:  # noqa: BLE001
            last = e
        if attempt < retries:
            time.sleep(2 ** attempt + random.uniform(0.5, 1.5))
    raise RuntimeError(f"{type(last).__name__}: {last}")


def clean(text: str) -> str:
    return " ".join(html.unescape(text or "").split())


def norm_title(title: str) -> str:
    """去重用：去掉標點空白，只留中英數字。"""
    return re.sub(r"[^\w\u4e00-\u9fff]", "", title.lower())[:40]


def parse_rss_date(s: str) -> dt.datetime | None:
    try:
        return parsedate_to_datetime(s).astimezone(TZ)
    except Exception:  # noqa: BLE001
        return None


# ------------------------------------------------------------------
# 關鍵字設定
#   空格 = 而且（AND）　/ = 或（OR）　| = 另一種整組寫法（OR）
#   例：就服站/就業中心 推薦/評價  → (就服站 或 就業中心) 而且 (推薦 或 評價)
#   「名稱 = 規則」可自訂網頁上顯示的名稱
# ------------------------------------------------------------------
def _parse_alt(alt: str) -> list[list[str]]:
    """'就服站/就業中心 推薦/評價' → [['就服站','就業中心'], ['推薦','評價']]"""
    return [[o for o in tok.split("/") if o] for tok in alt.split() if tok.strip("/")]


def load_keywords(path: str) -> list[dict]:
    items, group = [], "未分組"
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("[") and line.endswith("]"):
                group = line[1:-1].strip()
                continue
            primary = line.startswith("*")
            line = line.lstrip("*").strip()
            label = None
            if "=" in line:
                label, line = (x.strip() for x in line.split("=", 1))
            alts = [_parse_alt(a) for a in line.split("|") if a.strip()]
            alts = [a for a in alts if a]
            if not alts:
                continue
            items.append({
                "group": group, "primary": primary, "alts": alts,
                "label": label or " ".join(t[0] for t in alts[0]),
                # 有「而且」條件的關鍵字，新聞標題也必須同時符合，避免撈到內文順帶一提的報導
                "strict": any(len(a) > 1 for a in alts),
            })
    return items


def seeds(kw: dict, limit: int = 3) -> list[str]:
    """Threads / PTT 不支援複雜查詢，改用每組寫法「第一段」的前幾個詞去搜，
    抓回來後再用完整規則過濾。已被較短詞涵蓋的（勞動部長 ⊃ 勞動部）略過。"""
    out = []
    for alt in kw["alts"]:
        for o in alt[0]:
            if not any(x in o for x in out):
                out.append(o)
    return out[:limit]


def google_query(kw: dict) -> str:
    def tok(opts):
        q = [f'"{o}"' for o in opts]
        return q[0] if len(q) == 1 else "(" + " OR ".join(q) + ")"
    parts = [" ".join(tok(t) for t in alt) for alt in kw["alts"]]
    if len(parts) == 1:
        return parts[0]
    return " OR ".join(f"({p})" if " " in p else p for p in parts)


def load_list(path: str) -> list[str]:
    try:
        with open(path, encoding="utf-8") as f:
            return [l.strip() for l in f if l.strip() and not l.strip().startswith("#")]
    except FileNotFoundError:
        return []


def _pat(token: str) -> re.Pattern:
    # 純英數字用詞邊界，避免 "ai" 誤中 "said"；中文直接子字串
    if re.fullmatch(r"[a-z0-9][a-z0-9\-_.]*", token, re.I):
        return re.compile(r"(?<![a-z0-9])" + re.escape(token) + r"(?![a-z0-9])", re.I)
    return re.compile(re.escape(token), re.I)


def alt_hit(alt: list[list[str]], text: str) -> bool:
    return all(any(_pat(o).search(text) for o in opts) for opts in alt)


def match_keywords(text: str, keywords: list[dict]) -> list[dict]:
    """回傳內文命中的關鍵字項目。"""
    text = text.replace("#", "")
    return [kw for kw in keywords if any(alt_hit(a, text) for a in kw["alts"])]


def is_blocked(text: str, blocklist: list[str]) -> bool:
    return any(_pat(b).search(text) for b in blocklist)


# 粗略的「需留意」標記：只是關鍵字比對，不是情緒分析
ALERT_WORDS = ["爭議", "抗議", "不滿", "抱怨", "違法", "違反", "罰鍰", "開罰", "欠薪", "積欠",
               "過勞", "霸凌", "申訴", "陳情", "批評", "痛批", "砲轟", "爆料", "黑心", "剝削",
               "傻眼", "怒", "慘", "出包", "疏失", "失職", "死亡", "罹難", "猝死", "炎上"]
REGION_WORDS = ["桃園", "新竹", "竹北", "苗栗", "竹科", "中壢", "頭份", "竹南", "桃竹苗"]


def alert_terms(text: str, kind: str = "") -> list[str]:
    if kind == "news":
        # 新聞標題常帶「 - 媒體名」，像「股市爆料同學會」會誤判成「爆料」，先去掉
        text = text.split(" - ")[0]
    return [w for w in ALERT_WORDS if w in text]


def is_local(text: str) -> bool:
    return any(w in text for w in REGION_WORDS)


# ------------------------------------------------------------------
# Google Trends
# ------------------------------------------------------------------
_FOREIGN = re.compile(r"[\u0E00-\u0E7F\u0400-\u04FF\u0600-\u06FF\uAC00-\uD7AF]")  # 泰/俄/阿/韓


def fetch_google_trends(limit: int = 15) -> tuple[list[dict], str]:
    url = "https://trends.google.com/trending/rss?geo=TW"
    ns = {"ht": "https://trends.google.com/trending/rss"}
    out = []
    try:
        root = ET.fromstring(http_get(url))
        for item in root.findall(".//item"):
            title = clean(item.findtext("title", ""))
            if not title or _FOREIGN.search(title):
                continue
            news = []
            for n in item.findall("ht:news_item", ns)[:2]:
                news.append({
                    "title": clean(n.findtext("ht:news_item_title", "", ns)),
                    "url": n.findtext("ht:news_item_url", "", ns),
                    "source": clean(n.findtext("ht:news_item_source", "", ns)),
                })
            out.append({"title": title,
                        "traffic": item.findtext("ht:approx_traffic", "", ns),
                        "news": news})
            if len(out) >= limit:
                break
        return out, "ok"
    except Exception as e:  # noqa: BLE001
        return out, f"失敗：{e}"


# ------------------------------------------------------------------
# Google News
# ------------------------------------------------------------------
def _parse_news_rss(xml_text: str) -> list[dict]:
    root = ET.fromstring(xml_text)
    out = []
    for item in root.findall(".//item"):
        full = clean(item.findtext("title", ""))
        source = clean(item.findtext("source", "")) or "新聞"
        title = full
        if " - " in full:
            head, tail = full.rsplit(" - ", 1)
            title = head
            if source == "新聞":
                source = tail
        out.append({
            "title": title,
            "url": item.findtext("link", ""),
            "source": source,
            "time": parse_rss_date(item.findtext("pubDate", "")),
        })
    return out


def fetch_google_news_top(limit: int = 12) -> tuple[list[dict], str]:
    url = "https://news.google.com/rss?hl=zh-TW&gl=TW&ceid=TW:zh-Hant"
    try:
        items = _parse_news_rss(http_get(url))
        seen, out = set(), []
        for it in items:
            k = norm_title(it["title"])
            if k in seen:
                continue
            seen.add(k)
            out.append(it)
        return out[:limit], "ok"
    except Exception as e:  # noqa: BLE001
        return [], f"失敗：{e}"


def search_google_news(kw: dict, days: int = 2) -> list[dict]:
    q = google_query(kw) + f" when:{days}d"
    url = ("https://news.google.com/rss/search?q=" + urllib.parse.quote(q)
           + "&hl=zh-TW&gl=TW&ceid=TW:zh-Hant")
    return _parse_news_rss(http_get(url))


# ------------------------------------------------------------------
# Threads
# ------------------------------------------------------------------
_JSON_BLOCK = re.compile(r'<script type="application/json"[^>]*>(.*?)</script>', re.S)


def _int(v) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0


def _walk(node, out: list, depth: int = 0) -> None:
    if depth > 45:
        return
    if isinstance(node, dict):
        if "code" in node and "like_count" in node and "text_post_app_info" in node:
            out.append(node)
            return
        for v in node.values():
            _walk(v, out, depth + 1)
    elif isinstance(node, list):
        for v in node:
            _walk(v, out, depth + 1)


def parse_threads_html(page: str) -> list[dict]:
    posts, seen = [], set()
    for blob in _JSON_BLOCK.findall(page):
        if "like_count" not in blob:
            continue
        try:
            data = json.loads(blob)
        except json.JSONDecodeError:
            continue
        found: list = []
        _walk(data, found)
        for raw in found:
            code = raw.get("code")
            if not code or code in seen:
                continue
            seen.add(code)
            info = raw.get("text_post_app_info") or {}
            user = (raw.get("user") or {}).get("username") or ""
            caption = (raw.get("caption") or {}).get("text") or ""
            taken = _int(raw.get("taken_at"))
            posts.append({
                "code": code,
                "user": user,
                "text": clean(caption),
                "url": f"https://www.threads.com/@{user}/post/{code}",
                "likes": _int(raw.get("like_count")),
                "replies": _int(info.get("direct_reply_count")),
                "reposts": _int(info.get("repost_count")),
                "quotes": _int(info.get("quote_count")),
                "time": dt.datetime.fromtimestamp(taken, TZ) if taken else None,
            })
    return posts


def viral_score(p: dict) -> float:
    """threads-ai-radar 的熱度公式：讚1、回覆2.5、轉發3、引用3（取 log），再乘時間衰減。"""
    raw = (math.log1p(p.get("likes", 0)) + 2.5 * math.log1p(p.get("replies", 0))
           + 3.0 * math.log1p(p.get("reposts", 0)) + 3.0 * math.log1p(p.get("quotes", 0)))
    t = p.get("time")
    if t:
        hours = max(0.0, (dt.datetime.now(TZ) - t).total_seconds() / 3600)
        raw *= 1 / math.sqrt(1 + hours / 24)
    return round(raw, 3)


def search_threads(query: str, variants=("recent",)) -> tuple[list[dict], str]:
    """回傳 (貼文, 狀態)。狀態用來在網頁上告訴你是不是被擋了。"""
    merged: dict[str, dict] = {}
    status = []
    for i, v in enumerate(variants):
        if i:
            time.sleep(random.uniform(1.5, 3.0))
        url = "https://www.threads.com/search?q=" + urllib.parse.quote(query)
        if v != "base":
            url += f"&serp_type={v}"
        try:
            page = http_get(url, ua=GOOGLEBOT_UA, timeout=20,
                            extra_headers={"Accept": "text/html"})
        except Exception as e:  # noqa: BLE001
            status.append(f"{v}:{str(e)[:60]}")
            continue
        posts = parse_threads_html(page)
        if not posts and len(page) < 400_000:
            status.append(f"{v}:空殼頁({len(page)//1000}KB)")
        for p in posts:
            merged.setdefault(p["code"], p)
    return list(merged.values()), ("ok" if not status else "；".join(status))


# ------------------------------------------------------------------
# PTT（網頁版搜尋，免登入；八卦版要帶 over18 cookie）
# ------------------------------------------------------------------
_PTT_ENT = re.compile(r'<div class="r-ent">(.*?)<div class="mark">', re.S)


def search_ptt(board: str, query: str) -> list[dict]:
    url = f"https://www.ptt.cc/bbs/{board}/search?q=" + urllib.parse.quote(query)
    page = http_get(url, extra_headers={"Cookie": "over18=1"})
    out = []
    for ent in _PTT_ENT.findall(page):
        m = re.search(r'<a href="(/bbs/[^"]+)">(.*?)</a>', ent, re.S)
        if not m:
            continue  # 已刪除文章
        nrec = re.search(r'<div class="nrec">(?:<span[^>]*>)?(.*?)(?:</span>)?</div>', ent)
        date = re.search(r'<div class="date">\s*(.*?)</div>', ent)
        author = re.search(r'<div class="author">(.*?)</div>', ent)
        push = (nrec.group(1).strip() if nrec else "") or "0"
        push_n = 100 if push == "爆" else (-10 if push.startswith("X") else _int(push))
        # PTT 網頁只顯示「月/日」沒有年份，但網址 M.1797462879.A.xxx 裡的數字
        # 就是發文的 Unix 時間，用它取得正確的年月日
        ts = re.search(r"/M\.(\d{9,11})\.", m.group(1))
        out.append({
            "time": dt.datetime.fromtimestamp(int(ts.group(1)), TZ) if ts else None,
            "title": clean(m.group(2)),
            "url": "https://www.ptt.cc" + m.group(1),
            "board": board,
            "push": push,
            "push_n": push_n,
            "date": (date.group(1).strip() if date else ""),
            "author": clean(author.group(1)) if author else "",
        })
    return out
