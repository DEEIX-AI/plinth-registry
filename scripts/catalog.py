"""Merge already published Plinth releases and reviewed registrations."""
import argparse
import json
from pathlib import Path
import subprocess

from common import (CATEGORIES, ID, MAX, MINIMUM, PACK_VERSION, REPO, SEGMENT,
                    VERSION, check_minimum, check_platforms, digest, matches, read_json, release_id, require, text)
from submission import checked_zip, community, package_info

LIMIT = 2 * 1024 * 1024
HASH = "[a-f0-9]{64}"
FIELDS = {"id", "name", "version", "official", "repository", "tag", "asset",
          "sha256", "minPlinth", "summary", "categories", "permissions"}


def version(value):
    base, _, revision = matches(PACK_VERSION, value).partition("+rev.")
    return (*map(int, base.split(".")), int(revision or 0))


def validate_release(row):
    require(isinstance(row, dict) and FIELDS <= row.keys() <= FIELDS | {"languageHistory", "themePreview", "platforms"},
            "invalid index fields")
    check_platforms(row)
    key = release_id(row["id"])
    official = key.startswith("plinth.")
    require(len(key) <= 80 and row["official"] is official, f"{key}: reserved namespace")
    repo = matches(SEGMENT + "/" + SEGMENT, row["repository"])
    require((repo.casefold() == REPO.casefold()) == official, f"{key}: invalid publisher")
    matches(SEGMENT, row["tag"])
    matches(SEGMENT + r"\.zip", row["asset"])
    matches(HASH, row["sha256"])
    matches(MINIMUM, row["minPlinth"])
    text(row["name"], 80)
    require(isinstance(row["summary"], dict) and row["summary"].keys() == {"en", "zh"},
            f"{key}: invalid summary")
    for label in row["summary"].values():
        text(label, 240)
    cats = row["categories"]
    require(isinstance(cats, list) and cats and len(set(cats)) == len(cats)
            and set(cats) <= set(CATEGORIES.values()) and row["permissions"] == [],
            f"{key}: invalid category or permissions")
    check_minimum(cats, row["minPlinth"])
    if "themePreview" in row:
        colors = row["themePreview"]
        require("themes" in cats and isinstance(colors, dict) and
                colors.keys() == {"frame", "card", "text", "textMuted", "accent", "selection"},
                f"{key}: invalid preview")
        for color in colors.values():
            matches("#[a-fA-F0-9]{6}", color)
    if not official or cats != ["languages"]:
        matches(VERSION, row["version"])
        require("languageHistory" not in row, f"{key}: invalid history")
        return

    current = matches(PACK_VERSION, row["version"])
    tag = f"{key}-plinth-v{current.replace('+rev.', '-r')}"
    history = row.get("languageHistory")
    require(key.startswith("plinth.locale-") and isinstance(history, list)
            and row["minPlinth"] == current.split("+")[0]
            and row["tag"] == tag and row["asset"] == tag + ".zip",
            f"{key}: invalid language release")
    last = (0, 1, 2)
    for item in history:
        require(isinstance(item, dict) and item.keys() == {"version", "sha256"},
                f"{key}: invalid language history")
        matches(HASH, item["sha256"])
        host = version(item["version"])[:3]
        require(host > last, f"{key}: invalid language history order")
        last = host
    require(version(current)[:3] > last, f"{key}: invalid target version")


def parse(data):
    require(len(data) <= LIMIT, "index too large")
    obj = read_json(data)
    require(isinstance(obj, dict) and obj.keys() == {"schema", "extensions"}
            and type(obj["schema"]) is int and obj["schema"] == 1, "unsupported schema")
    rows = obj["extensions"]
    require(isinstance(rows, list) and 0 < len(rows) <= 1000, "invalid release count")
    for row in rows:
        validate_release(row)
    require(len({r["id"] for r in rows}) == len(rows), "duplicate ID")
    require(len({r["version"] for r in rows if "languageHistory" in r}) <= 1,
            "official packs must target one release")
    return rows


def check_update(prev, row):
    key = row["id"]
    require(prev["repository"] == row["repository"], f"{key}: publisher changed")
    require(version(prev["version"]) <= version(row["version"]), f"{key}: version rollback")
    if row["version"] == prev["version"]:
        require(all(prev[k] == row[k] for k in ("tag", "asset", "sha256")),
                f"{key}: same version points to different asset")
    if "languageHistory" in prev:
        expected = list(prev["languageHistory"])
        if prev["minPlinth"] != row["minPlinth"]:
            expected.append({k: prev[k] for k in ("version", "sha256")})
        # A scheduled run can miss intermediate releases but cannot drop older hosts.
        history = row.get("languageHistory", [])
        require("languageHistory" in row and len(history) >= len(expected),
                f"{key}: missing language history")
        for old, new in zip(expected, history):
            require(old["version"].split("+")[0] == new["version"].split("+")[0]
                    and (old == new or version(old["version"]) < version(new["version"])),
                    f"{key}: changed language history")


