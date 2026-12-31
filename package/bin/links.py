#!/usr/bin/env python3
"""Store custom links and publish them in the DSM desktop config.

Everything lives in the package's var directory, which survives upgrades:

  draft.json    what the user is editing, may be incomplete
  applied.json  the links to show on the desktop, plus their icon names
  sources/      uploaded logos, used to redraw the icons
  icons/        finished icons for the applied links

"links.py rebuild" generates ui/config and ui/images/links from applied.json.
It runs whenever the package starts, because that is also when DSM drops its
cached copy of the config.
"""
import fcntl
import hashlib
import json
import os
import re
import shutil
import struct
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

PACKAGE = "ShortcutManager"
TARGET = Path(__file__).resolve().parent.parent
VAR = Path(os.environ.get("SYNOPKG_PKGVAR") or f"/var/packages/{PACKAGE}/var")
CONFIG = TARGET / "ui" / "config"
PUBLISHED_ICONS = TARGET / "ui" / "images" / "links"
DRAFT = VAR / "draft.json"
APPLIED = VAR / "applied.json"
SOURCES = VAR / "sources"
ICONS = VAR / "icons"

ICON_SIZES = (16, 24, 256)  # what the window renders
# Which icon to publish for each size DSM asks for. DSM scales icons with CSS,
# but only requests a large one from 150% display scaling on. Giving it the large
# one always keeps the desktop sharp at 125% too. The smallest sizes have their
# own simplified drawing.
PUBLISHED_SIZES = {16: 16, 24: 24, 32: 256, 48: 256, 64: 256, 72: 256, 256: 256}
REVISION = 2  # part of the published names, change it when the mapping changes
MAX_LINKS = 200
MAX_SOURCE = 512  # pixels
MAX_PNG = 2 * 1024 * 1024
HASH = re.compile(r"[0-9a-f]{32}")
COLOR = re.compile(r"#[0-9a-f]{6}")
CHOICES = {
    "who": ("all", "admins"),
    "kind": ("image", "letters"),
    "bg": ("none", "square", "circle"),
    "overlay": ("none", "arrow", "globe", "house", "cloud", "lock", "box"),
    "outline": ("none", "light", "dark"),
}


class Invalid(ValueError):
    """The request contains data that must not be stored."""


# --- files -----------------------------------------------------------------

