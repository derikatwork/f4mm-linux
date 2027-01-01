## What changed and why

<!-- One or two paragraphs. Link the issue or work item this closes. -->

## How it was tested

<!-- Each acceptance criterion and the test that covers it. -->

| Criterion | Test | Result |
| --- | --- | --- |
|  |  |  |

## Checklist

Paste the command and its summary line next to each item, or say why it doesn't apply.

- [ ] Lint: `ruff check bethmm tests tools` and `shellcheck install.sh tools/gitleaks-staged.sh tools/gitleaks-release.sh` pass
- [ ] Tests: `QT_QPA_PLATFORM=offscreen python -m pytest -q` passes (paste the summary line)
- [ ] New or changed timing, GUI or concurrency tests passed 3 runs in a row
- [ ] Every bug fixed here has a test that failed before the fix
- [ ] Secret scan: the secret checks in CONTRIBUTING.md ("Run the checks") pass
- [ ] Manifest schema changes (if any) are tested on an old database and on a new one
- [ ] New images are listed in `ASSETS.md` with their source and license
- [ ] README updated for anything a user sees; `CHANGELOG.md` has an entry under Unreleased
- [ ] Nothing in this PR deletes or changes a file the app didn't create

<!-- Found a security problem? Don't describe it here: see SECURITY.md. -->
