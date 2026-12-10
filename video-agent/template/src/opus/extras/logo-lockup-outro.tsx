import React from 'react';
import {AbsoluteFill, Img, staticFile, useCurrentFrame} from 'remotion';
import {ease, lerp, prog} from '../core/ease';
import {useStage} from '../core/stage';
import {TFont, estWidth, tfonts} from '../core/text-kit';
import {defineMotion} from '../core/types';

/**
 * Logo outro: a big neon ring with a gap spins and shrinks to the centre, heals into a solid ring, the brand mark (initials tile or your logo image) replaces it with a tiny brake overshoot
 * and a one-time shockwave, the mark slides left and the wordmark's letters slide in one by one, then the motto fades in. Adapted from video-shotcraft
 * demos/outro/logo-shrink-wordmark-lockup (Apache-2.0, see THIRD_PARTY_NOTICES.md); the brand is passed in as props.
 */
type Props = {
  name: string;
  mark: string;
  src: string;
  motto: string;
  font: TFont;
  ink: string;
  accent: string;
};

const TOTAL = 132;
const NEG = '#0A0E16';
const arcPath = (c: number, r: number, a0: number, a1: number) => {
  const p = (a: number) => [c + r * Math.cos((a * Math.PI) / 180), c + r * Math.sin((a * Math.PI) / 180)];
  const [x0, y0] = p(a0);
  const [x1, y1] = p(a1);
  return `M${x0.toFixed(2)},${y0.toFixed(2)} A${r},${r} 0 ${Math.abs(a1 - a0) > 180 ? 1 : 0} 1 ${x1.toFixed(2)},${y1.toFixed(2)}`;
};
const seg = (t: number, a: number, b: number, e = ease.out) => prog(t, a, b, e);

