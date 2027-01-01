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

*(Revision 1, on b525b76: 547d74a after the first rewrite, d6cf65f now. It doesn't carry over to revision 2: see "Round 3: revision 2 recheck" below.)*

---

## Round 3: revision 2 recheck — 2026-12-25

**Build:** `shop/WI-001-shop-bootstrap` at **ea3e66d**: revision 2, after its second history rewrite. Base: main 9727b69.
- The coordinator first asked for 21aaa25, then moved the recheck to ea3e66d. Part A has the checks on 21aaa25, and Part B those on ea3e66d.
- After the second rewrite, 21aaa25 is df94314. ea3e66d is a new commit on top of it that fixes SEC-15 and SEC-16.
- Every check ran in clean clones, not in the main checkout. Logs are in `$QA_WORK/qa2/w1r2/logs/` for Part A and in `$QA_WORK/qa2/w1r2/ea/logs/` for Part B. They are named `w1r2/logs/…` and `ea/logs/…` below.
- The sections above cite revision 1's commit IDs, and pr.md revision 2 maps them. Here are the ones this report cites, from revision 1 to the first rewrite to now:
  - cf03e90 → 04f32fc → c174c23;
  - b03b94f → df3bdd4 → a3b1ad4;
  - b525b76 → 547d74a → d6cf65f.

**Summary (ea3e66d):**
- **AC-2 through the documented install:**
  - The new `( set -e … )` block, run as written in an empty home folder, installs gitleaks 8.30.1.
  - With a stand-in download that fails its checksum, it prints `FAILED`, stops, and installs nothing.
  - With only the installed gitleaks on PATH, the hook, all 9 hooks and `gitleaks git --redact .` pass.
- **Mutation set:** each mutant listed in B2 is killed on the real `ci.yml`, apart from two that aren't gaps. That includes the 6 asked for, round 2's set and QA-17's four.
- **Full suite:** 1394 passed on Python 3.11.18 and on 3.13.18, with 33 hygiene tests. That confirms the coordinator's count.
- **History:**
  - Each of the two rewrites changes only the lines it cut.
  - Messages, authors and dates are unchanged, and all 13 commits have good signatures from the same key.
  - None of the cut wording is in any commit or in the tree.
  - I'm content with the new line 13 (B5).
- **Findings:**
  - **QA-17** (Low): found at 21aaa25. It is the same defect as SEC-16, found independently. **Fixed and verified at ea3e66d.**
  - **QA-18** (Low): **open.** "gitleaks 8.19 or newer" includes 8.19.0, which fails both the documented scan and the hook.
  - **QA-19** (Low): **open.** Its details are routed privately to Security.
- **No sign-off while QA-18 and QA-19 are open.**

### Part A: 21aaa25, as first asked

#### A1. AC-2 through the documented install

Logs: `w1r2/logs/ac2-gitleaks-install.txt`, `w1r2/logs/ac2-hook-and-scan.txt` and `w1r2/logs/gitleaks-min-version.txt`.

| Step | Command | Result |
| --- | --- | --- |
| CONTRIBUTING.md's Ubuntu block, taken from 21aaa25's file and run as written | `HOME=<new empty folder> PATH=/usr/local/bin:/usr/bin:/bin bash -x <the block>`. No gitleaks was on that PATH beforehand. | <ul><li>`gitleaks_8.30.1_linux_x64.tar.gz: OK`.</li><li>`install -D` creates `$HOME/.local/bin/gitleaks`, the only file in the home folder afterwards.</li><li>The block's last line, `gitleaks version`, gives `gitleaks: command not found` (exit 127), because `~/.local/bin` didn't exist when the shell started. The line's comment covers this: "if it isn't found, log out and back in".</li></ul> |
| Log out and back in | the same HOME with Ubuntu's default `/etc/skel/.profile` and `.bashrc`, then `bash -l -c 'command -v gitleaks; gitleaks version'` | `$HOME/.local/bin/gitleaks`, then `8.30.1` |
| The hook, with only that gitleaks on PATH | In a clean clone, with `PATH=$HOME/.local/bin:/usr/local/bin:/usr/bin:/bin`, `which -a gitleaks` lists only `$HOME/.local/bin/gitleaks`. Then `pre-commit run gitleaks --all-files`, with pre-commit 4.7.0 called by its full path. | `Passed`, exit 0 |
| Positive control | the same, with a staged file holding a made-up `ghp_` token | `Failed`, `leaks found: 1`, exit 1. The file was then unstaged and deleted. |
| All hooks; secret scan | `pre-commit run --all-files`; `gitleaks git --redact .` | all 9 `Passed`, exit 0, `git status` clean; `no leaks found`, exit 0 |
| The minimum version | <ol><li>Download releases 8.18.4, 8.19.0, 8.19.1, 8.19.2, 8.19.3 and 8.20.0, and check each against its release's checksums file.</li><li>Run `gitleaks git --redact .` and the hook's command, `gitleaks git --pre-commit --staged --redact --no-banner`.</li></ol> | <ul><li>8.18.4: `unknown command "git"`, exit 1.</li><li>**8.19.0: `flag accessed but not defined: source`, exit 1, for both commands.** It fails the same way in a one-commit repo with no gitleaks config.</li><li>8.19.1 and later: `no leaks found`, exit 0.</li></ul>That is QA-18. |
| Fedora's package | — | **Not run:** this session's network policy refused the package lookup (`mdapi.fedoraproject.org`, HTTP 403 from the proxy). If Fedora's package is 8.30.1, as stated, it is new enough for the hook (8.19.1 or newer). |

**Missed by QA:** this run used only the real download, so it never tried a checksum that fails. Security's SEC-15 found that 21aaa25's block went on to install after a failed checksum. B1 covers that case on ea3e66d.

#### A2. Hygiene-test mutation set

Logs: `w1r2/logs/mutants.txt` and `w1r2/logs/mutants2.txt`. Each mutant was applied in a scratch clone and tested with `python -m pytest -q tests/test_repo_hygiene.py` in the CI-locked 3.13 venv. `git checkout -- .` then reverted it. The unmutated tree gives `17 passed` before and after.

| Mutant | Result at 21aaa25 |
| --- | --- |
| the 6 asked for: <ul><li>the reviewer's extra `--no-deps --no-build-isolation` install;</li><li>an extra package after `-r requirements/ci.txt`;</li><li>an unlocked install;</li><li>`-e .[gui]`;</li><li>a CONTRIBUTING-only checksum change;</li><li>a CI-only `GITLEAKS_VERSION` change.</li></ul> | all killed |
| round 2's 16 | <ul><li>15 killed, including QA-12's `ubuntu-latest`.</li><li>The unhashed line added to `requirements/ci.txt` passes the test, but pip refuses it: a dry run gives `ERROR: Hashes are required in --require-hashes mode`. That isn't a gap.</li></ul> |
| QA's extras: <ul><li>a CI-only `GITLEAKS_SHA256` change;</li><li>a CONTRIBUTING-only release change;</li><li>an extra `python3 -m pip install`, a tab, `uv pip install`, `-r requirements/ci.in`, or a new `run: pip install` step.</li></ul> | all killed |
| an extra `pip3 install …`, `python -m pip -q install …`, `python -m pip --disable-pip-version-check install …`, or `python -m pip  install …` (two spaces) | **survived: `17 passed`**. That is QA-17. |

#### A3. Full suite

Log: `w1r2/logs/full-suite.txt`. From the root of a clean clone of 21aaa25, `QT_QPA_PLATFORM=offscreen <venv>/bin/python -m pytest -q -p no:cacheprovider -rs` gives:
- `$QA_WORK/ci/lock3.11` (3.11.18): `1378 passed, 6 warnings`;
- `$QA_WORK/ci/lock3.13` (3.13.18): `1378 passed, 6 warnings`.

Nothing was skipped. `bethmm` is imported from the clone, and `pip check` gives `No broken requirements found.`

#### A4. The first history rewrite

Logs: `w1r2/logs/history-rewrite.txt`, `w1r2/logs/signatures.txt` and `w1r2/logs/qa3-wording-scan.txt`.

| Check | Result |
| --- | --- |
| `git diff --numstat` and `git diff -U0` for each revision-1 → first-rewrite pair | <ul><li>fa108ce, add4767, 2d6b407, cf03e90 and b03b94f: only `.shop/ledger.csv` line 29.</li><li>b525b76, 2e0100b, 0b02fea, ab68c1e and 5d517bd: that line, plus `qa-report.md` line 77, the QA-3 Status line, which first appeared in b525b76.</li><li>2c7b193 → 21aaa25: no difference.</li></ul> |
| Messages, authors and parents | All identical: message, author name, email and date, and committer name and email. Each new commit's parent is the previous new one. |
| Signatures | All 12 new and 11 old commits give `G`, with key `SHA256:32dP45eSMmVSt/G/CGvcxl/P+MO3Nwj9xeTh/GSA2wc`. The method is in B4. |
| The removed QA-3 wording | `git log -p 9727b69..21aaa25` (3,199 lines), searched with `grep -c -F` for 17 phrases from the two removed lines: 0 hits for each. The phrases are in the log, not here. |

### Part B: ea3e66d, the head

#### B1. AC-2 through the documented install

Logs: `ea/logs/ac2-install.txt` and `ea/logs/ac2-hook-and-scan.txt`.

| Step | Command | Result |
| --- | --- | --- |
| ea3e66d's block, as written | `HOME=<new empty folder> PATH=/usr/local/bin:/usr/bin:/bin bash -x <the block>` | <ul><li>`set -e` runs inside the brackets, and the checksum gives `OK`.</li><li>`install -D` creates `$HOME/.local/bin/gitleaks`, the only file in the home folder.</li><li>`gitleaks version` after the brackets gives `command not found`, as in A1. After logging back in (a login shell with Ubuntu's default `.profile`), it gives `8.30.1`.</li></ul> |
| **A bad download** | the same block in another empty home folder, with a stand-in `curl` first on PATH. It saves junk under the release's file name, as a swapped download would. | <ul><li>`gitleaks_8.30.1_linux_x64.tar.gz: FAILED` and `WARNING: 1 computed checksum did NOT match`.</li><li>The brackets stop there, and neither `tar` nor `install` runs.</li><li>The home folder has **0 files** afterwards.</li><li>`gitleaks version` gives `command not found`.</li></ul>This matches the new text: "If it prints `FAILED`, the download isn't the real release, and nothing was installed." |
| The hook, with only that gitleaks on PATH | in a clean clone of ea3e66d, with `which -a gitleaks` listing only `$HOME/.local/bin/gitleaks`: `pre-commit run gitleaks --all-files` | `Passed`, exit 0 |
| Positive control | a staged made-up `ghp_` token | `Failed`, `leaks found: 1`, exit 1. The file was then removed. |
| All hooks; secret scan | `pre-commit run --all-files`; `gitleaks git --redact .` | all 9 `Passed`, exit 0, `git status` clean; `no leaks found`, exit 0 |
| The version wording | `git show ea3e66d:CONTRIBUTING.md`, `ea3e66d:.pre-commit-config.yaml` | Both still say "gitleaks 8.19 or newer". QA-18 is still open. |

#### B2. Hygiene-test mutation set, on the real `ci.yml`

Log: `ea/logs/mutants.txt`. The method is as in A2, in a scratch clone of ea3e66d. The unmutated tree gives `33 passed` before and after, and `git status` is clean at the end.

| Mutant | Result at ea3e66d |
| --- | --- |
| the 6 asked for (as in A2) | all killed. The five install mutants fail `test_ac5_ci_installs_only_hash_locked_packages`, and the two gitleaks mutants fail `test_ac2_gitleaks_release_is_the_same_everywhere`. |
| round 2's 16 | 15 killed. The `requirements/ci.txt` line is refused by pip, as in A2. |
| QA-17's four: an extra `pip3 install …`, `python -m pip -q install …`, `python -m pip --disable-pip-version-check install …`, or `python -m pip  install …` (two spaces) | **all killed** (`test_ac5_ci_installs_only_hash_locked_packages`) |
| QA's other extras (as in A2) | all killed. The CONTRIBUTING-only release change now also fails `test_ac2_the_gitleaks_install_stops_at_a_bad_checksum[True]`. |
| the lint job's Python changed to 3.12 | passes. AC-5 names Python versions only for the tests, which run on 3.11 and 3.13, so this isn't a gap. The test-matrix mutant is killed. |

#### B3. Full suite

Log: `ea/logs/full-suite.txt`. From the root of a clean clone of ea3e66d, with the same command as A3:
- lock3.11 (3.11.18): `1394 passed, 6 warnings in 55.61s`;
- lock3.13 (3.13.18): `1394 passed, 6 warnings in 54.32s`.

`tests/test_repo_hygiene.py` alone gives `33 passed` on each. Nothing was skipped, `bethmm` comes from the clone, and `pip check` is clean. **Confirmed:** 1394, the coordinator's count. That is main's 1361 plus 33.

#### B4. The second history rewrite

Logs: `ea/logs/history-rewrite2.txt` and `ea/logs/qa3-wording-scan.txt`.

