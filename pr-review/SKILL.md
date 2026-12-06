---
name: my-pr-review
description: Review GitHub pull requests by checking out the branch, analyzing changes, and providing feedback on code quality, conventions, and improvements. Use when reviewing PRs, given a GitHub PR URL, or when the user asks for a code review.
---

# GitHub PR Review

> **Git: no commits, no pushes.** This skill never runs `git commit`, `git push`, `gh pr create`,
> `gh pr merge`, or anything that rewrites history (`--amend`, rebase, force-push). Leave the changes
> in the working tree and give the user the exact commands to run. Only do one of these if the user
> asks for that exact action in their current message — approval from earlier doesn't carry over.

**Lead every review with a Mental Model.** Before any findings, the review must open with a plain-language account of *what the PR is for* and *what changed*. This is the single most important deliverable: a reviewer (or the author) should be able to read the first block and understand the change without reading the diff. Findings, suggestions, and nitpicks come **after** the mental model, never before.

**Write it as bullet points, never as an arrow diagram.** No `A → B → C` chains, no ASCII boxes, no mermaid, no HTML artifact — long left-to-right lines are hard to read and burn tokens for nothing. Three short bullet lists instead: the **goal**, **how it worked before**, and **how it works now** — each step its own bullet, in the order it happens, reading straight down the page. A numbered step may run a full sentence; a long line down the page is fine, a long line across the page is not.

**Do not restate the PR description.** The mental model is your *own* account, reconstructed from reading the code — not a paraphrase of what the author wrote. If the reviewer wanted the author's words they'd read the PR. Treat the PR description as a claim to verify, then describe the change in your own terms: the real steps, the real decision points, what the code actually does. Where your model diverges from the description, that gap is itself a finding.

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
- **The repo's own rules** — read the repo's `CLAUDE.md` / `AGENTS.md` and list every rule that this diff sets off: required docs (`SIDE-EFFECTS.md`, `DOMAINS.md`, `WORKFLOW.md`), PR-description checkboxes (e.g. the boot check for a new VStore Kind), where new code is allowed to live. Then find the **sibling package that did the same kind of thing most recently** (e.g. `aipreference` for a new Kind) and list what it shipped in its first PR — tests, docs, tags. Anything the sibling had and this PR lacks is a finding. On PR #2814 a reviewer had to point out the missing `model_test.go` and `SIDE-EFFECTS.md` because this step was skipped.
- **The repeat cases** — for event-driven code, what happens the first time, when the same event is redelivered, on a second event of the same kind, when two arrive at once, and after the state is reset. Reviewers on PR #3036 asked "could these skip reasons apply to the second handoff?" and "does a second message create a new workflow?" — the local review hadn't asked either.
- **Other writers and readers of the same data** — grep for everything else that writes or reads what the diff writes (a CRM contact, conversation metadata, the AI mode). On PR #3036 the handoff's CRM sync could change lead capture's "New Lead" into "Conversation Update"; a human reviewer spotted it.
- **How the other service behaves** — for each outside call, read that service's code: what it does with a duplicate, what it returns, every error type it can give (including the SDK's own checks before any network call), and what it needs registered. On PR #3036 marketplace silently dropped a repeat activity with a 200, and the SDK's `Validate()` returned `FailedPrecondition`; both were found by reviewers, not by the local review.
- **Steps outside the repo** — registrations, flags, and other services' prod releases the feature depends on. List them and check the PR body says who does each.
- **The repo's own skills** — `ls .claude/skills/` in the repo (backend or frontend) and read the `SKILL.md` of every skill whose name touches what the diff uses (`i18n` for translation keys, `angular-component-conventions` for components, `proto-sdk` for SDK calls). Each rule they state is checked like a `CLAUDE.md` rule. On galaxy PR #35451 the local review passed a new `translateService.instant()` that galaxy's `i18n` skill bans; a human reviewer caught it.

This is **research**, not output — it feeds the Mental Model in the next step. Keep it in your working notes; only the distilled `**Why**` / callers / effects / blast-radius lines surface in the final review.

### 5. Synthesize the Mental Model (the lead deliverable)

Turn the research from step 4 into a short, self-contained explanation that opens the review. Aim for something a teammate could read in 30 seconds and understand the change. Write it as **bullet points going down the page** — three lists:

1. **Goal** — 1–2 bullets: what problem this PR is solving and what it wants to end up with. Not how, just what and why.
2. **Before this PR** — the old behaviour, one bullet per step, in the order it happened. Include the step where it went wrong or fell short.
3. **After this PR** — the new behaviour, one bullet per step, in the same order, so the two lists line up and the reader can see what moved. Mark the changed steps (`**new**` / `**changed**`) so the difference is findable without diffing the two lists by eye.

Example of the shape:

```markdown
**Goal**
- Stop the inbox showing conversations the classifier already marked as spam.

**Before this PR**
1. Galaxy calls `ListConversations` with no spam filter.
2. The service returns every conversation for the account.
3. Spam lands in the same list as real messages, so the user hides each one by hand.

**After this PR**
1. Galaxy sends `is_spam: false` on the default inbox request. **(new)**
2. `buildListFilters` turns that into an Elasticsearch `must_not` clause. **(new)**
3. The service returns only non-spam conversations. **(changed)**
4. The Spam folder sends `is_spam: true` to get the other side of the split. **(new)**
```

**Rules for these bullets:**
- **No arrow chains, no diagrams.** `trigger → step → step → effect` is banned, and so are ASCII boxes, mermaid blocks, and HTML artifacts. One step per line, down the page.
- **Branches become their own sub-bullets**, not a one-line list of `cond → result` pairs:
  ```markdown
  - Picks which timestamp wins:
    - only a message → use the message
    - only an event → use the event
    - event strictly newer → use the event
    - tie → use the message
  ```
