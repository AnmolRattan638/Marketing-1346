// Replaces `import ... from "remotion"` inside src/opus (webpack rule in remotion.config.ts). Everything is passed through except useCurrentFrame: an Opus motion runs on its own
// frame clock, and WarpContext (set by OpusScene) maps the scene's frame onto it, so the motion's key moments land on the spoken words instead of its built-in rhythm.
import { createContext, useContext } from "react";
import { useCurrentFrame as realFrame } from "remotion";

export * from "remotion";
export const WarpContext = createContext<((frame: number) => number) | null>(null);
export const useCurrentFrame = (): number => {
  const f = realFrame();
  const warp = useContext(WarpContext);
  return warp ? warp(f) : f;
};

/** Piecewise-linear clock from [[scene frame, motion frame], ...] (increasing). Before the first point it runs at 1:1 backwards, after the last at 1:1 forwards. */
export const makeWarp = (pts: number[][]): ((frame: number) => number) => (f) => {
  if (!pts.length) return f;
  if (f <= pts[0][0]) return pts[0][1] + (f - pts[0][0]);
  for (let i = 1; i < pts.length; i++) {
    if (f <= pts[i][0]) {
      const [a, am] = pts[i - 1];
      const [b, bm] = pts[i];
      return b === a ? bm : am + ((f - a) * (bm - am)) / (b - a);
    }
  }
  const [l, lm] = pts[pts.length - 1];
  return lm + (f - l);
};
