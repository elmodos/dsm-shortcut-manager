<p align="center">
  <img src="assets/icon.png" width="128" height="128" alt="Shortcut Manager icon">
</p>

<h1 align="center">Shortcut Manager for Synology DSM</h1>

<p align="center">
  Put links to your other services on the DSM desktop, with icons that look at home there.
</p>

<p align="center">
  <a href="https://github.com/elmodos/dsm-shortcut-manager/actions/workflows/ci.yml"><img src="https://github.com/elmodos/dsm-shortcut-manager/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI status"></a>
</p>

<p align="center">
  <img src="docs/desktop.png" width="720" alt="DSM desktop with Home Assistant and Proxmox shortcuts next to Control Panel and File Station, and the Shortcut Manager window">
</p>

Shortcut Manager is a DSM 7 package. It opens as a window inside DSM, where you
add links to anything with a web address: Proxmox, Home Assistant, a router,
another NAS. Each link appears on the desktop and in the main menu like a
regular app and opens in a new browser tab.

## Features

- **Your own icons.** Upload a PNG, SVG, JPEG or WebP logo, or use letters.
- **Backgrounds, overlays and outlines.** Add a coloured square or circle, a
  small corner badge (arrow, globe, house, cloud, lock or box), and an outline
  for logos that get lost on the wallpaper.
- **Live preview** on dark and light backgrounds, in several sizes.
- **Batch changes.** Edits are kept as a draft until you press *Apply changes*.
- **Admin-only links** that other DSM users do not see.
- **Sharp icons** with fractional display scaling such as 125%.
- Links are kept when the package is upgraded.

## Requirements

- DSM 7.0 or later. Tested on DSM 7.2.2 (DS216j, ARM) and
  DSM 7.4.1 (x86-64).
- An administrator account. Only administrators can open the window.

## Installation

### From Package Center

This way DSM also offers new versions as updates.

1. Open **Package Center → Settings → Package Sources** and press **Add**.
2. Enter any name and this location:

   ```
   https://elmodos.github.io/dsm-shortcut-manager/index.json
   ```

3. Open **Community** and install **Shortcut Manager**.
4. Reload the DSM page and open **Shortcut Manager** from the main menu.

### From a file

Download the `.spk` file from the
[latest release](https://github.com/elmodos/dsm-shortcut-manager/releases/latest)
or [build it yourself](#building), then choose it in
**Package Center → Manual Install**.

The package is not signed by Synology, so DSM shows a warning about an unknown
publisher during installation.

## Usage

<p align="center">
  <img src="docs/window.png" width="720" alt="Shortcut Manager window: the list of links, icon preview, address, background, overlay, outline and size settings">
</p>

1. Press **Add link**, then enter a name and an address, including the port if
   the service uses one.
2. Choose an icon and adjust it until you like the preview.
3. Press **Apply changes**. DSM reloads and the window closes, so save your work
   in other DSM windows first.

Good to know:

- *Administrators only* hides the icon. It does not restrict access to the
  service itself.
- Uninstalling the package removes its links from DSM.

## Building

You need Python 3.8 or later and [Pillow](https://python-pillow.org).

```sh
python3 -m pip install -r requirements.txt
python3 build.py
```

The package is written to `dist/`. Run the tests on Linux with:

```sh
python3 -B -m unittest discover tests
```

### Releasing

Change `VERSION` in `build.py`, commit it, then push a tag with the same version:

```sh
git tag v1.2.3-0010
git push origin v1.2.3-0010
```

GitHub Actions runs the tests, builds the package, publishes the release and
updates the package source. It stops if the tag and `VERSION` differ.

## Project structure

| Path | Contents |
|---|---|
| `build.py` | Builds the `.spk` file |
| `feed.py` | Creates the package source for Package Center |
| `package/bin/links.py` | Stores the links and writes the DSM desktop config |
| `package/ui/api.cgi` | Backend of the window, checks the DSM session |
| `package/ui/manager.js` | DSM window and the *Apply changes* restart |
| `package/ui/index.html`, `page.js`, `page.css` | The interface inside the window |
| `assets/` | App icon, `icon.png` is exported from `icon.svg` at 1024×1024 |
| `docs/` | Screenshots |
| `tests/` | Tests of the backend and the package source |

## How it works

The package runs as its own unprivileged user, not as root. DSM reads desktop
links from a config file in the package and caches it, so *Apply changes* saves
the links and restarts the package through the same DSM API that Package Center
uses. The config is then generated again from the saved links. Icons are drawn
in your browser and stored on the NAS, and nothing is sent to other servers.

## License

[MIT](LICENSE)

This project is not affiliated with or endorsed by Synology Inc. Synology and
DSM are trademarks of Synology Inc. Other product
names and logos in the screenshots belong to their respective owners.
