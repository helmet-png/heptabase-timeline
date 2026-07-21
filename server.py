"""Heptabase 卡片時間軸 — 本地伺服器
代理 Heptabase CLI，提供卡片清單/標籤/白板/引用連結解析給前端時間軸。
啟動：py server.py → http://localhost:8833
"""
import json
import os
import re
import subprocess
import sys
import threading
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HB = os.environ.get("HEPTA_CLI_PATH") or str(
    Path(os.environ["USERPROFILE"]) / ".heptabase" / "bin" / "heptabase.cmd")
PORT = int(os.environ.get("HEPTA_TIMELINE_PORT", "8833"))
BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))

# content 是字串化 JSON，引號會跳脫成 \"cardId\"
CARDID_RE = re.compile(r'cardId\\?"\s*:\s*\\?"([0-9a-fA-F-]{36})')
UUID_RE = re.compile(r'^[0-9a-fA-F-]{36}$')

_cards_cache = None
_cards_lock = threading.Lock()
_links_cache = {}  # card id -> list of target ids
_index_cache = None
_index_lock = threading.Lock()
INDEX_FILE = Path(__file__).resolve().parent / "index_cache.json"


def log(*a):
    # pythonw 下 stdout 為 None，不能寫
    if sys.stdout:
        try:
            print(*a, flush=True)
        except Exception:
            pass


def hb(*args):
    """執行 Heptabase CLI，回傳 (parsed_json, raw_stdout)。"""
    p = subprocess.run(["cmd.exe", "/c", HB, *args], capture_output=True,
                        creationflags=subprocess.CREATE_NO_WINDOW)
    out = p.stdout.decode("utf-8", "replace")
    if p.returncode != 0:
        msg = out.strip() or p.stderr.decode("utf-8", "replace").strip()
        raise RuntimeError(msg[:500] or "heptabase CLI failed")
    return json.loads(out), out


def fetch_all_cards():
    cards, offset = [], 0
    while True:
        data, _ = hb("card", "list", "--limit", "100", "--offset", str(offset))
        batch = data.get("results", [])
        cards.extend(batch)
        offset += len(batch)
        if not batch or offset >= data.get("total", 0):
            break
    return cards


def get_cards(refresh=False):
    global _cards_cache
    with _cards_lock:
        if _cards_cache is None or refresh:
            log(f"讀取全部卡片…")
            _cards_cache = fetch_all_cards()
            log(f"共 {len(_cards_cache)} 張")
        return _cards_cache


def fetch_all_whiteboards():
    wbs, offset = [], 0
    while True:
        data, _ = hb("whiteboard", "list", "--limit", "100", "--offset", str(offset))
        batch = data.get("whiteboards", [])
        wbs.extend(batch)
        offset += len(batch)
        if not batch or offset >= data.get("total", len(wbs)):
            break
    return wbs


def build_index():
    """標籤/白板 → 卡片 id 的完整索引（52+71 次 CLI 呼叫，平行 8）。"""
    import datetime
    tags = hb("tag", "list")[0].get("tags", [])
    wbs = fetch_all_whiteboards()
    log(f"建立索引：{len(tags)} 標籤 + {len(wbs)} 白板…")

    def tag_job(t):
        try:
            d, _ = hb("tag", "cards", t["id"])
            return [c["id"] for c in d.get("cards", [])]
        except Exception:
            return []

    def wb_job(w):
        try:
            d, _ = hb("whiteboard", "cards", w["id"])
            return [c["cardId"] for c in d.get("cards", [])]
        except Exception:
            return []

    with ThreadPoolExecutor(max_workers=8) as ex:
        tag_ids = list(ex.map(tag_job, tags))
        wb_ids = list(ex.map(wb_job, wbs))
    idx = {
        "builtAt": datetime.datetime.now().isoformat(timespec="seconds"),
        "tags": [{"id": t["id"], "name": t["name"],
                  "parent": t.get("parentTagId"), "cardIds": ids}
                 for t, ids in zip(tags, tag_ids)],
        "whiteboards": [{"id": w["id"], "name": w["name"],
                         "parent": w.get("parentWhiteboardId"), "cardIds": ids}
                        for w, ids in zip(wbs, wb_ids)],
    }
    log(f"索引完成（{idx['builtAt']}）")
    return idx


