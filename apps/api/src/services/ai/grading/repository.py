"""Reads a student's public GitHub repository so it can be graded.

``fetch_repository(url)`` returns ``RepositoryMaterial`` (what the grader reads)
or ``RepositoryProblem`` (what to tell the student or the queue). Nothing in
the repository is ever executed, only read.

Safety rules, all enforced here:

- Only ``https://github.com/{owner}/{repo}`` is accepted. The two names are
  parsed out and every API address is built from them; the raw link is never
  requested. Links with credentials, other hosts, ports or extra parts are
  refused before any request.
- Redirects are followed by hand and only to ``api.github.com``.
- The commit graded is pinned: pass ``pinned_commit`` (stored at submission)
  and later pushes are ignored.

What is read, in this order, until the budget is spent: the README, project
manifests, then source files nearest the top of the tree. Dependencies, build
output, binaries and lock files are skipped. When anything is left out a note
says so, and the grader is told.
"""

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Optional, Union
from urllib.parse import urlsplit

import httpx

API_HOST = "api.github.com"
MAX_TOTAL_BYTES = 60_000
MAX_FILE_BYTES = 12_000
MAX_FILES = 40
MAX_REDIRECTS = 2

_NAME = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.\-]{0,99}$")
_SKIPPED_DIRECTORIES = {
    "node_modules", "vendor", "dist", "build", "out", "target", ".git", "__pycache__", "venv", ".venv", "env",
    ".next", ".nuxt", ".cache", "coverage", "bin", "obj", ".idea", ".vscode", "bower_components", "packages",
}
_BINARY_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".svg", ".pdf", ".zip", ".gz", ".tar", ".7z", ".rar",
    ".exe", ".dll", ".so", ".dylib", ".class", ".jar", ".pyc", ".mp3", ".mp4", ".mov", ".wav", ".woff",
    ".woff2", ".ttf", ".otf", ".eot", ".db", ".sqlite", ".bin", ".psd", ".min.js", ".map",
}
_LOCK_FILES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "composer.lock", "Cargo.lock", "Gemfile.lock", "bun.lockb"}
_MANIFESTS = {"package.json", "requirements.txt", "pyproject.toml", "composer.json", "pom.xml", "build.gradle", "Cargo.toml", "go.mod", "Gemfile", "index.html"}


@dataclass(frozen=True)
class RepositoryFile:
    path: str
    content: str


@dataclass(frozen=True)
class RepositoryMaterial:
    owner: str
    repo: str
    commit_sha: str
    default_branch: str
    files: list[RepositoryFile]
    #: Plain statements the grader must be told, such as "12 files were left out".
    notes: list[str] = field(default_factory=list)
    recent_commit_messages: list[str] = field(default_factory=list)
    contributors: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class RepositoryProblem:
    #: bad_link | not_found | empty | deferred
    kind: str
    message: str
    #: For "deferred": when to try again.
    retry_at: Optional[datetime] = None

    @property
    def student_can_fix(self) -> bool:
        return self.kind in ("bad_link", "not_found")


def parse_github_link(url: str) -> Union[tuple[str, str], RepositoryProblem]:
    """(owner, repo) of an ``https://github.com/owner/repo`` link, else a problem."""
    bad = RepositoryProblem("bad_link", "Use a link like https://github.com/your-name/your-project")
    try:
        parts = urlsplit((url or "").strip())
    except ValueError:
        return bad
    if parts.scheme != "https" or parts.hostname != "github.com" or parts.username or parts.password or parts.port:
        return bad
    if parts.query or parts.fragment:
        return bad
    segments = [s for s in parts.path.split("/") if s]
    if len(segments) != 2:
        return bad
    owner, repo = segments[0], segments[1].removesuffix(".git")
    if not (_NAME.match(owner) and _NAME.match(repo)):
        return bad
    return owner, repo