| Check | Result |
| --- | --- |
| `git diff --numstat` and `-U0` for each first-rewrite → now pair (pr.md's map) | <ul><li>4ad912f → 6593831, fcf6ef7 → 1f73117, b89cd9b → 3c87481, 04f32fc → c174c23 and df3bdd4 → a3b1ad4: only `qa-report.md` line 13.</li><li>547d74a → d6cf65f, 74388ef → 4c6522a, fc6221f → f05f51f, 40567b7 → d655967 and c8c62f7 → 83a183d: that line and `pr.md` line 47.</li><li>21aaa25 → df94314: those two, plus `design.md` line 100 and `ledger.csv` line 44, the 03:55:06 row.</li><li>Each changed line is 1 out and 1 in. The new versions give IDs only.</li></ul> |
| Messages, authors and parents | All 11 pairs are identical in message, author name, email and date, and committer name and email. The parents chain from the unchanged 2137c79. |
| Signatures | <ul><li>git's own signing program here can only sign, so it can't verify. Signatures were checked with `git -c gpg.ssh.program=/usr/bin/ssh-keygen -c gpg.ssh.allowedSignersFile=<file> log --format='%h %G? %GK'`.</li><li>The file's only allowed signer is the ed25519 key from 2137c79's signature, which neither rewrite touched.</li><li>All 13 commits in 9727b69..ea3e66d give `G`, with key `SHA256:32dP45eSMmVSt/G/CGvcxl/P+MO3Nwj9xeTh/GSA2wc`.</li><li>`git verify-commit 21aaa25` gives `Good "git" signature`. Negative control: a copy with one character of its message changed gives `incorrect signature`.</li><li>This shows that one key signed every commit; it can't show who holds that key.</li></ul> |
| The cut wording | <ul><li>`git log -p 9727b69..ea3e66d` (3,477 lines) searched with `grep -c -F` for the 17 QA-3 phrases and for line 13's cut tail: **0 hits for each**.</li><li>`git grep` of the tree at ea3e66d: 0.</li></ul> |
| ea3e66d itself | It changes `CONTRIBUTING.md`, `tests/test_repo_hygiene.py`, 4 ledger rows (SEC-14 to SEC-16 by ID, and a `gate_fail`), and 18 lines of this report. Those 18 lines are QA's session-path edits and the note under the revision-1 sign-off, committed from the working tree. |

#### B5. Line 13 ("Install from archives")

At ea3e66d, the row ends "all handled" instead of "all handled; see SEC item". **I'm content with it.**
- It no longer points from that charter to a private item, and the cut is in no commit.
- Strictly, "all handled" is now a little generous, since that charter's finding is the withheld one. Rewording it now would only draw attention to the row, though.
- When the finding is public, the row can name it.

### Session paths

The Gate 3 check and the QA-12 retest above cited this session's scratch folders by their full paths. Changes:
- Those paths now read `$QA_WORK/…`. `$QA_WORK` is defined once, in the Gate 3 check.
- "in" followed by the main checkout's path now reads "in the shop's main checkout".
- The evidence and results are unchanged.

A search of this file for the two folder prefixes those paths began with (the temporary folder and the home folder) finds nothing. ea3e66d already carries these edits.

### QA-17: [Repo] The hash-lock test checked only lines that contain "pip install", so `pip3 install`, `python -m pip -q install` and similar unhashed installs passed all 17 tests
- **Severity:** Low. It had no effect on CI. It is the same kind of gap as review 1's item 5: an automated check of an AC that a small edit gets past.
- **Same defect as SEC-16**, found independently. Security's report has the detail.
- **Route to:** Developer
- **Stage of origin:** 2 Build. The line filter `if "pip install" in line` came with the hash-lock commit (add4767, now 1f73117). d655967 (40567b7) tightened what a matching line may say, but not which lines it checks.
- **Build:** 21aaa25
- **Steps to reproduce:**
  1. In a scratch clone, add `python -m pip -q install pytest-randomly` after `python -m pip install --no-deps --no-build-isolation -e .` in `.github/workflows/ci.yml`.
  2. Run `QT_QPA_PLATFORM=offscreen python -m pytest -q tests/test_repo_hygiene.py`.
- **Expected:** `test_ac5_ci_installs_only_hash_locked_packages` fails.
  - Its docstring says "Every pip install in CI takes its packages from a hash-locked list".
  - AC-5 says "Every Python package CI installs comes from a hash-locked list".
- **Actual:** `17 passed`. It is the same for `pip3 install pytest-randomly`, `python -m pip --disable-pip-version-check install pytest-randomly` and `python -m pip  install pytest-randomly` (two spaces).
- **Evidence:** `w1r2/logs/mutants.txt`, `w1r2/logs/mutants2.txt`; at ea3e66d, `ea/logs/mutants.txt`
- **Linked AC:** AC-5, AC-10
- **Status:** Closed: fixed and verified at ea3e66d.
  - All four mutants now fail `test_ac5_ci_installs_only_hash_locked_packages` on the real `ci.yml` (B2).
  - `pip3`, two spaces and an option before `install` are among the regression cases in `test_ac5_every_way_round_the_locks_is_caught`.

### QA-18: [Docs] CONTRIBUTING.md and `.pre-commit-config.yaml` say gitleaks "8.19 or newer", but 8.19.0 fails both the documented scan and the hook
- **Severity:** Low. It is a rare case: it needs exactly 8.19.0, and the documented Ubuntu path installs 8.30.1. Review 1 asked for the minimum version to be stated, though, and the stated one doesn't work.
- **Route to:**
  - the Repository Administrator, who owned review item 2, for CONTRIBUTING.md ("Set up") and the hook's comment;
  - the Developer, for the assertion `"gitleaks 8.19 or newer" in text` in `test_ac2_gitleaks_release_is_the_same_everywhere`, which changes with them.
- **Stage of origin:** 2 Build (d655967, which was 40567b7)
- **Build:** 21aaa25 and ea3e66d
- **Steps to reproduce:**
  1. Download `gitleaks_8.19.0_linux_x64.tar.gz` and `gitleaks_8.19.0_checksums.txt` from the v8.19.0 release.
  2. Check the archive with `grep " gitleaks_8.19.0_linux_x64.tar.gz$" gitleaks_8.19.0_checksums.txt | sha256sum -c -`, then unpack it.
  3. In a clone, run `./gitleaks git --redact .`.
  4. Run the hook's command, `./gitleaks git --pre-commit --staged --redact --no-banner`.
- **Expected:** exit 0, because CONTRIBUTING.md says "gitleaks 8.19 or newer (the first with the `gitleaks git` command)".
- **Actual:** `FTL flag accessed but not defined: source`, exit 1, for both commands. `gitleaks dir` fails the same way, in this repo and in a one-commit repo with no gitleaks config. For comparison:
  - 8.18.4 gives `unknown command "git"`;
  - 8.19.1, 8.19.2, 8.19.3, 8.20.0 and 8.30.1 give `no leaks found`, exit 0.
- **Suggested fix:**
  - Say "8.19.1 or newer" in both files and in the test's assertion.
  - The parenthesis could become "(8.19.0 added `gitleaks git`, but it fails in that release)".
- **Evidence:** `w1r2/logs/gitleaks-min-version.txt`; B1 for ea3e66d's wording
- **Linked AC:** AC-2
- **Status:** Closed: fixed and verified at a99ad83 (commit 4cdf796).
  - CONTRIBUTING.md and the hook comment now say 8.19.1 or newer.
  - The test asserts "gitleaks 8.19.1 or newer", and fails if CONTRIBUTING goes back to "8.19".
  - Evidence: Round 4.

### QA-19: [Security] Title withheld until fixed
- **Severity:** Low
- **Route to:** Security (private), then the Developer
- **Stage of origin:** 2 Build
- **Build:** ea3e66d
- **Details withheld from this report.** 1 item is routed privately to Security; see `.shop/private/qa-to-security-WI-001.md`.
- **Status:** Closed: fixed and verified at a99ad83; details private. Evidence: Round 4.

### Not run (round 3)

- **Fedora's gitleaks package version:** the network policy refused the lookup (A1).
- **Security's own disclosure search and retests, and the Designer's recheck:** these are theirs. QA searched only for the cut wording (A4, B4).
- **Review item 6:** QA didn't rerun the evidence scripts from a fresh clone; pr.md records the Developer's run.
- **CI itself:** there is no GitHub Actions access here.

### Result

- **Open:**
  - QA-18 (Low);
  - QA-19 (Low, private).

  Both are in WI-001's own files, with origin 2. Each needs a fix here, or the owner's agreement to move it to the backlog.
- **Closed this round:** QA-17, fixed and verified at ea3e66d.
- **Unchanged:**
  - QA-1 and QA-2 stay in the backlog (WI-006);
  - QA-3 stays fixed and verified in WI-002, with its details private;
  - QA-12 stays fixed.
- **Sign-off withheld at ea3e66d.** The revision-1 sign-off above doesn't carry over.

---

## Round 4: retest of QA-18 and QA-19 on a99ad83 — 2026-12-25

**Build:** `shop/WI-001-shop-bootstrap` at **a99ad83**. There was no rewrite since ea3e66d.
- The two new commits are 4cdf796 (the allow-list, and the 8.19.1 wording) and a99ad83 (SEC-17's three gaps).
- The coordinator first named 4cdf796 and then moved the retest to a99ad83, so every check here ran on a99ad83.
- Every check ran in clean clones. Logs are in `$QA_WORK/qa2/w1r2/a99/logs/`, named `a99/logs/…` below.
- While 4cdf796 was the head, the main checkout had an uncommitted change to `tests/test_repo_hygiene.py` that wasn't QA's. At a99ad83, `git status` shows only `pr.md` and this report as changed.

**Summary:**
- **QA-18:** fixed and verified.
- **QA-19:** fixed and verified; its details are private.
- **QA-17** stays closed.
- **AC-2:** passes through the documented install, good download and bad.
- **Full suite:** 1394 → **1411 passed** on 3.11.18 and on 3.13.18, with 50 hygiene tests.
- **History:** every commit is signed with the same key, and none of the cut wording is in any commit.
- **1 new finding: QA-20** (Low, origin 2). Its details are routed privately to Security.
- **No sign-off while QA-20 is open.**

| Check | Command | Result |
| --- | --- | --- |
| QA-18's wording | `git grep -n "8\.19" a99ad83 -- CONTRIBUTING.md .pre-commit-config.yaml tests/test_repo_hygiene.py` | <ul><li>CONTRIBUTING.md: "gitleaks 8.19.1 or newer (8.19.0 added the `gitleaks git` command, but it fails in that release)".</li><li>The hook comment: "gitleaks 8.19.1 or newer".</li><li>The test asserts `"gitleaks 8.19.1 or newer" in text`.</li><li>8.19.1 is the first release that passes both commands (A1).</li></ul> |
| QA-18's regression | in a scratch clone, CONTRIBUTING set back to "8.19 or newer" (`a99/logs/qa18-regression.txt`) | `FAILED test_ac2_gitleaks_release_is_the_same_everywhere`, `1 failed, 49 passed`; then restored |
| AC-2: the block, as written, in an empty home folder (`a99/logs/ac2.txt`) | the block is identical to ea3e66d's | `OK`. The only file installed is `$HOME/.local/bin/gitleaks`. `gitleaks version` gives `command not found` until you log back in, then `8.30.1`, as in B1. |
| AC-2: a bad download | the stand-in `curl` from B1 | `FAILED`, then the brackets stop. The home folder has 0 files. |
| AC-2: the hook, with only that gitleaks on PATH; all hooks; the scan | `pre-commit run gitleaks --all-files`; a staged fake `ghp_` token; `pre-commit run --all-files`; `gitleaks git --redact .` | <ul><li>The hook: `Passed`.</li><li>The positive control: `Failed`, `leaks found: 1`.</li><li>All 9 hooks pass, and `git status` is clean.</li><li>The scan: `no leaks found`.</li></ul> |
| Full suite (`a99/logs/full-suite.txt`) | from the root of a clean clone of a99ad83: `QT_QPA_PLATFORM=offscreen <venv>/bin/python -m pytest -q -p no:cacheprovider -rs`, with `$QA_WORK/ci/lock3.11` and `lock3.13` | <ul><li>3.11.18: `1411 passed, 6 warnings in 58.58s`.</li><li>3.13.18: `1411 passed, 6 warnings in 60.29s`.</li><li>`tests/test_repo_hygiene.py` alone: `50 passed` on each.</li><li>`bethmm` comes from the clone, `pip check` is clean, and nothing is skipped.</li></ul> |
| History (`a99/logs/history.txt`) | parents, and signatures checked as in B4, over 9727b69..a99ad83; `git log -p 9727b69..a99ad83` searched for the cut wording, as in B4 | <ul><li>4cdf796's parent is ea3e66d, and a99ad83's parent is 4cdf796.</li><li>All 15 commits give `G`, with key `SHA256:32dP45eSMmVSt/G/CGvcxl/P+MO3Nwj9xeTh/GSA2wc`.</li><li>The search (3,799 lines) finds 0 hits for each of the 18 phrases.</li></ul> |

**Mutation set on the real `ci.yml`.** Logs: `a99/logs/mutants-123.txt` and `a99/logs/mutants4.txt`. Each mutant was applied in a scratch clone of a99ad83, tested with `python -m pytest -q tests/test_repo_hygiene.py` (CI-locked 3.13 venv), then reverted. The unmutated tree gives `50 passed` before and after each set, and `git status` is clean at the end.

| Mutant | Result at a99ad83 |
| --- | --- |
| the 6 asked for in round 3 | all killed |
| round 2's 16 | <ul><li>15 killed.</li><li>The `requirements/ci.txt` line is refused by pip, as before.</li><li>The lint job's Python is outside AC-5, as before. The test-matrix mutant is killed.</li></ul> |
| QA-17's four, and QA's other install spellings | all killed |
| QA-19's three (details private) | **all killed**, each failing `test_ac5_ci_installs_only_hash_locked_packages`. They are also among the test's own cases. |
| Security's SEC-17 ways: a second workflow file (`extra.yml`, `ci.yaml`), workflow-level `defaults.run.working-directory`, a no-break space after an allowed line | all killed (`test_ac5_ci_is_the_only_workflow`, `test_ac5_ci_installs_only_hash_locked_packages`, `test_ac5_ci_is_plain_ascii`) |
| a job-level `permissions: write-all` | killed |
| `actions/checkout` or `actions/setup-python` pinned to a different 40-hex commit | passes (`50 passed`). This isn't a new finding: BL-6 already holds it ("list each action's exact commit in the hygiene test"). |
| **another way round the allow-list** | survived: that is **QA-20**. The details are in `.shop/private/qa-to-security-WI-001.md`. |

### QA-20: [Security] Title withheld until fixed
- **Severity:** Low
- **Route to:** Security (private), then the Developer
- **Stage of origin:** 2 Build
- **Build:** a99ad83
- **Details withheld from this report.** 1 item is routed privately to Security; see `.shop/private/qa-to-security-WI-001.md`.
- **Status:** Closed: fixed and verified at d0c3e08; details private. Evidence: Round 5.

### Result (round 4)

- **Open: QA-20** (Low, private, origin 2). It needs a fix here, or the owner's agreement to move it to the backlog.
- **Closed:**
  - QA-17, fixed and verified at ea3e66d;
  - QA-18, fixed and verified at a99ad83;
  - QA-19, fixed and verified at a99ad83, with its details private.
- **Unchanged:**
  - QA-1 and QA-2 are in the backlog (WI-006);
  - QA-3 is fixed and verified in WI-002;
  - QA-12 is fixed.
- **Sign-off withheld at a99ad83.**

---

## Round 5: retest of QA-20 on d0c3e08 — 2026-12-25

**Build:** `shop/WI-001-shop-bootstrap` at **d0c3e08**. Its parent is a99ad83, and there was no rewrite.
- d0c3e08 changes only `tests/test_repo_hygiene.py` and `.shop/ledger.csv`.
- Every check ran in clean clones. Logs are in `$QA_WORK/qa2/w1r2/d0c/logs/`, named `d0c/logs/…` below.

**Summary:**
- **QA-20:** fixed and verified; its details are private.
- **QA-17, QA-18 and QA-19** stay closed.
- **Full suite:** **1419 passed** on 3.11.18 and on 3.13.18, with 58 hygiene tests.
- **History:** all 16 commits are signed with the same key, and none of the cut wording is in any commit.
- **1 new finding: QA-23** (Low, origin 2). It is another way round the allow-list, and its details are routed privately to Security.
- **No sign-off while QA-23 is open.**

| Check | Command | Result |
| --- | --- | --- |
| What changed | `git diff --stat a99ad83 d0c3e08 -- CONTRIBUTING.md .pre-commit-config.yaml .github` | nothing. The install block, the hook config and `ci.yml` are as they were at a99ad83, so AC-2 was not rerun: Round 4's AC-2 results stand. |
| Full suite (`d0c/logs/full-suite.txt`) | from the root of a clean clone of d0c3e08: `QT_QPA_PLATFORM=offscreen <venv>/bin/python -m pytest -q -p no:cacheprovider -rs`, with `$QA_WORK/ci/lock3.11` and `lock3.13` | <ul><li>3.11.18: `1419 passed, 6 warnings in 53.63s`.</li><li>3.13.18: `1419 passed, 6 warnings in 52.69s`.</li><li>`tests/test_repo_hygiene.py` alone: `58 passed` on each.</li><li>`bethmm` comes from the clone, `pip check` is clean, and `git status` shows 0 changes before and after.</li></ul> |
| History (`d0c/logs/history.txt`) | signatures checked as in B4, over 9727b69..d0c3e08; `git log -p 9727b69..d0c3e08` searched for the cut wording | <ul><li>All 16 commits give `G`, with key `SHA256:32dP45eSMmVSt/G/CGvcxl/P+MO3Nwj9xeTh/GSA2wc`.</li><li>The search (3,946 lines) finds 0 hits for each of the 18 phrases.</li></ul> |

**Mutation sets on the real `ci.yml`.** Logs: `d0c/logs/mutants.txt`, `mutants2.txt`, `mutants3.txt`, `mutants4.txt` and `mutants5.txt`. Each mutant was applied in a scratch clone of d0c3e08, tested with `python -m pytest -q tests/test_repo_hygiene.py` (CI-locked 3.13 venv), then reverted. The unmutated tree gives `58 passed` before and after each set, and `git status` is clean at the end.

| Mutant | Result at d0c3e08 |
| --- | --- |
| Round 2's set, the 6 asked for in round 3, QA-17's spellings | the same as at a99ad83: 34 killed. M3 is refused by pip, and M12 and M12c change only the lint job's Python, which AC-5 doesn't cover. |
| QA-19's three (details private) | all killed |
| SEC-17's four, and a job-level `permissions: write-all` | all killed |
| **QA-20's mutants** (details private), at step level and at job level | **all killed**: 1 or 2 tests fail for each |
| A `run:` key given twice in one step | killed: the new loader refuses the file, so 41 tests fail |
| An allowed action pinned to a different 40-hex commit | still passes (`58 passed`). This is in BL-6 already, so it is not a new finding. |
| New tries: the gitleaks values given to another step through a YAML anchor, or through a `<<:` merge key; `QT_QPA_PLATFORM` set for the whole workflow | all killed |
| **Another way round the allow-list** | 3 mutants survived: that is **QA-23**. The details, and one more mutant that survived but that I judge not a gap, are in `.shop/private/qa-to-security-WI-001.md`. |

### QA-23: [Security] Title withheld until fixed
- **Severity:** Low
- **Route to:** Security (private), then the Developer
- **Stage of origin:** 2 Build
- **Build:** d0c3e08
- **Details withheld from this report.** 1 item is routed privately to Security; see `.shop/private/qa-to-security-WI-001.md`.
- **Status:** Closed: fixed and verified at 10c017b; details private. Evidence: Round 6.

### Result (round 5)

- **Open: QA-23** (Low, private, origin 2). It needs a fix here, or the owner's agreement to move it to the backlog.
- **Closed:**
  - QA-17, fixed and verified at ea3e66d;
  - QA-18 and QA-19, fixed and verified at a99ad83;
  - QA-20, fixed and verified at d0c3e08, with its details private.
- **Unchanged:**
  - QA-1 and QA-2 are in the backlog (WI-006);
  - QA-3 is fixed and verified in WI-002;
  - QA-12 is fixed.
- **Sign-off withheld at d0c3e08.**

---

## Round 6: retest of QA-23 on 10c017b — 2026-12-25

**Build:** `shop/WI-001-shop-bootstrap` at **10c017b**. Its parent is d0c3e08, and there was no rewrite.
- 10c017b changes only `tests/test_repo_hygiene.py` (`git diff --stat d0c3e08 10c017b`).
- Every check ran in clean clones. Logs are in `$QA_WORK/qa2/w1r3/logs/`, named `w1r3/logs/…` below.

**Summary:**
- **QA-23:** fixed and verified; its details stay private.
- **QA-17 to QA-20** stay closed.
- **Full suite:** **1426 passed** on 3.11.18 and on 3.13.18, with 65 hygiene tests.
- **History:** all 17 commits are signed with the same key, and none of the cut wording is in any commit.
- **2 new findings,** both Low, origin 2, and public. They are parts of AC-5 that the hygiene test doesn't check:
  - **QA-24:** CI's triggers;
  - **QA-25:** the Python each test leg runs.
- **No sign-off while QA-24 and QA-25 are open.**

| Check | Command | Result |
| --- | --- | --- |
| What changed | `git diff --stat d0c3e08 10c017b` | only `tests/test_repo_hygiene.py` (+104 −24). CONTRIBUTING, the hook config and `.github` are unchanged, so AC-2 was not rerun: Round 4's AC-2 results stand. |
| Full suite (`w1r3/logs/full-suite.txt`) | from the root of a clean clone of 10c017b: `QT_QPA_PLATFORM=offscreen <venv>/bin/python -m pytest -q -p no:cacheprovider -rs`, with `$QA_WORK/ci/lock3.11` and `lock3.13` | <ul><li>3.11.18: `1426 passed, 6 warnings in 58.85s`.</li><li>3.13.18: `1426 passed, 6 warnings in 55.16s`.</li><li>`tests/test_repo_hygiene.py` alone: `65 passed` on each.</li><li>The 6 warnings are the same Qt deprecation warnings from `tests/test_gui.py` as before.</li><li>`bethmm` comes from the clone, `pip check` is clean, and `git status` shows 0 changes before and after.</li></ul> |
| History (`w1r3/logs/history.txt`) | signatures checked as in B4, over 9727b69..10c017b; `git log -p 9727b69..10c017b` searched for the cut wording | <ul><li>All 17 commits give `G`, with key `SHA256:32dP45eSMmVSt/G/CGvcxl/P+MO3Nwj9xeTh/GSA2wc`.</li><li>The search (4,128 lines) finds 0 hits for each of the 18 phrases.</li></ul> |

**Mutation sets on the real `ci.yml`.**
- Logs: `w1r3/logs/mutants.txt`, `mutants2.txt`, `mutants3.txt`, `mutants4.txt`, `mutants5.txt` and `mutants6.txt`.
- Each mutant was applied in a scratch clone of 10c017b, tested with `python -m pytest -q tests/test_repo_hygiene.py` (CI-locked 3.13 venv), then reverted.
- The unmutated tree gives `65 passed` before and after each set, and `git status` is clean at the end.

| Mutant | Result at 10c017b |
| --- | --- |
| Rounds 2 to 4's sets | the same as at d0c3e08:<ul><li>26 + 8 + 3 + 8 killed.</li><li>Survivors, none of them a gap:<ul><li>M3 is refused by pip.</li><li>M12 and M12c change only the lint job's Python, which AC-5 doesn't cover.</li><li>N7 and N8 (an allowed action pinned to another commit) are in BL-6.</li></ul></li></ul> |
| **QA-23's 3 mutants** (details private) | **all killed**: `test_ac5_ci_does_what_the_test_lists_in_that_order` fails for each, and nothing else |
| Round 5's other tries | <ul><li>A YAML anchor, a `<<:` merge key and a workflow-level `QT_QPA_PLATFORM`: killed, as before.</li><li>The mutant I judged not a gap in round 5 is now killed too.</li></ul> |
| New tries (`w1r3/scripts/mutants6.py`): 14, each checked with actionlint, which gives exit 0 for all 14 | <ul><li>Killed: a fourth job running an allowed line; a URL split inside its quotes (bash would join it, the test adds a space).</li><li>**Survive, and are gaps:**<ul><li>4 trigger changes: **QA-24**;</li><li>2 matrix changes: **QA-25**.</li></ul></li><li>Survive, and are not gaps: the 6 rows below.</li></ul> |

The survivors that are not gaps:

| Mutant | Why it isn't a gap |
| --- | --- |
| `include:` adds a 3.12 leg | It adds testing. AC-5's two versions still run. |
| `shell: bash` on the install step | This is stricter: it adds `-o pipefail`. |
| An unused matrix on the secrets job | It changes nothing that runs. |
| `cancel-in-progress: true` | No AC covers it. It is review 1's nit, which was already taken up. |
| The lint job's checkout written `with: {persist-credentials: off}` | The new line check reads only block-style `persist-credentials:` lines, so it doesn't see a flow-style one. This has no effect. actions/checkout at the pinned commit (`src/input-helper.ts`, line 168) turns credentials on only for an input that upper-cases to `TRUE`. |
| The secrets checkout with `fetch-depth: false` | PyYAML reads `False`, which equals `0`. checkout reads the string `false`, and lines 123–126 turn a value that isn't a number into 0, the full history. So both give the full history. |

### QA-24: [Repo] The hygiene test reads only part of CI's triggers: a filter can stop CI running on pull requests or on pushes to main, and a `pull_request_target` trigger passes
- **Severity:** Low. There is no effect today: it is a gap in the automated check of an AC and of a design rule. A reviewer sees a change to `ci.yml` in the diff.
- **Route to:** Developer
- **Stage of origin:** 2 Build. The trigger assertion has been in WI-001's new `tests/test_repo_hygiene.py` since its first commit.
- **Build:** 10c017b
- **Steps to reproduce:** in a scratch clone, make any one of these changes to `.github/workflows/ci.yml`, then run `QT_QPA_PLATFORM=offscreen python -m pytest -q tests/test_repo_hygiene.py`:
  1. under `  pull_request:`, add `    paths: ["docs/**"]`;
  2. under `  pull_request:`, add `    types: [closed]`;
  3. under `    branches: [main]`, add `    paths-ignore: ["**"]`;
  4. after `  pull_request:`, add the line `  pull_request_target:`.
- **Expected:** a test fails.
  - AC-5 begins "Given a push or pull request, when CI runs".
  - The design's CI security list says "no `pull_request_target`".
  - AC-10 says the hygiene test automates AC-1 to AC-8.
- **Actual:**
  - `65 passed` for each of the 4 changes, and actionlint exits 0 (`w1r3/logs/mutants6.txt`, P4 to P7).
  - With 1 and 2, CI no longer runs on an ordinary pull request. With 3, it never runs on a push to `main`.
  - The test asserts only `"pull_request" in triggers and triggers["push"]["branches"] == ["main"]`.
- **Suggested fix**, tried in a scratch clone (`w1r3/logs/mutants6-with-scratch-fix.txt`): compare the triggers as a whole:
  ```
  assert triggers == {"push": {"branches": ["main"]}, "pull_request": None, "workflow_dispatch": None}
  ```
  The unmutated tree passes (`65 passed`), and all 4 mutants fail.
- **Linked AC:** AC-5, AC-10; design.md, CI security
- **Status:** Closed: fixed and verified at de326b1. Evidence: Round 7.

### QA-25: [Repo] The hygiene test doesn't check that each test leg runs its own Python, so CI can test 3.13 twice and never 3.11
- **Severity:** Low. There is no effect today: it is a gap in the automated check of an AC, of the same kind as QA-12.
- **Route to:** Developer
- **Stage of origin:** 2 Build. The matrix assertion has been in WI-001's new `tests/test_repo_hygiene.py` since its first commit.
- **Build:** 10c017b
- **Steps to reproduce:** in a scratch clone, make either change to `.github/workflows/ci.yml`, then run the hygiene test as above:
  1. in the test job, replace `python-version: ${{ matrix.python }}` with `python-version: "3.13"`;
  2. under `        python: ["3.11", "3.13"]`, add `        exclude:` and `          - python: "3.11"`.
- **Expected:** a test fails. AC-5 says the tests run "on Ubuntu 24.04 for Python 3.11 and 3.13", and 3.11 is the oldest Python the app supports.
- **Actual:**
  - `65 passed` for each, and actionlint exits 0 (`w1r3/logs/mutants6.txt`, P1 and P2).
  - With 1, both legs run 3.13. With 2, only the 3.13 leg runs.
  - The test asserts only `test_job["strategy"]["matrix"]["python"] == ["3.11", "3.13"]`. That is why round 2's mutant that drops 3.13 from the list is killed, but these two are not.
- **Suggested fix**, tried in the same scratch clone:
  ```
  assert test_job["strategy"] == {"fail-fast": False, "matrix": {"python": ["3.11", "3.13"]}}
  setup = [s for s in test_job["steps"] if s.get("uses", "").startswith("actions/setup-python@")]
  assert [s["with"] for s in setup] == [{"python-version": "${{ matrix.python }}"}]
  ```
  - The unmutated tree passes, and both mutants fail.
  - It also fails on a 3.12 leg added with `include:`, so adding a leg would need a test change too.
- **Linked AC:** AC-5, AC-10
- **Status:** Closed: fixed and verified at de326b1. Evidence: Round 7.

### Result (round 6)

- **Open: QA-24 and QA-25** (Low, origin 2, public). Each needs a fix here, or the owner's agreement to move it to the backlog.
- **Closed:**
  - QA-17, fixed and verified at ea3e66d;
  - QA-18 and QA-19, fixed and verified at a99ad83;
  - QA-20, fixed and verified at d0c3e08;
  - QA-23, fixed and verified at 10c017b.

  QA-19, QA-20 and QA-23 keep their details private.
- **Unchanged:**
  - QA-1 and QA-2 are in the backlog (WI-006);
  - QA-3 is fixed and verified in WI-002;
  - QA-12 is fixed.
- **Sign-off withheld at 10c017b.**

---

## Round 7: retest of QA-24 and QA-25 on de326b1 — 2026-12-25

**Build:** `shop/WI-001-shop-bootstrap` at **de326b1**. Its parent is 10c017b, and there was no rewrite.
- de326b1 changes only `tests/test_repo_hygiene.py` (`git diff --stat 10c017b de326b1`: +58 −8).
- Every check ran in clean clones. Logs are in `$QA_WORK/qa2/w1r4/logs/`, named `w1r4/logs/…` below.

**Summary:**
- **QA-24 and QA-25:** fixed and verified. The hygiene test now compares CI's triggers, the test job's strategy and its setup-python input as a whole, and all 6 of round 6's mutants for them fail.
- **QA-17 to QA-20 and QA-23** stay closed.
- **Full suite:** **1435 passed** on 3.11.18 and on 3.13.18, with 74 hygiene tests.
- **History:** all 18 commits are signed with the same key, and none of the cut wording is in any commit.
- **1 new finding: QA-26** (Low, origin 2). Its details are routed privately to Security.
- **No sign-off while QA-26 is open.**

| Check | Command | Result |
| --- | --- | --- |
| What changed | `git diff --stat 10c017b de326b1` | only `tests/test_repo_hygiene.py`. CONTRIBUTING, the hook config and `.github` are unchanged, so AC-2 was not rerun: Round 4's AC-2 results stand. |
| Full suite (`w1r4/logs/full-suite.txt`) | from the root of a clean clone of de326b1: `QT_QPA_PLATFORM=offscreen <venv>/bin/python -m pytest -q -p no:cacheprovider -rs`, with `$QA_WORK/ci/lock3.11` and `lock3.13` | <ul><li>3.11.18: `1435 passed, 6 warnings in 52.18s`.</li><li>3.13.18: `1435 passed, 6 warnings in 58.04s`.</li><li>`tests/test_repo_hygiene.py` alone: `74 passed` on each.</li><li>The 6 warnings are the same Qt deprecation warnings from `tests/test_gui.py` as before.</li><li>`bethmm` comes from the clone, `pip check` is clean, and `git status` shows 0 changes before and after.</li></ul> |
| History (`w1r4/logs/history.txt`) | signatures checked as in B4, over 9727b69..de326b1; `git log -p 9727b69..de326b1` searched for the cut wording | <ul><li>All 18 commits give `G`, with key `SHA256:32dP45eSMmVSt/G/CGvcxl/P+MO3Nwj9xeTh/GSA2wc`.</li><li>The search (4,256 lines) finds 0 hits for each of the 18 phrases.</li></ul> |
| The new test of 9 changes | `pytest -q tests/test_repo_hygiene.py -k every_change_that_skips -v` | `9 passed`: each of the 9 changes to the parsed workflow makes `_check_ac5` fail. They cover the 4 trigger changes from QA-24, the 2 matrix changes from QA-25, a 3.12 leg, `cancel-in-progress: true` and a second setup-python. |

**Mutation sets on the real `ci.yml`.**
- Logs: `w1r4/logs/mutants.txt` to `mutants7.txt`.
- Each mutant was applied in a scratch clone of de326b1, tested with `python -m pytest -q tests/test_repo_hygiene.py` (CI-locked 3.13 venv), then reverted.
- The unmutated tree gives `74 passed` before and after each set, and `git status` is clean at the end.

| Mutant | Result at de326b1 |
| --- | --- |
| Rounds 2 to 5's sets | the same as at 10c017b:<ul><li>26 + 8 + 3 + 8 + 8 killed, QA-23's 3 among them.</li><li>Survivors, none of them a gap:<ul><li>M3 is refused by pip.</li><li>M12 and M12c change only the lint job's Python, which AC-5 doesn't cover.</li><li>N7 and N8 (an allowed action pinned to another commit) are in BL-6.</li></ul></li></ul> |
| **Round 6's set** (`w1r3/scripts/mutants6.py`, 14) | <ul><li>**QA-25's 2 (P1, P2) and QA-24's 4 (P4 to P7): all killed** by `test_ac5_ci_runs_lint_secret_scan_and_tests`.</li><li>Also killed now: P3 (a 3.12 leg), P8 (a flow-style checkout with `off`), P9 (`fetch-depth: false`) and P12 (`cancel-in-progress: true`). Round 6 judged these 4 not gaps, and the test is now stricter on each.</li><li>P10 and P13 are still killed.</li><li>P11 (`shell: bash`, which is stricter) and P14 (an unused matrix on the secrets job) still survive. Neither has an effect.</li></ul>These match the developer's run. |
| New tries (`w1r4/scripts/mutants7.py`, 5, and `mutants7b.py`, 2; actionlint exits 0 for each of the 4 that change `ci.yml`, in `w1r4/logs/mutants7b.txt`) | <ul><li>Killed: `"persist\x2dcredentials": true` (an escaped key) with `# persist-credentials: false` in a comment, which fools the line check; the same with the string `"TRUE"`. The parsed check (`is False`) fails for both.</li><li>**Survives, and is a gap: 1, which is QA-26.** Its details are private.</li><li>Survive, and are not gaps: the 4 rows below.</li></ul> |

The survivors that are not gaps:

| Mutant | Why it isn't a gap |
| --- | --- |
| A control for QA-26 | Its details are private. It changes nothing that runs. |
| A `pytest.ini` with `addopts = --ignore=tests/test_repo_hygiene.py` | CI's `python -m pytest -q` then collects 1,361 tests, none of them hygiene tests. This works the same way as deleting the test file: it shows in the diff, and no test can check that it is itself run. |
| The escaped key `"persist\x2dcredentials": off`, with the word false in a comment | This has no effect. PyYAML reads `off` as `False`. GitHub passes the action the string `off`, and checkout (`src/input-helper.ts`, line 168) turns credentials on only for an input that upper-cases to `TRUE`. |
| `fetch-depth: 0x0` | This has no effect. It is the int 0 for both PyYAML and GitHub's YAML 1.2 parser, so it gives the full history. |

### QA-26: [Security] Title withheld until fixed
- **Severity:** Low
- **Route to:** Security (private), then the Developer
- **Stage of origin:** 2 Build
- **Build:** de326b1
- **Details:** `.shop/private/qa-to-security-WI-001.md`, under "QA-24 and QA-25 retest, and QA-26 (de326b1)". This includes the steps, the evidence and a fix tried in a scratch clone.
- **Linked AC:** AC-5, AC-10
- **Status:** Closed: fixed and verified at e00c7fe, after failed retests at e8c7ab1 and 57c47a8. It holds at bf0c9dc. Evidence: Rounds 8 to 10.

### Result (round 7)

- **Open: QA-26** (Low, private, origin 2). It needs a fix here, or the owner's agreement to move it to the backlog.
- **Closed:**
  - QA-17, fixed and verified at ea3e66d;
  - QA-18 and QA-19, fixed and verified at a99ad83;
  - QA-20, fixed and verified at d0c3e08;
  - QA-23, fixed and verified at 10c017b;
  - QA-24 and QA-25, fixed and verified at de326b1.

  QA-19, QA-20 and QA-23 keep their details private.
- **Unchanged:**
  - QA-1 and QA-2 are in the backlog (WI-006);
  - QA-3 is fixed and verified in WI-002;
  - QA-12 is fixed.
- **Sign-off withheld at de326b1.**

---

## Round 8: retest of QA-26 on e8c7ab1 — 2026-12-26

**Build:** `shop/WI-001-shop-bootstrap` at **e8c7ab1**. Its parent is de326b1, and there was no rewrite.
- e8c7ab1 changes only `tests/test_repo_hygiene.py` (`git diff --stat de326b1 e8c7ab1`: +18). It adds `test_ac5_nothing_in_the_tree_changes_what_the_secret_scan_looks_for`.
- Every check ran in clean clones. Logs are in `$QA_WORK/qa2/w1r5/logs/`, named `w1r5/logs/…` below.
- The head moved to 57c47a8 while this round ran. Round 9 has the retest there.

**Summary:**
- **QA-26: not verified at e8c7ab1.** The new test kills every shape QA logged, but more shapes of the same defect pass it. QA found two of them, and Security's retest found the same two and one more. They are counted once, under QA-26, as Security did. The details are private.
- **QA-17 to QA-20 and QA-23 to QA-25** stay closed.
- **Full suite:** **1436 passed** on 3.11.18 and on 3.13.18, with 75 hygiene tests.
- **History:** all 19 commits are signed with the same key, and none of the cut wording is in any commit.
- **No new finding.** A case QA found that is not QA-26's shape is Security's SEC-21, so it gets no QA ID.
- **A round-3 gap is closed:** Fedora's gitleaks package version can now be read (row 5).
- **Sign-off withheld at e8c7ab1.**

| Check | Command | Result |
| --- | --- | --- |
| What changed | `git diff --stat de326b1 e8c7ab1` | only `tests/test_repo_hygiene.py`. CONTRIBUTING, the hook config and `.github` are unchanged, so AC-2 was not rerun: Round 4's AC-2 results stand. |
| Full suite (`w1r5/logs/full-suite.txt`) | from the root of a clean clone of e8c7ab1: `QT_QPA_PLATFORM=offscreen <venv>/bin/python -m pytest -q -p no:cacheprovider -rs`, with `$QA_WORK/ci/lock3.11` and `lock3.13` | <ul><li>3.11.18: `1436 passed, 6 warnings in 45.62s`.</li><li>3.13.18: `1436 passed, 6 warnings in 50.26s`.</li><li>`tests/test_repo_hygiene.py` alone: `75 passed` on each.</li><li>The 6 warnings are the same Qt deprecation warnings from `tests/test_gui.py` as before.</li><li>`bethmm` comes from the clone, `pip check` is clean, and `git status` shows 0 changes before and after.</li></ul> |
| History (`w1r5/logs/history.txt`) | signatures checked as in B4, over 9727b69..e8c7ab1; `git log -p 9727b69..e8c7ab1` searched for the cut wording | <ul><li>All 19 commits give `G`, with key `SHA256:32dP45eSMmVSt/G/CGvcxl/P+MO3Nwj9xeTh/GSA2wc`.</li><li>The search (4,307 lines) finds 0 hits for each of the 18 phrases.</li></ul> |
| CI's lint and secret scan (`w1r5/logs/actionlint.txt`, `gitleaks-head.txt`) | `actionlint` (1.7.12) in the clone; `gitleaks git --redact --no-banner .` (8.30.1) in the clone | exit 0; `94 commits scanned`, `no leaks found`, exit 0 |
| Fedora's gitleaks package (round 3's A1 was not run) | Fedora 45's release repo metadata (`releases/45/Everything/x86_64/os/repodata` on dl.fedoraproject.org), read with Python's `zstandard` | `gitleaks 8.30.1-2.fc45`. That is the version CONTRIBUTING's Fedora line states, and it is new enough for the hook (8.19.1 or newer). **Not run:** installing and running Fedora's package itself. |

**Mutation sets.**
- Logs: `w1r5/logs/mutants.txt` to `mutants8.txt`.
- Each mutant was applied in a scratch clone of e8c7ab1, tested with `python -m pytest -q tests/test_repo_hygiene.py` (CI-locked 3.13 venv), then reverted.
- The unmutated tree gives `75 passed` before and after each set, and `git status` is clean at the end.

| Mutant | Result at e8c7ab1 |
| --- | --- |
| Rounds 2 to 6's sets | the same as at de326b1:<ul><li>26 + 8 + 3 + 8 + 8 + 12 killed.</li><li>Survivors, none of them a gap, as judged before: M3, M12, M12c, N7, N8 (BL-6), P11 and P14.</li></ul> |
| Round 7's set (`w1r4/scripts/mutants7.py`, 5, and `mutants7b.py`, 2) | <ul><li>**QA-26's mutant is killed** by the new test: `1 failed, 74 passed`.</li><li>The control for QA-26 is killed too. It changes nothing that runs, but the new test forbids the file outright, which is the lower-risk choice the coordinator named.</li><li>The two escaped keys set to true are still killed.</li><li>The `pytest.ini` `--ignore`, the escaped key with `off`, and `fetch-depth: 0x0` still survive. Round 7 judged these not gaps.</li></ul> |
| New tries (`w1r5/mutants8.py`, 9) | <ul><li>**5 tries of QA-26's logged shapes, in other places and forms: all killed**, each `1 failed, 74 passed`. They match the coordinator's own 6.</li><li>**Survive, and are QA-26's defect: 2.** Security's retest found the same 2, so they are counted under QA-26.</li><li>Survive, and are not gaps: 2 controls.</li></ul>The details are private. |

QA also tried other ways round by hand (scratch repos `w1r5/gl-*`). Most leave the scan as it was. One that doesn't is a file whose own contents make git take it as binary. That is Security's SEC-21, so it gets no QA ID. The details are in the private note, under "QA-26 retest (e8c7ab1)".

### Not run (round 8)
- **AC-2:** not rerun. Not needed, as nothing it covers changed.
- **Fedora's gitleaks package:** found in the repo metadata (row 5) but not installed or run. Its RPM's GPG signature was not checked either, because there is no `rpm` tool here.

### Result (round 8)

- **Open: QA-26** (Low, private, origin 2): not verified at e8c7ab1. Security's SEC-21 is open too; Security tracks it.
- **Closed:** as in round 7, apart from QA-26.
- **Sign-off withheld at e8c7ab1.**

---

## Round 9: retest of QA-26 on 57c47a8 — 2026-12-26

**Build:** `shop/WI-001-shop-bootstrap` at **57c47a8**. Its parent is e8c7ab1, and there was no rewrite.
- 57c47a8 changes CI's secret scan step, the hook's entry, CONTRIBUTING's scan command, the PR template's scan line and `tests/test_repo_hygiene.py` (`git diff --stat e8c7ab1 57c47a8`: 5 files, +38 −12). It adds `test_ac6_no_attributes_hide_changes_from_the_hook_s_secret_scan`.
- Every check ran in clean clones. Logs are in `$QA_WORK/qa2/w1r6/logs/`, named `w1r6/logs/…` below.

**Summary:**
- **QA-26: not verified at 57c47a8,** its second failed retest. CI's new scan command and the new hook test stop every shape QA and Security had listed. But QA found 2 more shapes that pass CI's scan and every hygiene test. Security's retest of 57c47a8 found the same 2 and 2 more. They are counted as Security and the coordinator count them, under QA-26 and SEC-21, so they have no QA ID. The details are private.
- **SEC-21:** CI's step, replayed as `ci.yml` writes it, finds both of its shapes. Security verifies SEC-21.
- **Full suite:** **1437 passed** on 3.11.18 and on 3.13.18, with 76 hygiene tests. That confirms the coordinator's count.
- **History:** all 20 commits are signed with the same key, and none of the cut wording is in any commit.
- **No sign-off while QA-26 is open.**

*Corrected after Security's retest of 57c47a8: a first draft of this round, not reported, logged the second shape below as a new QA-28. Security had found it too, so it has no QA ID, and QA-28 is used in round 10 for another finding.*

| Check | Command | Result |
| --- | --- | --- |
| What changed | `git diff --stat e8c7ab1 57c47a8` | the 5 files above. The gitleaks install block in CONTRIBUTING is unchanged, so AC-2's install was not rerun. Round 4's results stand. |
| Full suite (`w1r6/logs/full-suite.txt`) | as in round 8, in a clean clone of 57c47a8 | <ul><li>3.11.18: `1437 passed, 6 warnings in 47.72s`.</li><li>3.13.18: `1437 passed, 6 warnings in 47.56s`.</li><li>`tests/test_repo_hygiene.py` alone: `76 passed` on each.</li><li>`bethmm` comes from the clone, `pip check` is clean, and `git status` shows 0 changes before and after.</li></ul> |
| History (`w1r6/logs/history.txt`) | as in round 8, over 9727b69..57c47a8 | <ul><li>All 20 commits give `G`, with key `SHA256:32dP45eSMmVSt/G/CGvcxl/P+MO3Nwj9xeTh/GSA2wc`.</li><li>The search (4,473 lines) finds 0 hits for each of the 18 phrases.</li><li>No commit on any ref holds a case from the replay below, so CI isn't affected today.</li></ul> |
| CI's scan step on the real history (`w1r6/logs/ci-step-head.txt`) | the step's `run:` text, read from `ci.yml` with PyYAML, run with `bash -e` and `RUNNER_TEMP` holding gitleaks 8.30.1, in a clean clone of 57c47a8 | `100 commits scanned`, `no leaks found`, exit 0. The clone has the main checkout's 6 refs, and `git rev-list --all` counts 100 commits, 5 of them merges. The coordinator's 99 came from another set of refs. |
| actionlint (`w1r6/logs/actionlint.txt`) | `actionlint` 1.7.12 in the clone | exit 0 |

**CI's step and the hook, replayed** (`w1r6/scripts/replay9.sh` and `hook9.sh`; logs `w1r6/logs/replay9.txt` and `hook9.txt`).
- Each case was built and committed in a clone of 57c47a8, with a fake GitHub token made with Python's `secrets`.
- CI's step then ran, as in the table above, in a fresh `--no-local` clone of that one, as actions/checkout gives it the history. Then the hygiene tests ran on the case's tree.
- For the hook, each case was staged but not committed, and the hook's `entry`, read from `.pre-commit-config.yaml`, was run in the clone.

| Cases | CI's step | Hygiene tests | Hook |
| --- | --- | --- | --- |
| The control: a token, committed | `leaks found: 1`, exit 1 | `76 passed` | `leaks found: 1` |
| QA-26's 3 logged shapes, and the 7 shapes Security and the coordinator listed for QA-26 and SEC-21 | **the token is found in all 10**, exit 1 | 7 of the 10 fail a test. The 3 that pass are caught by CI's scan. | 2 tried. The marker: found. SEC-21's file shape: missed, as Security expected: the hook's `git diff` can't take `--text`, and CI's scan finds it. |
| **QA-26's first new shape, 3 forms** | **`no leaks found`, exit 0, for all 3** | 2 of the 3 pass every test | **missed** (`no leaks found`; 1 form tried) |
| **QA-26's second new shape, 2 forms** (`replay9.txt`, `replay9b.txt`) | **`no leaks found`, exit 0, for both** | both pass every test | caught (`leaks found: 1`; 1 form tried) |
| 1 case that no gitleaks mode can read | `no leaks found` | passes | not tried |

The last row is a limit of a scan by regular expressions, not of this item's setup, so it isn't logged. The private note has it, for Security to judge.

**Mutation sets.**
- Logs: `w1r6/logs/mutants*.txt`.
- Each mutant was applied in a scratch clone of 57c47a8, tested with `python -m pytest -q tests/test_repo_hygiene.py` (CI-locked 3.13 venv), then reverted.
- The unmutated tree gives `76 passed` before and after each set, and `git status` is clean at the end.

| Mutant | Result at 57c47a8 |
| --- | --- |
| Rounds 2 to 7's sets | the same as at e8c7ab1, apart from 7 mutants written for the old one-line scan step:<ul><li>M11, N10, O1, O2 and O3 no longer apply.</li><li>O5 and O8 apply only in part, as an anchor with nothing using it, so their `76 passed` means nothing.</li></ul>Survivors, none of them a gap, as judged before: M3, M12, M12c, N7, N8 (BL-6), P11, P14, and round 7's 3. |
| The 7, rewritten for the new step, and 1 more (`w1r6/scripts/mutants5b.py`, 8) | **all 8 killed.** The extra one is QA-23's shape, given through a merge key. actionlint also refuses 3 of the 8. |
| Round 8's tries (`w1r5/mutants8.py`, 9) | 8 killed, including round 8's 2 survivors, which a new test now refuses. The control passes. |
| New tries (`w1r6/scripts/mutants9.py`, 10) | 4 killed. **3 survive, and are QA-26's remaining shape.** 3 controls survive, which is right. |
| Weaker scan commands (`w1r6/scripts/mutants10.py`, 12) | **all 11 killed**, each with 8 tests failing for `ci.yml` and 1 for CONTRIBUTING or the hook. They are: each of the 5 changes the coordinator tried, and 3 more changes to the flags and log options in `ci.yml`, one of them a trailing space; `--text` dropped from CONTRIBUTING; the flag dropped from the hook; and `args` added to the hook. The trailing space matters: gitleaks then scans `0 commits` and exits 0. The command is pinned exactly, so the test catches it. The control, a reworded comment, passes. |

**Fixes tried in scratch clones (not committed), for both new shapes:** each kills its cases, and the controls and the unmutated tree pass. For the second, the real history is still clean, with the same 100 commits scanned. Details are in the private note. e00c7fe took another approach to both (round 10).

### Not run (round 9)
- **A real GitHub Actions run:** not run, as there is no runner here. CI's step was replayed from `ci.yml`'s own text instead.
- **AC-2's install block:** unchanged, so not rerun.

### Result (round 9)

- **Open:**
  - QA-26 (Low, private, origin 2): not verified at e8c7ab1 or at 57c47a8.

  Security's SEC-21 is Security's to verify.
- **Closed:** as in round 7, apart from QA-26.
- **Sign-off withheld at 57c47a8.**

---

## Round 10: retest of QA-26 on e00c7fe, and the head at bf0c9dc — 2026-12-26

**Builds:** the head moved twice in this round. My verdict is on **bf0c9dc**. Where a result is from e00c7fe, it says so.
- **e00c7fe**, on 57c47a8, signed `G`.
  - It adds a second step to CI's secrets job, which scans every object the history holds. CONTRIBUTING shows it, and the PR template points to both scans.
  - `test_ac6_no_attribute_files_change_what_git_shows_or_stores` replaces round 9's attribute test (`git diff --stat 57c47a8 e00c7fe`: 4 files, +22 −11).
- **bf0c9dc**, on e00c7fe, signed `G` with the same key. It adds a third step to the secrets job, pinned in `tests/test_repo_hygiene.py` (2 files, +21 −1).
- Every check ran in clean clones. Logs are in `$QA_WORK/qa2/w1r7/logs/` (e00c7fe) and `$QA_WORK/qa2/w1r8/logs/` (bf0c9dc), named `w1r7/…` and `w1r8/…` below.

**Summary:**
- **QA-26: fixed and verified at e00c7fe,** after the failed retests at e8c7ab1 and 57c47a8. It holds at bf0c9dc. Every shape of it that QA and Security found is now refused by a hygiene test.
- **SEC-21:** Security's to verify. In QA's replay at bf0c9dc, CI finds every case I tried for it.
- **2 new findings, both Low, origin 2:**
  - **QA-28** (private): 2 cases with a token in the history pass every secret step CI has (two at e00c7fe, three at bf0c9dc) and every hygiene test. The details are routed privately to Security.
  - **QA-33:** CONTRIBUTING's checks don't include bf0c9dc's step.
- **Full suite at bf0c9dc:** **1437 passed** on 3.11.18 and on 3.13.18, with 76 hygiene tests. That confirms the coordinator's count.
- **History:** all 22 commits are signed with the same key, and none of the cut wording is in any commit.
- **Sign-off withheld at bf0c9dc** while QA-28 and QA-33 are open.

| Check | Command | Result |
| --- | --- | --- |
| What changed | `git diff --stat 57c47a8 bf0c9dc` | `ci.yml` (+20), `tests/test_repo_hygiene.py`, CONTRIBUTING (+1) and the PR template. `.pre-commit-config.yaml` is unchanged, so the hook was not replayed again. |
| Full suite (`w1r8/logs/full-suite.txt`) | as in round 8, in a clean clone of bf0c9dc | <ul><li>3.11.18: `1437 passed, 6 warnings in 57.50s`.</li><li>3.13.18: `1437 passed, 6 warnings in 58.33s`.</li><li>`tests/test_repo_hygiene.py` alone: `76 passed` on each.</li><li>`bethmm` comes from the clone, `pip check` is clean, and `git status` shows 0 changes before and after.</li></ul> |
| History (`w1r8/logs/history.txt`) | as in round 8, over 9727b69..bf0c9dc | <ul><li>All 22 commits give `G`, with key `SHA256:32dP45eSMmVSt/G/CGvcxl/P+MO3Nwj9xeTh/GSA2wc`.</li><li>The search (4,674 lines) finds 0 hits for each of the 18 phrases.</li><li>On every ref there are 0 attribute files and 0 type changes.</li></ul> |
| CI's secret steps on the real history (`w1r8/logs/ci-steps-real.txt`) | the 3 steps after the install, each `run:` read from `ci.yml` with PyYAML and run with `bash -e`, in a fresh `--no-local` clone of bf0c9dc | <ul><li>Step 1: `79 commits scanned`, `no leaks found`.</li><li>Step 2: `no leaks found`.</li><li>Step 3: exit 0, with 27 small files in this clone's refs.</li></ul>Each exits 0. |
| CONTRIBUTING's object scan, as written | in the clone, with gitleaks 8.30.1 on `PATH` | `scanned ~12752499 bytes`, `no leaks found`, exit 0 |
| actionlint (`w1r8/logs/actionlint.txt`) | `actionlint` 1.7.12 in the clone | exit 0 |

**CI's steps, replayed with cases** (`w1r7/scripts/replay10.sh` for e00c7fe, and `w1r8/scripts/replay11.sh` for bf0c9dc; logs `replay10.txt` and `replay11.txt`).
- Each case was built and committed in a clone, with a fake GitHub token made with Python's `secrets`.
- Then every step of the secrets job after the install was run, as in the table above, in a fresh `--no-local` clone of it, and the hygiene tests ran on the case's tree.

| Cases | CI's secret steps | Hygiene tests |
| --- | --- | --- |
| The control: a token, committed | found by steps 1 and 2 | `76 passed` |
| QA-26's tree shapes: 5 at bf0c9dc and 8 at e00c7fe. They are attribute files, among them one that only sets line endings (the cost the coordinator accepted), a `.gitleaks.toml`, and a kept marker. | Those with a token in the history are found by CI. | **each fails a test**, at both heads |
| Cases that only CI can catch: 13 at bf0c9dc and 12 at e00c7fe. These are the shapes from earlier rounds and from Security's retests that the tests allow, plus new ones of mine. | **all caught**, by step 1, 2 or 3 | `76 passed` |
| Security's open SEC-21: the cases I tried for it | all caught at bf0c9dc. At e00c7fe one passed CI, as Security found. | `76 passed` |
| **QA-28, 2 cases** | **at both heads, `no leaks found` in steps 1 and 2, and at bf0c9dc step 3 passes too: exit 0** | `76 passed` |
| 3 cases that no pattern scan can read | not found, at both heads | `76 passed` |
| The cost of step 3: a 24-byte file that only names the tool step 3 looks for | step 3 fails it, as the coordinator accepted. The same text in a 2,025-byte file passes. | `76 passed` |

At e00c7fe, CI's object step gave exit 0 on each QA-28 case in 10 runs of 10 (`w1r7/logs/replay10-k.txt`). The cases in the second-to-last row aren't logged, as they are limits of scanning by patterns. The private note has them, for Security to judge.

**Mutation sets.**
- Logs: `w1r8/logs/mutants*.txt`.
- Each mutant was applied in a scratch clone of bf0c9dc, tested with `python -m pytest -q tests/test_repo_hygiene.py` (CI-locked 3.13 venv), then reverted.
- The unmutated tree gives `76 passed` before and after each set, and `git status` is clean at the end.

| Mutant | Result at bf0c9dc |
| --- | --- |
| Rounds 2 to 9's sets | the same as at 57c47a8, apart from these:<ul><li>Round 8's attribute control, and round 9's 3 attribute controls with their 3 survivors, are now killed, as no attribute file is allowed.</li><li>Round 9's W8 no longer applies: the text it replaced now occurs twice. The new steps' own mutants below cover it.</li></ul>Survivors, none of them a gap, as judged before: M3, M12, M12c, N7, N8 (BL-6), P11, P14, round 7's 3, and round 9's comment control. |
| The two new steps (`w1r8/scripts/mutants11.py`, 16) | **all 15 weakenings killed**, among them a dropped `set -o pipefail` or `cd .git`, a step `env`, `continue-on-error`, `if: false`, a lower size cutoff, a pattern with a word missing, `|| true` and `exit 0`. The control, a reworded comment, passes. |
| CONTRIBUTING's object scan without `--ignore-gitleaks-allow` | killed: `test_ac2_contributing_shows_the_ci_checks` fails |

**A fix tried for QA-28 in a scratch clone (not committed):** it finds both cases and every variant I tried, while the controls stay found and the real history stays clean. Details are in the private note.

### QA-28: [Security] Title withheld until fixed
- **Severity:** Low
- **Route to:** Security (private), then the Developer
- **Stage of origin:** 2 Build
- **Build:** e00c7fe; still at bf0c9dc
- **Details:** `.shop/private/qa-to-security-WI-001.md`, under "QA-26 retest at e00c7fe, SEC-21's last part at bf0c9dc, and QA-28". This includes the steps, the evidence and a fix tried in a scratch clone.
- **Linked AC:** AC-5, AC-10
- **Status:** Closed: fixed and verified at f527b53. Evidence: round 11.

### QA-33: [Docs] CONTRIBUTING says its checks are "the same checks CI runs", but it doesn't show the step bf0c9dc adds to CI's secrets job
- **Severity:** Low. A contributor learns of that step's failure only from CI.
- **Route to:** Developer
- **Stage of origin:** 2 Build (bf0c9dc)
- **Build:** bf0c9dc
- **Steps to reproduce:** read CONTRIBUTING's "Run the checks" section, then the secrets job in `ci.yml`.
- **Expected:** the section shows every check in `ci.yml`, as it says it does, and `test_ac2_contributing_shows_the_ci_checks` pins the new one, as it does the two scans. Failing that, the section says which of CI's checks it leaves out.
- **Actual:**
  - The section lists ruff, shellcheck, the two gitleaks scans, pytest and pre-commit. bf0c9dc's step isn't there.
  - `test_ac2_contributing_shows_the_ci_checks` doesn't ask for it, and the PR template asks for "both gitleaks commands" only.
  - A contributor can trip that step, for example with the small file in the last row above, and not find out before CI runs.
- **Linked AC:** AC-2 (CONTRIBUTING shows CI's checks)
- **Status:** Closed: fixed and verified at f527b53. Evidence: round 11.

### Not run (round 10)
- **A real GitHub Actions run:** not run, as there is no runner here. Each step was replayed from `ci.yml`'s own text. A runner may behave differently for QA-28's cases. The private note says why that doesn't close it.
- **The hook:** not replayed again, as `.pre-commit-config.yaml` hasn't changed since 57c47a8.
- **AC-2's install block:** unchanged, so not rerun.

### Result (round 10)

- **Open:**
  - QA-28 (Low, private, origin 2): found at e00c7fe, still at bf0c9dc;
  - QA-33 (Low, origin 2): found at bf0c9dc.

  Security's SEC-21 is Security's to verify at bf0c9dc.
- **Closed:**
  - QA-26, fixed and verified at e00c7fe, after failed retests at e8c7ab1 and 57c47a8;
  - QA-17 to QA-20 and QA-23 to QA-25, as in round 7.
- **Sign-off withheld at bf0c9dc.**

---

## Round 11: retest of QA-28 and QA-33 on f527b53 — 2026-12-26

**Build:** **f527b53**, on bf0c9dc, signed `G` with the same key.
- It replaces CI's object step: each object the history holds is written as a file, named by its id, in a new repository under `$RUNNER_TEMP`. That repository's one commit is scanned with `gitleaks git`.
- CONTRIBUTING gives CI's three secret checks as one bracketed block, line for line. The new `test_ac2_contributing_runs_the_secret_checks_as_ci_does` compares that block with `ci.yml`. The PR template points to "the secret checks".
- `git diff --stat bf0c9dc f527b53`: 4 files, +62 −16.
- Every check ran in clean clones. Logs are in `$QA_WORK/qa2/w1r9/logs/`, named `w1r9/…` below.

**Summary:**
- **QA-28: fixed and verified at f527b53.** Its 2 cases are now found by CI's object step, and so is every token in a sweep of 189 places.
- **QA-33: fixed and verified.** The block is CI's three steps, the test pins it, and pasted as written it passes this repository and fails on each case below.
- **2 new findings, both Low, origin 2:**
  - **QA-36** (private). The details are routed privately to Security.
  - **QA-37:** the comments at the top of `.pre-commit-config.yaml` and `ci.yml` say pre-commit and CI run the same checks, so a commit that passes one passes the other. But a commit with a failing test passes pre-commit and fails CI.
- **Full suite:** **1438 passed** on 3.11.18 and on 3.13.18, with 77 hygiene tests. That confirms the coordinator's count.
- **History:** all 23 commits are signed with the same key, and none of the cut wording is in any commit.
- **Sign-off withheld at f527b53** while QA-36 and QA-37 are open.

| Check | Command | Result |
| --- | --- | --- |
| Full suite (`w1r9/logs/full-suite.txt`) | as in round 10, in a clean clone of f527b53 | <ul><li>3.11.18: `1438 passed, 6 warnings in 62.28s`.</li><li>3.13.18: `1438 passed, 6 warnings in 63.60s`.</li><li>`tests/test_repo_hygiene.py` alone: `77 passed` on each.</li><li>`bethmm` comes from the clone, `pip check` is clean, and `git status` shows 0 changes before and after.</li></ul> |
| History (`w1r9/logs/history.txt`) | as in round 10, over 9727b69..f527b53 | <ul><li>All 23 commits give `G`, with key `SHA256:32dP45eSMmVSt/G/CGvcxl/P+MO3Nwj9xeTh/GSA2wc`.</li><li>The search (4,859 lines) finds 0 hits for each of the 18 phrases.</li><li>On every ref there are 0 marker lines, 0 attribute files and 0 type changes.</li></ul> |
| CI's secret steps on the real history (`w1r9/logs/realhist.txt`) | the 3 steps after the install, each `run:` read from `ci.yml` with PyYAML and run with `bash --noprofile --norc -eo pipefail`, as GitHub runs them, in a fresh `--no-local` clone | <ul><li>Step 1: `104 commits scanned`, `no leaks found`, 0.8 s.</li><li>Step 2: 945 objects written as 945 files, `1 commits scanned`, `no leaks found`, 3.6 s.</li><li>Step 3: exit 0.</li></ul>Each exits 0. |
| CONTRIBUTING's block, as written (`w1r9/logs/contrib-block.txt`, `blockrun.txt`) | the block, cut from CONTRIBUTING.md, pasted into bash from the top folder of a clone, with gitleaks on `PATH` | exit 0 with gitleaks 8.30.1 (CI's) and with 8.19.1 (the oldest CONTRIBUTING allows), in 4.4 to 5.3 s |
| One object that can't be read (`w1r9/logs/shim-catfile.txt`) | step 2 on the control case, with a `git` wrapper that fails `cat-file` for the blob that holds the token | exit 128, after 682 of 752 files. The step fails, as the coordinator found. |
| actionlint (`w1r9/logs/actionlint.txt`) | `actionlint` 1.7.12 in the clone | exit 0 |

**CI's steps, replayed with cases** (`w1r9/scripts/replay12.sh`, `w1r9/logs/replay-all.txt`).
- As in round 10: each case was built and committed in a clone of f527b53, with a fake GitHub token made with Python's `secrets`. Then every step of the secrets job after the install was run in a fresh `--no-local` clone, and the hygiene tests ran on the case's tree.
- New this round: each step runs with `bash --noprofile --norc -eo pipefail`, as GitHub does.
- 40 cases: round 10's 32, and 8 new ones for the new step.

| Cases | CI's secret steps | Hygiene tests |
| --- | --- | --- |
| The control: a token, committed | found by steps 1 and 2 | `77 passed` |
| QA-26's tree shapes (8) | Those with a token in the history are found by CI. | **each fails a test** |
| Cases that only CI can catch, from earlier rounds (16) | **all caught**, by step 1, 2 or 3 | `77 passed` |
| **QA-28's 2 cases** | **found by step 2**: `leaks found: 1`, exit 1 | `77 passed` |
| New: a NUL file only a tag reaches; a commit with an extra header line; a 10 MB one-line file only a tag reaches, with the token at 5 MB; a last line with no newline | **each found by step 2** | `77 passed` |
| New: a token in a `.png`, in `package-lock.json`, and under `vendor/github.com/`. Step 1 skips these paths, by gitleaks' default rules. | **each found by step 2**, whose files are named by id | `77 passed` (the `.png` also fails the asset test, as it isn't in `ASSETS.md`) |
| New: 20,001 objects in one commit | found. Step 2 took 40 s, with 6 replays running at once. | `77 passed` |
| 3 cases that no pattern scan can read | not found, as in round 10 | `77 passed` |
| The cost of step 3 | as in round 10: the 24-byte file fails, and the 2,025-byte file passes | `77 passed` |

