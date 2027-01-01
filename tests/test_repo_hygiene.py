"""The repository's own housekeeping: license, policies, CI and the asset record.

These tests keep the files that tell people how to use, report on and contribute
to the project from going missing or drifting apart. For example, CI, pre-commit
and CONTRIBUTING.md must name the same ruff version.
"""

from __future__ import annotations

import copy
import hashlib
import os
import re
import secrets
import shlex
import shutil
import string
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


class _UniqueKeyLoader(yaml.SafeLoader):
    """Refuses a key given twice in one mapping. PyYAML keeps the last one, and
    a reader that kept the first would run something the tests never saw."""

    def construct_mapping(self, node, deep=False):
        self.flatten_mapping(node)
        keys = [self.construct_object(key, deep=deep) for key, _ in node.value]
        twice = sorted({str(key) for key in keys if keys.count(key) > 1})
        if twice:
            raise yaml.constructor.ConstructorError(None, None, f"keys given twice: {twice}", node.start_mark)
        return super().construct_mapping(node, deep)


def _workflow() -> dict:
    return yaml.load(WORKFLOW.read_text(encoding="utf-8"), Loader=_UniqueKeyLoader)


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
    text = re.sub(r"[ \t]*\\\n[ \t]*", " ", (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8"))
    for command in (
        "ruff check bethmm tests tools",
        "shellcheck install.sh tools/gitleaks-staged.sh tools/gitleaks-release.sh",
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
    env = _workflow()["jobs"]["secrets"]["env"]  # the only place CI may set them (QA-20)
    text = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    version, digest = env["GITLEAKS_VERSION"], env["GITLEAKS_SHA256"]
    assert f"releases/download/v{version}/gitleaks_{version}_linux_x64.tar.gz" in text
    assert f'echo "{digest}  gitleaks_{version}_linux_x64.tar.gz" | sha256sum -c -' in text
    assert "the\ngitleaks release CI uses (below)" in text
    # the ARM64 form: the same three names with arm64, and CI's ARM64 checksum (SEC-33)
    assert text.count(f"gitleaks_{version}_linux_x64.tar.gz") == 3 and "put\n`arm64` for `x64`" in text
    assert f"the checksum\n`{env['GITLEAKS_SHA256_ARM64']}` for the one shown" in text
    # the hook and the block run only the release's files, by their SHA-256, and CI
    # checks that both are the files it downloads and checks (QA-41, SEC-29, SEC-30, SEC-33)
    script = _RELEASE_SCRIPT.read_text(encoding="utf-8")
    assert re.findall(r"^  (.*?)\) release=[0-9a-f]{64};;$", script, re.MULTILINE) == ["x86_64", "aarch64 | arm64"]
    assert script.count(f"gitleaks {version} as released") == 3
    assert _run_lines(_steps("secrets")[1]["run"])[4:] == list(_CI_HOOK_RELEASE)
    hooks = yaml.safe_load((ROOT / ".pre-commit-config.yaml").read_text(encoding="utf-8"))
    scans = [h for repo in hooks["repos"] for h in repo["hooks"] if h["id"] == "gitleaks"]
    assert [(h["language"], h.get("additional_dependencies")) for h in scans] == [("system", None)]
    assert "8.19" not in (ROOT / ".pre-commit-config.yaml").read_text(encoding="utf-8")


def test_ac2_contributing_runs_the_secret_checks_as_ci_does():
    """CONTRIBUTING.md gives CI's secret checks as one block, line for line,
    with the release the hook's script finds and without the banner, so it
    can't leave one out or run one differently (QA-33)."""
    text = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    header = ["(", "set -e", "RUNNER_TEMP=$(mktemp -d)",
              "unset GITLEAKS_CONFIG GITLEAKS_CONFIG_TOML",  # those would choose gitleaks' rules (QA-43)
              *_BLOCK_RELEASE_CHECK]  # and it runs the release the hook's script finds (SEC-36)
    block = re.findall("^" + re.escape("\n".join(header) + "\n") + r"(.*?)^\)$", text, re.MULTILINE | re.DOTALL)
    assert len(block) == 1, "the secret checks are no longer one bracketed block"
    in_ci = [line.replace('"$RUNNER_TEMP/gitleaks"', '"$gl"').replace(" --no-banner", "")
             for step in _steps("secrets")[2:] for line in _run_lines(step["run"])]
    in_ci = [line for i, line in enumerate(in_ci) if line != _SCAN_GUARD or _SCAN_GUARD not in in_ci[:i]]  # once
    assert _run_lines(block[0]) == in_ci
    assert in_ci == [line.replace('"$RUNNER_TEMP/gitleaks"', '"$gl"').replace(" --no-banner", "")
                     for line in [_SCAN_GUARD, _CI_SECRET_SCAN, *_CI_OBJECT_SCAN, *_CI_LFS_CHECK]]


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
    _check_ac5(_workflow())


def _check_ac5(workflow: dict) -> None:
    # Every push to main and every pull request, with no filter that could
    # leave one out (QA-24). YAML 1.1 reads a bare `on` as True.
    assert {key: workflow[key] for key in ("on", True) if key in workflow} == {
        True: {"push": {"branches": ["main"]}, "pull_request": None, "workflow_dispatch": None}}
    assert workflow["permissions"] == {"contents": "read"}
    # A newer run replaces an older one only on a pull request: every push to main is checked.
    assert workflow["concurrency"] == {"group": "ci-${{ github.ref }}",
                                       "cancel-in-progress": "${{ github.event_name == 'pull_request' }}"}
    assert "ruff check bethmm tests tools" in _runs("lint")
    assert "shellcheck install.sh tools/gitleaks-staged.sh tools/gitleaks-release.sh" in _runs("lint")
    assert "sha256sum -c" in _runs("secrets")
    assert re.search(r"gitleaks\S*\s+git\b", _runs("secrets"))
    checkout = next(s for s in _steps("secrets") if s.get("uses", "").startswith("actions/checkout@"))
    depth = checkout["with"]["fetch-depth"]
    assert depth == 0 and type(depth) is int  # the whole history, not just the last commit (False == 0 too)
    test_job = workflow["jobs"]["test"]
    runners = {name: job["runs-on"] for name, job in workflow["jobs"].items()}
    assert runners == dict.fromkeys(runners, "ubuntu-24.04")  # AC-5 names the runner; "latest" moves
    # Both Pythons, each test leg on its own, with no leg added or left out (QA-25).
    assert test_job["strategy"] == {"fail-fast": False, "matrix": {"python": ["3.11", "3.13"]}}
    setups = [step for step in test_job["steps"] if step.get("uses", "").startswith("actions/setup-python@")]
    assert [step["with"] for step in setups] == [{"python-version": "${{ matrix.python }}"}]
    assert "python -m pytest" in _runs("test")
    assert any(s.get("env", {}).get("QT_QPA_PLATFORM") == "offscreen" for s in test_job["steps"])


def _triggers(workflow: dict) -> dict:
    return workflow[True]


def _test_strategy(workflow: dict) -> dict:
    return workflow["jobs"]["test"]["strategy"]


def _uses(workflow: dict, job: str, action: str) -> dict:
    return next(step for step in workflow["jobs"][job]["steps"] if step.get("uses", "").startswith(action))


_AC5_CHANGES = {  # each would keep CI from checking a push, a pull request or a Python
    "push filtered by path": lambda w: _triggers(w)["push"].update({"paths-ignore": ["**"]}),
    "pull requests filtered by path": lambda w: _triggers(w).update({"pull_request": {"paths": ["docs/**"]}}),
    "pull requests filtered by type": lambda w: _triggers(w).update({"pull_request": {"types": ["closed"]}}),
    "pull_request_target added": lambda w: _triggers(w).update({"pull_request_target": None}),
    "every leg on 3.13": lambda w: _uses(w, "test", "actions/setup-python@")["with"].update(
        {"python-version": "3.13"}),
    "3.11 left out": lambda w: _test_strategy(w)["matrix"].update({"exclude": [{"python": "3.11"}]}),
    "a leg added": lambda w: _test_strategy(w)["matrix"].update({"include": [{"python": "3.12"}]}),
    "pushes to main cancelling each other": lambda w: w["concurrency"].update({"cancel-in-progress": True}),
    "a second setup-python": lambda w: w["jobs"]["test"]["steps"].insert(
        2, copy.deepcopy(_uses(w, "test", "actions/setup-python@"))),
}


@pytest.mark.parametrize("change", list(_AC5_CHANGES), ids=list(_AC5_CHANGES))
def test_ac5_every_change_that_skips_a_trigger_or_a_python_is_caught(change):
    workflow = _workflow()
    _AC5_CHANGES[change](workflow)
    with pytest.raises(AssertionError):
        _check_ac5(workflow)


#: What gitleaks reads by itself from the folder it scans and the folder it
#: runs in (QA-26): a .gitleaks.toml replaces its rules (one without
#: useDefault has none), a .gitleaksignore lists findings to pass, and a line
#: with the marker below is skipped. CI's scan reads none of them, as it scans
#: .git and ignores the marker, but the pre-commit hook scans the checkout.
#: gitleaks' other sources are a flag, which neither gives, and two variables,
#: which _CI_ENV doesn't allow.
_GITLEAKS_OWN_FILES = {".gitleaks.toml", ".gitleaksignore"}
_GITLEAKS_SKIP_MARK = "gitleaks" + ":allow"  # in two parts, so this file doesn't hold it


@needs_git
def test_ac5_nothing_in_the_tree_changes_what_the_secret_scan_looks_for():
    listed = _git("ls-files", "--cached", "--others", "--exclude-standard").stdout.splitlines()
    assert [path for path in listed if path.rsplit("/", 1)[-1].lower() in _GITLEAKS_OWN_FILES] == []
    marked = _git("grep", "-l", "-i", "-I", "-F", "--untracked", _GITLEAKS_SKIP_MARK)
    assert (marked.returncode, marked.stdout) == (1, ""), marked.stderr  # 1: found nowhere


def test_ac5_ci_actions_are_pinned_to_commits():
    checkouts = 0
    for job in _workflow()["jobs"]:
        for step in _steps(job):
            if "uses" in step:
                assert re.fullmatch(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}", step["uses"]), step["uses"]
                if step["uses"].startswith("actions/checkout@"):
                    assert step["with"]["persist-credentials"] is False
                    checkouts += 1
    # The YAML reader here takes off and no for false too, but GitHub reads
    # them as words, so the file itself must say false, in any style.
    values = re.findall(r"persist-credentials[\"']?\s*:\s*([^\s,}]*)", WORKFLOW.read_text(encoding="utf-8"))
    assert values == ["false"] * checkouts


#: What each CI job does, step by step and in order: an action, by its name, or
#: a step's commands, word for word (continued lines joined). A list of install
#: commands to refuse missed pip3, pip by its path and options before
#: "install" (SEC-16), then pip's own environment variables (QA-19), so CI may
#: do only what is listed here, and a new command needs a line here too. The
#: order counts (QA-23): a checksum checked after the file has run, or a second
#: download after the check, would still be lines from this list.
#: CI's secret checks, which CONTRIBUTING.md shows too (QA-33): the scans of every commit's changes,
#: and of every object the history holds, each as one file that gitleaks reads whole (QA-26, SEC-21,
#: QA-28), and the check that no file is kept in Git LFS, where neither scan sees it (SEC-21).
_CI_LFS_CHECK = [
    'git --no-replace-objects cat-file --batch-all-objects --batch-check=\'%(objecttype) %(objectsize) %(objectname)\' > "$RUNNER_TEMP/sizes"',
    'awk \'$1 == "blob" && $2 < 1024 { print $3 }\' "$RUNNER_TEMP/sizes" > "$RUNNER_TEMP/small"',
    'git --no-replace-objects cat-file --batch < "$RUNNER_TEMP/small" > "$RUNNER_TEMP/small-blobs"',
    'found=$(grep -a -c -E \'git-media|hawser|git-lfs\' "$RUNNER_TEMP/small-blobs") || [ "$?" = 1 ]',
    'test "$found" = 0 || { echo "::error::$found line(s) in files under 1024 bytes name Git LFS: a file may be kept in LFS, out of the history"; exit 1; }',
]
_CI_OBJECT_SCAN = [
    'git --no-replace-objects cat-file --batch-all-objects --batch-check=\'%(objectname) %(objecttype)\' > "$RUNNER_TEMP/all"',
    'git init -q --template= "$RUNNER_TEMP/objects"',
    'while read -r id type; do git --no-replace-objects cat-file "$type" "$id" > "$RUNNER_TEMP/objects/$id"; done < "$RUNNER_TEMP/all"',
    'git -C "$RUNNER_TEMP/objects" -c core.attributesFile=/dev/null -c core.autocrlf=false add -A -f',
    'git -C "$RUNNER_TEMP/objects" -c core.hooksPath=/dev/null -c commit.gpgsign=false -c user.name=ci -c user.email=ci@example.invalid commit -q -m objects',
    'scan "$RUNNER_TEMP/gitleaks" git --redact --no-banner --ignore-gitleaks-allow --gitleaks-ignore-path "$RUNNER_TEMP/objects/.git" "--log-opts=--all --text --diff-merges=separate --no-color --no-textconv --root --no-show-signature" "$RUNNER_TEMP/objects/.git"',
]
#: gitleaks stops reading at the first line git writes to stderr and passes all
#: the same, so each scan runs through this, which fails then (SEC-26). When
#: gitleaks fails, its own lines say why.
_SCAN_GUARD = ('''scan() { out=$("$@" 2>&1) && rc=0 || rc=$?; printf '%s\\n' "$out"; case $rc:$out in 0:*"stderr is not empty"*) '''
               '''echo "::error::git printed an error (above), so gitleaks read nothing though it passed. Fix that and run '''
               '''it again"; return 1;; esac; return "$rc"; }''')
_CI_SECRET_SCAN = 'scan "$RUNNER_TEMP/gitleaks" git --redact --no-banner --ignore-gitleaks-allow --gitleaks-ignore-path .git "--log-opts=--full-history --all --text --diff-merges=separate --diff-filter=tuxdb --no-color --no-textconv --root --no-show-signature" .git'

#: The commit hook runs only the gitleaks files CI downloads and checks, so CI
#: fails when the script that finds them doesn't name each one's SHA-256, on a
#: line of its own (SEC-30, SEC-33). The ARM64 archive is downloaded for this only.
_CI_HOOK_RELEASE = (
    '''grep -q -x -F "  x86_64) release=$(sha256sum < gitleaks | cut -d ' ' -f 1);;" '''
    '''"$GITHUB_WORKSPACE/tools/gitleaks-release.sh" || { echo "::error::tools/gitleaks-release.sh doesn't name the '''
    '''x86-64 release's SHA-256, so the commit hook would refuse it"; exit 1; }''',
    'curl -sSLf -o gitleaks-arm64.tar.gz "https://github.com/gitleaks/gitleaks/releases/download/v${GITLEAKS_VERSION}/'
    'gitleaks_${GITLEAKS_VERSION}_linux_arm64.tar.gz"',
    'echo "${GITLEAKS_SHA256_ARM64}  gitleaks-arm64.tar.gz" | sha256sum -c -',
    '''grep -q -x -F "  aarch64 | arm64) release=$(tar -xzOf gitleaks-arm64.tar.gz gitleaks | sha256sum | '''
    '''cut -d ' ' -f 1);;" "$GITHUB_WORKSPACE/tools/gitleaks-release.sh" || { echo "::error::tools/gitleaks-release.sh '''
    '''doesn't name the ARM64 release's SHA-256, so the commit hook would refuse it"; exit 1; }''',
)
#: CONTRIBUTING.md's block finds the release with the hook's own script and
#: runs that file (SEC-36), pasted from the top folder, which holds it (SEC-37).
_BLOCK_RELEASE_CHECK = (
    '''[ -f tools/gitleaks-release.sh ] || { echo "Paste this block from the top folder of your checkout, which '''
    '''holds tools/gitleaks-release.sh"; exit 1; }''',
    'gl=$(sh tools/gitleaks-release.sh) || exit 1',
)

_CI_JOBS = {
    "lint": [
        "actions/checkout",
        "actions/setup-python",
        ["python -m pip install --require-hashes -r requirements/lint.txt"],
        ["ruff check bethmm tests tools"],
        ["shellcheck install.sh tools/gitleaks-staged.sh tools/gitleaks-release.sh"],
    ],
    "secrets": [
        "actions/checkout",
        [
            'cd "$RUNNER_TEMP"',
            'curl -sSLf -o gitleaks.tar.gz "https://github.com/gitleaks/gitleaks/releases/download/v${GITLEAKS_VERSION}/'
            'gitleaks_${GITLEAKS_VERSION}_linux_x64.tar.gz"',
            'echo "${GITLEAKS_SHA256}  gitleaks.tar.gz" | sha256sum -c -',
            "tar -xzf gitleaks.tar.gz gitleaks",
            *_CI_HOOK_RELEASE,
        ],
        [_SCAN_GUARD, _CI_SECRET_SCAN],
        [_SCAN_GUARD, *_CI_OBJECT_SCAN],
        _CI_LFS_CHECK,
    ],
    "test": [
        "actions/checkout",
        "actions/setup-python",
        [
            "sudo apt-get update",
            "sudo apt-get install -y --no-install-recommends 7zip libarchive-tools libegl1 libgl1 libxkbcommon0 "
            "libxkbcommon-x11-0 libfontconfig1 libdbus-1-3 libglib2.0-0t64",
        ],
        [
            "python -m pip install --require-hashes -r requirements/ci.txt",
            "python -m pip install --no-deps --no-build-isolation -e .",
            "python -m pip check",
        ],
        ["python -m pytest -q"],
    ],
}
#: Each line CI may run, wherever it is.
_CI_RUN_LINES = {line for steps in _CI_JOBS.values() for step in steps if isinstance(step, list) for line in step}
#: The only environment variables CI sets, where it sets each, and what each may
#: hold. pip, uv and Python read their own, and the secret scan runs whatever
#: the gitleaks values download, so a step can't point them elsewhere (QA-20).
_CI_ENV = {
    "job secrets": {"GITLEAKS_VERSION": r"\d+\.\d+\.\d+", "GITLEAKS_SHA256": r"[0-9a-f]{64}",
                    "GITLEAKS_SHA256_ARM64": r"[0-9a-f]{64}"},
    "steps of test": {"QT_QPA_PLATFORM": "offscreen"},
}


def _env_problems(where: str, env: dict, allowed: dict) -> list[str]:
    return [f"{where}: sets {key}={value!r}" for key, value in env.items()
            if key not in allowed or not re.fullmatch(allowed[key], str(value))]
#: The only actions CI may use, and the inputs each may be given (setup-python can install packages).
_ALLOWED_ACTIONS = {"actions/checkout": {"fetch-depth", "persist-credentials"},
                    "actions/setup-python": {"python-version"}}
#: The settings a job and a step may have. Others change where or how steps run
#: (a container, another workflow, a working directory).
_WORKFLOW_KEYS = {"name", True, "on", "permissions", "concurrency", "jobs", "env", "defaults"}  # YAML reads on as True
_JOB_KEYS = {"name", "runs-on", "timeout-minutes", "strategy", "env", "steps"}
_STEP_KEYS = {"name", "uses", "with", "run", "env", "shell"}


def _ci_install_problems(workflow: dict) -> list[str]:
    """Each way CI could install a package that isn't hash-locked: anything it
    runs, sets or uses that isn't listed above."""
    problems = [f"workflow setting {key!r}" for key in set(workflow) - _WORKFLOW_KEYS]
    defaults = workflow.get("defaults", {})
    problems += [f"default {key!r}" for key in set(defaults) - {"run"}]
    problems += [f"default run setting {key!r}" for key in set(defaults.get("run", {})) - {"shell"}]
    for scope, where in [(workflow, "workflow"), *((job, name) for name, job in workflow["jobs"].items())]:
        shell = scope.get("defaults", {}).get("run", {}).get("shell", "bash")
        if shell != "bash":
            problems.append(f"{where}: default shell {shell!r}")
        problems += _env_problems(where, scope.get("env", {}), _CI_ENV.get(f"job {where}", {}) if scope is not workflow else {})
    for name, job in workflow["jobs"].items():
        problems += [f"{name}: job setting {key!r}" for key in set(job) - _JOB_KEYS]
        for step in job.get("steps", []):
            problems += [f"{name}: step setting {key!r}" for key in set(step) - _STEP_KEYS]
            problems += _env_problems(f"{name}: a step", step.get("env", {}), _CI_ENV.get(f"steps of {name}", {}))
            if "uses" in step:
                action = step["uses"].split("@")[0]
                inputs = set(step.get("with", {}))
                if action not in _ALLOWED_ACTIONS or inputs - _ALLOWED_ACTIONS[action]:
                    problems.append(f"{name}: {step['uses']} with {sorted(inputs)}")
            if "run" not in step:
                continue
            if step.get("shell", "bash") != "bash":  # another shell's commands aren't read here
                problems.append(f"{name}: a step run by {step['shell']!r}")
            problems += [f"{name}: runs {line!r}" for line in _run_lines(step["run"]) if line not in _CI_RUN_LINES]
    return problems


def _run_lines(run: str) -> list[str]:
    """A step's commands as bash reads them: continued lines joined, and only
    spaces and tabs dropped (strip() would also drop a no-break space)."""
    lines = (line.strip(" \t") for line in re.sub(r"[ \t]*\\\n[ \t]*", " ", run).split("\n"))
    return [line for line in lines if line]


def _ci_outline(workflow: dict) -> dict:
    """Each job's steps in order: an action's name, or a step's commands."""
    return {name: [step["uses"].split("@")[0] if "uses" in step else _run_lines(step.get("run", ""))
                   for step in job.get("steps", [])]
            for name, job in workflow["jobs"].items()}


def _other_workflows(folder: Path) -> list[str]:
    """Workflow files other than ci.yml, which these tests don't read."""
    return sorted(p.name for p in folder.iterdir() if p.name != "ci.yml")


def test_ac5_ci_is_the_only_workflow(tmp_path):
    """Every check here reads ci.yml: another workflow file would run unchecked (SEC-17)."""
    assert _other_workflows(WORKFLOW.parent) == []
    (tmp_path / "ci.yml").write_text("", encoding="utf-8")
    (tmp_path / "release.yml").write_text("", encoding="utf-8")
    assert _other_workflows(tmp_path) == ["release.yml"]


def test_ac5_ci_is_plain_ascii():
    """A character a reviewer can't see, such as a no-break space, can't hide in ci.yml (SEC-17)."""
    text = WORKFLOW.read_text(encoding="utf-8")
    assert [c for c in text if not (c == "\n" or " " <= c <= "~")] == []


def test_ac5_ci_does_what_the_test_lists_in_that_order():
    assert _ci_outline(_workflow()) == _CI_JOBS


def _move(workflow: dict, line: str, to_job: str, to_step: int, at: int | None = None) -> None:
    """Move the first command that contains line to another place in CI."""
    for job in workflow["jobs"].values():
        for step in job["steps"]:
            lines = _run_lines(step.get("run", ""))
            found = [i for i, text in enumerate(lines) if line in text]
            if found:
                text = lines.pop(found[0])
                step["run"] = "\n".join(lines)
                target = workflow["jobs"][to_job]["steps"][to_step]
                into = _run_lines(target["run"])
                into.insert(len(into) if at is None else at, text)
                target["run"] = "\n".join(into)
                return
    raise AssertionError(line)


_ORDER_CHANGES = {
    "the checksum checked after the scan": lambda w: _move(w, "sha256sum -c -", "secrets", 2),
    "the scan before the checksum": lambda w: _move(w, "gitleaks\" git", "secrets", 1, 2),
    "a second download after the checksum": lambda w: _step(w, "secrets", "curl").update(
        run=_step(w, "secrets", "curl")["run"].replace("tar -xzf", 'curl -sSLf -o gitleaks.tar.gz "https://github.com/'
            'gitleaks/gitleaks/releases/download/v${GITLEAKS_VERSION}/gitleaks_${GITLEAKS_VERSION}_linux_x64.tar.gz"\n'
            "tar -xzf")),
    "the app installed before its locked tools": lambda w: _move(w, "--no-deps", "test", 3, 0),
    "a line moved to another job": lambda w: _move(w, "pip check", "lint", 2),
    "two steps swapped": lambda w: w["jobs"]["lint"]["steps"].reverse(),
}


@pytest.mark.parametrize("change", list(_ORDER_CHANGES), ids=list(_ORDER_CHANGES))
def test_ac5_every_change_of_order_is_caught(change):
    """Each change keeps CI to lines the test allows, so only the order shows it (QA-23)."""
    workflow = _workflow()
    _ORDER_CHANGES[change](workflow)
    assert _ci_install_problems(workflow) == []
    assert _ci_outline(workflow) != _CI_JOBS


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
    "pip's own settings": {"env": {"PIP_REQUIREMENT": "requirements/extra.txt"},
                           "run": "python -m pip install --no-deps --no-build-isolation -e ."},
    "pip's settings for later steps": {"run": 'echo "PIP_REQUIREMENT=requirements/extra.txt" >> "$GITHUB_ENV"'},
    "a setting set in the shell": {"run": "export PIP_REQUIREMENT=requirements/extra.txt"},
    "another working directory": {"working-directory": "vendor",
                                  "run": "python -m pip install --no-deps --no-build-isolation -e ."},
    "a no-break space": {"run": "python -m pip install --no-deps --no-build-isolation -e .\u00a0"},
    "a no-break space before a line break": {"run": "python -m pip install --no-deps --no-build-isolation -e .\u00a0\\\n"},
}


@pytest.mark.parametrize("step", list(_STEPS_ROUND_THE_LOCKS), ids=list(_STEPS_ROUND_THE_LOCKS))
def test_ac5_every_way_round_the_locks_is_caught(step):
    """Ways a CI step could install a package that isn't hash-locked (SEC-16, QA-19)."""
    workflow = _workflow()
    workflow["jobs"]["test"]["steps"].insert(-1, _STEPS_ROUND_THE_LOCKS[step])
    assert _ci_install_problems(workflow)


_JOBS_ROUND_THE_LOCKS = {
    "another default shell": lambda w: w["jobs"]["test"].update(defaults={"run": {"shell": "python"}}),
    "a default shell for the workflow": lambda w: w.update(defaults={"run": {"shell": "python"}}),
    "pip's settings for a job": lambda w: w["jobs"]["test"].update(env={"PIP_EDITABLE": "vendor/pkg"}),
    "pip's settings for the workflow": lambda w: w.update(env={"PIP_REQUIREMENT": "requirements/extra.txt"}),
    "Python's settings": lambda w: w["jobs"]["test"].update(env={"PYTHONPATH": "vendor"}),
    "a container": lambda w: w["jobs"]["test"].update(container="python:3.13"),
    "another workflow": lambda w: w["jobs"].update(more={"uses": "./.github/workflows/more.yml"}),
    "a working directory for the workflow": lambda w: w.update(defaults={"run": {"working-directory": "vendor"}}),
    "a new workflow setting": lambda w: w.update({"run-name": "x"}),
    "another kind of default": lambda w: w.update(defaults={"run": {"shell": "bash"}, "other": {}}),
    "another gitleaks release for the install step": lambda w: _step(w, "secrets", "curl").update(
        env={"GITLEAKS_VERSION": "8.19.1", "GITLEAKS_SHA256": "0" * 64}),
    "another repository's file as the gitleaks release": lambda w: w["jobs"]["secrets"]["env"].update(
        GITLEAKS_VERSION="1/../../../../../rhysd/actionlint/releases/download/v1.7.12/actionlint_1.7.12_linux_amd64.tar.gz#"),
    "a gitleaks checksum that isn't one": lambda w: w["jobs"]["secrets"]["env"].update(GITLEAKS_SHA256="x"),
    "the gitleaks values for the workflow": lambda w: w.update(env={"GITLEAKS_VERSION": "8.30.1"}),
    "the gitleaks values for another job": lambda w: w["jobs"]["test"].update(env={"GITLEAKS_SHA256": "0" * 64}),
    "another display for the tests": lambda w: _step(w, "test", "pytest").update(env={"QT_QPA_PLATFORM": "xcb"}),
}


def _step(workflow: dict, job: str, runs: str) -> dict:
    return next(step for step in workflow["jobs"][job]["steps"] if runs in step.get("run", ""))


@pytest.mark.parametrize("change", list(_JOBS_ROUND_THE_LOCKS), ids=list(_JOBS_ROUND_THE_LOCKS))
def test_ac5_every_job_setting_round_the_locks_is_caught(change):
    """Job and workflow settings that could change what CI's installs fetch (QA-19, SEC-17, QA-20)."""
    workflow = _workflow()
    _JOBS_ROUND_THE_LOCKS[change](workflow)
    assert _ci_install_problems(workflow)


@pytest.mark.parametrize("twice", ["run", "env"])
def test_ac5_a_key_given_twice_in_ci_yml_is_refused(twice):
    """PyYAML would keep the second run: line (or env:) of a step, and another
    reader might run the first (QA-20)."""
    text = WORKFLOW.read_text(encoding="utf-8")
    step = "      - name: Tests (the desktop app's tests run offscreen)\n"
    assert step in text
    with pytest.raises(yaml.constructor.ConstructorError, match=f"keys given twice: \\['{twice}'\\]"):
        yaml.load(text.replace(step, f"{step}        {twice}: x\n"), Loader=_UniqueKeyLoader)
    assert yaml.load(text, Loader=_UniqueKeyLoader) == yaml.safe_load(text)


def test_ac6_pre_commit_runs_the_same_checks():
    hooks = yaml.safe_load((ROOT / ".pre-commit-config.yaml").read_text(encoding="utf-8"))
    ids = {h["id"] for repo in hooks["repos"] for h in repo["hooks"]}
    assert {"ruff-check", "shellcheck", "gitleaks", "check-merge-conflict", "trailing-whitespace"} <= ids
    # the whole hook, and no setting above it, so no stage, type or file filter
    # can keep it from a commit (SEC-38); always_run: pre-commit skips a hook when
    # no regular file is staged (SEC-35)
    assert set(hooks) == {"repos"}
    scans = [h for repo in hooks["repos"] for h in repo["hooks"] if h["id"] == "gitleaks"]
    assert scans == [{"id": "gitleaks", "name": "gitleaks (secret scan of the staged changes)", "entry": _HOOK_ENTRY,
                      "language": "system", "pass_filenames": False, "always_run": True}]
    script = _HOOK_SCRIPT.read_text(encoding="utf-8")
    assert '\ngitleaks=$(sh "$here/gitleaks-release.sh") || exit 1\n' in script
    assert f"\nout=$({_HOOK_SCAN} 2>&1) && rc=0 || rc=$?\n" in script
    assert '\ncase $rc:$out in\n  0:*"stderr is not empty"*)\n' in script and script.endswith('\nexit "$rc"\n')



def test_qa37_the_docs_say_which_commit_checks_ci_runs():
    """The comments said CI runs the commit checks and pre-commit runs CI's,
    so a commit that passes one passes the other, but CI runs no file check
    from pre-commit-hooks, and pre-commit runs no tests (QA-37)."""
    hooks = yaml.safe_load((ROOT / ".pre-commit-config.yaml").read_text(encoding="utf-8"))
    file_checks = [h["id"] for r in hooks["repos"] if r["repo"].endswith("/pre-commit-hooks") for h in r["hooks"]]
    assert len(file_checks) == 6
    workflow = WORKFLOW.read_text(encoding="utf-8")
    assert [c for c in file_checks if c in workflow] == [] and "pre-commit run" not in workflow
    assert "pytest" not in str(hooks)
    config = (ROOT / ".pre-commit-config.yaml").read_text(encoding="utf-8")
    assert "but not the file checks from pre-commit-hooks below" in config and "runs these checks too" not in config
    assert "file checks (such as trailing\n# whitespace) that this doesn't" in workflow
    text = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    assert "These are the same checks CI runs" not in text and "CI runs the first three of these" in text


#: color.diff wins over color.ui for git diff, so it is the one to set; 512m is
#: git's own core.bigFileThreshold, past which git shows a file as binary (QA-38).
_HOOK_SCAN = ("unset GIT_CONFIG_PARAMETERS GIT_ATTR_SOURCE; "
              "GIT_CONFIG_COUNT=3 GIT_CONFIG_KEY_0=color.diff GIT_CONFIG_VALUE_0=never "
              "GIT_CONFIG_KEY_1=core.attributesFile GIT_CONFIG_VALUE_1=/dev/null "
              "GIT_CONFIG_KEY_2=core.bigFileThreshold GIT_CONFIG_VALUE_2=512m "
              '"$gitleaks" git --pre-commit --staged --redact --no-banner --ignore-gitleaks-allow '
              '--config="$rules/rules.toml"')
#: The hook runs this script, which finds gitleaks' own release on your PATH,
#: then runs _HOOK_SCAN, failing when git printed an error to gitleaks (SEC-26).
#: rules.toml holds only gitleaks' own rules, so no file or variable of yours
#: chooses them (QA-43).
_HOOK_ENTRY = "sh tools/gitleaks-staged.sh"
_HOOK_SCRIPT = ROOT / "tools" / "gitleaks-staged.sh"
_HOOK_RUN = ["sh", str(_HOOK_SCRIPT)]
#: which finds gitleaks' release with this one, as CONTRIBUTING.md's block does
_RELEASE_SCRIPT = ROOT / "tools" / "gitleaks-release.sh"


@pytest.mark.skipif(not all(shutil.which(p) for p in ("git", "sed", "ssh-keygen")), reason="needs git, sed, ssh-keygen")
def test_qa36_your_git_settings_can_t_hide_a_change_from_the_secret_checks(tmp_path):
    """gitleaks reads what git prints: `git log -p -U0` and the --log-opts for
    the scans, and `git diff -U0 --no-ext-diff --staged .` for the hook (gitleaks
    8.30.1, sources/git.go), and stops reading at any line git writes to stderr.
    Colour codes, a text conversion, a hidden root commit, signatures shown with
    no key to check them and combined merge diffs each made it miss a change and
    pass; for the hook, so did settings given to `git -c` for the commit, and a
    big-file threshold, past which git shows a file as binary (QA-38). Here git
    runs as gitleaks runs it, with each command's settings, under all of those."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    hostile = tmp_path / "global.gitconfig"
    attributes = tmp_path / "attributes"
    attributes.write_text("* diff=hide\n", encoding="utf-8")
    hostile.write_text("[color]\n\tui = always\n\tdiff = always\n[log]\n\tshowRoot = false\n\tshowSignature = true\n"
                       "\tdiffMerges = combined\n"
                       f"[core]\n\tattributesFile = {attributes}\n\tbigFileThreshold = 1\n"
                       "[diff \"hide\"]\n\ttextconv = sed s/./x/g\n",
                       encoding="utf-8")
    env.update(GIT_CONFIG_GLOBAL=str(hostile), GIT_CONFIG_NOSYSTEM="1")
    repo = tmp_path / "repo"

    def run(*args: str, extra: dict | None = None, drop: tuple = ()) -> subprocess.CompletedProcess:
        run_env = {k: v for k, v in {**env, **(extra or {})}.items() if k not in drop}
        return subprocess.run(["git", "-C", str(repo), *args], env=run_env, check=True, capture_output=True, text=True)

    def commit(message: str, *sign: str) -> None:
        run("commit", *sign, "-q", "-m", message)

    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], env=env, check=True)
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(tmp_path / "key")], check=True)
    for key, value in (("user.name", "t"), ("user.email", "t@example.invalid"), ("commit.gpgsign", "false"),
                       ("gpg.format", "ssh"), ("user.signingkey", str(tmp_path / "key")), ("color.ui", "always")):
        run("config", key, value)
    (repo / "root.txt").write_text("in-the-root-commit\n", encoding="utf-8")
    run("add", "root.txt")
    commit("root", "-S")
    run("checkout", "-q", "-b", "side")
    (repo / "side.txt").write_text("side\n", encoding="utf-8")
    run("add", "side.txt")
    commit("side")
    run("checkout", "-q", "main")
    (repo / "main.txt").write_text("main\n", encoding="utf-8")
    run("add", "main.txt")
    commit("main")
    run("merge", "-q", "--no-commit", "side")
    (repo / "merge.txt").write_text("only-in-the-merge\n", encoding="utf-8")
    run("add", "merge.txt")
    commit("merge")
    (repo / ".git" / "info" / "attributes").write_text("* diff=hide\n", encoding="utf-8")
    plain = run("-C", ".git", "log", "-p", "-U0", "--all", "--text", "-m")
    assert plain.stderr and "\n+in-the-root-commit" not in plain.stdout and "\n+only-in-the-merge" not in plain.stdout
    scans = [line for step in _steps("secrets") for line in _run_lines(step.get("run", "")) if "gitleaks\" git" in line]
    assert len(scans) == 2
    for line in scans:
        opts = next(a for a in shlex.split(line) if a.startswith("--log-opts=")).removeprefix("--log-opts=")
        shown = run("-C", ".git", "log", "-p", "-U0", *opts.split(" "))
        assert shown.stderr == "", line
        assert "\n+in-the-root-commit" in shown.stdout and "\n+only-in-the-merge" in shown.stdout, line
    (repo / ".git" / "info" / "attributes").unlink()  # the hook's limit, as CONTRIBUTING.md says
    (repo / "staged.txt").write_text("staged-change\n", encoding="utf-8")
    run("add", "staged.txt")
    unset, scan = _HOOK_SCAN.split("; ", 1)
    words = shlex.split(scan)
    at = words.index("$gitleaks")
    assert words[at + 1:at + 4] == ["git", "--pre-commit", "--staged"] and all("=" in w for w in words[:at])
    dropped = tuple(shlex.split(unset.removeprefix("unset ")))
    settings = dict(w.split("=", 1) for w in words[:at])

    def stored(kind: str, data: str) -> str:
        return subprocess.run(["git", "-C", str(repo), *kind.split()], env=env, check=True, capture_output=True,
                              text=True, input=data).stdout.strip()

    # GIT_ATTR_SOURCE (git 2.40 and newer) takes attributes from a tree you name
    attr_tree = stored("mktree", f"100644 blob {stored('hash-object -w --stdin', '* -diff')}\t.gitattributes\n")
    hook_diff = ("diff", "-U0", "--no-ext-diff", "--staged", ".")
    assert "\n+staged-change" not in run(*hook_diff).stdout
    for from_commit in ({"GIT_CONFIG_PARAMETERS": f"'color.diff'='always' 'core.attributesfile'='{attributes}'"},
                        {"GIT_ATTR_SOURCE": attr_tree}):
        assert "\n+staged-change" not in run(*hook_diff, extra={**from_commit, **settings}).stdout, from_commit
        assert "\n+staged-change" in run(*hook_diff, extra={**from_commit, **settings}, drop=dropped).stdout, from_commit


_STANDIN_GITLEAKS = """#!/bin/sh
# stands in for gitleaks: its messages and exit codes, by what the test asks for
for arg in "$@"; do
  case $arg in --config=*) [ -f "${arg#--config=}" ] || { echo "no rules at ${arg#--config=}" >&2; exit 3; };; esac
done
case $STANDIN in
  stderr) echo 'ERR error="stderr is not empty"' >&2; echo "INF no leaks found" >&2; exit 0;;
  leak) echo "WRN leaks found: 1" >&2; exit 1;;
  stderr-leak) echo 'ERR error="stderr is not empty"' >&2; echo "WRN leaks found: 1" >&2; exit 1;;
  clean) echo "INF no leaks found" >&2; exit 0;;
