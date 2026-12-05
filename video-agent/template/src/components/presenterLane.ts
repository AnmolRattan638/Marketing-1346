import React from "react";
import type { CutLike } from "../graphics/presenterGeometry";

// The presenter's cuts and where the current scene starts, so the captions can follow his head (set per scene in Video.tsx).
export const PresenterLaneContext = React.createContext<{ clips: CutLike[]; start: number; full: number; compact: number } | null>(null);
