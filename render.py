"""把蒐集到的資料輸出成兩個 HTML 頁面（index.html、labor.html）。"""
from __future__ import annotations

import datetime as dt
import html
import os
import re
from collections import Counter

E = lambda s: html.escape(str(s or ""), quote=True)  # noqa: E731


def safe_url(u: str) -> str:
    u = (u or "").strip()
    return E(u) if u.startswith(("http://", "https://")) else "#"


def fmt_time(t: dt.datetime | None, date_only: bool = False) -> str:
    if not t:
        return ""
    return t.strftime("%m/%d") if date_only else t.strftime("%m/%d %H:%M")


CSS = """
:root{--bg:#f6f7f9;--surface:#fff;--text:#14181f;--sub:#5b6472;--line:#e3e6eb;
--brand:#1d4ed8;--brand-soft:#e8efff;--warn:#b45309;--warn-soft:#fff4e0;--ok:#15803d;
--ok-soft:#e7f6ec;--local:#7c3aed;--local-soft:#f1eafe;--new:#dc2626;--new-soft:#fdecec;
--news:#1d4ed8;--threads:#111827;--ptt:#0f766e;--bar:#93b4f5}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#0d1117;--surface:#161b22;
--text:#e6edf3;--sub:#9aa4b2;--line:#2a313c;--brand:#6d9eff;--brand-soft:#1b2a4a;--warn:#f0b35a;
--warn-soft:#3a2a12;--ok:#4ade80;--ok-soft:#12301d;--local:#b794ff;--local-soft:#2a1f45;--new:#ff7b7b;
--new-soft:#3d1717;--news:#6d9eff;--threads:#e6edf3;--ptt:#2dd4bf;--bar:#33569a}}
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","Noto Sans TC","PingFang TC","Microsoft JhengHei",sans-serif;
background:var(--bg);color:var(--text);line-height:1.6;font-size:15px}
a{color:inherit}
.wrap{max-width:1180px;margin:0 auto;padding:0 16px 48px}
.top{position:sticky;top:0;z-index:5;background:var(--surface);border-bottom:1px solid var(--line)}
.top-in{max-width:1180px;margin:0 auto;padding:10px 16px;display:flex;align-items:center;gap:16px;flex-wrap:wrap}
.brand{font-weight:800;font-size:17px;letter-spacing:.3px}
.tabs{display:flex;gap:4px}
.tab{padding:6px 14px;border-radius:8px;text-decoration:none;color:var(--sub);font-weight:600;font-size:14px}
.tab:hover{background:var(--bg)}
.tab.on{background:var(--brand-soft);color:var(--brand)}
.upd{margin-left:auto;color:var(--sub);font-size:13px}
.status{display:flex;flex-wrap:wrap;gap:6px;margin:16px 0 4px}
.st{font-size:12px;padding:2px 9px;border-radius:999px;border:1px solid var(--line);color:var(--sub);background:var(--surface)}
.st b{font-weight:600}
.st.ok b{color:var(--ok)} .st.bad b{color:var(--warn)}
h2{font-size:16px;font-weight:700;margin:26px 0 10px;display:flex;align-items:baseline;gap:8px}
h2 small{font-weight:400;color:var(--sub);font-size:12.5px}
.grid{display:grid;grid-template-columns:1fr 1.1fr;gap:28px}
@media (max-width:860px){.grid{grid-template-columns:1fr}}
.card{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:12px 14px;margin-bottom:8px}
.trend{display:flex;gap:10px;align-items:flex-start}
.rank{flex:none;width:26px;height:26px;border-radius:7px;background:var(--brand-soft);color:var(--brand);
font-weight:700;font-size:13px;display:grid;place-items:center}
.trend-body{flex:1;min-width:0}
.trend-title{font-weight:700}
.traffic{flex:none;color:var(--warn);font-size:12.5px;font-weight:600}
.sub{font-size:13px;color:var(--sub);margin-top:3px}
.sub a{text-decoration:none}.sub a:hover{text-decoration:underline;color:var(--brand)}
.link{text-decoration:none;font-weight:500;display:block}
.link:hover{color:var(--brand);text-decoration:underline}
.meta{display:flex;flex-wrap:wrap;gap:6px 10px;align-items:center;margin-top:6px;font-size:12.5px;color:var(--sub)}
.tag{font-size:11.5px;padding:1px 7px;border-radius:5px;background:var(--bg);border:1px solid var(--line);color:var(--sub);white-space:nowrap}
.tag.warn{background:var(--warn-soft);border-color:transparent;color:var(--warn);font-weight:600}
.tag.local{background:var(--local-soft);border-color:transparent;color:var(--local);font-weight:600}
.tag.new{background:var(--new-soft);border-color:transparent;color:var(--new);font-weight:700}
.src{font-size:11.5px;font-weight:700;padding:1px 7px;border-radius:5px;color:#fff;white-space:nowrap}
.src.news{background:var(--news)} .src.threads{background:var(--threads);color:var(--surface)} .src.ptt{background:var(--ptt)}
.notice{background:var(--warn-soft);color:var(--warn);border-radius:8px;padding:8px 12px;font-size:13px;margin-bottom:10px}
.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-top:16px}
@media (max-width:700px){.kpis{grid-template-columns:repeat(2,1fr)}}
.kpi{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:12px 14px}
.kpi .n{font-size:26px;font-weight:800;line-height:1.2}
.kpi .l{font-size:12.5px;color:var(--sub)}
.kpi.new .n{color:var(--new)} .kpi.warn .n{color:var(--warn)} .kpi.local .n{color:var(--local)}
.two{display:grid;grid-template-columns:1fr 1fr;gap:28px}
@media (max-width:860px){.two{grid-template-columns:1fr}}
.bars{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:12px 14px}
.bar{display:grid;grid-template-columns:96px 1fr 34px;gap:8px;align-items:center;font-size:13px;padding:3px 0;cursor:pointer}
.bar:hover .bl{color:var(--brand)}
.bl{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.bt{height:10px;border-radius:3px;background:var(--line);overflow:hidden}
.bt i{display:block;height:100%;background:var(--bar);border-radius:3px}
.bn{text-align:right;color:var(--sub);font-variant-numeric:tabular-nums}
.filters{position:sticky;top:49px;z-index:4;background:var(--bg);padding:10px 0;display:flex;flex-direction:column;gap:8px;border-bottom:1px solid var(--line)}
.row{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
.row .lab{font-size:12.5px;color:var(--sub);margin-right:2px}
.chip{font:inherit;font-size:13px;padding:3px 11px;border-radius:999px;border:1px solid var(--line);background:var(--surface);color:var(--text);cursor:pointer}
.chip.on{background:var(--brand);border-color:var(--brand);color:#fff}
input[type=search],select{font:inherit;font-size:13.5px;padding:5px 10px;border:1px solid var(--line);border-radius:8px;background:var(--surface);color:var(--text)}
input[type=search]{flex:1;min-width:160px}
.btn{font:inherit;font-size:13px;padding:5px 12px;border-radius:8px;border:1px solid var(--brand);background:var(--surface);color:var(--brand);cursor:pointer;font-weight:600}
.count{font-size:13px;color:var(--sub);margin:10px 0 6px}
.count b{color:var(--brand)}
.btn.ghost{border-color:var(--line);color:var(--sub)}
.item{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:11px 14px;margin-bottom:8px}
.item.is-warn{border-left:3px solid var(--warn)}
.item .head{display:flex;gap:8px;align-items:flex-start}
.item .head .link{flex:1;min-width:0}
.empty{color:var(--sub);text-align:center;padding:28px;font-size:14px}
@media (max-width:700px){.filters{position:static}}
.foot{margin-top:30px;color:var(--sub);font-size:12px;line-height:1.8}
"""


