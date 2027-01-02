"""Offline checks for the registration boundary, including ZIPs built by authors."""
import io
import json
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import Mock, patch
import zipfile

import catalog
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

    def submit(self, data, filename="writer.paper.json", checker=None, **changes):
        meta = dict(id="writer.paper", version="1.0.0", sha256=digest(data),
                    summary={"en": "Paper", "zh": "纸"}, repository="writer/paper",
                    tag="v1", asset="paper.zip")
        meta.update(changes)
        self.download.return_value = data
        path = self.folder / filename
        path.write_text(json.dumps(meta), encoding="utf-8")
        return community(path, self.download, checker)

    def test_platforms_come_from_the_verified_zip(self):
        data = package({**DOCS, "paper.json": "{}"}, platforms=["linux"])
        row = self.submit(data)
        self.assertEqual(row["platforms"], ["linux"])
        catalog.validate_release(row)
        for bad in ([], ["linux", "linux"], ["bsd"], None):
            with self.assertRaisesRegex(ValueError, "platforms"):
                catalog.validate_release(dict(row, platforms=bad))

    def test_host_receives_the_verified_archive_and_can_block_registration(self):
        import subprocess
        data = package({**DOCS, "paper.json": "{}"})
        checker = self.folder / "xtask"
        checker.touch()
        seen = []

        def inspect(argv, *, cwd, env, check, **kwargs):
            self.assertEqual(argv[:3], [str(checker.resolve()), "plugin", "check"])
            seen.append(Path(argv[-1]))
            self.assertTrue(check)
            self.assertEqual(Path(cwd), seen[-1].parent)
            self.assertNotIn("GH_TOKEN", env)
            self.assertEqual(seen[-1].read_bytes(), data)
            raise subprocess.CalledProcessError(1, argv)

        with patch("submission.subprocess.run", side_effect=inspect) as run:
            with self.assertRaisesRegex(ValueError, "checksum"):
                self.submit(data, checker=checker, sha256="0"*64)
            run.assert_not_called()
            with self.assertRaises(subprocess.CalledProcessError):
                self.submit(data, checker=checker)
            run.assert_called_once()
        self.assertFalse(seen[0].exists())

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
        resources = {**DOCS, "icons/map.json": '{"defaults":{"file":"note.svg"}}',
                     "icons/note.svg": '<svg xmlns="http://www.w3.org/2000/svg" width="12" height="12"/>',
                     "dense.toml": ""}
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
            theme = f'schema_version = 2\ncolor_scheme = "{scheme}"\n[{table}]\n'
            theme += "".join(f'{k} = "{v}"\n' for k, v in palette.items())
            data = package({**DOCS, "paper.toml": theme}, contributes={"themes": ["paper.toml"]})
            self.assertEqual(self.submit(data, minPlinth="0.1.5")["themePreview"], COLORS)
        with self.assertRaises(ValueError):
            self.submit(package({**DOCS, "paper.json": "[palette"}))
        theme = json.dumps({"colors": dict(COLORS, accent="url(image)")})
        self.assertNotIn("themePreview", self.submit(package({**DOCS, "paper.json": theme})))

    def test_sample_ids_are_rejected_before_fetching(self):
        for key in ("example.notebook", "example.warm-paper", "example.actions", "example.rows"):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "example"):
                self.submit(b"", filename=key + ".json", id=key)
        self.download.assert_not_called()
        self.reject_zip(package({"samples/kit/Plugin.json": "{}"}), "nested extension")

    def test_reject_bundled_examples_and_extra_packages(self):
        for path in ("Examples/paper.md", "nested/TESTDATA/text", "extras/kit.ZIP"):
            with self.subTest(path=path):
                self.reject_zip(package({path: "test"}), "bundled examples")

    def test_native_themes_and_interface_icons_need_a_supported_host(self):
        def theme(value):
            return package({**DOCS, "theme.toml": f"schema_version = {value}"}, contributes={"themes": ["theme.toml"]})
        for version in ("1", "true", "2.0", '"2"'):
            with self.assertRaisesRegex(ValueError, "schema_version"):
                self.submit(theme(version), minPlinth="0.1.5")
        icons = package({**DOCS, "icons/map.json": '{"light":{"uiIcons":{"folder-tree":"note.svg"}}}',
                         "icons/note.svg": '<svg xmlns="http://www.w3.org/2000/svg"/>'},
                        contributes={"iconThemes": [ICON]})
        for data in (icons, theme("2")):
            with self.assertRaisesRegex(ValueError, "minPlinth"):
                self.submit(data, minPlinth="0.1.4")
            self.submit(data, minPlinth="0.1.5")

    def test_template_files_ids_labels_and_host(self):
        resources = {**DOCS, "notes/daily.MARKDOWN": "记录 {{cursor}}", "other.toml": ""}
        entry = dict(id="daily", title="Insert daily note", path="notes/daily.MARKDOWN")
        host = "0.1.5"
        data = package(resources, contributes=dict(templates=[entry]))
        self.assertEqual(self.submit(data, minPlinth=host)["categories"], ["templates"])
        for fields in ({}, dict(minPlinth="0.1.3"), dict(minPlinth="0.1.3-rc.1"), dict(minPlinth="0.1.2")):
            with self.subTest(fields=fields), self.assertRaisesRegex(ValueError, "minPlinth"):
                self.submit(data, **fields)
        for entries in ([], [entry, entry], [dict(entry, id=f"n{i}") for i in range(257)],
                        [dict(entry, command="run")], [dict(entry, id="other.daily")],
                        [dict(entry, title=" ")], [dict(entry, title="x"*81)], [dict(entry, title="a\n")],
                        [dict(entry, title="\u202e")], [dict(entry, path="other.toml")],
                        [dict(entry, path="../daily.md")], [dict(entry, path="missing.md")]):
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                self.submit(package(resources, contributes=dict(templates=entries, styleOverlays=["other.toml"])),
                            minPlinth=host)
        for body in (b"\xff", b"\0", b"x" * (1024 * 1024 + 1)):
            with self.subTest(size=len(body)), self.assertRaises(ValueError):
                self.submit(package({**resources, entry["path"]: body}, contributes=dict(templates=[entry])),
                            minPlinth=host)

    def test_mixed_resource_and_third_language_fallback(self):
        items = dict(templates=[dict(id="entry", title="%insert%", path="note.md")])
        files = {**DOCS, "note.md": "Note", "locales/fr-FR.json": '{"insert":"Ajouter"}',
                 "icons/map.json": '{"defaults":{"file":"absent.svg"}}',
                 "theme.json": '{"colors":[]}'}

        def row(**extra):
            return self.submit(package(files, name="%insert%", contributes=dict(items, **extra)),
                               minPlinth="0.1.5")

        self.assertEqual(row()["name"], "Ajouter")
        files["locales/en.json"] = '{"insert":"Add"}'
        self.assertEqual(row()["name"], "Add")
        for extra in [dict(iconThemes=[ICON]), dict(themes=["theme.json"])]:
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                row(**extra)
        files["icons/absent.svg"] = "not an SVG"
        with self.assertRaisesRegex(ValueError, "invalid SVG"):
            row(iconThemes=[ICON])
        files["icons/map.json"] = '{"defaults":{"file":"note.png"}}'
        files["icons/note.png"] = "not a PNG"
        with self.assertRaisesRegex(ValueError, "invalid PNG"):
            row(iconThemes=[ICON])

    def test_reject_empty_templates_but_allow_front_matter(self):
        def submit(body):
            entry = dict(id="note", title="Note", path="note.md")
            data = package({**DOCS, "note.md": body}, contributes=dict(templates=[entry]))
            return self.submit(data, minPlinth="0.1.5")

        for body in ("", " \t\r\n　", "{{cursor}}", "\ufeff {{ cursor }}\n{{cursor}}"):
            with self.subTest(body=body), self.assertRaisesRegex(ValueError, "empty template.*note.md"):
                submit(body)
        for body in ("---\ntags: [test]\n---\n", "{{title}}", "{{cursor}}正文", "{{unknown}}"):
            self.assertEqual(submit(body)["categories"], ["templates"])

    def test_localized_panel_references_only_its_own_templates(self):
        templates = [dict(id="a", title="%add%", path="a.md"), dict(id="b", title="Second", path="a.md")]
        panel = dict(id="notes", title="%name%", description="%details%", actions=["b", "a"])
        items = dict(templates=templates, panels=[panel])
        host = "0.1.5"
        resources = {**DOCS, "a.md": "一", "locales/zh-CN.json":
                     json.dumps(dict(name="写作", add="增加", details="打开面板"))}

        def row(contributions, files=resources):
            return self.submit(package(files, name="%name%", contributes=contributions), minPlinth=host)

        self.assertEqual(row(items)["name"], "写作")
        localized = {**resources, "locales/en-US.json": '{"name":"Notes"}', "theme.json": "{}"}
        result = row(dict(items, themes=["theme.json"]), localized)
        self.assertEqual(result["name"], "Notes")
        self.assertEqual(result["categories"], ["templates", "themes"])
        for value in ("\n", " ", "x"*81):
            with self.subTest(label=value), self.assertRaises(ValueError):
                row(items, {**localized, "locales/de.json": json.dumps({"add": value})})
        for tag, table in [("zh-AB-CD", "{}"), ("en-abcde-abcde", "{}"), ("fr", " " * 65537),
                           ("fr", '{"key":42}'), ("fr", '{"bad key":"abc"}')]:
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                row(items, {**localized, f"locales/{tag}.json": table})
        with self.assertRaises(ValueError):
            row(dict(panels=[panel]))
        for panels in ([], [panel, panel], [dict(panel, title="%missing%")],
                       [dict(panel, invoke="run")], [dict(panel, description="x"*241)],
                       [dict(panel, actions=[])], [dict(panel, actions=["a", "a"])],
                       [dict(panel, actions=["missing"])], [dict(panel, actions=["other.a"])],
                       [dict(panel, actions=[{}])], [dict(panel, actions="a")]):
            with self.subTest(panels=panels), self.assertRaises(ValueError):
                row(dict(items, panels=panels))

    def test_review_update_and_withdraw_a_template_without_changing_official_rows(self):
        source = (Path(__file__).parent / "fixtures" / "official-0.1.3.json").read_bytes()
        path = self.folder / "writer.paper.json"
        template = dict(id="daily", title="Daily", path="daily.md")
        panel = dict(id="notes", title="Notes", actions=["daily"])

        def submit(previous, version, **extra):
            data = package({**DOCS, "daily.md": "Draft " + version}, version=version,
                           contributes=dict(templates=[template], **extra))
            row = dict(id=path.stem, version=version, repository="owner/paper", tag="v" + version,
                       asset="paper.zip", sha256=digest(data), summary=dict(en="Paper", zh="纸张"),
                       minPlinth="0.1.5")
            path.write_text(json.dumps(row))
            return catalog.build(source, previous, self.folder, [], Mock(return_value=data))

        first = submit(source, "1.0.0")
        second = submit(first, "1.1.0", panels=[panel])
        rows = catalog.parse(second)
        self.assertEqual(rows[:-1], catalog.parse(source))
        self.assertEqual(rows[-1]["version"], "1.1.0")
        self.assertEqual(rows[-1]["categories"], ["templates"])
        with self.assertRaisesRegex(ValueError, "minPlinth"):
            catalog.validate_release(dict(rows[-1], minPlinth="0.1.3"))
        with self.assertRaisesRegex(ValueError, "rollback"):
            submit(second, "1.0.0")
        with self.assertRaisesRegex(ValueError, "local template"):
            submit(second, "1.2.0", panels=[dict(panel, actions=["unknown"])])
        path.unlink()
        self.assertEqual(catalog.build(source, second, self.folder, [path.stem]), source)
