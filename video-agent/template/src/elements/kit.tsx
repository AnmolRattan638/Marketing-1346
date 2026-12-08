import React from "react";
import { interpolate, interpolateColors, useCurrentFrame, useVideoConfig } from "remotion";
import { pop } from "../graphics/anim";
import { FONT_HEAD, THEME } from "../graphics/theme";

// ELEMENT KIT. The animated parts of the 61 Locomotion templates (template/src/locomotion/templates), taken out of their demo content and their 960x540 landscape
// card: every element is drawn for the 1080x1920 reel, takes its words from the script only, and lands on a spoken word (`at` / `times` are seconds from the scene start,
// the same way captions, headings and mock-ups are timed). Spring constants and offsets are the templates' own; the source template is named on each element.
// No element contains a name, a price, a quote or a figure of its own.

export const SPR = {
  card: { stiffness: 180, damping: 18 },      // appointment-booking, job-posting, before-after: a card settles
  row: { stiffness: 180, damping: 16 },       // before-after, changelog, cart-animation, step-explainer: a row slides in
  node: { stiffness: 200, damping: 16 },      // patient-journey, payment-flow: a step appears
  bounce: { stiffness: 200, damping: 14 },    // appointment-booking confirm, launch-day button, metric-card badge
  hit: { stiffness: 300, damping: 10 },       // achievement-unlock, level-up, milestone-counter: an icon or stamp lands
  count: { stiffness: 120, damping: 18 },     // metric-card, milestone-counter: a number rolls up
  bar: { stiffness: 150, damping: 14 },       // bar-chart-reveal: bars grow
};
const RADIUS = 36;
const SERIF_UP = { fontFamily: FONT_HEAD, fontWeight: 800, textTransform: "uppercase" as const };

const useP = (at: number, cfg: { stiffness: number; damping: number }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  return pop(frame, fps, at, { ...cfg, mass: 0.8 });
};
const useFrameFps = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  return { frame, fps };
};
export const timeAt = (times: number[] | undefined, i: number, base: number, step = 0.55) => (times && times[i] !== undefined ? times[i] : base + i * step);

// A card that settles into place (appointment-booking / job-posting / before-after: opacity + a short rise).
export const KCard: React.FC<{ at: number; w?: number; pad?: number; children?: React.ReactNode; hot?: boolean; style?: React.CSSProperties }> = ({ at, w = 920, pad = 44, children, hot, style }) => {
  const s = useP(at, SPR.card);
  return (
    <div
      style={{
        width: w, padding: pad, borderRadius: RADIUS, backgroundColor: THEME.card, border: `2px solid ${hot ? THEME.accent : THEME.cardEdge}`,
        boxShadow: `0 0 60px ${THEME.glowSoft}`, opacity: Math.min(1, s * 1.4), transform: `translateY(${(1 - s) * 28}px) scale(${0.96 + 0.04 * s})`, ...style,
      }}
    >
      {children}
    </div>
  );
};

export type RowIcon = "check" | "cross" | "num" | "dot";
const Icon: React.FC<{ kind: RowIcon; n: number; size: number }> = ({ kind, n, size }) => {
  const d = size * 1.25;
  const base: React.CSSProperties = { width: d, height: d, borderRadius: 999, flexShrink: 0, display: "flex", alignItems: "center", justifyContent: "center", fontFamily: FONT_HEAD, fontWeight: 900, fontSize: size * 0.8 };
  if (kind === "check") return <div style={{ ...base, backgroundColor: THEME.accent, color: THEME.ink }}>{"✓"}</div>;
  if (kind === "cross") return <div style={{ ...base, border: `3px solid ${THEME.muted}`, color: THEME.muted }}>{"✗"}</div>;
  if (kind === "num") return <div style={{ ...base, border: `3px solid ${THEME.accent}`, color: THEME.accent }}>{n + 1}</div>;
  return <div style={{ ...base, width: d * 0.4, height: d * 0.4, backgroundColor: THEME.accent }} />;
};

