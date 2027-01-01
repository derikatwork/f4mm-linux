# Changelog

All notable changes to BETH Mod Manager are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- MIT license, contributing guide, code of conduct and security policy.
- Continuous integration on every push to `main` and every pull request: lint, shell
  lint, a secret scan of the full history, and the full test suite on Python 3.11 and 3.13.
- Pre-commit checks matching CI, a pull request template, and bug and feature forms.
- CI installs its Python packages from hash-locked lists (`requirements/`).
- `ASSETS.md`, recording the source and license of every image in the repository.

### Fixed

- A zip made on Windows, whose folder names differ only in case, now unpacks to the same
  folder spelling on every Linux filesystem.

## 0.1.0 — not yet tagged

The first version, built in four phases between October and November 2026.

### Added

- **Finding games:**
  - Fallout 4, Skyrim Special Edition, Skyrim LE, Fallout: New Vegas, Fallout 3, Oblivion and Starfield, installed through Lutris (GOG or any other store), including Flatpak Lutris;
  - the Wine prefix, the user folder and the game's Data folder are worked out from the Lutris config.
- **Installing mods:**
  - mods install from 7z, zip and rar archives, or from a folder;
  - archives are checked before anything is extracted;
  - `.rar` files fall back to bsdtar where 7-Zip can't read them.
- **FOMOD installers:** a wizard on the command line and in the desktop app, with the choices remembered for the next install.
- **Deploying:**
  - each mod file is linked into the game folder (symlink or hardlink);
  - every link is recorded in an SQLite manifest, and the lowest mod in the list wins;
  - a dry-run mode shows what would happen without writing anything;
  - also purge (back to vanilla), verify and repair, and recovery after an interrupted run.
- **Plugins:**
  - plugins.txt follows what is deployed, in each game's format;
  - the file is backed up before every write, with load-order commands and a warning for a missing master.
- **Check links:** Wine is run (inside the Flatpak for Flatpak Lutris games) to make sure the game can read the links.
- **Desktop app:** written with PySide6, with a Mods tab, a Plugins tab, an install dialog and an applications menu entry.
- **`install.sh`:** for Ubuntu-based distributions and Fedora 45. It installs, updates and uninstalls the app.
- **README:** a step-by-step walkthrough for terminal beginners, with screenshots.

### Security

- **Archives:** an archive with absolute paths or `..`, or one that unpacks to more than the free disk space, is refused before anything is extracted. Links inside an archive are removed.
- **Untrusted names:** names from archives can't drive the terminal (control characters are shown, not sent) or the desktop app (names are shown as plain text).
- **FOMOD:** XML has a size limit, and outside references in it are never loaded.
- **Link check:** it refuses to run when the game's path has a character `cmd` would read as a command.
