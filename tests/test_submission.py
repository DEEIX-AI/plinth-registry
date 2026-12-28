"""Offline checks for the registration boundary, including ZIPs built by authors."""
import io
import json
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import Mock, patch
import zipfile

from common import digest
from submission import checked_zip, community


def package(resources=None, **fields):
    manifest = dict(id="writer.paper", name="Paper", version="1.0.0",
                    contributes={"themes": ["paper.json"]})
    manifest.update(fields)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        archive.writestr("plugin.json", json.dumps(manifest))
        for name, value in (resources or {}).items():
            archive.writestr(name, value)
    return buf.getvalue()


DOCS = {"README.md": "Paper", "LICENSE": "MIT"}
COLORS = dict(frame="#102030", card="#f0f4ff", text="#303030",
              textMuted="#606060", accent="#808080", selection="#909090")
ICON = {"id": "paper", "label": "Paper", "path": "./icons/map.json"}
LANG = {"locale": "fr-FR", "name": "Français", "dir": "ui"}


class SubmissionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.download = Mock()

    def submit(self, data, filename="writer.paper.json", **changes):
        meta = dict(id="writer.paper", version="1.0.0", sha256=digest(data),
                    summary={"en": "Paper", "zh": "纸"}, repository="writer/paper",
                    tag="v1", asset="paper.zip")
        meta.update(changes)
        self.download.return_value = data
        path = self.folder / filename
        path.write_text(json.dumps(meta), encoding="utf-8")
        return community(path, self.download)

    def test_registration_checked_before_network_access(self):
        for fields in [
            dict(filename="other.json"), dict(id="plinth.paper", filename="plinth.paper.json"),
            dict(id="con.paper", filename="con.paper.json"), dict(repository="deeix-ai/Plinth-Extensions"),
            dict(repository="writer/paper/path"), dict(tag="../v1"), dict(asset="bad/x.zip"),
            dict(sha256="A"*64), dict(version="1.0.0+rev.1"), dict(minPlinth="1.2"),
            dict(official=True), dict(summary={"en": "Paper"}),
            dict(summary={"en": "Paper", "zh": "纸\n"}), dict(summary={"en": "x"*241, "zh": "纸"}),
        ]:
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                self.submit(b"", **fields)
        path = self.folder / "duplicate.json"
        path.write_bytes(b'{"id":"one.pack","id":"two.pack"}')
        with self.assertRaisesRegex(ValueError, "duplicate"):
            community(path, self.download)
        link = self.folder / "paper.json"
        link.symlink_to(path)
        with self.assertRaisesRegex(ValueError, "regular"):
            community(link, self.download)
        self.download.assert_not_called()

    def test_checksum_before_inspection_and_matching_identity(self):
        with self.assertRaisesRegex(ValueError, "checksum"):
            self.submit(b"invalid ZIP", sha256="0"*64)
        for fields in (dict(id="another.pack"), dict(version="1.2.3")):
            with self.subTest(fields=fields), self.assertRaisesRegex(ValueError, "identity"):
                self.submit(package(**fields))

    def reject_zip(self, data, reason=""):
        with self.assertRaisesRegex(ValueError, reason), checked_zip(data):
            self.fail("invalid archive accepted")

    def test_checks_zip_paths_limits_and_crc(self):
        link = zipfile.ZipInfo("link")
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        for path in ("../x", "C:/x", "x\\y", ".hidden", "/x", "NUL.md", "x./file",
                     "a//b", "PLUGIN.JSON", "dir/x ", link):
            with self.subTest(path=path):
                self.reject_zip(package({path: "x"}))
        data = package({"paper.json": "test123"})
        self.reject_zip(data.replace(b"test123", b"test456"), "corrupt")
        self.reject_zip(data[:10], "ZIP")
        with patch("submission.MAX", 10):
            self.reject_zip(data, "too large")
        self.reject_zip(package(description="x" * 262144), "oversized")

    def test_missing_and_invalid_manifests_and_oversized_contents(self):
        for filename, source in [("README", "{}"), ("plugin.json", "[]"),
                                 ("plugin.json", '{"id":"a","id":"b"}')]:
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as archive:
                archive.writestr(filename, source)
            with self.subTest(source=source):
                self.reject_zip(buf.getvalue())
        self.reject_zip(package({"a": "file", "A/b": "nested"}), "file used as directory")
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("plugin.json", "{}")
            archive.writestr("big.txt", "x" * 4096)
        with patch("submission.MAX", 1024):
            self.reject_zip(buf.getvalue(), "package too large")

    def test_docs_and_resource_policy(self):
        for docs in ({}, {"LICENSE": "MIT"}, {"README": "Hi", "LICENSE": ""}):
            with self.subTest(docs=docs), self.assertRaisesRegex(ValueError, "README or LICENSE"):
                self.submit(package({**docs, "paper.json": "{}"}))
        for fields in [
            dict(permissions=["process"]), dict(command="x"), dict(platforms=["unsupported"]),
            dict(contributes={"commands": [], "themes": ["paper.json"]}),
            dict(contributes={"themes": "paper.json"}), dict(contributes={"themes": ["missing"]}),
            dict(contributes={"iconThemes": [ICON, ICON]}), dict(contributes={"iconThemes": [dict(ICON, path="../x")]}),
            dict(contributes={"localizations": [LANG], "themes": []}),
            dict(contributes={"localizations": [LANG]}), dict(contributes={}),
        ]:
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                self.submit(package({**DOCS, "paper.json": "{}", "icons/map.json": "{}"}, **fields))

    def test_community_categories_and_language_exemption(self):
        resources = {**DOCS, "icons/map.json": "{}", "dense.toml": ""}
        items = dict(iconThemes=[ICON], styleOverlays=["dense.toml"])
        row = self.submit(package(resources, contributes=items, permissions=[]))
        self.download.assert_called_once_with("writer/paper", "v1", "paper.zip")
        self.assertEqual(row["categories"], ["icons", "themes"])
        self.assertEqual(row["minPlinth"], "0.1.0-beta.5")
        self.assertFalse(row["official"])
        self.assertEqual(row["permissions"], [])
        lang = package({"ui/main.ftl": "common-save = Enregistrer\n"}, contributes={"localizations": [LANG]})
        self.assertEqual(self.submit(lang)["categories"], ["languages"])

    def test_only_safe_rgb_colors_are_copied_from_json_or_toml(self):
        data = package({**DOCS, "paper.json": json.dumps({"colors": dict(COLORS, extra="ignored")})})
        self.assertEqual(self.submit(data)["themePreview"], COLORS)
        palette = {k.replace("textMuted", "text_muted"): v for k, v in COLORS.items()}
        for scheme, table in (("dark", "palette"), ("auto", "dark.palette")):
            theme = f'color_scheme = "{scheme}"\n[{table}]\n'
            theme += "".join(f'{k} = "{v}"\n' for k, v in palette.items())
            data = package({**DOCS, "paper.toml": theme}, contributes={"themes": ["paper.toml"]})
            self.assertEqual(self.submit(data)["themePreview"], COLORS)
        for theme in ("[palette", json.dumps({"colors": dict(COLORS, accent="url(image)")})):
            self.assertNotIn("themePreview", self.submit(package({**DOCS, "paper.json": theme})))
