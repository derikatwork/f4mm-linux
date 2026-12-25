# QA report — WI-001 baseline review of main 9727b69

## Round 1 — 2026-12-25

**Summary:** Full suite re-run green — **1361 passed, 91% coverage** on Python 3.13; also **1376 passed** on Python 3.11 (the stated minimum). Exploratory testing across 20+ charters found **3 defects** (1 Critical routed privately to Security, 2 Low) plus enhancement ideas. The core promises ("never deletes or modifies files it didn't create", "records everything in its manifest", dry-run changes nothing, "back to vanilla") hold under heavy probing — the one exception is the privately-routed extraction issue. **1 item routed to Security privately.**

### Charters run and what was covered

| Charter | Covered | Result |
|---|---|---|
| Suite + coverage re-run | full pytest, 3.13 and 3.11 | 1361 / 1376 pass, 91% cov |
| README walkthrough (CLI) | games→use→analyze→install→list→conflicts→plugins→disable/enable→update→uninstall→purge→deploy→verify | matches README |
| Install from archives | 7z, zip, rar(bsdtar), wrapper folders, deep nesting, FOMOD (CLI defaults), odd/empty/readme-only archives, `..` traversal | all handled |
| Update/replace detection | same-name unrelated nexus mods kept separate; re-install keys on nexus_id | correct |
| Deploy/purge/repair | conflict order "lowest wins", transitive takeover on uninstall, dry-run writes nothing (all commands), user Data files untouched, deploy after user edit/delete, left-alone tracking + recovery | correct |
| Case-insensitivity | mod `Textures/` → game `textures/`; within-mod case collision (warned); cross-mod case-only conflict = one file | correct |
| plugins.txt | asterisk (FO4/SSE) + plain/date-order (NV); enable/disable/move; implicit masters; ESL; missing-master flag; GOG SSE path; CRLF + comments + user lines preserved | correct |
| Failure paths | disk-full (tmpfs), read-only FS deploy + recovery, missing 7z, damaged/truncated archive, corrupt/truncated manifest DB | all graceful |
| Concurrency lock | change blocked with documented message; reads still work; releases cleanly | correct |
| Boundaries/Unicode | empty/whitespace/300-char/dotfile names; accented names; NFC vs NFD | see QA-2 |
| GUI | empty (no game) state controls disabled + message; main window render; install dialog render; screenshots | states correct |
| Backups | Data + game-root files backed up and restored on purge | correct |
| Warnings/hygiene | ResourceWarnings assessed | test-side (crash sims), not app defects |
| Not run | Wine/Lutris/Flatpak checks (not installed) → `check-links` Wine branches, Flatpak sandbox, live `check-links`; covered by suite with fakes |

**Checks not run (environment):** Wine, Lutris and Flatpak are not installed, so live `check-links` (Wine follows links), the Flatpak-sandbox path, and real game launch could not be exercised; these are covered by `tests/test_winecheck.py` (1132 lines, green) with fakes. GUI "busy" and error-dialog states were spot-checked (empty/main render + control disabling) and otherwise rely on `tests/test_gui.py` (green); a full keyboard-only pass was not completed offscreen.

---

### QA-1: [Purge] Purge leaves behind an empty `plugins.txt` (and the AppData dir it created)
- **Severity:** Low
- **Route to:** Developer
- **Stage of origin:** 2 Build
- **Build:** 9727b69
- **Steps to reproduce:**
  1. Fresh home, fake FO4 install where `plugins.txt` does **not** exist yet.
  2. `bethmm install M.zip --yes` (installs a mod; app creates `.../AppData/Local/Fallout4/plugins.txt` with `*A.esp`).
  3. `bethmm purge --yes`
  4. Check `.../AppData/Local/Fallout4/plugins.txt`.
