# PR: WI-001 Shop bootstrap and baseline review — revision 1

**Branch:** shop/WI-001-shop-bootstrap → main (9727b69)

## What changed and why

BETH Mod Manager was public with no license (legally "all rights reserved"), no way to report a vulnerability privately, and no automated checks. This PR adds:

- **LICENSE (MIT)**, CONTRIBUTING.md, CODE_OF_CONDUCT.md (Contributor Covenant 2.1) and SECURITY.md, plus short Contributing and License sections at the end of the README.
- **CI** (`.github/workflows/ci.yml`), on pushes to main and on PRs, with a read-only token and every action pinned to a commit:
  - ruff and shellcheck;
  - a gitleaks scan of the full history, with a checksum-verified download;
  - the full test suite on Python 3.11 and 3.13 (Ubuntu 24.04).
- **pre-commit** with the same checks, a PR template built from the shop's Gate 3 checklist, and bug and feature issue forms. Blank issues are off, and the issue chooser links to private security reporting.
- **CHANGELOG.md** (Keep a Changelog) and **ASSETS.md** (every image, with its source and license).
- **`[tool.ruff.lint] select = ["F"]`**: the pyflakes rules the project already used, pinned so a ruff upgrade can't change what passes.
- **`tests/test_repo_hygiene.py`** (16 tests): keeps these files present and consistent. CI, pre-commit and CONTRIBUTING.md must name one ruff version, CI must run on Ubuntu 24.04 with hash-locked packages, and every image must be in ASSETS.md.
- **`.gitignore`**: `.env*` (except `.env.example`), coverage output, and the shop's `.shop/private/`.
- **Hash-locked CI installs** (`requirements/ci.txt`, `requirements/lint.txt`): every package CI installs, with its hashes, and the app installed with `--no-deps --no-build-isolation`. Added in round 1, because the red team found that the new CI file installed unpinned packages (half of SEC-6).
- **`.shop/`**: the shop's ledger, backlog and this work item's reports from the **baseline review of main** by all seven roles. Their findings are pre-existing and are proposed as WI-002 onward in `.shop/backlog.md`.

One app fix: `bethmm/archive.py` now renames backslash-named files in sorted order, so a test CI's first run failed passes on every filesystem (DEV-2, the owner's decision). Nothing in `install.sh` changes. Under `tools/`, only the commit hook's new `tools/gitleaks-staged.sh` and `tools/gitleaks-release.sh`.

## How it was tested

| AC | Test name | Result |
| --- | --- | --- |
| AC-1 | `test_ac1_license_is_the_full_mit_text`; `pip wheel .` → `License-File: LICENSE` | pass |
| AC-2 | `test_ac2_contributing_shows_the_ci_checks`, `test_ac2_ruff_version_is_the_same_everywhere`; each command in CONTRIBUTING.md run on the branch | pass |
| AC-3 | `test_ac3_policies_have_real_reporting_instructions` | pass |
| AC-4 | `test_ac4_private_and_local_files_are_ignored` (4 cases), `test_ac4_env_example_is_not_ignored` | pass |
| AC-5 | `test_ac5_ci_runs_lint_secret_scan_and_tests`, `test_ac5_ci_actions_are_pinned_to_commits`, `test_ac5_ci_installs_only_hash_locked_packages` (it fails when a CI install is unlocked; checked by mutation); actionlint 1.7.12 → 0 errors; every CI step run locally (below) | pass |
| AC-6 | `test_ac6_pre_commit_runs_the_same_checks`; `pre-commit run --all-files` → all Passed | pass |
| AC-7 | `test_ac7_templates_ask_for_what_a_bug_report_needs` | pass |
| AC-8 | `test_ac8_changelog_keeps_a_changelog`, `test_ac8_every_image_is_in_the_asset_record` | pass |
| AC-9 | inspection: reports in `.shop/work/WI-001-shop-bootstrap/` and `.shop/private/`; ledger rows | see the Gate 3 checklist |
| AC-10 | full suite on the branch; `git diff 9727b69 --stat -- install.sh` is empty, `bethmm/` changes only DEV-2's fix, and `tools/` gains only `tools/gitleaks-staged.sh` and `tools/gitleaks-release.sh` | see the Gate 3 checklist |

## Migration notes
None. No schema or data change.

## Screenshots or UI notes
None. The app is unchanged; the GitHub issue forms are rendered by GitHub.

