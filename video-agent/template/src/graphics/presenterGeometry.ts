// Where the presenter's head is on screen, so the zoom and the captions agree.
// Measured on the 1080x1920 frame from the real alpha clips at scale 0.66 (the "full" size, zoom 1.0): the hood top is at y 835 and the bottom of the mask (chin) at y 1225.
// The clips grow from the bottom edge (transform-origin 50% 100%), so at k times that size they sit at  1920 - (1920 - y) * k.
export const FRAME_H = 1920;
export const FULL_SCALE = 0.66;
const HOOD_TOP_1 = 835;
const CHIN_1 = 1225;
export const PUSH_FULL = 1.12;     // a full-size cut also pushes slowly in while it plays: that is what makes the zoom FEEL like a zoom
export const PUSH_COMPACT = 1.04;

export interface CutLike { f: number; n: number; zoom: number; frame: "full" | "compact" | "none"; alpha?: boolean; push?: number }

export const alphaScale = (c: CutLike, local: number, full: number, compact: number): number => {
  const base = (c.frame === "full" ? full : compact) * c.zoom;
  const t = Math.min(1, Math.max(0, local / Math.max(1, c.n)));
  const push = 1 + ((c.push ?? (c.frame === "full" ? PUSH_FULL : PUSH_COMPACT)) - 1) * t;
  const punch = local >= 7 ? 1 : 1 + 0.07 * Math.pow(1 - local / 7, 3);
  return base * push * punch;
};

const yAt = (y1: number, k: number) => FRAME_H - (FRAME_H - y1) * k;
export const hoodTop = (scale: number) => yAt(HOOD_TOP_1, scale / FULL_SCALE);
export const chinY = (scale: number) => yAt(CHIN_1, scale / FULL_SCALE);

// One caption lane PER CUT (the picture cuts there anyway, so a change of lane is a jump on the cut, never a glide across his face).
// The face band is the worst case over the cut: the hood at its highest (largest scale), the chin at its lowest (smallest scale).
export interface Lane { faceTop: number; faceBottom: number; centre: number }

const laneCache = new Map<string, Lane>();

export const cutLane = (c: CutLike, full: number, compact: number): Lane => {
  const key = `${c.f}|${c.n}|${c.zoom}|${c.frame}|${full}|${compact}`;
  const hit = laneCache.get(key);
  if (hit) return hit;
  let faceTop = Infinity, faceBottom = -Infinity;
  for (let l = 0; l <= c.n; l += 2) {
    const sc = alphaScale(c, l, full, compact);
    faceTop = Math.min(faceTop, hoodTop(sc));
    faceBottom = Math.max(faceBottom, chinY(sc));
  }
  const centre = faceTop >= 800 ? Math.min(700, faceTop - 110) : Math.min(1500, faceBottom + 210);      // above the head while there is room, otherwise on his chest, clear below the mask
  const lane = { faceTop, faceBottom, centre };
  laneCache.set(key, lane);
  return lane;
};

export const laneAt = (clips: CutLike[], frame: number, full: number, compact: number): Lane | null => {
  const c = clips.find((x) => x.alpha && x.frame !== "none" && frame >= x.f && frame < x.f + x.n);
  return c ? cutLane(c, full, compact) : null;
};

// A caption style that sits at its own place on the frame (top T, about H tall): how far it must drop so it never overlaps the face band. null = it cannot fit below him (use the base style instead).
export const placedDrop = (top: number, height: number, lane: Lane): number | null => {
  if (top + height <= lane.faceTop) return 0;            // wholly above his head
  if (top >= lane.faceBottom + 20) return 0;             // wholly below his chin
  const to = lane.faceBottom + 40;
  return to + height <= 1850 ? to - top : null;
};
