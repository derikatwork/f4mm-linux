#!/bin/sh
# Prints the path of the gitleaks CI runs, wherever it is on your PATH: the file
# in gitleaks' 8.30.1 release for your processor, known by its SHA-256
# (tar -xzOf <release file> gitleaks | sha256sum). The commit hook
# (tools/gitleaks-staged.sh) and CONTRIBUTING.md's secret-check block each run
# the file it prints, by that path (SEC-36). Another build, even of the same
# release, can find other secrets, and until 8.20.0 gitleaks scans the history
# there, not your staged changes (QA-41, SEC-29, SEC-30). CI's secret scan checks
# that both lines name the files it downloads and checks.
set -u
case $(uname -m) in
  x86_64) release=88f91962aa2f93ac6ab281d553b9e125f5197bbbce38f9f2437f7299c32e5509;;
  aarch64 | arm64) release=00e91bbe655bd7c47753e8cfe61cb76ea1a5d7e7702fe161ee40102b46b3823b;;
  *) echo "The commit hook and the secret-check block run gitleaks 8.30.1 as released for x86-64 and ARM64 PCs, and this one is $(uname -m)" >&2
     exit 1;;
esac
set -f
IFS=:
path=$PATH:  # so an empty last entry, which means this folder, isn't lost (QA-50)
for dir in $path; do
  file=${dir:-.}/gitleaks
  if [ -f "$file" ] && [ -x "$file" ] && sum=$(sha256sum < "$file") && [ "${sum%% *}" = "$release" ]; then
    printf '%s\n' "$file"
    exit 0
  fi
done
if first=$(command -v gitleaks); then
  echo "The first gitleaks on your PATH, $first, isn't the one CI runs (gitleaks 8.30.1 as released), and neither is any other there. Install that one as CONTRIBUTING.md shows, then try again" >&2
else
  echo "gitleaks isn't on your PATH. Install gitleaks 8.30.1 as released, as CONTRIBUTING.md shows, then try again" >&2
fi
exit 1