## Red team
Baseline round 1 on main (with this branch's files): **6 findings**, 1 Critical, 1 Medium, 4 Low. Details are private.
- **The one in this item's files (SEC-6, CI half):** fixed in add4767; Security retested it as **verified** (round 2): offline replay of CI's installs, a tampered wheel refused, and a missing setuptools fails closed. Its other half is pre-existing and is WI-004.
- **The Critical (SEC-1):** fixed in WI-002, stacked on this branch. It and the other 4 are pre-existing in app code this item doesn't touch, and are scheduled in `.shop/backlog.md`.

## Gate 3 checklist (evidence for each)
All commands were run on b525b76; the commit after it changes only this file and `qa-report.md`.
- [x] **CI-equivalent checks pass locally:**
  - `ruff check bethmm tests tools` → "All checks passed!" This is ruff 0.17.8 from `requirements/lint.txt`, installed with `--require-hashes`.
  - `shellcheck install.sh` → clean.
  - actionlint 1.7.12 → 0 errors.
  - The full suite runs in fresh venvs built exactly as CI builds them (`pip install --require-hashes -r requirements/ci.txt`, then `pip install --no-deps --no-build-isolation -e .`, then `pip check` → "No broken requirements found"). Python 3.11.18 → **1377 passed**; Python 3.13.18 → **1377 passed**.
  - `pre-commit run --all-files` → all 9 hooks Passed. This run first **failed** on cf03e90's parent: the shop evidence files committed in fa108ce had no final newline, and one had an unused import. The first run had been taken before those files were tracked. They are fixed in cf03e90, and the miss is logged in the ledger and in kaizen.
  - No build step, formatter or type checker exists yet: BL-1 and BL-2 in the backlog.
- [x] **Every AC has a passing automated test:** see the table above.
- [x] **Timing or concurrency tests:** not applicable. No new test depends on timing.
- [x] **Every pre-existing defect is in the ledger and the backlog:**
  - 26 `finding` rows for 25 defects, because QA-3 and SEC-1 are the same defect, found independently.
  - Each is fixed here (the CI half of SEC-6) or scheduled: WI-002 to WI-006, BL-1 and BL-2. All are reported to the owner.
- [x] **`qa-report.md` zero open items:** QA-1 and QA-2 are pre-existing and moved to WI-006, which QA agreed. QA retested QA-3 as **fixed and verified** in WI-002. QA's Gate 3 check found QA-12 (Low): the hygiene test didn't check CI's runner. It was fixed in b03b94f. QA verified it: the assertion fails for every job on `ubuntu-latest`, for one job on 22.04, and for a runner taken from a matrix variable. QA's rerun of the round-2 mutation set killed 15 of 15.
- [x] **`ux-report.md`:** UX-1 to UX-7 are pre-existing, in the desktop app (WI-003 and WI-005); this item changes no screen. For its own user-facing text, the Designer has reviewed the issue forms, the PR template and the README's Contributing and License sections against `design.md` (screen text table), and they match.
- [x] **Red team zero open findings in this item's scope:** SEC-6's CI half is verified. Security signed off on cf03e90, after confirming the bootstrap files are byte-identical to add4767, `.shop/private/` is ignored with no private file tracked, `tests/test_repo_hygiene.py` passes (16), actionlint is clean and gitleaks finds nothing in the tree or the history.
- [x] **Migrations:** none; there is no schema change.
- [x] **Assets:** no new images. `ASSETS.md` records all 5 existing ones, enforced by `test_ac8_every_image_is_in_the_asset_record`. The screenshot optimisation (ART-1) is WI-005.
- [x] **README, CHANGELOG (Unreleased) and this description:** complete.
- [x] **No secrets or personal data:**
  - `gitleaks git --redact` over the full history → "no leaks found"; `gitleaks dir` over the tree → "no leaks found".
  - The staged shop files were also grepped for names, emails and session paths: none. Two evidence files had their temporary paths replaced with `$TMPDIR`.
  - Open security findings are only counted. In the ledger their category is `private`, with the real one in `.shop/private/` until each is fixed.
- [x] **Sign-offs:** below.

## Sign-offs
- Designer: signed. The bootstrap's user-facing text matches the design; the pre-existing UX findings are scheduled. (2026-12-25)
- QA: "zero open items in qa-report.md, full suite passing (1377 tests)". (2026-12-25)
- Security: "zero open findings in WI-001's scope (the bootstrap: CI, pre-commit, policies, .gitignore, hash-locked requirements, including the CI half of SEC-6)". (2026-12-25)
