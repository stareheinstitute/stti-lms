"""Guards for the CI workflow (plan step 00.05)."""

import pathlib
import re

REPO_ROOT = pathlib.Path(__file__).resolve().parents[5]
WORKFLOW = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")


def test_ci_needs_no_secret():
    assert re.findall(r"\$\{\{\s*secrets\.", WORKFLOW) == []


def test_ci_generates_next_types_before_the_type_check():
    assert 0 <= WORKFLOW.find("next typegen") < WORKFLOW.find("tsc --noEmit")


def test_ci_installs_ffmpeg_before_the_backend_tests():
    install = WORKFLOW.find("apt-get install -y --no-install-recommends ffmpeg")
    assert 0 <= install < WORKFLOW.find("uv run pytest")


def test_lockfiles_are_current():
    """The check itself runs bun and uv against the network, so it is a CI job;
    this keeps that job there, covering every lockfile the repository has."""
    script = (REPO_ROOT / "scripts" / "lockfiles.sh").read_text(encoding="utf-8")
    bun_workspaces = re.search(r"^BUN_WORKSPACES=\(([^)]*)\)", script, re.M)[1].split()
    locked = {
        lock.parent.relative_to(REPO_ROOT).as_posix()
        for lock in (REPO_ROOT / "apps").glob("*/bun.lock")
    }

    assert "scripts/lockfiles.sh --check" in WORKFLOW
    assert locked <= set(bun_workspaces)
    assert "uv lock --check" in script