// Rows that slide in one by one, each on its spoken word (before-after / changelog / cart-animation / day-summary lists).
export const KRows: React.FC<{ items: string[]; times?: number[]; base?: number; icon?: RowIcon; size?: number; gap?: number; dim?: boolean }> = ({ items, times, base = 0.6, icon = "check", size = 46, gap = 26, dim }) => {
  const { frame, fps } = useFrameFps();
  return (
    <div style={{ display: "flex", flexDirection: "column", gap }}>
      {items.map((t, i) => {
        const s = pop(frame, fps, timeAt(times, i, base), { ...SPR.row, mass: 0.8 });
        return (
          <div key={i} style={{ display: "flex", alignItems: "center", gap: 28, opacity: Math.min(1, s * 1.5), transform: `translateX(${(1 - s) * -36}px)` }}>
            <Icon kind={icon} n={i} size={size} />
            <div style={{ ...SERIF_UP, fontSize: size, lineHeight: 1.08, color: dim ? THEME.muted : THEME.text, letterSpacing: -1 }}>{t}</div>
          </div>
        );
      })}
    </div>
  );
};

// Numbered steps joined by a dotted line that turns gold once the next step is reached (patient-journey dots, payment-flow active ring).
export const KNodeFlow: React.FC<{ items: string[]; times?: number[]; base?: number; size?: number }> = ({ items, times, base = 0.6, size = 48 }) => {
  const { frame, fps } = useFrameFps();
  const d = size * 1.9;
  return (
    <div style={{ display: "flex", flexDirection: "column" }}>
      {items.map((t, i) => {
        const at = timeAt(times, i, base);
        const s = pop(frame, fps, at, { ...SPR.node, mass: 0.8 });
        const active = frame / fps > at + 0.33;                      // payment-flow: the step lights 10 frames after it lands
        const nextAt = i < items.length - 1 ? timeAt(times, i + 1, base) : Infinity;
        const lit = frame / fps > at + 0.27;                         // patient-journey: the dots after a step light 8 frames after it lands
        return (
          <div key={i}>
            <div style={{ display: "flex", alignItems: "center", gap: 36, opacity: Math.min(1, s * 1.5), transform: `translateY(${(1 - s) * 24}px)` }}>
              <div
                style={{
                  width: d, height: d, borderRadius: 999, flexShrink: 0, display: "flex", alignItems: "center", justifyContent: "center", fontFamily: FONT_HEAD, fontWeight: 900, fontSize: size,
                  backgroundColor: active ? THEME.accent : THEME.card, color: active ? THEME.ink : THEME.muted, border: `3px solid ${active ? THEME.accent : THEME.cardEdge}`,
                  boxShadow: active ? `0 0 40px ${THEME.glow}` : "none",
                }}
              >
                {i + 1}
              </div>
              <div style={{ ...SERIF_UP, fontSize: size, lineHeight: 1.06, color: THEME.text, letterSpacing: -1 }}>{t}</div>
            </div>
            {i < items.length - 1 ? (
              <div style={{ marginLeft: d / 2 - 4, display: "flex", flexDirection: "column", gap: 9, padding: "12px 0", opacity: lit || frame / fps > nextAt - 0.4 ? 1 : 0.3 }}>
                {[0, 1, 2, 3, 4].map((k) => (
                  <div key={k} style={{ width: 8, height: 8, borderRadius: 999, backgroundColor: lit ? THEME.accent : THEME.cardEdge, opacity: lit ? interpolate(k, [0, 4], [1, 0.35]) : 0.6 }} />
                ))}
              </div>
            ) : null}
          </div>
        );
      })}
    </div>
  );
};

