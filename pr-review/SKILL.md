---
name: pr-review
description: Review GitHub pull requests by checking out the branch, analyzing changes, and providing feedback on code quality, conventions, and improvements. Use when reviewing PRs, given a GitHub PR URL, or when the user asks for a code review.
---

# GitHub PR Review

**Lead every review with a Mental Model.** Before any findings, the review must open with a plain-language account of *what the PR is trying to fix or implement* and *how the change flows* — a diagram or step flow. This is the single most important deliverable: a reviewer (or the author) should be able to read the first block and understand the change without reading the diff. Findings, suggestions, and nitpicks come **after** the mental model, never before.

Keep the mental model token-light by default: prose + an inline/ASCII flow (or a small mermaid block). Only build a rich visual HTML artifact when the user explicitly asks for one — it is token-heavy and not the default.

**Do not restate the PR description.** The mental model is your *own* account, reconstructed from reading the code — not a paraphrase of what the author wrote. If the reviewer wanted the author's words they'd read the PR. Treat the PR description as a claim to verify, then describe the change in your own terms: the actual flow through the code, the real decision points, the invariants at stake. Prefer a diagram/flow over prose precisely because it forces you to trace behavior rather than echo sentences. Where your model diverges from the description, that gap is itself a finding.

## Workflow

When given a PR URL or asked to review a PR:

### 1. Extract PR Information

Parse the PR URL and gather metadata:

```bash
gh pr view <PR_URL> --json number,headRefName,baseRefName,title,body,additions,deletions,changedFiles
```

### 2. Checkout the Branch

```bash
gh pr checkout <PR_NUMBER>
```

### 3. Get the Changes

List changed files and view the diff:

```bash
gh pr view <PR_NUMBER> --json files --jq '.files[].path'
gh pr diff <PR_NUMBER>
```

### 4. Build the Cast & Context

**Do this before reading any diff lines.** Goal: a compact mental model of who triggers this code, what it touches, and why it exists — so line-level findings land in the right context. Without this step you'll catch typos but miss the class of bug where the diff is internally correct but breaks an assumption a caller depends on (e.g., the TIF-70 case where soft-deleting RegulationInfo left the backend phone number working but UI gating depended on its presence).

Gather:

- **Why** — the motivating ticket, RFC, or incident. Pull the Jira ID from the PR title/body and read it (`jira-context` skill). Note linked PRs and prior related work.
- **Inbound callers** — who triggers the changed code path?
  - For new/changed RPCs: grep the RPC name across `frontEnd/galaxy` and other backend services in `~/Documents/pristine/backEnd/*`. Note which UIs, jobs, or services call it.
  - For changed internal funcs: grep the function name in the same repo.
  - For workflows/activities: who starts the workflow? Cron, RPC, event subscriber?
- **Outbound effects** — what does this code touch beyond its own process?
  - DB writes (VStore entities, schema changes), events emitted, external APIs (Twilio, Stripe, etc.), other services called.
  - Note anything mutated that callers might be observing.
- **User-visible surface** — what does an end user see change, if anything? UI strings, new buttons, hidden fields, error messages. If unclear, say so explicitly rather than guess.
- **Blast radius** — who is affected if this change is wrong? All tenants? Specific cohort? Internal only? Flag-gated?
- **Prior context from memory** — run `mem-search` for the feature area / RPC names / ticket prefix. Past incidents, design decisions, and known gaps (like mem 1496 on Twilio bundle deletion) directly inform what to look for.

This is **research**, not output — it feeds the Mental Model in the next step. Keep it in your working notes; only the distilled `**Why**` / callers / effects / blast-radius lines surface in the final review.

### 5. Synthesize the Mental Model & Flow (the lead deliverable)

Turn the research from step 4 into a short, self-contained explanation that opens the review. Aim for something a teammate could read in 30 seconds and understand the change. Three parts:

1. **What it fixes/implements** — 1–2 sentences: the problem and the approach taken.
2. **The one idea** — a single sentence capturing the core move (e.g. "move the cost from read-time to write-time").
3. **The flow** — a compact diagram of how the change moves through the system: trigger → steps → effect, plus any key decision/branch. Pick the *lightest* representation that's still clear:
   - **Inline/ASCII flow** (default, cheapest, renders in the terminal):
     ```
     Conversation mutation → guards → rate-limit → build rows
       → ★ resolve latest activity → enrich CRM → BulkReplace → ack
     ```
     For a branch, a short list beats a drawing:
     `tie-break: only msg → message · only evt → event · evt strictly newer → event · else (incl. tie) → message`
   - **Small mermaid block** — use only when the reviewer will paste into GitHub (renders there) and the flow has real branching worth drawing. Keep it under ~12 nodes.
   - **HTML artifact** — only on explicit request. Token-heavy; not the default.

Scale the flow to the PR: a one-file fix gets two lines; a multi-stage feature gets a stage flow plus one decision list. Ground every step in code you actually read — the flow is a claim about behavior, so verify it (build/tests/source) the same as any finding.

Write it from the code, not from the PR body. Name functions, files, and branches you actually opened; if the description says "resolves X" but the code path shows how, describe the *how*. Reusing the author's phrasing is a signal you didn't trace the change — replace it with what the code does. A description-vs-code mismatch you uncover here goes in the findings.

### 6. Analyze Each Changed File

Read files in this order for best understanding:

1. **PR description first** - understand the problem and solution intent
2. **Referenced PRs/issues** - if the PR mentions related PRs, fetch their descriptions for context
3. **Shared/common code** - if the PR uses helpers from `temporal_common`, `common`, or similar shared packages, read those first to understand the reused patterns
4. **Model/type changes** - structs, interfaces, new fields (e.g., `activities.go` for new container fields)
5. **Main logic** - workflow/service files where the core changes live (e.g., `workflow.go`)
6. **Tests** - verify coverage and understand expected behavior (e.g., `workflow_test.go`)

**Emit this order as output.** The reader wants a guided path through the diff, not an alphabetical file list. After you've read the files, surface a `## Files, in reading order` section (template below) that lists the *changed* files in the order someone should open them to understand the PR — data/types first, then the core logic that uses them, then wiring, then tests, then docs — each with a one-line reason it comes at that spot. This is the map the reader follows alongside the Mental Model.

For each file:
- Read the full context (not just the diff lines)
- Understand how changes integrate with existing code
- Check if the PR reuses established patterns from the codebase
- **Cross-check against the Cast & Context** — does this change uphold the contract each inbound caller depends on? Does it break an invariant a downstream observer assumes?

### 7. Provide Structured Feedback

## Review Checklist

- [ ] Code correctness and logic
- [ ] Error handling coverage
- [ ] Security concerns (injection, auth, data exposure)
- [ ] Performance implications
- [ ] Test coverage for new/changed code — **every function needs 3+ cases** (see below)
- [ ] **No dropped JSON errors** — every `json.Marshal` / `json.Unmarshal` error is handled or logged (see below)
- [ ] **No loose string literals** where a constant already exists (see below)
- [ ] **Doc comments are 2 lines or fewer** unless the behaviour genuinely needs more (see below)
- [ ] **Every function/method name starts with a verb** — no bare-noun names (see below)
- [ ] **`vendastaapis` proto change bumps `VERSION.md` and adds a `CHANGELOG.md` entry** (see below)
- [ ] Code conventions and style consistency
- [ ] Documentation updates if needed

## Test Coverage Rules (enforce these on every review)

**At least 3 test cases per function. This is a top-5 violation in this codebase — check it on every single PR, every time.**

For each function the PR adds or changes, count the cases that exercise it. There must be at least three:

1. the normal path,
2. at least one failure or error path,
3. at least one edge case — empty input, nil/missing value, boundary number, unexpected state.

How to apply it:

