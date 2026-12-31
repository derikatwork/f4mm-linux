#!/bin/sh
# The commit hook's secret scan, which .pre-commit-config.yaml runs: gitleaks
# scans your staged changes, as `git diff --staged` shows them.
set -u

if ! command -v gitleaks >/dev/null 2>&1; then
  echo "gitleaks isn't on your PATH. Install gitleaks 8.20.0 or newer, as CONTRIBUTING.md shows" >&2
  exit 1
fi

# First check that this gitleaks scans staged changes at all (QA-41). Until
# 8.20.0, `gitleaks git --staged` scans the history instead and passes every
# staged secret, and what `gitleaks version` prints doesn't say which code a
# build runs. So stage a marker in a new repository with no history, take it
# out of the file itself, and scan with a config whose only rule finds the
# marker: only a scan of the staged changes finds it. The check runs without
# your git settings and variables, so they can't change its answer, and it
# can't reach your repository.
check=$(mktemp -d) || exit 1
trap 'rm -rf -- "$check"' EXIT
trap 'exit 1' HUP INT TERM
marker=bethmm-staged-scan-check
plain() { env -i PATH="$PATH" HOME="${HOME-/}" GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 "$@"; }
if ! { plain git init -q -b check --template= "$check/repo" &&
    printf '%s\n' "$marker" > "$check/repo/check.txt" &&
    plain git -C "$check/repo" add check.txt &&
    printf '%s\n' "not the marker" > "$check/repo/check.txt" &&
    printf '[[rules]]\nid = "staged-scan-check"\nregex = "%s"\n' "$marker" > "$check/rules.toml"; }; then
  echo "Couldn't set up the check of gitleaks in $check (above)" >&2
  exit 1
fi
(cd "$check/repo" && plain gitleaks git --pre-commit --staged --no-banner --exit-code 42 \
  --config "$check/rules.toml" . > "$check/output" 2>&1)
found=$?
if [ "$found" != 42 ]; then
  if [ "$found" = 0 ]; then
    echo "This gitleaks missed a test secret staged for it, so it would miss yours." >&2
  else
    cat "$check/output" >&2
    echo "This gitleaks failed a test scan of a staged secret (exit $found, above)." >&2
  fi
  printf 'Until 8.20.0, gitleaks scans the history here, not your staged changes ("gitleaks version" printed "%s"). Install gitleaks 8.20.0 or newer, as CONTRIBUTING.md shows\n' \
    "$(gitleaks version 2>&1)" >&2
  exit 1
fi

# git's command-line settings win over yours, so your colour settings, attributes
# file and big-file threshold (past which git shows a file as binary) can't hide a
# staged change from the scan. Settings given to `git -c ... commit` reach the hook
# in GIT_CONFIG_PARAMETERS and would win over these, so they are dropped. gitleaks
# stops reading at the first line git writes to stderr, and passes, so the hook
# fails then (SEC-26).
out=$(env -u GIT_CONFIG_PARAMETERS GIT_CONFIG_COUNT=3 GIT_CONFIG_KEY_0=color.diff GIT_CONFIG_VALUE_0=never GIT_CONFIG_KEY_1=core.attributesFile GIT_CONFIG_VALUE_1=/dev/null GIT_CONFIG_KEY_2=core.bigFileThreshold GIT_CONFIG_VALUE_2=512m gitleaks git --pre-commit --staged --redact --no-banner --ignore-gitleaks-allow 2>&1) && rc=0 || rc=$?
printf '%s\n' "$out"
case $out in
  *"stderr is not empty"*)
    echo "git printed an error (above), so gitleaks read nothing though it passed. Fix that and commit again" >&2
    exit 1;;
esac
exit "$rc"
