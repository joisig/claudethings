---
name: beeminder-cw
description: Enter Joi's daily CrankWheel hours into his Beeminder goal timeboxcrankwheel (a "do less" goal), or check what is there. Use when Joi asks to put his CrankWheel / cw hours into Beeminder, update or fix the timeboxcrankwheel goal, or asks what Beeminder has for recent days. The hours usually come from daylog's `* cw ~Xh (of Y)` lines.
---

# beeminder-cw — CrankWheel hours into Beeminder

Goal: https://www.beeminder.com/joi/timeboxcrankwheel. It is a **do-less goal**
(Beeminder type "drinker", units hours, daily sum): it caps how much time Joi spends on
CrankWheel. Every day Beeminder has no real datapoint for gets a *pessimistic
presumption* (comment `PESSIMISTIC PRESUMPTION #THISWILLSELFDESTRUCT`), which counts
against him until a real datapoint replaces it.

## Tool

```bash
/Users/joi/.claude/skills/beeminder-cw/bin/beeminder-cw show [DAYS]
/Users/joi/.claude/skills/beeminder-cw/bin/beeminder-cw set [--dry-run] [--replace] YYYY-MM-DD=HOURS ...
```

Always invoke it by that absolute path. The token is in
`~/.nonsensitive-env/beeminder_token` (the token alone). The tool reads it and never
prints it. Do not cat the file or pass the token on a command line.

- `show` prints the goal state (safe buffer, limit) and the datapoints for the last
  DAYS days, presumptions marked.
- `set` gives each day exactly one real datapoint. It creates the day's datapoint when
  there is none (Beeminder then removes the presumption by itself). It leaves a day
  alone when it already has the same value, and it reports a day that has another value.
  Only `--replace` changes an existing value.

## Rules

1. **Every day gets a datapoint, 0 included.** On a do-less goal a day without CrankWheel
   work must be entered as `0`, weekends too. A missing day keeps its presumption.
   Only days up to today: `set` refuses future dates, so skip the rest of a week that
   daylog shows through Sunday.
2. **No comment on datapoints.** Not "daylog estimate", not anything. New datapoints
   get none, and `--replace` changes only the value, so a comment Joi wrote stays.
   Run one `set` at a time.
3. **Where the hours come from:** the `* cw ~Xh (of Y)` lines from the `daylog` skill, in
   this conversation or done now with daylog's "Estimating hours" rules. Use Joi's
   own numbers instead when he gives them. Estimates are in half-hour steps; the tool
   accepts quarter hours for numbers Joi gives.
4. **Run `show` first** for the range, so you know which days already have real data.
   Days Joi already entered by hand are usually right: leave them unless he says
   otherwise.
5. **When the value is different, ask.** If a day already has a real value that differs
   from the estimate, show both and ask Joi before using `--replace`.
6. When Joi asked for the entry, post without asking again. Afterwards, show a table of
   what was created, left alone or skipped, and the new safe buffer (`show`).

## Example

```bash
B=/Users/joi/.claude/skills/beeminder-cw/bin/beeminder-cw
$B show 10
$B set 2026-12-09=2.5 2026-12-10=4 2026-12-11=3 2026-12-12=1 2026-12-13=0 2026-12-14=3.5
$B show 10
```