- **Two cases is a 🔴 finding, not a nitpick.** Name the exact third case that's missing and why it matters — e.g. "`RecreateSubscription` returns an error and the handler passes it up; this proves the `err` assignment in the expired branch actually surfaces failures instead of being swallowed."
- **Table-driven tests count.** Three rows is three cases, as long as each row is a genuinely different rule and its `name` says why.
- **Three is the floor, not the target.** A function with six branches needs six-plus cases.
- **A function too simple for three cases shouldn't be its own function.** If three cases feel forced, say so — it belongs folded into its caller.
- **Cover the branchy orchestrator, not just the pure helpers.** Leaf functions are the easy tests, so they're the ones that get written, and the function holding the real decisions (NotFound path, missing-data path, empty-ID validation, wrapped downstream errors) ends up with nothing. Find the most branchy function in the PR and check it has its own test file with mocked collaborators.
- **Every test name must say *why*.** Pattern: `<condition> <does/does not X> because <reason the rule holds>`. A scenario→outcome name (`approved bundle, brand pending → APPROVED`) is a finding — it says what happened but not why the rule holds.
- **No comments in test files.** The name is the explanation. Flag any comment in a test.

Say it in plain English in the comment: what's missing → what could break unnoticed without it → the exact test to add.

## JSON Errors Must Never Be Dropped (enforce these on every review)

**Never let a `json.Marshal` or `json.Unmarshal` error go unchecked.** `_ = json.Unmarshal(...)` throws away the only signal that the data was not what the code expected.

Flag every one of these:

- `_ = json.Unmarshal(data, &x)` / `_ = json.Marshal(x)` — the error is assigned to `_` and lost.
- `json.Unmarshal(data, &x)` called as a bare statement with no error variable at all.
- An error captured but never checked, logged, or returned.

Why it matters, in plain English: if the sender changes the shape of the body, or sends a cut-off payload, the code quietly carries on with an empty struct. It then falls back to defaults — a header value plus `"unknown"` — and **nothing in the logs tells you whether the field was genuinely empty or the parse blew up.** Someone debugging a real outage sees a perfectly normal-looking log line and has no way to tell the two apart.

What to ask for:

- **Best:** return or wrap the error (`fmt.Errorf("unmarshal lifecycle payload: %w", err)`) so the caller decides.
- **When the fallback behavior is deliberate and should stay:** keep the fallback, but add a `logging.Warningf(ctx, ...)` inside `if err != nil` with the raw payload length or a snippet. That makes a parse failure distinguishable from an empty field without changing what the function returns.
- Never accept "the payload is always well-formed" as the reason — the whole point is the case where it isn't.

Example comment shape:

> `handler.go:88` — the `_ =` here throws away the parse error. If Google changes the body shape or sends a truncated payload, this silently falls back to the header name and `"unknown"` reason, and there's nothing in the logs to tell a genuinely empty field apart from a failed parse. Keep the fallback, but add a `logging.Warningf` when `err != nil` so the two cases are distinguishable.

## Never Use a Loose String Where a Constant Exists (enforce these on every review)

**If a constant already exists for a value, use it — no bare string literals.**

Before signing off on any new file, search the repo for the literal strings it uses. If the same value is already defined as a constant (especially in a `common`, `constants`, or shared package the file already imports), every literal is a finding.

How to apply it:

- **Repeated literals are worse.** Seven call sites using `"GoogleChat"` when `common.GoogleChatIntegrationType` exists — and is already imported — is one finding covering all seven, with a plain instruction to swap them.
- **Check the sibling test file.** New test files are the usual offender: the existing `service_test.go` uses the constant for the identical call shape, and the new file hardcodes the string. Point at the existing file and line so the author sees the precedent.
- **Say what breaks:** if the constant's value ever changes, the constant's users move with it and the hardcoded ones silently drift — the code compiles, the tests pass, and the behavior is wrong.
- This applies to test code exactly as much as production code. "It's only a test" is not a reason.

Example comment shape:

> `service_notify_test.go:31` — seven call sites here use the literal `"GoogleChat"`, while `service_test.go:465` in this same PR uses `common.GoogleChatIntegrationType` for the identical `GetByExternalID` call. The constant is already imported through `common`. Swapping it keeps the new file consistent with the existing one, and means these tests follow along if the constant's value ever changes.

## Doc Comments Stay Short (enforce these on every review)

**A function's doc comment should be 2 lines or fewer.** Longer is allowed only when the behaviour genuinely can't be pinned down in two — a non-obvious contract, a surprising edge case, a format the caller must match.

