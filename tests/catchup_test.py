"""Catch-up for a missed start: nothing before the cutoff, nothing when a run already exists today, a start plus a Telegram note when it is overdue, problems reported (never silent, never fatal),
and the workflow has many independent odd-minute schedules."""
import datetime as dt, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import yaml
from src import catchup, config

UTC = dt.timezone.utc
at = lambda h, m: dt.datetime(2026, 12, 1, h, m, tzinfo=UTC)
assert catchup.ist((3, 15)) == "08:45" and catchup.ist((12, 15)) == "17:45"

class R:
    def __init__(s, code=200, count=0): s.status_code, s._c = code, count
    def json(s): return {"total_count": s._c}
    def raise_for_status(s):
        if s.status_code >= 400: raise RuntimeError(f"HTTP {s.status_code}")

def harness(runs_today, dispatch_code=204, get_fails=False):
    log, sent = [], []
    def get(url, headers=None, timeout=0, params=None):
        log.append(("get", url, params))
        if get_fails: raise RuntimeError("network down")
        wf = url.split("/workflows/")[1].split("/")[0]
        return R(200, runs_today.get(wf, 0))
    def post(url, headers=None, timeout=0, json=None):
        log.append(("post", url, json)); return R(dispatch_code)
    return log, sent, get, post

# 1. before the cutoff: nothing is even asked
log, sent, get, post = harness({})
assert catchup.run(at(3, 10), "T", get, post, sent.append) == [] and not log and not sent
# 2. overdue and no run today: start it, say so
log, sent, get, post = harness({"daily-draft.yml": 0})
assert catchup.run(at(5, 0), "T", get, post, sent.append) == ["Daily draft"]
g = [x for x in log if x[0] == "get"]; p = [x for x in log if x[0] == "post"]
assert len(g) == 1 and g[0][2]["created"] == ">=2026-12-01T00:00:00Z", g
assert len(p) == 1 and p[0][1].endswith("/actions/workflows/daily-draft.yml/dispatches") and p[0][2] == {"ref": "main"}, p
assert len(sent) == 1 and "Daily draft had not started by 08:45 IST" in sent[0] and "cron-job.org" in sent[0], sent
# 3. a run already exists today (any status): nothing is started
log, sent, get, post = harness({"daily-draft.yml": 1})
assert catchup.run(at(5, 0), "T", get, post, sent.append) == [] and not [x for x in log if x[0] == "post"] and not sent
# 4. the afternoon: the draft ran, the second reel did not: only the second reel starts
log, sent, get, post = harness({"daily-draft.yml": 2, "second-reel.yml": 0})
assert catchup.run(at(12, 40), "T", get, post, sent.append) == ["Second reel"] and "17:45 IST" in sent[0] and "second-reel.yml/dispatches" in [x for x in log if x[0] == "post"][0][1]
# 5. both overdue: both started
log, sent, get, post = harness({})
assert catchup.run(at(13, 0), "T", get, post, sent.append) == ["Daily draft", "Second reel"] and len(sent) == 2
# 6. problems are reported, never silent, never fatal
log, sent, get, post = harness({}, dispatch_code=403)
assert catchup.run(at(5, 0), "T", get, post, sent.append) == [] and "could not start it (GitHub said HTTP 403)" in sent[0]
log, sent, get, post = harness({}, get_fails=True)
assert catchup.run(at(13, 0), "T", get, post, sent.append) == [] and len(sent) == 2 and "could not check" in sent[0], sent
def boom(text): raise RuntimeError("telegram down")
log, sent, get, post = harness({})
assert catchup.run(at(5, 0), "T", get, post, boom) == ["Daily draft"], "a broken Telegram setup never blocks the start"
# 7. the cutoffs sit after the real times (08:00 IST draft, 17:00 IST second reel)
assert {j["workflow"]: j["after"] for j in catchup.JOBS} == {"daily-draft.yml": (3, 15), "second-reel.yml": (12, 15)}
# 8. the workflow: many independent odd-minute schedules, cheap, pinned actions, can start a run
wf = yaml.safe_load((config.ROOT / ".github" / "workflows" / "catch-up.yml").read_text(encoding="utf-8"))
crons = [c["cron"] for c in wf[True]["schedule"]]
minutes = [int(c.split()[0]) for c in crons]; hours = [int(c.split()[1]) for c in crons]
assert len(crons) >= 8 and all(m not in (0, 30) for m in minutes), "odd minutes: GitHub delays the busy :00 and :30 marks"
assert sum(h < 12 for h in hours) >= 5 and sum(h >= 12 for h in hours) >= 3 and len(set(zip(hours, minutes))) == len(crons)
assert "workflow_dispatch" in wf[True] and wf["permissions"] == {"contents": "read", "actions": "write"} and wf["concurrency"]["group"] == "catch-up"
job = wf["jobs"]["check"]; assert job["timeout-minutes"] <= 10
assert any(s.get("run", "").strip() == "python -m src.catchup" for s in job["steps"]) and {"GITHUB_TOKEN", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"} <= set(job["env"])
assert all(re.search(r"@[0-9a-f]{40}", s["uses"]) for s in job["steps"] if "uses" in s), "actions pinned to a commit"
print("catch-up test passed: starts only what is overdue, tells you, many independent chances")
