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
  - Where it can go wrong: gitleaks' own 8.30.1 release isn't on PATH. A distro's package, a version manager's shim or another build doesn't count. The hook then refuses every commit and names the gitleaks it found, and CONTRIBUTING.md gives the install block, which checks the download's checksum.
- **Security researcher:** reads SECURITY.md and uses Security tab → Report a vulnerability. The issue chooser also links to that form, so nobody has to file a public issue first.
- **Bug reporter:** opens New issue and gets the bug form. It asks for the game, the Lutris type, the distro, the app version, steps and the log, all with plain-language hints.

## Wireframes (one per screen; states: empty, loading, error, success)
None: no app screens change. The GitHub forms are laid out by GitHub. Their field order, top to bottom: what happened → steps → game → Lutris → distro → version → log.

## Screen text (exact copy for every state, button and error)
| Screen or error | State | Exact text |
| --- | --- | --- |
| Issue chooser | contact link | "Report a security problem privately" / "Please don't open a public issue for security problems. See SECURITY.md." |
| Bug form | intro | "Thanks for reporting! The details below help us reproduce the problem. **Security problem?** Please don't file it here: see SECURITY.md." |
| Pre-commit, and CONTRIBUTING.md's secret-check block | no gitleaks on PATH | "gitleaks isn't on your PATH. Install gitleaks 8.30.1 as released, as CONTRIBUTING.md shows, then try again" |
| Pre-commit, and CONTRIBUTING.md's secret-check block | gitleaks on PATH, but none of them the release's file | "The first gitleaks on your PATH, <its path>, isn't the one CI runs (gitleaks 8.30.1 as released), and neither is any other there. Install that one as CONTRIBUTING.md shows, then try again" |
| Pre-commit, and CONTRIBUTING.md's secret-check block | a processor the release has no file for | "The commit hook and the secret-check block run gitleaks 8.30.1 as released for x86-64 and ARM64 PCs, and this one is <uname -m>" |
| Pre-commit | TMPDIR can't be used | mktemp's own error, then "Couldn't make a folder for gitleaks' rules (above): TMPDIR is "<TMPDIR>"" |
| Pre-commit | a `.gitleaksignore` in the checkout | "There is a .gitleaksignore in the top folder. gitleaks reads it, so it could hide a secret. Move it away, then commit again" |
| Pre-commit | git wrote an error to gitleaks, which then read nothing and passed (SEC-26); when gitleaks fails, its own lines alone | gitleaks' own lines, then "git printed an error (above), so gitleaks read nothing though it passed. Fix that and commit again" |
| CONTRIBUTING.md's secret-check block | pasted outside the top folder | "Paste this block from the top folder of your checkout, which holds tools/gitleaks-release.sh" |
| CONTRIBUTING.md's secret-check block, and CI | git wrote an error to gitleaks, which then read nothing and passed (SEC-26); when gitleaks fails, its own lines alone | "::error::git printed an error (above), so gitleaks read nothing though it passed. Fix that and run it again" |
| CI, secret-scan job | `tools/gitleaks-release.sh` doesn't name the x86-64 release's digest, on a line of its own | "::error::tools/gitleaks-release.sh doesn't name the x86-64 release's SHA-256, so the commit hook would refuse it" |
| CI, secret-scan job | `tools/gitleaks-release.sh` doesn't name the ARM64 release's digest, on a line of its own | "::error::tools/gitleaks-release.sh doesn't name the ARM64 release's SHA-256, so the commit hook would refuse it" |
| CONTRIBUTING.md's secret-check block, and CI | a file under 1024 bytes in the history names Git LFS | "::error::<count> line(s) in files under 1024 bytes name Git LFS: a file may be kept in LFS, out of the history" |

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
  - **gitleaks (revised twice on 2027-01-01, the owner's decisions on QA-41 and then on SEC-29, SEC-30 and QA-47):** the hook is a local `language: system` hook. `tools/gitleaks-staged.sh` runs only the file in gitleaks' 8.30.1 release for the machine's processor (x86-64 or ARM64), known by its SHA-256, wherever it is on PATH, and refuses every commit while there is none. `tools/gitleaks-release.sh` finds that file and prints its path, or says why there is none; the hook runs it, and so does CONTRIBUTING.md's secret-check block (SEC-36). CI's secret-scan job downloads both archives, checks them against `GITLEAKS_SHA256` and `GITLEAKS_SHA256_ARM64`, and fails unless `tools/gitleaks-release.sh` names each archive's `gitleaks` file's digest on a line of its own (SEC-33). The ARM64 archive is fetched for that check only. CONTRIBUTING.md's ARM64 checksum is tied to `GITLEAKS_SHA256_ARM64` by a test.
  - Why: three retests of QA-41 showed that the contributor's environment (PATH, a version manager's pin or variable, a relative PATH entry) can hand the hook a gitleaks that reads the history (swarm note in `.shop/private/`). The first revision had pre-commit build the release with Go (`language: golang`). But Go's own settings could put that build elsewhere (SEC-29), a direct module fetch fails against the moved upstream tag (QA-47), and the build lacks the release's RE2 engine, so it could miss what CI finds (SEC-30). The release's own file, known by its digest, is the one build that matches CI exactly, and it needs no toolchain and no network at commit time.
  - The cost: a distro's gitleaks package, Fedora's 8.30.1 included, doesn't satisfy the hook. So every contributor installs the release with CONTRIBUTING.md's checksum-verified block (about 8 MB, once).
  - The script gives gitleaks its own rules (`--config` with `[extend] useDefault = true`), stops at a `.gitleaksignore` in the checkout (QA-43), and drops `GIT_CONFIG_PARAMETERS` and `GIT_ATTR_SOURCE` along with the settings it overrides. It does that in the command substitution's own shell rather than with `env`, which would take a path to gitleaks holding `=` for a variable (SEC-34). The lookup's PATH walk keeps an empty last entry, which means the current folder (QA-50). The hook prints its own message about git's error only when gitleaks passed; when gitleaks fails, it has found a secret or failed for its own reason, and its lines say so. The earlier check, which staged a test secret first, is gone: a file known by its digest needs no test of which code it runs.
  - The hook has `always_run: true`, so it runs on every commit: pre-commit skips a hook when no regular file is staged, such as a commit of symbolic links only (SEC-35).
  - CONTRIBUTING.md's secret-check block, run by hand, finds the release with `tools/gitleaks-release.sh`, as the hook does, and runs the file it prints, by that path (SEC-36). Pasted outside the top folder, it says where to paste it (SEC-37). Its scans are CI's, line for line, with `"$gl"` for CI's download.
  - A test pins the gitleaks hook's whole entry in `.pre-commit-config.yaml`, and that the file sets nothing above its hooks, so no stage or file filter can keep the hook from a commit (SEC-38).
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
| gitleaks 8.30.1 | secret scan (CI's release download; the hook runs the same release's file, which the contributor installs) | active | MIT |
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
| AC-10 | regression | full suite | every main test passes; `git diff 9727b69 --stat -- install.sh` is empty; `bethmm/` changes only `_split_backslash_names`'s loop (DEV-2); and under `tools/` only `tools/gitleaks-staged.sh` and `tools/gitleaks-release.sh` are added |

## Assets (Artist): asset · source · license
No new assets. Existing ones are recorded in ASSETS.md: the icon is an original SVG, and the four screenshots come from the app via `tools/make_screenshots.py` with invented data. All are MIT. The Artist's baseline review is in `artist-review.md`.

## Assumptions for the owner to confirm
See intake.md. Added at design time: no `license =` field in pyproject.toml, for the build-risk reason above.
