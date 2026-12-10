import React from 'react';
import {AbsoluteFill, useCurrentFrame} from 'remotion';
import {ease, lerp, prog} from '../core/ease';
import {useSafeId} from '../core/image-kit';
import {rng} from '../core/random';
import {useStage} from '../core/stage';
import {TFont, fitSize, tfonts} from '../core/text-kit';
import {defineMotion} from '../core/types';

/**
 * A big title lands (blur-slide), then a hand-drawn marker stroke is drawn left to right under its key word: tapered start, full middle, pointed end, a slight tilt and a dry-brush edge.
 * Adapted from video-shotcraft demos/typography/marker-underline-title (Apache-2.0, see THIRD_PARTY_NOTICES.md); re-written to be size-independent and driven by props.
 */
type Props = {
  lead: string;
  mark: string;
  tail: string;
  subtitle: string;
  font: TFont;
  size: number;
  underlineAt: number;
  seed: number;
  ink: string;
  accent: string;
};

const LEN = 252;
/** the stroke as one polygon: a slightly tilted centre line with a varying width (thin start, full middle, pointed end) */
const strokePath = (seed: number) => {
  const r = rng(seed);
  const N = 40;
  const wob = Array.from({length: N + 1}, () => r() - 0.5);
  const top: string[] = [];
  const bot: string[] = [];
  for (let i = 0; i <= N; i++) {
    const t = i / N;
    const x = t * LEN;
    const mid = 19 - t * 9 + Math.sin(t * Math.PI * 1.6 + 0.4) * 2.6 + wob[i] * 1.6;
    const wBase = 14 + Math.sin(t * Math.PI) * 6 - Math.max(0, t - 0.86) * 46 - Math.max(0, 0.06 - t) * 70;
    const w = Math.max(2.2, wBase + wob[i] * 3);
    top.push(`${x.toFixed(1)},${(mid - w / 2).toFixed(1)}`);
    bot.push(`${x.toFixed(1)},${(mid + w / 2).toFixed(1)}`);
  }
  return `M${top.join('L')}L${bot.reverse().join('L')}Z`;
};

const MarkerUnderlineTitle: React.FC<Props> = ({lead, mark, tail, subtitle, font, size, underlineAt, seed, ink, accent}) => {
  const frame = useCurrentFrame();
  const {w, u} = useStage();
  const uid = useSafeId('mu');
  const full = `${lead} ${mark} ${tail}`.trim();
  const fs = fitSize(full.length > 22 ? full.slice(0, Math.ceil(full.length / 2)) : full, size * u, w * 0.82, font);
  const line = (delay: number): React.CSSProperties => {
    const e = prog(frame, delay, delay + 20, ease.out);
    return {opacity: Math.min(1, e * 1.4), transform: `translateY(${(1 - e) * 36 * u}px)`, filter: e < 0.999 ? `blur(${((1 - e) * 8 * u).toFixed(2)}px)` : undefined};
  };
  const draw = prog(frame, underlineAt, underlineAt + 10, (t) => 1 - Math.pow(1 - t, 2.2));
  const push = lerp(1, 1.015, prog(frame, 0, 88, ease.sine));
  const sub = prog(frame, underlineAt + 12, underlineAt + 28, ease.out);
  return (
    <AbsoluteFill style={{alignItems: 'center', justifyContent: 'center', transform: `scale(${push})`}}>
      <div style={{width: w * 0.86, textAlign: 'center', fontFamily: tfonts[font], fontWeight: 700, fontSize: fs, color: ink, lineHeight: 1.16, letterSpacing: '-0.02em', textWrap: 'balance' as any}}>
        <div style={line(0)}>
          {lead ? `${lead} ` : ''}
          <span style={{fontStyle: 'italic', position: 'relative', display: 'inline-block'}}>
            {mark}
            <svg viewBox={`0 0 ${LEN} 44`} preserveAspectRatio="none" style={{position: 'absolute', left: '-5%', width: '110%', height: '0.4em', bottom: '-0.2em', overflow: 'visible'}}>
              <defs>
                <clipPath id={`${uid}c`}><rect x={0} y={-20} width={draw * (LEN + 6)} height={60} /></clipPath>
                <filter id={`${uid}f`} x="-5%" y="-40%" width="110%" height="180%" colorInterpolationFilters="sRGB">
                  <feTurbulence type="fractalNoise" baseFrequency="0.09 0.5" numOctaves={2} seed={7} result="warp" />
                  <feDisplacementMap in="SourceGraphic" in2="warp" scale={1.8} xChannelSelector="R" yChannelSelector="G" result="rough" />
                  <feTurbulence type="fractalNoise" baseFrequency="0.035 0.9" numOctaves={2} seed={19} result="grain" />
                  <feColorMatrix in="grain" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 -16 11.4" result="holes" />
                  <feComposite in="rough" in2="holes" operator="in" />
                </filter>
              </defs>
              {draw > 0 && <g clipPath={`url(#${uid}c)`}><path d={strokePath(seed)} fill={accent} fillOpacity={0.95} filter={`url(#${uid}f)`} /></g>}
            </svg>
          </span>
          {tail ? ` ${tail}` : ''}
        </div>
        {subtitle ? <div style={{...line(6), fontSize: fs * 0.42, fontWeight: 500, opacity: sub, marginTop: fs * 0.35, letterSpacing: 0}}>{subtitle}</div> : null}
      </div>
    </AbsoluteFill>
  );
};

export const markerUnderlineTitle = defineMotion<Props>({
  id: 'marker-underline-title',
  title: 'Marker underline title',
  category: 'text',
  description: 'A big title blur-slides in, then a hand-drawn marker stroke is drawn under its key word, left to right, with a dry-brush edge. An optional subtitle follows.',
  source: ['video-shotcraft demos/typography/marker-underline-title (Apache-2.0, ShotCraft)'],
  useFor: 'Underline the one word that matters in a hook or a payoff line ("Aapki website kaam kyun nahi karti"), in sync with the spoken word; set lead, mark, tail.',
  durationInFrames: 90,
  defaultProps: {lead: 'Meet the', mark: 'new', tail: 'website', subtitle: '', font: 'sans', size: 118, underlineAt: 30, seed: 77, ink: '#17181c', accent: '#1b1916'},
  propDocs: {
    lead: 'words before the underlined word',
    mark: 'the underlined (italic) word',
    tail: 'words after the underlined word ("" for none)',
    subtitle: 'small line under the title ("" for none)',
    font: 'font role',
    size: 'title size in px at 1080p',
    underlineAt: 'frame the stroke starts (10 frames to draw)',
    seed: 'stroke shape seed',
    ink: 'title colour',
    accent: 'marker colour',
  },
  component: MarkerUnderlineTitle,
  tags: ['title', 'underline', 'marker', 'highlight', 'emphasis', 'keyword', 'hook', 'handwritten', 'text'],
});
