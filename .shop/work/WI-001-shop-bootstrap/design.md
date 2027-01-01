# WI-001 design

WI-001 adds no app feature. It adds repository files, checks and the baseline review,
so most of the app-design sections below are "none".

## User flows
- **Contributor:**
  1. reads CONTRIBUTING.md and installs the system packages;
  2. creates the venv and runs `pre-commit install`;
  3. makes a change, and the hooks run on each commit;
  4. opens a PR, which pre-fills the checklist;
  5. CI runs lint, the secret scan and the tests.
  - Where it can go wrong: Go isn't installed. pre-commit then tries to download one for the hook's build, and without the network the commit stops with pre-commit's own error. CONTRIBUTING.md names the Go package for each distro. (Until revision 2's QA-41 fix, this was gitleaks not being installed.)
- **Security researcher:** reads SECURITY.md and uses Security tab → Report a vulnerability. The issue chooser also links to that form, so nobody has to file a public issue first.
- **Bug reporter:** opens New issue and gets the bug form. It asks for the game, the Lutris type, the distro, the app version, steps and the log, all with plain-language hints.

## Wireframes (one per screen; states: empty, loading, error, success)
None: no app screens change. The GitHub forms are laid out by GitHub. Their field order, top to bottom: what happened → steps → game → Lutris → distro → version → log.

## Screen text (exact copy for every state, button and error)
| Screen or error | State | Exact text |
| --- | --- | --- |
| Issue chooser | contact link | "Report a security problem privately" / "Please don't open a public issue for security problems. See SECURITY.md." |
| Bug form | intro | "Thanks for reporting! The details below help us reproduce the problem. **Security problem?** Please don't file it here: see SECURITY.md." |
| Pre-commit | Go missing and no network | pre-commit's own message, "An unexpected error has occurred: URLError: …", and the commit doesn't go through; CONTRIBUTING.md gives the install command |
| Pre-commit | a `.gitleaksignore` in the checkout | "There is a .gitleaksignore in the top folder. gitleaks reads it, so it could hide a secret. Move it away, then commit again" |
| Pre-commit | a gitleaks that misses a staged test secret (only when the script is run outside pre-commit) | "This gitleaks missed a test secret staged for it, so it would miss yours." then "Until 8.20.0, gitleaks scans the history here, not your staged changes ("gitleaks version" printed "…"). Run the hook through pre-commit, which builds its own gitleaks, as CONTRIBUTING.md shows" |

## Text-handling rules (fields that are searched, sorted, compared or unique)
None: this item adds no app input fields.

## Design tokens
None changed. The app keeps the Qt Fusion palette it already uses; the Designer's baseline review records what it is today.

## Architecture and API (Developer)
- **CI** (`.github/workflows/ci.yml`) has three independent jobs on `ubuntu-24.04`, the same Ubuntu release as the shop's verification environment:
  - `lint`: ruff 0.17.8, pinned, plus shellcheck;
  - `secrets`: gitleaks 8.30.1, downloaded from its release and checked against its SHA-256, scanning the full history (`fetch-depth: 0`);
  - `test`: a matrix of Python 3.11 (the oldest supported) and 3.13. It installs 7zip, libarchive-tools and the Qt runtime libraries from apt, installs CI's hash-locked packages (`pip install --require-hashes -r requirements/ci.txt`), then the app itself with `pip install --no-deps --no-build-isolation -e .`, so nothing more is fetched; `pip check` confirms the set is complete. It runs pytest offscreen. (Round 1 changed this from the unpinned `pip install -e '.[gui,dev,gui-dev]'` the first design had: SEC-6, CI half.)
- **CI security:**
  - `permissions: contents: read`;
  - every action pinned to a full commit SHA with the tag in a comment;
  - `persist-credentials: false`;
  - no `pull_request_target`, and no untrusted `${{ }}` expressions inside `run:`.
