# Backlog

Future work items, including enhancement ideas found during checks. Pre-existing
defects say which review found them and their severity; under the shop's rules each one
must be fixed before its own work item can merge.

## Fix work items proposed by the WI-001 baseline review

The owner approves the scope of each before it starts (Gate 1).

- **WI-002 Security fix (Critical), in progress.** 1 private red team finding (SEC-1), which QA also found independently (QA-3), so it is 1 defect logged twice. Details stay in `.shop/private/` until it is fixed and retested. It comes first: under rule 9 a Critical finding stops the line.
- **WI-003 Manifest safety.** Backups of `manifest.db` (DBA-1), journal retention (DBA-2), constraints in schema v4 (DBA-3), and a damaged-manifest state in the window that is honest and recoverable (UX-3). They protect the record behind the app's core promise.
  - DBA's sketch:
    - **Backups:** take one with the SQLite backup API on a locked open when the newest is older than an hour, and always before a schema upgrade. Write it to `manifest-backups/` under a temporary name, then rename it. Keep the newest 5, and delete only files matching the app's own name pattern. An upgrade refuses to go ahead without a backup.
    - **Restore:** a `bethmm restore-manifest [--list] [NAME]` command. It takes the lock, moves the damaged `manifest.db` and its `-wal`/`-shm` aside (never deleting them), restores the copy, then says to run Verify.
    - **Journal:** keep every `intent` entry and the newest 50,000 others.
    - **Constraints:** schema v4 enforces them with **triggers** (`BEFORE INSERT/UPDATE … RAISE(ABORT)`) instead of rebuilding tables. Triggers are additive, copy no data and can't cascade-delete `mod_files`, so a rebuild's risk is avoided for the same protection. A pre-check reports any existing rows that break the rules.
    - **Window:** an honest "records can't be read" state, the actions disabled, and one message pointing to `restore-manifest`.
- **WI-004 Security hardening.** 5 private red team findings (1 Medium, 4 Low: SEC-2 to SEC-6). The owner gets the areas in the private report; this file names none of them until they are fixed.
- **WI-005 Desktop app accessibility and polish.** UX-1, UX-2, UX-4, UX-5, UX-6, UX-7 and the screenshot optimisation (ART-1).
- **WI-006 Purge and names.** QA-1 (Low): after a purge, an empty `plugins.txt` the app created, and the folder it made for it, stay behind. QA-2 (Low): mod names aren't Unicode-normalised, so a composed and a decomposed "Café" become two entries that look the same. Rules for that go into the design's text-handling section.

## Pre-existing defects (process), to schedule

- **BL-1** Adopt a type checker. mypy reports 166 errors in 15 files on main, 73 of them `union-attr` (a value that may be None, used without a check). Some may be real crashes. Plan: add mypy to CI in non-blocking mode, then fix module by module. Found during WI-001 by the Developer; REPO-5, Low.
- **BL-2** Adopt a formatter. `ruff format --check` would reformat 54 of 58 files. The owner should decide: one large formatting-only commit, which is noisy but mechanical, or format each file as it is next touched. Found during WI-001 by the Developer; REPO-6, Low.

## Enhancements (not defects)

- **BL-3** A Fedora CI job (a `fedora:45` container: dnf packages, Python 3.15, PySide6 6.12.0). It couldn't be verified in the shop's environment, so it was kept out of WI-001's CI. Found during WI-001 by the Repository Administrator.
- **BL-4** Widen the lint rules beyond pyflakes, one rule family at a time. Ruff 0.17's defaults report 133 issues on main. Found during WI-001 by the Repository Administrator.
- **BL-5** Owner action, not code: switch on GitHub's private vulnerability reporting (Settings → Code security → Private vulnerability reporting). SECURITY.md and CODE_OF_CONDUCT.md point people at it. Found during WI-001 by the Repository Administrator.
- **BL-6** CI hardening: add `--only-binary :all:` to the locked installs, so a missing wheel can never fall back to building from source (whose build dependencies pip doesn't hash-check), and run pip-audit on the locks in CI. Found during WI-001 by Security (round 2). Also from Security's revision-2 retest: list each action's exact commit in the hygiene test, not only that it is pinned to one, and set `PIP_NO_INDEX` on the test step, so nothing the tests run can fetch from PyPI. The third note, accepting `--no-deps --no-build-isolation` only on `-e .`, is done in WI-001 revision 2. From Security's last revision-2 retest: match the gitleaks version with `[0-9]`, not `\d`, which also takes other scripts' digits (they can't change the download, as no such release exists). (Security's QA-36 note, that gitleaks stops reading and exits 0 at the first line git writes to stderr, became SEC-26 and is fixed in WI-001 revision 2.)
- **BL-7** Ideas from the WI-001 baseline review, not defects:
  - QA: when a deploy fails after `enable`, the CLI prints `Enabled '…'` before the failure lines. Leading with the failure would read better.
  - QA: `check-links` looks for Wine before checking the folder for characters `cmd` can't pass, so without Wine the user sees the Wine message, not the explanation.
  - QA: two mods with the same display name show identical rows. A tell-apart such as the Nexus ID or " (2)" would help.
  - DBA: `plugins.name_key` uses `str.lower()`, while paths use `fold_path`. One shared folding function would keep them consistent.
