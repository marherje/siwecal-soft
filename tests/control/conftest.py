"""Shared fixtures of the control tests (tests/control): the repo root, the installed build, EOS."""
import os
import shutil
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# The test-beam area on EOS. The tests that read it skip without it (off lxplus); SIWECAL_TB_DIR points them elsewhere.
TB = os.environ.get("SIWECAL_TB_DIR", "/eos/experiment/drdcalo/siw-ecal/TB2026-06")


@pytest.fixture(scope="session")
def repo():
    return ROOT


@pytest.fixture(scope="session")
def k4env():
    """The tests that run Gaudi need the environment of init_siwecalsoft.sh and a built install/."""
    if not os.environ.get("SIWECAL_SOFT_ROOT") or shutil.which("k4run") is None:
        pytest.skip("source init_siwecalsoft.sh first (k4run, SIWECAL_SOFT_ROOT)")
    prefix = os.environ.get("SIWECAL_PREFIX", os.path.join(ROOT, "install"))
    if not os.path.isdir(prefix):
        pytest.skip("no install/: run ./build.sh")
    return dict(os.environ)


@pytest.fixture(scope="session")
def eos():
    if not os.path.isdir(TB):
        pytest.skip("EOS project area not mounted")
    return TB


def _git_files(root):
    """The files git versions (committed or staged), or None outside a git checkout."""
    try:
        out = subprocess.run(["git", "-C", root, "ls-files", "-z", "--cached"], capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return None
    return [f for f in out.decode().split("\0") if f]


def tracked_files(root):
    """Files that belong to the source tree. In a git checkout, the versioned ones: a user's own scripts, plots and
    data in the clone are not checked, so they do not fail the build (the CI checks every pull request on a clean
    checkout). Without git: every file but build products, local work and virtualenvs."""
    files = _git_files(root)
    if files is not None:
        for rel in files:
            if os.path.isfile(os.path.join(root, rel)) and not rel.endswith((".pyc", ".log")):
                yield rel
        return
    skip = {".git", "build", "install", "work", ".venv", "__pycache__", ".pytest_cache"}
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in skip]
        for n in fn:
            if n.endswith((".pyc", ".log")):
                continue
            yield os.path.relpath(os.path.join(dp, n), root)
