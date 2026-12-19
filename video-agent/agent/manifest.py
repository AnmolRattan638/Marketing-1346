"""Build the Remotion manifest.json (claude-remotion-skill format) from the built scenes."""
from __future__ import annotations

import math
import re
import shutil
from datetime import date

from .sfx_plan import assign_files, kinds_available
from .brand import load_palette
from .common import ROOT, WORK, log, outro_seconds
from . import proof as _proof


def _orbit_chips(plan: dict) -> list[str]:
    """The chat chips that circle him in the opening: from the proof this reel shows (else today's rotating proof); empty when no proof is usable."""
    for sc in plan["scenes"]:
        mock = (sc.get("graphic") or {}).get("mock") or {}
        if mock.get("type") == "proof" and mock.get("items"):
            return _proof.orbit_chips(str(mock["items"][0]))
    return _proof.orbit_chips(_proof.pick(str(plan.get("title", "")) + date.today().isoformat()))


def _stage_sfx(types: set) -> None:
    (WORK / "sfx").mkdir(parents=True, exist_ok=True)
    for t in types:
        src = ROOT / "assets" / "sfx" / f"{t}.mp3"
        if not src.exists():
            src = ROOT / "assets" / "sfxkit" / f"{t}.mp3"          # a sound from the SFX kit
        custom = ROOT / "assets" / "sfx_custom" / f"{t}.wav"
        if not src.exists() and custom.exists():                   # a sound from your own pack (agent/sfxcustom.py)
            shutil.copy(custom, WORK / "sfx" / f"{t}.wav")
            continue
        shutil.copy(src, WORK / "sfx" / f"{t}.mp3")


def _stage_music(cfg: dict):
    tracks = sorted((ROOT / "assets" / "music").glob("*.mp3"))
    if not tracks:
        log("no tracks in assets/music, video will have no music bed")
        return None
    track = tracks[date.today().toordinal() % len(tracks)]
    (WORK / "music").mkdir(parents=True, exist_ok=True)
    shutil.copy(track, WORK / "music" / "bed.mp3")
    m = cfg["music"]
    return {"src": "assets/run/music/bed.mp3", "baseVolume": m["base_volume"], "duckTo": m["duck_to"]}


def _stage_logo(cfg: dict):
    """Your logo as a small bug on every frame (config.json -> logo). None when disabled or the file is missing."""
    lg = cfg.get("logo") or {}
    src = ROOT / "assets" / "brand" / "logo.png"
    if not lg.get("enabled") or not src.exists():
        return None
    (WORK / "brand").mkdir(parents=True, exist_ok=True)
    shutil.copy(src, WORK / "brand" / "logo.png")
    return {"src": "assets/run/brand/logo.png", **{k: lg[k] for k in ("position", "size", "opacity", "marginX", "marginY") if k in lg}}


def sfx_stems() -> set:
    return {p.stem for p in (ROOT / "assets" / "sfx").glob("*.mp3")}


def available_sfx() -> set:
    """The cue KINDS the planner may use (whoosh, pop, click, riser, impact); the concrete files are chosen per cue by sfx_plan.assign_files."""
    return kinds_available(sfx_stems())


def _outro(cfg: dict):
    """The logo for the closing animation: needs look.outro_logo and your logo file; None = no outro."""
    if not (cfg.get("look") or {}).get("outro_logo", True):
        return None
    lg = _stage_logo({**cfg, "logo": {**(cfg.get("logo") or {}), "enabled": True}})
    return lg


LOCKUP_FRAMES = 132      # the logo-lockup-outro motion's own length (template/src/opus/extras/logo-lockup-outro.tsx)


