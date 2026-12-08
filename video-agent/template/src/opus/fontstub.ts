// Stand-in for every @remotion/google-fonts/<Family> import inside src/opus (aliased in remotion.config.ts): the imported motions ask for ~40 Google families at import time,
// which is a network fetch per render. Every family resolves to the template's own head font instead, so nothing downloads and the reel keeps one typeface.
import { FONT_HEAD } from "../graphics/theme";

export const fontFamily = FONT_HEAD;
export const loadFont = () => ({ fontFamily: FONT_HEAD, fonts: {}, unicodeRanges: {}, waitUntilDone: async () => {} });