def _is_readable_source(path: str, size: int) -> bool:
    segments = path.split("/")
    if any(s in _SKIPPED_DIRECTORIES for s in segments[:-1]):
        return False
    name = segments[-1]
    lowered = name.lower()
    if name in _LOCK_FILES or any(lowered.endswith(ext) for ext in _BINARY_EXTENSIONS):
        return False
    return 0 < size <= MAX_FILE_BYTES * 4


def _priority(path: str) -> tuple[int, int, str]:
    """Lower sorts first: README, then manifests, then shallow source files."""
    name = path.split("/")[-1]
    if name.lower().startswith("readme"):
        return (0, path.count("/"), path)
    if name in _MANIFESTS:
        return (1, path.count("/"), path)
    return (2, path.count("/"), path)


class _Github:
    """GET requests to api.github.com that follow redirects only on that host."""

    def __init__(self, client: httpx.AsyncClient, token: Optional[str]):
        self._client = client
        self._headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        if token:
            self._headers["Authorization"] = f"Bearer {token}"

    async def get(self, path: str, params: Optional[dict] = None, raw: bool = False) -> httpx.Response:
        url = f"https://{API_HOST}{path}"
        headers = {**self._headers, **({"Accept": "application/vnd.github.raw+json"} if raw else {})}
        for _ in range(MAX_REDIRECTS + 1):
            response = await self._client.get(url, params=params, headers=headers, follow_redirects=False)
            if response.status_code not in (301, 302, 307, 308):
                return response
            target = urlsplit(response.headers.get("location", ""))
            if target.scheme != "https" or target.hostname != API_HOST:
                return httpx.Response(404, request=response.request)
            url, params = response.headers["location"], None
        return httpx.Response(404, request=response.request)


def _rate_limited(response: httpx.Response, now: datetime) -> Optional[RepositoryProblem]:
    limited = response.status_code == 429 or (
        response.status_code == 403 and response.headers.get("x-ratelimit-remaining") == "0"
    )
    if not limited:
        return None
    reset = response.headers.get("x-ratelimit-reset")
    retry = response.headers.get("retry-after")
    if reset and reset.isdigit():
        retry_at = datetime.fromtimestamp(int(reset), tz=timezone.utc) + timedelta(seconds=5)
    elif retry and retry.isdigit():
        retry_at = now + timedelta(seconds=int(retry))
    else:
        retry_at = now + timedelta(minutes=15)
    return RepositoryProblem("deferred", "GitHub asked us to wait; grading will continue later.", retry_at)


async def fetch_repository(
    url: str,
    *,
    token: Optional[str] = None,
    client: Optional[httpx.AsyncClient] = None,
    pinned_commit: Optional[str] = None,
    now: Optional[datetime] = None,
) -> Union[RepositoryMaterial, RepositoryProblem]:
    """Read the repository at ``url``, at ``pinned_commit`` when given."""
    parsed = parse_github_link(url)
    if isinstance(parsed, RepositoryProblem):
        return parsed
    owner, repo = parsed
    now = now or datetime.now(timezone.utc)
    own_client = client is None
    client = client or httpx.AsyncClient(timeout=15)
    try:
        return await _read(_Github(client, token), owner, repo, pinned_commit, now)
    except httpx.HTTPError:
        return RepositoryProblem("deferred", "GitHub could not be reached; grading will try again.", now + timedelta(minutes=10))
    finally:
        if own_client:
            await client.aclose()