def _top(active: str, updated: dt.datetime) -> str:
    tabs = [("index.html", "🔥 熱門話題", "hot"), ("labor.html", "🏛️ 勞動部輿情", "labor")]
    t = "".join(f'<a class="tab{" on" if k == active else ""}" href="{h}">{n}</a>'
                for h, n, k in tabs)
    return (f'<div class="top"><div class="top-in"><span class="brand">台灣輿情雷達</span>'
            f'<nav class="tabs">{t}</nav><span class="upd">更新：{updated:%Y-%m-%d %H:%M}（台灣時間）</span>'
            f'</div></div>')


def _status(status: dict) -> str:
    out = []
    for name, st in status.items():
        ok = st == "ok"
        label = "正常" if ok else E(st)
        out.append(f'<span class="st {"ok" if ok else "bad"}" title="{E(st)}">{E(name)}：<b>{label if ok else "⚠"}</b>'
                   + ("" if ok else f' {label[:40]}') + "</span>")
    return '<div class="status">' + "".join(out) + "</div>"


def _page(title: str, body: str, active: str, updated: dt.datetime, script: str = "") -> str:
    return f"""<!DOCTYPE html>
<html lang="zh-TW"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(title)}</title><style>{CSS}</style></head>
<body>{_top(active, updated)}<div class="wrap">{body}
<div class="foot">資料來源：Google Trends、Google 新聞、Threads、PTT。每日 07:30／10:00／12:30／15:30／18:30／22:00 自動更新。<br>
「需留意」是依關鍵字（如爭議、陳情、違法、過勞）自動標示，僅供初步篩選，請以原文判讀。</div>
</div>{script}</body></html>"""


