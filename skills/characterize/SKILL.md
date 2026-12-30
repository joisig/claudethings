---
name: characterize
description: Get made-up copies of customer files (contracts, invoices, spreadsheets, statements) that behave like the real ones but reveal no customer data, so that this session can develop, test and tune against them. A separate Claude Code on AWS Bedrock in the EU reads the originals and makes the copies; this session writes the brief and gets only what Joi releases. Use when Joi has real customer documents to use as examples or test cases, when a task needs customer data that must not enter this session, or when Joi says characterize, anonymize or make safe copies.
---

# characterize — made-up copies of customer files

Customer data must not enter a Claude Code session on a subscription (bboo `COMPLIANCE.md`, rule 8). This skill keeps the Bedrock part small: one session reads the originals and makes copies. All other work happens here, on the copies.

```bash
~/.claude/skills/characterize/bin/characterize <command>
```

| Command | Who | Does |
|---|---|---|
| `new SLUG` | you | Makes a job and a `BRIEF.md` to fill in |
| `start ID FILE...` | Joi | Copies the files in and starts the Bedrock session. Without files: continues it |
| `leakcheck ID` | the Bedrock session | Searches the copies for values from the originals |
| `release ID` | Joi | Runs the leak check, asks, and hands over the copies |
| `delete ID` | Joi | Deletes the originals' copies, the notes and the transcript |

The commands for Joi need a normal terminal: `~/.characterize`, where the originals are, is closed to a sandboxed session on purpose. A command with `!` runs in the same sandbox, so do not suggest it.

## Rules for you

- **Do not open the originals**, and do not ask Joi to paste from them. Do not list `~/Downloads` or another folder to find them: a file name can name the customer. Joi names the files to `start`.
- Read only `~/.local/run/characterize/<id>/out-<n>`. Each `release` makes a new one; the highest number is the latest. When your session has no sandbox, `~/.characterize` is readable. Stay out of it.
- Ask if the customer allows the use when Joi has not said so.
- No customer name in the slug or the brief.

## Steps

1. **`new <slug>`.** Fill in every TODO in the `BRIEF.md` it prints. The Bedrock session has no access to your conversation, so say what the software extracts, what is hard for it, and what the expected answers must hold. A good brief is what keeps the Bedrock session short. Do not repeat the general rules: `reference/HANDOFF.md` has them.
2. **Give Joi one command:** `~/.claude/skills/characterize/bin/characterize start <id> <files>`. For the newest three downloads in zsh the files are `~/Downloads/*(.om[1,3])`. It lists the files and asks before anything is sent.
3. **Tell Joi what comes next:** look at the copies in `~/.characterize/<id>/out`, images too, then run `release <id>`.
4. **After `release`, read `out-<n>/NOTES.md` first**, then work with the copies. When something is missing or unclear, write the question so that Joi can paste it into the Bedrock session (`start <id>` continues it), and ask for a new `release`.
5. **At the end, give Joi the `delete <id>` command.** The released copies stay until you delete them. Move what the project should keep, such as test fixtures, into the repo, after the project's own rules on fixtures.

## Limits

- The copies show how the files are built, not how the customer's data is spread. Do not draw conclusions about real prices from them.
- The leak check cannot read images or judge if a deal can be recognised. Joi's look is the real gate.
- The session's model list allows `eu.` profiles only. When a newer model has only a `global.` profile on Bedrock, do not switch to it.

## Tests

```bash
python3 -m unittest discover ~/p/claudethings/skills/characterize/tests
```
