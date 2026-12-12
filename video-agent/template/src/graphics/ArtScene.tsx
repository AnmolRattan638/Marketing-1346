// ArtScene: the picture for ONE spoken line, drawn on the spot by the visual director (agent/scenecraft.py) as an SVG and animated here.
//
// The director writes, for every line of the narration, a small SVG scene (shops in a market, coins going in and out with a question mark...).
// Every direct child <g> of the SVG is one element of the picture; it appears on its spoken word (`at`, seconds from the scene start) with the
// motion named in data-in, and may keep moving with data-loop. Nothing here is a ready-made visual: the symbols below are only parts (a shop front,
// a coin, a phone...) the director may place with <use href="#shop"/>; the drawing itself is per line.
//
// The SVG text was cleaned by the director's gate (allow-listed tags and attributes, bounds, size), and is checked again here.
import React from "react";
import { AbsoluteFill, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { FONT_HEAD, FX, LOGO_SAFE_TOP, THEME } from "./theme";

export interface ArtPanel { start: number; end: number; svg: string; at: number[] }
export interface ArtSpec { panels: ArtPanel[] }

export const ART_W = 1080;
export const ART_H = 1000;

const TOKENS = (): Record<string, string> => ({
  $accent: THEME.accent, $accent2: THEME.accent2, $text: THEME.text, $muted: THEME.muted, $card: THEME.card, $edge: THEME.cardEdge,
  $ink: THEME.ink, $hot: THEME.hot, $bg: THEME.bgTop, $bad: FX.artBad, $good: FX.artGood, $white: FX.artWhite, $none: "none",
});

const ALLOWED_TAGS = new Set(["g", "rect", "circle", "ellipse", "line", "polyline", "polygon", "path", "text", "use"]);
const HYPHEN: Record<string, string> = {
  "stroke-width": "strokeWidth", "stroke-linecap": "strokeLinecap", "stroke-linejoin": "strokeLinejoin", "stroke-dasharray": "strokeDasharray",
  "stroke-opacity": "strokeOpacity", "fill-opacity": "fillOpacity", "font-size": "fontSize", "font-weight": "fontWeight", "text-anchor": "textAnchor",
  "letter-spacing": "letterSpacing", "font-style": "fontStyle",
};
const PLAIN = new Set(["x", "y", "width", "height", "rx", "ry", "cx", "cy", "r", "x1", "y1", "x2", "y2", "points", "d", "fill", "stroke", "opacity", "transform", "href"]);

const clamp = (v: number, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const EXTRUDE = 11;           // copies behind each element: its thickness
const EXTRUDE_STEP = 6;       // px between two copies
const easeOut = (p: number) => 1 - Math.pow(1 - clamp(p), 3);

// parts the director may place: <use href="#shop" x="" y="" width="" height="" fill="$accent"/>. Each is drawn in a 100 x 100 box.
export const SYMBOLS: Record<string, React.ReactNode> = {
  coin: <><circle cx="50" cy="50" r="44" /><circle cx="50" cy="50" r="33" fill="none" stroke="#00000055" strokeWidth="5" /><path d="M38 34h26M38 44h26M40 34c16 0 16 20 0 20h-2l22 18" fill="none" stroke="#00000066" strokeWidth="6" strokeLinecap="round" strokeLinejoin="round" /></>,
  note: <><rect x="6" y="24" width="88" height="52" rx="8" /><circle cx="50" cy="50" r="14" fill="none" stroke="#00000055" strokeWidth="5" /><circle cx="20" cy="50" r="4" fill="#00000055" /><circle cx="80" cy="50" r="4" fill="#00000055" /></>,
  shop: <><path d="M8 38 18 12h64l10 26z" /><path d="M8 38h84v6a10 10 0 0 1-17 5 10 10 0 0 1-16 0 10 10 0 0 1-17 0 10 10 0 0 1-17 0A10 10 0 0 1 8 44z" fill="#00000030" /><rect x="14" y="54" width="72" height="38" /><rect x="22" y="62" width="28" height="30" fill="#00000055" /><rect x="58" y="62" width="20" height="16" fill="#00000055" /></>,
  phone: <><rect x="26" y="4" width="48" height="92" rx="10" /><rect x="32" y="16" width="36" height="62" rx="3" fill="#00000055" /><circle cx="50" cy="87" r="4" fill="#00000055" /></>,
  person: <><circle cx="50" cy="28" r="18" /><path d="M14 92c0-24 16-38 36-38s36 14 36 38z" /></>,
  house: <><path d="M8 48 50 10l42 38h-10v42H18V48z" /><rect x="42" y="60" width="16" height="30" fill="#00000055" /></>,
  pin: <><path d="M50 94C28 66 20 52 20 38a30 30 0 0 1 60 0c0 14-8 28-30 56z" /><circle cx="50" cy="38" r="11" fill="#00000066" /></>,
  cart: <><path d="M6 14h14l10 46h48l10-34H26" fill="none" stroke="currentColor" strokeWidth="8" strokeLinecap="round" strokeLinejoin="round" /><circle cx="38" cy="78" r="8" /><circle cx="70" cy="78" r="8" /></>,
  bell: <><path d="M50 8c-18 0-28 14-28 32v18L12 74h76L78 58V40C78 22 68 8 50 8z" /><circle cx="50" cy="86" r="9" /></>,
  bubble: <><path d="M10 14h80a6 6 0 0 1 6 6v46a6 6 0 0 1-6 6H44L22 92V72H10a6 6 0 0 1-6-6V20a6 6 0 0 1 6-6z" /></>,
  heart: <><path d="M50 90C16 62 6 46 6 30A22 22 0 0 1 50 22a22 22 0 0 1 44 8c0 16-10 32-44 60z" /></>,
  star: <><path d="M50 6l13 28 30 4-22 21 6 30-27-15-27 15 6-30L7 38l30-4z" /></>,
  lock: <><rect x="16" y="42" width="68" height="50" rx="8" /><path d="M30 42V30a20 20 0 0 1 40 0v12" fill="none" stroke="currentColor" strokeWidth="9" /></>,
  search: <><circle cx="42" cy="42" r="28" fill="none" stroke="currentColor" strokeWidth="9" /><path d="m63 63 28 28" stroke="currentColor" strokeWidth="11" strokeLinecap="round" /></>,
  chart: <><rect x="10" y="58" width="18" height="34" /><rect x="40" y="38" width="18" height="54" /><rect x="70" y="14" width="18" height="78" /></>,
  check: <><path d="M14 52l24 24 48-52" fill="none" stroke="currentColor" strokeWidth="13" strokeLinecap="round" strokeLinejoin="round" /></>,
  cross: <><path d="M20 20l60 60M80 20 20 80" fill="none" stroke="currentColor" strokeWidth="13" strokeLinecap="round" /></>,
  question: <><path d="M30 34c0-12 9-20 21-20s21 8 21 19c0 18-22 18-22 36" fill="none" stroke="currentColor" strokeWidth="13" strokeLinecap="round" /><circle cx="50" cy="88" r="7" /></>,
  arrow: <><path d="M8 50h72M52 22l30 28-30 28" fill="none" stroke="currentColor" strokeWidth="12" strokeLinecap="round" strokeLinejoin="round" /></>,
  bag: <><path d="M16 32h68l6 60H10z" /><path d="M34 32V24a16 16 0 0 1 32 0v8" fill="none" stroke="currentColor" strokeWidth="8" /></>,
  wifi: <><path d="M8 38a60 60 0 0 1 84 0M22 54a40 40 0 0 1 56 0M36 70a20 20 0 0 1 28 0" fill="none" stroke="currentColor" strokeWidth="9" strokeLinecap="round" /><circle cx="50" cy="86" r="6" /></>,
  camera: <><rect x="6" y="26" width="88" height="62" rx="10" /><circle cx="50" cy="57" r="18" fill="#00000055" /><rect x="30" y="12" width="26" height="16" rx="4" /></>,
  clock: <><circle cx="50" cy="50" r="44" fill="none" stroke="currentColor" strokeWidth="9" /><path d="M50 24v28l18 12" fill="none" stroke="currentColor" strokeWidth="9" strokeLinecap="round" /></>,
};
export const SYMBOL_NAMES = Object.keys(SYMBOLS);

type Ctx = { tokens: Record<string, string>; draw: boolean; key: string };

const colour = (v: string, tokens: Record<string, string>): string => (v.startsWith("$") ? tokens[v] ?? THEME.text : v);

const toReact = (el: Element, ctx: Ctx, idx: number): React.ReactNode => {
  const tag = el.tagName.toLowerCase();
  if (!ALLOWED_TAGS.has(tag)) return null;
  const props: Record<string, any> = { key: `${ctx.key}-${idx}` };
  for (const a of Array.from(el.attributes)) {
    const n = a.name.toLowerCase();
    if (n.startsWith("data-") || n.startsWith("on")) continue;
    const key = HYPHEN[n] ?? (PLAIN.has(n) ? n : null);
    if (!key) continue;
    let v: string = a.value;
    if (n === "fill" || n === "stroke") v = colour(v, ctx.tokens);
    if (n === "href" && !/^#[a-z]+$/.test(v)) continue;
    props[key] = v;
  }
  if (tag === "text") {
    props.fontFamily = FONT_HEAD;
    props.fontWeight = props.fontWeight ?? 800;
    props.fill = props.fill ?? THEME.text;
    return <text {...props}>{el.textContent}</text>;
  }
  if (tag === "use") {
    const id = String(props.href || "").replace("#", "");
    const sym = SYMBOLS[id];
    if (!sym) return null;
    const x = Number(props.x ?? 0), y = Number(props.y ?? 0), w = Number(props.width ?? 100), h = Number(props.height ?? w);
    const fill = props.fill ?? THEME.accent;
    return <g key={props.key} transform={`translate(${x} ${y}) scale(${w / 100} ${h / 100})`} fill={fill} color={fill} opacity={props.opacity}>{sym}</g>;
  }
  if (ctx.draw && tag !== "g") { props.pathLength = 1; props.strokeDasharray = 1; props.strokeDashoffset = "var(--dash)"; }
  const kids = Array.from(el.children).map((c, i) => toReact(c, ctx, i)).filter(Boolean);
  return React.createElement(tag, props, kids.length ? kids : undefined);
};

// one top-level group: its entrance and its loop
const groupStyle = (el: Element, age: number, fps: number, frameFromAt: number): { opacity: number; transform: string; dash: number } => {
  const kind = el.getAttribute("data-in") || "pop";
  const loop = el.getAttribute("data-loop") || "";
  const delay = Number(el.getAttribute("data-delay") || 0) || 0;
  const sp = spring({ frame: Math.max(0, frameFromAt), fps, config: { damping: 13, stiffness: 170, mass: 0.7 } });
  let opacity = age < 0 ? 0 : 1, tr = "", dash = 0;
  if (age >= 0) {
    switch (kind) {
      case "pop": tr = `scale(${0.3 + 0.7 * sp})`; opacity = clamp(age / 0.12); break;
      case "slide-up": tr = `translate(0px, ${(1 - sp) * 190}px)`; opacity = clamp(age / 0.15); break;
      case "slide-down": tr = `translate(0px, ${-(1 - sp) * 190}px)`; opacity = clamp(age / 0.15); break;
      case "slide-left": tr = `translate(${(1 - sp) * 260}px, 0px)`; opacity = clamp(age / 0.15); break;
      case "slide-right": tr = `translate(${-(1 - sp) * 260}px, 0px)`; opacity = clamp(age / 0.15); break;
      case "drop": tr = `translate(0px, ${-(1 - sp) * 420}px)`; opacity = clamp(age / 0.08); break;
      case "spin": tr = `rotate(${(1 - sp) * -200}deg) scale(${0.3 + 0.7 * sp})`; opacity = clamp(age / 0.12); break;
      case "draw": dash = 1 - easeOut(age / 0.7); opacity = clamp(age / 0.1); break;
      default: opacity = clamp(age / 0.45); // fade
    }
  }
  if (loop && age >= 0) {
    const lt = age + delay;
    if (loop === "float") tr += ` translate(0px, ${Math.sin(lt * 2.4) * 14}px)`;
    else if (loop === "pulse") tr += ` scale(${1 + Math.sin(lt * 4.2) * 0.06})`;
    else if (loop === "shake") tr += ` translate(${Math.sin(lt * 38) * 7}px, ${Math.cos(lt * 31) * 4}px)`;
    else if (loop === "spin-slow") tr += ` rotate(${lt * 40}deg)`;
    else if (loop.startsWith("flow")) {
      const ph = (lt * 0.55) % 1, d = 260 * ph, env = Math.sin(Math.PI * ph);
      const dir = loop.split("-")[1] || "right";
      tr += dir === "left" ? ` translate(${-d}px, 0px)` : dir === "up" ? ` translate(0px, ${-d}px)` : dir === "down" ? ` translate(0px, ${d}px)` : ` translate(${d}px, 0px)`;
      opacity *= clamp(env * 2.2);
    }
  }
  return { opacity, transform: tr.trim(), dash };
};

const Panel: React.FC<{ panel: ArtPanel; idx: number; t: number; fps: number }> = ({ panel, idx, t, fps }) => {
  const root = React.useMemo(() => {
    try {
      const doc = new DOMParser().parseFromString(panel.svg, "image/svg+xml");
      const svg = doc.documentElement;
      return svg && svg.tagName.toLowerCase() === "svg" && !doc.querySelector("parsererror") ? svg : null;
    } catch { return null; }
  }, [panel.svg]);
  if (!root) return null;
  const tokens = TOKENS();
  const local = t - panel.start;
  const len = Math.max(0.3, panel.end - panel.start);
  const fadeIn = clamp(local / 0.16), fadeOut = clamp((len - local) / 0.14 + 0.0);
  const push = 1 + 0.035 * clamp(local / len);                         // a slow push-in keeps a held picture alive
  // fit: the drawing is scaled to fill the canvas and centred, however small the director drew it (box = its measured extent)
  const bx = (root.getAttribute("data-box") || "").split(" ").map(Number);
  let fit = "";
  if (bx.length === 4 && bx.every((v) => Number.isFinite(v)) && bx[2] - bx[0] > 20 && bx[3] - bx[1] > 20) {
    const bw = bx[2] - bx[0], bh = bx[3] - bx[1];
    const s = clamp(Math.min(940 / bw, 860 / bh), 0.7, 3.2);
    fit = `translate(${ART_W / 2} ${ART_H / 2 - 20}) scale(${s}) translate(${-(bx[0] + bw / 2)} ${-(bx[1] + bh / 2)})`;
  }
  const groups = Array.from(root.children).filter((c) => c.tagName.toLowerCase() === "g");
  const loose = Array.from(root.children).filter((c) => c.tagName.toLowerCase() !== "g");
  // REAL depth, no WebGL: every element of the picture is its own layer in a CSS 3D space (translateZ by its place in the story, or data-z), each layer is stacked
  // DEPTH times behind itself in a darker shade (an extruded, solid-looking object), and the whole stage sways in perspective so the parallax shows.
  const n = Math.max(1, groups.length);
  const sway = Math.sin(t * 1.25) * 11, tilt = 9 + Math.cos(t * 0.9) * 3;
  const layerStyle = (z: number, k: number): React.CSSProperties => ({
    position: "absolute", left: 0, top: 0, overflow: "visible", opacity: fadeIn * fadeOut,
    transform: `translateZ(${z - k * EXTRUDE_STEP}px)`,
    filter: k === 0 ? "drop-shadow(0px 22px 22px rgba(0,0,0,0.42))" : `brightness(${Math.max(0.28, 0.62 - k * 0.04)}) saturate(1.1)`,
  });
  const layers: React.ReactNode[] = [];
  groups.forEach((g, i) => {
    const at = Math.max(0, (panel.at[i] ?? panel.start) - panel.start);
    const st = groupStyle(g, local - at, fps, Math.round((local - at) * fps));
    if (st.opacity <= 0.001) return;
    const draw = (g.getAttribute("data-in") || "") === "draw";
    const zAttr = Number(g.getAttribute("data-z"));
    const z = Number.isFinite(zAttr) && g.hasAttribute("data-z") ? clamp(zAttr, -150, 200) : (n > 1 ? (i / (n - 1)) * 170 - 70 : 0);
    const isText = g.querySelector("text") && !g.querySelector("rect,circle,ellipse,path,polygon,use,polyline,line");
    const depth = isText || draw ? 2 : EXTRUDE;
    const body = (
      <g transform={fit || undefined}><g style={{ transformBox: "fill-box", transformOrigin: "50% 50%", transform: `scale(${push})` }}>
        <g style={{ opacity: st.opacity, transform: st.transform, transformBox: "fill-box", transformOrigin: "50% 50%", ["--dash" as any]: st.dash }}>
          {toReact(g, { tokens, draw, key: `p${idx}g${i}` }, i)}
        </g>
      </g></g>
    );
    for (let k = depth; k >= 0; k--) {
      layers.push(<svg key={`g${i}k${k}`} width={ART_W} height={ART_H} viewBox={`0 0 ${ART_W} ${ART_H}`} style={layerStyle(z, k)}>{body}</svg>);
    }
  });
  return (
    <div style={{ position: "absolute", left: 0, top: 0, width: ART_W, height: ART_H, perspective: 1500, perspectiveOrigin: "50% 42%" }}>
      <div style={{ position: "absolute", left: 0, top: 0, width: ART_W, height: ART_H, transformStyle: "preserve-3d", transform: `rotateX(${tilt}deg) rotateY(${sway}deg)` }}>
        {loose.map((c, i) => (
          <svg key={`l${i}`} width={ART_W} height={ART_H} viewBox={`0 0 ${ART_W} ${ART_H}`} style={layerStyle(-90, 0)}>
            <g transform={fit || undefined}>{toReact(c, { tokens, draw: false, key: `p${idx}l${i}` }, i)}</g>
          </svg>
        ))}
        {layers}
      </div>
    </div>
  );
};

export const ArtScene: React.FC<{ spec: ArtSpec }> = ({ spec }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / fps;
  const panels = spec.panels || [];
  let cur = 0;
  panels.forEach((p, i) => { if (t >= p.start - 0.001) cur = i; });
  const shown = panels.map((p, i) => ({ p, i })).filter(({ i }) => i === cur || (i === cur - 1 && t - panels[cur].start < 0.16));
  return (
    <AbsoluteFill>
      <div style={{ position: "absolute", left: 0, top: LOGO_SAFE_TOP, width: ART_W, height: ART_H }}>
        {shown.map(({ p, i }) => <Panel key={i} panel={p} idx={i} t={t} fps={fps} />)}
      </div>
    </AbsoluteFill>
  );
};
