"""Daily draft run: strategist (incl. Instagram state check) -> research -> analysis -> writer -> fact-check -> ad-check -> image/video -> Telegram."""
import datetime as dt
import os, secrets, subprocess
import sys, traceback
import requests
from . import channels, linkedin_story, marketingskills, reel_plan, analytics, browser_research, captions, carousel, config, diagrams, formats, humanize, ideas, learning, llm, structure, tg, virality, web_research
from .agents import analysis, carousel as carousel_agent, factcheck, factsheet, fit as fit_agent, image, scriptwriter, linkedin_writer, problems as problems_agent, research, strategist, video, writer

today = dt.date.today().isoformat()
FIXED_REEL: list = []       # the reel-plan entry for today, when there is one (src/reel_plan.py)
WARNINGS = []


def pick_focus(brand, history):
    svcs, sched = brand["services"], brand.get("schedule", {})
    wd = dt.date.today().weekday()
    if wd == sched.get("website_weekday", 5):               # websites: one post a week
        pool = [s for s in svcs if s["priority"] == 2]
    elif wd == sched.get("other_weekday", 2):               # scripts / SEO: one slot a week
        pool = [s for s in svcs if s["priority"] == 3]
    else:                                                   # chatbots, AI ads, lead gen
        pool = [s for s in svcs if s["priority"] == 1]
    pool = pool or [s for s in svcs if s["priority"] == 1]
    last_used = {h.get("service"): h.get("date", "") for h in history}
    return min(pool, key=lambda s: last_used.get(s["id"], ""))


def should_skip(path, force):
    """Skip only if today's draft is still alive (pending, publishing or published). A rejected or failed one is replaced."""
    if force or not path.exists():
        return False, ""
    status = config.load_json(path, {}).get("status")
    if status == "publishing":      # an earlier run died while posting: do NOT make a new draft until the owner has checked the accounts
        return True, ("Today's draft was being published when a run stopped, so it may already be live. Check Instagram, LinkedIn and Bluesky first. "
                      "If nothing was posted, run Daily draft and tick 'Redo today's draft'.")
    if status in ("pending", "published", "partial", "nothing_to_post"):
        return True, (f"Today's draft already exists (status: {status}), so I did not create another. "
                      + ("Find its message above and tap Approve or Reject. " if status == "pending" else "")
                      + "To make a new one, run Daily draft and tick 'Redo today's draft'.")
    return False, ""


def check_repo_public():
    """Images reach Instagram/LinkedIn through raw.githubusercontent.com and the approval wait burns ~150 runner-hours a month,
    so the repo must be public. Warn in Telegram if GitHub says it is not (unauthenticated lookup 404s for private repos)."""
    if not os.getenv("GITHUB_REPOSITORY"):
        return
    try:
        r = requests.get(f"https://api.github.com/repos/{config.REPO}", timeout=20)
        if r.status_code == 404:
            WARNINGS.append("repo looks PRIVATE: image links will 404 for the posting tools and the approval wait will use your free Actions minutes. Make it public or change the design.")
    except Exception:
        pass


def reel2_with_reel1() -> bool:
    """Reel 2 starts together with reel 1 unless the repository variable REEL2_WITH_REEL1 is 0 / false / off / no."""
    return os.getenv("REEL2_WITH_REEL1", "1").strip().lower() not in ("0", "false", "off", "no")


def start_reel2_now(token) -> bool:
    """Reel 2 is normally PART 2 of reel 1 (same service and facts, no new research), so it needs only reel 1's saved script.
    Start it at the same moment as reel 1 instead of waiting for the evening timer. The second-reel workflow does nothing if today's
    reel 2 script already exists, so the old evening timer stays a harmless backup."""
    if not reel2_with_reel1() or not channels.second_reel(config.services()):
        return False
    try:
        r = requests.post(f"https://api.github.com/repos/{config.REPO}/actions/workflows/second-reel.yml/dispatches", timeout=30,
                          headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}, json={"ref": os.getenv("GITHUB_REF_NAME") or "main"})
        if r.status_code != 204:
            WARNINGS.append(f"reel 2 start: HTTP {r.status_code}; the evening timer will start it instead")
        return r.status_code == 204
    except Exception as e:
        WARNINGS.append(f"reel 2 start: {str(e)[:120]}; the evening timer will start it instead")
        return False


