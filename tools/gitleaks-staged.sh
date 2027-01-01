#!/bin/sh
# The commit hook's secret scan, which .pre-commit-config.yaml runs: gitleaks
# scans your staged changes, as `git diff --staged` shows them.
set -u

# It runs only the gitleaks CI runs: the file in gitleaks' 8.30.1 release for
# your processor, known by its SHA-256 (tar -xzOf <release file> gitleaks |
# sha256sum), wherever it is on your PATH. Another build, even of the same
# release, can find other secrets, and until 8.20.0 gitleaks scans the history
# here, not your staged changes (QA-41, SEC-29, SEC-30). CI's secret scan checks
# that both lines name the files it downloads and checks.
case $(uname -m) in
  x86_64) release=88f91962aa2f93ac6ab281d553b9e125f5197bbbce38f9f2437f7299c32e5509;;
  aarch64 | arm64) release=00e91bbe655bd7c47753e8cfe61cb76ea1a5d7e7702fe161ee40102b46b3823b;;
  *) echo "The commit hook runs gitleaks 8.30.1 as released for x86-64 and ARM64 PCs, and this one is $(uname -m)" >&2
     exit 1;;
esac
gitleaks=
set -f
ifs=$IFS
IFS=:
path=$PATH:  # so an empty last entry, which means this folder, isn't lost (QA-50)
for dir in $path; do
  file=${dir:-.}/gitleaks
  if [ -f "$file" ] && [ -x "$file" ] && sum=$(sha256sum < "$file") && [ "${sum%% *}" = "$release" ]; then
    gitleaks=$file
    break
  fi
done
IFS=$ifs
set +f
if [ -z "$gitleaks" ]; then
  if first=$(command -v gitleaks); then
    echo "The first gitleaks on your PATH, $first, isn't the one CI runs (gitleaks 8.30.1 as released), and neither is any other there. Install that one as CONTRIBUTING.md shows, then commit again" >&2
  else
    echo "gitleaks isn't on your PATH. Install gitleaks 8.30.1 as released, as CONTRIBUTING.md shows, then commit again" >&2
  fi
  exit 1
fi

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
# line git writes to stderr, and passes, so the hook fails then (SEC-26).
out=$(unset GIT_CONFIG_PARAMETERS GIT_ATTR_SOURCE; GIT_CONFIG_COUNT=3 GIT_CONFIG_KEY_0=color.diff GIT_CONFIG_VALUE_0=never GIT_CONFIG_KEY_1=core.attributesFile GIT_CONFIG_VALUE_1=/dev/null GIT_CONFIG_KEY_2=core.bigFileThreshold GIT_CONFIG_VALUE_2=512m "$gitleaks" git --pre-commit --staged --redact --no-banner --ignore-gitleaks-allow --config="$rules/rules.toml" 2>&1) && rc=0 || rc=$?
printf '%s\n' "$out"
case $out in
  *"stderr is not empty"*)
    echo "git printed an error (above), so gitleaks read nothing though it passed. Fix that and commit again" >&2
    exit 1;;
esac
exit "$rc"
