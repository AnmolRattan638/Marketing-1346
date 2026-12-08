import { Config } from "@remotion/cli/config";

Config.setVideoImageFormat("jpeg");
Config.setOverwriteOutput(false);
Config.setConcurrency(null); // use all cores
// Files the agent stages live under ./public/assets/run, and manifest paths
// look like "assets/run/narration/s1.mp3" (relative to ./public).
Config.setPublicDir("public");

// The imported Opus motions load Google Fonts at import time (a network fetch per render): replace them with the template's own font (src/opus/fontstub.ts).
Config.overrideWebpackConfig((c) => {
  // eslint-disable-next-line @typescript-eslint/no-var-requires
  const webpack = require("webpack");
  const stub = require("path").resolve(process.cwd(), "src/opus/fontstub.ts");
  const warp = require("path").resolve(process.cwd(), "src/warp/remotion-warp.ts");
  // inside src/opus, `remotion` is the warp shim (same exports, but useCurrentFrame follows the script's timing: src/warp/remotion-warp.ts)
  const toWarp = new webpack.NormalModuleReplacementPlugin(/^remotion$/, (r: any) => { if (/[\\/]src[\\/]opus[\\/]/.test(r.context || "")) r.request = warp; });
  return { ...c, plugins: [...(c.plugins || []), new webpack.NormalModuleReplacementPlugin(/^@remotion\/google-fonts\/.*/, stub), toWarp] };
});
Config.setChromiumOpenGlRenderer("angle");      // the 3D backdrop (src/graphics/Depth3D.tsx) needs WebGL: software ANGLE (swiftshader) works on GPU-less CI runners
