"""The repository's own housekeeping: license, policies, CI and the asset record.

These tests keep the files that tell people how to use, report on and contribute
to the project from going missing or drifting apart. For example, CI, pre-commit
and CONTRIBUTING.md must name the same ruff version.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico", ".webp", ".bmp"}


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)


def _in_git_checkout() -> bool:
    return shutil.which("git") is not None and _git("rev-parse", "--git-dir").returncode == 0


needs_git = pytest.mark.skipif(not _in_git_checkout(), reason="not a git checkout")


def _workflow() -> dict:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


def _steps(job: str) -> list[dict]:
    return _workflow()["jobs"][job]["steps"]


def _runs(job: str) -> str:
    return "\n".join(step.get("run", "") for step in _steps(job))


def test_ac1_license_is_the_full_mit_text():
    text = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert text.startswith("MIT License\n")
    assert re.search(r"^Copyright \(c\) \d{4} \S", text, re.MULTILINE)
    for sentence in (
        "Permission is hereby granted, free of charge, to any person obtaining a copy",
        "The above copyright notice and this permission notice shall be included in all",
        'THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND',
    ):
        assert sentence in text


def test_ac2_contributing_shows_the_ci_checks():
    text = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    for command in (
        "ruff check bethmm tests tools",
        "shellcheck install.sh",
        "gitleaks git --redact .",
        "QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q",
        "pre-commit run --all-files",
    ):
        assert command in text, command
    assert "Conventional Commits" in text


def test_ac2_ruff_version_is_the_same_everywhere():
    """CI, pre-commit and CONTRIBUTING.md must lint with the same ruff."""
    in_ci = re.findall(r"^ruff==([\d.]+)", (ROOT / "requirements" / "lint.txt").read_text(encoding="utf-8"), re.M)
    in_contributing = re.findall(r"ruff==([\d.]+)", (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8"))
    hooks = yaml.safe_load((ROOT / ".pre-commit-config.yaml").read_text(encoding="utf-8"))
    in_pre_commit = [r["rev"].lstrip("v") for r in hooks["repos"] if r["repo"].endswith("/ruff-pre-commit")]
    assert len(set(in_ci + in_contributing + in_pre_commit)) == 1
    assert in_ci and in_contributing and in_pre_commit


def test_ac2_gitleaks_release_is_the_same_everywhere():
    """CONTRIBUTING.md installs the gitleaks release CI downloads, checked
    against the same checksum, so the documented commands keep working."""
    env = next(job["env"] for job in _workflow()["jobs"].values() if "GITLEAKS_VERSION" in job.get("env", {}))
    text = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    version, digest = env["GITLEAKS_VERSION"], env["GITLEAKS_SHA256"]
    assert f"releases/download/v{version}/gitleaks_{version}_linux_x64.tar.gz" in text
    assert f'echo "{digest}  gitleaks_{version}_linux_x64.tar.gz" | sha256sum -c -' in text
    assert "gitleaks 8.19 or newer" in text


def test_ac3_policies_have_real_reporting_instructions():
    security = (ROOT / "SECURITY.md").read_text(encoding="utf-8")
    assert "Report a vulnerability" in security
    assert "don't open a public issue" in security
    conduct = (ROOT / "CODE_OF_CONDUCT.md").read_text(encoding="utf-8")
    assert "Contributor Covenant" in conduct and "version 2.1" in conduct
    assert "Report a vulnerability" in conduct
    for text in (security, conduct):
        assert not re.search(r"\[INSERT|\bTODO\b|\bTBD\b|lorem ipsum", text, re.IGNORECASE)


@needs_git
@pytest.mark.parametrize("path", [".shop/private/redteam-WI-999-1.md", ".env", ".env.local", ".coverage"])
def test_ac4_private_and_local_files_are_ignored(path):
    assert _git("check-ignore", "-q", "--no-index", path).returncode == 0, path


@needs_git
def test_ac4_env_example_is_not_ignored():
    assert _git("check-ignore", "-q", "--no-index", ".env.example").returncode == 1


def test_ac5_ci_runs_lint_secret_scan_and_tests():
    workflow = _workflow()
    triggers = workflow.get("on") or workflow.get(True)  # YAML 1.1 reads a bare `on` as True
    assert "pull_request" in triggers and triggers["push"]["branches"] == ["main"]
    assert workflow["permissions"] == {"contents": "read"}
    assert "ruff check bethmm tests tools" in _runs("lint")
    assert "shellcheck install.sh" in _runs("lint")
    assert "sha256sum -c" in _runs("secrets")
    assert re.search(r"gitleaks\S*\s+git\b", _runs("secrets"))
    checkout = next(s for s in _steps("secrets") if s.get("uses", "").startswith("actions/checkout@"))
    assert checkout["with"]["fetch-depth"] == 0  # the whole history, not just the last commit
    test_job = workflow["jobs"]["test"]
    runners = {name: job["runs-on"] for name, job in workflow["jobs"].items()}
    assert runners == dict.fromkeys(runners, "ubuntu-24.04")  # AC-5 names the runner; "latest" moves
    assert test_job["strategy"]["matrix"]["python"] == ["3.11", "3.13"]
    assert "python -m pytest" in _runs("test")
    assert any(s.get("env", {}).get("QT_QPA_PLATFORM") == "offscreen" for s in test_job["steps"])


def test_ac5_ci_actions_are_pinned_to_commits():
    for job in _workflow()["jobs"]:
        for step in _steps(job):
            if "uses" in step:
                assert re.fullmatch(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}", step["uses"]), step["uses"]
                if step["uses"].startswith("actions/checkout@"):
                    assert step["with"]["persist-credentials"] is False


def test_ac5_ci_installs_only_hash_locked_packages():
    """Every pip install in CI takes its packages from a hash-locked list, and
    the app's own install fetches nothing more (no build isolation, no deps)."""
    installs = [line.strip() for job in _workflow()["jobs"] for line in _runs(job).splitlines()
                if "pip install" in line]
    assert installs
    for line in installs:  # these forms only: anything added to a line could come unhashed from PyPI
        assert (re.fullmatch(r"python -m pip install --require-hashes -r requirements/(ci|lint)\.txt", line)
                or line == "python -m pip install --no-deps --no-build-isolation -e ."), line
    for lock in ("ci.txt", "lint.txt"):
        text = (ROOT / "requirements" / lock).read_text(encoding="utf-8")
        pins = re.findall(r"^([A-Za-z0-9_.-]+)==\S+ \\$", text, re.M)
        assert pins and len(re.findall(r"^    --hash=sha256:[0-9a-f]{64}", text, re.M)) >= len(pins), lock
    # The lock holds what the app and its test extras need.
    ci = (ROOT / "requirements" / "ci.txt").read_text(encoding="utf-8").lower()
    for name in ("pyyaml==", "pyside6-essentials==", "shiboken6==", "pytest==", "pytest-qt==", "setuptools=="):
        assert f"\n{name}" in ci, name


