"""Local Windows updater. Run with the system Python, never the runtime being replaced."""

from pathlib import Path
from urllib.request import Request, urlopen
from zipfile import ZipFile
from contextlib import closing
from datetime import datetime
from tempfile import TemporaryDirectory
import hashlib, json, os, re, shutil, sqlite3, subprocess, sys, time, tomllib

HERE = Path(__file__).resolve().parent
HOME = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "OpenStoryReader"
APP = HOME / "runtime"
DATA = HOME / "family"
BACKUPS = HOME / "backups"
PY = APP / "venv/Scripts/python.exe"
PENDING = HOME / "pending"
PAUSE = HOME / "pause"
REPO = "AndsGo/OpenStoryReader"
API = f"https://api.github.com/repos/{REPO}/releases/latest"


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def run(*cmd, cwd=HOME, timeout=600):
    subprocess.run(cmd, cwd=cwd, check=True, timeout=timeout)


def installed():
    return subprocess.check_output(
        [
            PY,
            "-I",
            "-c",
            "from importlib.metadata import version;print(version('openstoryreader'))",
        ],
        text=True,
        timeout=30,
    ).strip()


def number(v):
    require(re.fullmatch(r"\d+\.\d+\.\d+", v), "无法识别版本号")
    return tuple(map(int, v.split(".")))


def fetch(url, limit):
    with urlopen(
        Request(url, headers={"User-Agent": "OpenStoryReader-Local-Updater"}), timeout=45
    ) as response:
        require(response.url.startswith("https://"), "下载地址无效")
        data = response.read(limit + 1)
        require(len(data) <= limit, "文件过大，请手动复核")
        return data


def latest():
    release = json.loads(fetch(API, 2_000_000))
    tag = release["tag_name"]
    require(
        not release["draft"] and not release["prerelease"] and tag.startswith("v"), "不是正式版"
    )
    number(tag[1:])
    return tag[1:], {a["name"]: a for a in release["assets"]}


def prepare(tmp, ver, assets):
    def asset(name, limit):
        info = assets[name]
        url = f"https://github.com/{REPO}/releases/download/v{ver}/{name}"
        require(info["browser_download_url"] == url, "发布地址不符")
        data = fetch(url, limit)
        require(
            len(data) == info["size"]
            and info["digest"] == "sha256:" + hashlib.sha256(data).hexdigest(),
            "GitHub 摘要不符",
        )
        return data

    sums = asset("SHA256SUMS", 65536).decode()
    raw = asset("source.zip", 100_000_000)
    require(hashlib.sha256(raw).hexdigest() + "  source.zip" in sums.splitlines(), "源码校验失败")
    src = tmp / "source"
    archive = tmp / "source.zip"
    archive.write_bytes(raw)
    with ZipFile(archive) as z:
        require(sum(i.file_size for i in z.infolist()) < 500_000_000, "解压体积过大")
        for n in z.namelist():
            require(
                "\\" not in n
                and ":" not in n
                and not n.startswith("/")
                and ".." not in n.split("/"),
                "压缩包路径异常",
            )
        z.extractall(src)
    meta = tomllib.loads((src / "pyproject.toml").read_text(encoding="utf8"))["project"]
    require(meta["name"] == "openstoryreader" and meta["version"] == ver, "包名或版本不符")
    build(tmp)


def build(tmp):
    src = tmp / "source"
    run(sys.executable, "-I", "-X", "utf8", "packaging/prepare.py", "--public-source", cwd=src)
    run(sys.executable, "-I", "-m", "venv", tmp / "venv")
    run(
        tmp / "venv/Scripts/python.exe",
        "-I",
        "-m",
        "pip",
        "--disable-pip-version-check",
        "wheel",
        "--wheel-dir",
        tmp / "wheels",
        "-r",
        "packaging/runtime.txt",
        ".[ocr]",
        cwd=src,
    )