# ------------------------------------------------------------------
def render_hot(d: dict, updated: dt.datetime) -> str:
    trends = ""
    for i, t in enumerate(d["trends"], 1):
        subs = "".join(
            f'<div class="sub"><a href="{safe_url(n["url"])}" target="_blank" rel="noopener">{E(n["title"])}</a>'
            f' · {E(n["source"])}</div>' for n in t["news"][:1])
        trends += (f'<div class="card trend"><span class="rank">{i}</span><div class="trend-body">'
                   f'<div class="trend-title">{E(t["title"])}</div>{subs}</div>'
                   f'<span class="traffic">🔍 {E(t["traffic"])}</span></div>')
    trends = trends or '<div class="empty">這次沒有取得熱搜資料</div>'

    news = "".join(
        f'<div class="card"><a class="link" href="{safe_url(n["url"])}" target="_blank" rel="noopener">{E(n["title"])}</a>'
        f'<div class="meta"><span class="tag">{E(n["source"])}</span><span>{fmt_time(n["time"])}</span></div></div>'
        for n in d["news"]) or '<div class="empty">這次沒有取得頭條</div>'

    if d["threads"]:
        th = "".join(
            f'<div class="card"><div class="meta" style="margin:0 0 4px"><span class="src threads">Threads</span>'
            f'<b style="color:var(--text)">@{E(p["user"])}</b><span>{fmt_time(p["time"])}</span></div>'
            f'<a class="link" href="{safe_url(p["url"])}" target="_blank" rel="noopener">{E(p["text"][:140])}'
            f'{"…" if len(p["text"]) > 140 else ""}</a>'
            f'<div class="meta">❤️ {p["likes"]:,}　💬 {p["replies"]:,}　🔁 {p["reposts"]:,}</div></div>'
            for p in d["threads"])
    else:
        th = ('<div class="notice">Threads 這次沒有抓到貼文（GitHub 機房 IP 常被 Meta 擋），'
              '先改列「新聞報導中的 Threads 熱議」。</div>')
        th += "".join(
            f'<div class="card"><a class="link" href="{safe_url(n["url"])}" target="_blank" rel="noopener">{E(n["title"])}</a>'
            f'<div class="meta"><span class="tag">{E(n["source"])}</span><span>{fmt_time(n["time"])}</span></div></div>'
            for n in d["threads_fallback"]) or '<div class="empty">暫無資料</div>'

    body = (_status(d["status"])
            + '<div class="grid"><div>'
            + '<h2>🔍 今日搜尋暴增 <small>Google Trends</small></h2>' + trends
            + '<h2>📰 焦點頭條 <small>Google 新聞</small></h2>' + news
            + '</div><div><h2>🧵 Threads 熱門串 <small>依互動熱度排序</small></h2>' + th
            + '</div></div>')
    return _page("熱門話題｜台灣輿情雷達", body, "hot", updated)