esac
exit 2
"""


def _standin(folder: Path, name: str = "", passes_all: bool = False) -> Path:
    """A stand-in gitleaks in *folder*; each *name* makes a different file. One
    that *passes_all* finds nothing, whatever the test asks for."""
    folder.mkdir(parents=True, exist_ok=True)
    text = _STANDIN_GITLEAKS.replace("case $STANDIN in", "case clean in") if passes_all else _STANDIN_GITLEAKS
    (folder / "gitleaks").write_text(f"{text}# {name}\n", encoding="utf-8")
    (folder / "gitleaks").chmod(0o755)
    return folder / "gitleaks"


def _release_for(folder: Path, x86_64: Path, arm64: Path | None = None) -> Path:
    """gitleaks-release.sh as it is written, in *folder*, but taking *x86_64* and
    *arm64* for gitleaks' release on those processors, as it takes the release's
    own files."""
    script = _RELEASE_SCRIPT.read_text(encoding="utf-8")
    for arch, path in (("x86_64", x86_64), ("aarch64 | arm64", arm64 or x86_64)):
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        script, count = re.subn(rf"(?m)^  {re.escape(arch)}\) release=[0-9a-f]{{64}};;$",
                                f"  {arch}) release={digest};;", script)
        assert count == 1, arch
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "gitleaks-release.sh").write_text(script, encoding="utf-8")
    return folder / "gitleaks-release.sh"


def _hook_for(tmp_path: Path, x86_64: Path, arm64: Path | None = None) -> list[str]:
    """The hook's script as it is written, beside a _release_for() that takes
    *x86_64* and *arm64* for gitleaks' release."""
    _release_for(tmp_path, x86_64, arm64)
    shutil.copy(_HOOK_SCRIPT, tmp_path / "gitleaks-staged.sh")
    return ["sh", str(tmp_path / "gitleaks-staged.sh")]


