"""The fresh-facts feeder: what I have really built, read from GitHub, so LinkedIn posts never run out of true things to say and never need an invented one.

config/projects.json holds the curated story facts of each project (written from the READMEs and commits, each one checkable). This module adds the part that changes by itself: for every
project's repository, the number of commits, the first and the latest commit date, the main languages. It writes data/project_stats.json,
which the showcase posts merge in. Nothing here is written by a model: every value is read from GitHub (or from a local clone with --local) and scrubbed of anything that looks like a key,
an email address or a phone number.

  python -m src.github_facts                 # all projects, from the GitHub API (set GH_PAT to include private repositories)
  python -m src.github_facts --local DIR...  # from local clones instead (matched by their origin URL)

The Actions token (GITHUB_TOKEN) only covers this one repository, so private repositories need a personal access token with read-only repo scope in the secret GH_PAT.
Without a token the public repositories still work and the others are skipped: the curated facts alone are enough to write a post."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import date

from . import config

PROJECTS = config.ROOT / "config" / "projects.json"
STATS = config.ROOT / "data" / "project_stats.json"
API = "https://api.github.com"

SECRET = re.compile(r"gh[pousr]_\w{20,}|github_pat_\w{20,}|sk-[\w-]{16,}|AIza[\w-]{20,}|gsk_\w{16,}|xox[abp]-[\w-]+|\b[A-Fa-f0-9]{32,}\b|[\w.+-]+@[\w-]+\.[\w.-]+|(?<!\d)\+?\d[\d\s-]{8,}\d(?!\d)")


def scrub(text) -> str:
    """Remove anything that looks like a secret, an email address or a phone number."""
    return re.sub(r"\s{2,}", " ", SECRET.sub("", str(text or ""))).strip()


def make_stats(commits: int, first: str, last: str, languages, complete: bool = True) -> dict:
    langs = [k for k, _ in sorted((languages or {}).items(), key=lambda kv: -kv[1])][:3]
    return {"commits": int(commits), "first": first[:10], "last": last[:10], "languages": langs, "complete": bool(complete), "read": date.today().isoformat()}


def _norm(repo: str) -> str:
    return (repo or "").strip().lower().removeprefix("https://github.com/").removesuffix(".git").strip("/")


# ---- from the GitHub API ----------------------------------------------------------------------------------------------------------------------------------
def _get(url: str, token: str = ""):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "marketing-bot", **({"Authorization": f"Bearer {token}"} if token else {})})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8") or "null"), dict(r.headers)


def _last_page(link: str) -> int:
    m = re.search(r'[?&]page=(\d+)>;\s*rel="last"', link or "")
    return int(m.group(1)) if m else 0


def from_api(repo: str, token: str = "", get=_get) -> dict | None:
    """-> stats, or None when the repository cannot be read (private without a token, renamed, empty)."""
    repo = _norm(repo)
    try:
        newest, _ = get(f"{API}/repos/{repo}/commits?per_page=8", token)
        if not newest:
            return None
        one, hdr = get(f"{API}/repos/{repo}/commits?per_page=1", token)
        total = _last_page(next((v for k, v in hdr.items() if k.lower() == "link"), "")) or len(one)     # the 'last' page number of a one-per-page list is the commit count
        oldest = (get(f"{API}/repos/{repo}/commits?per_page=1&page={total}", token)[0] if total > 1 else one)[-1]
        langs, _ = get(f"{API}/repos/{repo}/languages", token)
    except (urllib.error.URLError, OSError, ValueError, KeyError, TypeError, IndexError):
        return None
    when = lambda c: ((c.get("commit") or {}).get("committer") or {}).get("date") or ((c.get("commit") or {}).get("author") or {}).get("date") or ""
    first, last = when(oldest), when(newest[0])
    return make_stats(total, first, last, langs) if first and last else None


# ---- from a local clone (used to seed the file and by the tests) -------------------------------------------------------------------------------------------
def _git(path: str, *args) -> str:
    return subprocess.run(["git", "-C", path, *args], capture_output=True, text=True, timeout=60, check=True).stdout


def from_clone(path: str) -> tuple[str, dict | None]:
    """-> (normalised origin repo, stats or None). A shallow clone has a cut history, so its counts and first date would be wrong: it returns None."""
    try:
        origin = _norm(_git(path, "config", "--get", "remote.origin.url").strip().split("@")[-1])
        if _git(path, "rev-parse", "--is-shallow-repository").strip() == "true":
            return origin, None
        n = int(_git(path, "rev-list", "--count", "HEAD").strip())
        dates = _git(path, "log", "--format=%cI").split()
        exts = _git(path, "ls-files").splitlines()
    except (subprocess.SubprocessError, OSError, ValueError):
        return "", None
    names = {"py": "Python", "js": "JavaScript", "ts": "TypeScript", "tsx": "TypeScript", "jsx": "JavaScript", "html": "HTML"}
    langs: dict[str, int] = {}
    for f in exts:
        k = names.get(f.rsplit(".", 1)[-1].lower()) if "." in f else None
        if k and f.rsplit(".", 1)[-1].lower() != "html":
            langs[k] = langs.get(k, 0) + 1
    return origin, make_stats(n, dates[-1], dates[0], langs) if dates else None


# ---- the file -----------------------------------------------------------------------------------------------------------------------------------------------
def load(path=STATS) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def refresh(projects: list[dict], fetch, old: dict | None = None) -> dict:
    """-> {repo: stats} for every project with a repository. A repository that cannot be read keeps its last known stats rather than losing them."""
    out = dict(old or {})
    for p in projects:
        repo = _norm(p.get("repo", ""))
        if not repo or not p.get("stats", True):
            continue
        s = fetch(repo)
        if s:
            out[repo] = s
    return out


def history_line(s: dict | None) -> str:
    """One true sentence about when the work happened, or '' when there is no complete history. It gives dates, not a commit count: many commits are automatic data updates, so a count would overstate the work."""
    if not s or not s.get("complete") or not s.get("first"):
        return ""
    d = lambda iso: date.fromisoformat(iso).strftime("%-d %B %Y")
    line = f"The first commit on GitHub is from {d(s['first'])}" + (f" and the latest from {d(s['last'])}." if s["last"] != s["first"] else ".")
    langs = s.get("languages") or []
    return line + (f" It is written mainly in {' and '.join(langs[:2])}." if langs else "")


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    doc = json.loads(PROJECTS.read_text(encoding="utf-8"))
    old = load()
    if "--local" in argv:
        dirs = argv[argv.index("--local") + 1:]
        found = dict(from_clone(d) for d in dirs)
        fetch = lambda repo: found.get(repo)
    else:
        token = os.environ.get("GH_PAT") or os.environ.get("GITHUB_TOKEN") or ""
        fetch = lambda repo: from_api(repo, token)
    new = refresh(doc["projects"], fetch, old)
    STATS.parent.mkdir(parents=True, exist_ok=True)
    STATS.write_text(json.dumps(dict(sorted(new.items())), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    got = [p["name"] for p in doc["projects"] if _norm(p.get("repo", "")) in new]
    print(f"github_facts: {len(got)} of {sum(1 for p in doc['projects'] if p.get('repo'))} repositories have stats ({', '.join(got) or 'none'})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