# ------------------------------------------------------------------
def render_labor(d: dict, updated: dt.datetime) -> str:
    items = d["items"]
    groups = list(dict.fromkeys(k["group"] for k in d["keywords"]))
    n_new = sum(1 for x in items if x["new"])
    n_warn = sum(1 for x in items if x["alerts"])
    n_local = sum(1 for x in items if x["local"])
    by_kind = Counter(x["kind"] for x in items)

    kpis = (f'<div class="kpis">'
            f'<div class="kpi"><div class="n">{len(items)}</div><div class="l">總則數　新聞 {by_kind["news"]}・Threads {by_kind["threads"]}・PTT {by_kind["ptt"]}</div></div>'
            f'<div class="kpi new"><div class="n">{n_new}</div><div class="l">上次更新後新出現</div></div>'
            f'<div class="kpi warn"><div class="n">{n_warn}</div><div class="l">需留意（含負面字眼）</div></div>'
            f'<div class="kpi local"><div class="n">{n_local}</div><div class="l">提到桃竹苗地區</div></div></div>')

    kw_count = Counter(k for x in items for k in x["keywords"])
    top = kw_count.most_common(12)
    mx = max([c for _, c in top] or [1])
    bars = "".join(
        f'<div class="bar" data-kw="{E(k)}" title="點一下只看「{E(k)}」"><span class="bl">{E(k)}</span>'
        f'<span class="bt"><i style="width:{c / mx * 100:.0f}%"></i></span><span class="bn">{c}</span></div>'
        for k, c in top) or '<div class="empty">尚無資料</div>'

    warn_items, seen_t = [], set()
    for x in sorted((x for x in items if x["alerts"]), key=lambda x: (x["new"], x["heat"]), reverse=True):
        k = re.sub(r"^(re|fw)\s*:\s*", "", x["title"], flags=re.I)[:30]
        if k not in seen_t:
            seen_t.add(k)
            warn_items.append(x)
    warn_html = "".join(
        f'<div class="card"><a class="link" href="{safe_url(x["url"])}" target="_blank" rel="noopener">{E(x["title"][:80])}</a>'
        f'<div class="meta"><span class="src {x["kind"]}">{_kind(x["kind"])}</span><span>{E(x["source"])}</span>'
        f'<span class="tag warn">{E("、".join(x["alerts"][:3]))}</span></div></div>'
        for x in warn_items[:5]) or '<div class="card empty">目前沒有含負面字眼的內容 👍</div>'

    chips_g = '<button class="chip on" data-g="">全部</button>' + "".join(
        f'<button class="chip" data-g="{E(g)}">{E(g)}</button>' for g in groups)
    chips_s = ('<button class="chip on" data-s="">全部</button>'
               '<button class="chip" data-s="news">新聞</button>'
               '<button class="chip" data-s="threads">Threads</button>'
               '<button class="chip" data-s="ptt">PTT</button>')

    feed = "".join(_item(x) for x in items) or '<div class="empty">這次沒有蒐集到內容</div>'

    body = (_status(d["status"]) + kpis
            + '<div class="two"><div><h2>📊 關鍵字聲量 <small>則數，點選可篩選</small></h2>'
            + f'<div class="bars">{bars}</div></div>'
            + f'<div><h2>⚠️ 需留意 <small>前 5 則，完整清單請用下方「需留意」篩選</small></h2>{warn_html}</div></div>'
            + '<h2>📋 輿情清單</h2>'
            + '<div class="filters">'
            + f'<div class="row"><span class="lab">分類</span>{chips_g}</div>'
            + f'<div class="row"><span class="lab">來源</span>{chips_s}'
            + '<span class="lab" style="margin-left:10px">只看</span>'
            + '<button class="chip" data-t="new">🆕 新出現</button>'
            + '<button class="chip" data-t="warn">⚠️ 需留意</button>'
            + '<button class="chip" data-t="local">📍 桃竹苗</button></div>'
            + '<div class="row"><input type="search" id="q" placeholder="搜尋標題或關鍵字…">'
            + '<select id="sort"><option value="time">依時間</option><option value="heat">依熱度</option></select>'
            + '<button class="btn ghost" id="reset">清除篩選</button>'
            + '<button class="btn" id="copy">複製清單</button></div></div>'
            + f'<div class="count" id="count"></div><div id="feed">{feed}</div>')
    return _page("勞動部輿情｜台灣輿情雷達", body, "labor", updated, LABOR_JS)


