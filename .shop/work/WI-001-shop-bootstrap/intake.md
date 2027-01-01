# WI-001: Shop bootstrap and baseline review of BETH Mod Manager

**Status:** Gate 1 passed (with assumptions below) · **Branch:** shop/WI-001-shop-bootstrap · **Base:** main (9727b69)

## Problem
BETH Mod Manager is a public open-source repository, but it has no license, no contributor or security
policy, no CI and no pre-commit checks. Nothing stops a broken commit from landing on main, and nothing
tells a visitor whether they may use the code or how to report a vulnerability privately. Nobody
independent of the author has reviewed the code as a whole, so its defect level is unknown.

## Users
- People using the app: Linux players running Bethesda games through Lutris/Wine, on Ubuntu or Fedora.
- Contributors and reviewers, who need to know how to run the checks and what a PR must contain.
- Security researchers, who need a private way to report problems.

## Scope
- In:
  - Repository hygiene: LICENSE, CONTRIBUTING.md, CODE_OF_CONDUCT.md, SECURITY.md, CHANGELOG.md and ASSETS.md, plus an explicit ruff rule set in pyproject.toml.
  - `.gitignore` entries for `.shop/private/` and `.env`.
  - Mistake-proofing: a GitHub Actions CI workflow (lint, shell lint, secret scan, full tests), a pre-commit config, a PR template from Gate 3, and bug and feature issue templates.
  - `.shop/` ledger and backlog.
  - **Baseline review of main 9727b69**, one per role:
    - QA, run as an independent agent;
    - red team, run as an independent agent, with findings kept private;
    - UX review of the running GUI (Designer);
    - data model and query review (DBA);
    - asset and licensing review (Artist).
  - Every finding is logged in the ledger as `pre-existing` and filed in the backlog.
- Out:
  - **Fixing** the code defects the baseline review finds. They are in code this work item does not touch, so under the shop rules they become backlog work items (WI-002 onward), run next through the full cycle.
  - Publishing a release or tag.
  - Changing repository settings on GitHub. These need the owner's go-ahead.

## Critical-to-quality requirements (CTQs)
| CTQ | Measure | Target |
| --- | --- | --- |
| No behaviour change | full test suite on the branch vs main | same pass count, 0 failures |
| CI is real | every CI step run locally first, on the same OS as the CI runner (Ubuntu 24.04) | each step's command exits 0 locally |
| Workflow is valid | actionlint on the workflow | 0 errors |
| No secrets | gitleaks over the tree and the full history | 0 leaks |
| Review coverage | roles that produced a review report | 5 of 5 (QA, Security, UX, DBA, Artist) |

## Acceptance criteria
- AC-1: Given the repository root, when a visitor looks for a license, then `LICENSE` holds the full MIT text with the copyright holder, and a wheel built from the project carries it (`License-File: LICENSE`). The build configuration is left unchanged; see design.md.
- AC-2: Given a new contributor, when they read CONTRIBUTING.md, then it gives the exact commands to set up, lint, shell-lint, secret-scan and test, plus the branch and commit conventions. Every command shown exits 0 on this branch.
- AC-3: Given someone who finds a vulnerability, when they read SECURITY.md, then it tells them how to report it privately, what versions are supported and what to expect. CODE_OF_CONDUCT.md is the Contributor Covenant 2.1 with a real reporting method and no placeholder text.
- AC-4: Given a file under `.shop/private/` or a `.env` file, when `git check-ignore` is run on it, then git reports it ignored.
- AC-5: Given a push or pull request, when CI runs, then it runs ruff, shellcheck, a gitleaks scan of the full history and the full pytest suite with the GUI tests (offscreen) on Ubuntu 24.04 for Python 3.11 and 3.13. Every Python package CI installs comes from a hash-locked list in `requirements/`, and the app's own install fetches nothing more. (Added in round 1 after the red team's SEC-6, whose CI half is in this item's new file.) Each of those steps has been run locally with the same commands and passes, and actionlint reports no errors.
- AC-6: Given a contributor with pre-commit installed, when `pre-commit run --all-files` runs, then ruff, shellcheck and the whitespace and merge-conflict hooks pass on the whole tree.
- AC-7: Given someone opening a PR or an issue on GitHub, when the form appears, then the PR template carries the Gate 3 checklist and the issue templates ask for the details a bug report needs: distro, app version, game, Lutris type and steps.
- AC-8: Given the changelog and asset record, when read, then CHANGELOG.md follows Keep a Changelog with an Unreleased section and the 0.1.0 history, and ASSETS.md lists every image file in the repo with its source, author and license.
- AC-9: Given the baseline review, when it finishes, then:
  - a QA report, a UX report, a DBA review and an Artist review exist in the work-item folder, and a red team report exists in `.shop/private/`;
  - every finding is logged in `.shop/ledger.csv` (origin `pre-existing`) and filed in `.shop/backlog.md`;
  - no exploit detail appears outside `.shop/private/`.