def get_index(refresh=False):
    global _index_cache
    with _index_lock:
        if _index_cache is None and not refresh and INDEX_FILE.exists():
            try:
                _index_cache = json.loads(INDEX_FILE.read_text(encoding="utf-8"))
            except Exception:
                _index_cache = None
        if _index_cache is None or refresh:
            _index_cache = build_index()
            try:
                INDEX_FILE.write_text(json.dumps(_index_cache, ensure_ascii=False),
                                      encoding="utf-8")
            except Exception:
                pass
        return _index_cache


def links_for(card_id):
    """讀一張 note 卡，抽出內文引用的 cardId 清單。失敗（非 note 等）回空。"""
    if card_id in _links_cache:
        return _links_cache[card_id]
    try:
        _, raw = hb("note", "read", card_id)
        targets = [t for t in dict.fromkeys(CARDID_RE.findall(raw)) if t != card_id]
    except Exception:
        targets = []
    _links_cache[card_id] = targets
    return targets


def extract_text(node, out):
    if isinstance(node, dict):
        if isinstance(node.get("text"), str):
            out.append(node["text"])
        for v in node.values():
            extract_text(v, out)
    elif isinstance(node, list):
        for v in node:
            extract_text(v, out)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _json(self, obj, status=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _err(self, e):
        self._json({"error": str(e)}, 500)

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        try:
            if u.path == "/":
                body = (BASE_DIR / "index.html").read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif u.path == "/api/cards":
                cards = get_cards(refresh="refresh" in q)
                self._json({"cards": cards, "total": len(cards)})
            elif u.path == "/api/tags":
                data, _ = hb("tag", "list")
                self._json(data)
            elif u.path == "/api/tag-cards":
                data, _ = hb("tag", "cards", q["id"][0])
                self._json(data)
            elif u.path == "/api/whiteboards":
                data, _ = hb("whiteboard", "list", "--limit", "100")
                self._json(data)
            elif u.path == "/api/whiteboard-cards":
                data, _ = hb("whiteboard", "cards", q["id"][0])
                self._json(data)
            elif u.path == "/api/index":
                self._json(get_index(refresh="refresh" in q))
            elif u.path == "/api/open":
                cid = q["id"][0]
                if not UUID_RE.match(cid):
                    raise ValueError("bad id")
                os.startfile(f"heptabase://card/{cid}")
                self._json({"ok": True})
            elif u.path == "/api/preview":
                data, _ = hb("note", "read", q["id"][0])
                content = data.get("content")
                if isinstance(content, str):
                    try:
                        content = json.loads(content)
                    except Exception:
                        content = None
                texts = []
                extract_text(content, texts)
                text = "\n".join(t for t in texts if t.strip())
                self._json({"id": data.get("id"), "title": data.get("title"),
                            "text": text[:2000]})
            else:
                self._json({"error": "not found"}, 404)
        except BrokenPipeError:
            pass
        except Exception as e:
            self._err(e)

    def do_POST(self):
        u = urlparse(self.path)
        try:
            n = int(self.headers.get("Content-Length", 0))
            payload = json.loads(self.rfile.read(n) or b"{}")
            if u.path == "/api/links":
                ids = [i for i in payload.get("ids", []) if isinstance(i, str)][:500]
                with ThreadPoolExecutor(max_workers=8) as ex:
                    results = list(ex.map(links_for, ids))
                self._json({"links": {i: t for i, t in zip(ids, results) if t}})
            else:
                self._json({"error": "not found"}, 404)
        except Exception as e:
            self._err(e)


class Server(ThreadingHTTPServer):
    allow_reuse_address = False  # 防止重複實例雙綁定同埠（Windows）
    daemon_threads = True


def main():
    try:
        srv = Server(("127.0.0.1", PORT), Handler)
    except OSError:
        # 已有實例在跑：直接開瀏覽器後退出
        webbrowser.open(f"http://localhost:{PORT}")
        return
    log(f"Heptabase 時間軸 → http://localhost:{PORT}")
    if os.environ.get("HEPTA_TIMELINE_OPEN") == "1":
        threading.Timer(0.8, webbrowser.open, [f"http://localhost:{PORT}"]).start()
    # 背景預載卡片清單
    threading.Thread(target=get_cards, daemon=True).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
