// Hand-written motions adapted from other projects. Not touched by scripts/import_opus.py, which only regenerates registry.ts (it merges EXTRA in).
import type {MotionDef} from '../core/types';
import {markerUnderlineTitle} from './marker-underline-title';
import {impactPunch} from './impact-punch';
import {logoLockupOutro} from './logo-lockup-outro';

export const EXTRA: Record<string, MotionDef<any>> = {
  'marker-underline-title': markerUnderlineTitle,
  'impact-punch': impactPunch,
  'logo-lockup-outro': logoLockupOutro,
};