**A sweep for QA-28** (`w1r9/logs/sweep12.txt`): 200 blobs that only tags reach, in QA-28's shape, with the token in a different place in each. The private note has the details.
- Step 2 found all 189 whole tokens, in 4.0 s.
- The other 11 were my script's mistake: it placed them past the end of the file, where they were cut off.

**CONTRIBUTING's block, pasted into each case's clone** (`w1r9/scripts/blockrun.sh`, `w1r9/logs/blockrun.txt`): with gitleaks 8.30.1 and with 8.19.1, it exits 1 on the control, on QA-28's 2 cases, on K3, and on the header, NUL, tag, message, type-change, big-file and lock-file cases. It exits 1 with `::error::` on the 2 LFS cases. It exits 0 on the big file that only names git-lfs, and on this repository.

**Mutation sets.** Each mutant was applied in a scratch clone of f527b53, tested with `python -m pytest -q tests/test_repo_hygiene.py` (CI-locked 3.13 venv), then reverted. The unmutated tree gives `77 passed` before and after each set, and `git status` is clean at the end.

| Mutant | Result at f527b53 |
| --- | --- |
| Rounds 2 to 10's sets (`w1r9/logs/mutants*.txt`) | the same verdicts as at bf0c9dc, apart from these:<ul><li>Round 10's X1 to X4 and X12 no longer apply, as the old object step is gone. The new set below covers the new step.</li><li>Round 9's W4 (no `--ignore-gitleaks-allow`) no longer applies, as both scans now have that text. Removing it from step 1 alone is killed (`w1r9/logs/mutant-W4a.txt`: 9 failed), and Y9 below removes it from step 2.</li></ul>The survivors are the ones judged in earlier rounds, none of them a gap. |
| The new step and the block (`w1r9/scripts/mutants12.py`, 27) | **24 of 25 weakenings killed.** In `ci.yml`: `--no-replace-objects` dropped from either line, only blobs written, a loop failure ignored, the attributes, line-ending or hooks override dropped, `--text` dropped, `--ignore-gitleaks-allow` dropped, the ignore path back to its default, the checkout's `.git` scanned instead, the scan's exit ignored, `add` without `-f`, the old step put back, `continue-on-error`, `--max-target-megabytes=1`, and the first 100 objects only. In CONTRIBUTING: `set -e` dropped, a scan or the LFS test dropped, `--text` dropped, the lines reordered, and `--no-banner` kept. The same change made in both files is killed too. <br>**Y22 survives:** a second, stale block elsewhere in CONTRIBUTING (the old scan, in its own code block). The test checks the one bracketed block, which holds all of CI's secret checks, so I don't count it as a gap. <br>The 2 controls, reworded comments, pass. |

