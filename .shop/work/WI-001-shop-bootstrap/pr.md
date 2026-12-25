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
- **`tests/test_repo_hygiene.py`** (15 tests): keeps these files present and consistent. CI, pre-commit and CONTRIBUTING.md must name one ruff version, and every image must be in ASSETS.md.
- **`.gitignore`**: `.env*` (except `.env.example`), coverage output, and the shop's `.shop/private/`.
- **`.shop/`**: the shop's ledger, backlog and this work item's reports from the **baseline review of main** by all seven roles. Their findings are pre-existing and are proposed as WI-002 onward in `.shop/backlog.md`.

No app code changes: nothing under `bethmm/`, `tools/` or `install.sh`.

## How it was tested

| AC | Test name | Result |
| --- | --- | --- |
| AC-1 | `test_ac1_license_is_the_full_mit_text`; `pip wheel .` → `License-File: LICENSE` | pass |
| AC-2 | `test_ac2_contributing_shows_the_ci_checks`, `test_ac2_ruff_version_is_the_same_everywhere`; each command in CONTRIBUTING.md run on the branch | pass |
| AC-3 | `test_ac3_policies_have_real_reporting_instructions` | pass |
| AC-4 | `test_ac4_private_and_local_files_are_ignored` (4 cases), `test_ac4_env_example_is_not_ignored` | pass |
| AC-5 | `test_ac5_ci_runs_lint_secret_scan_and_tests`, `test_ac5_ci_actions_are_pinned_to_commits`; actionlint 1.7.12 → 0 errors; every CI step run locally (below) | pass |
| AC-6 | `test_ac6_pre_commit_runs_the_same_checks`; `pre-commit run --all-files` → all Passed | pass |
| AC-7 | `test_ac7_templates_ask_for_what_a_bug_report_needs` | pass |
| AC-8 | `test_ac8_changelog_keeps_a_changelog`, `test_ac8_every_image_is_in_the_asset_record` | pass |
| AC-9 | inspection: reports in `.shop/work/WI-001-shop-bootstrap/` and `.shop/private/`; ledger rows | see the Gate 3 checklist |
| AC-10 | full suite on the branch; `git diff 9727b69 --stat -- bethmm tools install.sh` is empty | see the Gate 3 checklist |

## Migration notes
None. No schema or data change.

## Screenshots or UI notes
None. The app is unchanged; the GitHub issue forms are rendered by GitHub.

## Red team
(filled in when the red team report is in)

## Gate 3 checklist (evidence for each)
(filled in at Stage 6)

## Sign-offs
(filled in at Stage 6)