- **Scale it to the PR.** A one-file fix gets a goal plus two or three bullets each side. A multi-stage feature gets longer lists — still bullets, still one step per line.
- **Name real things.** Each bullet should name the function, file, field, or RPC it's about, so the reader can go straight there.
- **Every bullet is a claim about behaviour** — ground it in code you actually read, and verify it (build/tests/source) the same as any finding.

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
- [ ] **No hand-rolled helper where the repo already has one** — validation, parsing, retry, clients (see below)
- [ ] **Boundary values are tested, not just the values outside them** (see below)
- [ ] **Comments name real, grepable symbols** — no informal shorthand for a function that has a real name (see below)
- [ ] **Doc comments are 2 lines or fewer** unless the behaviour genuinely needs more (see below)
- [ ] **Comments say *why*, not *what*** — nothing that restates the name/signature; house jargon spelled out (see below)
- [ ] **Every log line says whether it matters** — no warn that just narrates a guard clause (see below)
- [ ] **Same-shape tests collapsed into one table** — no copy-pasted twin tests (see below)
- [ ] **Every function/method name starts with a verb** — no bare-noun names (see below)
- [ ] **`vendastaapis` proto change bumps `VERSION.md` and adds a `CHANGELOG.md` entry** (see below)
- [ ] **New or changed VStore Kind: PK, indexes, PII tags, `desc` text and schema description all hold up** (see below)
- [ ] **Nothing ships that nothing uses yet** — no enum value, constant or helper with zero callers; no comment promising a rule no code enforces (see below)
- [ ] **Repo docs moved with the code** — `SIDE-EFFECTS.md`, `DOMAINS.md`, `WORKFLOW.md` added or updated when the diff triggers them (see below)
- [ ] **Bot review claims checked before repeating them** (see below)
- [ ] **Each concern lives in its own file** — production code split the same way its tests were (see below)
- [ ] **Names don't repeat the package name** — `repo.ErrHumanExists`, not `classificationrepository.ErrHumanClassificationExists` (see below)
- [ ] **Interfaces between packages offer domain actions** — not the storage layer's `Upsert` + `MutateFunc` + sentinel errors (see below)
- [ ] **Comments don't name code they can't see change** — no private methods in other packages, no "the one function that writes this" (see below)
- [ ] **Moved code kept its why comments; guarantee comments have a test; comments state the limit, not outside readers like monitors** (see below)
- [ ] **No list or rule copied between packages** — especially one read by position (see below)
- [ ] **Doc bullets hold one fact each** — `SIDE-EFFECTS.md` / `WORKFLOW.md` bullets packing several rules get sub-bullets (see below)
- [ ] **Every claim in `WORKFLOW.md` / `SIDE-EFFECTS.md` is true in the code** — find the line or option behind each behaviour sentence (see below)
- [ ] **Steps are ordered by what must never be left half-done** — safety step first, best-effort outside calls after (see below)
- [ ] **Repeat cases are walked and written down** — redelivery, a second event, two at once, after a reset (see below)
- [ ] **The other service's behaviour was read, not assumed** — duplicates, every error type (incl. SDK checks), registrations; no "success" on a call that can be silently dropped (see below)
- [ ] **Temporal retries and time limits are decided per step** — errors sorted into "needs a person" / "safe to ignore" / "already done"; best-effort activities have a `ScheduleToCloseTimeout` (see below)
- [ ] **Data shown to people comes from the filled-in source** — hydrated participants, not raw `ParticipantV2` rows (see below)
- [ ] **Other writers and readers of the same data are accounted for** (see below)
- [ ] **Every new metric says who watches it** — a monitor or dashboard in the same PR (see below)
- [ ] **No ticket keys in code comments, log text or docs** (see below)
- [ ] **Names match the sibling feature and the product's name for the thing** (see below)
- [ ] **The proof shows every output a user receives** — bell, push, email; rendered next to the sibling's (see below)
- [ ] **Steps outside the repo are listed, and prod's state checked before testing** (see below)
- [ ] **Each new test can fail** — the reviewer or author broke the code and saw it go red (see below)
- [ ] Code conventions and style consistency
- [ ] Documentation updates if needed

## Test Coverage Rules (enforce these on every review)

**At least 3 test cases per function. This is a top-5 violation in this codebase — check it on every single PR, every time.**

For each function the PR adds or changes, count the cases that exercise it. There must be at least three:

1. **green** — the normal path, the thing working as intended,
2. **red** — at least one failure or error path: the downstream call errors, validation refuses it, the guard stops it,
3. **edge** — at least one boundary or odd-shaped input: empty input, nil/missing value, a value sitting exactly on a limit, unexpected state.

Green/red/edge is the shape to check for on every function, and it's the shape to name in the comment when one is missing: "this has green and edge but no red — nothing proves the error from `RecreateSubscription` actually surfaces."

How to apply it:

