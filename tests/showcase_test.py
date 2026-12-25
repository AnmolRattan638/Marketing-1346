"""LinkedIn showcase mode + the GitHub feeder: every post opens with the fixed line, tells ONE real project as a story and ends as an invitation; the least recently told project goes next and returns
with a different angle; a repeat gate refuses reused sentences; no number outside the project's own facts; the feeder reads only GitHub, scrubs secrets and never invents."""
import json, pathlib, subprocess, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from src import config, github_facts as gf, linkedin_story as ls, scriptlessons as SL
from src.agents import linkedin_writer as lw

TMP = pathlib.Path(tempfile.mkdtemp())
SL.STATE = TMP / "lessons.json"
fx = ls.facts()
doc = ls.showcase()
assert doc and len(doc["projects"]) >= 10, "config/projects.json is missing"
fx["showcase"] = doc
fx["_stats"] = {}
OPEN = "Founders, CEOs and Creative Marketing Agencies, I have something to showcase to you."
assert doc["opener"] == OPEN

# 1. the project file itself: sound structure, no banned or risky content in any fact
ids = set()
for p in doc["projects"]:
    assert p["id"] not in ids; ids.add(p["id"])
    fid = [f["id"] for f in p["facts"]]
    assert len(fid) == len(set(fid)) and p["what"] and p["invite_for"] and len(p["angles"]) >= 2, p["id"]
    for a in p["angles"]:
        assert len(a["use"]) >= 3 and set(a["use"]) <= set(fid), (p["id"], a["id"])
    for f in p["facts"]:
        assert f["keys"] and f["say"].endswith("."), (p["id"], f["id"])
        text = f["say"] + p["what"]
        assert gf.scrub(text) == text, ("looks like a secret, email or phone number", p["id"], f["id"])
        assert not ls.LINK.search(text) and "%" not in text and "!" not in text and "#" not in text, (p["id"], f["id"])
        assert not ls.INSTAGRAM.search(text), (p["id"], f["id"], ls.INSTAGRAM.search(text)[0])
        assert not ls._never(text, fx["never_say"]["phrases"]), (p["id"], f["id"], ls._never(text, fx["never_say"]["phrases"]))
        assert not ls.HYPE.search(text) and not ls.WEAK.search(text), (p["id"], f["id"])
        for item in fx["never_say"]["patterns"]:
            import re
            assert not re.search(item["rx"], text, re.I), (p["id"], f["id"], item["why"])

# 2. rotation: every project once before any repeats; then each project's NEXT angle; no (project, angle) twice until all of them are used
hist, seen = [], []
total = sum(len(p["angles"]) for p in doc["projects"])
for _ in range(total):
    mode, topic = ls.choose_showcase(doc, hist)
    assert mode == "showcase"; hist.append({"mode": mode, "topic": topic}); seen.append(topic)
n = len(doc["projects"])
assert len({t.split(":")[0] for t in seen[:n]}) == n, "the first lap must tell every project once"
assert len(set(seen)) == total, "no story angle may repeat before every angle has been told"
assert [t.split(":")[0] for t in seen[n:2 * n]] == [t.split(":")[0] for t in seen[:n]], "the second lap keeps the same order"
assert ls.choose_showcase(doc, [])[1].split(":")[0] == doc["projects"][0]["id"]
assert ls.choose_showcase(doc, [{"mode": "story", "topic": "24x7"}])[1] == ls.choose_showcase(doc, [])[1], "older posts do not count as showcases"

# 3. the gate
TOPIC = "lead-finder:pitch"
GOOD = ("Pitching a new website to a business that has one loses the lead.\nSo I made my tool check its own pitch.\n\n"
        "Lead Finder is a tool that finds local businesses that need a website, a chatbot or more customers. It reconciles its pitch with verified facts: it no longer pitches a new website to a business that already has a live one.\n\n"
        "It keeps the list honest in other ways too. Chains, international brands and government bodies are excluded, so the shortlist holds small local businesses only, and sellers and tutorials are filtered out as false positives.\n\n"
        "A lead is marked HOT only on grounded evidence: a complaint quoted from a customer review, or the buyer's own words.\n\n"
        "If you lead an agency or a brand that sells to local businesses, I would be glad to show you how it works.\n\n" + OPEN)