def write_file(path, data):
    """Replace a file atomically, so nobody reads a partial one."""
    path.parent.mkdir(mode=0o755, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.chmod(tmp, 0o644)
        os.replace(tmp, str(path))
    except BaseException:
        os.unlink(tmp)
        raise


def write_json(path, data):
    write_file(path, json.dumps(data, indent=1).encode())


def read_json(path, default):
    try:
        return json.loads(path.read_text())
    except FileNotFoundError:
        return default


@contextmanager
def lock():
    with open(str(VAR / ".lock"), "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


# --- validation ------------------------------------------------------------

def png_size(data):
    """Return (width, height) of a PNG image or raise Invalid."""
    if len(data) > MAX_PNG:
        raise Invalid("The image is too large")
    if len(data) < 33 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        raise Invalid("Not a PNG image")
    return struct.unpack(">II", data[16:24])


def text(value, limit):
    if not isinstance(value, str) or len(value) > limit or re.search(r"[\x00-\x1f\x7f<>]", value):
        raise Invalid("A name or address is too long or contains forbidden characters")
    return value.strip()


def clean(link):
    """Return the known fields of a draft link, all of them checked."""
    if not isinstance(link, dict):
        raise Invalid("Bad link")
    if not re.fullmatch(r"[a-z0-9]{8}", str(link.get("id"))):
        raise Invalid("Bad link id")
    out = {"id": link["id"], "title": text(link.get("title"), 40), "url": text(link.get("url"), 2000)}
    for key, allowed in CHOICES.items():
        if link.get(key) not in allowed:
            raise Invalid(f"Bad value for {key}")
        out[key] = link[key]
    for key in ("bgColor", "ovColor"):
        if not COLOR.fullmatch(str(link.get(key))):
            raise Invalid(f"Bad value for {key}")
        out[key] = link[key]
    scale = link.get("scale")
    if type(scale) is not int or not 50 <= scale <= 100:
        raise Invalid("Bad value for scale")
    out["scale"] = scale
    image = link.get("image", "")
    if image and not (HASH.fullmatch(str(image)) and (SOURCES / f"{image}.png").is_file()):
        raise Invalid("Unknown image")
    out["image"] = image
    if link.get("removed") is True:
        out["removed"] = True
    return out


def clean_all(links):
    if not isinstance(links, list) or len(links) > MAX_LINKS:
        raise Invalid(f"Expected a list of at most {MAX_LINKS} links")
    links = [clean(link) for link in links]
    if len({link["id"] for link in links}) != len(links):
        raise Invalid("Duplicate link id")
    return links


def require_complete(link):
    if not link["title"]:
        raise Invalid("Every link needs a name")
    try:
        parts = urlsplit(link["url"])
        valid = parts.scheme in ("http", "https") and parts.hostname and parts.port != 0
    except ValueError:
        valid = False
    if not valid or re.search(r"[\s\"'\\]", link["url"]):
        raise Invalid(f"The address of {link['title']} is not valid")


# --- operations ------------------------------------------------------------

def load():
    applied = read_json(APPLIED, {"links": [], "icons": {}})["links"]
    return {"draft": read_json(DRAFT, applied), "applied": applied}


def save_draft(links):
    with lock():
        write_json(DRAFT, clean_all(links))


def add_source(data):
    """Store an uploaded logo and return its name."""
    if not 1 <= max(png_size(data)) <= MAX_SOURCE:
        raise Invalid("The image is too large")
    name = hashlib.sha256(data).hexdigest()[:32]
    write_file(SOURCES / f"{name}.png", data)
    return name


def read_source(name):
    if not HASH.fullmatch(name):
        raise Invalid("Unknown image")
    try:
        return (SOURCES / f"{name}.png").read_bytes()
    except FileNotFoundError:
        raise Invalid("Unknown image")


def apply(links, new_icons):
    """Make links the applied ones; new_icons maps link ids to {size: PNG}.

    Links without new icons keep the ones they already have.
    """
    with lock():
        links = [link for link in clean_all(links) if not link.pop("removed", False)]
        old_icons = read_json(APPLIED, {"icons": {}})["icons"]
        icons = {}
        for link in links:
            require_complete(link)
            images = new_icons.get(link["id"])
            if images is None:
                if link["id"] not in old_icons:
                    raise Invalid(f"{link['title']} has no icon")
                icons[link["id"]] = old_icons[link["id"]]
                continue
            if set(images) != set(ICON_SIZES):
                raise Invalid("Icon sizes are missing")
            for size, data in images.items():
                if png_size(data) != (size, size):
                    raise Invalid("Wrong icon size")
            # Named after the contents, so browsers never show an outdated icon.
            digest = hashlib.sha256(b"".join(images[s] for s in ICON_SIZES)).hexdigest()[:32]
            for size, data in images.items():
                write_file(ICONS / f"{digest}_{size}.png", data)
            icons[link["id"]] = digest
        write_json(APPLIED, {"links": links, "icons": icons})
        write_json(DRAFT, links)
        remove_unused(ICONS, {f"{d}_{s}.png" for d in icons.values() for s in ICON_SIZES})
        remove_unused(SOURCES, {f"{link['image']}.png" for link in links})


def remove_unused(directory, keep):
    if directory.is_dir():
        for path in directory.iterdir():
            if path.name not in keep:
                path.unlink()


def rebuild():
    """Publish the applied links in the directory that DSM reads."""
    applied = read_json(APPLIED, {"links": [], "icons": {}})
    config = json.loads((TARGET / "ui" / "config.base").read_text())
    names = set()
    PUBLISHED_ICONS.mkdir(mode=0o755, parents=True, exist_ok=True)
    entries = {}
    for link in applied["links"]:
        icon = applied["icons"][link["id"]]
        for size, rendered in PUBLISHED_SIZES.items():
            name = f"{icon}-{REVISION}_{size}.png"
            names.add(name)
            if not (PUBLISHED_ICONS / name).exists():
                shutil.copyfile(str(ICONS / f"{icon}_{rendered}.png"), str(PUBLISHED_ICONS / name))
        entries[f"com.shortcutmanager.{link['id']}"] = {
            "type": "url",
            "title": link["title"],
            "desc": link["url"],
            "icon": f"images/links/{icon}-{REVISION}_{{0}}.png",
            "url": link["url"],
            "allUsers": link["who"] == "all",
        }
    if entries:
        config[".url"] = entries
    write_json(CONFIG, config)
    remove_unused(PUBLISHED_ICONS, names)


if __name__ == "__main__":
    if sys.argv[1:] != ["rebuild"]:
        sys.exit("Usage: links.py rebuild")
    rebuild()
