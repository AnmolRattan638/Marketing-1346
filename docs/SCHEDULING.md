# Making the daily runs start on time

GitHub's own `schedule:` is not reliable for this repository. Measured on 19 Nov 2026: the draft set for 08:00 IST started at 16:00 IST, the "every 10 minutes" approval check ran about every 8 hours, and the "every 6 hours" analytics sync ran twice a day. Scheduled runs on a quiet repository are the first to be delayed, and nothing in the workflow files can change that.

The reliable fix is a small outside timer that tells GitHub to start the run at the exact time. The workflows are safe to start more than once: a second start finds today's work already done and stays quiet, so the old GitHub schedule can stay as a backup.

## One-time setup (about 5 minutes, free)

1. **Create a token.** GitHub, Settings, Developer settings, Personal access tokens, Fine-grained tokens, Generate new token. Repository access: only `Marketing-1346`. Permission: Actions, Read and write. Copy the token.
2. **Create two jobs on cron-job.org** (free; any service that can send a timed HTTP POST works). Set the timezone to Asia/Kolkata.

| Job | Time | URL |
|---|---|---|
| Reel 1 + carousel draft | 08:00 every day | `https://api.github.com/repos/AnmolRattan638/Marketing-1346/actions/workflows/daily-draft.yml/dispatches` |
| Reel 2 (optional backup) | 17:00 every day | `https://api.github.com/repos/AnmolRattan638/Marketing-1346/actions/workflows/second-reel.yml/dispatches` |

For both: method POST, body `{"ref":"main"}`, and these headers:

```
Authorization: Bearer <your token>
Accept: application/vnd.github+json
Content-Type: application/json
```

A success returns HTTP 204 (no body). Keep the token private: it can start workflows in this repository.

## What each run does

- **Daily draft (08:00):** carousel, captions and reel 1 (same script). You approve the carousel in Telegram and post reel 1 yourself.
- **Second reel (now starts together with reel 1):** the Daily draft run starts it the moment reel 1's script is saved, so both reels render at the same time. Set the repository variable `REEL2_WITH_REEL1` to `0` to go back to the separate evening start. The 17:00 timer can stay as a backup: it does nothing when reel 2 already exists. Details: a different service, its own research, verified facts and script, then its own video. It arrives in Telegram as "Reel 2 of today". Post it yourself.
- Starting either one again the same day does nothing (`data/master/<date>-2.json` and `data/drafts/<date>.json` mark the day as done). Use "Redo" in the manual run form to force it.

## When a run fails: lessons first, then an automatic restart

1. **The mistake becomes a lesson.** Every rejected script is saved in `data/script_lessons.json` with the rule it broke, a count, and the last concrete mistakes (the beat, the exact word, where it was heard, what to write instead). The next script prompt shows each rule with "LAST TIME you wrote this and it was rejected: ...". The file is committed even when the run fails (the save step is `if: always()`).
2. **Pronunciation is checked like any other rule.** A spoken line with a word the voice would say wrong (an unknown ALL-CAPS word such as `SERP`, digits glued to letters such as `2BHK`, a leftover symbol) is rejected, and only that beat is rewritten. The DM keywords (SITE, BOT, ...) are allowed. The video stage checks the same thing again and stops before any recording.
3. **The run starts again after the failure.** When the script step fails, `src/retry.py` runs as the LAST step, after the lessons are saved: it waits `RETRY_DELAY` seconds (default 120), starts the same workflow with `attempt` + 1, and tells you in Telegram what went wrong. It stops after `RETRY_MAX` attempts (default 3). Set the repository variables `RETRY_MAX` / `RETRY_DELAY` to change them (`RETRY_MAX` = 1 turns the restart off).

Applies to **Daily draft** and **Second reel**. Note: in Daily draft a rejected script is deliberately not fatal (the carousel and captions still go out and the reel writes its own script), so that case does not restart; Second reel exits with an error and does restart.


## If the outside timer stops working (what to check)

How to tell: open Actions > Daily draft. A run started by your timer says **workflow_dispatch**; one started by GitHub's own backup says **schedule**. On 2 Dec 2026 all of the last 10 runs said `schedule` and started 7 to 10 hours late, which means the timer was not starting anything.

Check, in this order, on cron-job.org:
1. The job is **enabled**, and its timezone is **Asia/Kolkata** (08:00 every day).
2. Open the job's **History**. A red entry shows the reason: **401 or 403** = the GitHub token expired, was revoked, or lacks the permission; **404** = wrong repository name or workflow file in the URL; **422** = the body must be exactly `{"ref":"main"}`.
3. **Fine-grained tokens expire.** GitHub > Settings > Developer settings > Fine-grained tokens: check the expiry date. Make a new one (repository: only `Marketing-1346`; permission: Actions, Read and write) and paste it into the job's `Authorization: Bearer ...` header.
4. A working call returns **204**, and a new run appears within seconds.

## The safety net (so a missed timer never costs a whole day)

`.github/workflows/catch-up.yml` (`src/catchup.py`) runs ten short checks spread over the day at odd minutes. If it is past 08:45 IST and no Daily draft run exists today (or past 17:45 IST and no Second reel run), it starts that run and sends you a Telegram message saying neither the timer nor GitHub's schedule started it. It does nothing when the run already started, a failed run is not restarted by it (the automatic restart handles failures), and starting twice is safe. If you see that Telegram message more than now and then, the timer needs fixing.