def lockup_outro(logo: dict, plan: dict, cfg: dict, fps: int, cues: list) -> dict:
    """The closing scene: the ring shrinks into your mark, the wordmark slides in letter by letter, the motto fades in. The motion is 132 frames long; a warp stretches it to look.outro_lockup_seconds
    and holds its last frame for the final 14 so the fade to black starts on a finished lockup."""
    brand = cfg.get("brand") or {}
    name = str(brand.get("name") or "AR Designs").strip()[:20]
    mark = str(brand.get("mark") or "".join(w[0] for w in name.split()[:2]) or name[:2]).strip()[:3].upper()
    motto = str(brand.get("motto") or plan.get("cta", {}).get("text") or "").strip()[:34]
    n = math.ceil(outro_seconds(cfg) * fps)
    return {
        "id": "outro", "component": "sequences/GraphicScene", "duration": round(n / fps, 4), "narration": None,
        "sfx": [{k: c[k] for k in ("src", "atSecond", "volume")} for c in cues],
        "props": {"layout": "opus", "words": [], "fadeOutFrames": 12, "times": {"heading": 0.1, "mock": 0, "items": [], "chips": 0},
                  "opus": {"id": "logo-lockup-outro", "props": {"name": name, "mark": mark, "src": logo["src"], "motto": motto}, "colorProps": ["ink", "accent"],
                           "warp": [[0, 0], [max(1, n - 14), LOCKUP_FRAMES - 1]], "full": True}},
    }