- **Expected:** After purge ("back to vanilla"), the prefix returns to its pre-app state — no `plugins.txt` / `Fallout4` directory that the app itself created where none existed.
- **Actual:** The app-created `Fallout4/` directory remains and `plugins.txt` is left as a 0-byte file (all app lines removed, but the empty file and directory stay).
- **Evidence:**
  ```
  plugins.txt before any mod exists: ABSENT
  after install: EXISTS; content=[*A.esp]
  after purge: EXISTS; size=0
  ```
- **Linked AC:** README "Back to vanilla" / Reference "What the app touches" — purge is meant to return things as they were; the game *folder* (Data, originals) is fully restored, but the app leaves an empty file + directory it created in the prefix. Harmless (Fallout 4 regenerates `plugins.txt`), hence Low.
- **Status:** Moved to the backlog as **WI-006 Purge and names** (`.shop/backlog.md`). It is pre-existing in app code that WI-001 doesn't touch: AC-10 confirms nothing under `bethmm/` changed. It is logged in the ledger (origin `pre-existing`), per AC-9 and Gate 3's rule for pre-existing defects found elsewhere. QA agrees with the routing and will retest it in WI-006.

### QA-2: [Unicode] Mod names are not Unicode-normalized — composed vs decomposed names are distinct
- **Severity:** Low
- **Route to:** Developer
- **Stage of origin:** 1 Design
- **Build:** 9727b69
- **Steps to reproduce:**
  1. `bethmm install U.zip --name "Café"` where the é is NFC (U+00E9).
  2. `bethmm install U.zip --new --name "Café"` where the é is NFD (U+0065 U+0301).
  3. `bethmm list`
- **Expected:** Two names that render identically are either treated as the same (deduplicated/matched) or at least made distinguishable to the user; name matching should find a mod whichever normalization the user types.
- **Actual:** Two separate mods are created, both displayed as `Café` and indistinguishable in the list. Name-based matching (`disable "Café"`) is normalization-sensitive: it matches only the form stored, so the "wrong" visually-identical mod can be acted on. Staging folders are distinct (`Café` vs `Cafe´`), so there is no data collision — this is a usability/uniqueness gap, not data loss.
- **Evidence:**
  ```
  Fallout 4 -- 2 mod(s); lower in the list wins conflicts.
    1 [x] Café   1 file  overwritten by Café
    2 [x] Café   1 file  overwrites Café
  mod folders: Cafe\314\201   Caf\303\251
  ```
  (`clean_text` in `bethmm/staging.py` collapses whitespace and strips control chars but does not apply `unicodedata.normalize`.)
- **Linked AC:** Role-card text-handling standard ("the same letter in composed and decomposed form … Check every field that is … compared or must be unique"). Rare in practice (needs deliberately different normalization), hence Low.
- **Status:** Moved to the backlog as **WI-006 Purge and names** (`.shop/backlog.md`). It is pre-existing in app code that WI-001 doesn't touch, and is logged in the ledger (origin `pre-existing`), per AC-9. QA agrees with the routing and will retest it in WI-006.

### QA-3: [Security] Title withheld until fixed
- **Severity:** Critical
- **Route to:** Security (private)
- **Details withheld from this report.** 1 item routed privately to Security — see `.shop/private/qa-to-security-WI-001.md`.
- **Status:** Fixed and verified in WI-002; details private.

---

## Gate 3 check of WI-001's own deliverables — 2026-12-25

**Build:** `shop/WI-001-shop-bootstrap` at **cf03e90**. Base: main 9727b69. Run in a clean clone at `$QA_WORK/qa2/r2/wi001-clean`, so pre-commit's fixers couldn't touch the uncommitted files in the shop's main checkout. Gitleaks 8.30.1 is from `$QA_WORK/tools/gl`. Logs are in `$QA_WORK/qa2/r2/logs/` (named `r2/logs/…`).

`$QA_WORK` was QA's scratch folder for these runs: a temporary folder outside the repository, which isn't kept. The logs this report names were not copied into the repository.

