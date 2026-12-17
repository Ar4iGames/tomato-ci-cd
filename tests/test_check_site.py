"""Самопроверка quality gate на временных копиях проекта."""

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_site  # noqa: E402


class TestQualityGate(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for relative in ("index.html", "style.css", "app.js", ".github/workflows/deploy.yml"):
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / relative, target)
        (self.root / "assets").mkdir(exist_ok=True)
        shutil.copy2(ROOT / "assets" / "favicon.svg", self.root / "assets" / "favicon.svg")

    def test_valid_copy_passes(self) -> None:
        self.assertGreaterEqual(len(check_site.run_checks(self.root)), 7)

    def test_broken_anchor_is_reported(self) -> None:
        index = self.root / "index.html"
        index.write_text(index.read_text(encoding="utf-8").replace("#pipeline", "#nowhere", 1), encoding="utf-8")
        with self.assertRaisesRegex(check_site.SiteCheckError, "якорь"):
            check_site.run_checks(self.root)

    def test_missing_stylesheet_is_reported(self) -> None:
        (self.root / "style.css").unlink()
        with self.assertRaisesRegex(check_site.SiteCheckError, "style.css"):
            check_site.run_checks(self.root)

    def test_placeholder_is_reported(self) -> None:
        index = self.root / "index.html"
        index.write_text(index.read_text(encoding="utf-8").replace("Спелый код.", "TODO Спелый код."), encoding="utf-8")
        with self.assertRaisesRegex(check_site.SiteCheckError, "заглушка"):
            check_site.run_checks(self.root)

    def test_unclosed_tag_is_reported(self) -> None:
        index = self.root / "index.html"
        index.write_text(index.read_text(encoding="utf-8").replace("</footer>", ""), encoding="utf-8")
        with self.assertRaisesRegex(check_site.SiteCheckError, "ожидался"):
            check_site.run_checks(self.root)

    def test_broken_css_is_reported(self) -> None:
        css = self.root / "style.css"
        css.write_text(css.read_text(encoding="utf-8") + "\n.broken { color: red;\n", encoding="utf-8")
        with self.assertRaisesRegex(check_site.SiteCheckError, "скобки"):
            check_site.run_checks(self.root)

    def test_inconsistent_versions_are_reported(self) -> None:
        index = self.root / "index.html"
        index.write_text(
            index.read_text(encoding="utf-8").replace("release <strong data-version>1.1.0", "release <strong data-version>9.9.9", 1),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(check_site.SiteCheckError, "верси"):
            check_site.run_checks(self.root)


if __name__ == "__main__":
    unittest.main(verbosity=2)