How to apply it:

- **A doc comment that runs to a paragraph is usually a signal about the function, not the comment.** If it takes five lines to describe, the function is doing several things. Point at the phases and suggest extracting named helpers — each one then documents itself in two lines.
- **Flag comments that restate the signature.** `// GetUser gets a user by ID` above `func GetUser(id string) (*User, error)` earns nothing. Either say what the reader can't see (what happens on a missing ID, which store it hits) or drop the comment.
- **Flag param/return lists** written one per line, unless the language's tooling actually requires them. The names carry that already.
- This covers doc comments on functions. Package docs and a genuine design note above a tricky block are fine at any length — don't flag those.
- Keep it a 🟢/🟡 finding unless the long comment is hiding a function that clearly needs splitting; then it belongs with the function-size finding.

Example comment shape:

> `lifecycle.go:41` — this doc comment is eight lines because the function is doing four separate things. Pull the payload parsing and the header fallback into their own named helpers; each ends up describable in one line, and this one goes back to two.

## Function Names Start With a Verb (enforce these on every review)

**Every function and method name begins with a verb that says what it does.** A bare noun —
`noticeMessage`, `suspensionNotice` — reads like the value being returned, so at the call site
nobody can tell whether the line does work or just hands something back.

How to apply it:

- **Flag any noun-named function** and suggest the verb form in the comment: `noticeMessage` ->
  `renderNoticeMessage`, `suspensionNotice` -> `buildSuspensionNotice`.
- **A verb alone isn't enough — the verb has to describe the work.** `tellWhoeverCanFixIt` starts
  with a verb and still says nothing; suggest `handleSuspension` or `reportSuspension`.
- Booleans should read as a question: `is...`, `has...`, `can...`, `should...`.
- Don't flag language-idiomatic accessors (Go's `Name()`, `Err()`). The rule targets functions
  that *do* something.
- **Check newly extracted helpers hardest.** A helper pulled out of a long function usually
  inherits a noun from the block it came from — that's the most common place this slips in.
- Usually 🟡; 🟢 if the name is merely dull rather than misleading.

Example comment shape:

> `suspension.go:22` — this builds and returns a notice, but the name reads like the notice
> itself. `renderNoticeMessage` (or `buildSuspensionNotice`) tells the reader at the call site
> that work happens here.

## Proto Changes Carry a Version Bump and a Changelog Entry (enforce these on every review)

**Any `.proto` edit in `vendastaapis` must come with two edits in the same package folder** —
`<package>/vN/VERSION.md` and `<package>/vN/CHANGELOG.md` (e.g. `conversation/v1/`, `sms/v1/`).

How to apply it:

- **First thing on a `vendastaapis` PR: check the file list.** A diff with `.proto` files and no
  `VERSION.md` is a 🔴 — consuming services pin the version through `generated-protos-go`, so
  without the bump nothing downstream can ask for the change by version.
- **`VERSION.md` is a bare semver line.** Minor bump for a new field/message/enum value/RPC or a
  removal; patch only for a comment or doc touch-up. Flag a patch bump on a real schema change.
- **`CHANGELOG.md` entry must sit under a new top `## <version>` heading matching `VERSION.md`.**
  A mismatch between the two files is a 🔴.
- **Judge the entry on what + why, and on brevity.** It should name the field/message/file exactly
  and say why a caller needs it, with the ticket key at the end — a sentence or two. Flag entries
  that only restate the diff ("added a field") with no reason, and flag paragraph-long entries.
- Newest entry goes on top, not appended at the bottom.

Example comment shape:

> `conversation/v1/api.proto` — this adds `is_spam` but `conversation/v1/VERSION.md` is still on
> `0.238.0` and there's no changelog entry. Bump to `0.239.0` and add a bullet saying what the
> field does and why the inbox needs it, or nothing downstream can pin this change.

## Feedback Categories

### 🔴 Critical (Must Fix)
Bugs, security vulnerabilities, breaking changes, data loss risks.

### 🟡 Suggestions
Better patterns, cleaner code, edge case handling, maintainability improvements.

