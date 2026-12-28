"""Catalog limits and metadata shared by the two publication paths."""
import hashlib
import json
import re

REPO = "DEEIX-AI/plinth-extensions"
MAX = 20 * 1024 * 1024
CATEGORIES = {
    "themes": "themes",
    "styleOverlays": "themes",
    "iconThemes": "icons",
    "localizations": "languages",
}
ID = r"[a-z0-9][a-z0-9_-]*(?:\.[a-z0-9][a-z0-9_-]*)+"
SEGMENT = r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,126}"
VERSION = r"(?:0|[1-9]\d{0,8})(?:\.(?:0|[1-9]\d{0,8})){2}"
MINIMUM = VERSION + r"(?:-(?:alpha|beta|rc)\.(?:0|[1-9]\d{0,8}))?"
PACK_VERSION = VERSION + r"(?:\+rev\.[1-9]\d{0,8})?"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def matches(pattern, value):
    require(isinstance(value, str) and re.fullmatch(pattern, value, re.ASCII),
            f"invalid value {value!r}")
    return value


def text(value, limit):
    require(isinstance(value, str) and 0 < len(value) <= limit
            and value.strip() == value and value.isprintable(), "invalid display text")
    return value


def read_json(data):
    def unique(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs), "duplicate JSON key")
        return obj

    def invalid(token):
        raise ValueError(f"invalid JSON number {token}")

    return json.loads(data, object_pairs_hook=unique, parse_constant=invalid)


def digest(data):
    return hashlib.sha256(data).hexdigest()
