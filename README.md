# 台灣輿情雷達（tw-news-daily）

每天 07:30／10:00／12:30／15:30／18:30／22:00 由 GitHub Actions 自動更新兩頁：

| 頁面 | 內容 |
|---|---|
| `index.html` 🔥 熱門話題 | Google Trends 熱搜、Google 新聞頭條、Threads 熱門串 |
| `labor.html` 🏛️ 勞動部輿情 | 依 `keywords.txt` 蒐集 Google 新聞、Threads、PTT（薪水版／八卦版／科技業版） |

## 要改關鍵字
只要編輯 `keywords.txt`（格式說明寫在檔案最上面），存檔後下一次排程就會套用。
- `|` 同義詞、空格代表兩個詞都要出現、`*` 開頭代表也去 Threads 和 PTT 搜尋
- 不想看到的廣告／詐騙字眼加到 `blocklist.txt`

## 檔案
- `scraper.py` 主程式（上方有可調整的設定：天數、PTT 看板等）
- `sources.py` 各資料來源的抓取
- `render.py` 網頁版面
- `data/seen.json` 記錄已看過的內容，用來標示「NEW」

只用 Python 標準函式庫，不需要安裝套件。本機測試：`python scraper.py`
