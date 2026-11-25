"""Source resolution for the revive engine (sweep round).

The PyPI sdist is the primary source (URL + version come from the PyPI JSON
API, metadata-only -> safe on the host). If it has no tests, the package's
GitHub repo (project_urls / home_page) is used, pinned to the tag matching
the release version. The engine never guesses at a commit: only exact refs
among v{ver}, {ver}, {name}-{ver} qualify.
"""

import json
import re
import urllib.request

from engine.sandbox import GIT_IMAGE, SandboxError, list_remote_refs


def pypi_info(pkg, work=None, cname="necro-pyjson"):
    """PyPI metadata: host fetch with retries, then the sandbox container route."""
    url = "https://pypi.org/pypi/" + pkg + "/json"
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=60) as resp:
                return json.load(resp)
        except Exception:
            if attempt == 2:
                if work is None:
                    raise
                import engine.sandbox as _sandbox
                return _sandbox.fetch_pypi_json(work, cname, pkg)


def sdist_url(info):
    for u in info.get("urls", []):
        if u.get("packagetype") == "sdist":
            return u["url"]
    return None


def github_repo_urls(info):
    urls = []
    proj = info.get("info", {}).get("project_urls") or {}
    for label, u in list(proj.items()) + [("home_page", info.get("info", {}).get("home_page"))]:
        if isinstance(u, str) and "github.com" in u.lower():
            m = re.match(r"https?://github\.com/([^/]+)/([^/]+?)(?:\.git)?/?$", u.strip())
            if m:
                candidate = "https://github.com/%s/%s.git" % (m.group(1), m.group(2))
                if candidate not in urls:
                    urls.append(candidate)
    return urls


_REF_CANDIDATES = ["v{ver}", "{ver}", "{name}-{ver}"]

def candidate_refs(version, name):
    ver = str(version)
    nm = re.sub(r"[^A-Za-z0-9._-]", "", name)
    return [c.format(ver=ver, name=nm) for c in _REF_CANDIDATES]


def pick_ref(available_refs, version, name):
    """Pure helper (unit-testable): first candidate ref present in the repo."""
    lower = {r.lower().lstrip("refs/tags/").lstrip("refs/heads/"): r for r in available_refs}
    for cand in candidate_refs(version, name):
        for key in (cand, cand.lower()):
            if key in lower:
                return cand
    return None


def resolve_git_source(info, pkg, work, cname):
    """Resolve the git checkout source, cloning inside the container.

    Returns {"url", "ref"} or raises SandboxError("no tagged source with tests")."""
    version = str(info.get("info", {}).get("version", ""))
    refs = candidate_refs(version, pkg)
    for repo_url in github_repo_urls(info):
        available = list_remote_refs(GIT_IMAGE, work, cname, repo_url)
        ref = pick_ref(available, version, pkg)
        if ref:
            return {"url": repo_url, "ref": ref}
    raise SandboxError("no tagged source with tests")


def sdist_before_date(info):
    """The sdist release upload time, normalized for `git rev-list --before`."""
    for u in (info or {}).get("urls", []):
        if u.get("packagetype") == "sdist":
            t = u.get("upload_time_iso_8601") or u.get("upload_time")
            if t:
                m = re.search(r"(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2}:\d{2})", str(t))
                if m:
                    return m.group(1) + "T" + m.group(2) + "Z"
    return None