def _tools(folder: Path, *names: str) -> Path:
    """A folder holding only links to these commands, to use as PATH."""
    folder.mkdir(parents=True, exist_ok=True)
    for name in names:
        (folder / name).symlink_to(shutil.which(name))
    return folder


def _guarded_runs(tmp_path: Path, cwd: Path | None = None, extra: dict | None = None) -> dict:
    """The hook and CONTRIBUTING.md's block's scan() as they are written, each
    run around a stand-in gitleaks that answers as asked, which the hook takes
    for gitleaks' release."""
    bin_dir = tmp_path / "bin"
    block = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    guard = next(line for line in block.splitlines() if line.startswith("scan() {"))
    runs = {"hook": _hook_for(tmp_path, _standin(bin_dir)),
            "block": ["bash", "-c", f"set -e\n{guard}\nscan gitleaks git .git"]}
    return {name: (lambda how, argv=argv: subprocess.run(
        argv, cwd=cwd or tmp_path, capture_output=True, text=True,
        env={**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}", "STANDIN": how, **(extra or {})}))
        for name, argv in runs.items()}


@pytest.mark.skipif(not all(shutil.which(t) for t in ("git", "sh", "bash")), reason="needs git, sh and bash")
@pytest.mark.parametrize("which", ["hook", "block"])
def test_sec26_a_scan_that_git_cut_short_fails(tmp_path, which):
    """gitleaks stops reading at the first line git writes to stderr, logs
    "stderr is not empty" and exits 0, so a staged secret, or a whole history,
    went unread and passed: under a git that doesn't know an option, in a
    repository git refuses (safe.directory), or with GIT_TRACE (SEC-26). The
    hook and the block fail then, and keep gitleaks' own result otherwise: when
    it found a secret before git's error, they say only that."""
    run = _guarded_runs(tmp_path)[which]
    cut_short = run("stderr")
    assert cut_short.returncode == 1 and "git printed an error (above), so gitleaks read nothing" in (
        cut_short.stdout + cut_short.stderr)
    assert 'error="stderr is not empty"' in cut_short.stdout  # gitleaks' own lines still shown
    assert run("leak").returncode == 1 and "leaks found: 1" in run("leak").stdout
    assert run("clean").returncode == 0 and "no leaks found" in run("clean").stdout
    found_first = run("stderr-leak")
    assert found_first.returncode == 1 and "leaks found: 1" in found_first.stdout
    assert "git printed an error" not in found_first.stdout + found_first.stderr


_NOT_THE_RELEASE = ("The first gitleaks on your PATH, {}, isn't the one CI runs (gitleaks 8.30.1 as released), and "
                    "neither is any other there. Install that one as CONTRIBUTING.md shows, then try again\n")


@pytest.mark.skipif(not all(shutil.which(t) for t in ("sh", "uname", "sha256sum")), reason="needs sh, uname, sha256sum")
@pytest.mark.parametrize("found", ["another build", "another build, by a relative PATH entry", "none"])
def test_qa41_the_hook_runs_no_gitleaks_but_the_release(tmp_path, found):
    """gitleaks 8.19.1 to 8.19.3 take --pre-commit --staged but run `git log -p`,
    so the hook read the history and passed every staged secret (QA-41). The
    hook's own build of 8.30.1 could be swapped for yours by Go's settings
    (SEC-29), and wasn't the release: built without its RE2 engine, it missed
    secrets CI finds (SEC-30). What a build prints for its version doesn't say
    which code it runs. So the hook runs only the release's own file, by its
    SHA-256, and refuses every commit while there is none on PATH."""
    tools = _tools(tmp_path / "tools", "sh", "uname", "sha256sum")
    path, shown = str(tools), "none"
    if found == "another build":
        shown = str(_standin(tmp_path / "bin", "8.19.3"))
        path = f"{tmp_path / 'bin'}{os.pathsep}{tools}"
    elif found != "none":
        shown = str(_standin(tmp_path / "old", "8.19.3").relative_to(tmp_path))
        path = f"old{os.pathsep}{tools}"
    for how in ("leak", "clean"):
        refused = subprocess.run([shutil.which("sh"), str(_HOOK_SCRIPT)], cwd=tmp_path, capture_output=True, text=True,
                                 env={**os.environ, "PATH": path, "STANDIN": how})
        assert refused.returncode == 1 and refused.stdout == "", how
        assert refused.stderr == (_NOT_THE_RELEASE.format(shown) if found != "none" else
                                  "gitleaks isn't on your PATH. Install gitleaks 8.30.1 as released, as "
                                  "CONTRIBUTING.md shows, then try again\n"), how


_ENTRIES = ["a folder", "the last folder", "a relative folder", "an empty entry", "an empty last entry",
            "a folder whose name holds =",
            "a folder, past a copy that can't run"]


@pytest.mark.skipif(not all(shutil.which(t) for t in ("sh", "sha256sum")), reason="needs sh and sha256sum")
@pytest.mark.parametrize("entry", _ENTRIES)
def test_qa41_the_hook_looks_past_other_gitleaks_for_the_release(tmp_path, entry):
    """A version manager's shim or another build can come first on PATH: the
    hook runs the release's file wherever it is on PATH, and the file it
    checked, not whatever `gitleaks` would run, so a staged secret is found
    though the other gitleaks would pass it (QA-48, SEC-32). An empty entry
    means the current folder, also the last one (QA-50), and env would take a
    folder whose name holds = for a variable (SEC-34)."""
    folder = {"an empty entry": "", "an empty last entry": "", "a folder whose name holds =": "a=b"}.get(entry, "release")
    release = _standin(tmp_path / folder, "release")
    if entry.endswith("can't run"):
        (tmp_path / "first").mkdir()
        (tmp_path / "first" / "gitleaks").write_bytes(release.read_bytes())  # not executable
    else:
        _standin(tmp_path / "first", "a version manager's shim", passes_all=True)
    hook = _hook_for(tmp_path / "first", release)
    where = {"a relative folder": "release", "an empty entry": "", "an empty last entry": None}.get(
        entry, str(tmp_path / folder))
    parts = [str(tmp_path / "first"), where, os.environ["PATH"]] if where is not None else [
        str(tmp_path / "first"), os.environ["PATH"].rstrip(os.pathsep), ""]
    if entry == "the last folder":
        parts = [str(tmp_path / "first"), os.environ["PATH"].rstrip(os.pathsep), where]
    path = os.pathsep.join(parts)
    for how, rc, says in (("leak", 1, "leaks found: 1"), ("clean", 0, "no leaks found")):
        ran = subprocess.run(hook, cwd=tmp_path, capture_output=True, text=True,
                             env={**os.environ, "PATH": path, "STANDIN": how})
        assert ran.returncode == rc and says in ran.stdout and ran.stderr == "", (how, ran.stdout + ran.stderr)


@pytest.mark.skipif(not all(shutil.which(t) for t in ("sh", "sha256sum")), reason="needs sh and sha256sum")
@pytest.mark.parametrize("machine", ["x86_64", "aarch64", "arm64", "riscv64"])
def test_qa41_the_hook_takes_the_release_for_your_processor(tmp_path, machine):
    """The release's file differs by processor, so the hook takes the one for
    the processor `uname -m` names, and says when the release has none."""
    x86_64, arm64 = _standin(tmp_path / "x86_64", "x86_64"), _standin(tmp_path / "arm64", "arm64")
    hook = _hook_for(tmp_path, x86_64, arm64)
    (tmp_path / "uname").mkdir()
    (tmp_path / "uname" / "uname").write_text(f"#!/bin/sh\necho {machine}\n", encoding="utf-8")
    (tmp_path / "uname" / "uname").chmod(0o755)
    for first in (x86_64, arm64):
        path = os.pathsep.join((str(tmp_path / "uname"), str(first.parent), os.environ["PATH"]))
        ran = subprocess.run(hook, cwd=tmp_path, capture_output=True, text=True,
                             env={**os.environ, "PATH": path, "STANDIN": "clean"})
        if machine == "riscv64":
            assert ran.returncode == 1 and ran.stderr == (
                "The commit hook and the secret-check block run gitleaks 8.30.1 as released for x86-64 and ARM64 "
                "PCs, and this one is riscv64\n")
        elif (first == x86_64) == (machine == "x86_64"):
            assert ran.returncode == 0 and "no leaks found" in ran.stdout, first
        else:
            assert ran.returncode == 1 and ran.stderr == _NOT_THE_RELEASE.format(first), first


def _staged_repo(tmp_path: Path, content: str | bytes = "change\n", name: str = "change.txt") -> Path:
    """A new repository with *name* staged, made without your git settings."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    repo = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", str(repo)], env=env, check=True)
    (repo / name).write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
    subprocess.run(["git", "-C", str(repo), "add", name], env=env, check=True)
    return repo


@pytest.mark.skipif(not all(shutil.which(t) for t in ("git", "sh", "sha256sum")), reason="needs git, sh, sha256sum")
@pytest.mark.parametrize("tmpdir", ["a relative folder", "a relative folder starting with a dash", "a missing folder"])
def test_qa44_the_hook_s_rules_folder_works_with_any_tmpdir(tmp_path, tmpdir):
    """The hook writes gitleaks' rules to a folder of its own in TMPDIR. A
    relative TMPDIR broke the paths of the hook's earlier check, and blamed
    gitleaks (QA-44), and one starting with a dash would read as an option. The
    hook leaves nothing behind, and says so when it can't make the folder."""
    repo = _staged_repo(tmp_path)
    temp = {"a relative folder": "temp", "a relative folder starting with a dash": "-temp"}.get(tmpdir, "missing")
    if tmpdir != "a missing folder":
        (repo / temp).mkdir()
    run = _guarded_runs(tmp_path, cwd=repo, extra={"TMPDIR": temp})["hook"]
    for how, rc, says in (("clean", 0, "no leaks found"), ("leak", 1, "leaks found: 1")):
        ran = run(how)
        if tmpdir == "a missing folder":
            assert ran.returncode == 1 and ran.stdout == "", how
            assert ran.stderr.endswith("Couldn't make a folder for gitleaks' rules (above): TMPDIR is \"missing\"\n")
        else:
            assert ran.returncode == rc and says in ran.stdout and ran.stderr == "", (how, ran.stdout + ran.stderr)
            assert list((repo / temp).iterdir()) == []


@pytest.mark.skipif(not all(shutil.which(t) for t in ("git", "sh", "sha256sum")), reason="needs git, sh, sha256sum")
def test_qa43_the_hook_stops_at_a_gitleaksignore_in_your_checkout(tmp_path):
    """gitleaks always reads a .gitleaksignore in the folder it scans, which
    lists findings to pass, so an untracked one could let a staged secret
    through (QA-43). The tests refuse a tracked one."""
    repo = _staged_repo(tmp_path)
    (repo / ".gitleaksignore").write_text("change.txt:generic-api-key:1\n", encoding="utf-8")
    run = _guarded_runs(tmp_path, cwd=repo)["hook"]
    for how in ("leak", "clean"):
        stopped = run(how)
        assert stopped.returncode == 1 and stopped.stdout == "", how
        assert stopped.stderr == ("There is a .gitleaksignore in the top folder. gitleaks reads it, so it could hide a "
                                  "secret. Move it away, then commit again\n"), how


def _block_check(tmp_path: Path, path: str, cwd: Path | None = None, before: str = "") -> subprocess.CompletedProcess:
    """CONTRIBUTING.md's block up to its scans, as written, after *before*, run
    from *cwd* with *path* as PATH, saying which gitleaks it would run."""
    text = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    block = re.findall(r"^\(\nset -e\n.*?^\)$", text, re.MULTILINE | re.DOTALL)[0]
    head = before + block[:block.index("\nscan() {")] + '\necho "checked $gl"\n)'
    return subprocess.run([shutil.which("bash"), "-c", head], cwd=cwd or tmp_path, capture_output=True, text=True,
                          env={**os.environ, "PATH": path, "TMPDIR": str(tmp_path)})


_BLOCK_CASES = ["the release", "another build first, the release after it", "another build only", "none",
                "an alias", "a subfolder"]


@pytest.mark.skipif(not all(shutil.which(t) for t in ("bash", "sh", "uname", "sha256sum", "mktemp")),
                    reason="needs bash, sh, uname, sha256sum and mktemp")
@pytest.mark.parametrize("case", _BLOCK_CASES)
def test_sec36_the_block_runs_the_release_the_hook_s_script_finds(tmp_path, case):
    """CONTRIBUTING.md's block ran `gitleaks` from PATH, so another build first
    there, such as a version manager's shim or a distro's package, could pass a
    history CI refuses (SEC-36). It finds the release with the hook's own
    script, as the hook does, and runs that file. Pasted outside the top folder,
    or with gitleaks as an alias, it refused the release and blamed it (SEC-37,
    QA-51): it says where to paste it, and an alias doesn't change what runs."""
    tools = _tools(tmp_path / "tools-bin", "sh", "uname", "sha256sum", "mktemp")
    release = _standin(tmp_path / "release", "release")
    other = _standin(tmp_path / "other", "8.19.3")
    _release_for(tmp_path / "tools", release)
    folders = {"another build first, the release after it": [other.parent, release.parent],
               "another build only": [other.parent], "none": []}.get(case, [release.parent])
    path = os.pathsep.join([*map(str, folders), str(tools)])
    cwd = tmp_path / "tools" if case == "a subfolder" else tmp_path
    before = f"shopt -s expand_aliases\nalias gitleaks={shlex.quote(str(other))}\n" if case == "an alias" else ""
    ran = _block_check(tmp_path, path, cwd, before)
    if case in ("the release", "another build first, the release after it", "an alias"):
        assert ran.returncode == 0 and ran.stdout == f"checked {release}\n" and ran.stderr == "", (
            ran.stdout + ran.stderr)
        return
    assert ran.returncode == 1, ran.stdout + ran.stderr
    if case == "a subfolder":
        assert ran.stdout == ("Paste this block from the top folder of your checkout, which holds "
                              "tools/gitleaks-release.sh\n") and ran.stderr == ""
    else:
        assert ran.stdout == "" and ran.stderr == (_NOT_THE_RELEASE.format(other) if case != "none" else
                                                   "gitleaks isn't on your PATH. Install gitleaks 8.30.1 as released, "
                                                   "as CONTRIBUTING.md shows, then try again\n")


def _is_the_release(path: str | None) -> bool:
    digests = re.findall(r"release=([0-9a-f]{64});;", _RELEASE_SCRIPT.read_text(encoding="utf-8"))
    return path is not None and hashlib.sha256(Path(path).read_bytes()).hexdigest() in digests


#: The tests that run the hook with the real gitleaks need the release's file
#: first on PATH, as CONTRIBUTING.md installs it.
_NEEDS_THE_RELEASE = pytest.mark.skipif(
    not (all(shutil.which(t) for t in ("git", "sh", "sha256sum")) and _is_the_release(shutil.which("gitleaks"))),
    reason="needs git, sh, sha256sum and gitleaks 8.30.1 as released first on PATH")


_TOKEN = "ghp_" + "Z4nd0mT0k3nV4lu3F0rT3st1ngPurp0s3s99"  # built here, so no file holds it whole


@_NEEDS_THE_RELEASE
@pytest.mark.parametrize("cause", ["GIT_TRACE", "safe.directory"])
def test_sec26_the_hook_fails_when_git_prints_an_error_to_gitleaks(tmp_path, cause):
    """With the real gitleaks: a staged token that git's error kept gitleaks
    from reading fails the hook, not passes it. git's trace and its diff reach
    gitleaks together, so a busy machine can let it read the token first, which
    fails the hook too; a clean change shows the error alone (QA-52)."""
    if cause == "safe.directory" and os.geteuid() != 0:
        pytest.skip("needs root, to give the repository to another user")
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=str(tmp_path / "none"), GIT_CONFIG_NOSYSTEM="1")
    repo = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", str(repo)], env=env, check=True)
    (repo / "config.txt").write_text(f'token = "{_TOKEN}"\n', encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "config.txt"], env=env, check=True)
    hook = _HOOK_RUN
    found = subprocess.run(hook, cwd=repo, env=env, capture_output=True, text=True)
    assert found.returncode == 1 and "leaks found: 1" in found.stdout
    if cause == "GIT_TRACE":
        env["GIT_TRACE"] = "1"
    else:
        os.chown(repo, 65534, 65534)
        os.chown(repo / ".git", 65534, 65534)
        # `git -c safe.directory=... commit` gets past the check; the hook drops it
        env.update(GIT_CONFIG_PARAMETERS=f"'safe.directory'='{repo}'")
    cut_short = subprocess.run(hook, cwd=repo, env=env, capture_output=True, text=True)
    assert cut_short.returncode == 1, cut_short.stdout + cut_short.stderr
    if cause == "GIT_TRACE":
        subprocess.run(["git", "-C", str(repo), "rm", "-q", "--cached", "config.txt"], env=env, check=True)
        (repo / "notes.txt").write_text("nothing secret here\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(repo), "add", "notes.txt"], env=env, check=True)
        cut_short = subprocess.run(hook, cwd=repo, env=env, capture_output=True, text=True)
    assert "\"stderr is not empty\"" in cut_short.stdout and "leaks found: 1" not in cut_short.stdout  # nothing read
    assert cut_short.returncode == 1 and "git printed an error (above)" in cut_short.stderr


@_NEEDS_THE_RELEASE
@pytest.mark.skipif(not shutil.which("bash"), reason="needs bash")
def test_sec26_the_block_fails_under_a_git_that_doesn_t_know_its_options(tmp_path):
    """git older than 2.31 has no --diff-merges, so its error cut the block's
    first scan short and the block passed on a history holding a token."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=str(tmp_path / "none"), GIT_CONFIG_NOSYSTEM="1")
    repo = tmp_path / "repo"
    subprocess.run(["git", "init", "-q", str(repo)], env=env, check=True)
    (repo / "config.txt").write_text(f'token = "{_TOKEN}"\n', encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "config.txt"], env=env, check=True)
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c",
                    "commit.gpgsign=false", "commit", "-q", "--no-verify", "-m", "token"], env=env, check=True)
    old = tmp_path / "old-git"
    old.mkdir()
    (old / "git").write_text("#!/bin/sh\n# git before 2.31 has no --diff-merges\n"
                             'for a in "$@"; do case $a in --diff-merges*) echo "fatal: unrecognized argument: $a" >&2; '
                             f'exit 128;; esac; done\nexec {shutil.which("git")} "$@"\n', encoding="utf-8")
    (old / "git").chmod(0o755)
    text = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    block = re.findall(r"^\(\nset -e\n.*?^\)$", text, re.MULTILINE | re.DOTALL)[0]
    for path, rc in ((os.environ["PATH"], 1), (f"{old}{os.pathsep}{os.environ['PATH']}", 1)):
        (repo / "tools").mkdir(exist_ok=True)  # the block finds gitleaks with the hook's script (SEC-36)
        shutil.copy(_RELEASE_SCRIPT, repo / "tools")
        ran = subprocess.run(["bash", "-c", block], cwd=repo, env={**env, "PATH": path}, capture_output=True, text=True)
        assert ran.returncode == rc, ran.stdout + ran.stderr
        assert ("git printed an error (above)" in ran.stdout) == (path != os.environ["PATH"])
        assert ("leaks found: 1" in ran.stdout) == (path == os.environ["PATH"])



_NO_RULES = '[[rules]]\nid = "nothing"\nregex = "matches-nothing-here"\n'


@_NEEDS_THE_RELEASE
@pytest.mark.parametrize("how", ["GITLEAKS_CONFIG", "GITLEAKS_CONFIG_TOML", "a .gitleaks.toml in the checkout"])
def test_qa43_your_gitleaks_rules_can_t_hide_a_staged_token_from_the_hook(tmp_path, how):
    """With the real gitleaks: these choose gitleaks' rules in place of its
    own, so rules that find nothing let a staged token through the hook, which
    showed Passed (QA-43). The hook gives gitleaks its own rules."""
    repo = _staged_repo(tmp_path, f'token = "{_TOKEN}"\n')
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "GITLEAKS_"))}
    env.update(GIT_CONFIG_GLOBAL=str(tmp_path / "none"), GIT_CONFIG_NOSYSTEM="1")
    (tmp_path / "rules.toml").write_text(_NO_RULES, encoding="utf-8")
    shown = {"GITLEAKS_CONFIG": str(tmp_path / "rules.toml"), "GITLEAKS_CONFIG_TOML": _NO_RULES}
    if how in shown:
        env[how] = shown[how]
    else:
        (repo / ".gitleaks.toml").write_text(_NO_RULES, encoding="utf-8")
    found = subprocess.run(_HOOK_RUN, cwd=repo, env=env, capture_output=True, text=True)
    assert found.returncode == 1 and "leaks found: 1" in found.stdout, found.stdout + found.stderr
    # the same gitleaks with those rules finds nothing, so it's the hook that keeps them out
    bare = subprocess.run(["gitleaks", "git", "--pre-commit", "--staged", "--no-banner", "."], cwd=repo, env=env,
                          capture_output=True, text=True)
    assert bare.returncode == 0 and "no leaks found" in bare.stderr


@_NEEDS_THE_RELEASE
def test_sec30_the_hook_finds_what_ci_finds_in_a_file_that_isn_t_utf_8(tmp_path):
    """With the real gitleaks: a build of 8.30.1 without the release's RE2
    engine read each byte that isn't UTF-8 differently, and passed this
    Latin-1 script's password, which CI's release finds (SEC-30). The hook
    runs the release's own file."""
    # curl-auth-user's allowlist passes a password starting with x (SEC-31), so this one can't
    password = secrets.choice(string.ascii_uppercase + string.digits) + "".join(
        secrets.choice(string.ascii_letters + string.digits) for _ in range(13))
    login = "-u"  # built here, so this file holds no curl login for gitleaks to find
    script = ('#!/bin/sh\ncurl -X POST "https://api.example.invalid/rapport?\u00e9tat=final" \\\n'
              '  -H "Accept: application/json"\n'
              f'curl {login} "deploy:{password}" https://api.example.invalid/\n'
              f'curl {login} "$USER:$PASSWORD" https://api.example.invalid/\n')
    repo = _staged_repo(tmp_path, script.encode("latin-1"), "upload.sh")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "GITLEAKS_"))}
    env.update(GIT_CONFIG_GLOBAL=str(tmp_path / "none"), GIT_CONFIG_NOSYSTEM="1")
    found = subprocess.run(_HOOK_RUN, cwd=repo, env=env, capture_output=True, text=True)
    assert found.returncode == 1 and "leaks found: 1" in found.stdout, found.stdout + found.stderr


