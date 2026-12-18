from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
import importlib.util
import json

spec = importlib.util.spec_from_file_location(
    "updater", Path(__file__).resolve().parents[1] / "updater/update.py"
)
u = importlib.util.module_from_spec(spec)
spec.loader.exec_module(u)


class Updates(TestCase):
    def test_release(self):
        self.assertGreater(u.number("1.10.0"), u.number("1.9.9"))
        for draft, preview in [(False, True), (True, False)]:
            data = dict(tag_name="v1.7.0", draft=draft, prerelease=preview)
            with mock.patch.object(u, "fetch", return_value=json.dumps(data)):
                with self.assertRaises(RuntimeError):
                    u.latest()

    def test_bad_digest(self):
        name = "SHA256SUMS"
        asset = dict(
            browser_download_url=f"https://github.com/{u.REPO}/releases/download/v1.6.3/{name}",
            size=3,
            digest="sha256:bad",
        )
        with mock.patch.object(u, "fetch", return_value=b"bad"):
            with self.assertRaises(RuntimeError):
                u.prepare(None, "1.6.3", {name: asset})

    def test_recover(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            dest = root / "update-20261218-000000-000000"
            app = root / "runtime"
            for name in ["source", "venv"]:
                (dest / name).mkdir(parents=True)
                (dest / name / "old").touch()
                (app / name).mkdir(parents=True)
            pending = root / "pending"
            pending.write_text(json.dumps(dict(name=dest.name, old="1.6.2", running=True)))
            with mock.patch.multiple(
                u, PENDING=pending, APP=app, BACKUPS=root, DATA=root, installed=lambda: "1.6.2"
            ):
                self.assertTrue(u.recover())
            self.assertFalse(pending.exists())
            self.assertTrue(all((app / n / "old").exists() for n in ["source", "venv"]))