- **Two cases is a 🔴 finding, not a nitpick.** Name the exact third case that's missing and why it matters — e.g. "`RecreateSubscription` returns an error and the handler passes it up; this proves the `err` assignment in the expired branch actually surfaces failures instead of being swallowed."
- **Table-driven tests count.** Three rows is three cases, as long as each row is a genuinely different rule and its `name` says why.
- **A two-row table is two cases, not three.** A table is not a pass by itself. Count the rows the same way you'd count separate tests: two happy-path rows (the US path and the Canada path) is the same gap as two copy-pasted tests, and the missing row is still the error or edge case. Name the row to add.
- **Test the boundary itself, not just the values outside it.** When a function has a numeric range, a length limit, a cap, or a cut-off date, the tests almost always cover the values *outside* it (`42`, `1000`) and skip the values *on* it (`200`, `999`). That's the gap that matters: if someone later changes `<` to `<=`, every existing test still passes and the bug ships. For every bound you see in the diff, check there's a case sitting exactly on it — the lowest accepted value, the highest accepted value, the exact cap, the zero-length input.
- **Match the test structure the PR itself just established.** If one new test file in the PR uses a `testCase` struct with a `setupMocks` field and another new file in the same PR writes the same scenarios as separate copy-pasted functions, that's a finding even when both files are correct. Point at the sibling file and line — a PR that sets a pattern and then breaks it in the next file is the inconsistency the next reader trips on.
- **Copy-pasted twin tests are a finding.** Two tests with the same setup and the same assertion shape, differing only in one value (`isSpam: true` / `isSpam: false`, flag on / flag off, one label vs another), should be one table — `it.each([...])` in Jest/Jasmine, a `[]struct` table in Go. Name the exact tests to merge, and remind the author each row's description still has to carry the *why*. Twins are also a coverage smell: a true/false mirror pair is one rule tested twice, so check the real third case is actually there.
- **Say why the table is better, don't just ask for it.** "Could be an `it.each`" reads as taste and gets ignored. Give the author the reason: the next case becomes one row instead of another whole block (which is why the third case never got written here), the setup lives in one place so a change can't leave a stale twin passing against behaviour that no longer exists, and stacked rows make the difference between cases readable at a glance.
- **Don't ask for a table when the cases genuinely differ.** If the setup or the assertion is different, two separate tests are right, and a table with `if`s in the body is worse than what it replaced. Only raise this when you can point at the single value that changes between them.
- **Three is the floor, not the target.** A function with six branches needs six-plus cases.
- **A function too simple for three cases shouldn't be its own function.** If three cases feel forced, say so — it belongs folded into its caller.
- **Cover the branchy orchestrator, not just the pure helpers.** Leaf functions are the easy tests, so they're the ones that get written, and the function holding the real decisions (NotFound path, missing-data path, empty-ID validation, wrapped downstream errors) ends up with nothing. Find the most branchy function in the PR and check it has its own test file with mocked collaborators.
- **Every test name must say *why*.** Pattern: `<condition> <does/does not X> because <reason the rule holds>`. A scenario→outcome name (`approved bundle, brand pending → APPROVED`) is a finding — it says what happened but not why the rule holds.
- **No comments in test files.** The name is the explanation. Flag any comment in a test.

Say it in plain English in the comment: what's missing → what could break unnoticed without it → the exact test to add.

Example comment shape for twins:

> `inbox-messages-top-bar.component.spec.ts:286` — these two tests are the same test twice: same
> setup, same assertion, only `isSpam` flips. Worth making them one `it.each` — not for tidiness,
> but because right now adding the next case means copying the whole block again, which is
> probably why the third one isn't here. As a table it's one row, the setup lives in one place so
> a change can't leave one twin quietly passing against behaviour that's gone, and you can read
> down the rows and see what actually differs. The row that's missing: `markSpamStatus` when
> `$canMarkSpam()` is false — nothing should be emitted.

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

## Reuse the Repo's Existing Helper Instead of Hand-Rolling One (enforce these on every review)

**Same idea as the constant rule, one level up: if the repo already has a helper for the job, a hand-written version of it is a finding.** Bounds checks, string parsing, retry logic, error conversion, client construction — these all tend to already exist in a shared package.

How to apply it:

- **Grep before you accept a hand-rolled check.** A new `if areaCode < 200 || areaCode > 999` is the shape to look for. Search the repo for the shared validator (`gosdks/validation` here) and see whether other call sites in the same service already go through it. If they do, name two or three of them in the comment (`attributeEvent`, `limit`, `platformintegration`) so the author sees the precedent instead of taking your word for it.
- **Only flag the part that has an equivalent.** Most hand-rolled validators are a mix: a plain range check the shared validator covers, plus domain rules (reserved N11 codes, non-geographic prefixes) it doesn't. Ask for the range portion to go through the validator chain and say plainly that the domain rules stay custom. A finding that asks for the whole function to be rewritten gets ignored.
- **Say what breaks:** the shared helper is where the error message shape, the wrapping, and the fixes live. A local copy doesn't get the fixes, so the same bad input produces a different error depending on which door it came through — and whoever reads the logs can't tell those apart.
- Keep it 🟡 unless the hand-rolled version is actually wrong, in which case it's 🔴 on its own merits.
- **The same list or rule copied between packages is the same finding, and worse when it's read by position.** Grep each new list, switch or "index 0 means X" rule for a twin elsewhere in the repo. If the meaning depends on order, two copies can be reordered separately and quietly disagree while everything still builds. Ask for one list plus one resolver next to the constants, each caller mapping the result to its own type, and a test that pins the order. On PR #3057 the save-check flag list and its "index 0 is real, index 1 is shadow" switch were copied in `savecheck.go` and `scan/workflow.go`; Brad caught it, the local review didn't. 🟡.

Example comment shape:

> `areacodeavailability.go:101` — this range check is hand-rolled, but this repo runs the same kind of check through `gosdks/validation` (see `attributeEvent`, `limit`, `platformintegration`). Worth routing just the 200–999 bounds through the validator chain — the N11 and non-geographic checks have no equivalent there, so those stay as they are. Why it's worth doing: the validator is where the error shape and its fixes live, so a local copy quietly drifts from every other bad-input error in the service.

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

## Comments Say Why, Not What (enforce these on every review)

**A comment that repeats the name or the signature under it earns nothing.** Either it goes, or
it gets replaced with the reason the code is like this — why the call is manual instead of
automatic, which screen the caller has to be on, what happens when it fails.

How to apply it:

- **Read each new comment against the line below it.** If the code alone would have told you the
  same thing, that's the finding. Don't just say "remove it" — suggest the *why* the line could
  carry instead, based on what you learned building the mental model.
