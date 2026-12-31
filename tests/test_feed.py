"""Tests for the package source."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import build  # noqa: E402
import feed  # noqa: E402


class FeedTest(unittest.TestCase):
    def test_catalog_describes_the_published_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            spk = build.build("1.2.3-0004", Path(tmp) / "dist")
            site = Path(tmp) / "site"
            feed.write_site(spk, site, "https://example.com/dsm")
            package, = json.loads((site / "index.json").read_text())["packages"]
            self.assertEqual((package["package"], package["version"]), ("ShortcutManager", "1.2.3-0004"))

            urls = [package["link"], *package["thumbnail"], *package["thumbnail_retina"], *package["snapshot"]]
            for url in urls:
                base, name = url.rsplit("/", 1)
                self.assertEqual(base, "https://example.com/dsm")
                self.assertTrue((site / name).is_file(), name)

            published = (site / package["link"].rsplit("/", 1)[1]).read_bytes()
            self.assertEqual(published, spk.read_bytes())
            self.assertEqual(package["md5"], hashlib.md5(published).hexdigest())
            self.assertEqual(package["size"], len(published))

            page = (site / "index.html").read_text(encoding="utf-8")
            self.assertIn("https://example.com/dsm/index.json", page)
            self.assertIn("1.2.3-0004", page)


if __name__ == "__main__":
    unittest.main()