- **Pre-commit:** the pre-commit-hooks basics, ruff-check 0.17.8 and shellcheck-py 0.11.0.1.
  - **gitleaks (revised 2027-01-01, owner's decision on QA-41):** the hook is a local `language: golang` hook with `additional_dependencies: ["github.com/zricethezav/gitleaks/v8@v8.30.1"]`. pre-commit builds that release once, with the contributor's Go (or one it downloads when there is none), and puts it first on the hook's PATH. Go's checksum database checks the module. The first design ran the contributor's gitleaks (`language: system`) to spare contributors a Go toolchain; three retests of QA-41 showed that the contributor's environment (PATH, a version manager's pin or variable, a relative PATH entry) can hand the hook a gitleaks that reads the history, so the owner chose the pinned build (swarm note in `.shop/private/`).
  - `tools/gitleaks-staged.sh` still stages a test secret first and scans only if gitleaks finds it, running the same file from the same folder with the same variables (less git's own). It gives gitleaks its own rules (`--config` with `[extend] useDefault = true`), stops at a `.gitleaksignore` in the checkout (QA-43), and keeps the check clear of git's default attributes and ignore files and a relative TMPDIR (QA-44).
  - Measured: the first commit takes 23 s with Fedora 45's Go 1.27.5 and 30 s with Ubuntu 24.04's Go 1.22.2 (which fetches the Go 1.24.11 toolchain gitleaks needs from the module proxy), and leaves about 25 MB in pre-commit's cache and 190 MB in Go's build cache. Not run: pre-commit's own Go download, as go.dev isn't reachable from the shop's container.
- **`[tool.ruff.lint] select = ["F"]`** in pyproject.toml. Ruff 0.17's built-in defaults report 133 issues on main, against 0 with the pyflakes rules the project has always used. Pinning the rule set keeps "what passes" from changing with a ruff upgrade. Widening the rules is a backlog item.
- **License metadata:** no `license =` field is added to pyproject.toml.
  - setuptools already puts LICENSE into the wheel (verified: `License-File: LICENSE`).
  - The other two ways each carry a build risk for users:
    - the old table form is deprecated and due to become an error in setuptools;
    - the new SPDX string needs setuptools ≥ 77, and older pips may not read its metadata.
  - Rule 0: the lower-risk choice is not to touch the build.
- **`tests/test_repo_hygiene.py`** automates AC-1 to AC-8. It also stops drift: CI, pre-commit and CONTRIBUTING.md must name the same ruff version, and every image in the repo must appear in ASSETS.md.

## New dependencies (need · maintenance · license)
All are dev and CI tools. Nothing is added to what users install.

| Tool | Need | Maintenance | License |
| --- | --- | --- | --- |
| ruff 0.17.8 | lint, already used by hand | Astral, frequent releases | MIT |
| pre-commit | runs the checks on commit | active | MIT |
| pre-commit-hooks v6.0.0 | whitespace, YAML/TOML, merge-conflict and big-file checks | active | MIT |
| shellcheck-py v0.11.0.1 | shellcheck for pre-commit | active | MIT (wrapper); ShellCheck is GPL-3.0, run as a tool and not linked or shipped |
| gitleaks 8.30.1 | secret scan (CI's release download, and the hook's own build from the Go module) | active | MIT |
| Go (contributor's machine only) | builds the hook's gitleaks once | Go team, active | BSD-3-Clause |
| actions/checkout v7.0.1, actions/setup-python v7.1.0 | CI | GitHub | MIT |
| uv (contributor's machine only) | regenerates the hash-locked `requirements/*.txt`; CI doesn't use it | Astral, active | MIT or Apache-2.0 |

**CI's Python packages** are locked with hashes in `requirements/ci.txt`: PyYAML 6.0.5 (MIT), PySide6-Essentials and shiboken6 6.12.1 (LGPL-3.0, used as a library, not shipped), pytest 9.2.0 (MIT), pytest-qt 4.5.0 (MIT), setuptools 84.2.1 (MIT) and their dependencies. `requirements/lint.txt` locks ruff 0.17.8. These are the versions the suite was run with; users' installs are unchanged (`install.sh` is WI-004's).

## Data model (DBA): tables, constraints, indexes, ER sketch
No change. The DBA's baseline review of the existing manifest (schema v3) is in `dba-review.md`.

## Migration and rollback plan
None: no schema change. Rolling back WI-001 means reverting its commit; nothing in it changes app behaviour.

## Threat model summary (Security; details in .shop/private/)
- **What it protects:** the user's game folder, Wine prefix and home folder; the integrity of the manifest; and the promise that the app never changes or deletes a file it didn't create.
- **Main trust boundary:** mod archives from public sites, with their names, links, FOMOD XML and plugin headers. Lutris configs and file names in the game folder are a second one.
- **Highest-risk paths:** extraction (path escape, links, archive bombs), deploy/purge/repair (deleting or overwriting the wrong file, races), subprocess calls (7z, bsdtar, wine, flatpak), and text from mods shown in the terminal and the GUI.
- **Already built in:**
  - checks on the archive listing before extraction, links in archives removed, and a free-space check;
  - manifest-recorded placement with a crash journal;
  - plain-text GUI labels, and control characters made visible in the terminal;
  - a size limit on XML.
- **CI-specific mitigations (this item):** read-only token, SHA-pinned actions, no credentials kept after checkout, and a checksum-verified tool download.
- **Independent red team's summary (round 1, main 9727b69):**
  - **Trust levels:**
    - Mod archives from public sites are untrusted: their file names, links, sizes, FOMOD XML and plugin headers.
    - Lutris configs and game-folder names are semi-trusted.
    - The app's own records belong to the same user and are trusted, but the app must stop safely if they are damaged.
  - **Assets:** the user's files outside the game and app folders, the game's original files, the user's lines in `plugins.txt`, the app's records, free disk space, and the honesty of what the user is shown.
  - **Requirements:**
    - Only regular files are extracted, and nothing follows a link the archive created.
    - Extraction size and file count are bounded, and only zip, 7z and rar are accepted.
    - FOMOD parsing is bounded and never resolves entities.
    - Every query is parameterised, and no shell is used.
    - Text from archives is escaped before it reaches the terminal, the log or the GUI.
    - Deploy removes only links it recorded and only moves originals to backups.
    - Deleting is limited to the app's own folders.
  - **Accepted by design:** mods are code. DLL and script-extender plugins run inside Wine with the user's full rights, which no mod manager can prevent.
  - **CI:** a read-only token and pinned actions. CI's installs come from hash-locked lock files (added in round 1).
  - **Result:** 6 findings, details private: 1 Critical, 1 Medium, 4 Low. Five are pre-existing in app code this item doesn't touch, and are scheduled as WI-002 onward in `.shop/backlog.md`. The sixth, SEC-6, has two halves: one pre-existing and scheduled, the other CI's unpinned installs. That CI half came from this item's own first `ci.yml` (2137c79), was fixed in round 1 (add4767), and was verified by Security.

## Test plan (QA)
| AC | Test type | Test data | Expected result |
| --- | --- | --- | --- |
| AC-1 | unit + build | LICENSE; `pip wheel .` | MIT text; wheel lists `License-File: LICENSE` (`test_ac1_license_is_the_full_mit_text`) |
| AC-2 | unit + manual | CONTRIBUTING.md | every check command listed; each run on the branch exits 0 (`test_ac2_*`) |
| AC-3 | unit | SECURITY.md, CODE_OF_CONDUCT.md | reporting route present; no placeholder (`test_ac3_*`) |
| AC-4 | integration (git) | `.shop/private/x`, `.env`, `.env.local`, `.coverage`, `.env.example` | first four ignored, `.env.example` not (`test_ac4_*`) |
| AC-5 | unit + actionlint + local run | ci.yml | jobs, pins, permissions and hash-locked installs as designed (`test_ac5_*`); actionlint 0 errors; each step's command passes locally on Ubuntu 24.04 with Python 3.11 and 3.13 |
| AC-6 | tool run | whole tree | `pre-commit run --all-files` all Passed (`test_ac6_*` checks the config) |
| AC-7 | unit | templates | fields present; YAML valid (`test_ac7_*`) |
| AC-8 | unit + git | CHANGELOG.md, ASSETS.md | Keep a Changelog layout; every image listed (`test_ac8_*`) |
| AC-9 | inspection | `.shop/` | five role reviews present; ledger rows for every finding; nothing private outside `.shop/private/` (secret scan and grep) |
| AC-10 | regression | full suite | every main test passes; `git diff main --stat` touches no app code |

## Assets (Artist): asset · source · license
No new assets. Existing ones are recorded in ASSETS.md: the icon is an original SVG, and the four screenshots come from the app via `tools/make_screenshots.py` with invented data. All are MIT. The Artist's baseline review is in `artist-review.md`.

## Assumptions for the owner to confirm
See intake.md. Added at design time: no `license =` field in pyproject.toml, for the build-risk reason above.
