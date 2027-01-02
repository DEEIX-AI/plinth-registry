"""Check a community registration and the exact bytes of its release ZIP."""
from contextlib import contextmanager
import io
from itertools import pairwise
from pathlib import Path
import re
import stat
import subprocess
import tempfile
import tomllib
import zipfile
import zlib

from common import (CATEGORIES, MAX, MINIMUM, REPO, SEGMENT, VERSION,
                    check_minimum, check_platforms, digest, matches, read_json, release_id, require, text)
from assets import check_assets
from templates import check_templates

FIELDS = {"id", "version", "repository", "tag", "asset", "sha256", "summary"}
MANIFEST = {"$schema", "id", "name", "version", "description", "platforms",
            "winc", "permissions", "contributes"}
README = {"readme", "readme.md", "readme.txt"}
LICENSE = {"license", "license.md", "license.txt", "copying", "copying.md", "copying.txt"}
DEVICE = re.compile(r"(?:con|prn|aux|nul|(?:com|lpt)[1-9¹²³])", re.IGNORECASE)
MAX_JSON = 256 * 1024


def registration(path):
    require(not path.is_symlink() and path.is_file() and path.stat().st_size <= MAX_JSON,
            "expected a regular registration file")
    meta = read_json(path.read_text(encoding="utf-8"))
    require(isinstance(meta, dict) and FIELDS <= meta.keys() <= FIELDS | {"minPlinth"},
            "invalid registration fields")
    key = release_id(meta["id"])
    require(path.name == key + ".json", "filename must match id")
    require(len(key) <= 80 and not key.startswith("plinth.") and not DEVICE.fullmatch(key.split(".")[0]),
            "reserved or invalid id")
    matches(VERSION, meta["version"])
    matches(MINIMUM, meta.setdefault("minPlinth", "0.1.0-beta.5"))
    repo = matches(SEGMENT + "/" + SEGMENT, meta["repository"])
    require(repo.casefold() != REPO.casefold(), "reserved repository")
    matches(SEGMENT, meta["tag"])
    matches(SEGMENT + r"\.zip", meta["asset"])
    matches("[a-f0-9]{64}", meta["sha256"])
    summary = meta["summary"]
    require(isinstance(summary, dict) and summary.keys() == {"en", "zh"}, "expected en/zh summary")
    for label in summary.values():
        text(label, 240)
    return meta


def checked_files(archive):
    entries = archive.infolist()
    require(0 < len(entries) <= 4096 and sum(f.file_size for f in entries) <= MAX,
            "package too large")
    seen = set()
    files = {}
    for item in entries:
        name = item.filename.removesuffix("/")
        kind = stat.S_IFMT(item.external_attr >> 16)
        require(item.orig_filename == item.filename and not item.flag_bits & 1
                and item.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                and kind in (0, stat.S_IFDIR if item.is_dir() else stat.S_IFREG)
                and name.casefold() not in seen and name.isprintable()
                and not re.search(r'[\\:<>"|?*]', name)
                and all(part and not part.startswith(".") and not part.endswith((" ", "."))
                        and not DEVICE.fullmatch(part.split(".")[0]) for part in name.split("/")),
                f"unsafe archive entry {name!r}")
        seen.add(name.casefold())
        if not item.is_dir():
            require(not name.casefold().endswith("/plugin.json"), "nested extension manifest")
            require(not {"examples", "testdata"}.intersection(name.casefold().split("/"))
                    and not name.casefold().endswith(".zip"),
                    "bundled examples, test data or ZIP")
            files[name] = item.file_size
    # A parent file would block the installer from creating its children.
    names = sorted(name.casefold() + "/" for name in files)
    require(not any(b.startswith(a) for a, b in pairwise(names)), "file used as directory")
    require("plugin.json" in files and files["plugin.json"] <= MAX_JSON, "missing or oversized plugin.json")
    require(archive.testzip() is None, "corrupt ZIP")
    return files


