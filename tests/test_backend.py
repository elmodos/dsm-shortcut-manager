"""Tests for the Shortcut Manager backend. Run: python3 -B -m unittest discover tests

They run api.cgi the way DSM does, from a temporary copy of the package, with a
stand-in for DSM's authenticate.cgi and for the "id" command.
"""
import base64
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
RENDERED = (16, 24, 256)
PUBLISHED = {16: 16, 24: 24, 32: 256, 48: 256, 64: 256, 72: 256, 256: 256}
LINK = {
    "id": "abcd1234", "title": "Proxmox", "url": "https://proxmox.example.net:8006", "who": "all",
    "kind": "letters", "image": "", "bg": "square", "bgColor": "#057feb", "overlay": "arrow",
    "ovColor": "#e57000", "outline": "none", "scale": 100,
}


def png(size, color="red"):
    buf = io.BytesIO()
    Image.new("RGBA", size if isinstance(size, tuple) else (size, size), color).save(buf, "PNG")
    return base64.b64encode(buf.getvalue()).decode()


def icons(color="red"):
    return {str(s): png(s, color) for s in RENDERED}


class BackendTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)
        shutil.copytree(ROOT / "package", self.dir / "target")
        self.ui = self.dir / "target" / "ui"
        self.var = self.dir / "var"
        self.var.mkdir()
        base = {"manager.js": {"App": {"type": "app"}}}
        for name in ("config", "config.base"):
            (self.ui / name).write_text(json.dumps(base))
        fake = self.dir / "fake"
        fake.mkdir()
        self.script(fake / "auth", '[ "$HTTP_X_SYNO_TOKEN" = token ] && echo "$TEST_USER"')
        self.script(fake / "id", '[ "$3" = boss ] && echo users administrators || echo users')
        cgi = self.ui / "api.cgi"
        source = cgi.read_text()
        real = 'AUTHENTICATE = "/usr/syno/synoman/webman/modules/authenticate.cgi"'
        self.assertIn(real, source)
        cgi.write_text(source.replace(real, f'AUTHENTICATE = "{fake}/auth"'))
        self.env = {"PATH": f"{fake}:{os.environ['PATH']}", "SYNOPKG_PKGVAR": str(self.var)}

    @staticmethod
    def script(path, line):
        path.write_text(f"#!/bin/sh\n{line}\n")
        path.chmod(0o755)

    def call(self, action, data=None, user="boss", token="token", header="1"):
        raw = b"" if data is None else data if isinstance(data, bytes) else json.dumps(data).encode()
        env = {**self.env, "QUERY_STRING": action, "TEST_USER": user, "HTTP_X_SYNO_TOKEN": token,
               "HTTP_X_SHORTCUT_MANAGER": header, "REQUEST_METHOD": "GET" if data is None else "POST",
               "CONTENT_LENGTH": str(len(raw))}
        out = subprocess.run([sys.executable, "-B", str(self.ui / "api.cgi")], env=env, input=raw,
                             stdout=subprocess.PIPE, check=True).stdout
        head, _, body = out.partition(b"\r\n\r\n")
        return int(head.split()[1]), json.loads(body)

    def ok(self, *args, **kwargs):
        status, data = self.call(*args, **kwargs)
        self.assertEqual(status, 200, data)
        return data

    def rejected(self, action, data):
        status, reply = self.call(action, data)
        self.assertEqual(status, 400, reply)

    def start(self):
        subprocess.run([sys.executable, "-B", str(self.dir / "target/bin/links.py"), "rebuild"],
                       env=self.env, check=True)
        return json.loads((self.ui / "config").read_text()).get(".url", {})

    def published(self):
        return sorted(p.name for p in (self.ui / "images/links").iterdir())

    def test_access(self):
        self.assertEqual(self.call("state", header="")[0], 400)
        self.assertEqual(self.call("state", token="")[0], 401)
        self.assertEqual(self.call("draft", {"links": [LINK]}, user="joe")[0], 403)
        self.assertEqual(list(self.var.iterdir()), [])
        self.assertEqual(self.ok("state"), {"draft": [], "applied": []})
        self.assertEqual(self.call("apply")[0], 400)  # GET must not change anything

    def test_draft_is_not_published(self):
        unfinished = {**LINK, "title": "", "url": "htt"}
        self.ok("draft", {"links": [unfinished]})
        self.assertEqual(self.ok("state"), {"draft": [unfinished], "applied": []})
        self.assertEqual(self.start(), {})
        self.rejected("apply", {"links": [unfinished], "icons": {LINK["id"]: icons()}})

    def test_apply_edit_remove(self):
        self.ok("apply", {"links": [LINK], "icons": {LINK["id"]: icons()}})
        entry = self.start()["com.shortcutmanager.abcd1234"]
        self.assertEqual((entry["title"], entry["url"], entry["allUsers"]), (LINK["title"], LINK["url"], True))
        for size, pixels in PUBLISHED.items():
            with Image.open(self.ui / entry["icon"].format(size)) as im:
                self.assertEqual(im.size, (pixels, pixels))
        self.assertEqual(self.ok("state"), {"draft": [LINK], "applied": [LINK]})

        # only the text changes: the icon stays
        edited = {**LINK, "title": "PVE", "who": "admins"}
        self.ok("apply", {"links": [edited], "icons": {}})
        after = self.start()["com.shortcutmanager.abcd1234"]
        self.assertEqual((after["title"], after["allUsers"], after["icon"]), ("PVE", False, entry["icon"]))

        # a new icon gets a new name and the old files go away
        self.ok("apply", {"links": [edited], "icons": {LINK["id"]: icons("blue")}})
        self.assertNotEqual(self.start()["com.shortcutmanager.abcd1234"]["icon"], entry["icon"])
        self.assertEqual(len(self.published()), len(PUBLISHED))

        self.ok("apply", {"links": [{**edited, "removed": True}], "icons": {}})
        self.assertEqual(self.start(), {})
        self.assertEqual(self.published(), [])
        self.assertEqual(self.ok("state"), {"draft": [], "applied": []})

    def test_links_survive_upgrade(self):
        self.ok("apply", {"links": [LINK], "icons": {LINK["id"]: icons()}})
        before = self.start()
        shutil.rmtree(self.ui / "images/links")
        shutil.copy(self.ui / "config.base", self.ui / "config")
        self.assertEqual(self.start(), before)
        self.assertEqual(len(self.published()), len(PUBLISHED))

    def test_logo(self):
        name = self.ok("image", {"data": png((512, 300))})["image"]
        self.assertEqual(self.ok(f"image={name}")["data"], png((512, 300)))
        link = {**LINK, "kind": "image", "image": name}
        self.ok("draft", {"links": [link]})
        self.ok("apply", {"links": [link], "icons": {LINK["id"]: icons()}})
        self.assertEqual(self.ok(f"image={name}")["data"], png((512, 300)))
        self.ok("apply", {"links": [LINK], "icons": {}})
        self.assertEqual(self.call(f"image={name}")[0], 400)  # unused logos are deleted

    def test_bad_input(self):
        for change in ({"id": "../../x"}, {"id": None}, {"title": "<b>"}, {"title": "x" * 41}, {"title": 5},
                       {"who": "x"}, {"overlay": "x"}, {"bg": []}, {"bgColor": "red"}, {"scale": 10}, {"scale": True},
                       {"image": "../../etc/passwd"}, {"image": "0" * 32}, {"url": "https://a\n"}):
            with self.subTest(change):
                self.rejected("draft", {"links": [{**LINK, **change}]})
        for url in ("javascript:alert(1)", "ftp://a", "https://", "https://a b", "https://a'b", "https://a:99999", "//a", ""):
            with self.subTest(url):
                self.rejected("apply", {"links": [{**LINK, "url": url}], "icons": {LINK["id"]: icons()}})
        for data in ({}, {"links": {}}, {"links": [LINK, LINK]}, {"links": [LINK] * 201}, [], b"{", b"\xff"):
            with self.subTest(data):
                self.rejected("draft", data)
        for bad in ({"16": png(16)}, {**icons(), "16": png(17)}, {**icons(), "16": base64.b64encode(b"<svg/>" * 9).decode()}, {**icons(), "16": "%%"}):
            self.rejected("apply", {"links": [LINK], "icons": {LINK["id"]: bad}})
        self.rejected("apply", {"links": [LINK], "icons": {}})
        self.rejected("image", {"data": png(513)})
        self.rejected("image=../applied", None)
        self.rejected("nonsense", {"a": 1})
        self.assertEqual(self.ok("state"), {"draft": [], "applied": []})

    def test_parallel_saves(self):
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(lambda i: self.ok("draft", {"links": [{**LINK, "title": f"n{i}"}]}), range(16)))
        self.assertEqual(len(self.ok("state")["draft"]), 1)


if __name__ == "__main__":
    unittest.main()
