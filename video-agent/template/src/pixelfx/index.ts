// The pixelfx effects the planner can use, and the palette each is recoloured with so none of them is off-brand. Add an effect: copy its file under fx/, import it here.
import * as confetti from "./fx/ui/confetti.js";
import * as coinCollect from "./fx/ui/coin-collect.js";
import * as fireworkBurst from "./fx/explosions/firework-burst.js";
import * as poof from "./fx/spawn/poof.js";

export const GOLD7 = ["#2a1d05", "#6b4a0a", "#a8800f", "#c9a84c", "#f0c040", "#fff0b3", "#ffffff"];
export const PAPER7 = ["#f0c040", "#fff0b3", "#e8ebf2", "#c9a84c", "#9aa3b2", "#ffe27a", "#ffffff"];
export const SMOKE6 = ["#0d182b", "#1a2a44", "#5b6b88", "#9aa3b2", "#e8ebf2", "#ffffff"];

export interface PixelDef { mod: any; palette?: string[]; /** where the effect sits, fraction of the frame (its pixel box is centred there) */ x: number; y: number; /** the share of the frame width its pixel box fills */ width: number }
export const PIXEL_FX: Record<string, PixelDef> = {
  confetti: { mod: confetti, palette: PAPER7, x: 0.5, y: 0.62, width: 0.98 },
  "coin-collect": { mod: coinCollect, x: 0.5, y: 0.5, width: 0.9 },
  "firework-burst": { mod: fireworkBurst, palette: GOLD7, x: 0.5, y: 0.42, width: 0.95 },
  poof: { mod: poof, palette: SMOKE6, x: 0.5, y: 0.5, width: 0.6 },
};
export const PIXEL_IDS = Object.keys(PIXEL_FX);
