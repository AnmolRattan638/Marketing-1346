"""Make (and optionally post) one showcase reel: real pictures of a live sample site, moved by a fixed, hand-built layout, with a Sarvam voice.

    python -m showcase.make                      # render, sent to Telegram, nothing posted (with voice, except every second Thursday)
    python -m showcase.make --post               # also posted to the connected channels (agent/reel_post.py)
    python -m showcase.make --voice off --concept gym --stills 1,9  # offline design check
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import subprocess
import wave
from pathlib import Path

import numpy as np
from playwright.sync_api import sync_playwright

from agent import finish, notify, reel_post
from agent.common import load_config, log

from . import script

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "runs" / "showcase"
FPS, RATE = 30, script.RATE


def decode(path: Path) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-f", "s16le", "-ac", "1", "-ar", str(RATE), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, "<i2").astype(np.float32) / 32768


def voice(beats: list[dict], cfg: dict, silent: bool) -> list[np.ndarray]:
    if silent:
        return [np.zeros(1, np.float32) for _ in beats]
    from agent import sarvam
    scfg = {**cfg["voices"]["hi"]["sarvam"], "pace_mult": float(cfg.get("voice_speed", 1.1)), "pause_scale": 0.0, "mood_override": "warm"}
    out = []
    for i, b in enumerate(beats):
        mp3 = OUT / f"line{i}.mp3"
        sarvam.PREP[b["say"]] = b["say"]          # already written in Devanagari + English: no conversion call
        sarvam.synth(b["say"], mp3, scfg)
        out.append(decode(mp3))
    return out


def soundtrack(beats, starts, total, lines, path: Path) -> None:
    """Voice on top of quiet synthesised sounds (no licensed music): a soft pulse, a whoosh at each change, clicks on the taps."""
    a = np.zeros(int(total * RATE), np.float32)
    rng = np.random.default_rng(3)

    def add(at, sig, gain=1.0):
        i = int(at * RATE)
        if 0 <= i < len(a):
            a[i:i + len(sig)] += gain * sig[:len(a) - i]

    t = np.arange(int(.22 * RATE)) / RATE
    kick = np.sin(2 * np.pi * (55 + 38 * np.exp(-t * 30)) * t) * np.exp(-t * 17)
    for k in np.arange(0, total - .3, .6):
        add(k, kick, .09)
    n = int(.45 * RATE)
    whoosh = np.convolve(rng.standard_normal(n), np.ones(30) / 30, "same") * np.sin(np.pi * np.arange(n) / n) ** 2
    for s in starts[1:]:
        add(s - .2, whoosh, .22)
    c = np.arange(int(.08 * RATE)) / RATE
    click = np.sin(2 * np.pi * 1300 * c) * np.exp(-c * 65)
    at = dict(zip((b["id"] for b in beats), starts))
    for k in (at["first"] + 1.4, at["contact"] + 1.8, at["cta"] + 2.3):
        add(k, click, .3)
    if "pain" in at:                                   # a story: a boing when the character turns up, a pop for each message
        b = np.arange(int(.3 * RATE)) / RATE
        boing = np.sin(2 * np.pi * (220 * b + 70 * np.sin(2 * np.pi * 7 * b) / 7 + 500 * b * b)) * np.exp(-b * 9)
        pop = np.sin(2 * np.pi * (620 * c + 1900 * c * c)) * np.exp(-c * 55)
        for k in (.05, at["cta"] + .1):
            add(k, boing, .22)
        for n in range(4):
            add(at["pain"] + .15 + n * .5, pop, .25)
    for line, s in zip(lines, starts):
        add(s + .08, line)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(RATE)
        w.writeframes((np.clip(a, -1, 1) * 32767).astype("<i2").tobytes())


def render(concept: dict, beats, starts, total, out: Path, audio: Path | None = None, stills: list[float] | None = None) -> None:
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1080, "height": 1920})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto((HERE / "template.html").as_uri())
        page.evaluate("async()=>{await Promise.all(['800 40px Poppins','600 40px Poppins','700 40px Poppins','400 40px Poppins','700 40px Lora'].map(f=>document.fonts.load(f)))}")
        shots = json.loads((HERE / "shots" / f"{concept['kind']}.json").read_text(encoding="utf-8"))
        page.evaluate("([c,m,b,s,t])=>setup(c,m,b,s,t)", [concept, shots, beats, starts, total])
        if stills:
            for s in stills:
                page.evaluate(f"render({s})")
                page.screenshot(path=str(out.with_name(f"still_{s}.png")))
        else:
            ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-i", "-", "-i", str(audio),
                                   "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                                   "-ar", "48000", "-shortest", "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
            for i in range(int(total * FPS)):
                page.evaluate(f"render({i / FPS})")
                ff.stdin.write(page.screenshot(type="jpeg", quality=94))
            ff.stdin.close()
            if ff.wait() != 0:
                raise RuntimeError("ffmpeg could not encode the reel")
        if errors:
            raise RuntimeError(f"template error: {errors[0]}")
        browser.close()


def post(cfg: dict, video: Path, concept: dict, key_name: str, voiced: bool, caption: str, hook: str) -> dict | None:
    s, key = reel_post.settings(cfg), os.getenv("ZERNIO_API_KEY")
    if not s or not key:
        return None
    import requests
    return reel_post.post_all(requests, key, video, caption, hook, "Comment SITE to get yours.", s["platforms"],
                              run_key(key_name), dry=os.getenv("REEL_POST") == "dry", ai_label=s["ai_label"] and voiced)


def run_key(name: str) -> str:
    return f"{today().isoformat()}|showcase|{name}"


def stories() -> dict:
    return json.loads((HERE / "stories.json").read_text(encoding="utf-8"))


def today() -> dt.date:
    return (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=5, minutes=30)).date()


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("--concept", default="", choices=["", *script.ORDER])
    a.add_argument("--voice", default="auto", choices=["auto", "on", "off"])
    a.add_argument("--post", action="store_true")
    a.add_argument("--story", default="", help="a name from stories.json")
    a.add_argument("--scheduled", action="store_true", help="post today's planned story, or do nothing")
    a.add_argument("--stills", default="")
    args = a.parse_args()
    if args.scheduled:
        args.story = script.planned(dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=5, minutes=30), stories())
        if not args.story or reel_post.already(reel_post.STATE, run_key(args.story)):
            log("showcase: nothing to post now")
            return
        args.post = True
    OUT.mkdir(parents=True, exist_ok=True)
    cfg = load_config()
    concepts = json.loads((HERE / "concepts.json").read_text(encoding="utf-8"))
    story = stories()[args.story] if args.story else None
    name = args.story or args.concept or script.pick(today())
    voiced = (story is not None or script.voiced(today())) if args.voice == "auto" else args.voice == "on"
    c = concepts[story["concept"] if story else name]
    if story:
        c = {**c, "story": {"name": name, "bubbles": story["bubbles"]}}
    beats = story["beats"] if story else script.beats(c)
    caption = script.story_caption(story, c) if story else script.post_caption(c, voiced)
    hook = story["caption"][0] if story else f"Make your {c['kind']} website look like this"
    lines = voice(beats, cfg, silent=not voiced)
    starts, total = script.timeline(beats, [len(x) for x in lines])
    log(f"showcase: {name}, {'voice' if voiced else 'no voice'}, {total:.1f}s, beats at {starts}")
    video = OUT / f"showcase-{name}.mp4"
    if args.stills:
        render(c, beats, starts, total, video, stills=[float(x) for x in args.stills.split(",")])
        return
    soundtrack(beats, starts, total, lines, OUT / "sound.wav")
    render(c, beats, starts, total, video, audio=OUT / "sound.wav")
    finish.normalize(video)
    result = post(cfg, video, c, name, voiced, caption, hook) if args.post else None
    report = "\n".join(f"- {p}: {v}" for p, v in (result or {}).items())
    if args.post and not reel_post.needs_manual(result):
        notify.send_message(f"Showcase reel ({name}) posted:\n{report}\nReply to every SITE comment today.")
        return
    why = f"Not everything was posted, check before posting it yourself:\n{report}" if args.post else "Test run: nothing was posted."
    notify.send_video(video, f"Showcase reel ({name}, {'voice' if voiced else 'no voice'}). {why}")
    notify.send_message(caption)


if __name__ == "__main__":
    main()