assert ls.MIN_WORDS <= len(GOOD.split()) <= ls.MAX_WORDS, len(GOOD.split())
def tags(text, topic=TOPIC, recent=()): return sorted({p.split("]")[0].split("[")[1] for p in ls.problems(text, "showcase", fx, (), topic, recent)})
assert ls.problems(GOOD, "showcase", fx, (), TOPIC, ()) == [], ls.problems(GOOD, "showcase", fx, (), TOPIC, ())
assert "signoff" in tags(GOOD.replace("Founders, CEOs", "Founders and CEOs")) and "signoff" in tags(GOOD + "\n\nBye.")
assert {"signoff", "problem"} <= set(tags(OPEN + "\n\n" + GOOD.replace("\n\n" + OPEN, ""))), "the old shape (showcase line first) is refused"
assert "problem" in tags("Lead Finder exists for a reason.\n\n" + GOOD)
assert "invite" in tags(GOOD.replace("If you lead an agency or a brand that sells to local businesses, I would be glad to show you how it works.", "That is how it works."))
assert "story" in tags(GOOD.replace("So I made my tool check its own pitch.", "I built a tool to check the pitch."))
assert "story" in tags(GOOD.replace("Pitching a new website to a business that has one loses the lead.\nSo I made my tool check its own pitch.", "I made a tool today. Pitching a new website to a business that already has one loses the lead."))
assert "numbers" in tags(GOOD.replace("small local businesses only", "small local businesses only, 500 of them")), "a number outside the project's facts"
assert "numbers" in tags(GOOD.replace("Chains,", "Chains, about 13,000 of them,")), "a number from another angle's facts is not allowed here"
assert "depth" in tags(GOOD.replace("Chains, international brands and government bodies are excluded, so the shortlist holds small local businesses only, and sellers and tutorials are filtered out as false positives.", "It is quite thorough.").replace("A lead is marked HOT only on grounded evidence: a complaint quoted from a customer review, or the buyer's own words.", "It is reliable."))
assert "pitchy" in tags(GOOD.replace("I would be glad to show you how it works.", "hire me for your website.")) and "pitchy" in tags(GOOD.replace("\n\n" + OPEN, "") + "\n\nDM LEADS to start. Book a call. Pricing starts at ₹999.")
assert "links" in tags(GOOD.replace("show you how it works", "show you how it works at anmolrattan.netlify.app"))
assert "never" in tags(GOOD.replace("a brand", "Ratty"))
assert "intro" in tags(GOOD.replace("I would be glad", "I am Anmol and I would be glad")), "no self-introduction"
assert "hype" in tags(GOOD.replace("grounded evidence", "incredible evidence"))
# showcase posts may invite, but the older modes still may not
assert "pitchy" in sorted({p.split("]")[0].split("[")[1] for p in ls.problems(GOOD.replace("I would be glad to show you how it works.", "Hire me for your website."), "story", fx)}), "the older modes still may not sell"
# 3b. the repeat gate
other = GOOD.replace("If you lead an agency or a brand that sells to local businesses, I would be glad to show you how it works.", "Come and see it working: I would love to talk it through with you.")
assert "repeat" in tags(other, TOPIC, [GOOD]), "the same story with a different closing is a repeat"
reused = GOOD.replace("A lead is marked HOT only on grounded evidence: a complaint quoted from a customer review, or the buyer's own words.", "It never marks a lead HOT on keywords alone, only on a complaint quoted from a review.")
assert "repeat" in tags(reused, TOPIC, [GOOD]), "most of the wording is shared with the recent post"
assert "repeat" not in tags(GOOD, TOPIC, ["Founders, CEOs and Creative Marketing Agencies, I have something to showcase to you.\n\nA brand new story about something else entirely.\n\nAnother paragraph with different content about cooking pasta.\n\nCome and see it."]), "the fixed opener is never a repeat"
assert "repeat" not in tags(GOOD, TOPIC, []), "no history, no repeat"

