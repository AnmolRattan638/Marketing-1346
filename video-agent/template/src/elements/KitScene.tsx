import React from "react";
import { AbsoluteFill } from "remotion";
import { Heading } from "../graphics/Heading";
import { LOGO_SAFE_TOP, THEME } from "../graphics/theme";
import { KBuilding, KSearch, KCard, KChips, KCounter, KGrowth, KLine, KNodeFlow, KRows, KSlots, KStamp, KToast, KToggle, KGlowButton, timeAt } from "./kit";

export type KitRecipe = "journey" | "stack" | "counter" | "slots" | "toggle" | "focus" | "rivals" | "guest";
export interface KitSpec {
  recipe: KitRecipe;
  heading: string;
  heading2?: string;
  kicker?: string;
  items?: string[];
  chips?: string[];
  times: { heading: number; items: number[]; chips: number };
  value?: number; // counter: a number the script says
  prefix?: string;
  suffix?: string;
  label?: string;
  off?: string; // toggle
  on?: string;
  confirm?: string; // slots: the button word
  confirmAt?: number;
  stamp?: string; // optional stamp that slams after the last item (rivals: the word over the dark building)
  stampAt?: number;
}

// A scene drawn from the element kit (agent/kit.py fills the spec from the script). Everything sits between the logo and the caption zone (y 300-1400).
export const KitScene: React.FC<{ spec: KitSpec }> = ({ spec }) => {
  const { recipe, items = [], chips = [], times } = spec;
  const head = Math.max(0.1, times.heading);
  const base = head + 0.6;
  const top = (
    <div style={{ position: "absolute", left: 80, right: 80, top: LOGO_SAFE_TOP }}>
      <Heading kicker={spec.kicker} heading={spec.heading} heading2={spec.heading2} at={head} size={recipe === "focus" ? 132 : 104} align={recipe === "focus" ? "center" : "left"} />
    </div>
  );
  let body: React.ReactNode = null;
  if (recipe === "journey") {
    body = <div style={{ position: "absolute", left: 120, top: 760 }}><KNodeFlow items={items} times={times.items} base={base} size={62} /></div>;
  } else if (recipe === "stack") {
    body = (
      <div style={{ position: "absolute", left: 80, top: 720 }}>
        <KCard at={head + 0.35} pad={48}><KRows items={items} times={times.items} base={base} size={60} gap={40} /></KCard>
      </div>
    );
  } else if (recipe === "counter") {
    body = (
      <>
        <div style={{ position: "absolute", left: 0, right: 0, top: 640 }}><KCounter value={spec.value ?? 0} prefix={spec.prefix} suffix={spec.suffix} label={spec.label} at={base} /></div>
        <div style={{ position: "absolute", left: 160, top: 1020 }}><KGrowth at={base + 0.3} w={760} h={380} /></div>
      </>
    );
  } else if (recipe === "slots") {
    body = (
      <div style={{ position: "absolute", left: 100, right: 100, top: 740 }}>
        <KSlots items={items} times={times.items} base={base} selected={Math.min(1, items.length - 1)} confirm={spec.confirm || "OK"} confirmAt={spec.confirmAt ?? timeAt(times.items, items.length - 1, base) + 0.7} />
      </div>
    );
  } else if (recipe === "rivals") {
    const t0 = timeAt(times.items, 0, base), t1 = timeAt(times.items, 1, base);
    body = (
      <div style={{ position: "absolute", left: 90, right: 90, top: 640, display: "flex", justifyContent: "space-between" }}>
        <KBuilding label={items[0] || ""} at={t0} lit />
        <KBuilding label={items[1] || ""} at={t1} lit={false} markAt={t1 + 0.6} mark={spec.stamp || "\u2717"} />
      </div>
    );
  } else if (recipe === "guest") {
    const mid = items.slice(1, -1), last = items[items.length - 1];
    const tMid = mid.map((_, i) => timeAt(times.items, i + 1, base));
    body = (
      <>
        <div style={{ position: "absolute", left: 90, top: 700 }}><KSearch text={items[0] || ""} at={timeAt(times.items, 0, base)} /></div>
        {mid.length ? <div style={{ position: "absolute", left: 90, top: 900 }}><KCard at={tMid[0] - 0.2} pad={44} w={900}><KRows items={mid} times={tMid} base={base} icon="cross" size={52} gap={34} dim /></KCard></div> : null}
        <div style={{ position: "absolute", left: 0, right: 0, top: 1240, textAlign: "center" }}><KStamp word={last} at={timeAt(times.items, items.length - 1, base)} /></div>
      </>
    );
  } else if (recipe === "toggle") {
    body = <div style={{ position: "absolute", left: 0, right: 0, top: 760 }}><KToggle off={spec.off || ""} on={spec.on || ""} at={base} /></div>;
  } else {
    body = (
      <>
        <div style={{ position: "absolute", left: 0, right: 0, top: LOGO_SAFE_TOP + 560 }}><KLine at={head + 0.7} /></div>
        {chips.length ? <div style={{ position: "absolute", left: 80, right: 80, top: LOGO_SAFE_TOP + 640 }}><KChips labels={chips} base={head + 1.0} /></div> : <div style={{ position: "absolute", left: 160, top: 1000 }}><KGrowth at={head + 0.9} /></div>}
      </>
    );
  }
  return (
    <AbsoluteFill>
      {top}
      {body}
      {spec.stamp && recipe !== "rivals" ? <div style={{ position: "absolute", left: 0, right: 0, top: 1260, textAlign: "center" }}><KStamp word={spec.stamp} at={spec.stampAt ?? base + 2} /></div> : null}
      {recipe !== "focus" && chips.length ? <div style={{ position: "absolute", left: 80, right: 80, top: 1330 }}><KChips labels={chips} times={[times.chips]} base={times.chips} size={32} /></div> : null}
    </AbsoluteFill>
  );
};

export { KToast, KGlowButton, THEME };