@_NEEDS_THE_RELEASE
@pytest.mark.skipif(not shutil.which("bash"), reason="needs bash")
@pytest.mark.parametrize("how", ["GITLEAKS_CONFIG", "GITLEAKS_CONFIG_TOML"])
def test_qa43_your_gitleaks_variables_can_t_hide_a_token_from_the_block(tmp_path, how):
    """With the real gitleaks: CONTRIBUTING.md's block, run by hand, used the
    rules these name, so it could pass a history CI refuses (QA-43)."""
    repo = _staged_repo(tmp_path, f'token = "{_TOKEN}"\n')
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "GITLEAKS_"))}
    env.update(GIT_CONFIG_GLOBAL=str(tmp_path / "none"), GIT_CONFIG_NOSYSTEM="1")
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c",
                    "commit.gpgsign=false", "commit", "-q", "--no-verify", "-m", "token"], env=env, check=True)
    (tmp_path / "rules.toml").write_text(_NO_RULES, encoding="utf-8")
    env[how] = {"GITLEAKS_CONFIG": str(tmp_path / "rules.toml"), "GITLEAKS_CONFIG_TOML": _NO_RULES}[how]
    text = (ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    block = re.findall(r"^\(\nset -e\n.*?^\)$", text, re.MULTILINE | re.DOTALL)[0]
    (repo / "tools").mkdir()  # the block finds gitleaks with the hook's script (SEC-36)
    shutil.copy(_RELEASE_SCRIPT, repo / "tools")
    ran = subprocess.run(["bash", "-c", block], cwd=repo, env=env, capture_output=True, text=True)
    assert ran.returncode == 1 and "leaks found: 1" in ran.stdout, ran.stdout + ran.stderr


@pytest.mark.skipif(not all(shutil.which(t) for t in ("git", "bash", "sed")), reason="needs git, bash and sed")
def test_qa39_a_template_folder_can_t_change_the_object_scan_s_copies(tmp_path):
    """`git init` copies the template folder (init.templateDir) into the new
    repository, and an info/attributes there naming a clean filter changed each
    copy as `add` stored it, so the object scan read the changed copies and
    missed a token only it can see, such as one in a tagged blob (QA-39). Here
    the step's own commands, up to the scan, run under such a template."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    template = tmp_path / "template"
    (template / "info").mkdir(parents=True)
    (template / "info" / "attributes").write_text("* filter=hide\n", encoding="utf-8")
    hostile = tmp_path / "global.gitconfig"
    hostile.write_text(f"[init]\n\ttemplateDir = {template}\n[filter \"hide\"]\n\tclean = sed s/./x/g\n",
                       encoding="utf-8")
    env.update(GIT_CONFIG_GLOBAL=str(hostile), GIT_CONFIG_NOSYSTEM="1")
    repo = tmp_path / "repo"

    def git(*args: str, cwd: Path = repo, data: bytes | None = None) -> bytes:  # a tree's bytes aren't text
        return subprocess.run(["git", "-C", str(cwd), *args], env=env, check=True, capture_output=True,
                              input=data).stdout

    subprocess.run(["git", "init", "-q", "--template=", str(repo)], env=env, check=True)
    blob = git("hash-object", "-w", "--stdin", data=b"only-in-a-tagged-blob\n").decode().strip()
    git("tag", "only-a-blob", blob)
    (repo / "a.txt").write_text("in-a-commit\n", encoding="utf-8")
    git("add", "a.txt")
    git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false",
        "commit", "-q", "--no-verify", "-m", "a")
    step = next(s for s in _steps("secrets") if s.get("name", "").startswith("Scan every object"))
    commands = [line for line in _run_lines(step["run"]) if not line.startswith("scan")]  # up to the scan
    assert len(commands) == len(_CI_OBJECT_SCAN) - 1
    runner_temp = tmp_path / "runner"
    runner_temp.mkdir()
    subprocess.run(["bash", "-e", "-c", "\n".join(commands)], cwd=repo, env={**env, "RUNNER_TEMP": str(runner_temp)},
                   check=True, capture_output=True)
    copies = runner_temp / "objects"
    objects = git("cat-file", "--batch-all-objects", "--batch-check=%(objectname) %(objecttype)").decode().split()
    assert len(objects) == 2 * 4  # the blob, a.txt, its tree and the commit
    for name, kind in zip(objects[::2], objects[1::2]):
        assert git("cat-file", "blob", f"HEAD:{name}", cwd=copies) == git("cat-file", kind, name), kind
    assert git("cat-file", "blob", f"HEAD:{blob}", cwd=copies) == b"only-in-a-tagged-blob\n"


@needs_git
def test_ac6_no_attribute_files_change_what_git_shows_or_stores():
    """A .gitattributes file can make git show a file's changes as "Binary
    files differ", which the hook's scan of the staged diff then doesn't read,
    or send a file's content to Git LFS, out of the history, where no scan
    sees it (QA-26, SEC-21). The project needs none, so none is allowed."""
    listed = _git("ls-files", "--cached", "--others", "--exclude-standard").stdout.splitlines()
    assert [path for path in listed if path.rsplit("/", 1)[-1].lower() == ".gitattributes"] == []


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