def build_manifest(plan: dict, built: list[dict], cfg: dict, look: dict | None = None) -> dict:
    v = cfg["video"]
    fps = v["fps"]
    spans = [b["narration_seconds"] + v["tail_seconds"] for b in built]      # progress bar: how far through the narrated part each scene is
    prog = [sum(spans[:k]) / (sum(spans) or 1) for k in range(len(spans) + 1)]
    outro = _outro(cfg)
    scenes = []
    used_sfx: set = set()
    stems = sfx_stems()
    outro_cues = [{"type": "pop", "atSecond": 0.35, "volume": 0.5}] if outro and "pop" in kinds_available(stems) else []
    from . import pixel_plan
    for i, fx_px in pixel_plan.plan([sc.get("beat") for sc in plan["scenes"]], [b["narration_seconds"] + v["tail_seconds"] for b in built], [b.get("words") or [] for b in built], [bool(b.get("graphic")) for b in built], cfg, str(plan.get("title", ""))).items():
        built[i]["fx"] = list(built[i].get("fx") or []) + [fx_px]
        if "pop" in kinds_available(sfx_stems()):
            built[i]["sfx"] = list(built[i].get("sfx") or []) + [{"type": "pop", "atSecond": fx_px["atSecond"], "volume": 0.45}]      # the overlay lands with a sound
        # pixel overlays (pixelfx): confetti on the CTA, coins on a payoff, a poof on a fix
    assign_files([b["sfx"] for b in built] + [outro_cues], stems, seed=str(plan.get("title", "")))      # a different file per cue, none more than 3 times in the reel
    from . import sfxcustom
    sfxcustom.add(built)                      # every animation-style effect plays one of your own sounds (compulsory)
    from . import avatar
    avatar.apply(built, cfg, fps, lambda b: math.ceil((b["narration_seconds"] + v["tail_seconds"]) * fps))
    from . import effects_rule
    caps = effects_rule.caption_plan([bool(b.get("graphic")) for b in built], (look or {}).get("caption", "pill"), str(plan.get("title", "")), effects_rule.explode_slot([sc.get("beat") for sc in plan["scenes"]], [bool(b.get("graphic")) for b in built], {i for i, b in enumerate(built) if (((b.get("graphic") or {}).get("mock") or {}).get("type") == "proof")})) if look else []      # >= 3 different caption styles per reel
    for i, b in enumerate(built):
        # Round up to whole frames so Remotion's total length equals the sum of scenes.
        frames = math.ceil((b["narration_seconds"] + v["tail_seconds"]) * fps)
        props = {"words": b["words"]}
        if b.get("graphic"):                                # motion-graphic scene: no footage, the layout draws the picture
            props.update(b["graphic"])
            props.pop("sfx", None)
            props["progress"] = [round(prog[i], 4), round(prog[i + 1], 4)]
            props["showProgress"] = bool((cfg.get("look") or {}).get("progress_bar", True))
        else:
            props.update({"clip": b["clip"]["path"], "clipSeconds": b["clip"]["seconds"]})
        beats = b.get("beats") or []
        props["emphasis"] = [w for w, _ in beats]          # words the captions colour and the picture pulses on, same moments as the pop/riser
        props["pulses"] = [round(t, 3) for _, t in beats]
        fx = b.get("fx") or []
        props["fx"] = fx                                   # stat / glitch / title / lower_third / shake, each at a spoken word
        props["transitionIn"] = b.get("transition", "settle")
        if look:
            props["captionStyle"] = caps[i]
        if i == len(built) - 1 and not b.get("graphic"):
            kw = next((w for w in re.findall(r"\b[A-Z][A-Z0-9]{2,}\b", " ".join(str(w.get("text", "")) for w in b.get("words") or []))), None)
            if kw:                                          # the "comment KEYWORD" line: the keyword in metallic gold with a light sweep
                props["captionStyle"] = "goldcta"
                props["emphasis"] = list(props["emphasis"]) + [kw]
        if b.get("camera"):
            props["camera"] = b["camera"]               # directed zoom / pan on the footage (agent/camera_plan.py)
        if b.get("zones"):
            props["captionZones"] = b["zones"]          # smart placement: where the captions sit, moment by moment (agent/caption_zones.py)
        props["pulses"] += [f["atSecond"] for f in fx if f["type"] in ("stat", "glitch", "title")]     # the picture hits with the graphic
        from . import cadence, classic
        if not classic.active():
            props["pulses"] += cadence.fill(list(props["pulses"]), frames / fps, b.get("words"))      # a picture change at least every ~2.6 s
        props["pulses"].sort()
        if (cfg.get("fx") or {}).get("grain"):
            props["grain"] = cfg["fx"]["grain"]
        if i == len(built) - 1 and not outro:
            props["fadeOutFrames"] = 10                    # the only fade to black: the end of the video
        if i == len(built) - 1 and plan.get("cta", {}).get("text") and not outro:
            props["overlayText"] = plan["cta"]["text"]
        used_sfx |= {c["file"] for c in b["sfx"]}
        scenes.append({
            "id": b["id"],
            "component": "sequences/GraphicScene" if b.get("graphic") else "sequences/FootageScene",
            "duration": round(frames / fps, 4),
            "narration": b["narration"],
            "sfx": [{k: c[k] for k in ("src", "atSecond", "volume")} for c in b["sfx"]],
            "props": props,
        })
    if outro:                                              # always end on your logo animation, never on whatever stock clip was left
        look_cfg = cfg.get("look") or {}
        if look_cfg.get("outro_style", "lockup") == "lockup":
            scenes.append(lockup_outro(outro, plan, cfg, fps, outro_cues))
        else:
            secs = outro_seconds(cfg)
            scenes.append({
                "id": "outro", "component": "sequences/GraphicScene", "duration": round(math.ceil(secs * fps) / fps, 4), "narration": None,
                "sfx": [{k: c[k] for k in ("src", "atSecond", "volume")} for c in outro_cues],
                "props": {"layout": "logo", "words": [], "logo": outro["src"], "cta": plan.get("cta", {}).get("text", ""), "fadeOutFrames": 12,
                          "times": {"heading": 0.1, "mock": 0, "items": [], "chips": 0}},
            })
        used_sfx |= {c["file"] for c in outro_cues}
    _stage_sfx(used_sfx)
    total = sum(s["duration"] for s in scenes)
    if total > 60:
        log(f"warning: video is {total:.0f}s, longer than a typical short")
    presenter = avatar.presenter(built, [math.ceil((b["narration_seconds"] + v["tail_seconds"]) * fps) for b in built], cfg, fps, bool(outro), [str(sc.get("narration") or "") for sc in plan["scenes"]], [sc.get("beat") for sc in plan["scenes"]], [b.get("words") or [] for b in built], _orbit_chips(plan))
    return {
        **({"presenter": presenter} if presenter else {}),
        "video": {"id": "daily", "width": v["width"], "height": v["height"], "fps": fps,
                  "title": plan["title"]},
        "audio": {"music": _stage_music(cfg)},
        "brand": {"logo": _stage_logo(cfg)},
        "look": {"palette": (look or {}).get("palette") or load_palette(cfg), "caption": (look or {}).get("caption", "pill"), "bg": (look or {}).get("bg", "specks"), "vignette": (look or {}).get("vignette", 0.38), "signature": (look or {}).get("signature", True), "name": (look or {}).get("name"), "paletteName": (look or {}).get("palette_name")},
        "scenes": scenes,
    }