def package_info(archive, files, manifest, minimum):
    require(manifest.keys() <= MANIFEST and manifest.get("permissions", []) == [],
            "unsupported manifest field or permissions")
    for field in ("$schema", "winc", "description"):
        require(isinstance(manifest.get(field, ""), str), f"invalid {field}")
    check_platforms(manifest)
    name = text(manifest.get("name"), 80)
    items = manifest.get("contributes")
    require(isinstance(items, dict) and items.keys() <= CATEGORIES.keys()
            and all(isinstance(v, list) for v in items.values()), "unsupported contributions")
    if "localizations" in items:
        require(len(items) == 1 and len(items["localizations"]) == 1, "expected a standalone language")
        loc = items["localizations"][0]
        require(isinstance(loc, dict) and loc.keys() == {"locale", "name", "dir"}, "invalid localization")
        matches(r"[A-Za-z]{2,3}(-[A-Za-z0-9]{2,8})*", loc["locale"])
        text(loc["name"], 64)
        require(isinstance(loc["dir"], str)
                and any(f.endswith(".ftl") and f.rpartition("/")[0] == loc["dir"] and "/" in f
                        for f in files), "missing localization files")
        return name, ["languages"]

    docs = {name.casefold() for name, size in files.items() if size}
    require(docs & README and docs & LICENSE, "missing README or LICENSE")
    for field in ("themes", "styleOverlays"):
        for path in items.get(field, []):
            require(isinstance(path, str) and path in files, f"missing {field} file")
    native = [path for path in items.get("themes", []) if path.endswith(".toml")]
    for path in native:
        require(files[path] <= 256 * 1024, f"{path}: oversized theme")
        schema = tomllib.loads(archive.read(path).decode("utf-8")).get("schema_version")
        require(type(schema) is int and schema == 2, f"{path}: schema_version must be integer 2")
    ui_icons = check_assets(archive, items)
    if "templates" in items or "panels" in items:
        name = check_templates(archive, files, items, name)
    groups = sorted({CATEGORIES[k] for k, v in items.items() if v})
    require(groups, "no supported contributions")
    check_minimum(groups, minimum, ui_icons=ui_icons, native_theme=bool(native))
    return name, groups


def theme_preview(archive, themes):
    # A preview is optional. Only publish six RGB values, never the theme source.
    keys = ("frame", "card", "text", "textMuted", "accent", "selection")
    for path in dict.fromkeys(themes):
        if archive.getinfo(path).file_size > MAX_JSON:
            continue
        source = archive.read(path)
        try:
            if path.endswith(".toml"):
                theme = tomllib.loads(source.decode("utf-8"))
                if theme.get("color_scheme") == "auto":
                    theme = theme.get("dark")
                colors = theme.get("palette") if isinstance(theme, dict) else None
                if isinstance(colors, dict):
                    colors["textMuted"] = colors.get("text_muted")
            else:
                theme = read_json(source)
                colors = theme.get("colors") if isinstance(theme, dict) else None
        except (ValueError, RecursionError):
            continue
        if isinstance(colors, dict) and all(isinstance(colors.get(k), str)
                                            and re.fullmatch(r"#[0-9A-Fa-f]{6}", colors[k]) for k in keys):
            return {k: colors[k] for k in keys}
    return None


@contextmanager
def checked_zip(data: bytes):
    """Validate the archive and expose checked files and manifest without extraction."""
    require(len(data) <= 2 * MAX, "archive too large")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            files = checked_files(archive)
            manifest = read_json(archive.read("plugin.json").decode("utf-8"))
            require(isinstance(manifest, dict), "expected a manifest object")
            yield archive, files, manifest
    except (zipfile.BadZipFile, NotImplementedError, zlib.error, EOFError) as error:
        raise ValueError("invalid ZIP") from error


def check_with_plinth(checker, data):
    """Run only the trusted host checker. No author code or GitHub token enters the process."""
    with tempfile.TemporaryDirectory() as folder:
        archive = Path(folder) / "extension.zip"
        archive.write_bytes(data)
        subprocess.run([str(checker.resolve(strict=True)), "plugin", "check", str(archive)],
                       cwd=folder, env={"HOME": folder, "PLINTH_DATA_ROOT": folder, "TMPDIR": folder},
                       stdout=subprocess.DEVNULL, check=True, timeout=90)


def community(path: Path, download, checker=None) -> dict:
    meta = registration(path)
    data = download(meta["repository"], meta["tag"], meta["asset"])
    require(digest(data) == meta["sha256"], "checksum mismatch")
    with checked_zip(data) as (archive, files, manifest):
        require(manifest.get("id") == meta["id"] and manifest.get("version") == meta["version"],
                "identity mismatch")
        name, groups = package_info(archive, files, manifest, meta["minPlinth"])
        if checker is not None:
            check_with_plinth(checker, data)
        row = dict(meta, name=name, official=False, categories=groups, permissions=[])
        if "platforms" in manifest:
            row["platforms"] = manifest["platforms"]
        if preview := theme_preview(archive, manifest["contributes"].get("themes", [])):
            row["themePreview"] = preview
        return row