### 🟢 Nitpicks
Minor style preferences, naming alternatives, optional refactors.

### ❓ Questions
Clarifications about intent, design decisions, or trade-offs.

## Output Template

```markdown
# PR Review: [PR Title]

**PR:** [URL]
**Branch:** `[branch name]` → `[base branch]`
**Changes:** +[additions] -[deletions] in [N] files

## Mental Model
**Fixes / implements:** [1–2 sentences — the problem and the approach.]
**The one idea:** [single sentence — the core move.]

**Flow:**
```
[trigger] → [step] → [step] → [★ the new/changed step] → [effect]
```
[If there's a branch, one line: `decision: cond A → X · cond B → Y · else → Z`]

## Cast & Context
**Why:** [TICKET-123 — one-line motivation. Link to ticket / RFC / incident.]
**Inbound callers:**
  - [caller 1 — e.g., galaxy SMS config card → DeleteRegulationInfo RPC]
  - [caller 2, or "none yet (new endpoint)"]
**Outbound effects:**
  - [DB writes, events, external APIs touched]
  - [known gaps — e.g., "Twilio bundle NOT deleted (see mem 1496)"]
**User-visible surface:**
  - [what an end user sees change, or "internal-only"]
**Blast radius:** [who is affected if this is wrong — all tenants / cohort / flag-gated / internal]
**Prior context:** [relevant memory IDs, prior PRs, related incidents]

## Files, in reading order
Open them top-to-bottom — each builds on the last.
| # | File | Why read it here |
|---|------|------------------|
| 1 | `model.go` | the new fields/types everything else refers to |
| 2 | `core_logic.go` | where the change actually happens |
| 3 | `main.go` | how it's wired in / constructed |
| 4 | `*_test.go` | the behavior the author intends, incl. edge cases |
| 5 | `WORKFLOW.md` / docs | narrative + design rationale (reference) |

## Review Findings

### 🔴 Critical
- **`file.go:42`**: [issue description and why it matters]

### 🟡 Suggestions
- **`file.go:78`**: [suggestion and benefit]

### 🟢 Nitpicks
- **`file.go:15`**: [minor observation]

### ❓ Questions
- [question about design or intent]

## Testing Notes
[Suggestions for what to test or verify]

## Verdict
- [ ] ✅ Approve - Ready to merge
- [ ] 🔄 Request Changes - Issues need addressing
- [ ] 💬 Comment - Questions/discussion needed
```

## Tips

- **Build Cast & Context before reading diffs.** A diff that's internally correct can still break a caller's assumption — you can only spot that if you mapped the callers first.
- **Cross-repo caller search:** for a new/changed RPC `Foo`, grep across `~/Documents/pristine/backEnd/*` and `~/Documents/pristine/frontEnd/galaxy` for both `Foo` and the generated client (e.g., `FooRequest`, `.Foo(`). Frontend usages often reveal UI gating logic the backend author didn't consider.
- **Use `mem-search`** for the ticket prefix, RPC name, or feature area before reviewing. Past decisions, known gaps, and prior incidents in the same surface area frequently change what counts as "correct."
- **Use `jira-context`** to pull the motivating ticket — comments often contain reviewer concerns from related PRs that apply here too.
- Always read the full file context, not just the diff lines
- Check if tests were added/updated for the changes
- Look for patterns established elsewhere in the codebase
- Consider edge cases and error scenarios
- Verify the PR description matches what the code actually does
- If the PR references another PR (e.g., "same pattern as PR #1234"), fetch that PR's description to understand the shared approach
- **Grep the literals in any new file** against `common`/`constants` packages — hardcoded strings that duplicate an existing constant are one of the easiest findings to miss and the easiest to fix.
- **Search the diff for `_ = json.`** every time. It's a one-second check that catches a whole class of silent failures.
- **Scan the new function signatures in the diff before reading bodies.** Any name that doesn't open with a verb is a finding you can raise in seconds — and extracted helpers are where it hides.
- **On any `vendastaapis` PR, diff the file list before the code:** `.proto` changed but `VERSION.md` untouched is a finding you can raise before reading a single line.
- For Temporal workflows, check if proper versioning is used for safe rollout