**QA-33's wording:** "These are the same checks CI runs" now heads the lint, shell, test and pre-commit lines, which match the `lint` and `test` jobs. The secret checks follow as their own block, and the text says how to run it. The PR template asks that "the secret checks in CONTRIBUTING.md ("Run the checks") pass".

### QA-36: [Security] Title withheld until fixed
- **Severity:** Low
- **Route to:** Security (private), then the Developer
- **Stage of origin:** 2 Build
- **Build:** f527b53
- **Details:** `.shop/private/qa-to-security-WI-001.md`, under "Round 11 (f527b53): QA-28 verified, and QA-36". This includes the steps, the evidence and a fix tried in a scratch clone.
- **Linked AC:** in the private note
- **Status:** Closed: fixed and verified at f59573c. Evidence: rounds 12 and 13, and the private note. **My mistake:** round 12 closed it at bb6d668, but three cases that Security found there were still open. f59573c fixes them, and round 13 verifies them.

### QA-37: [Docs] `.pre-commit-config.yaml` says "CI runs the same checks, so a commit that passes here passes there", and `ci.yml` says the same checks run through pre-commit, but pre-commit doesn't run the tests, so a commit with a failing test passes the hook and fails CI
- **Severity:** Low. A contributor who trusts the comment may push a commit that fails CI.
- **Route to:** Developer
- **Stage of origin:** 2 Build. Both comments came with 2137c79, and are unchanged since.
- **Build:** f527b53
- **Steps to reproduce** (`w1r9/logs/precommit-claim.txt`): in a clean clone, add a test file holding `def test_qa_always_fails(): assert 1 == 2`, stage it, run `pre-commit run --files tests/test_qa_claim.py` with gitleaks on `PATH`, then run CI's test step, `python -m pytest -q`, on it.
- **Expected:** the comments say what is true: pre-commit runs some of CI's checks, on the staged changes only, and CI also runs the full test suite and scans the whole history.
- **Actual:**
  - Every hook gives `Passed` or `Skipped`, and pre-commit exits 0. pytest gives `1 failed`, exit 1.
  - `.pre-commit-config.yaml`, lines 5 and 6: "CI (.github/workflows/ci.yml) runs the same checks, so a commit that passes here passes there."
  - `ci.yml`, lines 1 to 3: "The same checks run before each commit through pre-commit (.pre-commit-config.yaml)".
  - The other way round, CI doesn't run 6 of the hooks (merge conflicts, YAML, TOML, end of file, trailing whitespace, large files): `ci.yml` names none of them. CONTRIBUTING's "These are the same checks CI runs" also lists `pre-commit run --all-files`, which CI doesn't run. That direction does no harm, but the sentence isn't quite true.
