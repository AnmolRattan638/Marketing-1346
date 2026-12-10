import { Background } from "../graphics/Background";
import React from "react";
import { Composition, registerRoot } from "remotion";
import GraphicScene from "../sequences/GraphicScene";
import { applyTheme } from "../graphics/themes";
import { LOCOMOTION } from "../locomotion/registry";
import { KitSpec } from "../elements/KitScene";
import { OPUS } from "../opus/registry";
import { PIXEL_IDS } from "../pixelfx";
import { PixelFx } from "../pixelfx/PixelFx";
import { OpusScene } from "../opus/OpusScene";
import opusKnow from "../../../opus_data/opus_motions.json";

// Preview of every imported template exactly as the reel shows it:  npx remotion still src/lab/index.ts <id> out.png --frame=60 --props='{"variant":"glass","props":{"text":"Hi"},"anchors":[[0,0]]}'
applyTheme();
const mk = (id: string): React.FC<{ variant?: string; props?: Record<string, unknown>; anchors?: [number, number][] }> => ({ variant = "default", props = {}, anchors }) => (
  <GraphicScene layout="tpl" words={[]} times={{ heading: 0, mock: 0, items: [], chips: 0 }} tpl={{ id, variant, props, anchors }} showProgress={false} />
);
const kitComp: React.FC<{ spec: KitSpec; palette?: Record<string, string> }> = ({ spec, palette }) => { applyTheme(palette as any, { bg: "none", signature: false, vignette: 0.2 }); return <GraphicScene layout="kit" words={[]} times={{ heading: 0, mock: 0, items: [], chips: 0 }} kit={spec} showProgress={false} />; };
const T = { heading: 0.2, items: [1.0, 1.8, 2.6, 3.4], chips: 3.6 };
export const KIT_DEMOS: Record<string, KitSpec> = {
  "kit-journey": { recipe: "journey", heading: "Guest ka safar", kicker: "Step by step", items: ["Google par dekha", "Rooms dekhe", "Booking mili"], times: T },
  "kit-stack": { recipe: "stack", heading: "Teen cheezein", items: ["Rooms", "Rates", "Booking"], times: T, chips: ["Ready"] },
  "kit-counter": { recipe: "counter", heading: "Leads mile", value: 850, suffix: "+", label: "leads found", times: T },
  "kit-slots": { recipe: "slots", heading: "Seedhi booking", items: ["Deluxe room", "12 Dec", "Pay now"], times: T, confirm: "Book", confirmAt: 3.4 },
  "kit-toggle": { recipe: "toggle", heading: "Enquiry ya booking", off: "Enquiry form", on: "Booking engine", times: T },
  "kit-rivals": { recipe: "rivals", heading: "Guest kahan gaya", items: ["Mera hotel", "Competitor"], times: T, stamp: "NAHI MILA" },
  "kit-guest": { recipe: "guest", heading: "Guest ne search kiya", items: ["best hotel near me", "Rooms nahi dikhe", "Rate nahi mila", "Booking gayi"], times: T },
  "kit-focus": { recipe: "focus", heading: "Mera hotel", kicker: "Sochiye", chips: ["Rooms", "Rates"], times: T },
};
const opusComp: React.FC<{ id: string; palette?: Record<string, string> }> = ({ id, palette }) => { applyTheme(palette as any, { bg: "none", signature: false, vignette: 0.2 }); const k = (opusKnow as any[]).find((m) => m.id === id); return <OpusScene id={id} colorProps={k?.colorProps || []} />; };
const opusSceneComp: React.FC<{ opus: any; illustrative?: boolean; palette?: Record<string, string> }> = ({ opus, illustrative, palette }) => { applyTheme(palette as any, { bg: "none", signature: false, vignette: 0.2 }); return <GraphicScene layout="opus" words={[]} times={{ heading: 0, mock: 0, items: [], chips: 0 }} opus={opus} illustrative={illustrative} showProgress={false} />; };
const depthComp: React.FC<{ palette?: Record<string, string> }> = ({ palette }) => { applyTheme(palette as any, { bg: "depth3d", signature: false, vignette: 0.2 }); return <Background />; };
const pixelComp: React.FC<{ id: string }> = ({ id }) => { applyTheme(undefined as any, { bg: "none", signature: false, vignette: 0.2 }); return <><Background /><PixelFx effect={id} /></>; };
export const LabRoot: React.FC = () => (
  <>
    {PIXEL_IDS.map((id) => <Composition key={"pixel-" + id} id={"pixel-" + id} component={pixelComp as any} durationInFrames={120} fps={30} width={1080} height={1920} defaultProps={{ id }} />)}
    <Composition id="bg-depth" component={depthComp as any} durationInFrames={300} fps={30} width={1080} height={1920} />
    <Composition id="opus-scene" component={opusSceneComp as any} durationInFrames={270} fps={30} width={1080} height={1920} defaultProps={{ opus: { id: "myth-vs-fact", props: {}, colorProps: [] } }} />
    {Object.entries(OPUS).map(([id, def]) => (
      <Composition key={"opus-" + id} id={"opus-" + id} component={opusComp as any} durationInFrames={def.durationInFrames} fps={30} width={1080} height={1920} defaultProps={{ id }} />
    ))}
    {Object.entries(KIT_DEMOS).map(([id, spec]) => (
      <Composition key={id} id={id} component={kitComp as any} durationInFrames={150} fps={30} width={1080} height={1920} defaultProps={{ spec }} />
    ))}
    {Object.keys(LOCOMOTION).map((id) => (
      <Composition key={id} id={id} component={mk(id)} durationInFrames={150} fps={30} width={1080} height={1920} defaultProps={{ variant: "default", props: {} }} />
    ))}
  </>
);

