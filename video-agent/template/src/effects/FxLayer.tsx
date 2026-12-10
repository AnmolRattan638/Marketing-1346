import React from "react";
import { Sequence, useVideoConfig } from "remotion";
import { StatCounter } from "./StatCounter";
import { GlitchText } from "./GlitchText";
import { PopTitle } from "./PopTitle";
import { LowerThird } from "./LowerThird";
import { QuoteUnderline } from "./QuoteUnderline";
import { PixelFx } from "../pixelfx/PixelFx";

export interface FxItem {
  type: "stat" | "glitch" | "title" | "lower_third" | "shake" | "quote" | "pixel";
  atSecond: number; // from the scene start (the start of the spoken word it belongs to)
  seconds: number;
  text?: string;
  label?: string;
  value?: number;
  prefix?: string;
  suffix?: string;
  wordTimes?: number[]; // quote: second each word is spoken, from the start of this graphic
  wordEnds?: number[];
  effect?: string; // pixel: a pixelfx effect id (src/pixelfx/index.ts), drawn at its own place; seed / y fix the look and the height (agent/pixel_plan.py)
  seed?: number;
  y?: number;
}

// The graphics of one scene. Each one lives in its own <Sequence>, so its animation starts exactly on its word.
// (Shakes act on the footage, see motion.ts, and are skipped here.)
export const FxLayer: React.FC<{ items: FxItem[] }> = ({ items }) => {
  const { fps } = useVideoConfig();
  return (
    <>
      {items
        .filter((it) => it.type !== "shake")
        .map((it, i) => (
          <Sequence key={`${it.type}-${i}`} from={Math.round(it.atSecond * fps)} durationInFrames={Math.max(1, Math.round(it.seconds * fps))}>
            {it.type === "stat" && typeof it.value === "number" ? (
              <StatCounter value={it.value} prefix={it.prefix} suffix={it.suffix} label={it.label ?? it.text} />
            ) : null}
            {it.type === "glitch" && it.text ? <GlitchText text={it.text} /> : null}
            {it.type === "title" && it.text ? <PopTitle text={it.text} label={it.label} /> : null}
            {it.type === "quote" && it.text && it.wordTimes ? <QuoteUnderline text={it.text} label={it.label} wordTimes={it.wordTimes} wordEnds={it.wordEnds ?? []} /> : null}
            {it.type === "lower_third" && it.text ? <LowerThird text={it.text} label={it.label} /> : null}
            {it.type === "pixel" && it.effect ? <PixelFx effect={it.effect} seed={it.seed} y={it.y} /> : null}
          </Sequence>
        ))}
    </>
  );
};