async def _read(github: _Github, owner: str, repo: str, pinned: Optional[str], now: datetime):
    base = f"/repos/{owner}/{repo}"
    info = await github.get(base)
    problem = _rate_limited(info, now)
    if problem:
        return problem
    if info.status_code in (401, 403, 404, 451):
        return RepositoryProblem("not_found", "The repository was not found. Make sure it exists and is public, then submit again.")
    if info.status_code != 200:
        return RepositoryProblem("deferred", "GitHub did not answer as expected; grading will try again.", now + timedelta(minutes=10))
    branch = info.json().get("default_branch") or "main"

    commit = await github.get(f"{base}/commits/{pinned or branch}")
    problem = _rate_limited(commit, now)
    if problem:
        return problem
    if commit.status_code in (404, 409, 422):
        return RepositoryProblem("empty", "The repository has no commits, so there is nothing to grade.")
    if commit.status_code != 200:
        return RepositoryProblem("deferred", "GitHub did not answer as expected; grading will try again.", now + timedelta(minutes=10))
    sha = commit.json()["sha"]

    tree = await github.get(f"{base}/git/trees/{sha}", params={"recursive": "1"})
    problem = _rate_limited(tree, now)
    if problem:
        return problem
    if tree.status_code != 200:
        return RepositoryProblem("deferred", "GitHub did not answer as expected; grading will try again.", now + timedelta(minutes=10))
    tree_body = tree.json()
    entries = [e for e in tree_body.get("tree", []) if e.get("type") == "blob"]
    readable = sorted((e for e in entries if _is_readable_source(e["path"], e.get("size", 0))), key=lambda e: _priority(e["path"]))
    if not readable:
        return RepositoryProblem("empty", "The repository has no readable files to grade.")

    files, notes, spent = await _read_files(github, base, sha, readable)
    if len(files) < len(readable) or tree_body.get("truncated"):
        notes.append(
            f"Only {len(files)} of {len(readable)} readable files were included (README, manifests and files nearest the top first); "
            f"{len(entries) - len(readable)} other files were skipped as dependencies, build output, binaries or lock files."
        )
    if not files:
        return RepositoryProblem("empty", "The repository has no readable files to grade.")
    messages, contributors = await _history(github, base, sha)
    return RepositoryMaterial(owner, repo, sha, branch, files, notes, messages, contributors)


async def _read_files(github: _Github, base: str, sha: str, readable: list[dict]):
    files: list[RepositoryFile] = []
    notes: list[str] = []
    spent = 0
    for entry in readable:
        if len(files) >= MAX_FILES or spent >= MAX_TOTAL_BYTES:
            break
        response = await github.get(f"{base}/contents/{entry['path']}", params={"ref": sha}, raw=True)
        if response.status_code != 200:
            continue
        text = response.content.decode("utf-8", errors="replace")
        if "\x00" in text:
            continue
        if len(text) > MAX_FILE_BYTES:
            text = text[:MAX_FILE_BYTES]
            notes.append(f"{entry['path']} was cut after {MAX_FILE_BYTES} characters.")
        text = text[: max(0, MAX_TOTAL_BYTES - spent)]
        spent += len(text)
        files.append(RepositoryFile(entry["path"], text))
    return files, notes, spent


async def _history(github: _Github, base: str, sha: str) -> tuple[list[str], list[str]]:
    commits = await github.get(f"{base}/commits", params={"sha": sha, "per_page": "20"})
    people = await github.get(f"{base}/contributors", params={"per_page": "10"})
    messages = [c["commit"]["message"].splitlines()[0][:120] for c in commits.json()] if commits.status_code == 200 else []
    logins = [p["login"] for p in people.json()] if people.status_code == 200 and isinstance(people.json(), list) else []
    return messages, logins


# -- Stored snapshot ---------------------------------------------------------
# The reader runs once, in the grading job. What it read is kept inside the
# task submission so a retry grades the same files and the grader never needs
# the network. The key is written only by the server; student writes strip it.

SNAPSHOT_KEY = "repository_snapshot"


def snapshot_of(material: RepositoryMaterial) -> dict:
    """The JSON form of what was read, for storage in the task submission."""
    return {
        "owner": material.owner,
        "repo": material.repo,
        "commit_sha": material.commit_sha,
        "default_branch": material.default_branch,
        "files": [{"path": f.path, "content": f.content} for f in material.files],
        "notes": list(material.notes),
        "recent_commit_messages": list(material.recent_commit_messages),
        "contributors": list(material.contributors),
    }