- **Linked AC:** AC-6 (`test_ac6_pre_commit_runs_the_same_checks` checks which hooks there are, not that a pass means CI passes), and AC-2
- **Status:** Closed: fixed and verified at ad0fa11, after a partial fix at bb6d668. Evidence: round 14, "QA-37 retest".

### Not run (round 11)
- **A real GitHub Actions run:** not run, as there is no runner here. Each step was replayed from `ci.yml`'s own text, under the shell options GitHub uses.
- **Gitleaks releases between 8.19.1 and 8.30.1:** not run. Only those two were tried. 8.19.1 was downloaded from the project's GitHub release and checked against the release's checksum file.

### Result (round 11)

- **Open:** QA-36 (Low, private, origin 2) and QA-37 (Low, origin 2), found at f527b53.
- **Closed:**
  - QA-28 and QA-33, fixed and verified at f527b53;
  - QA-26, as in round 10, and QA-17 to QA-20 and QA-23 to QA-25, as in round 7.
- **Sign-off withheld at f527b53.**

## Round 12: retest of QA-36 and QA-37 on bb6d668 — 2026-12-31

**Build:** **bb6d668**, on f527b53, signed `G` with the same key.
- `git diff --stat f527b53 bb6d668`: 4 files, +81 −16: `ci.yml`, `.pre-commit-config.yaml`, CONTRIBUTING.md and `tests/test_repo_hygiene.py`, which gains one test.
- Every check ran in clean clones. Logs are in `$QA_WORK/qa2/w1r10/logs/`, named `w1r10/…` below.

**Summary:**
- **QA-36: fixed and verified at bb6d668.** The details are in the private note.
- **QA-37: partly fixed.**
  - The comments now say that a commit that passes pre-commit can still fail CI, which is true.
  - But `.pre-commit-config.yaml` now also says "CI … runs these checks too". CI runs none of the 6 file checks from pre-commit-hooks. A commit that fails 3 of them passes CI's lint and tests.
- **3 new findings, all Low, origin 2:** **QA-38**, **QA-39** and **QA-41** (private). The details are routed privately to Security.
- **Full suite:** **1439 passed** on 3.11.18 and on 3.13.18, with 78 hygiene tests. That confirms the coordinator's count.
- **History:** all 24 commits are signed with the same key, and none of the cut wording is in any commit.
- **Sign-off withheld at bb6d668** while QA-37, QA-38, QA-39 and QA-41 are open.

| Check | Command | Result |
| --- | --- | --- |
| Full suite (`w1r10/logs/full-suite.txt`) | as in round 11, in a clean clone of bb6d668 | <ul><li>3.11.18: `1439 passed, 6 warnings in 47.33s`.</li><li>3.13.18: `1439 passed, 6 warnings in 41.53s`.</li><li>`tests/test_repo_hygiene.py` alone: `78 passed` on each.</li><li>`bethmm` comes from the clone, `pip check` is clean, and `git status` shows 0 changes before and after.</li></ul> |
| History (`w1r10/logs/history.txt`) | as in round 11, over 9727b69..bb6d668 | <ul><li>All 24 commits give `G`, with key `SHA256:32dP45eSMmVSt/G/CGvcxl/P+MO3Nwj9xeTh/GSA2wc`.</li><li>The search (5,081 lines) finds 0 hits for each of the 18 phrases.</li><li>On every ref there are 0 marker lines, 0 attribute files and 0 type changes.</li></ul> |
| CI's secret steps on the real history (`w1r10/logs/realhist.txt`) | the 3 steps after the install, as in round 11, in a fresh `--no-local` clone | <ul><li>Step 1: `106 commits scanned`, `~3924473 bytes`, `no leaks found`, 0.5 s. f527b53's options on the same clone give the same 3,924,473 bytes.</li><li>Step 2: 966 objects written as 966 files, `1 commits scanned`, `no leaks found`, 2.3 s.</li><li>Step 3: exit 0.</li></ul>Each exits 0. |
| CONTRIBUTING's block, as written (`w1r10/logs/contrib-block.txt`, `blockrun.txt`) | cut from CONTRIBUTING.md and pasted into bash from the top folder of a clone, with gitleaks on `PATH` | exit 0 with gitleaks 8.30.1 and with 8.19.1, in 3.3 and 3.4 s |
| actionlint (`w1r10/logs/actionlint.txt`) | `actionlint` 1.7.12 in the clone | exit 0 |

**CI's steps, replayed with round 11's 40 cases** (`w1r10/scripts/replay13.sh`, `w1r10/logs/replay-all.txt`, `replay-compare.txt`): each case gives the same exit codes, leak counts and hygiene verdicts as at f527b53. Only the commit counts differ, by the one new commit, and the hygiene count, which is now 78.
- 28 cases are found by step 1 or step 2, and 7 fail step 3, as before.
- **My mistake, corrected:** the first run left out the script that builds K1 to K3, so those 3 cases held no token and passed. With the script back, all 3 are found, as in round 11 (`w1r10/logs/replay/K*.txt`).

**CONTRIBUTING's block, pasted into each case's clone** (`w1r10/logs/blockrun.txt`): all 32 runs (16 clones, with gitleaks 8.30.1 and 8.19.1) give the same exit code and output as in round 11.

**Mutation sets.** Each mutant was applied in a scratch clone of bb6d668, tested with `python -m pytest -q tests/test_repo_hygiene.py` (CI-locked 3.13 venv), then reverted. The unmutated tree gives `78 passed` before and after each set, and `git status` is clean at the end.

| Mutant | Result at bb6d668 |
| --- | --- |
| Rounds 2 to 11's sets (`w1r10/logs/mutants*.txt`) | the same verdicts as at f527b53, apart from 8 that no longer apply, as step 1's text changed: round 9's W3 and W7, and M11b, N10b, O1b, O5b, O8b and O9b, the forms of rounds 2, 4 and 5's mutants that were written for f527b53. Written again for the new text (`w1r10/scripts/mutants10b.py`; `mutants5c.py`, which also redoes O2b and O3b), **all 10 are killed**. Round 9's W4 and W8 still don't apply, as at f527b53. |
| Round 11's set, rewritten for bb6d668's text (`w1r10/scripts/mutants13.py`, Y1 to Y27) | **24 of 25 weakenings killed**, as at f527b53. Y22, a second, stale block, survives, as judged then. The 2 controls pass. |
| bb6d668's own changes (`mutants13.py`, X1 to X23) | **17 killed.** 5 survive, and each is equivalent in effect. The control passes. The list is in the private note. |

### QA-37 retest (`w1r10/logs/precommit-claim.txt`)

- **`ci.yml`, lines 1 to 3, now:** "pre-commit (.pre-commit-config.yaml) runs the lint and a secret scan of the staged changes before each commit, but not the tests or these scans of the whole history; CONTRIBUTING.md shows how to run each one." That is true.
- **`.pre-commit-config.yaml`, lines 5 to 7, now:** "CI (.github/workflows/ci.yml) runs these checks too, and also the full test suite and the secret scans of the whole history, which these don't: a commit that passes here can still fail there." The second half is true. The first isn't:
  - CI's lint job runs `ruff check bethmm tests tools` and `shellcheck install.sh`. It runs none of the 6 hooks from pre-commit-hooks: `ci.yml` names none of them (0 lines).
  - **Steps** (`w1r10/logs/precommit-staged.txt`, `precommit-claim.txt`): in a clean clone of bb6d668, add a file with a trailing space, a file with no final newline, and a 606 KB file, and stage them. Run `pre-commit run`, then commit with `--no-verify` and run CI's lint and test steps on the commit.
  - **Result:**
    - `pre-commit run` gives `Failed` for "fix end of files", "trim trailing whitespace" and "check for added large files", exit 1.
    - `pre-commit run --files` on the three files gives `Failed` for the first two, exit 1.
    - On the commit, ruff 0.17.8 gives exit 0, `shellcheck install.sh` exit 0, and pytest `1439 passed`, exit 0.
- **CONTRIBUTING, line 66, unchanged:** "These are the same checks CI runs on every pull request" still heads a list that includes `pre-commit run --all-files`, which CI doesn't run.
- **Suggested fix:** say what each runs: CI runs the lint and shell checks that pre-commit runs, but not its file checks. Or add a CI step that runs `pre-commit run --all-files`.

### QA-38: [Security] Title withheld until fixed
- **Severity:** Low
- **Route to:** Security (private), then the Developer
- **Stage of origin:** 2 Build
- **Build:** bb6d668
- **Details:** `.shop/private/qa-to-security-WI-001.md`, under "Round 12 (bb6d668), 2026-12-31". This includes the steps, the evidence and a fix tried in a scratch clone.
- **Linked AC:** in the private note
- **Status:** Closed: fixed and verified at ad0fa11; details private. Evidence: round 14.

### QA-39: [Security] Title withheld until fixed
- **Severity:** Low
- **Route to:** Security (private), then the Developer
- **Stage of origin:** 2 Build
- **Build:** bb6d668
- **Details:** `.shop/private/qa-to-security-WI-001.md`, under "Round 12 (bb6d668), 2026-12-31". This includes the steps, the evidence and a fix tried in a scratch clone.
- **Linked AC:** in the private note
- **Status:** Closed: fixed and verified at ad0fa11; details private. Evidence: round 14.

### QA-41: [Security] Title withheld until fixed
- **Severity:** Low
- **Route to:** Security (private), then the Developer
- **Stage of origin:** 2 Build
- **Build:** bb6d668
- **Details:** `.shop/private/qa-to-security-WI-001.md`, under "Round 12 (bb6d668), 2026-12-31". This includes the steps, the evidence and a suggested fix.
- **Linked AC:** in the private note
- **Status:** Open: not verified at 282c8f9. 282c8f9 closes every case reported before it (ad0fa11 and 318da25 each closed part), but a new route to the same defect remains. Evidence: rounds 14 and 15, and the private note.

### Not run (round 12)
- **A real GitHub Actions run:** not run, as there is no runner here. Each step was replayed from `ci.yml`'s own text, under the shell options GitHub uses.
- **Other gitleaks releases for the block:** not run. The block and its cases ran with 8.30.1 and 8.19.1 only.
- **Round 11's sweep of 200 tag-only blobs:** not run again. bb6d668 adds options to the object scan's command, but doesn't change how the object step builds or reads its files. The 40 replays, K1 to K3 among them, give round 11's results.

### Result (round 12)

- **Open:**
  - QA-37 (Low, origin 2), partly fixed at bb6d668;
  - QA-38, QA-39 and QA-41 (Low, private, origin 2), found at bb6d668.
- **Closed:**
  - QA-36, fixed and verified at bb6d668;
  - QA-28 and QA-33, as in round 11;
  - QA-26, as in round 10, and QA-17 to QA-20 and QA-23 to QA-25, as in round 7.
- **Sign-off withheld at bb6d668.**

---

## Round 13: retest on f59573c — 2026-12-31

**Build:** **f59573c**, on bb6d668, signed `G` with the same key.
- `git diff --stat bb6d668 f59573c`: 4 files, +67 −37: `ci.yml`, `.pre-commit-config.yaml`, CONTRIBUTING.md and `tests/test_repo_hygiene.py`.
- I tested it against intake.md and design.md, not against the change note.
- Every check ran in clean clones. Logs are in `$QA_WORK/qa2/w1r11/logs/`, named `w1r11/…` below.

