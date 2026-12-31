#!/usr/bin/env python3
"""Create a package source for the DSM Package Center from a built .spk file.

The result is a static site: index.json is the catalog that DSM reads, and
index.html tells people how to add it.
"""
import argparse
import hashlib
import html
import json
import re
import shutil
import tarfile
from pathlib import Path

BASE_URL = "https://elmodos.github.io/dsm-shortcut-manager"
PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{name} for Synology DSM</title>
<link rel="icon" href="icon.png">
<style>
:root {{ color-scheme: light dark; }}
body {{ max-width: 38rem; margin: 3rem auto; padding: 0 1.25rem; font: 1rem/1.6 system-ui, sans-serif; }}
code {{ display: block; padding: .75rem 1rem; border: 1px solid #8886; border-radius: .5rem; overflow-wrap: anywhere; user-select: all; }}
</style>
</head>
<body>
<img src="icon.png" width="96" height="96" alt="">
<h1>{name}</h1>
<p>{description}.</p>
<h2>Install from Package Center</h2>
<ol>
<li>Open <b>Package Center → Settings → Package Sources</b> and press <b>Add</b>.</li>
<li>Enter any name and this location:<code>{base}/index.json</code></li>
<li>Open <b>Community</b> and install <b>{name}</b>.</li>
</ol>
<p>DSM then offers new versions as updates.</p>
<p>Version {version}: <a href="{spk}">download the .spk file</a> · <a href="{project}">source code and help</a></p>
</body>
</html>
"""


def read_spk(path):
    """Return the INFO fields and the large icon of a package."""
    with tarfile.open(path) as tar:
        info = tar.extractfile("INFO").read().decode()
        icon = tar.extractfile("PACKAGE_ICON_256.PNG").read()
    return dict(re.findall(r'^(\w+)="(.*)"$', info, re.M)), icon


def catalog_entry(info, spk, base):
    """Describe the package the way Package Center expects it."""
    data = spk.read_bytes()
    icon = f"{base}/icon.png"
    return {
        "package": info["package"],
        "version": info["version"],
        "dname": info["displayname"],
        "desc": info["description"],
        "link": f"{base}/{spk.name}",
        "md5": hashlib.md5(data).hexdigest(),
        "size": len(data),
        "thumbnail": [icon],
        "thumbnail_retina": [icon],
        "snapshot": [f"{base}/window.png"],
        "maintainer": info["maintainer"],
        "maintainer_url": info["maintainer_url"],
        "distributor": info["maintainer"],
        "distributor_url": info["maintainer_url"],
        "changelog": f'See {info["maintainer_url"]}/releases',
        "os_min_ver": info["os_min_ver"],
        "firmware": info["os_min_ver"],
        # The package has no wizards, so DSM may install, start and upgrade it at once.
        "qinst": True,
        "qstart": True,
        "qupgrade": True,
        "start": True,
        "deppkgs": None,
        "conflictpkgs": None,
        "download_count": 0,
        "price": 0,
        "type": 0,
        "thirdparty": True,
        "beta": False,
    }


def write_site(spk, out, base=BASE_URL):
    info, icon = read_spk(spk)
    out.mkdir(parents=True, exist_ok=True)
    shutil.copy(spk, out)
    shutil.copy(Path(__file__).resolve().parent / "docs" / "window.png", out)
    (out / "icon.png").write_bytes(icon)
    catalog = {"packages": [catalog_entry(info, spk, base)]}
    (out / "index.json").write_text(json.dumps(catalog, indent=2) + "\n")
    values = {"name": info["displayname"], "description": info["description"], "base": base,
              "version": info["version"], "spk": spk.name, "project": info["maintainer_url"]}
    page = PAGE.format(**{k: html.escape(v) for k, v in values.items()})
    (out / "index.html").write_text(page, encoding="utf-8")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("spk", type=Path)
    p.add_argument("--out", type=Path, default=Path("site"), help="default: site")
    a = p.parse_args()
    write_site(a.spk, a.out)


if __name__ == "__main__":
    main()