def _kind(k: str) -> str:
    return {"news": "新聞", "threads": "Threads", "ptt": "PTT"}[k]


def _item(x: dict) -> str:
    tags = "".join(f'<span class="tag">{E(k)}</span>' for k in x["keywords"][:4])
    flags = ""
    if x["new"]:
        flags += '<span class="tag new">NEW</span>'
    if x["alerts"]:
        flags += f'<span class="tag warn">⚠ {E("、".join(x["alerts"][:3]))}</span>'
    if x["local"]:
        flags += '<span class="tag local">📍 桃竹苗</span>'
    ts = x["time"].timestamp() if x["time"] else 0
    title = x["title"] if len(x["title"]) <= 160 else x["title"][:160] + "…"
    attrs = (f'data-kind="{x["kind"]}" data-groups="{E("|".join(x["groups"]))}" '
             f'data-kws="{E("|".join(x["keywords"]))}" data-new="{int(x["new"])}" '
             f'data-warn="{int(bool(x["alerts"]))}" data-local="{int(x["local"])}" '
             f'data-time="{ts:.0f}" data-heat="{x["heat"]}" data-src="{E(x["source"])}" '
             f'data-url="{safe_url(x["url"])}"')
    return (f'<div class="item{" is-warn" if x["alerts"] else ""}" {attrs}>'
            f'<div class="head"><span class="src {x["kind"]}">{_kind(x["kind"])}</span>'
            f'<a class="link" href="{safe_url(x["url"])}" target="_blank" rel="noopener">{E(title)}</a></div>'
            f'<div class="meta"><span>{E(x["source"])}</span><span>{fmt_time(x["time"], x.get("date_only", False))}</span>'
            + (f'<span>{E(x["metric"])}</span>' if x["metric"] else "")
            + f'{flags}{tags}</div></div>')


