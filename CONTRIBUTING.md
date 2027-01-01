# Contributing to BETH Mod Manager

Thanks for helping! This page shows how to set up the code, run the checks, and send a
change. Please read the [Code of Conduct](CODE_OF_CONDUCT.md) first. Found a security
problem? Don't open an issue; see [SECURITY.md](SECURITY.md).

## The one rule that matters most

The app works inside people's game folders. **It must never delete or change a file it
didn't create**, and every file it places is recorded in its manifest. A change that
could break that promise needs a test that proves it doesn't.

## Set up

You need Python 3.11 or newer, git 2.31 or newer, curl, 7-Zip, bsdtar, shellcheck, the
gitleaks release CI uses (below), and the libraries Qt needs for the desktop app.

```bash
# Ubuntu 24.04 and newer:
sudo apt install python3-venv curl 7zip libarchive-tools shellcheck libxcb-cursor0
# Fedora:
sudo dnf install python3 curl 7zip bsdtar ShellCheck xcb-util-cursor xcb-util-wm
```

The commit hook runs only the gitleaks CI runs: the file from gitleaks 8.30.1's release
page, which it finds on your PATH by its checksum. A distro's gitleaks package, even of
8.30.1, is another build and can find other secrets, and until 8.20.0 gitleaks scans the
history when asked for your staged changes. So on Fedora too, install the release CI uses,
checked against its checksum, with this block. It is for x86-64 PCs. On an ARM64 PC, put
`arm64` for `x64` in the file's name, all three times, and the checksum
`e4a487ee7ccd7d3a7f7ec08657610aa3606637dab924210b3aee62570fb4b080` for the one shown:

```bash
(
  set -e
  cd "$(mktemp -d)"
  curl -sSLfO https://github.com/gitleaks/gitleaks/releases/download/v8.30.1/gitleaks_8.30.1_linux_x64.tar.gz
  echo "551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb  gitleaks_8.30.1_linux_x64.tar.gz" | sha256sum -c -
  tar -xzf gitleaks_8.30.1_linux_x64.tar.gz gitleaks
  install -D -m 755 gitleaks ~/.local/bin/gitleaks
)
gitleaks version     # 8.30.1; if it isn't found, log out and back in
```

Paste the whole block at once. The brackets make it stop at the first step that fails.
If it prints `FAILED`, the download isn't the real release, and nothing was installed.

Then get the code:

```bash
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

CI runs the first three of these on every pull request
([.github/workflows/ci.yml](.github/workflows/ci.yml)). The last runs the commit checks
on every file: CI runs their lint and shell checks too, but not their file checks (such
as trailing whitespace and files with no final newline), so run it before you push:

```bash
.venv/bin/ruff check bethmm tests tools                          # lint
shellcheck install.sh tools/gitleaks-staged.sh                   # shell lint
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q          # the full test suite
.venv/bin/pre-commit run --all-files                             # all of the commit checks at once
```

CI's secret checks scan every commit, every object the history holds (each version
of each file, and every commit and tag message), and refuse any file kept in Git LFS.
To run them as CI does, paste this block from the top folder of your checkout. It
first checks that the first gitleaks on your PATH is the release CI runs, as the commit
hook does, then works in a new temporary folder and stops at the first check that fails:

```bash
(
set -e
RUNNER_TEMP=$(mktemp -d)
unset GITLEAKS_CONFIG GITLEAKS_CONFIG_TOML
gl=$(command -v gitleaks) || { echo "gitleaks isn't on your PATH. Install gitleaks 8.30.1 as released, as Set up shows"; exit 1; }
grep -q -F ") release=$(sha256sum < "$gl" | cut -d ' ' -f 1);;" tools/gitleaks-staged.sh || { echo "The first gitleaks on your PATH, $gl, isn't the one CI runs (gitleaks 8.30.1 as released). Install that one as Set up shows, first on your PATH"; exit 1; }
scan() { out=$("$@" 2>&1) && rc=0 || rc=$?; printf '%s\n' "$out"; case $out in *"stderr is not empty"*) echo "::error::git printed an error (above), so gitleaks read nothing though it passed. Fix that and run it again"; return 1;; esac; return "$rc"; }
scan gitleaks git --redact --ignore-gitleaks-allow --gitleaks-ignore-path .git \
  "--log-opts=--full-history --all --text --diff-merges=separate --diff-filter=tuxdb --no-color --no-textconv --root --no-show-signature" .git
git --no-replace-objects cat-file --batch-all-objects --batch-check='%(objectname) %(objecttype)' > "$RUNNER_TEMP/all"
git init -q --template= "$RUNNER_TEMP/objects"
while read -r id type; do git --no-replace-objects cat-file "$type" "$id" > "$RUNNER_TEMP/objects/$id"; done < "$RUNNER_TEMP/all"
git -C "$RUNNER_TEMP/objects" -c core.attributesFile=/dev/null -c core.autocrlf=false add -A -f
git -C "$RUNNER_TEMP/objects" -c core.hooksPath=/dev/null -c commit.gpgsign=false -c user.name=ci -c user.email=ci@example.invalid commit -q -m objects
scan gitleaks git --redact --ignore-gitleaks-allow --gitleaks-ignore-path "$RUNNER_TEMP/objects/.git" "--log-opts=--all --text --diff-merges=separate --no-color --no-textconv --root --no-show-signature" "$RUNNER_TEMP/objects/.git"
git --no-replace-objects cat-file --batch-all-objects --batch-check='%(objecttype) %(objectsize) %(objectname)' > "$RUNNER_TEMP/sizes"
awk '$1 == "blob" && $2 < 1024 { print $3 }' "$RUNNER_TEMP/sizes" > "$RUNNER_TEMP/small"
git --no-replace-objects cat-file --batch < "$RUNNER_TEMP/small" > "$RUNNER_TEMP/small-blobs"
found=$(grep -a -c -E 'git-media|hawser|git-lfs' "$RUNNER_TEMP/small-blobs") || [ "$?" = 1 ]
test "$found" = 0 || { echo "::error::$found line(s) in files under 1024 bytes name Git LFS: a file may be kept in LFS, out of the history"; exit 1; }
)
```

Your own git settings for colour, text conversion, root commits, signatures, merges and
the template folder for new repositories don't change what these checks see. The commit
hook scans only your staged changes, as `git diff` shows them: it overrides your colour
settings, attributes file and big-file threshold, also when given as `git -c` for the
commit, and ignores a tree named in `GIT_ATTR_SOURCE`, but attributes you set in `.git/info/attributes`, or in a `.gitattributes` you
add (the tests refuse one), can still hide a change from it, though not from the block
above. gitleaks' rules are its own in both: they ignore `GITLEAKS_CONFIG` and
`GITLEAKS_CONFIG_TOML`, and the hook ignores a `.gitleaks.toml` in your checkout and
stops if there is a `.gitleaksignore` there. gitleaks stops reading at the first error git prints,
and passes all the same: older git doesn't know an option the block uses, and git refuses
a repository another user owns unless `safe.directory` names it in your git config (the
hook doesn't see `git -c`). So the block and the hook fail then, saying git printed an
error; fix what it shows and run them again.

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
