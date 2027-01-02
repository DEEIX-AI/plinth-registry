"""Exercise the migration using an immutable pre-split catalog and in-memory release assets."""
from copy import deepcopy
import io
import json
import re
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
import zipfile

import catalog
from common import digest

FIXTURE = Path(__file__).parent / "fixtures" / "official-0.1.3.json"


def encode(rows):
    return (json.dumps({"schema": 1, "extensions": rows}, indent=2, ensure_ascii=False) + "\n").encode()


def release(row, version):
    item = deepcopy(row)
    if item["minPlinth"] != version.split("+")[0]:
        item["languageHistory"].append({k: row[k] for k in ("version", "sha256")})
    item["version"] = version
    item["minPlinth"] = version.split("+")[0]
    item["tag"] = row["id"] + "-plinth-v" + version.replace("+rev.", "-r")
    item["asset"] = item["tag"] + ".zip"
    loc = dict(locale="de-DE", name=item["name"], dir="ui")
    manifest = {k: item[k] for k in ("id", "name", "version")}
    manifest["contributes"] = {"localizations": [loc]}
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as z:
        z.writestr("plugin.json", json.dumps(manifest))
        z.writestr("ui/main.ftl", "common-save = Speichern\n")
    item["sha256"] = digest(data.getvalue())
    return item, data.getvalue()


class CatalogTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.registry = Path(tmp.name)
        self.rows = catalog.parse(FIXTURE.read_bytes())
        self.de = self.rows[0]

    def test_migration_preserves_every_byte_and_release_location(self):
        data = FIXTURE.read_bytes()
        self.assertEqual(len(self.rows), 12)
        self.assertEqual({r["version"] for r in self.rows}, {"0.1.3"})
        forbidden = Mock(side_effect=AssertionError("no fetch for unchanged rows"))
        self.assertEqual(catalog.build(data, data, self.registry, [], forbidden), data)

    def test_release_records_are_pinned_and_named_after_their_manifests(self):
        rev = "a" * 40
        key = self.de["id"]
        files = json.dumps([{"name": key + ".json"}])
        with patch("catalog.github", side_effect=[files, json.dumps(self.de)]) as api:
            self.assertEqual(catalog.parse(catalog.official_records(rev)), [self.de])
        self.assertEqual(api.call_args.args, (f"contents/releases/{key}.json?ref={rev}",))
        with patch("catalog.github", side_effect=[files, json.dumps(self.rows[1])]):
            with self.assertRaisesRegex(ValueError, "filename"):
                catalog.official_records(rev)

    def test_translation_revision_then_new_host_keeps_old_clients_on_last_revision(self):
        revision, data = release(self.de, "0.1.3+rev.1")
        first = catalog.build(encode([revision]), encode([self.de]), self.registry, [], lambda *_: data)
        newer, data = release(revision, "0.1.4")
        second = catalog.build(encode([newer]), first, self.registry, [], lambda *_: data)
        self.assertEqual(catalog.parse(second)[0]["languageHistory"],
                         [dict(version="0.1.3+rev.1", sha256=revision["sha256"])])
        for broken in [[], [dict(version="0.1.3", sha256=self.de["sha256"])],
                       [dict(version="0.1.3+rev.1", sha256="b" * 64)]]:
            with self.subTest(broken=broken), self.assertRaises(ValueError):
                catalog.build(encode([dict(newer, languageHistory=broken)]), first,
                              self.registry, [], lambda *_: data)

    def test_invalid_or_missing_official_rows_are_rejected(self):
        old = FIXTURE.read_bytes()
        for rows in [self.rows + [self.de], self.rows[1:], [], [dict(self.de, permissions=["exec"])],
                     [dict(self.de, official=False)], [dict(self.de, repository="other/repo")],
                     [dict(self.de, languageHistory=None)], [dict(self.de, tag="bad")]]:
            with self.assertRaises(ValueError):
                catalog.build(encode(rows), old, self.registry, [], Mock())

    def test_failed_download_or_bad_update_does_not_write_the_catalog(self):
        new, data = release(self.de, "0.1.3+rev.1")
        wrong, _ = release(self.de, "0.1.3+rev.2")
        old = encode([self.de])
        for row, response in [(new, OSError()), (new, data[:-1]), (dict(wrong, sha256=new["sha256"]), data)]:
            with (patch("catalog.Path.write_bytes") as write,
                  self.assertRaises((OSError, ValueError))):
                catalog.build(encode([row]), old, self.registry, [], Mock(side_effect=[response]))
            write.assert_not_called()

    def test_publisher_rollback_and_replacement_guards(self):
        source = dict(id="writer.paper", repository="owner/repo", version="1.1.0",
                      tag="paper", asset="paper.zip", sha256="f" * 64)
        for field, val in dict(version="1.0.9", repository="other/repo", tag="other",
                               asset="other.zip", sha256="b" * 64).items():
            with self.subTest(field=field), self.assertRaises(ValueError):
                catalog.check_update(source, dict(source, **{field: val}))

    def test_real_registration_then_explicit_withdrawal_and_no_relisting(self):
        buf = io.BytesIO()
        key = "writer.paper"
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("plugin.json", json.dumps(dict(id=key, version="1.0.0", name="Paper",
                                                      contributes=dict(themes=["theme.json"]))))
            z.writestr("theme.json", '{"name":"Paper","base":"light","colors":{}}')
            z.writestr("README.md", "Paper")
            z.writestr("LICENSE", "MIT")
        data = buf.getvalue()
        row = dict(id=key, version="1.0.0", repository="owner/paper", tag="v1",
                   asset="paper.zip", sha256=digest(data), summary=dict(en="Paper", zh="纸张"))
        path = self.registry / (key + ".json")
        path.write_text(json.dumps(row))
        source = FIXTURE.read_bytes()
        fetch = Mock(return_value=data)
        result = catalog.build(source, source, self.registry, [], fetch)
        added = catalog.parse(result)[-1]
        self.assertFalse(added["official"])
        self.assertEqual(added["categories"], ["themes"])
        fetch.assert_called_once_with("owner/paper", "v1", "paper.zip")
        path.unlink()
        with self.assertRaisesRegex(ValueError, "withdrawal"):
            catalog.build(source, result, self.registry, [])
        self.assertEqual(catalog.build(source, result, self.registry, [key]), source)
        path.write_text(json.dumps(row))
        with self.assertRaisesRegex(ValueError, "withdrawn"):
            catalog.build(source, source, self.registry, [key], fetch)
        self.assertEqual(fetch.call_count, 1)

    def test_registration_and_index_schemas_reserve_development_ids(self):
        schemas = Path(__file__).resolve().parents[1] / "schemas"
        registration = json.loads((schemas / "registration.schema.json").read_bytes())
        index = json.loads((schemas / "index.schema.json").read_bytes())
        for props in [registration["properties"], index["properties"]["extensions"]["items"]["properties"]]:
            reserved = re.compile(props["id"]["not"]["pattern"])
            for key in ("example.rows", "example.actions", "example.future"):
                self.assertRegex(key, reserved)
                self.assertRegex("plinth." + key, reserved)
            self.assertNotRegex("examples.future", reserved)

    def test_official_resources_must_match_the_inventory_and_verified_platforms(self):
        template = dict(id="tip", title="Tip", path="tip.md")
        manifest = dict(id="plinth.callouts", name="Markdown Callouts", version="1.0.0",
                        platforms=["macos"], contributes={"templates": [template]})
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w") as archive:
            archive.writestr("plugin.json", json.dumps(manifest))
            archive.writestr("tip.md", "> [!TIP]\n> ")
            archive.writestr("README.md", "Callouts")
            archive.writestr("LICENSE", "MIT")
        archive = data.getvalue()
        row = dict(self.de, id=manifest["id"], name=manifest["name"], version="1.0.0",
                   tag="plinth.callouts-v1.0.0", asset="plinth.callouts-v1.0.0.zip",
                   categories=["templates"], minPlinth="0.1.5", platforms=["macos"], sha256=digest(archive))
        del row["languageHistory"]
        fetch = Mock(return_value=archive)
        before = encode([self.de])
        result = catalog.build(encode([self.de, row]), before, self.registry, [], fetch)
        self.assertEqual(catalog.parse(result), [self.de, row])
        for change in [dict(platforms=["windows"]), dict(categories=["icons"])]:
            with self.assertRaises(ValueError):
                catalog.build(encode([self.de, dict(row, **change)]), before, self.registry, [], fetch)

    def test_legacy_import_does_not_auto_publish_new_non_language_packages(self):
        row = dict(self.de, id="plinth.paper", categories=["themes"])
        del row["languageHistory"]
        fetch = Mock(return_value=b"not a release")
        with self.assertRaisesRegex(ValueError, "approved official"):
            catalog.build(encode([self.de, row]), encode([self.de]), self.registry, [], fetch)
        fetch.assert_not_called()

    def test_examples_cannot_enter_the_index_or_ride_in_an_official_asset(self):
        for key in ("example.notes", "example.actions", "example.rows",
                    "plinth.example.notes", "plinth.example.actions", "plinth.example.rows"):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "example"):
                catalog.parse(encode([dict(self.de, id=key)]))

        # An official archive can be valid in isolation but still contain a copied sample.
        row, data = release(self.de, "0.1.3+rev.1")
        bundle = io.BytesIO(data)
        with zipfile.ZipFile(bundle, "a") as archive:
            archive.writestr("examples/theme/plugin.json", '{"id":"example.theme"}')
        data = bundle.getvalue()
        row["sha256"] = digest(data)
        with self.assertRaisesRegex(ValueError, "nested extension"):
            catalog.build(encode([row]), encode([self.de]), self.registry, [],
                          Mock(return_value=data))
