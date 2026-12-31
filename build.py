#!/usr/bin/env python3
"""Build the Shortcut Manager package (.spk) for DSM 7. Requires Pillow."""
import argparse
import hashlib
import io
import json
import re
import tarfile
import time
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent
VERSION = "0.2.5-0009"
APP = "SYNO.SDS.ShortcutManager"
ICON_SIZES = (16, 24, 32, 48, 64, 72, 256)

NOOP = b"#!/bin/sh\nexit 0\n"
REBUILD = b"""#!/bin/sh
exec python3 -B "$SYNOPKG_PKGDEST/bin/links.py" rebuild
"""
# DSM also calls this script with "stop" and "status", which need no action.
START_STOP = b"""#!/bin/sh
[ "$1" = start ] || exit 0
exec python3 -B "$SYNOPKG_PKGDEST/bin/links.py" rebuild
"""
SCRIPTS = {
    "preinst": NOOP,
    "postinst": REBUILD,
    "preuninst": NOOP,
    "postuninst": NOOP,
    "preupgrade": NOOP,
    "postupgrade": REBUILD,
    "start-stop-status": START_STOP,
}


def make_tar(files, mode):
    """Create a tar from {path: (data, permissions)}, adding parent directories."""
    buf = io.BytesIO()
    now = int(time.time())
    seen = set()
    with tarfile.open(fileobj=buf, mode=mode, format=tarfile.GNU_FORMAT) as tar:
        for name, (data, perm) in files.items():
            for parent in reversed(list(Path(name).parents)[:-1]):
                if parent not in seen:
                    seen.add(parent)
                    ti = tarfile.TarInfo(str(parent))
                    ti.type, ti.mode, ti.mtime = tarfile.DIRTYPE, 0o755, now
                    tar.addfile(ti)
            ti = tarfile.TarInfo(name)
            ti.size, ti.mode, ti.mtime = len(data), perm, now
            tar.addfile(ti, io.BytesIO(data))
    return buf.getvalue()


def render_icons():
    """Return {size: PNG data} of the app icon, exported from icon.svg at 1024x1024."""
    icons = {}
    with Image.open(ROOT / "assets" / "icon.png") as source:
        source = source.convert("RGBA")
        for size in ICON_SIZES:
            buf = io.BytesIO()
            source.resize((size, size), Image.LANCZOS).save(buf, "PNG")
            icons[size] = buf.getvalue()
    return icons


def app_config(version):
    """Return the DSM desktop config that declares the window."""
    common = {"title": "Shortcut Manager", "icon": "images/app_{0}.png", "version": version}
    return json.dumps({"manager.js": {
        f"{APP}.Instance": {
            **common,
            "type": "app",
            "appWindow": f"{APP}.MainWindow",
            "allowMultiInstance": False,
            "allUsers": False,
            "depend": [f"{APP}.MainWindow"],
        },
        f"{APP}.MainWindow": {**common, "type": "lib", "depend": []},
    }}, indent=2).encode()


def build(version, out):
    """Write the package to the out directory and return its path."""
    icons = render_icons()
    payload = {}
    for path in sorted((ROOT / "package").rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            mode = 0o755 if path.suffix in (".cgi", ".py") else 0o644
            payload[path.relative_to(ROOT / "package").as_posix()] = (path.read_bytes(), mode)
    # config.base is the pristine copy that links.py extends with the links.
    payload["ui/config"] = payload["ui/config.base"] = (app_config(version), 0o644)
    # DSM scales icons with CSS, but only requests a large one from 150% display
    # scaling on. Large images under the smaller names stay sharp at 125% too.
    for size in ICON_SIZES:
        payload[f"ui/images/app_{size}.png"] = (icons[size if size < 32 else 256], 0o644)
    package = make_tar(payload, "w:gz")

    info = {
        "package": "ShortcutManager",
        "version": version,
        "os_min_ver": "7.0-40000",
        "arch": "noarch",
        "maintainer": "elmodos",
        "maintainer_url": "https://github.com/elmodos/dsm-shortcut-manager",
        "displayname": "Shortcut Manager",
        "description": "Add custom links to the DSM desktop, with your own icons and overlays",
        "dsmuidir": "ui",
        "dsmappname": f"{APP}.Instance",
        "ctl_stop": "yes",  # the window restarts the package to apply changes
        "checksum": hashlib.md5(package).hexdigest(),
    }
    spk = {
        "INFO": ("".join(f'{k}="{v}"\n' for k, v in info.items()).encode(), 0o644),
        "package.tgz": (package, 0o644),
        "PACKAGE_ICON.PNG": (icons[64], 0o644),
        "PACKAGE_ICON_256.PNG": (icons[256], 0o644),
        "conf/privilege": (b'{"defaults": {"run-as": "package"}}\n', 0o644),
    }
    for name, script in SCRIPTS.items():
        spk[f"scripts/{name}"] = (script, 0o755)

    out.mkdir(parents=True, exist_ok=True)
    target = out / f"ShortcutManager-{version}.spk"
    target.write_bytes(make_tar(spk, "w:"))
    return target


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--version", default=VERSION, help="default: %(default)s")
    p.add_argument("--out", type=Path, default=ROOT / "dist", help="default: dist")
    a = p.parse_args()
    if not re.fullmatch(r"\d+(\.\d+)*-\d+", a.version):
        p.error("--version must look like 1.0.0-0001")
    print(build(a.version, a.out))


if __name__ == "__main__":
    main()
