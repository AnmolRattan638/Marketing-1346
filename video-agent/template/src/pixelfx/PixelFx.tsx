import React, { useLayoutEffect, useRef } from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { clearFrame, composite, createFrame, createFx } from "./core/index.js";
import { PIXEL_FX } from "./index";

// One pixelfx effect drawn on a canvas and scaled up with hard pixels. The effect is a small simulation, so frame n is found by stepping it n times from frame 0 (cheap: <= 4 s at 30 fps);
// the instance is kept between frames of one render and rebuilt when the frame goes backwards (a scrub, or another render tab starting mid-way), so every frame is identical either way.
type Live = { fx: any; n: number; key: string };
const live = new Map<string, Live>();

export const PixelFx: React.FC<{ effect: string; seed?: number; palette?: string[]; opacity?: number; x?: number; y?: number; width?: number }> = ({ effect, seed = 1, palette, opacity = 1, x, y, width }) => {
  const frame = useCurrentFrame();
  const { fps, width: W, height: H } = useVideoConfig();
  const ref = useRef<HTMLCanvasElement>(null);
  const def = PIXEL_FX[effect];
  const meta = def?.mod.meta;
  const [w, h] = meta?.size ?? [1, 1];
  const k = def ? Math.max(1, Math.floor((W * (width ?? def.width)) / w)) : 1;
  const pal = palette ?? def?.palette;

  useLayoutEffect(() => {
    const c = ref.current;
    if (!c || !def) return;
    const key = `${effect}|${seed}|${(pal ?? []).join(",")}`;
    let st = live.get(key);
    if (!st || st.n > frame) {
      st = { fx: createFx(def.mod, { x: meta.origin[0], y: meta.origin[1], seed, ...(pal ? { palette: pal } : {}) }), n: -1, key };
      live.set(key, st);
      if (live.size > 6) live.delete(live.keys().next().value as string);
    }
    while (st.n < frame) {
      if (st.n >= 0) st.fx.update(1 / fps);
      st.n++;
    }
    const f = createFrame(w, h);
    clearFrame(f);
    st.fx.draw(f, "back");
    st.fx.draw(f, "front");
    const img = new ImageData(w, h);
    composite(f, img.data, null);
    const ctx = c.getContext("2d");
    if (ctx) { ctx.clearRect(0, 0, w, h); ctx.putImageData(img, 0, 0); }
  }, [frame, effect, seed, pal, fps, def, meta, w, h]);

  if (!def) return null;
  return <canvas ref={ref} width={w} height={h} style={{ position: "absolute", left: (x ?? def.x) * W - (w * k) / 2, top: (y ?? def.y) * H - (h * k) / 2, width: w * k, height: h * k, imageRendering: "pixelated", opacity, pointerEvents: "none" }} />;
};