- AC-10: Given the branch, when the full test suite runs, then every test that passes on main still passes, and nothing in `install.sh` changed. Under `bethmm/`, the only change is the order in which `bethmm/archive.py` renames backslash-named files, so that an existing test passes on CI's filesystem too (DEV-2; see assumption 7). Under `tools/`, the only changes are the new `tools/gitleaks-staged.sh`, the commit hook's secret scan (added in revision 2, QA-41), and `tools/gitleaks-release.sh`, which finds the gitleaks it runs (SEC-36); see assumption 6. Under `tests/`, the changes are the new `tests/test_repo_hygiene.py`, which automates AC-1 to AC-8, and DEV-2's regression test in `tests/test_archive.py`.

## Impact
- Data: none. No change to the manifest or its schema; the DBA reviews it only.
- Design: none to the app. The README gains short License and Contributing sections.
- Security: no new inputs. The CI workflow runs with read-only repository permissions and pinned action versions, and downloads gitleaks with checksum verification.

## Work item sequence (if split)
WI-001 (this: bootstrap and review) → WI-002 onward: fixes for the baseline findings, grouped by area once the review is in. Each later item is stacked on the one before it.

## Assumptions for the owner to confirm
1. **License: MIT.** The repo is public with no license, which legally means "all rights reserved". MIT is the shop's default when the owner hasn't chosen. Alternatives: GPL-3.0-or-later (copyleft, common for Linux desktop tools such as Mod Organizer 2) or Apache-2.0. Easy to change before merge.
2. **Copyright holder:** "the BETH Mod Manager contributors". This is used because the owner's real name isn't known and the shop doesn't publish personal details. The owner may want their name or GitHub handle here instead.
3. **Private reporting channel:** GitHub's private vulnerability reporting, which the owner has to switch on in the repository settings (Settings → Code security → Private vulnerability reporting). The shop doesn't change repo settings itself. Conduct reports use the same private channel, because the project has no contact email to publish.
4. **CI runs on Ubuntu only for now.** A Fedora container job can't be run or verified in the shop's environment, and an unverified job risks a red build on its first run. It is filed in the backlog.
5. **No push, PR or merge** until the owner says so (shop rule 1). The owner asked for the pull request on 2027-01-01, and it was opened as a draft (derikatwork/f4mm-linux#6) because Gate 3 wasn't passed yet. The merge still waits for the owner.
6. **AC-10 allows two new files under `tools/`** (reworded 2027-01-01, QA-46, then SEC-36). The commit hook's secret scan outgrew a one-line `entry:` in revision 2, so it lives in `tools/gitleaks-staged.sh`, where CI's shellcheck and ruff lines already look. Its lookup of the gitleaks release moved to `tools/gitleaks-release.sh`, so CONTRIBUTING.md's secret-check block can run the same file the hook runs. Neither is app code, and install.sh installs neither. The wording said nothing under `tools/` changed; the owner may prefer the script elsewhere, which means changing the hook's config, CI's shellcheck line and the tests.
7. **AC-10 allows one app fix** (the owner's decision, 2027-01-01). CI's first run, on the pull request, failed `tests/test_archive.py::test_backslash_separators_become_folders` on both Pythons. `_split_backslash_names` took its renames in the order the filesystem lists the files, and ext4, which GitHub's runner uses, lists by hash. So the spelling of a folder the names differ on only in case could differ between machines (DEV-2, pre-existing on main). The owner chose to fix it in this pull request rather than in a separate one, so that the pull request that adds CI is also green. The fix sorts the renames, and a new test lists the files in reverse.
