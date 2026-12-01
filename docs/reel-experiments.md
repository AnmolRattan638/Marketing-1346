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