def integrity(folder):
    for name in ("learning.sqlite3", "access.sqlite3"):
        if not (folder / name).exists():
            continue
        with closing(sqlite3.connect((folder / name).as_uri() + "?mode=ro", uri=True)) as db:
            require(
                db.execute("pragma integrity_check").fetchall() == [("ok",)], "数据库完整性检查失败"
            )


def backup(old):
    dest = BACKUPS / ("update-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    dest.mkdir(parents=True)
    sid = subprocess.check_output(
        [Path(os.environ["SystemRoot"]) / "System32/whoami.exe", "/user", "/fo", "csv", "/nh"]
    ).decode("ascii", "ignore")
    sid = re.search(r"S-1-[\d-]+", sid)[0]
    run(
        Path(os.environ["SystemRoot"]) / "System32/icacls.exe",
        dest,
        "/inheritance:r",
        "/grant:r",
        f"*{sid}:(OI)(CI)F",
        "*S-1-5-18:(OI)(CI)F",
        "*S-1-5-32-544:(OI)(CI)F",
    )
    for root in (APP, DATA):
        require(
            not any(p.is_symlink() or p.is_junction() for p in [root, *root.rglob("*")]),
            "发现外部链接，停止升级",
        )
        archive = shutil.make_archive(str(dest / root.name), "zip", root)
        with ZipFile(archive) as z:
            require(
                z.testzip() is None
                and all(
                    z.read(n) == (root / n).read_bytes()
                    for n in z.namelist()
                    if not n.endswith("/")
                ),
                "备份校验失败",
            )
    integrity(DATA)
    (dest / "version.txt").write_text(old, encoding="ascii")
    return dest


def probe(dest, ver):
    copy = dest / "check-family"
    with ZipFile(dest / "family.zip") as z:
        z.extractall(copy)
    integrity(copy)
    run(PY, "-X", "utf8", "-I", HERE / "probe.py", copy, ver, timeout=900)
    integrity(copy)
    shutil.rmtree(copy)


def switch(dest, tmp, ver):
    for name in ("venv", "source"):
        if (APP / name).exists():
            (APP / name).rename(dest / name)
    (tmp / "source").rename(APP / "source")
    run(sys.executable, "-I", "-m", "venv", APP / "venv")
    run(
        PY,
        "-I",
        "-m",
        "pip",
        "--disable-pip-version-check",
        "install",
        "--no-index",
        "--find-links",
        tmp / "wheels",
        "openstoryreader==" + ver,
        "-r",
        APP / "source/packaging/runtime.txt",
    )
    run(PY, "-I", "-m", "pip", "check")
    print("Checking library... 正在核对完整书库、音频、翻页时间及学习数据副本…", flush=True)
    probe(dest, ver)


def recover():
    state = json.loads(PENDING.read_text("utf8"))
    require(re.fullmatch(r"update-\d{8}-\d{6}-\d{6}", state["name"]), "备份路径异常")
    dest = BACKUPS / state["name"]
    for name in ("source", "venv"):
        if (dest / name).exists():
            if (APP / name).exists():
                (APP / name).rename(dest / ("failed-" + name))
            (dest / name).rename(APP / name)
    require(installed() == state["old"], "恢复后版本异常，请保留备份目录")
    integrity(DATA)
    PENDING.unlink()
    print("Restored / 已恢复 v" + state["old"] + "，原家庭数据未替换。")
    return state["running"]


def cleanup(dest, prefix):
    for name in ("source", "venv"):
        path = dest / (prefix + name)
        if path.is_dir() and path.resolve() == path and dest.parent == BACKUPS:
            shutil.rmtree(path, ignore_errors=True)


def reader_running(port):
    import ctypes

    api = ctypes.windll.kernel32
    api.OpenMutexW.restype = ctypes.c_void_p
    handle = api.OpenMutexW(0x100000, False, "Local\\OpenStoryReader_" + str(port))
    if handle:
        api.CloseHandle(ctypes.c_void_p(handle))
        return True
    return False


def launch():
    subprocess.Popen(
        [PY, "-I", HERE / "start.py"], cwd=APP, creationflags=subprocess.CREATE_NEW_CONSOLE
    )


def upgrade(tmp, old, ver):
    import runpy

    port = runpy.run_path(str(HERE / "start.py"))["port"]
    running = reader_running(port)
    PAUSE.touch()
    try:
        if running:
            print("正在等待阅读器安全退出…", flush=True)
        for _ in range(240):
            if not reader_running(port):
                break
            time.sleep(0.5)
        else:
            raise RuntimeError("阅读器仍在运行，请等任务完成后再试")
        import socket

        with socket.socket() as sock:
            sock.settimeout(2)
            require(sock.connect_ex(("127.0.0.1", port)) != 0, "端口仍在使用，停止升级")
        print("备份并校验程序、配置、学习库和权限库…", flush=True)
        dest = backup(old)
        print("备份位置", dest, flush=True)
        journal = HOME / "pending.tmp"
        journal.write_text(
            json.dumps(dict(name=dest.name, old=old, running=running)), encoding="utf8"
        )
        journal.replace(PENDING)
        try:
            switch(dest, tmp, ver)
            PENDING.unlink()
        except BaseException:
            print("升级未通过，正在回退…", flush=True)
            recover()
            cleanup(dest, "failed-")
            raise
        cleanup(dest, "")
        print("Updated / 升级成功 v" + ver)
    finally:
        PAUSE.unlink(missing_ok=True)
        if running and not PENDING.exists() and not reader_running(port):
            launch()


def main():
    import msvcrt

    require(sys.prefix == sys.base_prefix, "Use system Python outside a virtual environment")
    require(sys.version_info >= (3, 12), "Python 3.12+ required")
    HOME.mkdir(exist_ok=True)
    with (HOME / "lock").open("a+b") as lock:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        if PENDING.exists():
            resume = recover()
            PAUSE.unlink(missing_ok=True)
            if resume:
                launch()
            return
        PAUSE.unlink(missing_ok=True)
        if sys.argv[1:] == ["install"]:
            require(not APP.exists(), "Already installed. Use Update.cmd.")
            DATA.mkdir(exist_ok=True)
            with TemporaryDirectory(dir=HOME, ignore_cleanup_errors=True) as folder:
                tmp = Path(folder)
                src = tmp / "source"
                for name in (HERE.parent / "packaging/source.txt").read_text().splitlines():
                    target = src / name
                    require(target.resolve().is_relative_to(src), "Invalid path")
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(HERE.parent / name, target)
                ver = tomllib.loads((src / "pyproject.toml").read_text(encoding="utf8"))["project"][
                    "version"
                ]
                build(tmp)
                APP.mkdir()
                try:
                    dest = backup("new")
                    switch(dest, tmp, ver)
                except BaseException:
                    APP.rename(tmp / "failed")
                    raise
                print("Installed v" + ver + " - open Reader.cmd")
            return
        require(PY.is_file(), "Run Install.cmd first")
        old = installed()
        print("当前 v" + old + "，正在查询 GitHub 最新正式版…", flush=True)
        ver, assets = latest()
        if number(ver) <= number(old):
            print("最新正式版 v" + ver + "，Up to date. 无需升级。")
            return
        print(
            "发现 v" + ver + "，正在验证下载并准备安装。请先同步阅读记录，不要关闭此窗口。",
            flush=True,
        )
        require(shutil.disk_usage(HOME).free > 1_000_000_000, "Insufficient space / 磁盘空间不足")
        with TemporaryDirectory(dir=HOME, ignore_cleanup_errors=True) as folder:
            tmp = Path(folder)
            prepare(tmp, ver, assets)
            upgrade(tmp, old, ver)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("Failed / 未完成：", error)
        if PENDING.exists():
            print("请重新运行一键升级以恢复原版，勿移动备份文件。")
        sys.exit(1)
