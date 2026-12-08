import React from "react";
import { OPUS } from "./registry";
import { THEME } from "../graphics/theme";
import { mixHex } from "./core/hud-kit";
import { WarpContext, makeWarp } from "../warp/remotion-warp";

// Renders one imported Opus motion full-frame. `props` overrides the motion's defaults (text, data) and the colour props the motion declares are painted from the reel's
// palette (THEME) unless the caller sets them. Defaults carry demo words, so callers must pass every text prop they use (agent/opus.py does).
export const themeColors = (colorProps: string[]): Record<string, any> => {
  const out: Record<string, any> = {};
  for (const k of colorProps) {
    const n = k.toLowerCase();
    if (n === "colors" || n === "palette") { out[k] = [0, 1, 2, 3, 4, 5].map((i) => mixHex(THEME.accent2, THEME.accent, i / 5)); continue; }      // a series of colours: a ramp between the palette's two accents
    if (/(^|[^a-z])(bg|background|backdrop|paper|base|sky)([^a-z]|$)|^bg|background/.test(n)) out[k] = "transparent";      // the reel's own gradient (Background) shows through, so the shrunken motion has no box edge
    else if (/accent|highlight|hot|glow|brand|primary|main|key/.test(n)) out[k] = THEME.accent;
    else if (/(text|ink|fg|label|title|type|font)/.test(n)) out[k] = THEME.text;
    else if (/(card|panel|surface|box|plate|bubble)/.test(n)) out[k] = THEME.card;
    else if (/(border|edge|line|stroke|rule|grid|muted|dim|sub)/.test(n)) out[k] = THEME.cardEdge;
    else if (/(second|alt|secondary|accent2)/.test(n)) out[k] = THEME.accent2;
  }
  return out;
};

export const OpusScene: React.FC<{ id: string; props?: Record<string, unknown>; colorProps?: string[]; warp?: number[][] }> = ({ id, props = {}, colorProps = [], warp }) => {
  const def = OPUS[id];
  if (!def) return null;
  const C = def.component as React.FC<any>;
  const scene = <C {...def.defaultProps} {...themeColors(colorProps)} {...props} />;
  return warp && warp.length ? <WarpContext.Provider value={makeWarp(warp)}>{scene}</WarpContext.Provider> : scene;
};