**Summary:**
- **QA-36: fixed and verified at f59573c.** The three cases that Security found at bb6d668 are now caught, as are all of mine. The details are in the private note. Round 12 closed QA-36 too early; its status line now says so.
- **QA-37: unchanged**, so still partly fixed (see "QA-37 retest").
- **QA-38, QA-39 and QA-41: unchanged**, so still open. The private note has the retest.
- **SEC-26 (Security's, open):** I found more routes to it at f59573c, on my own, before Security's report. They share its root cause, so I count no new finding. Security's tried fix closes all of them. The details are in the private note.
- **No new QA findings.**
- **Full suite:** **1439 passed** on 3.11.18 and on 3.13.18, with 78 hygiene tests. That matches Security's count.
- **History:** all 25 commits are signed with the same key, and none of the cut wording is in any commit.
- **Sign-off withheld at f59573c** while QA-37, QA-38, QA-39, QA-41 and SEC-26 are open.

| Check | Command | Result |
| --- | --- | --- |
| Full suite (`w1r11/logs/full-suite.txt`) | as in round 12, in a clean clone of f59573c | <ul><li>3.11.18: `1439 passed, 6 warnings in 113.01s`.</li><li>3.13.18: `1439 passed, 6 warnings in 44.31s`.</li><li>`tests/test_repo_hygiene.py` alone: `78 passed` on each.</li><li>`bethmm` comes from the clone, `pip check` is clean, and `git status` shows 0 changes before and after.</li></ul> |
| History (`w1r11/logs/history.txt`) | as in round 12, over 9727b69..f59573c | <ul><li>All 25 commits give `G`, with key `SHA256:32dP45eSMmVSt/G/CGvcxl/P+MO3Nwj9xeTh/GSA2wc`.</li><li>The search (5,312 lines) finds 0 hits for each of the 18 phrases.</li><li>On every ref there are 0 marker lines, 0 attribute files and 0 type changes.</li></ul> |
| CI's secret steps on the real history (`w1r11/logs/realhist.txt`) | the 3 steps after the install, as in round 12, in a fresh `--no-local` clone | <ul><li>Step 1: `108 commits scanned`, `~3938269 bytes`, `no leaks found`, 0.6 s. f527b53's options, bb6d668's and f59573c's each read the same 108 commits and 3,938,269 bytes.</li><li>Step 2: 989 objects written as 989 files, `1 commits scanned`, `no leaks found`, 2.6 s.</li><li>Step 3: exit 0.</li></ul>Each exits 0. |
| CONTRIBUTING's block, as written (`w1r11/logs/contrib-block.txt`, `blockrun.txt`) | cut from CONTRIBUTING.md and pasted into bash from the top folder of a clone, with gitleaks on `PATH` | exit 0, `no leaks found` from both scans: 3.1 s in the first run; 3.3 s with gitleaks 8.30.1 and 3.6 s with 8.19.1 in the block runs |
| actionlint (`w1r11/logs/actionlint.txt`) | `actionlint` 1.7.12 in the clone | exit 0 |

**CI's steps, replayed with round 12's 40 cases** (`w1r11/scripts/replay14.sh`, `w1r11/logs/replay-all.txt`, `replay-compare.txt`): each case gives round 12's exit codes, leak counts and hygiene verdicts. 37 logs are the same apart from commit counts, byte counts and times. K1 to K3 differ only in their blob IDs, which are random by design.
- 28 cases are found by step 1 or step 2, and 7 fail step 3, as before.

**CONTRIBUTING's block, pasted into each case's clone** (`w1r11/logs/blockrun.txt`): all 32 runs (16 clones, with gitleaks 8.30.1 and 8.19.1) give the same exit code and output as in round 12. The block still leaves its temporary folder behind, 19 to 29 MB a run (see the enhancement ideas).

**Mutation sets.** The method is round 12's, in a scratch clone of f59573c. The unmutated tree gives `78 passed` before and after each set, and `git status` is clean at the end.

| Mutant | Result at f59573c |
| --- | --- |
| Rounds 2 to 12's sets (`w1r11/logs/mutants*.txt`) | the same verdicts as at bb6d668, apart from 3 that no longer apply: round 9's W1, W2 and W9, which matched step 1's `--text -m`. Written again for the new text (`w1r11/scripts/mutants10c.py`), **all 3 are killed**. |
| Round 11's set, rewritten for f59573c's text (`w1r11/scripts/mutants14.py`, Y1 to Y27) | **24 of 25 weakenings killed**, as before. Y22, a second, stale block, survives, as judged in round 11. The 2 controls pass. |
| bb6d668's changes (`mutants14.py`, X1 to X23) | **17 killed.** The same 5 survive as at bb6d668, and each is equivalent in effect. The control passes. |
| f59573c's own changes (`mutants14.py`, Z1 to Z15) | **13 of 14 killed.** Z5, step 1 with `--diff-merges=first-parent`, survives. As far as I can show it is equivalent: each line a merge takes from a parent was added in that parent's history, which step 1 also scans, and a line new in the merge shows against the first parent. The control passes. The list is in the private note. |

### QA-37 retest (`w1r11/logs/precommit-staged.txt`)

- `.pre-commit-config.yaml` lines 5 to 7, `ci.yml` lines 1 to 3 and CONTRIBUTING line 66 are the same as at bb6d668.
- With round 12's three files staged in a clean clone of f59573c:
  - `pre-commit run` gives `Failed` for "fix end of files", "trim trailing whitespace" and "check for added large files", exit 1.
  - CI's lint passes on the same tree: ruff 0.17.8 exit 0, `shellcheck install.sh` exit 0.
  - `ci.yml` names none of the 6 hooks from pre-commit-hooks (0 lines).
- QA-37 stays **open: partly fixed**, as in round 12.

### Not run (round 13)
- **A real GitHub Actions run:** not run, as there is no runner here. Each step was replayed from `ci.yml`'s own text, under the shell options GitHub uses.
- **Other gitleaks releases for the block:** not run. The block and its cases ran with 8.30.1 and 8.19.1 only.
- **Other git releases:** not run. Only git 2.43.0 is installed here.
- **Round 11's sweep of 200 tag-only blobs:** not run again. f59573c changes only the object scan's options, not how the object step builds or reads its files. The 40 replays, K1 to K3 among them, give round 12's results.

### Result (round 13)

- **Open:**
  - QA-37 (Low, origin 2), partly fixed;
  - QA-38, QA-39 and QA-41 (Low, private, origin 2), unchanged since bb6d668;
  - Security's SEC-26 (Low, private), which QA confirms.
- **Closed:**
  - QA-36, fixed and verified at f59573c;
  - QA-28 and QA-33, as in round 11;
  - QA-26, as in round 10, and QA-17 to QA-20 and QA-23 to QA-25, as in round 7.
- **Verdict on f59573c: sign-off withheld.** QA-37, QA-38, QA-39, QA-41 and SEC-26 are open.

## Round 14: retest on ad0fa11, and QA-41 on 318da25 — 2026-12-31

**Builds:**
- **ad0fa11**, on f59573c: 3bb255e (SEC-26), bc8dac4 (QA-38, QA-39 and QA-41) and ad0fa11 (QA-37). `git diff --stat f59573c ad0fa11`: 4 files, +265 −44.
- **318da25**, on ad0fa11, for QA-41 only, as the coordinator asked: `git diff --stat ad0fa11 318da25`: 3 files, +30 −19 (`.pre-commit-config.yaml`, CONTRIBUTING.md and `tests/test_repo_hygiene.py`).
- I tested both against intake.md and design.md, not against the change notes.
- Every check ran in clean clones. Logs are in `$QA_WORK/qa2/w1r12/logs/`, named `w1r12/…` below.

**Summary:**
- **QA-37: fixed and verified at ad0fa11** (see "QA-37 retest").
- **QA-38 and QA-39: fixed and verified at ad0fa11.** Every case of mine is caught. The details are in the private note.
- **QA-41: not verified at ad0fa11 or at 318da25.** Each closes part of it, and one case remains at 318da25. Security's retest at ad0fa11 found a case that 318da25 now closes; it is the same defect, so I count it once, under QA-41. The details and a suggested fix are in the private note.
- **SEC-26 (Security's):** every route I reported in round 13 now makes the hook and the block fail, with the guard's message. Security has verified the fix.
- **No new QA findings.**
- **Full suite:** **1450 passed, 3 skipped** at ad0fa11 and **1460 passed, 3 skipped** at 318da25, on 3.11.18 and on 3.13.18.
- **History:** all 29 commits up to 318da25 are signed with the same key. None of the cut wording is in any commit.
- **Sign-off withheld at ad0fa11 and at 318da25** while QA-41 is open.

| Check | Command | Result |
| --- | --- | --- |
| Full suite (`w1r12/logs/full-suite.txt`, `full-suite-318.txt`) | `python -m pytest -q` in a clean clone of each head, with the CI-locked 3.11 and 3.13 environments, then `tests/test_repo_hygiene.py` alone | <ul><li>ad0fa11: `1450 passed, 3 skipped` in 72.22 s (3.11.18) and 48.43 s (3.13.18). Hygiene alone: `89 passed, 3 skipped` on each.</li><li>318da25: `1460 passed, 3 skipped` in 67.91 s (3.11.18) and 44.19 s (3.13.18). Hygiene alone: `99 passed, 3 skipped` on each.</li><li>`bethmm` comes from the clone, and `git status` shows 0 changes before and after.</li></ul> |
| The 3 skipped tests (`w1r12/logs/hygiene-with-gitleaks.txt`, `hygiene318-with-gitleaks.txt`) | the hygiene tests with gitleaks on `PATH` | The 3 skips are the tests that run the real gitleaks ("needs git, gitleaks and sh/bash"). With gitleaks 8.30.1 or 8.20.0 on `PATH`, they pass: `92 passed` at ad0fa11 and `102 passed` at 318da25. The other runs are in the private note. |
| History (`w1r12/logs/history.txt`, `history318.txt`) | `git log --format='%G? %GF'` with the project's allowed signers, and a search of `git log -p` for the 18 cut phrases | <ul><li>9727b69..ad0fa11: 28 commits; 9727b69..318da25: 29 commits. Every one gives `G`, with key `SHA256:32dP45eSMmVSt/G/CGvcxl/P+MO3Nwj9xeTh/GSA2wc`.</li><li>The search finds 0 hits for each phrase: 6,012 lines to ad0fa11, 6,146 lines to 318da25.</li><li>On every ref there are 0 marker lines, 0 attribute files and 0 type changes (ad0fa11).</li></ul> |
| CI's secret steps on the real history (`w1r12/logs/realhist.txt`) | the 3 steps after the install, as in round 13, in a fresh `--no-local` clone of ad0fa11 | <ul><li>Step 1: `115 commits scanned`, `~4117073 bytes`, `no leaks found`, 0.5 s. f527b53's, bb6d668's and ad0fa11's options each read the same 115 commits and 4,117,073 bytes.</li><li>Step 2: 1,085 objects written as 1,085 files, `1 commits scanned`, `~14444694 bytes`, `no leaks found`, 2.6 s.</li><li>Step 3: exit 0.</li></ul>`ci.yml` is the same at 318da25. |
| CONTRIBUTING's block, as written (`w1r12/logs/contrib-block.txt`) | cut from CONTRIBUTING.md at ad0fa11 and pasted into bash from the top folder of a clone, with gitleaks 8.30.1 on `PATH` | exit 0 in 3.2 s: `115 commits scanned`, `no leaks found`, then `1 commits scanned`, `no leaks found`. No false failure from the new guard. 318da25 doesn't change the block. |
| actionlint (`w1r12/logs/checks318.txt`) | `actionlint` 1.7.12 | exit 0 at ad0fa11 and at 318da25 |
| Every pre-commit hook (`w1r12/logs/precommit-all.txt`, `checks318.txt`) | `pre-commit run --all-files` in a clean clone, with gitleaks 8.30.1 on `PATH` | Every hook passes, exit 0, at ad0fa11 and at 318da25. |
| Secret scan of the new commit (`w1r12/logs/checks318.txt`) | `gitleaks git --log-opts=ad0fa11..318da25` (8.30.1) | `1 commits scanned`, `no leaks found` |

**Probes of your own git settings** (`w1r12/logs/probes-a.txt`, `probes-a-summary.txt`, `probes-b.txt`): round 13's 57 rows, plus a git that refuses an option the block uses. Each row puts a staged token, or one in the history, behind one setting, and runs ad0fa11's block (each of its scans), CI's steps 1 and 2, the hook with gitleaks 8.30.1, and the real pre-commit. f59573c's block is run as a control.
- **No cell exits 0 at ad0fa11**, except the 4 rows with attributes in `.git/info/attributes`, where the hook and pre-commit pass. CONTRIBUTING states that limit, and the block finds those tokens.
- **QA-38's and QA-39's rows are now found** everywhere. At f59573c, the hook and pre-commit missed QA-38's, and the block's object scan and step 2 missed QA-39's.
- **SEC-26's rows:** each now exits 1 in every cell. The guard fails the block and steps 1 and 2 under all 7 trace settings and the git that refuses an option, and the hook and pre-commit under 6 of the trace settings. Under the 7th, `GIT_TRACE_SETUP`, the hook reads on and finds the token. The stand-in git was run for the block and CI's steps only. In round 13's run at f59573c, the 7 trace rows gave exit 0 in 9 to 13 of their cells, the hook's and pre-commit's among them for all but `GIT_TRACE_SETUP`.
- **Settings given another way** (`probes-b.txt`): through `GIT_CONFIG_PARAMETERS`, a filter set in the global config, and a global Git LFS install. Each cell is 1, except f59573c's object scan in the 3 template rows (the control).

**Real commits through pre-commit** (`w1r12/scripts/commit15.sh`, `w1r12/logs/commit15.txt`; 46 cases at ad0fa11): a fresh repository with only the hook, installed with `pre-commit install`, a staged change, and a real `git commit`.
- A staged token is refused with `leaks found: 1`, and a clean change commits.
- **QA-38:** a staged token is refused under `core.bigFileThreshold=1` in the global or repository config. So is a 207 KB CSV with a token on one line, with no setting, and under `core.bigFileThreshold=100k` in the global or repository config or given with `git -c`.
- **SEC-26:** a staged token is refused under each of the 10 trace settings that make git write to stderr (7 variables, and 3 trace2 targets in the global config), also when `sh` is bash, with "git printed an error (above), so gitleaks read nothing though it passed". Trace settings that write elsewhere (a file, `GIT_TRACE_SETUP`, `GIT_TRACE_PACKET`) give `leaks found: 1`.
  - A clean change under `GIT_TRACE=1` or `trace2.normalTarget` is refused too, with the same message. That is by design, and the message says what to fix.
- `-c color.diff=always`, and `sh` being bash, give `leaks found: 1`.
- QA-41's cases, at ad0fa11 and in 20 more cases at 318da25 (`commit318.txt`), are in the private note.

**CI's steps, replayed with round 12's 40 cases** (`w1r12/logs/replay-compare.txt`): each case gives round 13's exit codes, leak counts and hygiene verdicts. 28 are found by step 1 or step 2, and 7 fail step 3, as before.

**CONTRIBUTING's block, pasted into each case's clone** (`w1r12/logs/blockrun.txt`): all 32 runs (16 clones, with gitleaks 8.30.1 and 8.19.1) give the same exit code and output as in round 13, apart from times and the size left behind. 28 exit 1 and 4 exit 0: the real history and the big-file control, with each gitleaks.

**Mutation sets.** The method is round 13's, in scratch clones. The unmutated tree gives the clean count before and after each set, and `git status` is clean at the end.

| Mutant | Result |
| --- | --- |
| Rounds 2 to 13's sets at ad0fa11 (`w1r12/logs/mutants*.txt`) | the same verdicts as at f59573c, apart from 22 that no longer match ad0fa11's text. |
| Those 22, re-aimed at ad0fa11's text, and 36 new ones of ad0fa11's changes (`w1r12/scripts/mutants15.py`, `w1r12/logs/mutants15.txt`) | **49 of 58 killed.** Of the 9 that survive, 5 are equivalent in effect and 1 is the control. 1 is a value that the test pins as text (see "Test notes"). 2 drop sentences from CONTRIBUTING that no test reads. The list is in the private note. |
| 318da25's release check (`w1r12/scripts/mutants318.py`, `w1r12/logs/mutants318.txt`) | **11 of 17 killed.** Of the 6 that survive, 2 are equivalent in effect and 1 is the control. 2 drop sentences from CONTRIBUTING, and 1 removes a check that passes with today's tree. With a `.gitattributes` added, that check fails (`gitattributes-check.txt`). The list is in the private note. |

### QA-37 retest (`w1r12/logs/precommit-staged.txt`, `precommit-all.txt`)

- **The comments are now true.** `ci.yml` lines 1 to 4, `.pre-commit-config.yaml` lines 5 to 8, and CONTRIBUTING's "Run the checks" (lines 67 to 70) say which checks each runs. I checked each claim against what each one runs.
- **The case still differs, as they now say it does.** With round 12's three files staged in a clean clone of ad0fa11:
  - `pre-commit run` gives `Failed` for "fix end of files", "trim trailing whitespace" and "check for added large files", exit 1.
  - CI's lint passes on the same tree: ruff exit 0, `shellcheck install.sh` exit 0.
- `test_qa37_the_docs_say_which_commit_checks_ci_runs` pins the three texts. My mutants of each are killed.
- QA-37 is **closed: fixed and verified at ad0fa11**.
- **Note, no ID:** pre-commit's ruff also reads the 3 `.py` files under `.shop/work/WI-001-shop-bootstrap/evidence/`, which CI's `ruff check bethmm tests tools` doesn't. They pass, so the results agree today.

### Test notes (not findings)
- **CI never runs the 3 real-gitleaks tests.** CI's test job doesn't install gitleaks, so they are skipped there, as here. They pass with gitleaks 8.30.1 or 8.20.0 on `PATH`. Installing the release in the test job, as the secrets job does, would run them.
- **The hook's big-file threshold is pinned as text, not tested by size.** With the hook's 512m and the test's pinned copy both changed to 100k, every test passes, though the hook would then skip a staged file over 100 KB. A test that stages a file over 1 MB under a low threshold would catch it.
- **Two CONTRIBUTING sentences have no test:** the big-file threshold in what the hook overrides, and the paragraph on older git and `safe.directory`. Both are true today.

### Not run (round 14)
- **A real GitHub Actions run:** not run, as there is no runner here. Each step was replayed from `ci.yml`'s own text, under the shell options GitHub uses.
- **Other git releases:** not run. Only git 2.43.0 is installed here. Older git was played by a stand-in that refuses an option the block uses.
- **Other gitleaks releases for the block:** not run. The block and its cases ran with 8.30.1 and 8.19.1 only.
- **Round 11's sweep of 200 tag-only blobs:** not run again. ad0fa11 changes how the object step's repository is made, but not how it builds or reads its files. The 40 replays, K1 to K3 among them, give round 13's results.

### Result (round 14)

- **Open:**
  - QA-41 (Low, private, origin 2): partly fixed at ad0fa11 and 318da25, with one case left.
- **Closed:**
  - QA-37, fixed and verified at ad0fa11;
  - QA-38 and QA-39, fixed and verified at ad0fa11;
  - QA-36, as in round 13; QA-28 and QA-33, as in round 11;
  - QA-26, as in round 10, and QA-17 to QA-20 and QA-23 to QA-25, as in round 7.
- **Security's SEC-26:** all my routes are now caught, and Security has verified it.
- **Verdict on ad0fa11: sign-off withheld.** QA-41 is open.
- **Verdict on 318da25: sign-off withheld.** QA-41 is open.

---

## Round 15: retest of QA-41 on 282c8f9 — 2026-12-31

**Build:** **282c8f9**, on 318da25, for QA-41. `git diff --stat 318da25 282c8f9`: 5 files, +166 −53.
- The hook's entry is now `sh tools/gitleaks-staged.sh`, a new 60-line script. It first checks that gitleaks finds a test secret staged for it, then runs the scan as before.
- CI's shellcheck step and CONTRIBUTING.md now cover the script. In `tests/test_repo_hygiene.py`, 3 tests for the new check replace the release check's test.
- I tested it against intake.md and design.md, not against the change notes.
- Every check ran in clean clones or fresh repositories. Logs are in `$QA_WORK/qa2/w1r13/logs/`, named `w1r13/…` below.

**Summary:**
- **QA-41: not verified at 282c8f9.**
  - 282c8f9 closes every case I reported before, round 14's last one among them.
  - But I found a new route to the same defect, with a real tool and real gitleaks releases. On it, a staged token is committed and the hook shows `Passed`.
  - The details, and a fix tried in a scratch copy, are in the private note.
- **2 new findings, both Low, origin 2:**
  - **QA-43:** [Security] Title withheld until fixed.
    - 282c8f9 didn't add it: earlier builds have it too, and my earlier rounds didn't test for it.
    - The details are in the private note.
  - **QA-44** (public, below):
    - In three setups, the hook refuses every commit, clean ones too:
      - a global attributes file in git's default place that covers `.txt` files;
      - a global ignore file there that covers them;
      - a relative `TMPDIR`.
    - In two of the three, the message blames gitleaks, though it is 8.30.1.
    - 282c8f9's check added it. Security's round-3 note passes the same three cases to QA without counting them, so they are counted once, here.
- **Full suite:** **1455 passed, 3 skipped** on 3.11.18 and on 3.13.18.
- **History:** all 30 commits up to 282c8f9 are signed with the same key. None of the cut wording is in any commit.
- **The big-file threshold:** I don't count it as a finding. It stays a test note (see "Test notes").
- **Sign-off withheld at 282c8f9** while QA-41, QA-43 and QA-44 are open.

| Check | Command | Result |
| --- | --- | --- |
| Full suite (`w1r13/logs/full-suite.txt`) | `python -m pytest -q` in a clean clone of 282c8f9, with the CI-locked 3.11 and 3.13 environments, then `tests/test_repo_hygiene.py` alone | <ul><li>`1455 passed, 3 skipped` in 43.28 s (3.11.18) and 48.63 s (3.13.18).</li><li>Hygiene alone: `94 passed, 3 skipped` on each.</li><li>`bethmm` comes from the clone, and `git status` shows 0 changes before and after.</li><li>318da25's 17 cases of the release check are gone. The new check's test has 10 cases, and 2 tests are new: 1460 − 17 + 12 = 1455.</li></ul> |
| The 3 skipped tests (`w1r13/logs/checks282.txt`) | the hygiene tests with each gitleaks on `PATH` | <ul><li>`97 passed` with 8.30.1, with 8.20.0, and with a `go install` build of 8.30.1. At 318da25, that `go install` build failed 2 of them.</li><li>With an 8.19 build, the same 2 fail: the hook now refuses that gitleaks, so the test's token isn't reported. That is the hook working. The tests need a gitleaks that works.</li></ul> |
| History (`w1r13/logs/history.txt`) | `git log --format='%G? %GF'` with the project's allowed signers, and a search of `git log -p` for the 18 cut phrases | <ul><li>9727b69..282c8f9: 30 commits. Every one gives `G`, with key `SHA256:32dP45eSMmVSt/G/CGvcxl/P+MO3Nwj9xeTh/GSA2wc`.</li><li>The search finds 0 hits for each phrase, in 6,521 lines.</li></ul> |
| shellcheck and actionlint (`w1r13/logs/checks282.txt`) | CI's `shellcheck install.sh tools/gitleaks-staged.sh`, and `actionlint` 1.7.12 | exit 0, and exit 0 |
| Every pre-commit hook (`w1r13/logs/checks282.txt`) | `pre-commit run --all-files` in a clean clone, with gitleaks 8.30.1 on `PATH` | Every hook passes, exit 0, with 0 changes after. |
| Secret scan of the new commit (`w1r13/logs/checks282.txt`) | `gitleaks git --log-opts=318da25..282c8f9` (8.30.1) | `1 commits scanned`, `no leaks found` |
| The block (`w1r13/logs/block-282.txt`) | CONTRIBUTING's block at 282c8f9, compared with round 14's copy cut from ad0fa11 | The same 18 lines, whole. 282c8f9 changes CONTRIBUTING's intro, its shell-lint line and the paragraph on attributes. |

**Real commits through pre-commit** (`w1r13/scripts/commit16.sh`, `cases16.txt`; `w1r13/logs/commit16.txt`, `commit16-tmpdir-spaces.txt`):
- **The method:**
  - Each case is a fresh repository with only 282c8f9's hook and script, installed with `pre-commit install`.
  - Each stages a change and runs a real `git commit`. It records:
    - the exit code and the commits made;
    - the staged files before and after;
    - what's left in `TMPDIR`.
  - 49 cases, then 2 more with a `TMPDIR` whose name has spaces.
  - 2 of the 49 are void. In one, git itself fails before the hook. In the other, my harness split the `TMPDIR` at its spaces. The 2 later cases replace it.
- **A staged token is refused** with `leaks found: 1` with gitleaks 8.30.1, with 8.20.0 and with a `go install` build of 8.30.1. A clean change commits with each. At 318da25, that `go install` build refused a clean change.
- **gitleaks before 8.20.0:**
  - Every build I have is refused before it scans, and so is a clean change. The builds are listed in the private note.
  - With no gitleaks on `PATH`, the hook says so.
- **SEC-26:**
  - Each of the 10 trace settings that make git write to stderr refuses a staged token, with the guard's message.
  - So does a clean change under `GIT_TRACE=1`, by design.
  - Trace settings that write elsewhere give `leaks found: 1`: a file, `GIT_TRACE_SETUP` and `GIT_TRACE_PACKET`.
- **QA-36's, QA-38's and QA-39's settings** each give `leaks found: 1`:
  - `-c color.diff=always`, and a global `color.ui=always`;
  - `core.bigFileThreshold=1` in the global or the repository config;
  - the 207 KB CSV, with no setting, and under `core.bigFileThreshold=100k` given each of three ways;
  - a global `init.templateDir`, and `GIT_TEMPLATE_DIR`.
- **Other cases:**
  - A token gives `leaks found: 1` under each of these: `sh` being bash, a global `init.defaultBranch=main`, a global `safe.directory=*`, and a `TMPDIR` with spaces.
  - With `sh` as bash, and with the spaced `TMPDIR`, a clean change commits.
- **Every refused case** makes no commit, and the hook leaves nothing in `TMPDIR`.
- **1 case is QA-43's**, in the private note.

**`git commit -a`, `git commit <path>`, and a commit from a subfolder** (`w1r13/scripts/commit16ap.sh`; `w1r13/logs/commit16-a-path.txt`, `commit16-a-path-entries.txt`): a token written into a tracked file, committed each of the three ways, with 8.30.1 and with an 8.19 build.
- With 8.30.1, each is refused with `leaks found: 1`. With the 8.19 build, each is refused before it scans.
- The token stays in the file, no commit is made, and nothing is left in `TMPDIR`.
- The staged entries (`git ls-files -s`) are the same before and after. In the subfolder case the index file's bytes change, as git refreshes its file data, but the entries don't.

### QA-43: [Security] Title withheld until fixed
- **Severity:** Low
- **Route to:** Security (private), then the Developer
- **Stage of origin:** 2 Build
- **Build:** 282c8f9, and the builds before it. The details are in the private note.
- **Details:** `.shop/private/qa-to-security-WI-001.md`, under "Round 15 (282c8f9)". This includes the steps, the evidence, and a fix tried in a scratch copy.
- **Linked AC:** in the private note
- **Status:** Open

### QA-44: [Hook] The commit hook's new check refuses every commit under a global git attributes or ignore file in git's default place that covers `.txt` files, or a relative `TMPDIR`, and twice blames gitleaks
- **Severity:** Low.
  - It needs one of three setups:
    - a global attributes file in git's default place (`~/.config/git/attributes`, with no `core.attributesFile` setting) that marks `.txt` files as binary or not to diff;
    - a global ignore file there (`~/.config/git/ignore`, with no `core.excludesFile` setting) that ignores them;
    - a relative `TMPDIR`, such as `.`.
  - All three are rare.
  - Nothing gets through: the commit is refused. But every commit is refused, clean ones too.
  - With the attributes file or the relative `TMPDIR`, the message sends the contributor to install a gitleaks they already have.
  - `git commit --no-verify` gets past it, but that skips the scan as well.
- **Route to:** Developer
- **Stage of origin:** 2 Build. The check came with 282c8f9.
- **Build:** 282c8f9
- **Steps to reproduce:**
  1. Make a fresh repository holding only 282c8f9's `.pre-commit-config.yaml` and `tools/gitleaks-staged.sh`. Install the hook with `pre-commit install`, and put gitleaks 8.30.1 on `PATH`.
  2. Write `* -diff` to `~/.config/git/attributes`. Set no `core.attributesFile`.
  3. Stage a clean change (`VALUE = 1` in `settings.py`), and run `git commit -m x`.
  4. Second shape: in place of step 2, write `*.txt` to `~/.config/git/ignore`.
  5. Third shape: with neither file, run step 3 as `TMPDIR=. git commit -m x`.
- **Expected:**
  - The clean change commits, as it does without those files.
  - The script's comment says the check runs without your git settings.
  - The real scan already sets `core.attributesFile` to `/dev/null`.
- **Actual** (`w1r13/logs/xdg-attributes.txt`, `xdg-ignore.txt`, `reltmp.txt`):
  - **Step 3:** exit 1, and no commit. The hook says: "This gitleaks missed a test secret staged for it, so it would miss yours. Until 8.20.0, gitleaks scans the history here, not your staged changes ("gitleaks version" printed "8.30.1"). Install gitleaks 8.20.0 or newer, as CONTRIBUTING.md shows". A staged token is refused the same way, without being scanned.
  - **Step 4:** exit 1, and no commit. git says "The following paths are ignored by one of your .gitignore files: check.txt", then the hook says "Couldn't set up the check of gitleaks in … (above)".
  - **Step 5:** exit 1, and no commit. The hook says "tools/gitleaks-staged.sh: 32: cannot create ./tmp.…/output: Directory nonexistent", then "This gitleaks failed a test scan of a staged secret (exit 2, above)", and the same advice to install 8.20.0 or newer. A token is refused the same way. Nothing is left in the repository.
  - **Why, for steps 3 and 4:** `GIT_CONFIG_GLOBAL=/dev/null` keeps `~/.gitconfig` out. But git still reads its default attributes and ignore files, under `$XDG_CONFIG_HOME/git/` or `~/.config/git/`, when `core.attributesFile` and `core.excludesFile` aren't set. The check's file is `check.txt`, so either file reaches it.
  - **Why, for step 5:** `mktemp -d` then gives a relative path, and line 32 writes the check's output to a folder under it that it can't reach.
- **Suggested fix:**
  - Give the check's git commands and gitleaks `core.attributesFile=/dev/null` and `core.excludesFile=/dev/null`, as the real scan does for the first. For example, set them in `GIT_CONFIG_COUNT` in the script's `plain()`.
  - Make the check's folder absolute after `mktemp -d`.
  - I tried the first change alone in a scratch copy of the script (`w1r13/logs/xdg-fixtrial.txt`):
    - In both file shapes, a clean change commits, and a token is refused with `leaks found: 1`.
    - With no such file, a token is refused and a clean change commits.
    - 8.19 builds are still refused.
    - shellcheck passes. The hygiene tests give `94 passed, 3 skipped` with no gitleaks on `PATH`, and `97 passed` with 8.30.1.
  - I then tried both changes together (`w1r13/logs/xdg-fixtrial2.txt`):
    - All three shapes commit a clean change.
    - With `TMPDIR=.`, a token is refused with `leaks found: 1`, and nothing is left in the repository.
  - Add the two files, in git's default place, and a relative `TMPDIR` to `test_qa41_the_hook_s_check_leaves_your_repository_and_settings_out`.
- **Linked AC:** AC-6. `pre-commit run --all-files` fails too, with the same messages, in each of the three setups, and passes in the same repository without them (`w1r13/logs/qa44-all-files.txt`).
- **Status:** Open

**Mutants of the new script** (`w1r13/scripts/mutants282.py`, `w1r13/logs/mutants282.txt`): 21 mutants of `tools/gitleaks-staged.sh` and the CONTRIBUTING sentence. Each is run against the hygiene tests with no gitleaks on `PATH`, as in CI's test job. The unmutated tree gives `94 passed, 3 skipped` before and after, and `git status` is clean at the end.
- **13 killed:**
  - the check skipped, or refused only when it finds nothing;
  - the marker left in the file, or not staged;
  - the check run with your environment, or with your global config;
  - the check's folder left behind;
  - the refusal exiting 0;
  - the check scanning your repository;
  - the check's config dropped;
  - the PATH test removed;
  - the version left out of the message;
  - the check's output not shown on a failure.
- **8 survive:**
  - **3 equivalent in effect:**
    - the check's stderr not kept: it still reaches the terminal;
    - a set-up failure going on to scan: the scan is then refused all the same;
    - a looser rule for the marker: it matches nothing more here.
  - **3 not reached by any test:**
    - the system config read by the check (no test has one);
    - the check's repository made with the template folder (no test gives one);
    - `HOME` not passed to the check.
  - **1 CONTRIBUTING sentence** that no test reads.
  - **1 control.**

### Test notes (round 15, not findings)
- **The big-file threshold is still pinned as text only** (`w1r13/logs/threshold-282.txt`).
  - With the script's `512m` changed to `100k`, 1 test fails.
  - With the script's and the test's copy both changed, every test passes, though the hook would then skip a staged file over 100 KB.
  - **I don't count it as a finding.** Changing the value takes a matching change to the test, which a reviewer sees, and `512m` is right today.
  - A test that stages a file over 1 MB, under a low threshold, would close the gap.
- **CI never runs the 3 real-gitleaks tests,** as in round 14.
- **The new check's 3 unreached mutants:** a test giving the check a system config, a template folder and its own `HOME` would reach them. QA-44's file shapes are cases of the third.
- **Two more cases from Security's round-3 note, not counted:**
  - **A gitleaks that hangs hangs the commit.** The scan could always do that, and pre-commit gives no hook a timeout. Not run by me.
  - **A `TMPDIR` that doesn't exist** (`w1r13/logs/badtmp.txt`): the commit is refused with mktemp's own message, which names the folder and the error. That is clear enough.

### Not run (round 15)
- **A real GitHub Actions run:** not run, as there is no runner here. `ci.yml` changes only its shellcheck line, which I ran.
- **Other git releases:** not run. Only git 2.43.0 is installed here.
- **CI's secret steps, the probes of round 14 and the block's case runs:** not run again. 282c8f9 doesn't change `ci.yml`'s secret steps or CONTRIBUTING's block, and the hook's scan line is the same as 318da25's.

### Result (round 15)

- **Open:**
  - QA-41 (Low, private, origin 2): not verified at 282c8f9, as one new route remains;
  - QA-43 (Low, private, origin 2), found at 282c8f9 and present before it;
  - QA-44 (Low, origin 2), found at 282c8f9. Security's round-3 note passes the same cases to QA without counting them.
- **Closed:**
  - QA-37, QA-38 and QA-39, as in round 14;
  - QA-36, as in round 13, and QA-28 and QA-33, as in round 11;
  - QA-26, as in round 10, and QA-17 to QA-20 and QA-23 to QA-25, as in round 7.
- **Verdict on 282c8f9: sign-off withheld.** QA-41, QA-43 and QA-44 are open.

---

## Round 16: retest of QA-41, QA-43 and QA-44 on ca0b9ea — 2027-01-01

**Build:** **ca0b9ea**, on 555d2e7 (records only) and 282c8f9. ca0b9ea changes 5 files, +233 −54.
- The commit hook is now a `language: golang` hook. pre-commit builds gitleaks 8.30.1 from its Go module the first time it runs, and puts the build first on the hook's PATH. This is the owner's decision on QA-41 (design.md, "Pre-commit", revised 2027-01-01).
- `tools/gitleaks-staged.sh` resolves gitleaks once and runs the check and the scan with that file. It also stops at a `.gitleaksignore`, gives the scan gitleaks' own rules, and keeps git's default files and a relative `TMPDIR` out of the check.
- CONTRIBUTING.md now lists Go, and its block unsets two variables. `tests/test_repo_hygiene.py` has 7 new stand-in test cases and 5 new real-gitleaks cases. Existing tests changed for the pin, `language: golang`, the scan's pinned text and the stand-in gitleaks.
- I tested it against intake.md and design.md, not against the commit message.
- Every check ran in clean clones, or in fresh repositories with fresh homes and caches. The main checkout was not moved. Logs are in `$QA_WORK/qa2/w1r14/logs/`, named `w1r14/…` below.

**Summary:**
- **QA-41: fixed and verified at ca0b9ea. Closed.**
  - Every route filed under QA-41, in my notes and Security's, tried with real builds, now ends with the hook's own build scanning. A staged token is refused with `leaks found: 1`, and a clean change commits.
  - A logging wrapper around each of the contributor's gitleaks builds shows that the hook never ran one of them.
  - The details are in the private note. Security verified it too at ca0b9ea, so its ledger category can now be restored, as `.shop/private/ledger-categories.md` says.
- **QA-43: fixed and verified, for the hook and for CONTRIBUTING's block. Closed.** The details are in the private note. Security verified it too, and its category can be restored the same way.
- **QA-44: fixed and verified. Closed.**
- **3 new findings, all Low:**
  - **QA-45** (origin 1): [Security] Title withheld until fixed. It is the same defect as Security's SEC-29, which Security found in parallel at ca0b9ea. The details are in the private note.
  - **QA-46** (origin 2): AC-10 says nothing under `tools/` changed, but `tools/gitleaks-staged.sh` has been new since 282c8f9. My round 15 missed it.
  - **QA-47** (origin 1): with `GOPROXY=direct`, the hook's gitleaks can't be built, and every commit is refused with Go's "SECURITY ERROR".
- **1 lead passed privately to Security.** Neither QA nor Security counts it.
- **Full suite:** `1462 passed, 8 skipped` on 3.11.18 and on 3.13.18 with no gitleaks on PATH, as in CI's test job. `1470 passed` with gitleaks on PATH, in a clone set up as CONTRIBUTING.md says.
- **Sign-off withheld at ca0b9ea** while QA-45, QA-46 and QA-47 are open.

| Check | Command | Result |
| --- | --- | --- |
| Full suite (`w1r14/logs/full-suite.txt`) | `python -m pytest -q` in a clean clone of ca0b9ea, with the CI-locked 3.11 and 3.13 environments, then `tests/test_repo_hygiene.py` alone, without and with gitleaks 8.30.1 on PATH | <ul><li>`1462 passed, 8 skipped` in 71.90 s (3.11.18) and 73.09 s (3.13.18).</li><li>Hygiene alone: `101 passed, 8 skipped` without gitleaks and `109 passed` with it, on each.</li><li>The 8 skipped tests are the real-gitleaks tests (3 are older, 5 are new).</li><li>`bethmm` comes from the clone, and `git status` shows 0 changes before and after.</li><li>Round 15 had 1458 tests. 7 stand-in tests and 5 real-gitleaks tests are new: 1458 + 12 = 1470.</li></ul> |
| CONTRIBUTING.md as written (`w1r14/logs/setup-as-written.txt`) | "Set up" and "Run the checks", in a fresh clone with a fresh home, gitleaks 8.30.1 in `~/.local/bin` and Go on PATH. The `apt`/`dnf` lines weren't run. | <ul><li>venv, `pip install -e '.[gui,dev,gui-dev]' ruff==0.17.8 pre-commit`, `pre-commit install`, ruff, shellcheck: each exits 0.</li><li>pytest: `1470 passed`.</li><li>`pre-commit run --all-files`: every hook `Passed`, exit 0, 0 changes. The gitleaks build ran here.</li><li>A real commit of a staged token is refused with `leaks found: 1`. A clean change commits.</li></ul> |
| AC-6 (`w1r14/logs/pre-commit-all-files.txt`) | `pre-commit run --all-files` in a clean clone, with a fresh `PRE_COMMIT_HOME` | exit 0 in 39 s. All 9 hooks `Passed`, and 0 changes after. |
| ruff, shellcheck, actionlint (`w1r14/logs/lint.txt`) | ruff 0.17.8 `check bethmm tests tools`; CI's `shellcheck install.sh tools/gitleaks-staged.sh`; actionlint 1.7.12 | exit 0, exit 0, exit 0 |
| History (`w1r14/logs/history.txt`) | `git log --format='%G? %GF'` with the project's allowed signers; gitleaks 8.30.1 over `282c8f9..ca0b9ea` | <ul><li>9727b69..ca0b9ea: 32 commits, each `G` with key `SHA256:32dP45eSMmVSt/G/CGvcxl/P+MO3Nwj9xeTh/GSA2wc`.</li><li>`2 commits scanned`, `no leaks found`.</li><li>CI, `requirements/`, `pyproject.toml`, `install.sh` and `bethmm/` are unchanged since 282c8f9.</li></ul> |
| CONTRIBUTING's block on the real history (`w1r14/logs/block-runs.txt`) | the block as it is at ca0b9ea, in a full clone, with gitleaks 8.30.1 | exit 0: `121 commits scanned`, then the object scan's `1 commits scanned`, `no leaks found` each |

**The first build, through a real `git commit`** (`w1r14/scripts/firstbuild.sh`, `install17.sh`; `w1r14/logs/firstbuild-sysgo.txt`, `install-distro-go.txt`, `install-nogo.txt`, `install-goenv-1.txt`, `install-goenv-2.txt`):
- **Method:** each case has a fresh home, a fresh `PRE_COMMIT_HOME` and a fresh repository. Each repository holds ca0b9ea's gitleaks hook, copied verbatim from its `.pre-commit-config.yaml`, and its script, installed with `pre-commit install`. The first commit stages a token, which builds the hook's gitleaks. The second commits a clean change.
- **System Go 1.27.5:**
  - The token is refused in 24.3 s, and the clean change commits in 0.3 s.
  - This leaves 26 MB in pre-commit's cache and 182 MB in Go's build cache.
  - `go version -m` on the build gives `github.com/zricethezav/gitleaks/v8 v8.30.1 h1:PmEvCfVI7ti9dV3s5aMZUY7sS2GxRvG3yzih7E+cS3w=`, the hash sum.golang.org holds for v8.30.1.
- **Ubuntu 24.04's Go 1.22.2:** 47.2 s. Go fetches the toolchain gitleaks needs. The token is refused and the clean change commits. 24 MB and 191 MB.
- **Fedora 45's Go 1.27.5:** 40.0 s, with the same results. 27 MB and 197 MB.
- **Times:** design.md and CONTRIBUTING.md say 23 s, 30 s and "about half a minute". My times are longer, and network speed explains them. The sizes match the docs. This is not a finding.
- **Each of these refuses the commit, and no commit is made:**
  - **No Go, offline:** pre-commit can't download Go. It stops with `An unexpected error has occurred: URLError: …`, as design.md's screen text says.
  - **Go 1.22.2 with `GOTOOLCHAIN=local`**, or `GOTOOLCHAIN=go1.24.0`: pre-commit's `CalledProcessError`, with Go's `requires go >= …`.
  - **`GOPROXY=off`:** the same, with `module lookup disabled by GOPROXY=off`.
  - **`GOPROXY=direct`:** the same, with Go's `verifying module: checksum mismatch` and "SECURITY ERROR". This is QA-47, below.
- **These build the same module and give the same results:** `GOFLAGS=-mod=mod`, and a `GOFLAGS` `-ldflags` that changes only the version label. A direct `go install` under `GOWORK` also builds the real module (`w1r14/logs/gowork-probe.txt`).

**Retest of QA-41, QA-43 and QA-44 through real commits** (`w1r14/scripts/commit17.sh`; `w1r14/logs/qa41-path.txt`, `qa44-retest.txt`, `qa44-retest-tmpdir.txt`, `tripwire-control.txt`, and the private note's logs):
- **Method:**
  - Each case is a fresh repository with ca0b9ea's hook and script, installed with `pre-commit install`, sharing the `PRE_COMMIT_HOME` of the first build. Each stages a token or a clean change and runs a real `git commit`.
  - The harness records the exit code, the commits made, the staged files before and after, and what's left in `TMPDIR`.
  - Every one of the contributor's gitleaks builds is behind a wrapper that logs each call.
  - Control: with 282c8f9's hook and script, the wrapper logs the calls, and 8.19.1 is refused with "missed a test secret".
- **QA-41, gitleaks before 8.20.0 and every other build I have on PATH:** 14 builds, plus none at all. A token gives `leaks found: 1`, a clean change commits, and the wrapper logs 0 calls (30 commits). Before, every build before 8.20.0 was refused, and so was a clean change. 282c8f9's route and its nearby cases are in the private note. All of them give the same results (10 commits, 0 calls).
- **QA-43:** the route's 4 shapes, and 7 nearby ones, are in the private note. At ca0b9ea each token is refused, as `leaks found: 1` or by the new stop. Each clean change commits, except where the stop is meant to refuse it. With 282c8f9's hook, the same 4 shapes commit the token with `Passed`.
- **QA-44's three setups, and 9 nearby ones:** a clean change commits, and a token gives `leaks found: 1` (24 commits). With 282c8f9's hook, a clean change is still refused in all three.
  - `* -diff`, `*.txt -diff` and `*.txt binary` in `~/.config/git/attributes`;
  - `*.txt diff=hide` with a `textconv` in the global config, which was live (`w1r14/logs/q44-textconv-live.txt`);
  - `*.txt` and `*` in `~/.config/git/ignore`;
  - both files under a set `XDG_CONFIG_HOME`;
  - `TMPDIR=.`, `TMPDIR=rel/t`, a relative `TMPDIR` with a space, an absolute one with spaces, and `TMPDIR=-`.
  - Nothing is left in the relative `TMPDIR` or in the top folder.
- **SEC-26, QA-36, QA-38 and QA-39 still hold** (`w1r14/logs/regression-commits.txt`, `regression-commits-redo.txt`):
  - The guard refuses a token under each of the 7 trace settings that wrote to stderr here, and a clean change under `GIT_TRACE=1`. It also refuses a repository another user owns, with `safe.directory` given only in `GIT_CONFIG_COUNT`.
  - These give `leaks found: 1`:
    - the other 5 trace settings, where the guard doesn't trip and the scan finds the token, and a trace file;
    - the owned repository with a global `safe.directory`;
    - `-c color.diff=always` and a global `color.ui=always`;
    - `diff.noprefix`, `diff.mnemonicPrefix`, `diff.relative`, `diff.external` and `GIT_EXTERNAL_DIFF`;
    - `GIT_DIFF_OPTS`;
    - `core.bigFileThreshold=1` in the global config, the repository config, `-c` and `GIT_CONFIG_COUNT`;
    - the 207 KB CSV, with no setting and under `-c core.bigFileThreshold=100k`;
    - a global `init.templateDir` and `GIT_TEMPLATE_DIR`;
    - `sh` being bash, `init.defaultBranch=main` and `safe.directory=*`.
- **`git commit -a`, `git commit <path>`, the same two from a subfolder, a staged commit from a subfolder, and `--amend`** (`w1r14/logs/commit-a-path.txt`), with 8.19.1 first on PATH: each is refused with `leaks found: 1`. The token stays in the file and never reaches `HEAD`.
- **Every refused case** makes no commit, and the hook leaves nothing in `TMPDIR`.

### QA-45: [Security] Title withheld until fixed
- **Severity:** Low
- **Category:** held as private until fixed
- **Route to:** Developer
- **Stage of origin:** 1 Design. Security records its SEC-29 as origin 2.
- **Build:** ca0b9ea
- **Same defect as SEC-29:** Security found it in parallel on the same day. I found it independently, and reproduced Security's proof through real commits.
- **Steps, evidence and a fix trial:** in the private note. The fix trial passes every hygiene test.
- **Linked AC:** AC-2 and AC-6
- **Status:** Open

### QA-46: [Records] AC-10 says nothing under `tools/` changed, but the branch adds `tools/gitleaks-staged.sh`, and the PR drafts say that diff is empty
- **Severity:** Low. The AC's intent holds, as no app code changes. But its text, the test plan and the PR drafts no longer match the branch, and Gate 3 checks that row.
- **Route to:** Developer, or the owner if AC-10 changes
- **Stage of origin:** 2 Build. 282c8f9 added the script without revising AC-10 or the PR drafts' row. **My round 15 didn't catch it,** though it tested that commit.
- **Build:** 282c8f9 and ca0b9ea
- **Steps to reproduce:** `git diff --name-status 9727b69 ca0b9ea -- bethmm install.sh tests tools`
- **Expected:**
  - intake.md's AC-10: "nothing under `bethmm/`, `tools/` or `install.sh` changed. The only change under `tests/` is the new `tests/test_repo_hygiene.py`".
  - pr.md and the revision-2 PR draft: "`git diff 9727b69 --stat -- bethmm tools install.sh` is empty".
- **Actual** (`w1r14/logs/history.txt`): `A tests/test_repo_hygiene.py` and `A tools/gitleaks-staged.sh`, with 84 lines in `tools/`. design.md's test plan words AC-10 as "touches no app code", which is looser than the AC.
- **Suggested fix:** reword AC-10 to allow the hook's script under `tools/` (for example: "nothing under `bethmm/` or `install.sh` changed, and under `tools/` only the new `tools/gitleaks-staged.sh`"), with a note on when and why. Then fix the PR drafts' AC-10 row to match. Moving the script out of `tools/` would also close it, but the config, CI's shellcheck line and the tests name that path.
- **Linked AC:** AC-10
- **Status:** Open

### QA-47: [Hook] With `GOPROXY=direct`, the hook's gitleaks can't be built: every commit is refused with Go's "SECURITY ERROR"
- **Severity:** Low.
  - It needs `GOPROXY=direct`, which some set-ups use. Fedora's Go used it by default until recently, and its `go.env` still says how to go back to it.
  - Nothing gets through. But no commit can be made at all, the message says the download may have been tampered with, and neither CONTRIBUTING nor the design's screen text covers it.
- **Route to:** Developer
- **Stage of origin:** 1 Design.
  - design.md's "Go's checksum database checks the module" holds.
  - But the design didn't allow for a direct fetch that no longer matches the database's record, which is what Go gets for v8.30.1 now.
- **Build:** ca0b9ea, with Go 1.27.5 and pre-commit 4.7.0
- **Steps to reproduce:**
  1. Use a fresh home and `PRE_COMMIT_HOME`, with Go on PATH, `GOPROXY=direct` exported, and Go's other settings at their defaults.
  2. Make a fresh repository with ca0b9ea's gitleaks hook and script, and run `pre-commit install`.
  3. Stage a clean change (`VALUE = 1` in `settings.py`) and run `git commit -m x`.
- **Expected:** one of these:
  - the first commit builds the hook's gitleaks, and the clean change commits;
  - or, if it can't be built here, a message saying why and what to do (design.md's screen text; CONTRIBUTING's set-up, AC-2).
- **Actual** (`w1r14/logs/install-goproxy-direct.txt`, `w1r14/inst/goproxy-direct/commit-token.txt`):
  - exit 1, no commit, for a clean change and for a token alike.
  - pre-commit prints "An unexpected error has occurred: CalledProcessError" around Go's output: `verifying module: checksum mismatch`, `downloaded: h1:2TwoNN…`, `sum.golang.org: h1:PmEvCf…`. Then "SECURITY ERROR … The bits may have been replaced on the origin server, or an attacker may have intercepted the download attempt."
  - Every later commit repeats it.
  - Through the default proxy, the same pin builds `h1:PmEvCf…` (see the first build above).
- **Suggested fix:**
  - In CONTRIBUTING's Go paragraph, say that the first build needs Go's module proxy, as Go's default. With `GOPROXY=direct`, build the hook once with `GOPROXY=https://proxy.golang.org pre-commit install-hooks`.
    - I tried that (`w1r14/logs/qa47-wayout.txt`). It builds `h1:PmEvCf…`. After it, under `GOPROXY=direct`, a clean change commits and a token gives `leaks found: 1`.
  - Add a screen-text row in design.md.
- **Linked AC:** AC-2 and AC-6
- **Status:** Open

**Mutants** (`w1r14/scripts/mutants16.py`, `w1r14/logs/mutants16.txt`): 32 mutants of the script, the hook's config and CONTRIBUTING.md. Each is run against the hygiene tests with no gitleaks on PATH, as in CI's test job, and with gitleaks 8.30.1. The control gives `101 passed, 8 skipped` and `109 passed`, and the clone is clean at the end.
- **22 killed:**
  - the `.gitleaksignore` stop removed;
  - the scan's `--config` or `--gitleaks-ignore-path` dropped;
  - the check keeping git's variables, your global config, or git's default attributes or ignore file;
  - the check run in its own folder, or without your variables (282c8f9's two ways);
  - the scan running bare `gitleaks`;
  - the check's folder left behind;
  - the old advice;
  - `GIT_CONFIG_PARAMETERS` kept;
  - the hook back to `language: system`;
  - the pin at 8.19.1, 8.30.0 or `@latest`, or a second dependency;
  - the block's `unset` line dropped or cut to one variable;
  - the rules file without the default rules, or allowing everything.
- **The last two are killed only with gitleaks on PATH.** CI's test job has none, so CI would pass a change that leaves the hook with no rules. See "Test notes".
- **10 survive:**
  - **2 equivalent in effect:** `-f` in place of `-e` in the stop; the check running bare `gitleaks`.
  - **4 not reached by any test:**
    - the check reading the system config;
    - its repository made with git's template folder;
    - the `mktemp` failure message;
    - the line that makes a relative `TMPDIR` absolute.
      - ca0b9ea's check no longer changes folder, so `TMPDIR=.` and `rel/t` work without it (4 real commits, `w1r14/logs/s12-equivalent.txt`).
      - But with a `TMPDIR` starting with `-`, every commit is then refused, clean ones too ("Couldn't make a folder for the check"), where ca0b9ea commits (`w1r14/logs/s12-dash.txt`).
      - Security's note pointed me to it. I first had it as equivalent.
  - **1 config change:** a `language_version` for the hook. It fails closed, because pre-commit downloads that Go and the build stops.
  - **3 CONTRIBUTING sentences:** the Go package in the Ubuntu line, Go in the list of what you need, and "The commit hook doesn't use your gitleaks". No test reads them.

### Test notes (round 16, not findings)
- **CI never runs the 8 real-gitleaks tests** (3 before this round). Mutants S5 and S6 show what that costs: a rules file that finds nothing passes CI's tests. Giving the test job the checksum-checked gitleaks download the secrets job already has would run them. This is an enhancement idea, as in rounds 14 and 15.
- **Go must stay on PATH for every commit, not just the first** (`w1r14/logs/nogo-after-build.txt`). After a build with Go on PATH, a commit from a PATH without `go` makes pre-commit start a new install. It tries to download Go, and offline the commit is refused with the URLError. CONTRIBUTING lists Go as needed, so I don't count it. A line saying Go must stay installed would help.
- **`pre-commit autoupdate`** (`w1r14/logs/autoupdate.txt`) leaves the local gitleaks pin alone and moves shellcheck-py from v0.11.0.1 to v0.12.0.1. The hygiene tests tie the gitleaks pin to CI's release, so a hand change to one is caught.
- **A changed pin** (`w1r14/logs/changed-pin.txt`):
  - At 8.19.1, pre-commit builds that release, and the check refuses it with "missed a test secret". The advice then to run the hook through pre-commit doesn't fit.
  - At 8.20.0, it works.
  - In both, the hygiene test fails, as the pin must match CI.
- **design.md's measured line says Ubuntu's Go 1.22.2 "fetches the Go 1.24.11 toolchain".** The binary it built here records go1.26.12 (`go version` on the hook's build, in the Ubuntu case above). Security's note says the same. The fix for QA-47 could correct that line too.
- **`go clean -cache` after the build** doesn't affect the hook (`w1r14/logs/after-go-clean-cache.txt`).
- **A harness slip of mine:** two of my set-up steps wrote two settings into this container's own `~/.gitconfig` (a `textconv` driver and `safe.directory=*`) for a short time. I removed them, and the file before the revert is in `w1r14/logs/root-gitconfig-before-revert.txt`. Every commit case runs with its own home, so none read them. The two cases whose set-up went to the wrong file were run again with the set-up in the case's home (`regression-commits-redo.txt`).

### Not run (round 16)
- **A full build that fetches every dependency from its source, with Go's checksum database turned off:** not run, because the network policy refuses the hosts some of gitleaks' dependencies come from (go.googlesource.com, gopkg.in, go4.org, dario.cat). I didn't work around it. With the database on, the build stops before that (QA-47).
- **pre-commit's own Go download:** not run, as go.dev is refused here, as design.md says.
- **A real GitHub Actions run:** not run, as there is no runner. `ci.yml` is unchanged since 282c8f9.
- **Other git releases:** not run. Only git 2.43.0 is installed.
- **A system-wide gitattributes file, and `apt`/`dnf` installs:** not run, as they would change this container's system files.

### Result (round 16)

- **Open:**
  - QA-45 (Low, private, origin 1), found at ca0b9ea. It is the same defect as Security's SEC-29.
  - QA-46 (Low, origin 2), in the branch since 282c8f9;
  - QA-47 (Low, origin 1), found at ca0b9ea.
- **Closed:**
  - QA-44, fixed and verified at ca0b9ea;
  - QA-41 and QA-43, fixed and verified at ca0b9ea, by QA and by Security. Their ledger category can now be restored, as `.shop/private/ledger-categories.md` says.
  - Still closed: QA-36, QA-37, QA-38 and QA-39, and SEC-26's routes. Also the earlier items, as in round 15.
- **Verdict on ca0b9ea: sign-off withheld.** QA-45, QA-46 and QA-47 are open.

---

## Enhancement ideas (not defects)

- **`enable`/`disable` wording on a failed deploy:** when a mod is enabled in the manifest but the subsequent deploy fails (e.g. read-only Data), the CLI prints `Enabled 'M2'` *before* the `! failed: link …` lines. The state is consistent and `verify` catches it, but leading with a success word then failing (exit 1) reads oddly. Consider deferring the success line until the deploy completes, or prefixing with "enabled in list; deploy incomplete".
- **`check-links` guard ordering:** the "folder has a character cmd can't pass (`& | < > ^ %`)" guard runs *after* the Wine lookup, so on a system without Wine the user sees "couldn't find Wine" instead of the special-char explanation. Only observable with Wine installed (not testable here); minor.
- **Duplicate display names:** two mods with the same display name (e.g. two Nexus files both named "main", or the NFC/NFD case above) show identical rows. A disambiguator (nexus id, or " (2)") in the list/`list` output would help the user tell them apart.
- **`gitleaks version` straight after the install (revision 2):** on a new account, `~/.local/bin` doesn't exist until `install -D` creates it. The block's last line therefore gives `command not found` until the user logs out and back in, as its comment says. `~/.local/bin/gitleaks version` would work at once. So would `export PATH="$HOME/.local/bin:$PATH"` for the current shell.
- **CONTRIBUTING's secret block leaves its temporary folder behind** (round 11): a copy of every object, 23 MB for this repository, each time it runs (`w1r9/logs/blockrun.txt`). A `trap 'rm -rf "$RUNNER_TEMP"' EXIT` at its top, or a line saying the folder can be deleted, would tidy up. A last `echo` line when every check passes would also tell a pass from a stop at a glance.
- **CI's object step starts one `git cat-file` for each object** (round 11): 3.6 s for this repository's 945 objects, and 40 s for 20,001 (with 6 replays running at once). One `git cat-file --batch` read, split into files, would be quicker for a large history.
- **Leads not confirmed:** none outstanding — every suspected issue above was reproduced with the evidence shown, except the Wine-dependent `check-links` ordering nuance, which could not be exercised without Wine.