def hand_off_to_video(master, focus) -> bool:
    """Start the reel the moment the master script exists, so the video renders IN PARALLEL with the carousel and captions (same script, no waiting for the draft).
    Saves the script to the repo, then starts the video workflow. Only inside GitHub Actions; any failure just means the old path (start after the draft) runs. -> True if started."""
    token = os.getenv("GITHUB_TOKEN")
    if not master or os.getenv("GITHUB_ACTIONS") != "true" or not token:
        return False
    if channels.planned_story():                          # a booked story day is not a rest day: the "Start today's reel" step posts the booked story
        return False
    if not channels.reel_day(config.services()):         # a rest day (config/services.json instagram.reel_weekdays): no reel is rendered, and the later "start the reel" step is skipped too
        if os.getenv("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                f.write("reel_started=1\n")
        print("reel: rest day, no reel today")
        return True
    if FIXED_REEL and master is not FIXED_REEL[0]["master_script"]:      # the plan's script is already the reel: the pipeline's own script must not overwrite it
        return False
    if channels.reel_workflow(config.services()) == channels.SHOWCASE:      # a fixed design day: it has its own script, so the master script is not handed over
        try:
            r = requests.post(f"https://api.github.com/repos/{config.REPO}/actions/workflows/{channels.SHOWCASE}/dispatches", timeout=30,
                              headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
                              json={"ref": os.getenv("GITHUB_REF_NAME") or "main", "inputs": {"post": "true"}})
            if r.status_code != 204:
                WARNINGS.append(f"showcase reel start: HTTP {r.status_code}; it will start after the draft instead")
                return False
            if os.getenv("GITHUB_OUTPUT"):
                with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                    f.write("reel_started=1\n")
            return True
        except Exception as e:
            WARNINGS.append(f"showcase reel start: {str(e)[:120]}; it will start after the draft instead")
            return False
    try:
        (config.DATA / "master").mkdir(parents=True, exist_ok=True)
        config.save_json(config.DATA / "master" / f"{today}.json", {"master_script": master, "service": focus.get("id")})
        if subprocess.run(["bash", "scripts/commit_state.sh", f"master: {today}"], cwd=config.ROOT, timeout=300).returncode != 0:
            return False
        r = requests.post(f"https://api.github.com/repos/{config.REPO}/actions/workflows/video-agent-fast.yml/dispatches", timeout=30,
                          headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}, json={"ref": os.getenv("GITHUB_REF_NAME") or "main"})
        ok = r.status_code == 204
        if ok and os.getenv("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                f.write("reel_started=1\n")
        if ok:
            start_reel2_now(token)                               # reel 2 renders at the same time as reel 1
        if not ok:
            WARNINGS.append(f"reel handoff: HTTP {r.status_code}; it will start after the draft instead")
        return ok
    except Exception as e:
        WARNINGS.append(f"reel handoff: {str(e)[:120]}; it will start after the draft instead")
        return False


def stage(name, fn, fallback=None):
    try:
        return fn()
    except Exception as e:
        WARNINGS.append(f"{name}: {str(e)[:160]}")
        print(f"[{name}] failed: {e}", file=sys.stderr)
        traceback.print_exc()
        if fallback is None:
            raise RuntimeError(f"{name}: {e}") from e
        return fallback


def linkedin_days(brand) -> str:
    names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    return ", ".join(names[d] for d in sorted((brand.get("linkedin") or {}).get("weekdays") or range(7)))


def linkedin_day(brand, day=None) -> bool:
    """Is today one of the LinkedIn posting days (config/services.json, linkedin.weekdays; Monday=0)? Without that setting every day is one."""
    days = (brand.get("linkedin") or {}).get("weekdays")
    return True if not days else (day or dt.date.today()).weekday() in days


LI: dict = {}          # today's LinkedIn result: written once, so rewriting the Instagram caption never makes a second LinkedIn post


def polish_linkedin(posts, focus, brand, li_fmt="text"):
    """LinkedIn is its own post: a showcase of one real project told as a story and ended as an invitation (config/projects.json; without that file, the older rotation of a true story, something I built,
    a real question, who I am or a soft pitch), written by the LinkedIn writer and checked by the gate in linkedin_story.py. It is never the Instagram caption made longer. If nothing passes the checks there is no LinkedIn post that day."""
    if "res" not in LI and not linkedin_day(brand):
        LI["res"] = {"post": "", "mode": None, "topic": None, "problems": [], "skipped": True}      # a rest day: no post is written, so no story or project is used up
    if "res" not in LI:
        def make():
            fx, hist = linkedin_story.facts(), linkedin_story.recent(200)
            mode, topic = linkedin_story.plan(fx, hist)          # config/projects.json: a showcase of the next real project; without it the older rotation
            return linkedin_writer.run(mode, topic, fx, recent_posts=[h["post"] for h in hist[-14:]], text_only=(li_fmt == "text"))
        LI["res"] = stage("linkedin_writer", make, fallback={"post": "", "mode": None, "topic": None, "problems": ["the LinkedIn writer was unavailable"]})
        if not LI["res"].get("post"):
            WARNINGS.append("LinkedIn: no post today, nothing passed the checks (" + "; ".join(LI["res"].get("problems") or [])[:300] + "). Nothing will be posted to LinkedIn.")
    posts["linkedin"] = LI["res"].get("post", "")
    return posts


def ensure_fit(plan, topics, focus, brand, guidance, history):
    """A post must sell the service in focus. If the topic or hook reads like another service, re-run the analysis once with a correction, then
    fall back to the curated idea for this service; if it still drifts, say so in Telegram instead of letting it through silently."""
    def fits(p):
        return (stage("service_fit", lambda: fit_agent.check(p, focus, brand), fallback={}) or {"fits": True})
    v = fits(plan)
    if v.get("fits", True):
        return plan
    other = next((s["name"] for s in brand["services"] if s["id"] == v.get("picked")), v.get("picked"))
    note = (f"SERVICE FIT: your last topic ('{plan['topic']}') reads like an ad for {other}, not for {focus['name']}. Choose a topic and hook where "
            f"{focus['name']} itself is the answer, and do not describe {other}'s way of solving it.")
    plan2 = stage("analysis.fit", lambda: analysis.run(topics, focus, guidance + "\n\n" + note, history), fallback=plan)
    if plan2 is not plan and fits(plan2).get("fits", True):
        return plan2
    pool = ideas.for_service(focus["id"], ideas.used_ids(history), limit=1)
    if pool:
        i = pool[0]
        only = [{"topic": i["topic"], "angle": i["angle"], "why_it_matters": "", "idea_id": i["id"]}]
        plan3 = stage("analysis.idea", lambda: analysis.run(only, focus, guidance + "\n\n" + note, history), fallback=plan2)
        if plan3 is not plan2 and fits(plan3).get("fits", True):
            return plan3
    WARNINGS.append(f"service fit: this post may read like {other} instead of {focus['name']}. Check the headline before approving.")
    return plan2


def send_explainer(focus):
    """Service explainer diagram as a separate Telegram image: not the thumbnail and never posted automatically (use it as a 2nd slide, a comment
    image or a story). It is drawn from the config and the date, so it goes to a temp file and nothing is stored in the repo."""
    import pathlib, tempfile
    with tempfile.TemporaryDirectory() as td:
        info = diagrams.render_for(focus, today, pathlib.Path(td) / f"{today}-explainer.jpg")
        tg.send_photo(info["path"], f"[SERVICE EXPLAINER] Not the thumbnail and never posted automatically. Use it as a 2nd slide, a comment image or a story. Layout: {info['layout']}.")
    return {"layout": info["layout"], "palette": info["palette"]}


def plan_experiment(focus, learned, brand, guidance, history):
    """Learning loop: top up the problem bank when it runs low, then pick today's experiment (None = no directive today)."""
    bank = learned["bank"]
    if learning.needs_research(bank, focus["id"]):
        try:
            items = problems_agent.run(brand, focus, learning.problem_texts(bank, focus["id"]), guidance)
            if learning.add_problems(bank, focus["id"], items, today):
                learning.save_bank(bank)
        except Exception as e:
            WARNINGS.append(f"problem research: {str(e)[:120]}")
    return learning.next_experiment(focus["id"], bank, learned["scored"], learning.service_post_count(history, focus["id"]), learning.recent_problem_ids())


def main():
    LI.clear()                                              # one LinkedIn post per run
    force = "--force" in sys.argv
    path = config.DRAFTS / f"{today}.json"
    skip, why = should_skip(path, force)
    if skip:
        print(why)
        if os.getenv("GITHUB_EVENT_NAME") != "schedule":       # a late backup timer finding the day already done is normal: stay quiet
            tg.send(why)          # a manual run is never skipped silently: say so in Telegram
        return
    brand, voice = config.services(), config.voice()
    history = config.history()
    metrics = config.load_json(config.DATA / "metrics.json", {})
    check_repo_public()
    # Read-only: the Analytics sync workflow (every 6 hours) owns data/analytics.json. This long-running job must never write it,
    # or its end-of-run commit could overwrite a newer sync.
    live_digest, live_signals = analytics.load_digest()
    learned = stage("learning", learning.snapshot, fallback={"scored": [], "bank": {"problems": []}, "accounts": {}, "digest": ""})
    if learned["digest"]:
        live_digest = f"{live_digest}\n\n{learned['digest']}" if live_digest else learned["digest"]
    exp = None
    car, car_data = None, None
    focus = pick_focus(brand, history)
    fixed = reel_plan.get(today, 1)                          # config/reel_plan.json: a hand-written script for today's first reel (None = the pipeline writes its own)
    if fixed:
        FIXED_REEL.append(fixed)
        reel_focus = next((s for s in brand["services"] if s["id"] == fixed["service"]), focus)      # only the reel follows the plan's service; the carousel and captions keep today's rotation
        print(f"reel plan: reel 1 today is {fixed['id']} ({fixed['hook_type']}), written script is not used for the video")
        hand_off_to_video(fixed["master_script"], reel_focus)   # starts the video now, and reel 2 right behind it
    ig_mode = "manual_reel" if dt.date.today().weekday() in brand.get("instagram", {}).get("manual_reel_weekdays", [2]) else "auto_image"
    try:
        li_fmt = formats.linkedin_format(today)        # text only by default (LINKEDIN_FORMAT=image / alternate changes it)
        li_days = linkedin_days(brand)
    except Exception:
        li_fmt = "text"

    try:
        state = stage("strategist.guide",
                      lambda: strategist.guide(history, metrics, focus, today, brand, live_digest),
                      fallback={"stage": "unknown", "summary": "", "instructions": {}, "manual_tips": [],
                                "guidance": "No guidance today. Teach first, never sound like an ad."})
        guidance = state.get("guidance") or "Teach first, never sound like an ad."
        (config.DATA / "strategy.md").write_text(guidance, encoding="utf-8")
        config.save_json(config.DATA / "account_state.json", {"date": today, **state, "weak_signals": live_signals})

        exp = stage("learning.experiment", lambda: plan_experiment(focus, learned, brand, guidance, history), fallback={}) or None
        if exp:
            guidance = guidance + "\n\n" + learning.directive_text(exp)

        def g(agent):
            note = (state.get("instructions") or {}).get(agent)
            return guidance + (f"\n\nSTRATEGIST BRIEF (current Instagram state: {state.get('stage')}): {note}" if note else "")

        used = [h.get("topic") for h in history]
        web = stage("web.trends", lambda: web_research.trend_context(focus, today), fallback="") if web_research.enabled() else ""
        web_kw = {"web": web} if web else {}
        topics = stage("research", lambda: research.run(brand, focus, used, g('research'), today, ideas.ideas_text(ideas.for_service(focus['id'], ideas.used_ids(history))), **web_kw),
                       fallback=[{"topic": f"A practical tip about {focus['name']} for local businesses",
                                  "angle": focus["pitch"], "why_it_matters": "fallback topic"}])
        plan = stage("analysis", lambda: analysis.run(topics, focus, g('analysis'), history))
        plan = ensure_fit(plan, topics, focus, brand, g('analysis'), history)
        ev = stage("web.evidence", lambda: web_research.evidence_for(plan, focus), fallback=[]) if web_research.enabled() else []   # real sources for the topic that was picked
        ev_text = web_research.evidence_text(ev)
        ev_full = browser_research.enrich(ev) if ev else ev      # full article text for the fact sheet only (off unless BROWSER_RESEARCH=1)
        ev_kw = {"evidence": ev_text} if ev_text else {}
        WARNINGS.extend(web_research.problems())
        # verified fact sheet FIRST, then one master script from it only. Under 3 verified facts: no master script today (legacy path continues) and it is flagged.
        sheet = stage("factsheet", lambda: factsheet.build(plan["topic"], ev_full, ev_text), fallback={"ok": False, "facts": []}) if ev else {"ok": False, "facts": []}
        master = None
        if sheet.get("ok"):
            sty = scriptwriter.pick_style(history)
            master = stage("scriptwriter", lambda: scriptwriter.run(sheet, focus, sty), fallback=False) or None   # never stop the day: the reason is a warning on the draft, the legacy path continues
        else:
            WARNINGS.append(f"fact sheet: only {len(sheet.get('facts', []))} verified facts, so no master script today (need {factsheet.MIN_FACTS}).")
        if master:
            hand_off_to_video(master, focus)                    # the reel starts now and renders while the carousel and captions are written
        if config.CAROUSEL:
            # hook -> problem -> solution -> CTA, told in one of the rotating tastes; the carousel's hook becomes the post's hook, so captions and the first slide agree
            car, why = stage("carousel", lambda: carousel_agent.build(plan, focus, brand, g('writer'), today, master=master, **ev_kw), fallback=(None, "the carousel step failed"))
            if car:
                plan["hooks"][plan.get("chosen_hook", 0)]["text"] = car["slides"][0]["headline"]
                if car.get("unresolved"):
                    WARNINGS.append("carousel: the fact-check still objected after 3 tries, read every slide before approving: " + " | ".join(car["unresolved"])[:350])
                elif not car.get("checked"):
                    WARNINGS.append("carousel: the fact-check was unavailable, so read every slide before approving.")
            else:
                WARNINGS.append(f"carousel skipped (single image instead): {why}")
                if (master or {}).get("carousel_tease"):
                    WARNINGS.append("the reel's CTA and caption say the full breakdown is in today's carousel, but no carousel was made: post a single-image carousel or edit that line before you post the reel.")
        posts = stage("writer", lambda: writer.run(plan, focus, brand, voice, g('writer'), ig_mode=ig_mode, linkedin_format=li_fmt, master=master, **ev_kw))
        posts = polish_linkedin(posts, focus, brand, li_fmt)
        fc = stage("factcheck", lambda: factcheck.run(posts, focus, brand, keys=("instagram", "bluesky"), **ev_kw), fallback={"ok": None, "issues": ["fact-check unavailable"], "revised": {}})
        for k, v in (fc.get("revised") or {}).items():
            if k in posts and v and k != "linkedin":       # the LinkedIn post is checked against the facts file by its own gate
                posts[k] = v[:300] if k == "bluesky" else v
        rv = stage("strategist.review", lambda: strategist.review(posts), fallback={"ad_score": None, "notes": ""})
        # virality: the predictor reads the first draft, the strategist turns its report into concrete fixes, and the two reasons to rewrite (ad-like,
        # weak per the report) are MERGED into one rewrite. There is no other rewrite below: one regeneration per day, whatever fired, to protect credits.
        groq_client = virality.make_llm()
        bt = stage("virality.backtest", virality.backtest, fallback={})                                                       # how well the score has matched real reach so far
        vir = stage("virality", lambda: virality.run(posts, plan["hooks"], plan.get("chosen_hook", 0), llm=groq_client), fallback={})   # advisory: never blocks or ranks anything
        vrev = stage("strategist.virality", lambda: strategist.virality_review(posts, virality.digest(vir, bt), brand.get("facts_rules")), fallback={}) if (vir and config.VIRALITY_REVIEW) else {}
        reasons, notes = [], []
        mk = marketingskills.alignment_problems(focus, master, posts.get("instagram", ""), (car or {}).get("slides")) + marketingskills.caption_issues(posts.get("instagram", ""), focus)
        if mk:                                                                       # marketing and content must agree: merged into the single rewrite, never a second one
            reasons.append("marketing and content disagreed")
            notes.append("MARKETING ALIGNMENT FIXES (the caption must carry the SAME service, ONE keyword, offer and claims as the script and carousel; change only these): " + " | ".join(dict.fromkeys(mk))[:600])
        if (rv.get("ad_score") or 0) >= 7:
            reasons.append("it read like an ad")
            notes.append(rv.get("notes", ""))
        if vrev.get("rewrite") and vrev.get("changes"):
            reasons.append("the virality report named weak spots")
            notes.append("VIRALITY REPORT FIXES (apply every one, change nothing else, keep the house style and the brand rules; keep: " + str(vrev.get("keep", ""))[:200] + "): " +
                         " | ".join(str(c)[:240] for c in vrev["changes"][:5]))
        vsum = {"rewrote": False, "reasons": [], "changes": []}
        if reasons:
            first_draft = dict(posts)
            posts = stage("writer.rewrite", lambda: writer.run(plan, focus, brand, voice, g('writer'), "\n".join(n for n in notes if n), ig_mode=ig_mode, linkedin_format=li_fmt, master=master, **ev_kw), fallback=posts)
            vsum = {"rewrote": posts != first_draft, "reasons": reasons, "changes": [str(c)[:240] for c in (vrev.get("changes") or [])[:5]]}
            posts = polish_linkedin(posts, focus, brand, li_fmt)
            fc2 = stage("factcheck.2", lambda: factcheck.run(posts, focus, brand, keys=("instagram", "bluesky"), **ev_kw), fallback={"ok": None, "issues": [], "revised": {}})
            for k, v in (fc2.get("revised") or {}).items():
                if k in posts and v and k != "linkedin":
                    posts[k] = v[:300] if k == "bluesky" else v
            fc = fc2
        posts, hz = stage("humanizer", lambda: humanize.humanize_posts(posts, focus), fallback=(posts, {}))     # open-humanizer on the body of each long-enough post; guarded, fail-open
        posts = captions.finalize_posts(posts, focus_id=focus.get("id"))             # LAST: markers -> real bold, layout tidy, Bluesky <= 300 (fact-check may have rewritten the text)
        img = stage("image", lambda: image.run(plan, focus, today, g('image')), fallback={"prompt": None, "path": None})
        if img.get("engine") == "text_card" or not img.get("path"):
            WARNINGS.append(("image: AI engines failed, used a plain text card. " if img.get("path") else "image: no image at all. ") + " | ".join(dict.fromkeys(img.get("errors", [])))[:400])
        if car and img.get("path"):
            fact = next((x for x in carousel_agent.facts_for(focus["id"]) if x.get("id") == car.get("fact_id")), None) if car.get("fact_id") else None
            car_data = stage("carousel.render", lambda: carousel.render(car, focus, today, img["path"], img.get("style_id"), fact), fallback={}) or None
            if not car_data:
                WARNINGS.append("carousel: the slides could not be drawn, so this goes out as a single image.")
        elif car:
            WARNINGS.append("carousel: there is no hook image, so this goes out without a carousel.")
        vid = stage("video", lambda: video.run(plan, focus, posts, g('video'), brand), fallback={}) if ig_mode == "manual_reel" else {}
        WARNINGS.extend((vid or {}).get("warnings") or [])
        left = marketingskills.alignment_problems(focus, master, posts.get("instagram", ""), (car or {}).get("slides"), {"scenes": [{"narration": (vid or {}).get("voiceover") or ""}]} if (vid or {}).get("voiceover") else None)
        if left:
            WARNINGS.append("marketing alignment: " + " | ".join(left)[:400])
        vir_after = vir
        if vsum["rewrote"] and vir:        # the rewritten captions get their own report (no A/B again, same hooks) so you can see what the one rewrite did; it never triggers another rewrite
            vir_after = stage("virality.after", lambda: virality.run(posts, None, 0, llm=groq_client), fallback={}) or vir
            vir_after["ab"] = vir.get("ab")
        vsum = virality.review_summary(vsum, vir, vir_after) if vir else None
    except Exception as e:
        tg.send(f"Marketing pipeline failed on {today}: {e}\nNothing was posted. Check the Actions log.")
        raise

    pid = learning.valid_problem_id(plan.get("problem_id"))
    followed = bool(exp) and pid == exp["problem_id"]
    if exp and not followed:
        WARNINGS.append("learning loop: the analysis step did not follow today's experiment problem, so this post is not counted as a test of it.")
    exp_line = f"Experiment: {learning.label(exp)}\n" if followed else ""
    draft = {"id": f"{today}-{secrets.token_hex(3)}", "date": today, "created_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "status": "pending", "service": focus["id"], "topic": plan["topic"], "idea_id": ideas.valid_id(plan.get("idea_id")),
             "problem_id": pid if followed else None, "angle_type": plan.get("angle_type") if plan.get("angle_type") in learning.ANGLE_TYPES else None,
             "experiment": {k: exp.get(k) for k in ("mode", "variable", "problem_id", "angle_type", "hook_style")} if followed else None,
             "hooks": plan["hooks"], "chosen_hook": plan.get("chosen_hook", 0),
             "hook_style": plan["hooks"][plan.get("chosen_hook", 0)].get("style"),
             "fact_sheet": sheet if sheet.get("facts") else None, "master_script": FIXED_REEL[0]["master_script"] if FIXED_REEL else master, "script_style": (FIXED_REEL[0]["master_script"] if FIXED_REEL else master or {}).get("style"), "structure": structure.describe(master) or None,
             "posts": {k: posts[k] for k in config.PLATFORMS}, "replies": posts.get("replies", []),
             "image": img, "carousel": car_data, "instagram_mode": ig_mode, "linkedin_format": li_fmt, "linkedin_mode": (LI.get("res") or {}).get("mode"), "linkedin_topic": (LI.get("res") or {}).get("topic"), "video": vid, "factcheck": fc, "sources": web_research.sources_for_draft(ev), "humanizer": hz, "ad_score": rv.get("ad_score"), "virality": vir_after or None, "virality_review": vsum,
             "llm": {"answered": list(dict.fromkeys(llm.LOG)), "failures": llm.FAILURES[:20]}}
    config.save_json(path, draft)

    tg.send(("WARNINGS (a step failed and a fallback was used):\n- " + "\n- ".join(WARNINGS) + "\n\n" if WARNINGS else "") +
            f"Draft for {today}\nService: {focus['name']}\nTopic: {plan['topic']}\n{exp_line}"
            f"Instagram today: {'MANUAL reel (post it yourself)' if ig_mode == 'manual_reel' else ('auto-posted image + caption' if channels.feed_posts(brand) else 'no feed post (paused); reel: ' + ('yes' if channels.reel_day(brand) else 'rest day'))}\nLinkedIn today: {('NO POST (rest day: LinkedIn posts on ' + li_days + ')') if LI.get('res', {}).get('skipped') else ('TEXT ONLY (no image)' if li_fmt == 'text' else 'with the image')}\nFact-check: {'OK' if fc.get('ok') else fc.get('issues')}\nAd-score: {rv.get('ad_score')} (lower is better)\n{virality.telegram_line(vir_after, bt, vsum)}\n"
            f"Account check ({state.get('stage')}): {state.get('summary')}" +
            (("\nLive weak spots: " + "; ".join(f"[{s['platform']}] {s['detail']}" for s in live_signals[:2])) if live_signals else "") +
            (("\nHumanizer: " + humanize.summary_line(hz)) if hz else "") +
            (("\n\nWeb sources behind today's facts (open one if the post quotes a number):\n" + web_research.sources_line(ev)) if ev else "") +
            "\n\nModels that answered: " + (" | ".join(dict.fromkeys(llm.LOG))[:700] or "n/a") +
            ("\nManual tips:\n- " + "\n- ".join(map(str, state.get("manual_tips") or [])) if state.get("manual_tips") else ""))
    if car_data:
        names = {t["id"]: t["name"] for t in carousel_agent.flavors()}
        tg.send_media_group([config.ROOT / x for x in car_data["paths"]],
                            f"[CAROUSEL, {len(car_data['paths'])} slides | taste: {names.get(car_data['flavor'], car_data['flavor'])}] Order: hook, problem, solution, CTA. "
                            f"{'Instagram gets every slide (LinkedIn is text only today)' if li_fmt == 'text' else 'Instagram and LinkedIn get every slide'}; Bluesky gets 4 (slides {', '.join(str(i + 1) for i in car_data['bluesky'])}). "
                            f"Hook image prompt: {(img.get('prompt') or '')[:420]}")
    elif img.get("path"):
        tg.send_photo(config.ROOT / img["path"], img.get("prompt") or "")
    for p in config.PLATFORMS:
        if channels.paused(brand, p) or (p == "instagram" and ig_mode != "manual_reel" and not channels.feed_posts(brand)):
            continue                                            # paused in config/services.json: nothing to approve, nothing to post
        tg.send(f"[{p.upper()}{' CAPTION FOR YOUR REEL' if p == 'instagram' and ig_mode == 'manual_reel' else (' CAPTION, auto-posted with the image' if p == 'instagram' else '')}]\n{posts[p]}")
    if vid:
        parts = vid.get("parts") or []
        tg.send("[REEL, 30 seconds = 3 clips of 10s in Google Flow]\nHook (first 3s): " + str(vid.get("hook_first_3s", "")) +
                "\n\nFull voiceover:\n" + vid.get("voiceover", "") +
                "\n\nThe 3 prompts follow, one message each. Generate them in order, join the clips in any editor (e.g. CapCut), add captions, then post.")
        for i, part in enumerate(parts, 1):
            tg.send(f"[FLOW PROMPT {i}/{len(parts)} | {part.get('time')}]\nSpoken line: {part.get('voiceover')}\n\n{part.get('flow_prompt')}")
            if part.get("beat_sheet"):
                tg.send(f"[BEAT SHEET {i}/{len(parts)} | {part.get('time')}] (the director's version, for reference or to rebuild a clip beat by beat)\n\n{part['beat_sheet']}")
    if draft["replies"]:
        tg.send("[REPLY DRAFTS]\n" + "\n\n".join(f"If: {r['if_they_say']}\n-> {r['reply']}" for r in draft["replies"]))
    if not (car_data and "diagram" in car_data["roles"]):          # a carousel with the diagram slide already shows it
        stage("explainer", lambda: send_explainer(focus), fallback={})
    where = " and ".join(x for x, on in (("Instagram", ig_mode != "manual_reel" and channels.feed_posts(brand)), ("LinkedIn", bool(posts.get("linkedin"))), ("Bluesky", not channels.paused(brand, "bluesky"))) if on)
    if not where:
        draft["status"] = "nothing_to_post"
        config.save_json(path, draft)
        booked = channels.planned_story()
        tg.send("Nothing to approve today: no post is due." + (f" The booked '{booked}' reel posts by itself." if booked else ""))
        return
    tg.send((f"Approve posting to {where}?" + (" (Instagram is your manual reel today.)" if ig_mode == "manual_reel" else "")) + " It posts within seconds of your tap. Want your own image (e.g. from Adobe Express)? Send it to this chat as a photo first; add the caption 'ai' if it is AI-made.",
            buttons=[{"text": "Approve", "callback_data": f"approve:{draft['id']}"},
                     {"text": "Reject", "callback_data": f"reject:{draft['id']}"}])


if __name__ == "__main__":
    main()