- **A comment must name the real symbol, not a shorthand for it.** A comment saying "mirrors what `buyNumber` searches for" when the function is actually called `buyNumberActivityFn` sends the reader to a grep that finds nothing — and when someone renames the function, nothing points the rename at this comment, so it rots quietly. Ask for the exact, grepable name every time. 🟢 — it costs the author five seconds and saves the next reader ten minutes.
- **But first ask whether the comment needs to name another function at all.** A comment that names a **private method in another package** (`spam.Service.saveClassifications` in a comment in `spamanalyzer`), or **the one function that writes a field today** (`SetAutomatedClassification` in a validator), ties the comment to code it can't see. When that code is renamed or a second writer shows up, the comment is wrong and nothing flags it. Ask the author to describe the thing's **own contract** instead: "`LabelNone` means a sender was shown to the model but got no label back. The model never returns it — `UnmarshalJSON` rejects it — so it can only be written afterwards, when results are saved." For a set of writers, say "the repository's change functions" (plural) rather than naming one. Naming a symbol in the **same package**, or a public API the comment is about, is still fine. 🟢 (Brad on PR #2819: `analyzer.go:25`, `validators.go:9`.)
- **Flag unexplained house terms even in a good comment.** "the filtered inbox", "a non-group
  conversation", "the drift check" — these read fine to the four people in the feature and
  nowhere else. Ask for a few words in brackets on first use, or a ticket/doc link.
- Praise the comments that do carry a real why. A reason worth writing down should not get
  buried under the nitpick about its wording.
- **Check comments on new types, interfaces and struct fields, not just functions.** On PR #3036
  the local review passed `// HandoffNotifier tells the business…`, `// startCRMSync saves the
  visitor to the CRM` and `// findVisitor returns the first visitor`; Hannah flagged all three.
  Grep the diff for every added `// ` line, not only the ones above `func`.
- **Read the deleted comments, not only the added ones.** When code moves, check its why
  comments moved with it. On PR #3057 "A sender with no message in this window keeps its old row"
  was dropped in the move to `classification.go`; Brad asked for it back. 🟡 when the lost line
  explained something surprising.
- **A comment that says what the code guarantees needs a test behind it.** Ask: if I deleted the
  call this comment describes, would any test fail? If not, ask for the claim to go (or a test to
  pin it), and for the line to say why the code is there instead. On PR #3057 comments at each
  `applyLogTags` call said where the tags landed, and no test covered any call site. 🟢/🟡.
- **Flag comments that point at readers outside the code.** "Monitors match on them", "Datadog
  queries use this" can't be grepped, and go stale when those readers change. Ask for the limit
  itself: "renaming a value splits its existing time series" (Brad, PR #3057). 🟢.
- 🟢 usually; 🟡 when the comment actively misleads or the jargon hides a gating rule someone
  will get wrong later.

Example comment shapes:

> `conversation-stateless.service.ts:209` — this comment says the same thing as the method name
> and its arguments right underneath, so a reader gets nothing new from it. Either drop it, or
> use the line to say why marking spam is a manual thing a person does here rather than
> something detection does for us.

> `inbox-messages-top-bar.component.ts:133` — good comment to have, the gating really isn't
> obvious. One thing: "filtered inbox" and "non-group" are our words, not everyone's. A few
> words in brackets would fix it — "the filtered inbox (Business App, the only one with a Spam
> folder to undo from)".

## Log Lines Must Carry Their Significance (enforce these on every review)

**Every new log has to say what it means for the system, not narrate the line above it.** A
`console.warn('no conversation selected')` sitting in a guard clause tells you what happened and
nothing about whether anyone should care.

How to apply it:

- **For each added log, ask which of three things it is:** a bug someone must chase, a normal
  thing that happens while a page tears down or a route changes, or a genuinely unexpected
  state. If the message doesn't say, that's the finding.
- **Check the level matches.** A thing that happens in ordinary use logged at `warn`/`error`
  trains everyone to ignore warnings, and then the real one goes unnoticed.
- **A no-op guard often needs no log at all.** Suggest deleting it rather than reworded noise.
- **Check it carries something to chase** — conversation ID, account, payload length. A message
  with no identifier is a dead end for whoever finds it in production.
- Same family as the dropped-JSON-error rule: logs exist so a person can tell a real failure
  apart from a normal one.

Example comment shape:

> `inbox-chat.component.ts:767` — this warn repeats the guard right above it but doesn't say
> whether hitting it is a problem. Is it a bug worth chasing, or does it just happen when
> someone navigates away while the page is tearing down? If it's the second, drop the log —
> warnings that fire in normal use teach people to ignore warnings. If it's the first, say so in
> the message and include the conversation ID so it can actually be chased.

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
- **Check the name matches the sibling feature and the product.** Compare new type, method,
  metric and activity names with the closest sibling (e.g. `ConversationStarted` in `inboxleads`)
  and with what the product shows users. On PR #3036 `VisitorAskedForPerson` names sat next to the
  "Inbox Conversation Handoff" activity type and the `ConversationStarted` family; Hannah asked
  for consistent names.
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

## New or Changed VStore Kind (enforce these on every review)

**A Kind's schema is hard to change once rows exist — a wrong key or a missing tag becomes a data migration later.** So every point below is cheap now and expensive after the writers land. These are the comments PR #2814 got from reviewers that the skill missed.

How to apply it:

- **Check every promise against the schema.** Read the schema description and every `desc:` tag and ask, for each claim, "which key or index makes that true?"
  - "Used for tenant cleanup" / "per-namespace lookup" → there must be a way to query by that field: a primary-key part (a prefix scan works with no index) or a secondary index. A plain field with `nil` secondary indexes can be written but never searched. That's a 🟡: either add the key/index or drop the claim.
  - "Audit" / "history" → the primary key must let rows pile up (e.g. a timestamp as the last key part). A key like `(conversation_id, participant_id)` overwrites the old verdict on every re-scan, so there's no history to audit. Either change the key or say "latest verdict only, overwritten in place".
- **PII tags on anything that can hold a person's data.** Free text an LLM wrote from customer messages (`reason`, `summary`, `explanation`) can quote those messages, so it needs `pii:"pii"`. A user ID / email of a real person needs `pii:"pd"`. Check what the same kind of field uses elsewhere (`message.Content`, `participant.Email`) and match it. Missing PII tags on a backed-up Kind is 🔴 — the data is copied into backups with nothing marking it.
- **Field names must not clash with a meaning the repo already has.** Grep the field name across the repo. If `namespace_id` already means "AI-assistant routing namespace" somewhere else, reusing it for "owning account" will confuse the next reader. Suggest a name that doesn't clash (`scope_id`), or say why the shared name is right.
- **`desc:` text describes what the field *means*, not the current state of the code.**
  - Flag phrases like "not queryable yet", "as shipped", "for now" — they go out of date the moment an index lands. That note belongs in a code comment near `Schema()`.
  - Flag `desc:` tags that list the enum or label values (`spam, clean, none, ...`). Every new value means someone has to remember to update the string, and a VStore `desc` only refreshes when the Kind is re-registered — so the list goes stale in the data catalogue even after the code is fixed. Ask for a description of what the field *means* instead, naming only a value that code relies on: "Free-form label: an analyzer verdict, a marker for looked-at-but-no-label, or a user-set category. The reserved value `spam` drives the rollup." 🟡 on a field whose values will grow (labels, categories); 🟢 on a small fixed set like direction. (Brad on PR #2819, `model.go:44`.)
- **Soft-delete helpers need tests too.** `IsDeleted()` is one line and still gets a zero-time case (active) and a set-time case (deleted). It's the easiest function in the package to test, so a missing test there is a sign nobody walked the file function by function.
- **A new Kind package ships with its tests and docs in the same PR**, even when nothing writes to it yet: `model_test.go` pinning the Kind name, the primary-key order, and the secondary-index setup (a test is what catches a key change later), plus `SIDE-EFFECTS.md` (see the repo-docs section below).
- **Check the repo's deploy-safety rules for a new Kind.** Some repos (conversation) require a `- [x] Service boots locally (mscli local up --skip-seed)` checkbox in the PR body when a Kind is added to `SetupRegistrationEndpoints`. Missing box = 🟡.

Example comment shape:

> `model.go:41` — the `desc` says this field is used for tenant cleanup, but it isn't in the
> primary key and the schema passes `nil` secondary indexes, so there's no way to look rows up by
> it. As shipped it can be written but never searched. Either make it a key part / add an index,
> or drop "tenant cleanup" from the description.

> `model.go:45` — `reason` is written by the LLM from customer message bodies, and those bodies
> aren't anonymised, so this field can carry customer text into a daily-backed-up Kind with no PII
> tag. Add `pii:"pii"` here (same as `message.Content`) and `pii:"pd"` on `classify_by_user_id`.

## Don't Ship What Nothing Uses Yet (enforce these on every review)

**An enum value, constant, helper, or field that nothing produces or reads is a finding.** It sits there looking real, readers assume some code path makes it, and it drifts from whatever finally does.

How to apply it:

- **Grep every new exported name in the diff for callers.** Zero callers outside tests → ask to remove it until the ticket that needs it lands. On PR #2814 both `SourceHeuristic` (an RFC "maybe later" idea) and `LabelNone` (nothing produced it, and `UnmarshalJSON` even rejected it) had to be pointed out by reviewers.
- **Read the RFC/ticket for words like "future", "later iteration", "optional".** Anything in the diff that implements one of those is the first place to look.
- **A comment that describes a rule no code enforces is the same problem.** "A human classification wins over a re-scan" with no code doing that is a promise, not behaviour. Ask for it to be phrased as a to-do with the ticket key ("enforced by the writer in TIF-537"), or removed.
- **When something is removed, check its comment went with it.** A block comment left above the deleted helper now documents nothing.
- Exception: a value the *format* needs (e.g. the `"undefined"` zero sentinel the repo uses on every enum) is fine. The test is "does anything produce or check this value?", not "is it used today?".
- 🟡 usually.

Example comment shape:

> `model.go:27` — the RFC lists heuristic classification as a possible later step, but nothing in
> the code produces `SourceHeuristic` yet. Worth dropping it until that ticket lands — otherwise a
> reader assumes some path writes it, and it may not match what the real one ends up needing.

## Repo Docs That Must Move With the Code (enforce these on every review)

**Some repos keep docs next to the code that must change in the same PR.** Check the repo's `CLAUDE.md` for which ones. In `vendasta/conversation` there are three:

### `SIDE-EFFECTS.md` — lives next to a VStore Kind's `model.go`

It answers "what happens when you write to this Kind?" — secondary indexes, PubSub events, subscribers. It's needed when the PR:

- **adds a new Kind package** — even an inert one with no writers. The doc then says "no side effects yet" and names the tickets that will add them (see `aipreference`, `conversationclassification`).
- **adds, removes, or changes a secondary index** on a Kind (MySQL, Elasticsearch, PubSub, composite). A PubSub index means every write now publishes an event — that's a new side effect.
- **adds or removes a subscriber** on the Kind (`RegisterSubscriptionCallback(... <Kind> ...)` in `server/main.go`), or changes what an existing one does.
- **fixes a bug that revealed a side effect the doc didn't mention** — even when the code didn't change.

Not needed for: a new plain field with no index, a `desc:` tweak, or a validator change.

How to check: new `model.go` with `Kind =` and no `SIDE-EFFECTS.md` next to it → 🟡. `Schema()` secondary-index argument changed or a new `RegisterSubscriptionCallback` line, and `SIDE-EFFECTS.md` untouched → 🟡. The repo's `/side-effects-doc` skill writes it (`/workflow-doc` calls it for PubSub subscribers).

### `DOMAINS.md` — at the repo root

It tracks where each area of the code is meant to live. It's needed when the PR:

- **creates or changes 3+ files that share one idea not covered by an existing domain** → add a row under "Candidates under observation" (candidate name, evidence, current location(s), PR number + ticket).
- **grows an area that's already a candidate** → update that row's evidence/locations; don't add a second row.
- **moves code into or out of a domain** → update the "Current locations" table for it.

Also check the placement rules it backs up:

- New files for a **locked-in domain** (Widget → `internal/webchatwidget/`, AI → `internal/conversationai/`, Integrations → `internal/integrations/`) must go in the target package, not the old one. New code in `internal/conversations/widget/` is a 🟡.
- Code that only exists because of one outside product or channel goes in `internal/integrations/`, whatever triggered it.
- A bug fix shouldn't also move files — flag a PR that mixes the two.

Not needed for: a bug fix inside one package, or a change to fewer than 3 files.

### `WORKFLOW.md` — next to async code

Next to `workflows/`, PubSub handlers, and EventBroker subscribers. Needed when the PR adds one of those, or changes what it does, what it expects, or how it fails.

### Every claim in these docs must be true in the code

"The doc was updated" is not the check. Read each sentence about behaviour ("retried for up to an hour", "logged if it gives up", "the run still completes", "a repeat isn't sent twice") and find the line, option or test that makes it true. A claim with nothing behind it is a 🟡. On PR #3036 `WORKFLOW.md` said the CRM step was "logged if it gives up" while its activity options had unlimited attempts and no time limit, so it never gave up; Hannah caught it, the local review didn't.

### One fact per bullet in these docs

These docs get skimmed by someone asking one question ("does a write here trigger anything?"). A bullet that packs five facts into one paragraph — who writes, the human-wins skip, the `none` rule, what happens on failure, what gets triggered — makes them read all of it to find the one they need. Ask for a short headline bullet (who writes, and how) with **one sub-bullet per rule**. 🟢. (Brad on PR #2819, `SIDE-EFFECTS.md:30`.)

```markdown
- `spam.Service.AnalyzeMessages` (TIF-537) saves one row per analysed sender via `Upsert` with `SetAutomatedClassification`
  - Skips a sender whose current row has `classification_source = human`
  - For a sender the model was shown but left out of its answer, writes `label = none` — only when no answer exists yet
  - A failed save is logged and skipped, not retried in place
  - Nothing is triggered by the write itself (no secondary index yet)
```

Example comment shape:

> This adds a new Kind package (`conversationclassification/`) but no `SIDE-EFFECTS.md` next to
> `model.go`. `aipreference` shipped one in its own no-writers-yet first PR. Even "no side effects
> yet — PubSub index lands in TIF-677" is worth having, because it's the file the next person
> updates when they add that index.

## When a Concern Needs Its Own File (enforce these on every review)

**If the tests for a piece of work got their own file, the code they test gets one too.** On PR #2819 `service_classification_test.go` (424 lines) was split out, but the ~90 lines it tests — `scanOutcome`, `saveClassifications`, `buildClassification`, `saveClassification`, `listSenders` — stayed inside a 369-line `service.go`. A reader opening `service.go` has to scroll past the saving logic to find the service's main flow, and the test file points at a production file that doesn't exist.

Flag a missing split when **any** of these hold:

- **A new `<concern>_test.go` has no matching `<concern>.go`.** Test files and production files pair up one to one.
- **The PR already did the split once** (e.g. `direction.go` + `direction_test.go`) and then left a second concern of the same size inside the main file. Point at the PR's own example — "you did it for direction, do it for classification".
- **A file passes ~300 lines and holds a group of 3+ functions that only call each other** for one job (saving results, parsing a payload, building a request). That group is the new file; name it for the job (`classification.go`), not for its type (`helpers.go`, `utils.go`).

Don't flag it when:

- the group is one or two small functions — a new file for 20 lines is harder to find, not easier;
- the functions are the main flow of the type (constructor, the exported entry point) — those stay in `service.go`;
- the split would move code in a bug-fix PR (see the `DOMAINS.md` rule: a fix doesn't also move files).

🟡. Say what the reader gains: "`service.go` goes back to the service's own flow, and `classification.go` sits next to the test that covers it."

Example comment shape:

> `service.go:65` — `service_classification_test.go` was split out, but the ~90 lines it tests
> (`scanOutcome` through `listSenders`) are still in `service.go`. You already did the split for
> `direction.go` / `direction_test.go` in this PR — worth doing the same here and moving them to
> `classification.go`, so the test file points at its own production file.

## Names Don't Repeat the Package (enforce these on every review)

**In Go the package name is part of every call.** Read the name the way a caller writes it: `classificationrepository.ErrHumanClassificationExists` says "classification" twice, and `classificationrepository.AutomatedClassification` does too. The package already carries the idea, so the name only needs the part that's new: `ErrHumanExists`, `ErrExists`, `Automated` (or `ScanAnswer`).

- For every new exported name, write out `<package>.<Name>` and look for a word that shows up in both. That repeat is the finding. Suggest the shorter name.
- The same goes for the directory: `conversationclassification/repository` imported as `classificationrepository` means `classificationrepository.ClassificationRepository` is a triple repeat.
- Don't flag a name where the short form would be unclear or clash with another name in the package. `Err` on its own is too little.
- 🟢 on its own; 🟡 when the package exports several of these, because a rename after other packages start calling them costs much more.

(Brad on PR #2819, `mutators.go:15`.)

## Interfaces Between Packages Offer Domain Actions (enforce these on every review)

**When package A calls package B through an interface, the interface should say *what A wants done*, not hand A B's storage tools.** On PR #2819 the spam service's `ClassificationWriter` interface just passed through the repository's `Upsert(key, MutateFunc)`. The spam package then called `classificationrepository.SetAutomatedClassification()` itself and switched on the repository's sentinel errors. So the spam package had to know how the repository stores things. Two lines above it, `LookupRepository` did it right, with domain methods (`QueryByConversationID`, `UpdateEntries`).

How to spot it:

- The interface method takes a `MutateFunc`, a transaction callback, a raw key or a query builder, instead of the domain values (`SaveAutomated(ctx, answer)`).
- The caller imports the repository package for its **helpers or its error values**, not just for its types.
- The caller has a `switch` / `errors.Is` on the repository's sentinel errors, where "a human already classified this" is a storage detail the caller shouldn't have to know about.
- A sibling interface in the same file already does it the domain way. Point at it, since it's the precedent.

What to ask for: name the domain methods the caller actually needs (`SaveAutomated()`, `SaveNoneIfUnclassified()`) and move the `Upsert` + `MutateFunc` + sentinel-error handling inside the repository. Say what breaks without it: change how the repository saves (a new key, a different transaction style) and every caller has to change with it. The mock also gets harder to write, because it has to copy the storage behaviour instead of returning a result. 🟡.

Example comment shape:

> `service.go:49` — `ClassificationWriter` just hands through the repository's `Upsert` +
> `MutateFunc`, so the spam package ends up calling `SetAutomatedClassification()` itself and
> switching on the repository's errors. `LookupRepository` two lines up does it the other way,
> with domain methods. Worth giving this one `SaveAutomated()` / `SaveNoneIfUnclassified()` and
> moving the Upsert and error handling into the repository, so a change to how rows are saved
> stays inside that package.

## Design and Behaviour Checks (enforce these on every review)

These came out of PR #3036 (web chat handoff). The repo's review bot approved it with "no issues found" and two local `/my-pr-review` passes missed them; Hannah and Rodrigo found 14 issues between them. Run every one of these on any PR that adds or changes async code, an outside call, or something users receive.

### Order the steps by what must never be left half-done

When the code makes an important state change (turn the AI off, lock, mark, charge) and also calls something outside (notify, sync), check the order. For each pair of steps ask: "if the second fails after the first worked, what does the user see?"

- The safety step goes first; best-effort outside calls go after.
- An important step must not wait on an outside call that can keep failing.
- If the steps need separate retries, ask for a Temporal workflow: the handler starts it keyed by the event ID and acks, one write per activity.
- 🔴 when the wrong order leaves users in a broken state (the AI and a person both replying).

> `handler.go:131` — this notifies the business before turning the AI off. If sends keep failing,
> the AI stays on for up to 15 minutes after telling the visitor someone will join, and it can hand
> off again. Turning the AI off first, then notifying (as separate Temporal activities), keeps the
> visitor safe while the notification retries on its own.

### Walk the repeat cases

For event-driven code, check the PR (code, `WORKFLOW.md` or body) answers what happens:

1. on a redelivery of the same event;
2. on a second, different event of the same kind;
3. when two arrive at once;
4. after the state is reset (AI turned back on, record undeleted).

Check what the idempotency key (workflow ID, Redis key, an outside service's hash) does and doesn't cover. A case nobody answered is a ❓ or a 🟡.

### Read how the other service behaves, don't assume

For every outside call in the diff, open that service's code (`gh search code "<function or log line>" --owner vendasta`):

- **Duplicates:** what it keys on, over what window, and what it returns. If it drops a duplicate with a normal 200, the PR must not count that as "sent". PR #3036's marketplace hashed title, content, link, `template_data` and the hour, so a second handoff on the same chat was silently dropped while the code ticked `success`.
- **Error types:** every one it can return, including the SDK's own checks before any network call (marketplace `Activity.Validate()` returns `FailedPrecondition`). Check the PR handles each.
- **Registrations:** anything it needs set up per environment.

🟡, or 🔴 when users silently lose something (an alert that never arrives).

### Temporal retries and time limits, per step

Read the repo's retry policy (in `conversation`, `CLAUDE.md` points at `vendasta/sms` `docs/temporal-retry-policy.md`). Then for each activity:

- **Are the errors sorted, not blanket-handled?**
  - A person has to fix it (a provider's refusal, bad setup, a bug in what we built): keep retrying so the 11th-retry alert fires.
  - Safe to ignore (the record was deleted, nobody is left to notify): stop at once, return `nil`, log why at info level.
  - Already done: count it as success.
  - An empty `NonRetryableErrorTypes` that also retries "safe to ignore" errors gives a false alarm. A default list that stops on a provider's refusal hides a real problem. Both are 🟡.
- **Does a best-effort step really give up?** gosdks `NewActivityOptions` means unlimited attempts, no `ScheduleToCloseTimeout` and a one-hour `MaximumInterval`. Without its own `ScheduleToCloseTimeout`, a "best-effort" step retries until the workflow timeout and the run ends timed out. That was PR #3036's CRM step.
- **Does the alert still fire?** `MaximumInterval` must be small enough that attempt 11 comes inside the step's time limit.
- **Can the test fail?** Temporal's test env turns `MaximumAttempts: 0` into 10, so a workflow-env test can't prove a time limit. Look for an options assertion instead.

### Data shown to people comes from the filled-in source

For any name, email, phone or photo that ends up in a title, email or UI, check where it's read from. In `conversation`, a Customer participant's `ParticipantV2` row keeps none of these (they're on the CRM contact), so raw `participantService.Get` / `GetMulti` returns empty strings. Ask for `GetWithHydratedInfo` / `GetMultiWithHydratedInfo` / `SetHydratedInfo`, and point at the sibling that already does it (Conversation Started uses `getHydratedParticipants`). On PR #3036 the handoff title said "Anonymous" for every known contact. 🟡.

### Other writers and readers of the same data

Grep for everything else that writes or reads what the diff writes. Ask how this write changes their outcome, and check the PR says so. On PR #3036 the handoff's CRM sync could create the contact before lead capture, which then sends "Conversation Update" instead of "New Lead". For a marker the diff sets, check who reads it and whether anything ever resets it. ❓ if the PR doesn't address it, 🟡 if it changes another feature's result.

### Every new metric says who watches it

A new Datadog tick with no monitor or dashboard in the same PR does the same job as a log line. Ask for the monitor (and its alert condition), or a sentence in the PR on why the tick is worth it without one. 🟡. (Hannah on PR #3036.)

### No ticket keys in code comments, log text or docs

`// only support web chats (TIF-950)` and a `WORKFLOW.md` title with `(WARP-2371 / TIF-950)` mean nothing once the tickets close, and readers outside Jira can't follow them. Ask for the rule in plain words. Allowed: `CHANGELOG.md` lines, a to-do pointing at the ticket that will do the work, PR titles, PR bodies, commit messages, and PR links like `conversation#3026`. 🟢. (Hannah on PR #3036, twice: code first, then `WORKFLOW.md`.)

### The proof shows every output a user receives

For a notification, check the PR's proof has the bell, the push **and** the email. Check the email was looked at next to its sibling's (a blank content box, a raw template). Check the repeat cases, not just the first send. On PR #3036 a reviewer had to ask for the email proof, and the email's content box was empty until a demo screenshot was compared with "New Lead". 🟡.

### Steps outside the repo are listed and checked

For a feature that crosses services, check the PR body's rollout section lists every step that happens elsewhere, and who does it:

- registrations (a Developer Central activity type, per environment);
- flags (created before deploy; the partner service treats a missing flag as on for everyone);
- other services' prod releases (NS: merging makes it live on demo but uploads prod at 0% traffic; someone must release `ns-python3` in Mission Control);
- delivering this repo's own build.

A missing step is a 🟡. On PR #3036 the first prod test sent nothing because the NS step wasn't listed.

### Each new test can fail

For each new test that guards a fix, check it would fail without the fix: the PR says so, or you break the code locally and run it. A test that passes either way is a 🟡. Name the line to break and the test that should go red.

Use the `my-tdd` skill's checks for this (`~/.claude/skills/my-tdd/SKILL.md` "/my-pr-review", plus the "PR review" section of `go.md` or `galaxy-angular.md` for the stack the PR touches):

- **Slips to try:** `<` ↔ `<=` on a bound, a guard flipped or removed, `return err` → `return nil`, an empty result returned, a write/emit not made, the wrong ID passed. Try at least the one on the line the PR is about; undo after. Put what you tried and what went red in `## Testing Notes`.
- **Expected values typed by hand** — an expected value built by calling the code under test can never fail → 🟡.
- **Mocks only for what the code calls out to** — mocking or spying on the code under test's own functions, an assertion that a mock exists, or `gomock.Any()` / `mock.Anything` / `expect.anything()` on the ID the change is about → 🟡. Mocking an interface the code takes in is fine, even when it's declared in the same package (`NewMockRepository` in `widget/service`).
- Whether the author worked test-first can't be seen from the diff and is never a finding by itself. If the PR body has a test-first log, spot-check one row instead of redoing them all.

## Check Bot Reviews Before Repeating Them

**A bot's finding is a claim, not a fact.** On PR #2814 the Claude bot said an import was out of order; `goimports -l` was clean and moving the line is what would have broken it.

- Before repeating or acting on a bot comment, check it: run the formatter/linter/test it's talking about, or read the code it points at.
- If it's wrong, say so in one line with the proof ("`goimports -l` is clean — the group is sorted by import path, not alias") so the author doesn't lose a round trip.
- If the bot found something real that this review missed, that's a gap in this skill — add the rule here.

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

**Goal**
- [what problem this solves / what it should end up doing — 1–2 bullets, no how]

**Before this PR**
1. [first step of the old behaviour]
2. [next step]
3. [the step that was wrong, missing, or slow — the reason this PR exists]

**After this PR**
1. [first step of the new behaviour]
2. [next step] **(new)**
3. [same step as before, but different now] **(changed)**

[Branches get sub-bullets under the step they belong to, one condition per line — never a `cond → result` chain on one line.]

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
[Slips tried and the test that went red — or stayed green (`flipped <= on line X → TestY failed ✔`)]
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
- **Read every added comment against the line under it.** A comment that restates the name is a finding you can raise without understanding the feature; unexplained house jargon is the one right next to it.
- **Grep the diff for added `console.log` / `console.warn` / `logging.` lines.** For each, ask whether the message says if it matters. Guard-clause narration is the common one.
- **Read every bound in the diff and look for a test sitting on it.** A `< 200`, a `> 999`, a `len(x) > 50`, a cap of 3 — the tests almost always cover the values outside and skip the values on the line. That's the one a `<` → `<=` slip walks straight through.
- **Check each new function has green, red and edge.** Scan the test names for one that's clearly the failure path. A file of tests where everything succeeds is missing red, no matter how many cases it has.
- **Grep any hand-rolled validation against the repo's shared validator** before accepting it. A raw `if x < min || x > max` in a repo that has `gosdks/validation` is a finding you can raise without reading the feature.
- **Check every symbol named in a comment actually exists under that name.** Informal shorthand (`buyNumber` for `buyNumberActivityFn`) is a five-second grep and a finding when it misses.
- **Look for twin tests.** Two tests you could diff and find a single changed literal in want to be one `it.each` / table — and usually mean the third case was never written.
- **Scan the new function signatures in the diff before reading bodies.** Any name that doesn't open with a verb is a finding you can raise in seconds — and extracted helpers are where it hides.
- **On any `vendastaapis` PR, diff the file list before the code:** `.proto` changed but `VERSION.md` untouched is a finding you can raise before reading a single line.
- **Grep every new exported name for callers.** An enum value or helper with zero callers outside tests is a finding you can raise without knowing the feature.
- **For each `desc:` tag and schema description, name the key or index that makes its claim true.** If you can't, the claim is the finding ("tenant cleanup", "audit").
- **Grep a new Kind's free-text and user-ID fields for a `pii:` tag.** Missing is 🔴.
- **New `model.go` with `Kind =`?** Look for `model_test.go` and `SIDE-EFFECTS.md` next to it. **3+ files on one new idea?** Look for a `DOMAINS.md` row.
- **Walk the new package function by function** and tick each off against a test. The one-liners (`IsDeleted`, `Key`) are the ones that get skipped.
- **List every new `_test.go` and find its production partner.** A split-out test file whose code still lives in the big file is a finding you can raise from the file list alone.
- **Write each new exported name as `pkg.Name`.** A word in both halves is a repeat to cut.
- **For each new interface, read the parameter types.** A `MutateFunc` / transaction callback / raw key means storage details are leaking out; domain values mean it's right.
- **Grep each comment for names from other packages.** A private method or "the one writer" named across a package boundary is going to go stale.
- **A function around 30 lines that does one clear job and is well tested is fine.** Brad passed a 29-line one on #2819. The size rule is for functions with several steps, not a hard line count.
- For Temporal workflows, check if proper versioning is used for safe rollout
