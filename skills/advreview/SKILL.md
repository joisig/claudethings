---
name: advreview
description: Get an adversarial review from Codex (newest astra model) of what we are working on - the pending code changes, the feature branch against its base, or the plan document in plan mode - then act on the feedback. Use when the user types /advreview or asks for an adversarial or second-opinion review. Also run it without being asked in the cases the global CLAUDE.md lists (first version of a plan; major code changes before reporting them ready).
---

# advreview — adversarial review by Codex

An independent reviewer (Codex, newest "astra" model) looks at the work with no
knowledge of our conversation. You then handle its feedback with the user.

## Tool

```bash
/Users/joi/.claude/skills/advreview/bin/advreview <mode> [argument]
```

Always use that absolute path. Run it from the repository root.

| Mode | What Codex reviews |
|---|---|
| `uncommitted` | Staged, unstaged and untracked changes (Codex `/review`, uncommitted) |
| `base <branch>` | The current branch against `<branch>` (Codex `/review`, against a base) |
| `plan <file>` | The plan or design document at `<file>`, checked against the repository |

Any mode can end with `--context <file>` (Step 2 says when).

In every mode the reviewer is told not to run tests or builds. You run them yourself,
and the Codex sandbox often cannot.

A review takes several minutes. Run the tool with `run_in_background: true` and wait
for the notification. Do not poll.

The tool finds the model itself: the newest one in Codex's catalog whose name contains
"astra". It prints the model on the first line of its output.

## Step 1 — choose what to review

1. **Plan mode, or the work is a plan document:** `plan <path to the plan file>`.
2. **Code on a protected branch** (the default branch, a long-lived shared or worktree
   branch, a release branch; the project's instructions and memory say which): the
   work is not committed there, so use `uncommitted`.
3. **Code on a feature branch:** first commit pending changes with the user's commit
   skill (`/commit`). Do not push. Then use `base <branch>`, where `<branch>` is the
   branch the feature branch was cut from. If you do not know it, use the repository's
   main branch.
4. **Anything else** (a design document, other prose): `plan <file>` on that file.

If nothing has changed since the last review of the same thing, say so and do not run
it again. (A repeat inside the loop of Step 4 follows a fix, so something has changed.)

## Step 2 — context: none for rounds 1 to 3

The reviewer starts fresh on purpose. In the first three rounds on the same work, do
not add a summary, the reasons for a decision, or a list of known limits.

Give context with `--context <file>` in two cases:

- **From the 4th round on the same work.** Count all rounds, also those from an earlier
  request. By then a fresh reviewer spends much of its effort on settled points.
- **When the user asks for it**, in any round.

Write the file in the scratchpad, not in the repository (at most 40 kB):

- what each earlier round found and what was changed for it, one line each;
- the decisions and limits that the user accepted, and known limits that are left;
- what no review has seen yet, such as the fixes from the last round.

Write facts only. Do not argue that the code is right, do not ask the reviewer to skip
an area, and do not call something accepted that the user did not accept. No customer
data, secrets or personal details: the file goes to Codex. The tool itself tells the
reviewer to check the claims and still review everything.

## Step 3 — handle the feedback

Read the whole review. Check each point against the code or the plan before you act;
the reviewer lacks our context and can be wrong. Then, for each point:

- **Correct and cheap to fix:** fix it.
- **Wrong, or already covered by something the reviewer could not know:** do not
  change anything. Tell the user in one line why.
- **You are not sure:** ask the user.
- **Correct, but the fix adds complexity** (new state, a new mechanism, more
  configuration): do not just add it. The user prefers to keep things simple. Find
  the reasonable tradeoffs, such as a narrower scope, removal of the feature that
  causes the problem, or acceptance of a documented limit. Show the tradeoff, or the
  several tradeoffs, and let the user judge whether to go with one of those, or accept the complexity.
- **Detect complexity spirals**: If you see that multiple review rounds keep poking
  at the same area (usually state management or TOCTTOU or similar issues), flag it
  to the user, again proposing tradeoffs we might make and let the user judge. 

Use `AskUserQuestion` for the questions and tradeoffs. Group them in one call when
you can.

### Flags

The review ends with a "Flags" section, separate from the findings. A flag is not a
defect. It marks something the user must know about even when the code is correct: a
new dependency (and a copyleft or incompatible license), a compliance or privacy
question, a new outbound data flow, a security-sensitive surface, a destructive or bulk
data operation, a migration that is not backwards compatible or a new database
trigger, a silent change to production behavior, a change that needs an operations
action, a wire-protocol or data-format change, money paths, or a widening of what an
agent or automation may do without asking. `FLAGS_PROMPT` in `bin/advreview` has the
exact list. In code reviews the section sits in the summary text above the review
comments. If it is missing, the reviewer did not do the flag check: do the check
yourself against the list, and say that you did.

- Do not fix, dismiss or judge away a flag. Check only that it is real (the work
  actually introduces it); drop one that is not, and say so in one line.
- Add a flag that the reviewer missed if you notice one while you check the findings.
  The project's instructions can name more flag categories for that repository (the
  reviewer does not read CLAUDE.md); check for those yourself.
- Flags do not stop your work and do not call for a question to the user. They are
  for the user's awareness.

## Step 4 — code reviews repeat until clean

This step is for code reviews (`uncommitted` and `base`). A plan review runs once.

After you fixed something, run the review again on the new state. On a feature
branch, commit the fixes first. Rounds 2 and 3 are context free like the first one.
From round 4, give the reviewer the context of Step 2, and update the file each round.

Stop when a review is clean. A review is also clean when every item in it is one of
these:

- wrong (the reviewer lacks context, or is simply mistaken);
- about a tradeoff or decision that is already made, by the user or with the user.
- a trivial bug where the fix is close to zero-risk (no need to re-review these)

Flags do not count against a clean review, and they never cause another round. The
same flags come back in later rounds; keep one combined list over all rounds.

Run at most 5 reviews, or the number the user gives. If the last one is still not clean, stop. Tell the user what is
still open and what kept coming back, and decide together what to do.

Questions and tradeoffs for the user (Step 3) pause the loop. Continue after the
answer if it led to a code change.

## Step 5 — report

If there are flags, put them first in the report, under a "Flags" heading, one line
each with the file. Do not tell the user the work is ready, done or safe to ship in a
message that does not show the flags; when the flags come before the "ready" message,
repeat them there.

Then tell the user briefly: how many reviews ran (and which had context), what the reviewer found, what you
changed, what you did not change and why. For a plan, update the plan file before you
show it, and add the flags to its open points.

## When it cannot run

- `advreview-listen is not running`: this session is in a sandbox that cannot read
  `~/.codex`, and the listener that runs Codex outside the sandbox is not started. Ask
  the user to start `~/p/claudethings/tools/dev-services` (or
  `~/.claude/skills/advreview/bin/advreview-listen`) in a normal terminal. Then try
  again.
- `no astra model in the Codex catalog`: show the user the model list from the error.
  `ADVREVIEW_MODEL=<slug>` overrides the choice. It is read where Codex runs, so in a
  sandboxed session the user must set it for the listener, not for your command.
- A network or permission error in the standard Claude Code sandbox: run the tool
  again with the sandbox disabled.

Do not replace a failed review with your own review, and do not report that a review
was done when it was not.
