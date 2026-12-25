# Contributing to BETH Mod Manager

Thanks for helping! This page shows how to set up the code, run the checks, and send a
change. Please read the [Code of Conduct](CODE_OF_CONDUCT.md) first. Found a security
problem? Don't open an issue; see [SECURITY.md](SECURITY.md).

## The one rule that matters most

The app works inside people's game folders. **It must never delete or change a file it
didn't create**, and every file it places is recorded in its manifest. A change that
could break that promise needs a test that proves it doesn't.

## Set up

You need Python 3.11 or newer, 7-Zip, bsdtar, shellcheck and gitleaks, plus the
libraries Qt needs for the desktop app.

```bash
# Ubuntu 24.04 and newer:
sudo apt install python3-venv 7zip libarchive-tools shellcheck gitleaks libxcb-cursor0
# Fedora:
sudo dnf install python3 7zip bsdtar ShellCheck gitleaks xcb-util-cursor xcb-util-wm

git clone https://github.com/derikatwork/f4mm-linux.git
cd f4mm-linux
python3 -m venv .venv
.venv/bin/pip install -e '.[gui,dev,gui-dev]' ruff==0.17.8 pre-commit
.venv/bin/pre-commit install      # runs the checks below before every commit
```

CI installs the exact versions in [requirements/ci.txt](requirements/ci.txt) and
[requirements/lint.txt](requirements/lint.txt), each with its hashes, so a changed or
replaced release on PyPI stops the build instead of reaching it. To move to newer
versions, edit `requirements/ci.in` or `requirements/lint.in`, run the `uv pip compile`
command at the top of the matching `.txt` file ([uv](https://docs.astral.sh/uv/)), and
open a pull request with the result. A new ruff version also goes in
`.pre-commit-config.yaml` and in the install line above.

## Run the checks

These are the same checks CI runs on every pull request
([.github/workflows/ci.yml](.github/workflows/ci.yml)):

```bash
.venv/bin/ruff check bethmm tests tools                          # lint
shellcheck install.sh                                            # shell lint
gitleaks git --redact .                                          # secret scan of every commit
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q          # the full test suite
.venv/bin/pre-commit run --all-files                             # all of the commit checks at once
```

The tests build fake games, fake Lutris configs and fake mods in temporary folders.
They never touch your real home folder or games. `QT_QPA_PLATFORM=offscreen` runs the
desktop app's tests without opening windows.

## Make a change

1. Branch from `main`: `git switch -c fix/short-description`.
2. Write the test first, or alongside the code:
   * every bug fix comes with a test that fails without the fix;
   * test what goes wrong too (bad input, a missing file, a stop half-way), not just
     what goes right.
3. Keep each pull request to one change, small enough to review in one sitting.
4. Write commit messages in the [Conventional Commits](https://www.conventionalcommits.org/)
   style: `fix: keep plugins.txt a link when it is one`, `feat: …`, `docs: …`, `test: …`,
   `refactor: …`, `chore: …`.
5. Update the README for anything a user sees, and add a line under **Unreleased** in
   [CHANGELOG.md](CHANGELOG.md).
6. Open a pull request against `main` and fill in the checklist in the template.

## Images

Every image in the repository is listed in [ASSETS.md](ASSETS.md) with its source and
license. Add yours there, and only add images you made yourself or whose license
allows it. The README screenshots are made by `tools/make_screenshots.py`; see the
README's *Running the tests* section.

## License

By contributing, you agree that your contribution is released under the project's
[MIT License](LICENSE).
