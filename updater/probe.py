"""Run with the installed interpreter. Only the copied databases may be opened."""

import json, sys, sqlite3, threading
from pathlib import Path
from contextlib import closing
from urllib.request import build_opener, ProxyHandler, Request
from importlib.metadata import version

sys.path.insert(0, str(Path(__file__).resolve().parent))
from start import scope
from openstoryreader.http import create_server

scratch = Path(sys.argv[1]).resolve()
expected = sys.argv[2]
if version("openstoryreader") != expected:
    raise RuntimeError("版本或书库路径错误")
with create_server(config=scratch / "library.json") as server:
    library = server.root
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    client = build_opener(ProxyHandler({}))

    def get(path, **kwargs):
        with client.open(Request(base + path, **kwargs), timeout=20) as r:
            return r.read()

    ids = {
        p.parent.name
        for p in (library / "books").glob("*/book.json")
        if not p.parent.name.startswith(".")
    }
    if ids != {b["id"] for b in json.loads(get("/catalog"))}:
        raise RuntimeError("书目没有全部加载")
    if json.loads(get("/library"))[
        "scope"
    ] != scope or f"OpenStoryReader {expected}".encode() not in get("/"):
        raise RuntimeError("书库标识或网页版本不符")
    count = 0
    for key, b in server.books.items():
        folder = library / "books" / key
        cues = folder / "page-cues.json"
        if cues.exists():
            points = json.loads(cues.read_text("utf-8-sig"))["cues"]
            if any(points.get(route) != t for route, t in b["readingPages"]):
                raise RuntimeError("翻页时间不符")
            count += sum(t is not None for _, t in b["readingPages"])
        if (folder / "narration.mp3").exists() and not b["audio"]:
            raise RuntimeError("音轨未加载")
    key = next((k for k, b in server.books.items() if b["audio"]), None)
    if key:
        with (library / "books" / key / "narration.mp3").open("rb") as f:
            if get("/book/" + key + "/audio", headers={"Range": "bytes=0-511"}) != f.read(512):
                raise RuntimeError("音轨请求失败")
    children = set()
    if (scratch / "learning.sqlite3").exists():
        with closing(sqlite3.connect(scratch / "learning.sqlite3")) as db:
            children = {r[0] for r in db.execute("select id from profiles where scope=?", (scope,))}
    result = json.loads(
        get(
            "/learning",
            data=json.dumps(dict(scope=scope, action="load")).encode(),
            headers={"Origin": base, "X-Reader": "learning", "Content-Type": "application/json"},
        )
    )
    if children and children != {c["id"] for c in result["children"]}:
        raise RuntimeError("家庭档案不符")
    server.shutdown()
print(f"网页及家庭同步通过，{len(ids)} 本，{count} 个时间点。", flush=True)
