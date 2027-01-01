#!/bin/sh
# The commit hook's secret scan, which .pre-commit-config.yaml runs: gitleaks
# scans your staged changes, as `git diff --staged` shows them. pre-commit
# builds the hook's own gitleaks, the release CI uses, and puts it first on
# the hook's PATH, so a gitleaks that your PATH or a version manager would
# pick isn't the one that runs (QA-41).
set -u

# The check and the scan run the same file, from the same folder and with the
# same variables (less git's own), so a version manager picks the same build.
if ! gitleaks=$(command -v gitleaks 2>/dev/null); then
  echo "gitleaks isn't on the hook's PATH. Run the hook through pre-commit, which builds its own, as CONTRIBUTING.md shows" >&2
  exit 1
fi

# gitleaks always reads a .gitleaksignore in the folder it scans, which could
# pass a secret (QA-43). Its rules come from --config, which wins over
# GITLEAKS_CONFIG, GITLEAKS_CONFIG_TOML and a .gitleaks.toml here.
if [ -e .gitleaksignore ]; then
  echo "There is a .gitleaksignore in the top folder. gitleaks reads it, so it could hide a secret. Move it away, then commit again" >&2
  exit 1
fi

# First check that this gitleaks scans staged changes at all. Until 8.20.0,
# `gitleaks git --staged` scans the history instead and passes every staged
# secret. So stage a marker in a new repository with no history, take it out
# of the file itself, and scan that repository with a config whose only rule
# finds the marker: only a scan of the staged changes finds it.
if ! check=$(mktemp -d); then
  echo "Couldn't make a folder for the check of gitleaks (above): TMPDIR is \"${TMPDIR-}\"" >&2
  exit 1
fi
case $check in /*) ;; *) check=$PWD/$check;; esac  # from a relative TMPDIR
trap 'rm -rf -- "$check"' EXIT
trap 'exit 1' HUP INT TERM
marker=bethmm-staged-scan-check
# Without git's variables, which would point at your repository (GIT_DIR,
# GIT_INDEX_FILE), and without your git settings and git's default attributes
# and ignore files, which could make a good gitleaks miss the marker (QA-44).
own() (
  for name in $(env | sed -n 's/^\(GIT_[A-Za-z0-9_]*\)=.*/\1/p'); do unset "$name"; done
  GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_COUNT=2 \
    GIT_CONFIG_KEY_0=core.attributesFile GIT_CONFIG_VALUE_0=/dev/null \
    GIT_CONFIG_KEY_1=core.excludesFile GIT_CONFIG_VALUE_1=/dev/null "$@"
)
if ! { own git init -q -b check --template= "$check/repo" &&
    printf '%s\n' "$marker" > "$check/repo/check.txt" &&
    own git -C "$check/repo" add check.txt &&
    printf '%s\n' "not the marker" > "$check/repo/check.txt" &&
    printf '[[rules]]\nid = "staged-scan-check"\nregex = "%s"\n' "$marker" > "$check/rules.toml" &&
    printf '[extend]\nuseDefault = true\n' > "$check/default.toml"; }; then
  echo "Couldn't set up the check of gitleaks in $check (above)" >&2
  exit 1
fi
own "$gitleaks" git --pre-commit --staged --no-banner --exit-code 42 --config "$check/rules.toml" \
  --gitleaks-ignore-path "$check" "$check/repo" > "$check/output" 2>&1
found=$?
if [ "$found" != 42 ]; then
  if [ "$found" = 0 ]; then
    echo "This gitleaks missed a test secret staged for it, so it would miss yours." >&2
  else
    cat "$check/output" >&2
    echo "This gitleaks failed a test scan of a staged secret (exit $found, above)." >&2
  fi
  printf 'Until 8.20.0, gitleaks scans the history here, not your staged changes ("gitleaks version" printed "%s"). Run the hook through pre-commit, which builds its own gitleaks, as CONTRIBUTING.md shows\n' \
    "$("$gitleaks" version 2>&1)" >&2
  exit 1
fi

# git's command-line settings win over yours, so your colour settings, attributes
# file and big-file threshold (past which git shows a file as binary) can't hide a
# staged change from the scan. Settings given to `git -c ... commit` reach the hook
# in GIT_CONFIG_PARAMETERS and would win over these, so they are dropped. The
# rules are gitleaks' own (default.toml), whatever is in the folder. gitleaks
# stops reading at the first line git writes to stderr, and passes, so the hook
# fails then (SEC-26).
out=$(env -u GIT_CONFIG_PARAMETERS GIT_CONFIG_COUNT=3 GIT_CONFIG_KEY_0=color.diff GIT_CONFIG_VALUE_0=never GIT_CONFIG_KEY_1=core.attributesFile GIT_CONFIG_VALUE_1=/dev/null GIT_CONFIG_KEY_2=core.bigFileThreshold GIT_CONFIG_VALUE_2=512m "$gitleaks" git --pre-commit --staged --redact --no-banner --ignore-gitleaks-allow --config "$check/default.toml" --gitleaks-ignore-path "$check" 2>&1) && rc=0 || rc=$?
printf '%s\n' "$out"
case $out in
  *"stderr is not empty"*)
    echo "git printed an error (above), so gitleaks read nothing though it passed. Fix that and commit again" >&2
    exit 1;;
esac
exit "$rc"
