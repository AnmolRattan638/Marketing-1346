// Where the presenter's head is on screen, so the zoom and the captions agree.
// Measured on the 1080x1920 frame from the real alpha clips at scale 0.66 (the "full" size, zoom 1.0): the hood top is at y 835 and the bottom of the mask (chin) at y 1225.
// The clips grow from the bottom edge (transform-origin 50% 100%), so at k times that size they sit at  1920 - (1920 - y) * k.
export const FRAME_H = 1920;
export const FULL_SCALE = 0.66;
const HOOD_TOP_1 = 835;
const CHIN_1 = 1225;
export const PUSH_FULL = 1.12;     // a full-size cut also pushes slowly in while it plays: that is what makes the zoom FEEL like a zoom
export const PUSH_COMPACT = 1.04;

export interface CutLike { f: number; n: number; zoom: number; frame: "full" | "compact" | "none"; alpha?: boolean }

export const alphaScale = (c: CutLike, local: number, full: number, compact: number): number => {
  const base = (c.frame === "full" ? full : compact) * c.zoom;
  const t = Math.min(1, Math.max(0, local / Math.max(1, c.n)));
  const push = 1 + ((c.frame === "full" ? PUSH_FULL : PUSH_COMPACT) - 1) * t;
  const punch = local >= 7 ? 1 : 1 + 0.07 * Math.pow(1 - local / 7, 3);
  return base * push * punch;
};

const yAt = (y1: number, k: number) => FRAME_H - (FRAME_H - y1) * k;
export const hoodTop = (scale: number) => yAt(HOOD_TOP_1, scale / FULL_SCALE);
export const chinY = (scale: number) => yAt(CHIN_1, scale / FULL_SCALE);

// Centre y for the captions while a cut is on screen: in the lane above the head while there is room for it, otherwise on his chest, clear below the mask.
export const captionCentre = (scale: number): number => {
  const top = hoodTop(scale);
  if (top >= 800) return Math.min(700, top - 110);
  return Math.min(1500, chinY(scale) + 210);
};

// The caption centre at a global frame (smoothed over the last few frames so a cut that changes the lane glides instead of jumping), or null when he is not on screen.
export const captionCentreAt = (clips: (CutLike)[], frame: number, full: number, compact: number): number | null => {
  const at = (g: number): number | null => {
    const c = clips.find((x) => x.alpha && x.frame !== "none" && g >= x.f && g < x.f + x.n);
    return c ? captionCentre(alphaScale(c, g - c.f, full, compact)) : null;
  };
  const now = at(frame);
  if (now === null) return null;
  let sum = 0, cnt = 0;
  for (const d of [0, 2, 4, 6, 8]) { const v = at(frame - d); if (v !== null) { sum += v; cnt++; } }
  return cnt ? sum / cnt : now;
};