LABOR_JS = """<script>
(function(){
  var st={g:'',s:'',t:{},q:'',kw:''};
  var feed=document.getElementById('feed');
  var items=[].slice.call(feed.querySelectorAll('.item'));
  function chipGroup(attr){
    document.querySelectorAll('[data-'+attr+']').forEach(function(b){
      b.addEventListener('click',function(){
        document.querySelectorAll('[data-'+attr+']').forEach(function(x){x.classList.remove('on')});
        b.classList.add('on'); st[attr]=b.getAttribute('data-'+attr); st.kw=''; apply();
      });
    });
  }
  chipGroup('g'); chipGroup('s');
  document.querySelectorAll('[data-t]').forEach(function(b){
    b.addEventListener('click',function(){
      var k=b.getAttribute('data-t'); st.t[k]=!st.t[k]; b.classList.toggle('on',st.t[k]); apply();
    });
  });
  document.querySelectorAll('.bar[data-kw]').forEach(function(b){
    b.addEventListener('click',function(){
      document.getElementById('reset').click(); st.kw=b.getAttribute('data-kw'); document.getElementById('q').value=st.kw; st.q=st.kw.toLowerCase(); apply();
      document.querySelector('.filters').scrollIntoView({behavior:'smooth'});
    });
  });
  document.getElementById('q').addEventListener('input',function(e){st.q=e.target.value.trim().toLowerCase();apply();});
  document.getElementById('sort').addEventListener('change',function(e){
    var k=e.target.value==='heat'?'heat':'time';
    items.sort(function(a,b){return parseFloat(b.dataset[k])-parseFloat(a.dataset[k])});
    items.forEach(function(i){feed.appendChild(i)}); apply();
  });
  function visible(){return items.filter(function(i){return i.style.display!=='none'})}
  function apply(){
    var n=0;
    items.forEach(function(i){
      var d=i.dataset, ok=true;
      if(st.g && d.groups.split('|').indexOf(st.g)<0) ok=false;
      if(st.s && d.kind!==st.s) ok=false;
      if(st.t.new && d.new!=='1') ok=false;
      if(st.t.warn && d.warn!=='1') ok=false;
      if(st.t.local && d.local!=='1') ok=false;
      if(st.q && (i.textContent+' '+d.kws).toLowerCase().indexOf(st.q)<0) ok=false;
      i.style.display=ok?'':'none'; if(ok) n++;
    });
    var act=[];
    if(st.g) act.push('分類：'+st.g);
    if(st.s) act.push('來源：'+{news:'新聞',threads:'Threads',ptt:'PTT'}[st.s]);
    if(st.t.new) act.push('新出現'); if(st.t.warn) act.push('需留意'); if(st.t.local) act.push('桃竹苗');
    if(st.q) act.push('搜尋「'+st.q+'」');
    var c=document.getElementById('count');
    c.innerHTML='顯示 <b>'+n+'</b> / '+items.length+' 則'+(act.length?'　｜　目前條件：'+act.map(function(a){return '<b>'+a.replace(/</g,'&lt;')+'</b>'}).join(' ＋ '):'');
  }
  document.getElementById('reset').addEventListener('click',function(){
    st={g:'',s:'',t:{},q:'',kw:''}; document.getElementById('q').value='';
    document.querySelectorAll('[data-g],[data-s]').forEach(function(x){x.classList.toggle('on',x.getAttribute('data-g')===''||x.getAttribute('data-s')==='')});
    document.querySelectorAll('[data-t]').forEach(function(x){x.classList.remove('on')}); apply();
  });
  document.getElementById('copy').addEventListener('click',function(){
    var lines=visible().map(function(i,idx){
      var a=i.querySelector('.link');
      return (idx+1)+'. 【'+i.querySelector('.src').textContent+'｜'+i.dataset.src+'】'+a.textContent.trim()+'\\n   '+a.href;
    });
    var txt=lines.join('\\n'); var b=this;
    function done(){b.textContent='已複製 '+lines.length+' 則';setTimeout(function(){b.textContent='複製清單'},1800)}
    if(navigator.clipboard){navigator.clipboard.writeText(txt).then(done,function(){fallback(txt);done()})}else{fallback(txt);done()}
  });
  function fallback(t){var ta=document.createElement('textarea');ta.value=t;document.body.appendChild(ta);ta.select();
    try{document.execCommand('copy')}catch(e){} document.body.removeChild(ta)}
  apply();
})();
</script>"""


def write_pages(hot: dict, labor: dict, updated: dt.datetime, out_dir: str) -> None:
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(render_hot(hot, updated))
    with open(os.path.join(out_dir, "labor.html"), "w", encoding="utf-8") as f:
        f.write(render_labor(labor, updated))
    print(f"[{updated:%Y-%m-%d %H:%M}] 已輸出 index.html、labor.html")