def test_ac6_pre_commit_runs_the_same_checks():
    hooks = yaml.safe_load((ROOT / ".pre-commit-config.yaml").read_text(encoding="utf-8"))
    ids = {h["id"] for repo in hooks["repos"] for h in repo["hooks"]}
    assert {"ruff-check", "shellcheck", "gitleaks", "check-merge-conflict", "trailing-whitespace"} <= ids


def test_ac7_templates_ask_for_what_a_bug_report_needs():
    template = (ROOT / ".github" / "pull_request_template.md").read_text(encoding="utf-8")
    assert "## Checklist" in template and "CHANGELOG.md" in template and "ASSETS.md" in template
    form = yaml.safe_load((ROOT / ".github" / "ISSUE_TEMPLATE" / "bug_report.yml").read_text(encoding="utf-8"))
    ids = {field.get("id") for field in form["body"]}
    assert {"what-happened", "steps", "game", "lutris", "distro", "version"} <= ids
    config = yaml.safe_load((ROOT / ".github" / "ISSUE_TEMPLATE" / "config.yml").read_text(encoding="utf-8"))
    assert config["blank_issues_enabled"] is False
    assert any("security" in link["url"] for link in config["contact_links"])
    yaml.safe_load((ROOT / ".github" / "ISSUE_TEMPLATE" / "feature_request.yml").read_text(encoding="utf-8"))


def test_ac8_changelog_keeps_a_changelog():
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "Keep a Changelog" in text
    assert "## [Unreleased]" in text
    assert "## 0.1.0" in text


@needs_git
def test_ac8_every_image_is_in_the_asset_record():
    listed = _git("ls-files", "--cached", "--others", "--exclude-standard").stdout.splitlines()
    images = [p for p in listed if Path(p).suffix.lower() in IMAGE_SUFFIXES and (ROOT / p).exists()]
    assert images, "expected the app icon and the README screenshots"
    record = (ROOT / "ASSETS.md").read_text(encoding="utf-8")
    rows = {m.group(1) for m in re.finditer(r"^\| `([^`]+)` \|.*\|\s*(\S[^|]*?)\s*\|$", record, re.MULTILINE)}
    assert sorted(set(images) - rows) == []
