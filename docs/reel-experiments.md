# Reel experiments (from the Nov 19–28 insights)

**Why:** 8 reels, ~100–230 views each, 0 follows, 0 shares. Every retention curve dropped to ~5–10% by second 1–3; avg watch 1–6 s on 27–57 s reels; skip rate 52–93%. The 27–32 s reels did best; the 42–57 s ones worst.

**What changed in the agent**
- Script budget 80–118 words (≈30–45 s), counted-list structure (hook statement with a stake → first-hand proof → count promise → 3 items → keyword ask). Replaced the 45–68 word (17–25 s) pain-poke-recap test after the 14-reel viral analysis (median ~47 s).
- Every reel's *opening* is one experiment arm; everything else stays fixed:
  `proof` (real screenshot + orbit on frame 1, he appears on the twist) · `phone` · `slam` · `zig`.
  The arm rotates per reel. Force one: env `REEL_HOOK_ARM=proof` or `config.json -> experiment.arm`.
- Each run writes `experiment.json` next to the video and logs `experiment: opening = <arm>`.

**How to read it (needs ~2 reels per arm before believing anything)**
| What | Where | Target |
|---|---|---|
| 3-second hold = 100 − skip rate | Instagram insights | > 60% (was 7–48%) |
| Average watch | insights | > 8 s |
| Saves / shares | insights | > 0 |
| Non-follower views | views over time | > 500 before judging reach |

Turn OFF auto-translation/dubbing on each reel (78% of one reel's views were translated, not your audience).

**Log (fill after 48 h)**
| Date | Arm | Seconds | Views | Skip % | Avg watch | Likes/Saves/Shares | Notes |
|---|---|---|---|---|---|---|---|

## Old-style test (5 reels)

Reach fell from ~120-150 views and 55-61% skip (weeks of 16 and 23 November) to ~65 views and 82-85% skip (from 30 November). Editing and script rules changed together in #144, #145, #148, #149 and #157, so
the next 5 reels are made the old way (`video-agent/agent/classic.py`, switch `classic_test` in `video-agent/config.json`), then the pipeline goes back to the current style by itself.

| What | Old style (test) | Current |
|---|---|---|
| Presenter cuts | even, ~2.4 s, not on words | every ~1.5 s on speech pauses |
| Zoom steps | 1.0 / 1.05 / 1.1 | 1.0 / 1.07 / 1.14 |
| Picture pulses | none added | at least one every ~2.6 s |
| Transitions | the planner's choice or the mixed set | punchy / soft sets matched to the beat |
| Giant word, exploding caption, forced proof scene | off | on |
| Opening | phone or slam | proof, phone, slam, zig in turn |
| Script structure | the old rotating structures | counted list only |
| Hook language | Hinglish allowed (CTA stays English) | English only |

Entries in `video-agent/state/experiments.json` carry `"style": "classic"` or `"current"`; that is how the 5 are counted. Force with `REEL_STYLE=classic|current`.

Reading it: fill the sheet above for each classic reel, then compare the average 3-second hold (100 - skip %) and average watch with the baseline (skip ~83% since 30 November). Under about 500 views a reel
says little: five reels in a row is a hint, not a proof (alternating old and current would be stronger, set `REEL_STYLE` per day if you want that).