def download(repo, tag, asset):
    url = f"https://github.com/{repo}/releases/download/{tag}/{asset}"
    return subprocess.check_output(["curl", "-q", "-fsSL", "--proto", "=https", "--proto-redir", "=https",
                                    "--max-time", "60", "--max-filesize", str(2 * MAX), "--", url])


def verify_official(row, fetch):
    data = fetch(REPO, row["tag"], row["asset"])
    require(digest(data) == row["sha256"], f"{row['id']}: checksum mismatch")
    with checked_zip(data) as (archive, files, manifest):
        name, groups = package_info(archive, files, manifest, row["minPlinth"])
        require(name == row["name"] and all(manifest.get(k) == row[k] for k in ("id", "version")),
                "official manifest mismatch")
        require(manifest.get("platforms") == row.get("platforms"), "official platforms mismatch")
        require(groups == row["categories"], "official categories mismatch")


def build(source, previous, registry, withdrawn, fetch=download, verify_all=False, checker=None):
    old = {r["id"]: r for r in parse(previous)}
    rows = parse(source)
    approved = {"plinth.book": ["themes"], "plinth.callouts": ["templates"]}
    require(all(r["official"] and ("languageHistory" in r
                or approved.get(r["id"]) == r["categories"]) for r in rows),
            "expected only approved official packages")
    require(isinstance(withdrawn, list) and all(matches(ID, k) for k in withdrawn)
            and len(set(withdrawn)) == len(withdrawn), "invalid withdrawal list")
    require(registry.is_dir() and not registry.is_symlink(), "missing registry")
    for path in sorted(registry.iterdir()):
        if path.name == "README.md":
            continue
        require(path.suffix == ".json" and path.stem not in withdrawn,
                f"unexpected or withdrawn registration: {path.name}")
        rows.append(community(path, fetch, checker))
    ids = {r["id"] for r in rows}
    require(not (ids & set(withdrawn)), "withdrawn ID")
    require(not (old.keys() - ids - set(withdrawn)), "missing release without withdrawal")
    for row in rows:
        prev = old.get(row["id"])
        if prev:
            check_update(prev, row)
        if row["official"] and (verify_all or prev != row):
            verify_official(row, fetch)
    data = (json.dumps({"schema": 1, "extensions": rows}, ensure_ascii=False, indent=2) + "\n").encode()
    parse(data)
    return data


def github(path):
    return subprocess.check_output(["gh", "api", "-H", "Accept: application/vnd.github.raw+json",
                                    f"repos/{REPO}/{path}"], timeout=60)


def official_records(revision, folder=None):
    """Read every release at one immutable commit, even if main changes during sync."""
    if folder:
        names = [p.name for p in folder.iterdir()]
    else:
        names = [item["name"] for item in read_json(github(f"contents/releases?ref={revision}"))]
    require(0 < len(names) <= 1000, "invalid official release count")
    rows = []
    for name in sorted(names):
        matches(ID + r"\.json", name)
        data = ((folder / name).read_bytes() if folder
                else github(f"contents/releases/{name}?ref={revision}"))
        row = read_json(data)
        require(row["id"] + ".json" == name, "release record filename mismatch")
        rows.append(row)
    return json.dumps({"schema": 1, "extensions": rows}).encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--sync", action="store_true", help="resolve latest verified official releases")
    group.add_argument("--official", type=Path, help="read a local releases directory")
    parser.add_argument("--verify-all", action="store_true", help="also download unchanged official assets")
    parser.add_argument("--checker", type=Path, help="validate each community ZIP with a trusted Plinth xtask")
    args = parser.parse_args()
    previous = Path("index.json").read_bytes()
    if args.sync:
        revision = matches("[0-9a-f]{40}", read_json(github("commits?sha=main&path=releases&per_page=1"))[0]["sha"])
        source = official_records(revision)
    elif args.official:
        source = official_records(None, args.official)
    else:
        # PRs only check submissions. The protected snapshot is independent of upstream changes.
        rows = [r for r in parse(previous) if r["official"]]
        source = json.dumps({"schema": 1, "extensions": rows}).encode()
    result = build(source, previous, Path("plugins"),
                   read_json(Path("withdrawn.json").read_bytes()), verify_all=args.verify_all, checker=args.checker)
    out = Path("dist")
    out.mkdir(exist_ok=True)
    (out / "index.json").write_bytes(result)
    if args.sync:
        (out / "official.rev").write_text(revision + "\n")
    print(f"{len(parse(result))} extensions verified")


if __name__ == "__main__":
    main()
