"""Validate declarative template resources without extracting or executing them."""
import re

from common import matches, read_json, require, text

LOCAL_ID = r"[a-z0-9_-]+"
KEY = r"[A-Za-z][A-Za-z0-9._-]*"
# Same subset of BCP 47 as plinth-config (language, script, region, variants).
LOCALE = re.compile(r"[a-z]{2,3}(?:-[a-z]{4})?(?:-[a-z]{2}|-[0-9]{3})?"
                    r"((?:-[a-z0-9]{5,8}|-[0-9][a-z0-9]{3})*)")
MAX_TEMPLATES = 256
MAX_BYTES = 1024 * 1024
UNSAFE_LABEL = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028-\u202e\u2066-\u2069\ud800-\udfff]")


def locale_tables(archive, files):
    tables = {}
    for path, size in files.items():
        tag = re.fullmatch(r"locales/([^/]+)\.json", path)
        if not tag:
            continue
        locale = LOCALE.fullmatch(tag[1].lower())
        require(locale, "invalid locale tag")
        variants = locale[1].split("-")
        require(len(set(variants)) == len(variants), "duplicate locale variant")
        require(len(tables) < 32 and size <= 64 * 1024, "locale limits exceeded")
        table = read_json(archive.read(path).decode("utf-8"))
        require(isinstance(table, dict) and all(re.fullmatch(KEY, k) and isinstance(v, str)
                                               for k, v in table.items()), "invalid locale table")
        tables[tag[1].lower()] = table
    # The catalog stores one name. The desktop resolves the rest in the user's language.
    return [tables[t] for t in sorted(tables, key=lambda t: (t != "en-us", t != "en", t))]


def label(tables, value, limit=80, required=True):
    def check(s):
        require(isinstance(s, str) and len(s) <= limit and (s.strip() or not required)
                and not UNSAFE_LABEL.search(s), "invalid template or panel label")

    check(value)
    key = re.fullmatch(f"%({KEY})%", value)
    if not key:
        return value
    values = [t[key[1]] for t in tables if key[1] in t]
    require(values, f"missing translation for {value}")
    for translated in values:
        check(translated)
    return values[0]


def check_templates(archive, files, items, name):
    templates = items.get("templates", [])
    require(1 <= len(templates) <= MAX_TEMPLATES, "expected 1 to 256 templates")
    tables = locale_tables(archive, files)
    ids = set()
    checked = set()
    for template in templates:
        require(isinstance(template, dict) and template.keys() == {"id", "title", "path"},
                "invalid template fields")
        key = matches(LOCAL_ID, template["id"])
        require(key not in ids, "duplicate template ID")
        ids.add(key)
        label(tables, template["title"])
        path = template["path"]
        # checked_files has already rejected links and non-portable archive paths.
        require(isinstance(path, str) and path in files and files[path] <= MAX_BYTES
                and path.lower().endswith((".md", ".markdown")), "missing or invalid Markdown file")
        if path not in checked:
            body = archive.read(path).decode("utf-8").lstrip("\ufeff")
            require("\0" not in body, f"NUL in {path}")
            require(re.sub(r"\{\{\s*cursor\s*\}\}", "", body).strip(), f"empty template {path}")
            checked.add(path)

    if "panels" in items:
        require(len(items["panels"]) == 1, "expected one panel")
        panel = items["panels"][0]
        fields = {"id", "title", "actions"}
        require(isinstance(panel, dict) and fields <= panel.keys() <= fields | {"description"},
                "invalid panel fields")
        matches(LOCAL_ID, panel["id"])
        label(tables, panel["title"])
        label(tables, panel.get("description", ""), 240, required=False)
        actions = panel["actions"]
        require(isinstance(actions, list) and 1 <= len(actions) <= len(ids)
                and all(isinstance(i, str) and i in ids for i in actions)
                and len(set(actions)) == len(actions), "expected unique local template actions")
    return text(label(tables, name), 80)
