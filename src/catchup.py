"""Safety net for a missed start.

GitHub's own `schedule:` is late by hours on this repo and sometimes never fires, and the outside timer (cron-job.org) can fail silently (an expired token, a paused job). This runs from its own workflow
(.github/workflows/catch-up.yml) at several different times of the morning and afternoon. For each job below it asks one precise question: is it past the cutoff, and has NO run of that workflow been created
today (UTC, the same day the pipeline itself uses)? If so it starts the run and tells you in Telegram, so a missed timer shows up the same day instead of costing a whole day.
Starting a run twice is already safe (a second start finds the work done and stays quiet), so an extra check can never double-post."""
from __future__ import annotations

import datetime as dt
import os
import sys

import requests

from . import config

# (name, workflow file, cutoff in UTC). 03:15 UTC = 08:45 IST for the draft (its time is 08:00 IST); 12:15 UTC = 17:45 IST for the second reel (its time is 17:00 IST).
JOBS = (
    {"name": "Daily draft", "workflow": "daily-draft.yml", "after": (3, 15)},
    {"name": "Second reel", "workflow": "second-reel.yml", "after": (12, 15)},
)
API = "https://api.github.com/repos/{repo}/actions/workflows/{wf}"


def ist(hm: tuple) -> str:
    t = dt.datetime(2000, 1, 1, *hm) + dt.timedelta(hours=5, minutes=30)
    return t.strftime("%H:%M")


def is_due(now: dt.datetime, job: dict) -> bool:
    return (now.hour, now.minute) >= job["after"]


def ran_today(job: dict, now: dt.datetime, headers: dict, get=requests.get) -> bool:
    """True if ANY run of this workflow (queued, running, finished, even failed or cancelled) was created today, UTC. A failed run is not restarted here: the automatic restart after a failure handles that."""
    day = now.strftime("%Y-%m-%d")
    r = get(API.format(repo=config.REPO, wf=job["workflow"]) + "/runs", headers=headers, timeout=30, params={"created": f">={day}T00:00:00Z", "per_page": 1})
    r.raise_for_status()
    return int(r.json().get("total_count", 0)) > 0


def run(now: dt.datetime | None = None, token: str | None = None, get=requests.get, post=requests.post, send=None) -> list[str]:
    """-> the names of the jobs it started. Never raises for one job's problem: it reports it and carries on."""
    now = now or dt.datetime.now(dt.timezone.utc)
    token = token or os.getenv("GITHUB_TOKEN") or os.getenv("GH_TOKEN") or ""
    if send is None:
        from . import tg
        send = tg.send
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}

    def tell(text: str) -> None:
        try:
            send(text)
        except Exception as e:
            print(f"[catchup] telegram: {e}", file=sys.stderr)

    started: list[str] = []
    for job in JOBS:
        if not is_due(now, job):
            print(f"[catchup] {job['name']}: not due yet (cutoff {ist(job['after'])} IST)")
            continue
        try:
            if ran_today(job, now, headers, get):
                print(f"[catchup] {job['name']}: already started today")
                continue
            r = post(API.format(repo=config.REPO, wf=job["workflow"]) + "/dispatches", headers=headers, timeout=30, json={"ref": "main"})
        except Exception as e:
            tell(f"Catch-up could not check {job['name']}: {e}")
            continue
        if r.status_code == 204:
            started.append(job["name"])
            tell(f"{job['name']} had not started by {ist(job['after'])} IST (neither your outside timer nor GitHub's schedule started it), so I started it now. "
                 "If this happens often, check the cron-job.org timer (docs/SCHEDULING.md).")
        else:
            tell(f"{job['name']} had not started by {ist(job['after'])} IST and I could not start it (GitHub said HTTP {r.status_code}).")
    return started


def main() -> None:
    run()


if __name__ == "__main__":
    main()
