import React from 'react';
import {AbsoluteFill, Easing, useCurrentFrame} from 'remotion';
import {ease, lerp, prog} from '../core/ease';
import {rng} from '../core/random';
import {useStage} from '../core/stage';
import {TFont, fitSize, tfonts} from '../core/text-kit';
import {defineMotion} from '../core/types';

/**
 * Anime impact frame on a word: a slow creep, a small wind-back, a 6-frame crash-zoom, then 3 frames of black-and-white negative with hand-drawn speed lines and a red/cyan split,
 * a decaying screen shake, and the caption lands. Adapted from video-shotcraft demos/effects/impact-feedback/AnimeImpact (Apache-2.0, see THIRD_PARTY_NOTICES.md): the dashboard card
 * target is replaced by a word, and the time-sampled motion blur by a single blur.
 */
type Props = {
  word: string;
  caption: string;
  font: TFont;
  size: number;
  impactAt: number;
  scaleEnd: number;
  ink: string;
  accent: string;
};

const inCubic = Easing.bezier(0.55, 0.055, 0.675, 0.19);
const IMPACT_LEN = 3;
const NEG_BACK = '#f4f2ee';
const NEG_INK = '#0d0e12';

const SpeedLines: React.FC<{phase: number; w: number; h: number}> = ({phase, w, h}) => {
  const cx = w / 2;
  const cy = h / 2;
  const R = Math.hypot(w, h);
  const r = rng(1000 + phase * 17);
  const wedge = (i: number, n: number, r0Min: number, r0Var: number, wMin: number, wVar: number) => {
    const ang = ((i + 0.5) / n) * Math.PI * 2 + (r() - 0.5) * 0.24;
    const r0 = r0Min + r() * r0Var;
    const half = (wMin + r() * wVar) / R;
    const p = (a: number, d: number) => `${cx + Math.cos(a) * d},${cy + Math.sin(a) * d}`;
    return `${p(ang, r0)} ${p(ang - half, R)} ${p(ang + half, R)}`;
  };
  const m = Math.min(w, h);
  const thick = Array.from({length: 34}, (_, i) => wedge(i, 34, m * 0.3, m * 0.21, m * 0.008, m * 0.02));
  const thin = Array.from({length: 22}, (_, i) => wedge(i + 0.37, 22, m * 0.39, m * 0.24, m * 0.002, m * 0.004));
  return (
    <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} style={{position: 'absolute', inset: 0}}>
      <defs>
        <radialGradient id="ip-fade" cx={cx} cy={cy} r={R * 0.38} gradientUnits="userSpaceOnUse">
          <stop offset="0.45" stopColor="#fff" stopOpacity="0" />
          <stop offset="0.75" stopColor="#fff" stopOpacity="1" />
        </radialGradient>
        <mask id="ip-mask"><rect width={w} height={h} fill="url(#ip-fade)" /></mask>
      </defs>
      <g mask="url(#ip-mask)">
        {thick.map((pts, i) => <polygon key={`a${i}`} points={pts} fill={i % 5 === 0 ? NEG_INK : NEG_BACK} />)}
        {thin.map((pts, i) => <polygon key={`b${i}`} points={pts} fill={NEG_BACK} opacity={0.85} />)}
      </g>
    </svg>
  );
};

