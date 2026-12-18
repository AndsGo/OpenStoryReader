from pathlib import Path
from importlib.metadata import version
import ctypes, hashlib, json, os, webbrowser, time
from urllib.request import build_opener, ProxyHandler

url = "http://127.0.0.1:8770/"
os.environ.pop("OSR_LIBRARY_ID", None)
home = Path(os.environ["LOCALAPPDATA"]) / "OpenStoryReader"
control = home
config = home / "family" / "library.json"
port = int(url.split(":")[-1].strip("/"))
library = Path(json.loads(config.read_text(encoding="utf8"))) if config.exists() else None
scope = hashlib.sha256(
    ("demo" if library is None else str(library.resolve())).encode()
).hexdigest()[:24]


def existing():
    try:
        with build_opener(ProxyHandler({})).open(url + "library", timeout=3) as reply:
            info = json.load(reply)
        return info.get("scope") == scope
    except Exception:
        return False


def read():
    ctypes.windll.kernel32.CreateMutexW.restype = ctypes.c_void_p
    mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\OpenStoryReader_" + str(port))
    running = ctypes.windll.kernel32.GetLastError() == 183
    if (control / "pending").exists() or (control / "pause").exists():
        print("升级尚未完成，请运行 Update.cmd。")
        return
    if existing():
        webbrowser.open(url)
        return
    if running:
        print("Already running / 阅读器已启动，正在加载或已切换书库。请查看原启动窗口。")
        return
    if library is not None and not (library / "books").is_dir():
        raise SystemExit("找不到书库，请检查书库路径。")
    from openstoryreader.http import create_server

    print("OpenStoryReader v" + version("openstoryreader") + "   |   本机阅读")
    print(library or "Demo")
    print("正在校验绘本和朗读，约需一分钟。完成后将自动打开浏览器，请勿关闭窗口。", flush=True)
    with create_server(library, port, config=config) as reader:
        print(f"已加载 {len(reader.books):,} 本绘本   {url}", flush=True)
        print("阅读期间可最小化本窗口。确认学习记录已同步后，按 Ctrl+C 停止。", flush=True)
        reader.daemon_threads = False
        reader.timeout = 0.5
        webbrowser.open(url)
        while not (control / "pause").exists():
            reader.handle_request()
    # Wait for active imports, model downloads and alignment to finish before exiting.
    while reader.job.get("running") or getattr(reader, "download", {}).get("running"):
        time.sleep(0.5)


if __name__ == "__main__":
    try:
        read()
    except KeyboardInterrupt:
        pass
