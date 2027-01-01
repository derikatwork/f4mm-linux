# Review 1 — WI-001 — DENIED

**Reviewer:** Repository Administrator (independent of the Developer) · **Date:** 2026-12-25

**Reviewed:** `shop/WI-001-shop-bootstrap` at 0b02fea, against main 9727b69:
- `git diff 9727b69...HEAD`: 40 files, +2031, all 9 commits;
- read against intake.md, design.md and pr.md revision 1.

| # | Category | File or area | What must change | Severity |
| --- | --- | --- | --- | --- |
| 1 | Security | 2 tracked files under `.shop/`. Locations and exact text are in `.shop/private/review-1-WI-001.md`. | **Problem:** the tracked text discloses specifics of 1 unfixed private security finding. Its fix is on another work item that hasn't been approved, so this text would reach the public `main` first. That breaks AC-9 ("no exploit detail appears outside `.shop/private/`") and the backlog's own rule.<br>**Change:**<ul><li>Cut those lines down to IDs only.</li><li>Keep the text out of every commit that reaches `main`: rewrite the branch before any push, or have the owner squash-merge. Say which in pr.md revision 2.</li><li>Security re-runs its disclosure check as a text search of the tree and of `git log -p 9727b69..HEAD`, not only a check that no private file is tracked.</li></ul> | High |
| 2 | Documentation | `CONTRIBUTING.md`, "Set up"; the gitleaks comment in `.pre-commit-config.yaml` | **Problem:** the documented Ubuntu 24.04 install, `sudo apt install … gitleaks`, gives gitleaks **8.16.0**, which has no `git` command.<ul><li>CONTRIBUTING's `gitleaks git --redact .` and the pre-commit hook (`gitleaks git --pre-commit --staged …`) both exit 1 with `unknown command "git" for "gitleaks"`.</li><li>After `pre-commit install`, every commit is blocked.</li><li>AC-2 says every command shown exits 0. It passed at Gate 3 only because the checks were run with a separately downloaded 8.30.1.</li></ul>**Change:**<ul><li>Document an install that gives gitleaks ≥ 8.19, the first version with `git`. One option is the checksum-verified 8.30.1 release that CI uses.</li><li>State the minimum version, and check what Fedora packages.</li><li>Re-run AC-2 through the documented install.</li></ul> | Medium |
| 3 | Process | pr.md "Sign-offs"; `ux-report.md`; `.shop/private/redteam-WI-001-1.md` | **Problem:** Gate 3 needs the sign-offs recorded by the roles that give them. QA's is in qa-report.md; the other two are recorded only in pr.md.<ul><li>**Designer:** `ux-report.md` has no sign-off line. It has no record of the review of this item's own text (issue forms, PR template, README sections) that pr.md describes. It still lists UX-1 to UX-7 as "Status: Open" with no routing, where qa-report.md records QA's routing.</li><li>**Security:** the sign-off quoted in pr.md isn't in the red team report, which has no Sign-off section (WI-002's report has one). It was also given on cf03e90, before b03b94f changed `tests/test_repo_hygiene.py`.</li></ul>**Change:**<ul><li>The Designer and Security each record their sign-off, on the revision-2 head, in their own report.</li><li>The Designer marks UX-1 to UX-7 as moved to WI-003 and WI-005.</li></ul> | Medium |
| 4 | Process | `.shop/ledger.csv`; `design.md` | **Problem:** the ledger records two things wrongly.<ul><li>**SEC-6:** its CI half was born in this item. `ci.yml` in 2137c79 installed unpinned packages, and design.md's Architecture section still specifies that install. The ledger logs SEC-6 only as `pre-existing`, so `shop_metrics.py` leaves it out of the stage-of-origin data, and design.md says "none is in this item's files".</li><li>**Gate 3:** there is no `gate_fail` row for the Gate 3 attempts that failed before the pass: the Developer's pre-commit run (DEV-1), and QA withholding sign-off at cf03e90 while QA-12 was open.</li></ul>**Change:**<ul><li>Add a WI-001 finding row for SEC-6's CI half with its real origin (Security gives stage 1).</li><li>Add the `gate_fail` row or rows.</li><li>Correct design.md's Architecture and threat-model lines to match the build.</li></ul> | Low |
| 5 | Tests | `tests/test_repo_hygiene.py::test_ac5_ci_installs_only_hash_locked_packages` | **Problem:** the test accepts any install line that has `--no-deps --no-build-isolation`, not just the app's own install.<ul><li>Mutant: add `python -m pip install --no-deps --no-build-isolation pytest-randomly` to `ci.yml`. That is an unhashed install from PyPI.</li><li>Result: all 16 tests still pass.</li><li>That contradicts the test's docstring and AC-5, which AC-10 says this file automates. It is the same kind of gap as QA-12.</li></ul>**Change:**<ul><li>Require that line's target to be the app itself (`-e .`).</li><li>Add the mutant to QA's set.</li><li>File Security's other two hardening notes from the SEC-6 retest in `backlog.md`: `--only-binary :all:` and pip-audit in CI.</li></ul> | Low |
| 6 | Code quality | `.shop/work/WI-001-shop-bootstrap/evidence/*.py` | **Problem:** the scripts can't be rerun from another clone, and one is hard to read.<ul><li>All three hard-code `ROOT = Path("/home/user/f4mm-linux")`. The reproduction commands in ux-report.md and dba-review.md fail in any other clone (`helpers` isn't found), or quietly use another checkout's code. Run from a fresh clone here, `journal_growth.py` imported `bethmm` and `helpers` from `/home/user/f4mm-linux`, not from the clone.</li><li>`ux_more.py` chains statements with `;` throughout. Line 79 is a single 389-character expression with 3 `__import__` calls.</li></ul>**Change:**<ul><li>Derive ROOT from the file's location: `Path(__file__).resolve().parents[4]`.</li><li>Write the Messages lookup as a plain `findChild(QPlainTextEdit)`.</li><li>Re-run one script from a fresh clone.</li></ul> | Low |

