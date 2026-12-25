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


def _gitleaks_install_block() -> str:
    """The bracketed commands CONTRIBUTING.md gives for installing gitleaks."""
    text = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    block = re.search(r"^\(\n(.*?sha256sum -c -.*?)^\)$", text, re.MULTILINE | re.DOTALL)
    assert block, "the gitleaks install is no longer one bracketed block"
    return "(\n" + block[1] + ")\n"


@pytest.mark.skipif(not all(shutil.which(t) for t in ("bash", "sha256sum", "tar", "install", "mktemp")),
                    reason="needs bash and coreutils")
@pytest.mark.parametrize("checksum_matches", [False, True])
def test_ac2_the_gitleaks_install_stops_at_a_bad_checksum(tmp_path, checksum_matches):
    """The documented commands, run as written, with a stand-in for the download:
    a file that fails the checksum is never installed (SEC-15)."""
    import hashlib
    import io
    import os
    import tarfile

    tarball = tmp_path / "stand-in.tar.gz"
    with tarfile.open(tarball, "w:gz") as tf:
        script = b"#!/bin/sh\necho stand-in\n"
        info = tarfile.TarInfo("gitleaks")
        info.size, info.mode = len(script), 0o755
        tf.addfile(info, io.BytesIO(script))
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    curl = bin_dir / "curl"  # writes the stand-in where curl -O would write the download
    curl.write_text('#!/bin/sh\nfor last; do :; done\ncp "$STAND_IN" "${last##*/}"\n', encoding="utf-8")
    curl.chmod(0o755)
    block = _gitleaks_install_block()
    if checksum_matches:
        block = re.sub(r"[0-9a-f]{64}", hashlib.sha256(tarball.read_bytes()).hexdigest(), block)
    home = tmp_path / "home"
    home.mkdir()
    env = dict(os.environ, HOME=str(home), TMPDIR=str(tmp_path), STAND_IN=str(tarball),
               PATH=f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}")
    proc = subprocess.run(["bash", "-c", block], cwd=tmp_path, env=env, capture_output=True, text=True)
    installed = home / ".local" / "bin" / "gitleaks"
    if checksum_matches:
        assert proc.returncode == 0, proc.stderr
        assert installed.is_file() and os.access(installed, os.X_OK)
    else:
        assert proc.returncode != 0
        assert "FAILED" in proc.stdout + proc.stderr
        assert not installed.exists()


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


#: Any command that can install Python packages.
_PACKAGE_TOOL = re.compile(r"\b(?:pip[\d.]*|pipx|uvx?|ensurepip|easy_install|poetry|pdm|conda|mamba)\b")
#: The only lines in CI that may use one. Anything added to them could come unhashed from PyPI.
_ALLOWED_PACKAGE_LINES = re.compile(r"python -m pip install --require-hashes -r requirements/(?:ci|lint)\.txt"
                                    r"|python -m pip install --no-deps --no-build-isolation -e \."
                                    r"|python -m pip check")
#: The only actions CI may use, and the inputs each may be given (setup-python can install packages).
_ALLOWED_ACTIONS = {"actions/checkout": {"fetch-depth", "persist-credentials"},
                    "actions/setup-python": {"python-version"}}


def _ci_install_problems(workflow: dict) -> list[str]:
    """Each way CI could install a package that isn't hash-locked."""
    problems = []
    for scope in (workflow, *workflow["jobs"].values()):
        shell = scope.get("defaults", {}).get("run", {}).get("shell", "bash")
        if shell != "bash":
            problems.append(f"default shell {shell!r}")
    for name, job in workflow["jobs"].items():
        for step in job["steps"]:
            if "uses" in step:
                action = step["uses"].split("@")[0]
                inputs = set(step.get("with", {}))
                if action not in _ALLOWED_ACTIONS or inputs - _ALLOWED_ACTIONS[action]:
                    problems.append(f"{name}: {step['uses']} with {sorted(inputs)}")
            if "run" not in step:
                continue
            if step.get("shell", "bash") != "bash":  # another shell's commands aren't read here
                problems.append(f"{name}: a step run by {step['shell']!r}")
            for line in step["run"].replace("\\\n", " ").splitlines():
                line = line.strip()
                if _PACKAGE_TOOL.search(line) and not _ALLOWED_PACKAGE_LINES.fullmatch(line):
                    problems.append(f"{name}: {line}")
    return problems


def test_ac5_ci_installs_only_hash_locked_packages():
    """Every package CI installs comes from a hash-locked list, and the app's own
    install fetches nothing more (no build isolation, no deps)."""
    workflow = _workflow()
    assert _ci_install_problems(workflow) == []
    runs = "\n".join(_runs(job) for job in workflow["jobs"])
    assert "python -m pip install --require-hashes -r requirements/ci.txt" in runs
    assert "python -m pip install --no-deps --no-build-isolation -e ." in runs
    for lock in ("ci.txt", "lint.txt"):
        text = (ROOT / "requirements" / lock).read_text(encoding="utf-8")
        pins = re.findall(r"^([A-Za-z0-9_.-]+)==\S+ \\$", text, re.M)
        assert pins and len(re.findall(r"^    --hash=sha256:[0-9a-f]{64}", text, re.M)) >= len(pins), lock
    # The lock holds what the app and its test extras need.
    ci = (ROOT / "requirements" / "ci.txt").read_text(encoding="utf-8").lower()
    for name in ("pyyaml==", "pyside6-essentials==", "shiboken6==", "pytest==", "pytest-qt==", "setuptools=="):
        assert f"\n{name}" in ci, name


_MORE = "pytest-randomly"
_STEPS_ROUND_THE_LOCKS = {
    "an unlocked install": {"run": f"python -m pip install {_MORE}"},
    "a package after a lock": {"run": f"python -m pip install --require-hashes -r requirements/ci.txt {_MORE}"},
    "the app's flags on a package": {"run": f"python -m pip install --no-deps --no-build-isolation {_MORE}"},
    "the app with extras": {"run": "python -m pip install --no-deps --no-build-isolation -e .[gui]"},
    "pip3": {"run": f"pip3 install {_MORE}"},
    "two spaces": {"run": f"python -m pip  install {_MORE}"},
    "pip by its path": {"run": f'"$pythonLocation/bin/pip" install {_MORE}'},
    "an option before install": {"run": f"python -m pip --no-cache-dir install {_MORE}"},
    "uv": {"run": f"uv pip install {_MORE}"},
    "a continued line": {"run": f"python -m pip install \\\n  {_MORE}"},
    "another shell": {"shell": "python", "run": "import subprocess, sys\n"
                      f"subprocess.run([sys.executable, '-m', 'p' 'ip', 'install', '{_MORE}'])"},
    "an action that installs": {"uses": "pypa/gh-action-pip-audit@" + "0" * 40},
    "setup-python installing": {"uses": "actions/setup-python@" + "0" * 40, "with": {"pip-install": _MORE}},
}


@pytest.mark.parametrize("step", list(_STEPS_ROUND_THE_LOCKS), ids=list(_STEPS_ROUND_THE_LOCKS))
def test_ac5_every_way_round_the_locks_is_caught(step):
    """Ways a CI step could install a package that isn't hash-locked (SEC-16)."""
    workflow = _workflow()
    workflow["jobs"]["test"]["steps"].insert(-1, _STEPS_ROUND_THE_LOCKS[step])
    assert _ci_install_problems(workflow)


def test_ac5_another_default_shell_is_caught():
    workflow = _workflow()
    workflow["jobs"]["test"]["defaults"] = {"run": {"shell": "python"}}
    assert _ci_install_problems(workflow)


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