# 4. the writer: a bad first draft becomes a lesson and a retry; the prompt carries only this project's angle
calls = []
def ask(prompt, system):
    calls.append(prompt)
    return {"post": "Hello founders.\n\nI built a tool.", "pitch_sentences": []} if len(calls) == 1 else {"post": GOOD, "pitch_sentences": []}
res = lw.run("showcase", TOPIC, fx, ask=ask, recent_posts=[])
assert res["post"] == GOOD and res["attempts"] == 2 and res["mode"] == "showcase" and res["topic"] == TOPIC, res
assert OPEN in calls[0] and "reconcile its pitch" in calls[0] and "linkedin[signoff]" in calls[1]
assert "BOLA" not in calls[0] and "Entrackr" not in calls[0], "another project's facts must not leak into the prompt"
assert "13,000" not in calls[0], "facts of another angle are not offered"
assert "STORY ANGLE" in calls[0] and "never as an announcement" in calls[0] and "invitation" in calls[0]
dead = lw.run("showcase", TOPIC, fx, ask=lambda p, s: {"post": "No opener here at all.\n\nShort.", "pitch_sentences": []}, recent_posts=[])
assert dead["post"] == "" and dead["problems"], "three bad drafts = no post that day, never a bad one"

# 5. wiring: plan() picks a showcase when projects.json exists, the older rotation when not
fx2 = ls.facts()
assert ls.plan(fx2, [])[0] == "showcase" and fx2["showcase"]["opener"] == OPEN
orig = ls.showcase
ls.showcase = lambda *a, **k: None
try:
    assert ls.plan(ls.facts(), [])[0] == "intro", "without projects.json LinkedIn falls back to the older rotation"
finally:
    ls.showcase = orig
assert "linkedin_story.plan(" in (config.ROOT / "src" / "run_daily.py").read_text() and "story.plan(" in (config.ROOT / "src" / "relinkedin.py").read_text()
wf = (config.ROOT / ".github" / "workflows" / "daily-draft.yml").read_text()
assert wf.index("python -m src.github_facts") < wf.index("python -m src.run_daily") and "GH_PAT" in wf and "continue-on-error: true" in wf.split("python -m src.github_facts")[0].rsplit("- name:", 1)[1]

# 6. the feeder
assert gf.scrub("mail me at a.b@x.io or call +91 98765 43210, key ghp_" + "a" * 30 + " ok") == "mail me at or call , key ok"
assert gf.scrub("Add the 1080x1920 clips in 30 days") == "Add the 1080x1920 clips in 30 days", "ordinary numbers stay"
def fake(pages):
    def get(url, token=""):
        assert "per_page" in url or "languages" in url
        if url.endswith("/languages"): return {"Python": 900, "HTML": 5000, "JavaScript": 100}, {}
        if "per_page=8" in url: return [commit("2026-12-14T10:00:00Z"), commit("2026-12-10T10:00:00Z")], {}
        if "per_page=1&page=" in url: return [commit("2026-11-20T08:00:00Z")], {}
        return [commit("2026-12-14T10:00:00Z")], {"Link": '<https://api.github.com/x?per_page=1&page=2>; rel="next", <https://api.github.com/x?per_page=1&page=%d>; rel="last"' % pages}
    return get
