import React, { useMemo } from "react";
import { AbsoluteFill, Img, interpolate, OffthreadVideo, Sequence, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { THEME } from "./theme";
import { alphaScale } from "./presenterGeometry";

export interface VideoCut {
  f: number; n: number;                // global start frame and length in frames
  src: string;                         // the source clip (private library)
  from: number;                        // seconds into the source
  rate: number; zoom: number;
  alpha?: boolean;                     // a transparent clip (person + table only): drawn in FRONT of the scene's own background, bottom-anchored
  logo?: boolean;                      // your logo sits on the wall behind him for this cut (agent/avatar.py picks a few)
  frame: "full" | "compact" | "none";  // full: big presenter in the lower screen; compact: smaller, under a full-screen picture; none: hook / logo end
}

export interface PresenterSpec {
  mode?: "video";                      // real clips of the character (agent/clips.py); without it the round still-image window below is used
  clips?: VideoCut[];
  logo?: string;                       // the logo file for the wall behind him
  frame?: { fullHeight?: number; compactHeight?: number; objectY?: number; alphaFull?: number; alphaCompact?: number; stage?: number };
  src: string[];                       // the poses (agent/avatar.py stages them)
  energy: number[];                    // voice loudness 0..1 for EVERY frame of the whole reel
  cuts: { f: number; i: number }[];    // from frame f the pose is src[i] (a new pose on every scene and every few seconds, like a camera cut)
  word?: { text: string; f: number; n: number; y?: number };   // a giant word BEHIND his head (drawn under his cut-out, so the head and shoulders overlap the letters)
  orbit?: { chips: string[]; f: number; n: number; y?: number };   // real chat facts circling him in the opening: the back half passes behind him, the front half crosses over his chest
  hide: [number, number][];            // frame ranges where the character is not drawn (the hook, the big avatar scenes, the logo end)
}

const SIZE = 300;                      // px, the round presenter window; bottom-left, under the captions and clear of the Reels buttons on the right

// The masked presenter, on screen the whole reel. The mouth is covered so nothing needs lip-sync: the voice shows as a nod when a sentence starts, a lift and swell
// while he speaks, a glow ring that follows the loudness, and a slow breathing sway when he is quiet. The pose changes at every scene and every few seconds.
// Your logo on the wall BEHIND the presenter, right of the headline (no cutout needed: it is drawn under him, his clip fades in over its lower edge, so it reads as part of the set).
// It fades in, floats slowly, and carries a soft shadow plus a faint gold glow so it looks lit by the room.
const WallLogo: React.FC<{ src: string }> = ({ src }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const a = interpolate(frame, [0, 10], [0, 1], { extrapolateRight: "clamp" });
  const size = 300;
  return (
    <Img src={staticFile(src)} style={{ position: "absolute", left: 1080 - size - 24, top: 440 + Math.sin(t * 1.1) * 9, width: size, height: size, opacity: 0.82 * a,
      transform: `rotate(-5deg) scale(${0.94 + 0.06 * a + Math.sin(t * 0.8) * 0.008})`, filter: `drop-shadow(0 28px 36px rgba(0,0,0,0.65)) drop-shadow(0 0 46px ${THEME.glow})` }} />
  );
};

// A transparent clip: the person and the table only, bottom-anchored in front of whatever the scene draws, so the scene's picture is the whole background around him.
// Every cut lands with a quick punch-in and a soft gold flash behind him, which hides the jump between two clips (the head is never in exactly the same place).
const AlphaCut: React.FC<{ c: VideoCut; full: number; compact: number; fps: number }> = ({ c, full, compact, fps }) => (
  <Sequence from={c.f} durationInFrames={Math.max(1, c.n)} layout="none"><AlphaInner c={c} full={full} compact={compact} fps={fps} /></Sequence>
);

const AlphaInner: React.FC<{ c: VideoCut; full: number; compact: number; fps: number }> = ({ c, full, compact, fps }) => {
  const f = useCurrentFrame();
  const scale = alphaScale(c, f, full, compact);      // the cut's zoom, a slow push-in while it plays and the punch at the cut (agent/clips.py picks the zoom, graphics/presenterGeometry.ts is shared with the captions)
  const flash = interpolate(f, [0, 2, 8], [0, 0.55, 0], { extrapolateRight: "clamp" });
  const fadeIn = interpolate(f, [0, 3], [0.35, 1], { extrapolateRight: "clamp" });
  return (
    <>
      <AbsoluteFill style={{ background: `radial-gradient(60% 45% at 50% 62%, ${THEME.accent} 0%, transparent 70%)`, opacity: flash * 0.6, mixBlendMode: "screen" }} />
      <AbsoluteFill style={{ opacity: fadeIn, transform: `scale(${scale})`, transformOrigin: "50% 100%" }}>
        <OffthreadVideo src={staticFile(c.src)} muted transparent startFrom={Math.round(c.from * fps)} playbackRate={c.rate}
          style={{ position: "absolute", left: "-33.3333%", top: 0, width: "166.6667%", height: "100%", objectFit: "cover" }} />      {/* the clip is 1800 wide: the table runs past the frame, so it reaches both edges at any size */}
      </AbsoluteFill>
    </>
  );
};

// The presenter as real clips: the cut under each moment of the reel, in the lower screen, with the top edge melting into the backdrop.
const BehindWord: React.FC<{ w: NonNullable<PresenterSpec["word"]> }> = ({ w }) => {
  const frame = useCurrentFrame() - w.f;
  const { fps } = useVideoConfig();
  const pop = spring({ frame, fps, config: { damping: 14, stiffness: 120, mass: 0.8 } });
  const out = interpolate(frame, [w.n - 8, w.n], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const size = Math.min(320, 1020 / (0.82 * Math.max(3, w.text.length)));      // wide faces: the whole word always fits the 1080 frame
  return (
    <div style={{ position: "absolute", left: 0, right: 0, top: (w.y ?? 1010) - size / 2, textAlign: "center", fontFamily: "Impact, 'Arial Black', sans-serif", fontWeight: 900, fontSize: size, lineHeight: 1, letterSpacing: 6,
      color: THEME.accent2, opacity: 0.95 * Math.min(1, pop * 1.6) * out, transform: `scale(${0.8 + 0.2 * Math.min(1, pop)})`, textShadow: `0 0 60px ${THEME.glow}`, WebkitTextStroke: `3px ${THEME.accent}` }}>{w.text}</div>
  );
};

// Chat bubbles on a tilted ellipse around his head and chest. Back half (sin<0): smaller, dimmer, drawn BEFORE his clips so his head covers them; front half: drawn after, crossing over him.
const OrbitChips: React.FC<{ o: NonNullable<PresenterSpec["orbit"]>; front: boolean }> = ({ o, front }) => {
  const frame = useCurrentFrame() - o.f;
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const pop = spring({ frame, fps, config: { damping: 13, stiffness: 110, mass: 0.9 } });
  const out = interpolate(frame, [o.n - 8, o.n], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const cy = o.y ?? 1100;      // the front pass crosses his chest, never his face
  return (
    <>
      {o.chips.map((c, i) => {
        const a = t * 0.85 + (i / o.chips.length) * Math.PI * 2 + 0.5;
        const depth = (Math.sin(a) + 1) / 2;                          // 0 = behind him, 1 = in front
        if ((depth > 0.5) !== front) return null;
        const x = Math.cos(a) * 320, y = Math.sin(a) * 120;
        return (
          <div key={i} style={{ position: "absolute", left: 540, top: cy, padding: "14px 30px", borderRadius: "28px 28px 28px 6px", whiteSpace: "nowrap", background: THEME.card, border: `2px solid ${THEME.accent2}`,
            color: THEME.text, fontFamily: "Montserrat, 'Arial Black', sans-serif", fontWeight: 800, fontSize: 38, boxShadow: "0 14px 34px rgba(0,0,0,.6)",
            opacity: Math.min(1, pop * 1.8) * out * (0.55 + 0.45 * depth), transform: `translate(-50%, -50%) translate(${x}px, ${y}px) scale(${(0.7 + 0.4 * depth) * Math.min(1, pop)})` }}>{c}</div>
        );
      })}
    </>
  );
};

const VideoPresenter: React.FC<{ spec: PresenterSpec }> = ({ spec }) => {
  const { fps } = useVideoConfig();
  const fr = spec.frame ?? {};
  return (
    <AbsoluteFill style={{ pointerEvents: "none", zIndex: 10 }}>      {/* under the captions (zIndex 30): his body never hides a spoken word */}
      {spec.orbit ? <Sequence from={spec.orbit.f} durationInFrames={Math.max(1, spec.orbit.n)} layout="none"><OrbitChips o={spec.orbit} front={false} /></Sequence> : null}
      {spec.word ? <Sequence from={spec.word.f} durationInFrames={Math.max(1, spec.word.n)} layout="none"><BehindWord w={spec.word} /></Sequence> : null}
      {(spec.clips ?? []).filter((c) => c.frame !== "none").map((c, i) => {
        if (c.alpha) return <AlphaCut key={i} c={c} full={fr.alphaFull ?? 0.66} compact={fr.alphaCompact ?? 0.6} fps={fps} />;
        const h = c.frame === "full" ? fr.fullHeight ?? 1160 : fr.compactHeight ?? 680;
        return (
          <Sequence key={i} from={c.f} durationInFrames={Math.max(1, c.n)} layout="none">
            {c.logo && spec.logo ? <WallLogo src={spec.logo} /> : null}
            <div style={{ position: "absolute", left: 0, right: 0, bottom: 0, height: h, overflow: "hidden",
              WebkitMaskImage: "linear-gradient(to bottom, transparent 0%, #000 12%)", maskImage: "linear-gradient(to bottom, transparent 0%, #000 12%)" }}>
              <OffthreadVideo src={staticFile(c.src)} muted startFrom={Math.round(c.from * fps)} playbackRate={c.rate}
                style={{ position: "absolute", left: 0, top: 0, width: "100%", height: "100%", objectFit: "cover", objectPosition: `50% ${fr.objectY ?? 9}%`, transform: `scale(${c.zoom})`, transformOrigin: "50% 40%" }} />
            </div>
          </Sequence>
        );
      })}
      {spec.orbit ? <Sequence from={spec.orbit.f} durationInFrames={Math.max(1, spec.orbit.n)} layout="none"><OrbitChips o={spec.orbit} front /></Sequence> : null}
    </AbsoluteFill>
  );
};

export const Presenter: React.FC<{ spec: PresenterSpec }> = ({ spec }) => (spec.mode === "video" ? <VideoPresenter spec={spec} /> : <StillPresenter spec={spec} />);

const StillPresenter: React.FC<{ spec: PresenterSpec }> = ({ spec }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const e = (i: number) => spec.energy[Math.max(0, Math.min(spec.energy.length - 1, i))] ?? 0;
  const loud = (e(frame - 2) + e(frame - 1) + e(frame) + e(frame + 1) + e(frame + 2)) / 5;

  // a sentence starting after a pause = a small nod
  const onsets = useMemo(() => {
    const out: number[] = [];
    for (let i = 8; i < spec.energy.length; i++) {
      const before = (spec.energy[i - 8] + spec.energy[i - 6] + spec.energy[i - 4] + spec.energy[i - 2]) / 4;
      if (before < 0.12 && spec.energy[i] > 0.35 && (!out.length || i - out[out.length - 1] > 12)) out.push(i);
    }
    return out;
  }, [spec.energy]);
  const last = onsets.filter((o) => o <= frame).pop();
  const x = last == null ? 9 : (frame - last) / 9;
  const nod = x >= 1 ? 0 : Math.sin(Math.PI * x) * 12;

  const range = spec.hide.find(([a, b]) => frame >= a - 6 && frame < b + 6);
  const shown = !range;
  const hiddenFade = range ? interpolate(frame, [range[0] - 6, range[0]], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) : 1;
  const lastHideEnd = spec.hide.filter(([, b]) => b <= frame).map(([, b]) => b).pop() ?? 0;
  const pop = spring({ frame: frame - lastHideEnd, fps, config: { damping: 11, stiffness: 140 } });
  if (!shown && hiddenFade <= 0) return null;

  let cur = 0;
  let curFrom = 0;
  for (const c of spec.cuts) if (c.f <= frame) { cur = c.i; curFrom = c.f; }
  const prevCut = spec.cuts.filter((c) => c.f < curFrom).pop();
  const fade = interpolate(frame, [curFrom, curFrom + 6], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  const breathe = 1 + 0.012 * Math.sin(t * 1.9);
  const scale = breathe + 0.035 * loud + (nod ? 0.012 : 0);
  const rot = 2.4 * Math.sin(t * 0.9) + 1.2 * Math.sin(t * 2.3 + 1) + loud * 1.4 * Math.sin(t * 9);
  const dx = 7 * Math.sin(t * 1.1);
  const dy = 4 * Math.sin(t * 1.7) - loud * 9 + nod;
  const ring = 0.35 + 0.65 * loud;
  const imgW = SIZE * 1.12;
  const img = (src: string, opacity: number) => (
    <Img src={staticFile(src)} style={{ position: "absolute", width: imgW, height: imgW * (1250 / 1050), left: SIZE / 2 - imgW / 2 + dx * 0.8, top: SIZE / 2 - imgW * (1250 / 1050) * 0.36 + dy * 0.6, opacity }} />
  );
  return (
    <AbsoluteFill style={{ opacity: shown ? 1 : hiddenFade, pointerEvents: "none" }}>
      <div
        style={{
          position: "absolute", left: 36, bottom: 85, width: SIZE, height: SIZE, borderRadius: "50%", overflow: "hidden", background: THEME.bgTop,
          transform: `translate(${dx}px, ${dy}px) rotate(${rot}deg) scale(${scale * (0.55 + 0.45 * Math.min(1, pop))})`,
          border: `6px solid ${THEME.accent}`, boxShadow: `0 0 ${24 + 46 * ring}px ${6 + 12 * ring}px rgba(255,255,255,${0.10 + 0.20 * ring}), 0 10px 40px rgba(0,0,0,0.55)`,
        }}
      >
        {prevCut && fade < 1 ? img(spec.src[prevCut.i] ?? spec.src[0], 1) : null}
        {img(spec.src[cur] ?? spec.src[0], fade)}
      </div>
    </AbsoluteFill>
  );
};
