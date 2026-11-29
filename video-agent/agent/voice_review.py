"""Listen to the voice before it ships.

After a scene is voiced, an audio-capable model (Gemini) listens to the mp3 together with the written line and the beat's emotion tag and judges three things: are the pauses
right, does it sound like a natural person, does the delivery match the tag. A failing scene is voiced again with the tuning the verdict asks for (pace, pause length, mood), at
most MAX_RETRIES times; the best take is kept. Every failure is counted in data/voice_lessons.json (committed with the other lessons) and the common ones are written into the
next script prompt (writer_block) and set as default tuning for that beat (defaults). Never blocks a reel: any error keeps the original take."""
from __future__ import annotations

import base64
import copy
import datetime
import json
import os
import re
from pathlib import Path

from .common import ROOT, log

STATE = ROOT.parent / "data" / "voice_lessons.json"
MAX_RETRIES = 2
MODELS = ("gemini-flash-latest", "gemini-flash-lite-latest")
MOODS = ("curious", "empathetic", "urgent", "calm", "excited", "warm")
# issue kind -> (lesson text for the writer, tuning applied on the retake)
KINDS = {
    "pause_short": ("Sentences ran together with no breath: end every thought with a full stop and use a comma where a speaker would breathe.", {"pause_scale": 1.35, "gap_scale": 1.35}),
    "pause_long": ("Pauses dragged: avoid chains of very short sentences and ellipses.", {"pause_scale": 0.7, "gap_scale": 0.75}),
    "pause_odd": ("A pause fell mid-thought: keep each sentence one complete clause, no stray commas before short words.", {"gap_scale": 0.9}),
    "flat": ("The line sounded flat: give it a real question or contrast so the voice has something to lift.", {"pace_mult": 1.04, "mood_boost": True}),
    "robotic": ("The line sounded robotic: use everyday spoken words, not written-style ones.", {"pace_mult": 0.97}),
    "too_fast": ("Delivery was rushed: fewer words per sentence.", {"pace_mult": 0.92}),
    "too_slow": ("Delivery was sluggish.", {"pace_mult": 1.06}),
    "wrong_mood": ("The delivery did not match the emotion tag: tag each beat with the feeling the words really carry.", {}),
}


def load() -> dict:
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def record(beat: str | None, issues: list[dict]) -> None:
    """Count each failure kind, with the beat and a short remark, so patterns survive between runs."""
    data = load()
    today = datetime.date.today().isoformat()
    for it in issues:
        kind = it.get("kind")
        if kind not in KINDS:
            continue
        row = data.setdefault(kind, {"count": 0, "beats": {}})
        row["count"] += 1
        row["rule"] = KINDS[kind][0]
        row["beats"][beat or "?"] = row["beats"].get(beat or "?", 0) + 1
        row["recent"] = (row.get("recent", []) + [{"on": today, "beat": beat, "note": str(it.get("note", ""))[:140]}])[-3:]
    try:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:
        pass


def writer_block(limit: int = 3) -> str:
    """Rules for the script writer, from the voice failures seen most often. Empty until something has failed."""
    rows = sorted(load().items(), key=lambda kv: -kv[1].get("count", 0))[:limit]
    rules = [f"{r['rule']} (heard {r['count']}x)" for _, r in rows if r.get("rule") and r.get("count", 0) >= 2]
    return ("\nVOICE FAILURES SEEN BEFORE (the voice reviewer rejected these deliveries; write so they cannot happen):\n- " + "\n- ".join(rules) + "\n") if rules else ""


def defaults(beat: str | None) -> dict:
    """Starting tuning for a beat, from its own repeated failures (3 or more), so the first take is already corrected."""
    out: dict = {}
    for kind, row in load().items():
        if row.get("beats", {}).get(beat or "?", 0) >= 3 and kind in KINDS:
            out.update({k: v for k, v in KINDS[kind][1].items() if k != "mood_boost"})
    return out


