# pixelfx

`core/` and the four effects in `fx/` (confetti, coin-collect, firework-burst, poof) are copied unchanged from https://github.com/patch-gg/pixelfx (v0.3.1),
MIT License, Copyright (c) 2026 Patch (see LICENSE). Effects and `core/sim.js` that say so at the top of their file adapt Sprite Fusion's open-source pixel art VFX
(https://www.spritefusion.com/pixel-art-vfx), MIT License, Copyright (c) 2026 Hugo Duprez; `core/act.js` adapts Hollow Crown (https://github.com/rehan-remade/hollow-crown),
MIT License, Copyright (c) 2026 rehan-remade. The font in pixelfx's `gallery/fonts` is Patch's own and is NOT covered by the MIT licence: it is not included here.

`PixelFx.tsx` and `index.ts` are ours: they play an effect frame by frame inside Remotion (deterministic: the effects use a seeded random generator).