**Categories:** Scope / Code quality / Tests / Security / Database / Dependencies and licensing / Documentation / Process

**Gate 4 items failed: 5 of 8**
- Failed: Code quality, Tests, Security, Documentation and Process.
- Process has two denial items, so there are 6 items in all.
- Passed: Scope, Database, and Dependencies and licensing.

## Gate 4, item by item

| # | Gate 4 item | Result | Evidence |
| --- | --- | --- | --- |
| 1 | Scope | Pass | **Within scope:**<ul><li>No app code changed: `git diff --stat 9727b69 HEAD -- bethmm tools install.sh` is empty.</li><li>The only test change is the new `tests/test_repo_hygiene.py`.</li><li>Every other file is one the intake lists.</li><li>2d6b407 (the Bethesda trademark wording) belongs to the new README and ASSETS text.</li></ul>**Not double-counted:** two ACs fall short, AC-2 and AC-9. Each is counted once, under Documentation (item 2) and Security (item 1). |
| 2 | Code quality | **Fail** | **Problem:** denial item 6.<br>**What's fine:** the workflow, the hygiene tests and the configs are clear and commented. Locked ruff on the whole tree gives "All checks passed!". |
| 3 | Tests | **Fail** | **Problem:** denial item 5.<br>**Re-run here:**<ul><li>1377 passed on Python 3.11 and on 3.13, in the provided CI venvs and in fresh venvs built from the lock.</li><li>main's own tree: 1361 passed.</li><li>So none of main's tests is lost, and the 16 new ones all pass.</li></ul>Every one of AC-1 to AC-8 has a test named for it. |
| 4 | Security | **Fail** | **Problem:** denial item 1.<br>**What holds:**<ul><li>gitleaks 8.30.1 finds no leaks in the history (67 commits) or the tree.</li><li>No `.shop/private/` file or `.env` is in any commit.</li><li>Pinned action SHAs match their tags: checkout `3d3c42e…` = v7.0.1, setup-python `6d4fd22…` = v7.1.0 (`git ls-remote`).</li><li>The gitleaks SHA-256 in CI matches the official 8.30.1 tarball.</li><li>`permissions: contents: read`, and `persist-credentials: false` on every checkout.</li></ul>**Sign-off:** the Security sign-off isn't recorded by Security (item 3). |
| 5 | Database | Pass (no change) | No schema, migration or query changed. The DBA's baseline review (`dba-review.md`) is present, and its 3 findings are in the ledger and in WI-003. |
| 6 | Dependencies and licensing | Pass | **CI tools:** each new tool is justified in design.md with need, maintenance and license.<br>**Installed packages:** the license metadata of every package CI installs is compatible with MIT:<ul><li>MIT: PyYAML, pytest, pytest-qt, pluggy, iniconfig, setuptools, ruff;</li><li>Apache-2.0 OR BSD-2-Clause: packaging;</li><li>BSD-2-Clause: Pygments;</li><li>PSF-2.0: typing-extensions;</li><li>LGPL-3.0, used as a library and not shipped: PySide6-Essentials and shiboken6.</li></ul>**Assets:** `ASSETS.md` lists all 5 tracked images, which is every image in `git ls-files`. |
| 7 | Documentation | **Fail** | **Problem:** denial item 2.<br>**What's fine:**<ul><li>The README has its Contributing and License sections.</li><li>CHANGELOG.md has `[Unreleased]`.</li><li>SECURITY.md, the Code of Conduct (Contributor Covenant 2.1, with no placeholder) and the PR description are complete.</li></ul> |
| 8 | Process | **Fail** | **Problem:** denial items 3 and 4.<br>**What's fine:**<ul><li>All 9 commit messages are Conventional Commits.</li><li>The project doesn't use DCO, and neither CONTRIBUTING nor main's history asks for it.</li><li>The pre-existing findings are all logged in the ledger (26 rows for 25 defects) and in the backlog (WI-002 to WI-006, BL-1, BL-2).</li></ul> |

