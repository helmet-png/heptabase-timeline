# Heptabase Timeline

A local companion tool that renders your [Heptabase](https://heptabase.com) cards
on a real horizontal timeline — one card per row, spanning from its creation
time to its last-edited time — so you can see how cards relate and evolve over
time. Not affiliated with or endorsed by Heptabase.

> 繁體中文說明請見下方 [中文說明](#中文說明)。

## Why

Heptabase's own Card Library and Journal view sort cards by time, but as a flat
list — there's no view that plots a chosen set of cards on a shared timeline
with visible relationships between them. This tool fills that gap using
Heptabase's official (if undocumented) local CLI.

## Features

- **Timeline** — one row per card, a line from creation to last-edited time.
  Pick cards by tag, whiteboard, or title search. Optionally draws arrows for
  card-to-card references found inside the note content. Scroll/drag to pan,
  Ctrl+wheel to zoom, click a card to preview its text and jump straight into
  the Heptabase app via a `heptabase://card/…` deep link.
- **Recent activity** — every card created or edited in the last N days,
  grouped by day, annotated with which tags/whiteboards it belongs to.
- **Growth trend** — cumulative card-count line charts per tag or whiteboard.
  A parent whiteboard/tag's count includes all of its nested children and
  grandchildren. Click a line (or its legend) to drill into that
  whiteboard's/tag's direct children as their own lines, with breadcrumb
  navigation and a back button.

All three modes share the same tag/whiteboard/search picker on the left, and
selecting a parent group always includes its full descendant tree.

## Requirements

- Windows, with the [Heptabase](https://heptabase.com) desktop app installed
  and **running** (this tool shells out to its bundled local CLI)
- Python 3.9+ — pure standard library, no `pip install` needed

## Run

```bash
python server.py
```

Then open <http://localhost:8833> in your browser. On Windows you can also
double-click `launch_timeline.vbs` to start the server hidden (no terminal
window) and open the browser automatically.

The first load builds a tag/whiteboard → card index in the background (one
CLI call per tag and per whiteboard, run in parallel) — this can take up to a
minute on a large workspace, then it's cached to `index_cache.json`. Use the
"重新整理 / Refresh" button after you add or move cards in Heptabase.

## How it works

The server shells out to Heptabase's bundled CLI
(`%USERPROFILE%\.heptabase\bin\heptabase.cmd`, or set `HEPTA_CLI_PATH` to
point elsewhere) to list cards, tags, and whiteboards, and to read note
content for reference-link parsing. It never writes to your Heptabase data.
The "open in Heptabase" button uses the app's `heptabase://card/{id}` deep
link, discovered by inspecting the desktop app — it isn't publicly documented
and may change in a future Heptabase release.

## License

Released under the [MIT License](LICENSE).

---

## 中文說明

一個本機伴侶工具，把 [Heptabase](https://heptabase.com) 的卡片畫在真正的橫向時間
軸上——一卡一列，從建立時間延伸到最後編輯時間——方便看出卡片之間的先後關係與演變。
與 Heptabase 官方無關，非其出品。

### 為什麼做這個

Heptabase 內建的 Card Library 和 Journal view 雖然能依時間排序，但都是平面清單，
沒有能把「自選的一批卡」畫在同一條時間軸上、看出彼此關係的視圖。這個工具靠
Heptabase 官方（雖未公開文件）提供的本機 CLI 補上這塊。

### 功能

- **時間軸**：一卡一列，線段從建立延伸到最後編輯時間。可依標籤、白板或標題搜尋
  挑卡，選擇性畫出內文中卡片互相引用的箭頭連線。可拖曳平移、Ctrl+滾輪縮放，點卡
  片可預覽內文，並透過 `heptabase://card/…` 深度連結直接跳回 Heptabase App。
- **近期活動**：列出最近 N 天內新增或編輯的所有卡片，依日期分組，並標註所屬的標
  籤／白板。
- **增長趨勢**：畫出各標籤／白板的卡片數累計折線。父白板／父標籤的計數會包含所有
  子孫層的卡片。點折線或圖例可下鑽只看該白板／標籤的直接子層，附麵包屑導覽與上一
  頁按鈕。

三種模式共用左側的標籤／白板／搜尋挑卡欄，勾選父層一律含所有子孫層卡片。

### 需求

- Windows，需安裝並**開啟** [Heptabase](https://heptabase.com) 桌面版（本工具會呼
  叫其內建的本機 CLI）
- Python 3.9+，純標準庫，無需安裝套件

### 執行

```bash
python server.py
```

開啟 <http://localhost:8833>。Windows 亦可雙擊 `launch_timeline.vbs` 隱藏啟動並自
動開啟瀏覽器。

首次載入會在背景建立標籤／白板 → 卡片的索引（平行呼叫 CLI，卡片庫較大時最久約一分
鐘），之後存快取於 `index_cache.json`。在 Heptabase 新增或搬動卡片後，按「重新整
理」重建索引。

### 原理

伺服器呼叫 Heptabase 內建的 CLI（`%USERPROFILE%\.heptabase\bin\heptabase.cmd`，可用
環境變數 `HEPTA_CLI_PATH` 指定其他路徑）列出卡片／標籤／白板，並讀取卡片內容解析引
用連結，全程不寫入你的 Heptabase 資料。「在 Heptabase 開啟」按鈕使用的
`heptabase://card/{id}` 深度連結，是從桌面版程式檔案中觀察到的，並非官方公開文件，
未來版本可能改變。
