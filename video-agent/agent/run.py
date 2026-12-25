"""Entry point: python -m agent.run [--topic "..."] [--offline] [--no-render]"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import traceback
from datetime import date

from . import notify
from .captions import get_words
from . import captions, reel_text
from .common import ROOT, WORK, load_config, log, media_duration
from . import footage as _footage
from .footage import fetch_clip
from . import classic as classic_lib, edits, finish, grade, master_script, scenarios, viral, webresearch
from .hybrid import Editor, HybridError
from .manifest import available_sfx, build_manifest
from .plan import make_plan, sample_plan
from .render import render
from .fx_plan import plan_fx
from .camera_plan import plan_camera
from .caption_zones import zones_for
from .brand import load_palette
from . import templates as tpl_lib
from . import kit as kit_lib
from . import scenecraft as scenecraft_lib
from . import opus as opus_lib
from .looks import pick_look, pick_transition
from .graphics import fallback_graphic, repair_graphic, resolve_graphic
from .sfx_plan import emphasis_beats, plan_sfx
from .voice import prepare as prepare_voice, synth


def _review_voice(sc, mp3, seconds, cfg, offline):
    """A model listens to the take (pauses, tone, match with the emotion tag); a failing take is voiced again with the tuning it asks for. Never stops the run."""
    if offline or cfg.get("voice_engine") != "sarvam" or not (cfg.get("voice_review", True) and os.environ.get("GEMINI_API_KEY")):
        return seconds
    from . import voice_review

    def retake(c2):
        return synth(sc["narration"], mp3, c2, False, sc.get("emotion"), sc.get("beat"))
    try:
        new, notes = voice_review.polish(mp3, sc["narration"], sc.get("beat"), sc.get("emotion"), cfg, retake)
    except Exception as e:
        log(f"voice review skipped: {str(e)[:100]}")
        return media_duration(mp3)
    for n in notes:
        log(n)
        captions.LISTEN.append(n)
    return media_duration(mp3) if new else seconds


def pick_topic(arg_topic: str | None) -> str:
    if arg_topic:
        return arg_topic
    if os.environ.get("TOPIC"):
        return os.environ["TOPIC"]
    lines = [l.strip() for l in (ROOT / "topics.txt").read_text(encoding="utf-8").splitlines()
             if l.strip() and not l.startswith("#")]
    if not lines:
        raise SystemExit("topics.txt has no topics. Add some or pass --topic.")
    return lines[date.today().toordinal() % len(lines)]


def build(topic: str, offline: bool, no_render: bool, master: dict | None = None) -> None:
    if master:
        bad = master_script.pronunciation_problems(master)        # before any voice, footage or render work: a script the voice would mispronounce is stopped here
        if bad:
            raise master_script.PronunciationError("; ".join(bad[:4]))
    cfg = load_config()
    _footage._CFG = cfg          # stock.keywords / stock.anchors keep stock strictly about AI and technology
    out_dir = ROOT / "runs" / (date.today().isoformat() + (f"-{os.environ['REEL_SLOT']}" if os.environ.get("REEL_SLOT") else ""))
    out_dir.mkdir(parents=True, exist_ok=True)
    shutil.rmtree(WORK, ignore_errors=True)
    (WORK / "footage").mkdir(parents=True)
    (WORK / "narration").mkdir(parents=True)

    hybrid_on = (cfg.get("hybrid") or {}).get("enabled", True)
    service, topic = edits.detect_service(topic, cfg)
    if master and master.get("service"):
        service = master["service"]
    log(f"service for this reel: {service}")
    scenarios.use(service)
    editor = Editor(cfg, offline, service) if hybrid_on else None
    from . import experiment
    arm = experiment.pick_arm(cfg)             # this reel's opening: the one variable that changes between reels
    if master and master.get("opening") in experiment.ARMS:
        arm = master["opening"]                  # a planned script can fix its opening (config/reel_plan.json)
    log(f"experiment: opening = {arm}")
    look = pick_look(f"{date.today().isoformat()}|{topic}", cfg) if not offline else {"caption": "cinematic", "transitions": "mixed", "palette": load_palette(cfg)}
    # with a master script the research is already done and fact-checked (its fact sheet), so the video does no research of its own
    ev_text, sources = ("", []) if (offline or master) else webresearch.for_topic(topic)       # real sources for the topic (Tavily + Exa), optional
    if master:
        sources = [{"title": f.get("claim", "")[:80], "url": f.get("url"), "domain": f.get("source")} for f in master.get("facts", []) if f.get("url")]
    MAX_FIXES = int(os.environ.get("VIDEO_FIX_ROUNDS", "2"))         # hard cap on planner fix rounds (API usage)
    feedback, vres, vcache, history = "", None, {}, []
    for rnd in range(MAX_FIXES + 1):
        if rnd:
            editor = Editor(cfg, offline, service) if hybrid_on else None
        plan = sample_plan() if offline else make_plan(topic, cfg, editor.library_summary() if editor else "", service, **({"evidence": ev_text} if ev_text else {}), **({"master": master} if master else {}), **({"feedback": feedback} if feedback else {}), direction=look.get("direction", ""))
        if sources:
            plan["sources"] = sources
        viral.stop_fix(plan, master)                   # frame 1 = bold punch slide with the hook headline
        if rnd == 0:
            vres = viral.forecast(plan, master)        # text forecast (ViralSim) once; the rendered video is analysed below
        (out_dir / "plan.json").write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")
        log(f"plan: '{plan['title']}' with {len(plan['scenes'])} scenes")

        sfx_ok, used_ids, built, credits = available_sfx(), set(), [], []
        voiced = []
        prepare_voice([sc["narration"] for sc in plan["scenes"]], cfg)
        for i, sc in enumerate(plan["scenes"]):
            sid = f"s{i + 1}"
            mp3 = WORK / "narration" / f"{sid}.mp3"
            key = (sc["narration"], sc.get("emotion"), sc.get("beat"))
            if key in vcache and vcache[key][0].exists():          # a fix round re-uses the voice: no second TTS/Whisper call for the same line
                seconds, words = vcache[key][1], vcache[key][2]
                shutil.copyfile(vcache[key][0], mp3)
            else:
                seconds = synth(sc["narration"], mp3, cfg, offline, sc.get("emotion"), sc.get("beat"))
                seconds = _review_voice(sc, mp3, seconds, cfg, offline)
                words = get_words(sc["narration"], mp3, seconds, cfg, offline)
                keep = WORK / f"keep_{len(vcache)}.mp3"
                shutil.copyfile(mp3, keep)
                vcache[key] = (keep, seconds, words)
            voiced.append((sid, sc, seconds, mp3, words))
        tail = cfg["video"]["tail_seconds"]
        total_voice = sum(v[2] for v in voiced)
        for n in (master or {}).get("notes") or []:
            captions.LISTEN.append(f"note: {n}")
        if total_voice > 36:
            captions.LISTEN.append(f"length check: the voice-over alone runs {total_voice:.0f}s, over the 30s target; retention drops after second 5")
        # Each scene is either a motion graphic (the default look) or footage (your own clips, at most max_stock_shots stock shots in the reel).
        graphics: dict[str, dict] = {}
        no_raw = bool(editor and not editor.avail["raw"])      # nothing of yours to show: pure motion graphics, with a little stock video/photo as an option
        stock_left = editor.hs.get("no_raw_stock_scenes", 2) if no_raw and (editor.avail["stock"] or editor.avail["photo"]) else 0
        from . import effects_rule as _er, proof as _pf
        _cited = next(((b.get("beat"), str(b["proof"][0])) for b in (master or {}).get("beats", []) if b.get("proof")), (None, None))
        _pid = _cited[1] if _pf.entry(_cited[1] or "") else _pf.pick(f"{date.today().isoformat()}|{topic}")
        proof_ok = bool(_cited[1]) or _pf.relevant([v[1].get("narration", "") for v in voiced])      # the WhatsApp screenshots belong to ONE angle (messaged, no reply), not to every reel
        if not proof_ok:
            for v in voiced:
                if _er.is_proof(v[1]):
                    v[1]["graphic"] = None
                    log("proof: removed a WhatsApp proof card the plan added: this script is not about messaged businesses that never replied")
            if arm == "proof":
                arm = "phone"
        _pn = _er.place_proof([v[1] for v in voiced], _cited[0], _pid) if proof_ok else None         # before the before/after and demo scenes are chosen: they keep away from it
        if _pn:
            log(f"proof: {_pn}")
        ba = scenarios.target_index(voiced)
        if ba is not None and not voiced[ba][1].get("graphic"):          # the before / after scene is always a graphic scene (templates.apply fills it)
            voiced[ba][1]["graphic"] = {"layout": "title", "heading": "Pehle vs ab"}
        dm = scenarios.demo_target(voiced, ba)
        if dm is not None and scenarios.demo_kind(service, "") is None and service in scenarios.DEMO_STEPS:
            d = scenarios.DEMO_STEPS[service]      # no phone chat / browser for this service: a checklist card about the service itself
            voiced[dm][1]["graphic"] = {"layout": "step", "step": "STEP 1", "kicker": d["kicker"], "heading": d["heading"], "mock": {"type": "checklist", "items": d["items"]}}
        elif dm is not None and not voiced[dm][1].get("graphic"):
            voiced[dm][1]["graphic"] = {"layout": "title", "heading": "Dekho kaise"}
        from . import effects_rule      # compulsory: several different animation styles in every reel
        from . import proof as _proof
        _note = effects_rule.ensure_proof([v[1] for v in voiced], _proof.pick(f"{date.today().isoformat()}|{topic}")) if proof_ok and not classic_lib.active(cfg) else None      # one real proof, only when the script tells that story
        if _note:
            log(f"proof: {_note}")
        for note in effects_rule.enforce([v[1] for v in voiced], {i for i in (ba, dm) if i is not None} | effects_rule.proof_indices([v[1] for v in voiced]), f"{date.today().isoformat()}|{topic}"):
            log(f"animation styles: {note}")
        for idx, (sid, sc, sec, _, words) in enumerate(voiced):
            if no_raw and not sc.get("graphic") and stock_left > 0 and 0 < idx < len(voiced) - 1:      # never the hook or the CTA
                stock_left -= 1
                log(f"{sid}: no raw clips, so this scene uses stock footage/photos")
            elif sc.get("graphic") or no_raw:
                if not sc.get("graphic"):
                    log(f"{sid}: no raw clips to show, so this scene becomes a motion graphic instead of stock footage")
                    sc["graphic"] = fallback_graphic(sc)
                if idx == 0 and (sc.get("graphic") or {}).get("layout") == "hook":
                    pids = [str((((v[1].get("graphic") or {}).get("mock") or {}).get("items") or [""])[0]) for v in voiced if (((v[1].get("graphic") or {}).get("mock") or {}).get("type") == "proof")]
                    sc["graphic"]["hook_variant"] = arm
                    sc["graphic"]["hook_proof"] = (pids or [_proof.pick(f"{date.today().isoformat()}|{topic}") or ""])[0]      # the screenshot the script is about
                gp = resolve_graphic(sc, words, sec + tail)
                if not gp:
                    sc["graphic"] = repair_graphic(sc)          # never an empty screen: a graphic the model left unusable is rebuilt from the narration
                    log(f"{sid}: its graphic was unusable, rebuilt from the narration")
                    gp = resolve_graphic(sc, words, sec + tail)
                if gp:
                    graphics[sid] = gp
                else:
                    sc.pop("graphic", None)
            sc.setdefault("footage_query", "ai automation technology")
        if not offline:
            tpl_lib.apply(graphics, [(sid, sc, sec + tail, mp3, w) for sid, sc, sec, mp3, w in voiced], cfg, f"{date.today().isoformat()}|{topic}", look.get("variant"), service)
            opus_lib.apply(graphics, [(sid, sc, sec + tail, mp3, w) for sid, sc, sec, mp3, w in voiced], cfg, f"{date.today().isoformat()}|{topic}")      # the scenes whose words fit an Opus motion
            kit_lib.apply(graphics, [(sid, sc, sec + tail, mp3, w) for sid, sc, sec, mp3, w in voiced], cfg, f"{date.today().isoformat()}|{topic}")      # the scenes no template took: heading + elements from the element kit
            scenecraft_lib.apply(graphics, [(sid, sc, sec + tail, mp3, w) for sid, sc, sec, mp3, w in voiced], cfg, plan, service)      # a picture drawn per spoken line, on the spot: replaces the ready-made layouts of the middle scenes
        footage_scenes = [(sid, sc, sec + tail) for sid, sc, sec, _, _ in voiced if sid not in graphics]
        if editor and footage_scenes:   # the whole reel is planned at once so the hybrid rules apply to the reel, not to each scene
            editor.prepare(footage_scenes, WORK / "footage", {sid: words for sid, _, _, _, words in voiced})      # cuts are snapped to the spoken words
        for i, (sid, sc, seconds, mp3, words) in enumerate(voiced):
            transition = pick_transition(sc, i, look, cfg, built[-1]["transition"] if built else None)
            gp = graphics.get(sid)
            if gp:
                clip, fx, zones, camera = None, plan_fx(sc, words, seconds + tail, cfg), [], []
                if (gp.get("hook") or {}).get("variant") == "proof":
                    fx = []             # nothing may cover the real screenshot on the opening frame (no lower-third, no badge)
                sfx = plan_sfx(i, sc, words, sfx_ok, None, fx, transition, gp["sfx"], cfg.get("sfx_policy"))
                credits.append({"scene": sid, "graphic": gp["layout"]})
            else:
                clip = editor.render_scene(sid, WORK / "footage") if editor else fetch_clip(sc, sid, WORK / "footage", used_ids, offline)
                fx = plan_fx(sc, words, seconds + tail, cfg)      # graphics anchored to spoken words
                camera = plan_camera(sc, words, seconds + tail, clip.get("shots"), i, cfg)
                zones = zones_for(WORK / "footage" / f"{sid}.mp4", seconds + tail) if (cfg.get("captions") or {}).get("smart_position", True) else []
                sfx = plan_sfx(i, sc, words, sfx_ok, clip.get("cuts"), fx, transition, None, cfg.get("sfx_policy"))
                credits.append(clip["credit"])
            built.append({
                "id": sid, "clip": clip, "graphic": gp, "narration": f"assets/run/narration/{sid}.mp3",
                "narration_seconds": seconds, "words": words, "sfx": sfx, "fx": fx, "transition": transition, "zones": zones, "camera": camera,
                "beats": emphasis_beats(sc, words),                           # the same words drive caption emphasis and the zoom pulse
            })

        manifest = build_manifest(plan, built, cfg, look)
        (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        _h = (manifest["scenes"][0].get("props") or {}).get("hook") or {}
        _pm = [((m.get("props") or {}).get("mock") or {}) for m in manifest["scenes"]]
        experiment.record(out_dir, {"topic": topic, "arm": arm, "opening_shown": _h.get("variant", "none"), "hook_line": plan["scenes"][0].get("narration", ""),
                                    "words": sum(len(str(sc.get("narration") or "").split()) for sc in plan["scenes"]), "seconds": round(sum(m["duration"] for m in manifest["scenes"]), 1),
                                    "proof_scene": any(m.get("type") == "proof" for m in _pm), "presenter": bool(manifest.get("presenter"))})
        log(f"experiment logged: arm={arm}, opening shown={_h.get('variant', 'none')}")
        (out_dir / "credits.json").write_text(json.dumps(credits, indent=2), encoding="utf-8")
        summary = ""
        if editor:
            shots = [x for b in built if b["clip"] for x in b["clip"].get("shots", [])]
            total = sum(x["seconds"] for x in shots) or 1
            share = {t: sum(x["seconds"] for x in shots if x["type"] == t) / total for t in ("raw", "stock", "photo")}
            if no_raw:
                summary = f"\nService: {service}. No raw clips found ({editor.no_raw_note}): made from motion graphics" + (f" + {len(shots)} stock/photo shot(s)." if shots else ".")
            else:
                summary = (f"\nService: {service}. Hybrid: {len(shots)} shots, your raw {share['raw']:.0%}, stock {share['stock']:.0%}, photos {share['photo']:.0%}; "
                           f"cut rhythm {editor.prof['shot_min']}-{editor.prof['shot_max']}s from {editor.prof['reels_measured']} hero reel(s). {'All rules passed.' if not editor.violations else 'RULES NOT MET: ' + '; '.join(editor.violations)}")
            log(summary.strip())
        if no_render:
            log("--no-render: manifest written, stopping before Remotion")
            return

        final = out_dir / "final.mp4"
        render(manifest, final)
        finish.normalize(final)          # -14 LUFS for the feed; leaves the file as rendered if anything is off
        log(f"done: {final} ({media_duration(final):.1f}s, {final.stat().st_size / 1e6:.1f} MB)")
        if offline:
            break
        res = viral.analyse_final(final, plan, built, tail, rnd)
        history.append(res)
        shutil.copyfile(final, out_dir / f"round{rnd}.mp4")
        log(f"viewer bots, round {rnd}: score {res['score']} worth_posting={res['worth_posting']} weak points: {[w['kind'] for w in res['weak_points'][:5]]}")
        if res["worth_posting"] or rnd >= MAX_FIXES or not any(w["planner"] for w in res["weak_points"]):
            break
        feedback = viral.feedback(res)
        log(f"fix round {rnd + 1}/{MAX_FIXES}: sending the weak points to the planner")
    if history:                                                       # ship the best of the rounds
        best = max(range(len(history)), key=lambda i: history[i]["score"])
        shutil.copyfile(out_dir / f"round{best}.mp4", final)
        notify.send_message(viral.report(vres, history[best], history))
    else:
        notify.send_message(viral.report(vres))
    from . import reel_post
    posted = None
    if not offline:
        try:
            posted = reel_post.run(cfg, final, plan, master, service, bool(history and history[best]["worth_posting"]), notify.send_message, log)      # straight to every connected video channel (Zernio)
        except Exception as e:
            log(f"reel posting skipped: {e}")
    if reel_post.needs_manual(posted):               # Telegram gets the reel (to post yourself) only when posting did not go through for every platform
        notify.send_video(final, ((f"Reel {os.environ['REEL_SLOT']} of today (its own script and service). Post it yourself. Its script and its caption are in the next two messages.\n" if os.environ.get("REEL_SLOT") else "Reel for today's draft (same script as the carousel). Approving the draft posts the carousel; post this Reel yourself. Its script and its caption are in the next two messages.\n") if master else "") + f"{plan['title']}\nTopic: {topic}{summary}" + ("\n" + "\n".join(sorted(set(captions.LISTEN))) if captions.LISTEN else "") + f"{webresearch.caption_line(plan.get('sources') or [])}")
        if not offline:
            reel_text.send_all(plan, master, service, notify.send_message, log)      # message 1: the spoken script. message 2: the caption alone, paste-ready, right after the reel
            try:
                covers = grade.cover(final)              # a cover still + the centre-cropped grid preview of the SHIPPED round, so none is picked by hand
                if covers:
                    notify.send_cover(*covers)
            except Exception as e:
                log(f"cover not sent: {e}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic")
    ap.add_argument("--offline", action="store_true",
                    help="no network: sample plan, placeholder footage, silent voice (for testing)")
    ap.add_argument("--no-render", action="store_true")
    ap.add_argument("--script", help="master script JSON (default: today's draft in data/drafts); the video then follows it word for word")
    ap.add_argument("--no-script", action="store_true", help="ignore any master script and plan from topics.txt")
    args = ap.parse_args()
    topic_set = args.topic or os.environ.get("TOPIC")
    master = None if (args.offline or args.no_script or topic_set) else master_script.load(args.script)      # a topic typed by hand wins over today's draft
    if not master and not args.offline and not args.no_script:
        # no script on today's draft: write one the same way the post pipeline does (verified facts first). No sources / facts = fail loudly, never a generic video.
        try:
            master = master_script.make(pick_topic(args.topic), load_config())
            log(f"master script written for this run: style {master.get('style')}")
        except Exception as e:
            log(f"no master script: {e}")
            notify.send_message(f"Video not made: {str(e)[:300]}")
            raise SystemExit(1)
    if master:
        log(f"master script found: style {master.get('style')}, topic '{master.get('topic')}'")
    topic = (master or {}).get("topic") or (pick_topic(args.topic) if not args.offline else "offline sample")
    try:
        build(topic, args.offline, args.no_render, master)
    except master_script.PronunciationError as e:
        print(e)
        try:
            notify.send_message(f"Video not made: the script has words the voice would say wrong, so nothing was recorded. {str(e)[:500]} Start Daily draft again with Redo; the script writer now reads this mistake as a lesson.")
        except Exception:
            pass
        raise SystemExit(1)
    except HybridError as e:
        print(e)
        try:
            notify.send_message(f"No reel today: {e}")
        except Exception:
            pass
        raise SystemExit(1)
    except Exception:
        err = traceback.format_exc()
        print(err)
        try:
            notify.send_message("Video run failed:\n" + err[-1500:])
        except Exception:
            pass
        raise SystemExit(1)


if __name__ == "__main__":
    main()
