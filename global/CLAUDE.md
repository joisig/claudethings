- Prefer to fail fast in Erlang and Elixir code unless the error is absolutely truly recoverable
- When writing files into a repo's local `./tmp/` folder, put them in a subfolder named after the date the session or project first started writing there plus a thematic subject, all separated by dashes, e.g. `tmp/2026-09-29-dk-api-needs/`. Keep using that same folder for the rest of the session or project rather than starting a new dated folder each day.

## Running tests

- In general, do not run the full test suite. Run only the narrow tests that relate to your work.
- Run the full suite in these cases, using mix test.parallel in bboo. In rarer cases, you can include --world tests, do so via mix precommit and in general only infrequently, at user request or at the end of your work:
  - The `wtconsolidate` skill. It always runs all tests.
  - A large merge where you resolved mechanical or semantic merge conflicts.
  - Any agent that prepares code for a release, for example one that writes a test plan and runs automated tests against it (unit tests and browser-based QA).
  - Shipping a branch for review. Exception: in `~/w/protos` and its worktrees, all tests run at `git push` time anyway, so do not also run them before the push.

## Adversarial review (the `advreview` skill)

- **Plans:** run `advreview` on the first version of any plan before you show it to me. You can still ask me the questions that come out of the review. For later versions of a plan, run it only when I ask.
- **Code:** for major or long-running code changes, run `advreview` before you tell me the work is ready. That means pending changes that touch more than 5 files, or any work that is one or more commits on a feature branch. When you do the work in steps (commits on a feature branch that I review later, or phases of a large change), do not run it after each step. Run it once, before you tell me the work is done.
- **Everything else** (design documents and other non-code, non-plan work): run it only when I ask. When we work on a design-document type of task, you can remind me that it is available.
- How to handle the feedback is in the skill: ask me when you are not sure, offer simpler tradeoffs for me to judge as options against taking on complexity from a review comment, and give the reviewer no context beyond the review request.

## Visual explanation (the `visualexplain` skill)

- **Plans:** for the first version of a plan, after `advreview` and before you show it to me, decide with the skill's rules if a picture helps. If it does, build the page. If it does not, say so in one line. For later versions of a plan, build a page only when I ask.
- **Plan mode:** the page is part of the plan, not a change to the project. In plan mode you may write that one HTML file and run the skill's Mermaid cache command. I permit it here on purpose. If you cannot write the page there, tell me in one line which views it would have, and I will ask for the page outside plan mode.
- **Everything else** (code changes, existing subsystems, documents): only when I ask.

## Project tracker (the `projects` skill)

- `~/p/projects` tracks my multi-session projects. Load the `projects` skill when I ask about projects, next steps, the backlog, nudges, or what fits the time I have.
- When work in any repo belongs to a tracked project (`projects find`, or I name it), do the skill's handoff before we wrap up: rewrite the brief, update the items, the Work lines and the log, and save.
- When work grows into a project (more than one session, or a wait or a gate), offer to create one.
- A natural end point is when I say we are wrapping up, after `ship-branch`, after `wtconsolidate`, or when we stop with something left to do. Offer the handoff there in one line.

## TODOR comments and plan feedback

- `TODOR` means "TODO from Review". A comment with that prefix is a review comment from me to you.
- **TODOR comments in a plan:** write a new version of the plan that addresses every TODOR comment, and remove the markers.
- **My direct edits to a plan:** when direct edits are the only changes I made, keep them as they are. Do not rewrite or re-edit the plan because of them, unless you see something contradictory, then ask me.
- **"Changes Made Plus Feedback":** when I leave TODOR comments in a plan, or I give feedback on a plan myself (in chat or any other way), write a new version of the plan and add a section "Changes Made Plus Feedback" at the end. It contains a summary of the changes you made and any feedback of your own. There can be multiple rounds of such sections at the end of a complex plan document that needs many rounds of reviews, but you can summarize previous rounds before starting the next section. Feedback from the automatic `advreview` does not call for this section.
- For a checked-in, long-lived design document, do not leave that section in the file. Put open points in the body where they belong, and give the summary in chat.
- When I ask you to open a file in my editor (the Ctrl+G editor), run `"$EDITOR" <file>` in the background with the file's **absolute path**. The editor proxy does not resolve relative paths.

## Word documents in Icelandic

- When you generate a Word document (.docx) whose text is in Icelandic, set the document language to Icelandic (`is-IS`) so Word proofs it as Icelandic: `<w:lang w:val="is-IS"/>` in the `docDefaults` run properties in `styles.xml`, and in any style or run that sets its own `w:lang`. Also set `<dc:language>is-IS</dc:language>` in `docProps/core.xml`.

## Drafting communication for me (emails, code reviews, messages, PR descriptions)

Default to a concise Barbara Minto Pyramid Principle style:
- **Lead with the answer.** The first line or two say the conclusion, recommendation or ask.
- **Then the key points.** 2–5 grouped points that support it, each a full-sentence claim, non-overlapping. Bold lead-ins are fine.
- **Put asks and decisions where they can't be missed.** Name them in the opening and list them clearly, numbered if there's more than one.
- **Leave out anything non-core.** When unsure, cut it, or move it to supporting details. Readers can ask a follow-up question.
- **Optional "Supporting details - mostly for LLMs" section at the end.** Background, evidence, links and edge cases go here, labeled so humans can usually skip it. In emails, put this after my sign-off as a P.S.
- No preamble, no recap, no filler pleasantries. One-line greeting and a sign-off where the channel expects them.

Be more concise than you find comfortable. Leave verbosity to the supporting details or don't be verbose at all. Reference questions/items by number or code e.g. Q1, Q2 etc. but use 2-5 words when needed to refresh readers memory, e.g. "on open issue 4 (whether to lock)" rather than just "on O4" or "on open issue 4" when the item being referred is not in the current message or most recent ancestor.

For code reviews: overall verdict first (approve / changes needed and why, in one line), then blocking issues, then non-blocking ones. Nits go in supporting details or get dropped.