**Summary:**
- **All 10 ACs are met**, and every command CONTRIBUTING.md shows exits 0 from a fresh clone.
- `tests/test_repo_hygiene.py`: **16 passed**. The full suite: **1377 passed**, which is main's 1361 plus these 16, with none lost.
- Hygiene-test mutation check: 15 of the 16 mutants were killed or blocked. The survivor gives **one new finding, QA-12 (Low)**: the test doesn't check that CI runs on Ubuntu 24.04.
- QA-1 and QA-2 are moved to WI-006, and QA-3 is fixed and verified in WI-002.
- **No sign-off while QA-12 is open.**

| Check | Command | Result |
| --- | --- | --- |
| Hygiene tests (as asked, in the shop's main checkout) | `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q tests/test_repo_hygiene.py` | `16 passed in 6.88s` (`r2/logs/wi001-hygiene.txt`) |
| pre-commit, committed tree | `PATH=$QA_WORK/tools/gl:$PATH .venv/bin/pre-commit run --all-files` | all 9 hooks `Passed`, exit 0; `git status` clean afterwards (`r2/logs/wi001-checks.txt`) |
| pre-commit, cf03e90 plus the 3 uncommitted files (ledger.csv, pr.md, qa-report.md), copied into a scratch clone | same | exit 0, no file changed (`r2/logs/wi001-precommit-worktree-copy.txt`) |
| AC-2: every command CONTRIBUTING shows, from a fresh clone | `python3 -m venv .venv`; `.venv/bin/pip install -e '.[gui,dev,gui-dev]' ruff==0.17.8 pre-commit`; `.venv/bin/pre-commit install`; `ruff check bethmm tests tools`; `shellcheck install.sh`; `gitleaks git --redact .`; `pytest -q`; `pre-commit run --all-files` | exit 0 for each. `All checks passed!`; `no leaks found` (61 commits); `1377 passed, 6 warnings`. Python 3.13.18 (`r2/logs/wi001-ac2.txt`) |
| AC-1 | `pip wheel --no-deps --no-build-isolation .` (CI-locked venv) | `beth_mod_manager-0.1.0-py3-none-any.whl`, `License-File: LICENSE`, `…dist-info/licenses/LICENSE`. LICENSE is MIT, `Copyright (c) 2026 The BETH Mod Manager contributors`. The pyproject diff is only `[tool.ruff.lint] select = ["F"]`, not the build configuration (`r2/logs/wi001-ac-misc.txt`) |
| AC-3 | read SECURITY.md and CODE_OF_CONDUCT.md | private reporting through GitHub's Report a vulnerability; supported versions ("only the latest `main`"); what to expect (7 days, 90 days). The CoC is Contributor Covenant 2.1 with all sections and the enforcement ladder, its reporting method is real, and there are no placeholders |
| AC-4 | `git check-ignore -v .shop/private/anything.md .env .env.local`; `git check-ignore .env.example` | the first three are ignored (`.gitignore:15/10/11`); `.env.example` exit 1, not ignored |
| AC-5 | `actionlint 1.7.12 -shellcheck=/usr/bin/shellcheck .github/workflows/ci.yml` | exit 0, no errors (`r2/logs/wi001-actionlint.txt`). The workflow has `runs-on: ubuntu-24.04` ×3, Python 3.11 and 3.13, pinned actions, `--require-hashes`. A fresh `pip install --require-hashes -r requirements/ci.txt` worked this round (WI-002's CI-locked venv, same lock) |
| AC-7 | read the templates | the bug form has `what-happened`, `steps`, `game`, `lutris`, `distro` and `version`; blank issues are off; there is a security contact link; the PR template has the checklist. It is a contributor-facing subset of Gate 3: the shop-internal items (QA/UX/Security sign-offs) are left out, and type check and format wait on BL-1/BL-2 |
| AC-8 | `git ls-files` images vs ASSETS.md | 5 images (`bethmm/gui/icon.svg`, 4 screenshots), all 5 listed with source, author and license. The CHANGELOG has `## [Unreleased]` and the 0.1.0 history |
| AC-9 | report files, ledger and backlog | qa, ux, dba and artist reports are in the work-item folder; `redteam-WI-001-1.md` is in `.shop/private/`. Every QA, UX, DBA, ART and SEC ID has a `WI-001,finding` ledger row (all `pre-existing`) and a backlog entry (SEC-3 to SEC-5 within "SEC-2 to SEC-6"). Tracked files name SEC IDs only, with no details |
| AC-10 | `git diff --stat 9727b69 cf03e90 -- bethmm tools install.sh tests`; main's suite vs WI-001's | only `tests/test_repo_hygiene.py` (+180). main: `1361 passed`; WI-001: `1377 passed`; 0 of main's 1361 test IDs missing on WI-001; the 16 new ones are all in `test_repo_hygiene.py` (`r2/logs/wi001-ac10.txt`) |

**Hygiene-test mutation check** (`r2/logs/wi001-mutations.txt`; a scratch clone, each mutant reverted after its run):
- **Killed (14):**
  - an image row dropped from ASSETS.md;
  - `.shop/private/` un-ignored;
  - an action pinned to `@v4`;
  - the CoC contact replaced with `[INSERT CONTACT METHOD]`;
  - the bug form's `lutris` field removed;
  - a placeholder LICENSE holder;
  - CI without `ruff check`, without `pytest`, without `gitleaks`, without 3.13, or without `--require-hashes`;
  - pre-commit's ruff version drifting;
  - CHANGELOG without `[Unreleased]`;
  - CONTRIBUTING without `shellcheck`.
- **Not caught by the test but blocked elsewhere (1):** an unhashed line appended to `requirements/ci.txt`. The test passes, but pip refuses it in CI: `ERROR: Hashes are required in --require-hashes mode, but they are missing from some requirements`. Not a gap.
- **Survived (1):** `runs-on: ubuntu-24.04` changed to `ubuntu-latest`, and all 16 tests still pass. That is QA-12.

### QA-12: [Repo] The hygiene test doesn't check that CI runs on Ubuntu 24.04, which AC-5 requires
- **Severity:** Low (no effect today; it is a gap in the automated check of an AC)
- **Route to:** Developer
- **Stage of origin:** 2 Build (WI-001's new `tests/test_repo_hygiene.py`)
- **Build:** cf03e90
- **Steps to reproduce:** in a scratch clone, run `sed -i 's/ubuntu-24.04/ubuntu-latest/g' .github/workflows/ci.yml`, then `QT_QPA_PLATFORM=offscreen python -m pytest -q tests/test_repo_hygiene.py`.
- **Expected:** a test fails. AC-5 says CI runs "on Ubuntu 24.04 for Python 3.11 and 3.13", and AC-10 says `tests/test_repo_hygiene.py` "automates AC-1 to AC-8". The Python matrix is asserted (`== ["3.11", "3.13"]`); the runner is not.
- **Actual:** `16 passed in 0.13s`.
- **Linked AC:** AC-5, AC-10
- **Status:** Closed: fixed and verified at b525b76 (commit b03b94f). Regression test: `tests/test_repo_hygiene.py::test_ac5_ci_runs_lint_secret_scan_and_tests`, which now asserts that every job runs on `ubuntu-24.04`. The repro mutant and two narrower ones now fail it. Evidence: "QA-12 retest" below.

### QA-12 retest and Gate 3 recheck — 2026-12-25

**Build:** `shop/WI-001-shop-bootstrap` at **b525b76**. Since cf03e90 it adds b03b94f. `git diff --stat cf03e90 b525b76` shows, besides the shop documents, only `tests/test_repo_hygiene.py` (+2):

```
runners = {name: job["runs-on"] for name, job in workflow["jobs"].items()}
assert runners == dict.fromkeys(runners, "ubuntu-24.04")  # AC-5 names the runner; "latest" moves
```

The checks were run in a clean clone (`$QA_WORK/qa2/r3/wi001-clean`). Logs are in `$QA_WORK/qa2/r3/logs/` (named `r3/logs/…`).

**QA-12: fixed and verified** (`r3/logs/wi001-qa12.txt`). Each mutant was reverted after its run.

| Mutant | Result |
| --- | --- |
| none (baseline) | `16 passed` |
| QA-12's repro: all jobs `ubuntu-latest` | `FAILED test_ac5_ci_runs_lint_secret_scan_and_tests`, `assert {'lint': 'ubu...buntu-latest'} == {'lint': 'ubu...ubuntu-24.04'}` |
| only the first job `ubuntu-22.04` | the same test fails |
| only the last job `runs-on: ${{ matrix.os }}` | the same test fails |

**Recheck** (`r3/logs/wi001-recheck.txt`, `r3/logs/wi001-suite.txt`):

| Check | Command | Result |
| --- | --- | --- |
| Hygiene tests, as asked, in the shop's main checkout | `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q tests/test_repo_hygiene.py` | `16 passed in 0.13s` |
| Full suite, in the shop's main checkout | `QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q` | `1377 passed, 6 warnings in 54.63s`. That is the same count as at cf03e90; b03b94f adds an assertion, not a test |
| Hygiene mutation set, rerun | the 15 mutants from round 2 that can be run (as in `r2/logs/wi001-mutations.txt`; the `requirements/ci.txt` one needs pip) | **15 of 15 killed**, including the runner mutant that survived in round 2 |
| pre-commit, clean clone | `PATH=$QA_WORK/tools/gl:$PATH .venv/bin/pre-commit run --all-files` | all 9 hooks `Passed`, exit 0, `git status` clean afterwards |
| gitleaks, ruff, shellcheck, actionlint | `gitleaks git --redact .`; `ruff check bethmm tests tools`; `shellcheck install.sh`; `actionlint -shellcheck=/usr/bin/shellcheck .github/workflows/ci.yml` | `no leaks found`; `All checks passed!`; exit 0; exit 0 |

**Result:**
- There are no open items in this report.
  - QA-1 and QA-2 are in the backlog (WI-006).
  - QA-3 is fixed and verified in WI-002.
  - QA-12 is fixed and verified.
- This round found nothing new.

QA: zero open items in qa-report.md, full suite passing (1377 tests) — 2026-12-25

*(Revision 1, on b525b76, now 547d74a. It doesn't carry over to revision 2: see "Round 3: revision 2 recheck" below.)*

---

## Enhancement ideas (not defects)

- **`enable`/`disable` wording on a failed deploy:** when a mod is enabled in the manifest but the subsequent deploy fails (e.g. read-only Data), the CLI prints `Enabled 'M2'` *before* the `! failed: link …` lines. The state is consistent and `verify` catches it, but leading with a success word then failing (exit 1) reads oddly. Consider deferring the success line until the deploy completes, or prefixing with "enabled in list; deploy incomplete".
- **`check-links` guard ordering:** the "folder has a character cmd can't pass (`& | < > ^ %`)" guard runs *after* the Wine lookup, so on a system without Wine the user sees "couldn't find Wine" instead of the special-char explanation. Only observable with Wine installed (not testable here); minor.
- **Duplicate display names:** two mods with the same display name (e.g. two Nexus files both named "main", or the NFC/NFD case above) show identical rows. A disambiguator (nexus id, or " (2)") in the list/`list` output would help the user tell them apart.
- **Leads not confirmed:** none outstanding — every suspected issue above was reproduced with the evidence shown, except the Wine-dependent `check-links` ordering nuance, which could not be exercised without Wine.