def tuning(issues: list[dict], prev: dict | None = None) -> dict:
    """Turn the reviewer's verdict into synth settings. Settings compound on a second retake but stay inside safe limits."""
    t = dict(prev or {})
    for it in issues:
        kind = it.get("kind")
        for k, v in KINDS.get(kind, ("", {}))[1].items():
            if k == "mood_boost":
                continue
            t[k] = round(min(1.6, max(0.6, (t.get(k, 1.0) * v) if k in ("pause_scale", "gap_scale", "pace_mult") and k in t else v)), 3)
        if kind == "wrong_mood" and it.get("mood") in MOODS:
            t["mood_override"] = it["mood"]
    return t


def apply(cfg: dict, tune: dict) -> dict:
    """A copy of the config whose Sarvam voice settings carry the tuning (the original is never changed)."""
    out = copy.deepcopy(cfg)
    vcfg = out["voices"][out.get("voice_language") or out["language"]]
    vcfg.setdefault("sarvam", {}).update(tune)
    return out


def _prompt(line: str, beat: str | None, emotion: str | None) -> str:
    return ("You are a voice director listening to a text-to-speech take for a short video. Written line: " + json.dumps(line, ensure_ascii=False)
            + f". Beat: {beat}. Emotion tag: {emotion}. Judge ONLY what you hear: (1) pauses: too short between sentences (rushed), too long, or one in the middle of a thought; "
            "(2) tone: natural like a person talking, or flat / robotic; (3) tag: does the delivery match the emotion tag. A good take passes: do not nitpick. "
            "Return JSON {\"ok\": true|false, \"issues\": [{\"kind\": one of " + ", ".join(KINDS) + ", \"mood\": optional one of " + ", ".join(MOODS) + " when kind is wrong_mood, \"note\": \"what you heard\"}]}.")


def listen(mp3: Path, line: str, beat: str | None, emotion: str | None) -> dict | None:
    """Ask Gemini to listen. -> {"ok", "issues"} or None when no key, no answer, or an unreadable reply."""
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        return None
    import requests
    body = {"contents": [{"role": "user", "parts": [{"text": _prompt(line, beat, emotion)},
                                                    {"inline_data": {"mime_type": "audio/mp3", "data": base64.b64encode(Path(mp3).read_bytes()).decode()}}]}],
            "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"}}
    for m in MODELS:
        try:
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent", headers={"x-goog-api-key": key}, json=body, timeout=90)
            if r.status_code != 200:
                continue
            text = "".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"])
            return parse(text)
        except Exception as e:
            log(f"voice review: {m} failed ({str(e)[:80]})")
    return None


def parse(text: str) -> dict | None:
    """The verdict from the model's reply; anything not understood counts as no verdict."""
    try:
        m = re.search(r"\{.*\}", text, re.S)
        d = json.loads(m.group(0)) if m else None
        if not isinstance(d, dict):
            return None
        issues = [i for i in (d.get("issues") or []) if isinstance(i, dict) and i.get("kind") in KINDS]
        return {"ok": bool(d.get("ok")) and not issues, "issues": issues}
    except Exception:
        return None


def polish(mp3: Path, line: str, beat: str | None, emotion: str | None, cfg: dict, retake, listen_fn=None) -> tuple[float | None, list[str]]:
    """Review the take; on a fail retake with the asked-for tuning (`retake(cfg2) -> seconds` rewrites mp3). -> (seconds of the final take or None when unchanged, notes)."""
    listen_fn = listen_fn or listen
    notes: list[str] = []
    tune = defaults(beat)
    seconds = None
    if tune:                                                          # a beat that keeps failing the same way starts corrected
        seconds = retake(apply(cfg, tune))
    for attempt in range(MAX_RETRIES + 1):
        verdict = listen_fn(mp3, line, beat, emotion)
        if verdict is None:
            return seconds, notes
        if verdict["ok"]:
            if attempt:
                notes.append(f"voice review: {beat} passed after {attempt} retake(s)")
            return seconds, notes
        record(beat, verdict["issues"])
        notes.append(f"voice review: {beat}: " + "; ".join(f"{i['kind']} ({i.get('note', '')[:50]})" for i in verdict["issues"]))
        if attempt == MAX_RETRIES:
            return seconds, notes
        tune = tuning(verdict["issues"], tune)
        seconds = retake(apply(cfg, tune))
    return seconds, notes