commit = lambda d: {"commit": {"committer": {"date": d}, "message": "x"}}
s = gf.from_api("https://github.com/Me/Repo", "tok", fake(40))
assert s["commits"] == 40 and s["first"] == "2026-11-20" and s["last"] == "2026-12-14" and s["languages"] == ["HTML", "Python", "JavaScript"] and s["complete"], s
assert gf.from_api("Me/Repo", "", lambda *a, **k: ([], {})) is None, "an empty repository has no stats"
def boom(*a, **k): raise OSError("private or offline")
assert gf.from_api("Me/Private", "", boom) is None
old = {"me/repo": {"commits": 1, "first": "2026-01-01", "last": "2026-01-02", "languages": [], "complete": True}}
new = gf.refresh([{"repo": "Me/Repo"}, {"repo": "Me/Private"}, {"repo": ""}, {"repo": "Me/Skip", "stats": False}], lambda r: s if r == "me/repo" else None, old)
assert new["me/repo"]["commits"] == 40 and set(new) == {"me/repo"}
assert gf.refresh([{"repo": "Me/Repo"}], lambda r: None, old) == old, "an unreadable repository keeps its last known stats"
line = gf.history_line(s)
assert line.startswith("The first commit on GitHub is from 20 November 2026 and the latest from 14 December 2026.") and "40" not in line, line
assert gf.history_line(None) == "" and gf.history_line({**s, "complete": False}) == ""
# a local clone: complete history is read, a shallow clone is refused (its counts would be wrong)
repo = TMP / "clone"; repo.mkdir()
def git(*a, env=None): subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True, env=env)
git("init", "-q"); git("remote", "add", "origin", "https://github.com/Me/Local.git")
import os
for i, day in enumerate(("2026-10-01", "2026-10-09")):
    (repo / f"f{i}.py").write_text("x=1\n"); git("add", "-A")
    git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", f"c{i}", env={**os.environ, "GIT_COMMITTER_DATE": day + "T12:00:00", "GIT_AUTHOR_DATE": day + "T12:00:00"})
origin, st = gf.from_clone(str(repo))
assert origin == "me/local" and st["commits"] == 2 and st["first"] == "2026-10-01" and st["last"] == "2026-10-09" and st["languages"] == ["Python"], (origin, st)
# the saved stats file is real data, not text a model wrote: every entry has the fields and plausible dates
saved = json.loads((config.ROOT / "data" / "project_stats.json").read_text(encoding="utf-8"))
for repo_name, v in saved.items():
    assert v["complete"] and v["first"] <= v["last"] and v["commits"] >= 1 and set(v) >= {"commits", "first", "last", "languages", "complete"}, repo_name
    assert gf.scrub(" ".join(v["languages"])) == " ".join(v["languages"])
view = ls.showcase_view(doc, "localsignal:tool-to-platform", saved)
assert view["history"].startswith("The first commit on GitHub is from 11 September 2026"), view["history"]
assert ls.problems(GOOD, "showcase", {**fx, "_stats": saved}, (), TOPIC, ()) == []

# 7. cadence: LinkedIn posts 3 days a week (Mon, Wed, Fri); on the other days nothing is written, nothing is used up, and the Telegram message says so
import datetime as dt
from src import run_daily as rd
brand = json.loads((config.ROOT / "config" / "services.json").read_text(encoding="utf-8"))
assert brand["linkedin"]["weekdays"] == [0, 2, 4]
mon = dt.date(2026, 12, 14)                                      # a Monday
days = [rd.linkedin_day(brand, mon + dt.timedelta(days=i)) for i in range(7)]
assert days == [True, False, True, False, True, False, False], days
assert rd.linkedin_day({}, mon + dt.timedelta(days=1)) is True, "without the setting every day posts, as before"
assert rd.linkedin_days(brand) == "Monday, Wednesday, Friday"
class Day(dt.date):
    @classmethod
    def today(cls): return cls(2026, 12, 15)                     # a Tuesday: a rest day
real = rd.dt.date
rd.dt.date = Day
try:
    rd.LI.clear()
    called = []
    rd.linkedin_writer.run = lambda *a, **k: called.append(1) or {"post": GOOD, "mode": "showcase", "topic": TOPIC, "problems": []}
    posts = rd.polish_linkedin({"instagram": "IG", "linkedin": "old"}, {}, brand, "text")
    assert posts["linkedin"] == "" and not called and rd.LI["res"]["skipped"] and rd.LI["res"]["topic"] is None
    assert not [w for w in rd.WARNINGS if "LinkedIn" in w], "a rest day is not a failure"
    Day.today = classmethod(lambda cls: cls(2026, 12, 16))       # a Wednesday: a posting day
    rd.LI.clear()
    posts = rd.polish_linkedin({"instagram": "IG"}, {}, brand, "text")
    assert posts["linkedin"] == GOOD and called, "a posting day writes the post"
finally:
    rd.dt.date = real
    rd.LI.clear()
print("showcase test passed: 3 posting days a week, fixed opener, one project told as a story, invitation close, rotation with angles, repeat gate, project-only numbers, GitHub feeder scrubbed and real")