const LogoLockupOutro: React.FC<Props> = ({name, mark, src, motto, font, ink, accent}) => {
  const frame = useCurrentFrame();
  const {w, u} = useStage();
  const t = Math.min(1, frame / (TOTAL - 1)); // the motion's own 132 frames, never the length of the video it sits in (agent/manifest.py stretches it with a warp)
  const DT = 1 / (TOTAL - 1);
  const icon = 150 * u;
  const gap = 30 * u;
  const fs = Math.min(86 * u, ((w * 0.86 - icon - gap) / Math.max(1, estWidth(name, 1, font, 0.03))));
  const wordW = estWidth(name, fs, font, 0.03);
  const shiftMax = -(icon + gap + wordW) / 2 + icon / 2;
  const rowLeft = shiftMax + icon / 2 + gap;

  const scaleAt = (x: number) => lerp(5.4, 1, seg(x, 0.02, 0.28, ease.inOut)) * (1 + Math.sin(seg(x, 0.26, 0.37, (v) => v) * Math.PI) * 0.06);
  const spinAt = (x: number) => -150 * seg(x, 0, 0.3, ease.out);
  const s = scaleAt(t);
  const shift = seg(t, 0.34, 0.47, ease.inOut) * shiftMax;
  const heal = seg(t, 0.1, 0.28, ease.sine);
  const markIn = seg(t, 0.24, 0.32, ease.sine);
  const trail = Math.min(1, Math.abs(scaleAt(t) - scaleAt(t - DT)) / 0.35);
  const wave = seg(t, 0.28, 0.46, ease.out);
  const haloR = lerp(150 * u, 34 * u, seg(t, 0.02, 0.3, ease.inOut));
  const haloA = 0.5 - 0.32 * seg(t, 0.3, 0.5, ease.out);
  const stagger = (0.7 - 0.46) / Math.max(1, [...name].length);

  const arcs = (a0: number, a1: number, col: string, sw: number, blur: number, opacity: number) => (
    <g opacity={opacity}>
      {[[a0, a1], [a0 + 180, a1 + 180]].map(([b0, b1], i) => (
        <path key={i} d={arcPath(15, 10.5, b0, b1)} fill="none" stroke={col} strokeWidth={sw} strokeLinecap="round" style={blur ? {filter: `blur(${blur}px)`} : undefined} />
      ))}
    </g>
  );
  const ring = (sc: number, rot: number, opacity: number, ghost = false) => (
    <div style={{position: 'absolute', left: '50%', top: '50%', width: icon, height: icon, margin: `${-icon / 2}px 0 0 ${-icon / 2}px`, transform: `translateX(${shift}px) scale(${sc})`, opacity}}>
      <svg viewBox="0 0 30 30" style={{position: 'absolute', inset: 0, width: '100%', height: '100%', overflow: 'visible', transform: `rotate(${rot}deg)`}}>
        {arcs(-32, 122, accent, 6.5, 2.5, (1 - heal) * 0.65)}
        {!ghost && arcs(-32, 122, ink, 3.4, 0, (1 - heal * 0.75) * (1 - markIn))}
        {!ghost && <circle cx={15} cy={15} r={10.5} fill="none" stroke={ink} strokeWidth={5.5} opacity={heal * (1 - markIn)} />}
      </svg>
      {!ghost && markIn > 0 ? (
        <div style={{position: 'absolute', inset: 0, opacity: markIn, borderRadius: icon * 0.24, overflow: 'hidden', background: accent, display: 'flex', alignItems: 'center', justifyContent: 'center', color: NEG, fontFamily: tfonts[font], fontWeight: 800, fontSize: icon * 0.42, letterSpacing: '-0.02em'}}>
          {src ? <Img src={/^(https?:|data:)/.test(src) ? src : staticFile(src)} style={{width: '100%', height: '100%', objectFit: 'cover'}} /> : mark}
        </div>
      ) : null}
    </div>
  );

  return (
    <AbsoluteFill style={{overflow: 'hidden'}}>
      <div style={{position: 'absolute', left: `calc(50% + ${shift}px - ${haloR}px)`, top: `calc(50% - ${haloR}px)`, width: haloR * 2, height: haloR * 2, borderRadius: '50%', opacity: haloA, background: `radial-gradient(circle, ${accent}66 0%, ${accent}1f 38%, ${accent}00 70%)`}} />
      {wave > 0 && wave < 1 ? (
        <div style={{position: 'absolute', left: `calc(50% - ${lerp(16 * u, 70 * u, wave) * 2.4}px)`, top: `calc(50% - ${lerp(16 * u, 70 * u, wave) * 2.4}px)`, width: lerp(32 * u, 140 * u, wave) * 2.4, height: lerp(32 * u, 140 * u, wave) * 2.4, borderRadius: '50%', boxSizing: 'border-box', border: `${lerp(2.2, 0.8, wave) * u}px solid ${ink}`, opacity: 0.55 * (1 - wave)}} />
      ) : null}
      {trail > 0.02 ? ring(scaleAt(t - 2 * DT), spinAt(t - 2 * DT), 0.16 * trail, true) : null}
      {trail > 0.02 ? ring(scaleAt(t - DT), spinAt(t - DT), 0.3 * trail, true) : null}
      {ring(s, spinAt(t), 1)}
      <div style={{position: 'absolute', left: `calc(50% + ${rowLeft}px)`, top: '50%', height: icon, marginTop: -icon / 2, display: 'flex', alignItems: 'center'}}>
        {[...name].map((ch, i) => {
          const k = seg(t, 0.46 + i * stagger, 0.56 + i * stagger);
          return <span key={i} style={{color: ink, fontFamily: tfonts[font], fontWeight: 700, fontSize: fs, letterSpacing: '0.03em', whiteSpace: 'pre', opacity: k, transform: `translateX(${lerp(8 * u, 0, k)}px)`, filter: k < 0.999 ? `blur(${(lerp(2.5, 0, k) * u).toFixed(2)}px)` : undefined}}>{ch}</span>;
        })}
      </div>
      {motto ? (
        <div style={{position: 'absolute', left: 0, right: 0, top: `calc(50% + ${icon * 0.75}px)`, textAlign: 'center', color: accent, fontFamily: tfonts.sans, fontWeight: 600, fontSize: 34 * u, letterSpacing: `${6 * u}px`, textTransform: 'uppercase', opacity: seg(t, 0.72, 0.84), transform: `translateY(${lerp(8 * u, 0, seg(t, 0.72, 0.86))}px)`}}>{motto}</div>
      ) : null}
    </AbsoluteFill>
  );
};

export const logoLockupOutro = defineMotion<Props>({
  id: 'logo-lockup-outro',
  title: 'Logo lockup outro',
  category: 'text',
  description: 'A big gapped ring spins and shrinks to the centre, heals, turns into the brand mark with a shockwave, slides left, and the wordmark letters slide in one by one; the motto fades in last.',
  source: ['video-shotcraft demos/outro/logo-shrink-wordmark-lockup (Apache-2.0, ShotCraft)'],
  useFor: 'The closing logo animation of a reel: give name, mark (initials) or src (logo image) and a short motto. Use as the last scene instead of stock footage.',
  durationInFrames: TOTAL,
  defaultProps: {name: 'AR Designs', mark: 'AR', src: '', motto: 'Websites that book guests', font: 'grotesk', ink: '#f3f5fb', accent: '#f0c040'},
  propDocs: {
    name: 'wordmark text, shown letter by letter',
    mark: 'initials in the mark tile (used when src is empty)',
    src: 'logo image (public/ path or https URL); replaces the initials',
    motto: 'short line under the lockup ("" for none)',
    font: 'font role',
    ink: 'wordmark and ring colour',
    accent: 'neon ring, mark tile and motto colour',
  },
  component: LogoLockupOutro,
  tags: ['logo', 'outro', 'brand', 'lockup', 'wordmark', 'ending', 'end card', 'ring', 'cta'],
});