const ImpactPunch: React.FC<Props> = ({word, caption, font, size, impactAt, scaleEnd, ink, accent}) => {
  const frame = useCurrentFrame();
  const {w, h, u} = useStage();
  const zoomStart = impactAt - 6;
  const wind = impactAt - 12;
  const recover = impactAt + IMPACT_LEN;
  const fs = fitSize(word, size * u, (w * 0.76) / scaleEnd, font);

  const camAt = (f: number) => {
    const creep = lerp(1, 1.012, prog(f, 0, wind, ease.inOut));
    const back = lerp(creep, 0.985, prog(f, wind, zoomStart, ease.inOut));
    const p = prog(f, zoomStart, impactAt, inCubic);
    return f < zoomStart ? back : lerp(0.985, scaleEnd, p);
  };
  const scale = camAt(frame);
  const impact = frame >= impactAt && frame < recover;
  const phase = impact ? frame - impactAt : 0;
  const flying = frame > zoomStart && frame < impactAt;
  const blur = flying ? Math.min(6 * u, Math.abs(camAt(frame) - camAt(frame - 0.6)) * 22 * u) : 0;

  const since = frame - recover;
  const env = since >= 0 ? 6 * u * Math.exp(-since / 2.2) : 0;
  const live = env > 0.12;
  const sx = live ? env * 0.7 * Math.sin(since * 2.5 + 0.6) : 0;
  const sy = live ? env * Math.cos(since * 2.9) : 0;
  const sr = live ? env * 0.04 * Math.sin(since * 3.3 + 1.7) : 0;
  const hit = frame >= recover ? 1 - prog(frame, recover, recover + 22, ease.out) : 0;
  const cap = prog(frame, recover + 6, recover + 20, ease.out);

  const Word: React.FC<{color: string; style?: React.CSSProperties}> = ({color, style}) => (
    <div style={{position: 'absolute', inset: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', fontFamily: tfonts[font], fontWeight: 800, fontSize: fs, color, letterSpacing: '-0.02em', textTransform: 'uppercase', ...style}}>{word}</div>
  );
  return (
    <AbsoluteFill style={{overflow: 'hidden'}}>
      <div style={{position: 'absolute', inset: 0, transform: `translate(${sx.toFixed(2)}px, ${sy.toFixed(2)}px) rotate(${sr.toFixed(3)}deg)`}}>
        {impact ? <div style={{position: 'absolute', inset: 0, background: NEG_BACK}} /> : null}
        <div style={{position: 'absolute', inset: 0, transform: `scale(${scale})`, filter: blur > 0.3 ? `blur(${blur.toFixed(2)}px)` : undefined}}>
          <Word color={impact ? NEG_INK : ink} style={frame >= recover ? {textShadow: `0 0 ${24 * u * hit}px ${accent}`} : undefined} />
        </div>
        {impact ? (
          <>
            {[{dx: -8 * u, dy: (phase % 2 ? -4 : 4) * u, c: '#ff2a4a'}, {dx: 8 * u, dy: (phase % 2 ? 4 : -4) * u, c: '#16e0ff'}].map((s, i) => (
              <div key={i} style={{position: 'absolute', inset: 0, mixBlendMode: 'multiply', transform: `translate(${s.dx}px, ${s.dy}px) scale(${scale})`}}><Word color={s.c} /></div>
            ))}
            <SpeedLines phase={phase} w={w} h={h} />
          </>
        ) : null}
      </div>
      {caption ? (
        <div style={{position: 'absolute', left: 0, right: 0, bottom: h * 0.24, textAlign: 'center', fontFamily: tfonts.sans, fontWeight: 600, fontSize: size * u * 0.26, color: ink, opacity: cap, transform: `translateY(${(1 - cap) * 24 * u}px)`}}>{caption}</div>
      ) : null}
    </AbsoluteFill>
  );
};

export const impactPunch = defineMotion<Props>({
  id: 'impact-punch',
  title: 'Impact punch',
  category: 'fx',
  description: 'A word creeps, winds back, crash-zooms in and hits: three frames of black-and-white negative with speed lines and a red/cyan split, a decaying screen shake, then a caption lands.',
  source: ['video-shotcraft demos/effects/impact-feedback/AnimeImpact (Apache-2.0, ShotCraft)'],
  useFor: 'One hard hit on a single word (a shocking number, "GALAT", "STOP") on the beat of the spoken word; keep it to once per video.',
  durationInFrames: 90,
  defaultProps: {word: 'Bookings', caption: 'Guests leave while you sleep', font: 'display', size: 190, impactAt: 34, scaleEnd: 1.9, ink: '#f4f2ee', accent: '#f0c040'},
  propDocs: {
    word: 'the word that gets hit (one short word; it is upper-cased)',
    caption: 'line that lands after the hit ("" for none)',
    font: 'font role of the word',
    size: 'word size in px at 1080p before the zoom',
    impactAt: 'frame of the impact (the zoom starts 6 frames earlier)',
    scaleEnd: 'final zoom factor',
    ink: 'word colour',
    accent: 'glow colour after the hit',
  },
  component: ImpactPunch,
  tags: ['impact', 'punch', 'hit', 'zoom', 'shake', 'negative', 'anime', 'emphasis', 'keyword', 'shock', 'fx'],
});