## Verified by re-running

| Check | Command | Result |
| --- | --- | --- |
| Lint (CI's scope) | locked ruff 0.17.8: `ruff check bethmm tests tools` | `All checks passed!` |
| Lint (pre-commit's scope) | `ruff check .` | `All checks passed!` |
| CI lint job, replayed | fresh 3.13 venv: `pip install --no-cache-dir --require-hashes -r requirements/lint.txt`, then `ruff check bethmm tests tools` | ruff 0.17.8 installed from PyPI with its hashes; `All checks passed!` |
| Shell lint | `shellcheck install.sh` (0.9.0); `install.sh` is the only shell file tracked | exit 0 |
| Workflow | `actionlint -shellcheck=$(command -v shellcheck) .github/workflows/ci.yml` (1.7.12) | exit 0, no output |
| Secret scan | `gitleaks git --redact --no-banner .`; the same with `--log-opts=--all`; `gitleaks dir --redact .` (8.30.1) | 67 commits, `no leaks found`, all three |
| CI secrets job, replayed | `curl` of the 8.30.1 release, then `sha256sum -c` against CI's value; then `gitleaks git --redact --no-banner .` | `gitleaks.tar.gz: OK`; `no leaks found` |
| pre-commit | a clean clone at 0b02fea, with the gitleaks directory first on PATH: `pre-commit run --all-files` | all 9 hooks `Passed`, exit 0; the tree is unchanged afterwards |
| CI install, from a clean state | fresh venvs (3.11.18 and 3.13.18) from a clean clone, run as CI does:<br>1. `pip install --no-cache-dir --require-hashes -r requirements/ci.txt`<br>2. `pip install --no-deps --no-build-isolation -e .`<br>3. `pip check` | every package fetched from PyPI matches its hash; `No broken requirements found.` on both; the installed set equals the lock |
| Full suite (provided CI venvs) | `QT_QPA_PLATFORM=offscreen …/lock3.11/bin/python -m pytest -q /home/user/f4mm-linux/tests`, and the same with lock3.13 | `1377 passed, 6 warnings` on each |
| Full suite (fresh venvs, clean clone) | the same, on 3.11 and on 3.13 | `1377 passed, 6 warnings` on each; `-rs` shows nothing skipped |
| main's baseline | `git archive 9727b69`, then its suite in the fresh 3.13 venv | `1361 passed`. 1361 + 16 hygiene tests = 1377 |
| Hygiene tests | `pytest -rA tests/test_repo_hygiene.py` | 16 passed: AC-1 ×1, AC-2 ×2, AC-3 ×1, AC-4 ×5, AC-5 ×3, AC-6 ×1, AC-7 ×1, AC-8 ×2 |
| Mutation (item 5) | add an unhashed `pip install --no-deps --no-build-isolation pytest-randomly` line to `ci.yml` | `16 passed`, so the mutant survives. Control: an unlocked `pip install pytest-xdist` is caught (`1 failed`) |
| AC-1 | `pip wheel --no-deps --no-build-isolation .` | the wheel's METADATA has `License-File: LICENSE`, and the wheel holds `dist-info/licenses/LICENSE`. LICENSE is the full MIT text |
| AC-4 | `git check-ignore -q --no-index` on `.shop/private/anything.md`, `.env`, `.env.local`, `.coverage`, `htmlcov/x` and `.env.example` | the first five are ignored; `.env.example` is not |
| Item 2 | `apt-cache policy gitleaks`, then `apt-get download gitleaks` and extract it to the scratchpad (nothing installed) | the candidate is `8.16.0-1ubuntu0.24.04.3`. Its `gitleaks git --redact .` and the hook's command both give `unknown command "git" for "gitleaks"`, exit 1. Its commands are `detect` and `protect` |
| Item 6 | `journal_growth.py` run from a clean clone at another path | `bethmm` and `helpers` were imported from `/home/user/f4mm-linux`, not from the clone |
| CI apt packages | `apt-cache policy` for every package in the test job's `apt-get install` line, on Ubuntu 24.04 | all exist (`7zip` provides `/usr/bin/7z`) |
| Metrics | `shop_metrics.py .shop/ledger.csv` | 28 findings, 26 of them `pre-existing` (left out of DPMO) |

**CI itself was not run.** This environment has no access to GitHub Actions. Instead, every CI step was replayed locally on Ubuntu 24.04, the runner's release, with the workflow's own commands: the lint job, the secrets job, and the test job's install and test steps on 3.11 and 3.13. The first real CI run is still unproven.

## Before resubmitting

1. Fix each item above.
2. For item 1, also make sure the text is in no commit that reaches `main`.
3. Re-run stages 3–6 on the changed areas:
   - QA: AC-2 through the documented gitleaks install, and the new mutant;
   - Security: the disclosure check described in the private note, then its sign-off in its report;
   - the Designer: the sign-off and UX status updates in `ux-report.md`.
4. Update pr.md as **revision 2**, with Gate 3 evidence run on the new head.

## Nits (non-blocking)

- nit: `concurrency: cancel-in-progress: true` also cancels runs on pushes to `main`, so a quick second merge can leave the first commit on `main` without a finished CI run. Consider `cancel-in-progress: ${{ github.event_name == 'pull_request' }}`.
- nit: pre-commit runs ruff on the whole tree and also checks whitespace, end-of-file, YAML and TOML. CI lints only `bethmm tests tools` and runs none of the file-format hooks, so a contributor without pre-commit can push what the hooks would refuse (DEV-1 came from this gap). Consider running `pre-commit run --all-files` in CI, or matching the scopes.
- nit: `## 0.1.0 — not yet tagged` isn't Keep a Changelog's `## [0.1.0] - YYYY-MM-DD` form, and the compare links at the bottom are missing. Fix both when 0.1.0 is tagged.
- nit: pr.md has two small inaccuracies:
  - It says "the commit after it changes only this file and qa-report.md", but two commits follow b525b76, and the second changes `ledger.csv`.
  - It says the session-path grep found nothing, but `qa-report.md` carries scratchpad paths. They aren't personal data, but its cited logs exist only in that temporary scratchpad. Keep evidence that has to last in the repo or in `.shop/private/`.
- nit: `ux-report.md` cites `shots/*.png`, but the screenshots are kept in `.shop/private/evidence/`.
- nit: the ledger isn't in time order: the QA rows at 03:50 come after the Security rows at 03:55.
- nit: QA's three enhancement ideas and the DBA's and Artist's nits aren't in `backlog.md`, although its header says ideas found during checks go there.
- nit: `test_ac8_every_image_is_in_the_asset_record` also counts untracked images (`--others`), so a stray untracked image in a contributor's checkout fails the suite. That may be intended, but it's worth a comment.
- nit: one private, non-blocking wording note for later is in `.shop/private/review-1-WI-001.md`.

## For the owner, whatever the outcome

- Switch on GitHub's private vulnerability reporting (BL-5) before this merges. Blank issues are off, and SECURITY.md, the Code of Conduct and the issue chooser all send people to that form, so until it is on there is no working private channel.
- Assumptions 1–3 in intake.md (MIT, the copyright holder, the reporting channel) still need your confirmation.