// A number rolling up with a bar that fills under it (metric-card / milestone-counter / level-up). The value is a number the SCRIPT says.
export const KCounter: React.FC<{ value: number; at: number; prefix?: string; suffix?: string; label?: string; size?: number }> = ({ value, at, prefix = "", suffix = "", label, size = 250 }) => {
  const { frame, fps } = useFrameFps();
  const s = pop(frame, fps, at + 0.1, { ...SPR.count, mass: 0.8 });
  const shown = Math.round(interpolate(Math.min(1, s), [0, 1], [0, value]));
  const fill = interpolate(frame, [(at + 0.5) * fps, (at + 1.7) * fps], [0, 100], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const enter = pop(frame, fps, at, { ...SPR.card, mass: 0.8 });
  return (
    <div style={{ textAlign: "center", opacity: Math.min(1, enter * 1.4), transform: `translateY(${(1 - enter) * 20}px)` }}>
      <div style={{ fontFamily: FONT_HEAD, fontWeight: 900, fontSize: size, lineHeight: 1, color: THEME.accent, letterSpacing: -6, textShadow: `0 0 60px ${THEME.glow}` }}>
        {prefix}{shown}{suffix}
      </div>
      {label ? <div style={{ ...SERIF_UP, fontSize: 46, color: THEME.muted, letterSpacing: 6, marginTop: 14 }}>{label}</div> : null}
      <div style={{ margin: "34px auto 0", width: 700, height: 14, borderRadius: 7, backgroundColor: THEME.cardEdge, overflow: "hidden" }}>
        <div style={{ width: `${fill}%`, height: "100%", backgroundColor: THEME.accent }} />
      </div>
    </div>
  );
};

// Rising bars with a sparkline drawing itself over them (metric-card, bar-chart-reveal). Pure motion: no axis, no number, no data.
const BAR_H = [40, 55, 35, 65, 50, 75, 60, 85];
const SPARK = [20, 35, 28, 45, 40, 55, 50, 68, 60, 75, 72, 85];
export const KGrowth: React.FC<{ at: number; w?: number; h?: number }> = ({ at, w = 760, h = 300 }) => {
  const { frame, fps } = useFrameFps();
  const draw = interpolate(frame, [(at + 0.4) * fps, (at + 1.9) * fps], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const pts = SPARK.map((v, i) => `${(i / (SPARK.length - 1)) * w},${h - (v / 100) * h}`).join(" ");
  const len = 2000;
  return (
    <div style={{ position: "relative", width: w, height: h }}>
      <div style={{ position: "absolute", inset: 0, display: "flex", alignItems: "flex-end", gap: 14 }}>
        {BAR_H.map((v, i) => {
          const s = pop(frame, fps, at + i * 0.13, { ...SPR.bar, mass: 0.8 });
          return <div key={i} style={{ flex: 1, height: `${v * s}%`, borderRadius: 10, backgroundColor: THEME.card, border: `2px solid ${THEME.cardEdge}` }} />;
        })}
      </div>
      <svg width={w} height={h} style={{ position: "absolute", inset: 0 }}>
        <polyline points={pts} fill="none" stroke={THEME.accent} strokeWidth={8} strokeLinecap="round" strokeLinejoin="round" strokeDasharray={len} strokeDashoffset={len * (1 - draw)} style={{ filter: `drop-shadow(0 0 14px ${THEME.glow})` }} />
      </svg>
    </div>
  );
};

// A switch that flips from grey to gold (toggle-switch: knob 6 -> 126 px, track colour follows the spring).
export const KToggle: React.FC<{ off: string; on: string; at: number }> = ({ off, on, at }) => {
  const { frame, fps } = useFrameFps();
  const enter = pop(frame, fps, at - 0.2, { ...SPR.card, mass: 0.8 });
  const s = pop(frame, fps, at + 0.5, { ...SPR.bounce, mass: 0.8 });
  const track = interpolateColors(Math.min(1, Math.max(0, s)), [0, 1], [THEME.cardEdge, THEME.accent]);
  const W = 420, H = 210, K = 160;
  return (
    <div style={{ textAlign: "center", opacity: Math.min(1, enter * 1.4), transform: `scale(${0.85 + 0.15 * enter})` }}>
      <div style={{ ...SERIF_UP, fontSize: 56, color: interpolate(s, [0, 1], [1, 0.35]) > 0.6 ? THEME.text : THEME.muted, marginBottom: 30, letterSpacing: -1 }}>{off}</div>
      <div style={{ width: W, height: H, borderRadius: H, margin: "0 auto", backgroundColor: track, position: "relative", boxShadow: s > 0.5 ? `0 0 70px ${THEME.glow}` : "none" }}>
        <div style={{ position: "absolute", top: (H - K) / 2, left: interpolate(s, [0, 1], [(H - K) / 2, W - K - (H - K) / 2]), width: K, height: K, borderRadius: 999, backgroundColor: THEME.text }} />
      </div>
      <div style={{ ...SERIF_UP, fontSize: 56, color: s > 0.6 ? THEME.accent : THEME.muted, marginTop: 30, letterSpacing: -1 }}>{on}</div>
    </div>
  );
};

// A stamp that slams onto the scene (achievement-unlock / level-up icon hit: scale 2.4 -> 1 on the 300/10 spring).
export const KStamp: React.FC<{ word: string; at: number; rotate?: number }> = ({ word, at, rotate = -8 }) => {
  const s = useP(at, SPR.hit);
  return (
    <div style={{ display: "inline-block", opacity: Math.min(1, s * 3), transform: `rotate(${rotate}deg) scale(${interpolate(s, [0, 1], [2.4, 1])})`, border: `10px solid ${THEME.accent}`, borderRadius: 24, padding: "14px 44px", color: THEME.accent, ...SERIF_UP, fontSize: 110, letterSpacing: 4, boxShadow: `0 0 50px ${THEME.glow}`, backgroundColor: `${THEME.bgTop}8c` }}>
      {word}
    </div>
  );
};

// Pick-one list: options appear, one is selected, then the confirm button pops (appointment-booking: slots 15 + 8i, select at 35, confirm at 50).
export const KSlots: React.FC<{ items: string[]; times?: number[]; base?: number; selected?: number; confirm: string; confirmAt: number }> = ({ items, times, base = 0.6, selected = 0, confirm, confirmAt }) => {
  const { frame, fps } = useFrameFps();
  const c = pop(frame, fps, confirmAt, { ...SPR.bounce, mass: 0.8 });
  const sel = frame / fps > confirmAt - 0.5;
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 30 }}>
      {items.map((t, i) => {
        const s = pop(frame, fps, timeAt(times, i, base, 0.4), { stiffness: 200, damping: 16, mass: 0.8 });
        const on = sel && i === selected;
        return (
          <div key={i} style={{ padding: "34px 40px", borderRadius: 28, border: `${on ? 4 : 2}px solid ${on ? THEME.accent : THEME.cardEdge}`, backgroundColor: on ? THEME.bgBottom : THEME.card, opacity: Math.min(1, s * 1.5), transform: `scale(${(0.94 + 0.06 * s) * (on ? 1.03 : 1)})`, boxShadow: on ? `0 0 40px ${THEME.glow}` : "none", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <div style={{ ...SERIF_UP, fontSize: 58, color: THEME.text, letterSpacing: -1 }}>{t}</div>
            {on ? <div style={{ ...SERIF_UP, fontSize: 48, color: THEME.accent }}>{"✓"}</div> : null}
          </div>
        );
      })}
      <div style={{ marginTop: 14, alignSelf: "center", backgroundColor: THEME.accent, color: THEME.ink, borderRadius: 999, padding: "26px 90px", ...SERIF_UP, fontSize: 50, opacity: Math.min(1, c * 1.5), transform: `scale(${c})`, boxShadow: `0 0 50px ${THEME.glow}` }}>{confirm}</div>
    </div>
  );
};

// A row of chips that light up one by one, the progress of a counted list (modal-explainer progress, payment-flow active state).
export const KChips: React.FC<{ labels: string[]; times?: number[]; base?: number; size?: number }> = ({ labels, times, base = 0.6, size = 36 }) => {
  const { frame, fps } = useFrameFps();
  return (
    <div style={{ display: "flex", flexWrap: "wrap", gap: 16, justifyContent: "center" }}>
      {labels.map((t, i) => {
        const at = timeAt(times, i, base);
        const s = pop(frame, fps, at, { ...SPR.bounce, mass: 0.8 });
        const lit = frame / fps >= at;
        return (
          <div key={i} style={{ padding: "12px 30px", borderRadius: 999, ...SERIF_UP, fontSize: size, letterSpacing: 0, backgroundColor: lit ? THEME.accent : THEME.card, color: lit ? THEME.ink : THEME.muted, border: `2px solid ${lit ? THEME.accent : THEME.cardEdge}`, transform: `scale(${lit ? 0.9 + 0.1 * Math.min(1.15, s) : 1})`, boxShadow: lit ? `0 0 30px ${THEME.glowSoft}` : "none" }}>
            {lit ? "✓ " : ""}{t}
          </div>
        );
      })}
    </div>
  );
};

// A notification that drops in with a bar filling along its bottom (launch-day / achievement-unlock banner, spring 250/12).
export const KToast: React.FC<{ text: string; sub?: string; at: number; w?: number }> = ({ text, sub, at, w = 900 }) => {
  const { frame, fps } = useFrameFps();
  const s = pop(frame, fps, at, { stiffness: 250, damping: 12, mass: 0.8 });
  const fill = interpolate(frame, [(at + 0.3) * fps, (at + 1.3) * fps], [0, 100], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <div style={{ width: w, borderRadius: 30, backgroundColor: THEME.card, border: `2px solid ${THEME.accent}`, overflow: "hidden", boxShadow: `0 0 50px ${THEME.glowSoft}`, opacity: Math.min(1, s * 2), transform: `translateY(${(1 - s) * -60}px)` }}>
      <div style={{ padding: "30px 38px", display: "flex", alignItems: "center", gap: 28 }}>
        <div style={{ width: 22, height: 22, borderRadius: 999, backgroundColor: THEME.accent, boxShadow: `0 0 24px ${THEME.glow}`, flexShrink: 0 }} />
        <div>
          <div style={{ ...SERIF_UP, fontSize: 46, color: THEME.text, letterSpacing: -1 }}>{text}</div>
          {sub ? <div style={{ fontFamily: FONT_HEAD, fontWeight: 600, fontSize: 32, color: THEME.muted, marginTop: 6 }}>{sub}</div> : null}
        </div>
      </div>
      <div style={{ height: 8, backgroundColor: THEME.cardEdge }}><div style={{ width: `${fill}%`, height: "100%", backgroundColor: THEME.accent }} /></div>
    </div>
  );
};

// A button with a pulsing glow behind it (launch-day CTA).
export const KGlowButton: React.FC<{ text: string; at: number }> = ({ text, at }) => {
  const { frame, fps } = useFrameFps();
  const s = pop(frame, fps, at, { ...SPR.bounce, mass: 0.8 });
  const pulse = 28 + 18 * Math.sin((frame / fps) * 5);
  return (
    <div style={{ display: "inline-block", backgroundColor: THEME.accent, color: THEME.ink, borderRadius: 999, padding: "28px 84px", ...SERIF_UP, fontSize: 54, opacity: Math.min(1, s * 1.5), transform: `scale(${s})`, boxShadow: `0 0 ${pulse * 2}px ${THEME.glow}` }}>{text}</div>
  );
};

// A line that draws itself (intro-outro).
export const KLine: React.FC<{ at: number; w?: number }> = ({ at, w = 420 }) => {
  const s = useP(at, SPR.card);
  return <div style={{ height: 8, width: w * Math.min(1, s), margin: "0 auto", borderRadius: 4, backgroundColor: THEME.accent, boxShadow: `0 0 24px ${THEME.glow}` }} />;
};

// A building whose windows light up one by one (a hotel that is found / a competitor that stays dark). New element, same spring family as the node and slot pops.
export const KBuilding: React.FC<{ label: string; at: number; lit: boolean; markAt?: number; mark?: string }> = ({ label, at, lit, markAt, mark }) => {
  const { frame, fps } = useFrameFps();
  const enter = pop(frame, fps, at, { ...SPR.card, mass: 0.8 });
  const W = 400, H = 560, cols = 3, rows = 5;
  const m = markAt !== undefined ? pop(frame, fps, markAt, { ...SPR.hit, mass: 0.8 }) : 0;
  return (
    <div style={{ width: W, textAlign: "center", opacity: Math.min(1, enter * 1.4), transform: `translateY(${(1 - enter) * 40}px)`, position: "relative" }}>
      <div style={{ ...SERIF_UP, fontSize: 44, color: lit ? THEME.accent : THEME.muted, marginBottom: 22, letterSpacing: -1, minHeight: 100 }}>{label}</div>
      <div style={{ width: W, height: H, borderRadius: "28px 28px 0 0", backgroundColor: THEME.card, border: `3px solid ${lit ? THEME.accent : THEME.cardEdge}`, boxShadow: lit ? `0 0 90px ${THEME.glow}` : "none", padding: "40px 36px", display: "grid", gridTemplateColumns: `repeat(${cols}, 1fr)`, gap: 22, alignContent: "start", position: "relative" }}>
        {Array.from({ length: cols * rows }, (_, i) => {
          const on = lit && pop(frame, fps, at + 0.25 + i * 0.07, { ...SPR.bounce, mass: 0.8 }) > 0.5;
          return <div key={i} style={{ height: 62, borderRadius: 8, backgroundColor: on ? THEME.accent : THEME.bgBottom, opacity: on ? 1 : 0.7, boxShadow: on ? `0 0 24px ${THEME.glow}` : "none" }} />;
        })}
        <div style={{ position: "absolute", bottom: 0, left: W / 2 - 50, width: 100, height: 90, borderRadius: "16px 16px 0 0", backgroundColor: lit ? THEME.accent2 : THEME.bgTop, border: `3px solid ${lit ? THEME.accent : THEME.cardEdge}`, borderBottom: "none" }} />
      </div>
      {mark ? (
        <div style={{ position: "absolute", left: 0, right: 0, top: 250, opacity: Math.min(1, m * 3), transform: `scale(${interpolate(m, [0, 1], [2.2, 1])}) rotate(-6deg)` }}>
          <div style={{ display: "inline-block", border: `8px solid ${THEME.muted}`, borderRadius: 20, padding: "8px 30px", color: THEME.text, backgroundColor: `${THEME.bgTop}d9`, ...SERIF_UP, fontSize: 72 }}>{mark}</div>
        </div>
      ) : null}
    </div>
  );
};

// A search bar that types the query with a caret (typewriter-reveal), a magnifier on the left.
export const KSearch: React.FC<{ text: string; at: number; w?: number }> = ({ text, at, w = 900 }) => {
  const { frame, fps } = useFrameFps();
  const enter = pop(frame, fps, at, { ...SPR.card, mass: 0.8 });
  const n = Math.max(0, Math.min(text.length, Math.floor((frame / fps - (at + 0.25)) * 16)));
  const caret = Math.floor(frame / (fps * 0.5)) % 2 === 0;
  return (
    <div style={{ width: w, borderRadius: 999, backgroundColor: THEME.card, border: `3px solid ${THEME.accent}`, boxShadow: `0 0 50px ${THEME.glowSoft}`, padding: "30px 48px", display: "flex", alignItems: "center", gap: 28, opacity: Math.min(1, enter * 1.4), transform: `scale(${0.94 + 0.06 * enter})` }}>
      <svg width="54" height="54" viewBox="0 0 54 54"><circle cx="22" cy="22" r="15" fill="none" stroke={THEME.accent} strokeWidth="6" /><line x1="33" y1="33" x2="49" y2="49" stroke={THEME.accent} strokeWidth="6" strokeLinecap="round" /></svg>
      <div style={{ fontFamily: FONT_HEAD, fontWeight: 600, fontSize: 52, color: THEME.text, whiteSpace: "nowrap", overflow: "hidden" }}>{text.slice(0, n)}<span style={{ opacity: caret ? 1 : 0, color: THEME.accent }}>|</span></div>
    </div>
  );
};
