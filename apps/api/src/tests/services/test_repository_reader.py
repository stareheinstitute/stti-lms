"""Reading a student's GitHub repository safely (05.02)."""

from datetime import datetime, timezone

import httpx
import pytest

from src.services.ai.grading import repository
from src.services.ai.grading.repository import RepositoryMaterial, RepositoryProblem, fetch_repository, parse_github_link

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)


def fake_github(files: dict[str, str], *, head="abc123", extra=None):
    """A GitHub API double. Returns (client, list of requested urls)."""
    seen: list[str] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        path = request.url.path
        if extra and path in extra:
            return extra[path](request)
        if path == "/repos/ada/site":
            return httpx.Response(200, json={"default_branch": "main"})
        if path.startswith("/repos/ada/site/commits/") and path.count("/") == 5:
            return httpx.Response(200, json={"sha": path.rsplit("/", 1)[1] if path.rsplit("/", 1)[1] != "main" else head})
        if path.startswith("/repos/ada/site/git/trees/"):
            return httpx.Response(200, json={"tree": [{"type": "blob", "path": p, "size": len(c)} for p, c in files.items()]})
        if path.startswith("/repos/ada/site/contents/"):
            return httpx.Response(200, content=files[path.removeprefix("/repos/ada/site/contents/")].encode())
        if path == "/repos/ada/site/commits":
            return httpx.Response(200, json=[{"commit": {"message": "Add homepage\n\nbody"}}])
        if path == "/repos/ada/site/contributors":
            return httpx.Response(200, json=[{"login": "ada"}])
        return httpx.Response(404)

    return httpx.AsyncClient(transport=httpx.MockTransport(handle)), seen


@pytest.mark.parametrize("link", [
    "http://github.com/ada/site",
    "https://gitlab.com/ada/site",
    "https://ada:secret@github.com/ada/site",
    "https://github.com:8443/ada/site",
    "https://github.com.evil.com/ada/site",
    "https://github.com/ada",
    "https://github.com/ada/site/tree/main",
    "https://github.com/ada/site?x=1",
    "https://github.com/../site",
    "ftp://github.com/ada/site",
    "",
])
def test_only_github_https_links_accepted(link):
    result = parse_github_link(link)

    assert isinstance(result, RepositoryProblem)
    assert result.kind == "bad_link"


def test_a_plain_github_link_is_accepted():
    assert parse_github_link("https://github.com/ada/site") == ("ada", "site")
    assert parse_github_link("https://github.com/ada/site.git") == ("ada", "site")
    assert parse_github_link("https://github.com/ada/site/") == ("ada", "site")


async def test_a_bad_link_makes_no_request():
    client, seen = fake_github({})

    result = await fetch_repository("https://evil.example/ada/site", client=client, now=NOW)

    assert result.kind == "bad_link"
    assert seen == []


async def test_private_repo_allows_resubmission():
    client = httpx.AsyncClient(transport=httpx.MockTransport(lambda request: httpx.Response(404)))

    result = await fetch_repository("https://github.com/ada/site", client=client, now=NOW)

    assert isinstance(result, RepositoryProblem)
    assert result.kind == "not_found"
    assert result.student_can_fix is True


async def test_empty_repo_scores_zero():
    client, _ = fake_github({}, extra={"/repos/ada/site/commits/main": lambda r: httpx.Response(409, json={"message": "Git Repository is empty."})})

    result = await fetch_repository("https://github.com/ada/site", client=client, now=NOW)

    assert isinstance(result, RepositoryProblem)
    assert result.kind == "empty"
    assert result.student_can_fix is False


async def test_a_repository_of_only_dependencies_counts_as_empty():
    client, _ = fake_github({"node_modules/x/index.js": "x", "logo.png": "binary", "package-lock.json": "{}"})

    result = await fetch_repository("https://github.com/ada/site", client=client, now=NOW)

    assert isinstance(result, RepositoryProblem) and result.kind == "empty"


async def test_large_repo_is_truncated_with_note():
    files = {"README.md": "# Site", "package.json": "{}"}
    files.update({f"src/part{n:03d}.js": "x" * 3_000 for n in range(60)})
    files["node_modules/dep/index.js"] = "ignored"
    client, _ = fake_github(files)

    result = await fetch_repository("https://github.com/ada/site", client=client, now=NOW)

    assert isinstance(result, RepositoryMaterial)
    assert [f.path for f in result.files[:2]] == ["README.md", "package.json"]
    assert sum(len(f.content) for f in result.files) <= repository.MAX_TOTAL_BYTES
    assert len(result.files) < 62
    assert any("were included" in note for note in result.notes)
    assert all("node_modules" not in f.path for f in result.files)
    assert result.recent_commit_messages == ["Add homepage"]
    assert result.contributors == ["ada"]


async def test_redirects_are_not_followed_off_host():
    seen: list[str] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(301, headers={"location": "https://evil.example/steal"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handle))

    result = await fetch_repository("https://github.com/ada/site", client=client, now=NOW)

    assert isinstance(result, RepositoryProblem)
    assert all("evil.example" not in url for url in seen)


async def test_a_rename_redirect_on_github_itself_is_followed():
    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/repos/ada/site":
            return httpx.Response(301, headers={"location": "https://api.github.com/repositories/42"})
        if request.url.path == "/repositories/42":
            return httpx.Response(200, json={"default_branch": "main"})
        return httpx.Response(404)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handle))

    result = await fetch_repository("https://github.com/ada/site", client=client, now=NOW)

    assert isinstance(result, RepositoryProblem) and result.kind == "empty"  # got past the redirect, no commits


async def test_github_rate_limit_defers():
    reset = int(datetime(2026, 12, 14, 13, 0, tzinfo=timezone.utc).timestamp())
    limited = httpx.Response(403, headers={"x-ratelimit-remaining": "0", "x-ratelimit-reset": str(reset)})
    client = httpx.AsyncClient(transport=httpx.MockTransport(lambda request: limited))

    result = await fetch_repository("https://github.com/ada/site", client=client, now=NOW)

    assert isinstance(result, RepositoryProblem)
    assert result.kind == "deferred"
    assert result.retry_at == datetime(2026, 12, 14, 13, 0, 5, tzinfo=timezone.utc)


async def test_grading_uses_submitted_commit():
    client, seen = fake_github({"README.md": "# Site"})

    result = await fetch_repository("https://github.com/ada/site", client=client, pinned_commit="deadbeef", now=NOW)

    assert isinstance(result, RepositoryMaterial)
    assert result.commit_sha == "deadbeef"
    assert any("/commits/deadbeef" in url for url in seen)
    assert not any("/commits/main" in url for url in seen)
    assert any("/git/trees/deadbeef" in url for url in seen)


async def test_network_failure_defers_instead_of_failing():
    def broken(request):
        raise httpx.ConnectError("no route")

    client = httpx.AsyncClient(transport=httpx.MockTransport(broken))

    result = await fetch_repository("https://github.com/ada/site", client=client, now=NOW)

    assert isinstance(result, RepositoryProblem) and result.kind == "deferred"
