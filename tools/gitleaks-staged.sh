#!/bin/sh
# The commit hook's secret scan, which .pre-commit-config.yaml runs: gitleaks
# scans your staged changes, as `git diff --staged` shows them.
set -u

# It runs only the gitleaks CI runs, which gitleaks-release.sh, beside this
# script, finds on your PATH and names; it says why when there is none.
case $0 in */*) here=${0%/*};; *) here=.;; esac
gitleaks=$(sh "$here/gitleaks-release.sh") || exit 1

# gitleaks always reads a .gitleaksignore in the folder it scans, which could
# pass a secret (QA-43). Its rules are its own: --config wins over
# GITLEAKS_CONFIG, GITLEAKS_CONFIG_TOML and a .gitleaks.toml here.
if [ -e .gitleaksignore ]; then
  echo "There is a .gitleaksignore in the top folder. gitleaks reads it, so it could hide a secret. Move it away, then commit again" >&2
  exit 1
fi
if ! rules=$(mktemp -d); then
  echo "Couldn't make a folder for gitleaks' rules (above): TMPDIR is \"${TMPDIR-}\"" >&2
  exit 1
fi
trap 'rm -rf -- "$rules"' EXIT
trap 'exit 1' HUP INT TERM
printf '[extend]\nuseDefault = true\n' > "$rules/rules.toml" || exit 1

# git's command-line settings win over yours, so your colour settings, attributes
# file and big-file threshold (past which git shows a file as binary) can't hide a
# staged change from the scan. Settings given to `git -c ... commit` reach the hook
# in GIT_CONFIG_PARAMETERS and would win over these, so they are dropped, and so is
# GIT_ATTR_SOURCE, which would take attributes from a tree you name. That happens in
# the command substitution's own shell, not with env, which would take a path to
# gitleaks holding = for a variable (SEC-34). gitleaks stops reading at the first
# line git writes to stderr, and passes, so the hook fails then (SEC-26). When
# gitleaks fails, its own lines say why.
out=$(unset GIT_CONFIG_PARAMETERS GIT_ATTR_SOURCE; GIT_CONFIG_COUNT=3 GIT_CONFIG_KEY_0=color.diff GIT_CONFIG_VALUE_0=never GIT_CONFIG_KEY_1=core.attributesFile GIT_CONFIG_VALUE_1=/dev/null GIT_CONFIG_KEY_2=core.bigFileThreshold GIT_CONFIG_VALUE_2=512m "$gitleaks" git --pre-commit --staged --redact --no-banner --ignore-gitleaks-allow --config="$rules/rules.toml" 2>&1) && rc=0 || rc=$?
printf '%s\n' "$out"
case $rc:$out in
  0:*"stderr is not empty"*)
    echo "git printed an error (above), so gitleaks read nothing though it passed. Fix that and commit again" >&2
    exit 1;;
esac
exit "$rc"
