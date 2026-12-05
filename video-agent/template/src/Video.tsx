import React from "react";
import { AbsoluteFill, Sequence } from "remotion";
import { useManifest } from "./hooks/useManifest";
import { NarrationTrack } from "./audio/NarrationTrack";
import { MusicBed } from "./audio/MusicBed";
import { SFXCue } from "./audio/SFXCue";
import type { NarrationRange } from "./audio/useDucking";
import ExampleScene from "./sequences/ExampleScene";
import KitchenSink from "./sequences/KitchenSink";
import FootageScene from "./sequences/FootageScene";
import GraphicScene from "./sequences/GraphicScene";
import { LogoBug } from "./components/LogoBug";
import { applyTheme } from "./graphics/themes";
import { Presenter } from "./graphics/Presenter";
import { StageContext } from "./graphics/theme";
import { PresenterLaneContext } from "./components/presenterLane";

// Map of component path (as used in manifest.scenes[].component) to the
// actual React component. Add entries here as you create new scene files.
const sceneRegistry: Record<string, React.ComponentType<any>> = {
  "sequences/ExampleScene": ExampleScene,
  "sequences/KitchenSink": KitchenSink,
  "sequences/FootageScene": FootageScene,
  "sequences/GraphicScene": GraphicScene,
};

export const Video: React.FC = () => {
  const manifest = useManifest();
  applyTheme((manifest as any).look?.palette, (manifest as any).look);

  // Compute each scene's start frame and duration-in-frames from the manifest.
  // durationFromAudio paths are resolved at build time by the Root-level
  // composition setup (see Root.tsx); here we trust manifest.scenes[].duration.
  const fps = manifest.video.fps;
  const narrationRanges: NarrationRange[] = [];
  let cursor = 0;
  const resolved = manifest.scenes.map((s) => {
    const dur = s.duration ?? 0;
    const durFrames = Math.round(dur * fps);
    const startFrame = cursor;
    cursor += durFrames;
    if (s.narration) {
      narrationRanges.push({ startFrame, endFrame: startFrame + durFrames });
    }
    return { scene: s, startFrame, durationFrames: durFrames };
  });

  const stage = ((manifest as any).presenter?.clips ?? []).some((c: any) => c.alpha) ? ((manifest as any).presenter?.frame?.stage ?? 0.66) : 1;
  return (
    <StageContext.Provider value={stage}>
    <AbsoluteFill>
      {/* Music bed sits at the root so it plays continuously */}
      {manifest.audio.music && (
        <MusicBed
          src={manifest.audio.music.src}
          baseVolume={manifest.audio.music.baseVolume}
          duckTo={manifest.audio.music.duckTo}
          narrationRanges={narrationRanges}
        />
      )}

      {resolved.map(({ scene, startFrame, durationFrames }) => {
        const SceneComponent = sceneRegistry[scene.component];
        if (!SceneComponent) {
          throw new Error(
            `Scene component "${scene.component}" not in sceneRegistry. Register it in Video.tsx.`
          );
        }
        const mid = startFrame + durationFrames / 2;
        const hidden = (((manifest as any).presenter?.hide ?? []) as number[][]).some((r) => mid >= r[0] && mid < r[1]);
        return (
          <StageContext.Provider key={scene.id} value={hidden ? 1 : stage}>
          <PresenterLaneContext.Provider value={{ clips: (manifest as any).presenter?.clips ?? [], start: startFrame, full: (manifest as any).presenter?.frame?.alphaFull ?? 0.66, compact: (manifest as any).presenter?.frame?.alphaCompact ?? 0.6 }}>
          <Sequence
            from={startFrame}
            durationInFrames={durationFrames}
            name={scene.id}
          >
            <SceneComponent {...(scene.props ?? {})} />
            {scene.narration && <NarrationTrack src={scene.narration} />}
            {scene.sfx.map((cue, i) => (
              <SFXCue key={i} src={cue.src} atSecond={cue.atSecond} volume={cue.volume} />
            ))}
          </Sequence>
          </PresenterLaneContext.Provider>
          </StageContext.Provider>
        );
      })}
      {((manifest as any).presenter?.src?.length || (manifest as any).presenter?.clips?.length) ? <Presenter spec={(manifest as any).presenter} /> : null}
      {manifest.brand?.logo && (
        <Sequence from={0} durationInFrames={Math.max(1, (resolved.find((r) => r.scene.id === "outro")?.startFrame ?? cursor))}>
          <LogoBug logo={manifest.brand.logo} />
        </Sequence>
      )}
    </AbsoluteFill>
    </StageContext.Provider>
  );
};
