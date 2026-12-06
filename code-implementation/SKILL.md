---
name: my-code-implementation
description: >-
  Implement code changes for bugs, features, or tasks from Jira tickets or dev notes.
  Use when the user asks to implement a feature, fix a bug, build something from a ticket,
  or pastes a Jira link/description. Guides structured implementation with context gathering,
  requirements extraction, and pattern-following code generation.
---

# Code Implementation

Guides structured code implementation for bugs, new features, or tasks from Jira tickets or dev notes.

> **Git: no commits, no pushes.** This skill never runs `git commit`, `git push`, `gh pr create`,
> `gh pr merge`, or anything that rewrites history (`--amend`, rebase, force-push). Leave the changes
> in the working tree and give the user the exact commands to run. Only do one of these if the user
> asks for that exact action in their current message — approval from earlier doesn't carry over.

## Workflow

### 1. Gather Task Context

Ask the user for or extract from their input:

| Information | Source | Required |
|-------------|--------|----------|
| Task type | Bug fix / New feature / Refactor / Enhancement | Yes |
| Task source | Jira link, ticket ID, or dev notes | Yes |
| Goal | What needs to be built or fixed | Yes |
| Tech stack | If not obvious from codebase | Sometimes |

**If user provides a Jira link:**
```bash
# Extract ticket details using Jira MCP or gh CLI
# Look for: Summary, Description, Acceptance Criteria, Labels
```

**If user pastes ticket content:** Parse the description for requirements and acceptance criteria.

### 2. Understand Project Context

Before writing code, gather:

```
Project Context Checklist:
- [ ] Language and framework
- [ ] Project structure (where files live)
- [ ] Existing patterns (service/controller, repository, etc.)
- [ ] Related modules/services
- [ ] Relevant existing files
```

**Read the repo's own rules before writing anything.** Open the repo's `CLAUDE.md` / `AGENTS.md`
and write down every rule this change will set off — required docs (`SIDE-EFFECTS.md`,
`DOMAINS.md`, `WORKFLOW.md`), PR-body checkboxes, where new code is allowed to live. Then find the
**sibling that did the same kind of change most recently** (for a new VStore Kind in
`conversation`, that's `aipreference`) and list what its first PR shipped: tests, docs, tags. Your
change ships the same set. Skipping this is how PR #2814 went up without `model_test.go` or
`SIDE-EFFECTS.md`.

**Then list the repo's own skills: `ls .claude/skills/`** (backend or frontend), and read the
`SKILL.md` of every one whose name touches what the change uses — `i18n` for any translation key,
`angular-component-conventions` for a component, `proto-sdk` for an SDK call, and so on. These hold
rules `CLAUDE.md` never mentions. Skipping this is how galaxy PR #35451 added a
`translateService.instant()` call that galaxy's `i18n` skill bans, and a reviewer had to point it out.

**Use these tools to explore:**
- `Glob` - Find relevant files by pattern
- `Grep` - Search for related code/patterns
- `Read` - Examine existing implementations
- `SemanticSearch` - Find how similar things are done

### 3. Identify Relevant Files

List files that need to be:
- **Read** (for context/patterns)
- **Modified** (existing code changes)
- **Created** (new files)

```markdown
## Relevant Files

**To read for patterns:**
- services/userService.go
- handlers/authHandler.go

**To modify:**
- services/emailService.go
- handlers/emailHandler.go

**To create:**
- services/verificationService.go
```

### 4. Extract Requirements

For **new features**, extract:
```markdown
## Requirements
1. [Functional requirement]
2. [Validation rules]
3. [Error handling expectations]
4. [Edge cases to handle]
```

For **bug fixes**, document:
```markdown
## Bug Analysis

**Current Behavior:**
[What's happening now - the bug]

**Expected Behavior:**
[What should happen instead]

**Root Cause (if known):**
[Why the bug occurs]
```

### 5. Define Implementation Rules

Before coding, establish constraints:

```markdown
## Implementation Rules
- Follow existing [pattern name] pattern in the codebase
- Use async/await (or project-specific patterns)
- Do not modify database schema unless specified
- Reuse existing utilities from [package/module]
- Follow project linting/formatting rules
- Add appropriate error handling
```

**Critical:** Always inspect existing patterns before generating code:
> If unsure about implementation details, examine existing project patterns first.

### 6. Implement the Code

**Steps 6 and 7 are one loop, not two steps — code never comes before its test.** Load the `my-tdd`
skill (`~/.claude/skills/my-tdd/SKILL.md`, plus `go.md` for Go services or `galaxy-angular.md` for
Galaxy) and follow it:

1. Write the case plan first — step 7's rules decide the rows (green, red, edge, a row on every
   bound, "because" names). Put it in the implementation plan.
2. Then one row at a time: write the test → run it and see it fail on the assertion → write the
   least code that passes → run the package / spec file → next row.
3. Finish with the break-it check and the **test-first log** in the hand-off.

Step 7 below is the rulebook for *what* the cases must be; `my-tdd` is the *order* you write them in.
Generated code, config, i18n strings and plain wiring skip the loop (see `my-tdd` for the list).

Generate code that:
- Follows existing patterns exactly
- Includes proper error handling
- Has appropriate type hints/annotations
- Is modular and testable

**Output format:**
```markdown
## Changes

### [filename]
\`\`\`[language]
[code with inline comments for non-obvious logic]
\`\`\`

### [filename2]
...
```

### 7. Write Meaningful Tests

Do not stop at "suggest some test cases" — write them, and write the ones that matter.

**Find the gap first.** List the functions the change touches and rank them by how much
critical branching they own. Pure/leaf helpers are the easy tests, so they're the ones that
get written — while the orchestrator holding the real decisions (NotFound path,
missing-data/anomaly path, empty-ID validation error, wrapped downstream errors) ends up with
zero coverage. That inversion is the bug to fix.

```markdown
## Coverage Gap
| Function | Critical branches | Has tests? |
|----------|-------------------|-----------|
| buildXState | NotFound, no-profile-anomaly, empty SID error, wrapped client error | NO  <- write this one |
| parseYFromZ  | pure mapping | yes |
```

For the branchy function, add its own `_test.go` (or language equivalent) with the
collaborators mocked — clients, routers, factories — and cover **every** error/edge branch,
not only the happy path. If meaningful coverage is missing anywhere the change touches, add
it rather than noting the gap and moving on.

**At least 3 cases for every function you write or touch — green, red and edge.**

- **Green** — the normal path, the thing working as intended.
- **Red** — a failure or error path: the downstream call errors, validation refuses the input,
  the guard stops the call before it happens.
- **Edge** — a boundary or odd-shaped input: empty input, missing value, a value sitting exactly
  on a limit, an unexpected state.

Check each function against those three before you move on. Two cases is not coverage: a
true/false mirror pair (`marks as spam` / `un-marks as spam`) is one rule tested twice, and a
file where every case succeeds has no red at all. Ask what the missing one is — the guard that
should stop the call, the empty ID, the backend rejecting it. If three cases feel forced, the
function is too small to stand alone; fold it into its caller.

**Put a case exactly on every boundary, not just outside it.** Whenever a function has a numeric
range, a length limit, a cap, or a cut-off, the easy tests are the ones well outside it (`42`,
`1000`) and those are the ones that get written. The values that matter are the ones *on* the
line — the lowest accepted value, the highest accepted value (`200`, `999`), the exact cap, the
zero-length input. Without them, changing `<` to `<=` keeps every test green and ships the bug.

**Collapse same-shape cases into a table.** When two or more tests share the setup and the
assertion and differ only in a value — a boolean, a label, a feature-flag state — write one
table instead of copies: `it.each([...])` in Jest/Jasmine, a `[]struct{...}` table in Go. Each
row's name still carries the *why*, so nothing is lost. The tell is copy-paste: if you wrote a
test by duplicating the one above it and changing a single literal, it wanted to be a row.

Why a table beats copies — three reasons, and they're the reasons to say out loud when someone
asks:

1. **The next case costs one line, not one block.** Copies make the third case expensive, so it
   doesn't get written. That's how a function ends up with a true/false pair and nothing else.
2. **The setup lives in one place.** Change it in a table and every case moves with it. With
   copies, someone updates one and misses its twin — the stale one keeps passing while testing
   something that no longer happens.
3. **The rows show the rule.** Stacked side by side, what actually differs between the cases is
   readable at a glance, and a missing case shows up as a missing row. With copies you find the
   difference by diffing two blocks of near-identical text.

**Don't force it.** If the cases differ in their setup *or* in what they assert, leave them as
separate tests. A table with `if`s inside the body, or rows that only fill half the columns, is
worse than the two plain tests it replaced.

**A two-row table is two cases.** Wrapping cases in a table doesn't satisfy the rule on its own —
count the rows the way you'd count separate tests. Two happy-path rows (the US path and the
Canada path) is the same gap as two copy-pasted tests, and the missing row is still red or edge.

**Match the test structure you set earlier in the same change.** If one new test file uses a
`testCase` struct with a `setupMocks` field, the next new file in the same change writes its
tests the same way. A change that establishes a pattern and then abandons it one file later is
the inconsistency the next reader trips on, even when both files are correct.

**Name every test after the rule it protects.**

- The name must carry the *why*, not just scenario -> outcome. `approved bundle, brand still
  pending -> APPROVED` says what happened but leaves the reader guessing why a pending brand
  doesn't downgrade the phase. Write `brand pending does not undo an already-approved bundle
  because resubmit carries the change` instead.
- Pattern: `<condition> <does/does not X> because <reason the rule holds>`. If you can't state
  the "because", go read the code path again before asserting anything.
- **No comments in test files.** Not above the test, not inside it, not above table cases. The
  name is the explanation; a `// pending brand is fine here since ...` belongs in the name.
  Table-driven cases follow the same rule — the case `name` field carries the reasoning.
- Assertion failures should name the rule broken, not just `expected true, got false`.
- When editing an existing test with a weak scenario->outcome name, rename it as you go. No
  unasked repo-wide rename sweeps.

### 7a. Check Every Name Starts With a Verb

**Functions and methods start with a verb that says what they do.** `renderNoticeMessage`,
`handleSuspension`, `resolveSubaccountSID` — never a bare noun like `noticeMessage` or
`suspensionNotice`, which reads like the value being returned rather than work being done.

- The verb must describe the real work. `tellWhoeverCanFixIt` is verb-first and still bad — a
  reader can't tell what happens. Use the plain verb: `handle`, `report`, `render`, `build`,
  `resolve`, `fetch`, `validate`, `notify`.
- Booleans read as a question: `is...`, `has...`, `can...`, `should...`.
- Getters drop the verb only where the language's own convention says so (Go accessors like
  `Name()`).
- **This applies to every helper you extract in 7b.** An extracted helper is a new function —
  name it verb-first the first time instead of carrying a noun over from the block it came from.
- **Match the names the sibling feature and the product already use.** Before naming a new
  type, method, metric or activity, look at the closest sibling (e.g. `ConversationStarted` in
  `inboxleads`) and the name the product shows users (the activity type, the settings label),
  and follow that pattern. On PR #3036 `SendVisitorAskedForPersonNotificationIfEnabled` /
  `visitoraskedforperson` had to be renamed to the `ConversationHandoff` family after review,
  because the sibling and the product said "Conversation Handoff".

### 7b. Check Function Size Before Handing Off

`~20 lines` is the preferred ceiling. A function running ~60 lines across 6 distinct phases is
doing too much to read or test as one unit.

- Extract each phase into a **named helper** (ID/SID resolution, the fetch + drift-detection
  block, ...) so the top-level function reads as an orchestrator: a short sequence of
  well-named steps. Target ~25 lines for the orchestrator.
- The names are the point — a helper named for the rule it implements beats a comment or a
  blank-line-separated block.
- It also makes step 7 cheap: each helper gets a focused test, and the orchestrator test only
  has to prove wiring and error propagation.

### 7c. If the Change Touches `vendastaapis` Protos, Update CHANGELOG + VERSION

A `.proto` edit in `vendastaapis` is only half the change. In the **same package folder** as the
proto you touched (`conversation/v1/`, `sms/v1/`, any `<package>/vN/`):

1. **`VERSION.md`** — one bare semver line (e.g. `0.238.0`). Bump the **minor** for a normal
   change: new field, message, enum value, RPC, or a removal. Patch only for a comment/doc
   touch-up.
2. **`CHANGELOG.md`** — newest-first. Add `## <the version you just wrote>` at the top, then one
   short bullet per change: what changed (exact field name + number + type, the message, the
   `.proto` file) and why a caller needs it, ticket key in brackets at the end. A sentence or
   two — not a paragraph. The proto already shows the shape; the changelog carries the *why*.

```markdown
## 0.239.0
- Add `is_spam` field (8, `google.protobuf.BoolValue`) to `ListConversationsFilters` in
  `api.proto` — unset = all, true = spam only, false = exclude spam. Lets the inbox hide
  spam-classified conversations from the default view (TIF-389)
```

Consuming services pin this version through `generated-protos-go`, so a proto change with no
bump can't be requested downstream by version.

### 7d. Comments Say Why, Not What

**A comment that restates the name or the signature earns nothing — delete it, or replace it
with the reason the code is the way it is.** `// setSpamStatus sets the spam status on a
conversation` sitting above `setSpamStatus(id: string, isSpam: boolean)` tells the reader what
they just read. Say the thing they can't see: why this is a manual call rather than something
detection does automatically, which screen the caller has to be on, what happens on failure.

- Before leaving a comment, ask: *would the code still be clear without this line?* If yes,
  drop it. If no, the missing piece is the why — write that instead.
- **Name real symbols, not shorthand for them.** A comment saying "mirrors what `buyNumber`
  searches for" when the function is actually `buyNumberActivityFn` sends the reader to a grep
  that finds nothing — and when the function is renamed, nothing drags the rename into this
  comment, so it rots quietly. Write the exact name that exists in the code.
- **Explain the house terms you use.** A comment built out of team vocabulary — "the filtered
  inbox", "a non-group conversation" — only works for people already inside the feature. Put a
  short parenthetical on first use: `the filtered inbox (Business App — the only one with a Spam
  folder to undo from)`. A ticket or doc link does the same job.
- **Don't name code the comment can't see change.** Never name a private method in another
  package (`spam.Service.saveClassifications` from inside `spamanalyzer`), or "the one function
  that writes this field" (`SetAutomatedClassification` in a validator). When that code is renamed
  or a second writer shows up, the comment is wrong and nothing flags it. Describe the thing's own
  contract instead: "`LabelNone` means a sender was shown to the model but got no label back. The
  model never returns it — `UnmarshalJSON` rejects it — so it's only written afterwards, when
  results are saved." For a set of writers, say "the repository's change functions". Naming a
  symbol in the same package, or the public API the comment is about, is fine.
- This is the inline-comment half of the two-line doc comment rule: keep it short, and make the
  words that survive be the ones the reader cannot get from the code.
- **Check the comments on new types, interfaces and struct fields too, not just functions.**
  These are the ones that slip: on PR #3036 `// HandoffNotifier tells the business…`,
  `// startCRMSync saves the visitor to the CRM` and `// findVisitor returns the first visitor`
  only repeated their names and a reviewer had to ask for them to go. Before handing off, grep
  the diff for every added `// ` line and hold each one against the line under it.
- **Moved code keeps its why comments.** When a block moves to another file or function, bring
  the comments that explain surprising behaviour with it. On PR #3057 "A sender with no message in
  this window keeps its old row" was lost in the move to `classification.go`, and Brad asked for it
  back. Before handing off, read the deleted `// ` lines in the diff and check each one either came
  across or described code that's really gone.
- **A comment that says what the code guarantees needs a test that pins it.** If no test can
  (gosdks can't read log tags back), drop the claim and say why the line is there instead. Leave
  the proof to the demo logs in the PR. On PR #3057 comments at each `applyLogTags` call said where
  the tags landed, but deleting any of those calls failed nothing.
- **State the limit, not who depends on it.** "Monitors match on them" or "Datadog queries use
  this" points at readers nobody can grep for, and goes stale when they change. Say what breaks
  instead: "renaming a value splits its existing time series" (Brad, PR #3057).

### 7e. Log Lines Must Say What They Mean

**A log has to tell the reader what it means for the system, not narrate the line above it.**
`console.warn('no conversation selected')` inside a guard clause says what happened but not
whether anyone should care.

- For every log you add, answer one question: is this a bug someone has to chase, a normal
  thing that happens while a page tears down or a route changes, or a genuinely unexpected
  state? Put the answer in the message, and match the level to it — a normal case is not a
  warning.
- **If you can't answer that question, the log shouldn't exist.** A guard that quietly does
  nothing is usually fine on its own, and a warning that fires during ordinary use just trains
  people to ignore warnings.
- Include whatever someone would need to act on it — conversation ID, account, payload length.
  A message with no handle to chase is a dead end.
- Same idea as the dropped-JSON-error rule: the log exists so a person can tell a real failure
  apart from a normal one.

### 7f. Use the Repo's Existing Helper Before Writing Your Own

**Same idea as the constant rule, one level up.** Before hand-writing a bounds check, a parser,
retry logic, or an error conversion, grep the repo for one that already exists — validation
libraries (`gosdks/validation`), shared clients, common error helpers.

- If other call sites in the same service already route through the shared helper, yours does
  too. Consistency here isn't tidiness: the helper is where the error shape, the wrapping and
  the fixes live, so a local copy means the same bad input produces a different error depending
  on which door it came through, and nobody reading the logs can tell those apart.
- **Split the check.** Most validators are a mix — a plain range check the shared helper covers,
  plus domain rules (reserved codes, non-geographic prefixes) it doesn't. Route the generic part
  through the helper and keep the domain rules local rather than choosing one or the other.
- If nothing exists yet and the logic is needed in more than one place, write the shared helper
  instead of a second copy.
- **Anything read by position lives in one place.** When the meaning depends on order (a flag
  list where index 0 is "real" and index 1 is "shadow", first match wins), the list and the code
  that reads it sit together next to the constants, and each caller maps the result to its own
  type. Add a test that pins the order. A second copy can be reordered on its own, and the
  check and the scan then quietly disagree, while nothing fails to build. On PR #3057 the
  save-check flags were copied in `savecheck.go` and `scan/workflow.go`. Brad asked for one
  resolver, which became `conversationscommon.ResolveSpamCheckOnSaveMode`.

### 7g. Don't Ship What Nothing Uses Yet

**Don't add an enum value, constant, helper, or field until something produces or reads it.**
On PR #2814, `SourceHeuristic` (an RFC "maybe later" idea) and `LabelNone` (nothing produced it)
both had to be pointed out by reviewers and removed.

- Before handing off, grep every new exported name. Zero callers outside tests → take it out and
  put a one-line note on the ticket that will need it.
- If the RFC/ticket says "future", "later iteration", or "optional", don't build that part now.
- **Don't write a comment that promises a rule no code enforces.** "A human classification wins
  over a re-scan" with no code doing it reads as behaviour. Write it as a to-do with the ticket
  key ("enforced by the writer in TIF-537"), or leave it out.
- When you delete something, delete the comment block that described it too.
- Fine to keep: a value the format itself needs, like the repo's `"undefined"` zero sentinel.

### 7h. New or Changed VStore Kind — Get the Schema Right the First Time

A Kind's key and tags are hard to change once rows exist. Check each of these before handing off:

- **Every claim in the schema description and `desc:` tags must be backed by the schema.**
  - "Tenant cleanup" / "look up by X" → X is a primary-key part (a prefix scan needs no index) or
    has a secondary index. A plain field with `nil` indexes can be written but never searched.
  - "Audit" / "history" → the key lets rows pile up (e.g. a timestamp as the last key part). If
    the key overwrites in place, say "latest verdict only" instead.
- **PII tags.** LLM free text built from customer messages (`reason`, `summary`) → `pii:"pii"`.
  A real person's user ID or email → `pii:"pd"`. Match what `message.Content` and
  `participant.Email` use.
- **Grep each new field name across the repo.** If it already means something else (e.g.
  `namespace_id` = AI-assistant routing namespace in `message/metadata.go`), pick a different name.
- **`desc:` says what the field means, not the current state of the code.** No "not queryable
  yet" / "as shipped" / "for now" — put that in a code comment near `Schema()`. **Don't list the
  values** (`spam, clean, none, ...`). Each new value needs the string updating, and a VStore
  `desc` only refreshes when the Kind is re-registered. Say what the field means, and name only a
  value code relies on: "Free-form label: an analyzer verdict, a marker for looked-at-but-no-label,
  or a user-set category. The reserved value `spam` drives the rollup."
- **Ship `model_test.go` in the same PR**, even with no writers: pin the Kind name, the key order,
  the required key parts, the secondary-index setup, and every method on the model (`IsDeleted`,
  `Key`) — green, red, edge like everything else.
- **Ship `SIDE-EFFECTS.md`** next to `model.go` (see 7i).
- **Check the repo's deploy-safety rule.** In `conversation`, a new Kind in
  `SetupRegistrationEndpoints` means booting locally (`mscli local up --skip-seed`) and ticking
  `- [x] Service boots locally` in the PR body.

### 7i. Update the Repo Docs That Move With the Code

Check the repo's `CLAUDE.md` for docs that live next to the code. In `vendasta/conversation`:

**`SIDE-EFFECTS.md`** (next to a Kind's `model.go`) — "what happens when you write to this
Kind?" Write or update it when you:

- add a **new Kind package** — even an inert one. It then says "no side effects yet" and names the
  tickets that will add them.
- add, remove, or change a **secondary index** (MySQL, Elasticsearch, PubSub, composite). A PubSub
  index means every write now publishes an event.
- add or remove a **subscriber** on the Kind (`RegisterSubscriptionCallback` in `server/main.go`),
  or change what one does.
- find, while debugging, a side effect the doc doesn't mention — even with no code change.

Not needed for a plain new field, a `desc:` tweak, or a validator change. Use the repo's
`/side-effects-doc` skill (`/workflow-doc` calls it for PubSub subscribers).

**`DOMAINS.md`** (repo root) — where each area of the code is meant to live. Update it when you:

- create or change **3+ files that share one idea no existing domain covers** → add a row under
  "Candidates under observation": name, evidence, location(s), PR number + ticket.
- grow an area that's **already a candidate** → update its row; don't add a second one.
- **move code** into or out of a domain → update its "Current locations" table.

Before creating files, check the placement rules: new code for a locked-in domain goes in the
target package (Widget → `internal/webchatwidget/`, AI → `internal/conversationai/`,
Integrations → `internal/integrations/`); code that only exists for one outside product or
channel goes in `internal/integrations/`; a bug fix doesn't also move files.

**`WORKFLOW.md`** (next to `workflows/`, PubSub handlers, EventBroker subscribers) — update it when
you add one or change what it does, expects, or how it fails.

**Every claim in these docs has to be true in the code, not just written.** Updating the doc is
not enough: read each sentence about behaviour ("retried for up to an hour", "logged if it gives
up", "the run still completes", "a repeat isn't sent twice") and find the line, option or test
that makes it true. On PR #3036 WORKFLOW.md said the CRM step was "logged if it gives up" while
its activity options had unlimited attempts and no time limit, so it never gave up; a reviewer
caught the mismatch. If you can't point at the code, fix the code or fix the sentence.

**One fact per bullet in all three docs.** Write a short headline bullet (who writes, and how),
then one sub-bullet per rule: the human-wins skip, the `none` rule, what happens on failure, what
the write triggers. Readers come to these docs with one question, so a five-fact paragraph makes
them read all of it to find their answer.

```markdown
- `spam.Service.AnalyzeMessages` (TIF-537) saves one row per analysed sender via `Upsert` with `SetAutomatedClassification`
  - Skips a sender whose current row has `classification_source = human`
  - A failed save is logged and skipped, not retried in place
  - Nothing is triggered by the write itself (no secondary index yet)
```

### 7j. Check Bot Review Comments Before Acting on Them

A bot comment is a claim. Before changing code for it, run the tool it's talking about
(`goimports -l`, the linter, the test) or read the code it points at. On PR #2814 the bot's
"import out of order" was wrong — moving the line would have broken the order. If it's wrong,
reply with the proof in one line and leave the code alone.

### 7k. Decide Which File the Code Goes In

Decide this before writing, not after review. Brad's #2819 comment was that
`service_classification_test.go` got split out while the ~90 lines it tests stayed in a 369-line
`service.go`.

Make a new `<concern>.go` (with its own `<concern>_test.go`) when **any** of these hold:

- **You're writing a separate test file for it.** Tests and code pair up one to one. A
  `service_classification_test.go` means a `classification.go`.
- **You already split out a concern like it in this change** (`direction.go` + `direction_test.go`).
  The next concern of the same size gets the same treatment.
- **The file would pass ~300 lines and you're adding 3+ functions that only call each other** for
  one job: saving results, parsing a payload, building a request.

Keep it in the existing file when:

- it's one or two small functions. A 20-line file is harder to find, not easier;
- it's the type's main flow (constructor, exported entry point). That stays in `service.go`;
- it's a bug fix. A fix doesn't also move files.

Name the file for the job (`classification.go`, `direction.go`), never `helpers.go` / `utils.go`.
Check the placement rules in `DOMAINS.md` (7i) for which *package* it belongs in.

### 7l. Don't Repeat the Package Name in Go Names

The package name is part of every call, so read each exported name as the caller writes it.
`classificationrepository.ErrHumanClassificationExists` and
`classificationrepository.AutomatedClassification` both say "classification" twice. Use
`ErrHumanExists`, `ErrExists`, `Automated` (or `ScanAnswer`).

- Write out `<package>.<Name>` for every new exported name. A word in both halves is a repeat to cut.
- Stop before the name gets unclear or clashes with another name in the package (`Err` alone is
  too short).
- Get it right in the first PR. Renaming after other packages call it costs much more.

### 7m. Interfaces Between Packages Offer Domain Actions

When one package calls another through an interface, the interface names **what the caller
wants done**, not the other package's storage tools.

- Wrong (#2819): `ClassificationWriter` passed through the repository's `Upsert(key, MutateFunc)`.
  So the spam package called `classificationrepository.SetAutomatedClassification()` itself and
  switched on the repository's sentinel errors.
- Right (the sibling two lines above it): `LookupRepository` with `QueryByConversationID`,
  `UpdateEntries`.
- Do: `SaveAutomated(ctx, answer)`, `SaveNoneIfUnclassified(ctx, answer)`. The `Upsert` +
  `MutateFunc` + "a human already answered" error handling all live inside the repository.
- The tell: an interface parameter that is a `MutateFunc`, transaction callback or raw key, or a
  caller that imports the repository for its helpers or errors rather than its types.
- Why: a change to how rows are saved stays inside the repository instead of reaching every
  caller, and the mock just returns a result instead of copying storage behaviour.

### 7n. Order the Steps by What Must Never Be Left Half-Done

When code does an important state change (turn the AI off, lock, mark, charge) **and** calls
something outside (send a notification, sync a CRM), decide the order on purpose.

- **Do the safety step first, then the best-effort outside steps.** For each pair of steps ask:
  "if the second fails after the first worked, what does the user see?" Pick the order where
  that answer is harmless.
- **Don't make the important step wait on an outside call that can keep failing.** On PR #3036
  the first version notified the business *before* turning the AI off, because the Pub/Sub
  handler's "already done" guard would have skipped the notification on retry otherwise. Result:
  while sends failed, the AI stayed on for up to 15 minutes, could hand off again, and the code
  needed a Redis "already sent" marker. Hannah asked for the order to be flipped.
- **If the steps need their own retries, use a Temporal workflow.** The handler starts it, keyed
  by the event's ID, and acks. Each step is its own activity (one write per activity), so the
  safety step finishes first and the outside call retries on its own without holding it back.
- Write the order and the reason in `WORKFLOW.md` (Design Decisions).

### 7o. Walk the Repeat Cases Before You Hand Off

Event-driven code (Pub/Sub handlers, EventBroker subscribers, workflows) runs more than once.
Write down what happens in each case, and put the answers in `WORKFLOW.md` (Capabilities) and the
PR body:

1. **The first time.**
2. **The same event delivered again** (Pub/Sub redelivers; a workflow start is retried).
3. **A second, different event of the same kind** (a second handoff on the same chat).
4. **Two arriving at once** (both pass the guard before either one's write lands).
5. **After the state is reset** (staff turn the AI back on, a record is undeleted).

For each, say what the idempotency key (workflow ID, Redis key, marketplace hash) covers and what
it doesn't. On PR #3036 reviewers asked exactly these: "could these skip reasons apply to the
second or third handoff?" and "the workflow ID includes the message ID, so does a second message
create a new workflow?"

### 7p. Know How the Other Service Behaves Before You Rely On It

Before calling another service, read its code (`gh search code "<log line or function>" --owner
vendasta`, then read the handler). Find out:

- **What it does with a duplicate.** What does it key on, over what window, and what does it
  return? On PR #3036 marketplace (developer-central `generate_unique_activity_id`) hashed the
  activity's title, content, link, `template_data` and the current hour, and answered a duplicate
  with a normal 200. So a second handoff on the same chat was silently dropped while our code
  ticked `success`. The fix was a unique value (the handoff message ID) in `template_data`.
- **Every error type it can return**, including the SDK's own checks that fail *before* any
  network call. The marketplace SDK's `Activity.Validate()` returns `FailedPrecondition` for a
  missing title or account; our first rejection check didn't know about it.
- **Any registration or setup it needs** (a Developer Central activity type, a flag, a template),
  in every environment.
- **Never count "sent" or "success" when the other side can drop the call without telling you.**

Put the error types, and what the code does for each, in `WORKFLOW.md` (Failure Modes).

### 7q. Temporal: Decide Retries and Time Limits Per Step

Read the repo's retry policy first. In `conversation`, `CLAUDE.md` points at `vendasta/sms`
`docs/temporal-retry-policy.md`: non-retryable means "safe to ignore, nobody needs to look", and
the alert fires on the 11th retry.

- **Sort every error each activity can return into one of three groups**, instead of
  blanket-retrying or blanket-stopping:
  - **A person has to fix it** (a refusal from a provider, bad setup, a bug in what we built):
    keep retrying, so the retries reach attempt 11 and the alert fires.
  - **Safe to ignore** (the record was deleted, there's nobody left to notify): stop at once,
    return `nil`, and log why at info level.
  - **Already done** (the other side has it): treat as success.
- **Check the defaults you inherit before claiming a step "gives up".** gosdks
  `NewActivityOptions` means unlimited attempts, **no** `ScheduleToCloseTimeout` and a
  `MaximumInterval` of an hour. A "best-effort" step with those never gives up: it retries until
  the workflow timeout, and the run ends *timed out* instead of logging and completing (PR #3036,
  the CRM step).
- **Every best-effort activity gets its own `ScheduleToCloseTimeout`**, and a `MaximumInterval`
  small enough that attempt 11 lands inside that window (a minute apart reaches it in about 7
  minutes).
- **The workflow's own timeout bounds the steps that must not give up** (the saves), because once
  the Pub/Sub message is acked nothing else retries them.
- **Testing gotcha:** Temporal's test environment turns `MaximumAttempts: 0` into 10
  (`defaultMaximumAttemptsForUnitTest`), so a workflow-env test can't prove a time limit. Assert
  the activity options directly, and check the test fails when the limit is removed (7x).

### 7r. Show People the Filled-In Data, Not the Raw Row

Before using a field for anything a person sees (a notification title, an email, the UI), check
where the real value lives.

- In `conversation`, a Customer participant's `ParticipantV2` row keeps **no** name, email or
  phone; they live on the CRM contact. A staff member's name and photo come from IAM. Raw
  `participantService.Get` / `GetMulti` give you empty strings. Use `GetWithHydratedInfo`,
  `GetMultiWithHydratedInfo` or `SetHydratedInfo` for anything shown to people.
- **Copy how the sibling feature gets the same field.** On PR #3036 the handoff title read the
  raw row and always said "Anonymous" for known contacts, while the Conversation Started
  notification next to it already used hydrated participants (`getHydratedParticipants`).
- Decide what happens when the lookup fails (retry vs fall back), and say it in the doc.

### 7s. Map Every Other Writer and Reader of the Data You Touch

Before writing to data other features also use (a CRM contact, conversation metadata, the AI
mode), grep for everything else that writes or reads it, and decide how your write changes their
outcome.

- On PR #3036 the handoff starts a CRM sync. Lead capture also creates the contact, and only
  sends "New Lead" when *its own* sync created it. If the handoff's sync wins, the rep gets
  "Conversation Update" instead. A reviewer asked "will this affect the ai-lead-capture workflow?"
- For a marker you set, check who reads it and whether anything ever resets it.
  `transferToAgent=true` is read by the galaxy Inbox and the web chat widget, and is never reset.
- Write the answer in `WORKFLOW.md` and the PR: "doesn't change X, because …" or "changes X in
  this case; acceptable because …".

### 7t. Every New Metric Says Who Watches It

A Datadog tick nobody watches does the same job as a log line.

- When you add one, add or link the monitor or dashboard that uses it **in the same PR**, and say
  what condition alerts (e.g. `failed` above N in 15 minutes).
- If there's no monitor yet, say in the PR why the tick is still worth having, or log instead.
  (Hannah on PR #3036.)

### 7u. No Ticket Keys in Code Comments, Logs or Docs

Say the rule in plain words instead: "only support web chats", not "(TIF-950)". A key tells a
reader nothing once the ticket closes, and people outside Jira can't follow it. On PR #3036 this
came up twice: first for the code comments and log text, then again for `WORKFLOW.md` (title,
Capabilities, Design Decisions).

Allowed, because they're the exceptions this skill already uses:

- a `CHANGELOG.md` line (7c);
- a to-do that points at the ticket that will do the work (7g);
- PR titles, PR bodies and commit messages;
- PR links like `conversation#3026`, which open on GitHub without Jira.

### 7v. The Proof Shows Everything the User Receives

- **Screenshot every output a person gets:** for a notification, the bell, the push *and* the
  email. On PR #3036 a reviewer had to ask for the email proof.
- **Look at the rendered output next to its sibling's.** The handoff email's grey box was empty
  because the activity had no `Content`, and the type fell back to NS's plain template. Nobody saw
  it until a demo screenshot was compared with the "New Lead" email.
- **Prove the repeat cases from 7o too** (a second handoff rings again), not just the first one.

### 7w. List the Steps Outside the Repo, and Check Prod Before Testing

A feature that crosses services is not live when the PR merges. In the PR body's rollout section,
list every step that happens somewhere else, then check each one's actual state before the first
prod test:

- **Registrations:** e.g. a Developer Central activity type, per environment. Without it,
  marketplace answers 400 "invalid for app VBC".
- **Flags:** created before the code that checks them is deployed. The partner service treats a
  missing flag as on for everyone.
- **Other services' releases:** e.g. NS. Merging an NS PR makes it live on demo, but on prod it
  only uploads a version with **0% traffic**. Someone has to release `ns-python3` in Mission
  Control. Check with
  `gcloud app versions list --project=vbc-prod --service=notification --hide-no-traffic`.
  On PR #3036 the first prod test sent nothing because this step was missing.
- **Delivering this repo's own build:** merging is not releasing (Mission Control "Deliver").

### 7x. Check Each New Test Can Fail

A test that passes with or without the fix proves nothing.

Following the `my-tdd` loop gets you most of this for free: each test already failed before its code
existed, and the test-first log shows how. Still run `my-tdd`'s break-it check at the end — a test can
fail first and still miss a `<` → `<=` slip on a bound added later.

- For each test that passed on its first run, and for each bound, break the code it protects on purpose (remove the fix, flip the condition,
  drop the field), run the test, see it fail, then restore.
- On PR #3036 a workflow-env row ("a CRM sync that keeps failing gives up and the run completes")
  passed even with the time limit removed, because Temporal's test env caps retries at 10 (7q). It
  was replaced by an options test that does fail without the fix.

### 8. Follow-up Tasks

Stop at the working tree: no `git commit`, no `git push`, no PR. Tell the user what changed and the
exact commands you would run. Jira follow-ups are drafted as text here, never created in Jira.

Document any remaining work:

```markdown
## Follow-up / Dev Notes
- [ ] Add integration tests
- [ ] Update API documentation
- [ ] Notify frontend team of new endpoint
- [ ] Consider caching for performance
```

---

## Task Type Templates

### Bug Fix Template

```markdown
## Task: [Bug title]
**Source:** [JIRA-XXX or dev notes]
**Severity:** [Critical/High/Medium/Low]

### Problem
[Current behavior description]

### Expected
[What should happen]

### Reproduction Steps
1. ...
2. ...

### Root Cause Analysis
[After investigation - why this happens]

### Fix
[Implementation approach]

### Verification
- [ ] Bug no longer reproduces
- [ ] Related functionality still works
- [ ] Tests added/updated
```

### New Feature Template

```markdown
## Task: [Feature title]
**Source:** [JIRA-XXX]
**Epic/Parent:** [If applicable]

### Goal
[High-level what we're building]

### Requirements
1. [Requirement 1]
2. [Requirement 2]

### Acceptance Criteria
- [ ] [Criterion 1]
- [ ] [Criterion 2]

### Technical Approach
[How we'll implement this]

### Files to Create/Modify
- ...

### Test Plan
- ...
```

---

## Quick Reference

### Before Implementation
```
1. Read the ticket/task fully
2. Identify affected files
3. Study existing patterns in those files
3a. Read the repo CLAUDE.md; list the docs/checkboxes this change sets off
3b. Find the most recent sibling that did the same thing; ship what it shipped
4. Clarify ambiguous requirements
```

### During Implementation
```
1. Follow existing code style exactly
2. Handle errors appropriately
3. Keep functions focused and small (~20 lines; extract named helpers per phase)
4. Test first (my-tdd skill): case plan -> one test -> see it fail -> least code -> next row.
   Cover the branchy orchestrator, not just the pure helpers
5. Name each test after the rule it enforces ("... because ..."); no comments in test files
6. At least 3 cases per function - green (works), red (fails), edge (boundary/empty/odd)
6a. Put a case exactly ON every bound (200 and 999), not just outside it (42 and 1000)
6b. Collapse same-shape cases into one it.each / table; 2 rows is still only 2 cases
7. Name every function and method verb-first (renderX / handleX / resolveX, never a bare noun)
8. Comments say why, not what - spell out house jargon, and name real grepable symbols
8a. Grep for an existing shared helper (validation, parsing, retry) before hand-rolling one;
    a list read by position (index 0 = real) lives once, next to its constants, with an order test
8b. Moved code keeps its why comments; a comment stating a guarantee needs a test or goes;
    say the limit ("renaming splits the time series"), not who depends on it ("monitors match")
9. Every log line says whether it matters (bug / normal teardown / unexpected), or is deleted
10. Touched a vendastaapis .proto? Bump <package>/vN/VERSION.md and add a short CHANGELOG.md entry
11. No enum value / constant / helper with zero callers; no comment promising a rule nothing enforces
12. New/changed VStore Kind: every desc claim backed by a key or index, PII tags, no name clash,
    model_test.go + SIDE-EFFECTS.md, boot checkbox in the PR body
13. New Kind / index / subscriber -> SIDE-EFFECTS.md. 3+ files on a new idea -> DOMAINS.md row.
    New or changed async code -> WORKFLOW.md
14. Verify bot review claims (run the tool) before changing code for them
15. Own test file -> own production file. 3+ functions on one job in a ~300-line file -> new
    <concern>.go named for the job (never helpers.go). Match any split you already made
16. Read every exported name as pkg.Name - cut the word that appears in both halves
17. Cross-package interfaces take domain values (SaveAutomated), never MutateFunc / raw keys;
    storage errors stay inside the repository
18. Comments never name another package's private method or "the one writer" - describe the
    thing's own contract. desc tags describe meaning, not a list of values
19. SIDE-EFFECTS / WORKFLOW / DOMAINS bullets: one headline + one sub-bullet per fact
```

### After Implementation
```
1. Run linter: check for issues
2. Run tests: verify nothing broke
3. Review your own changes
4. Document follow-up tasks
5. Hand-off ends with the my-tdd test-first log + break-it check results
```

---

## Integration with Jira

If a Jira link is provided, extract:
- **Summary** → Task title
- **Description** → Requirements context
- **Acceptance Criteria** → Implementation checklist
- **Labels/Components** → Affected areas
- **Linked Issues** → Related context

Use the Jira MCP tool if available:
```
CallMcpTool: user-jira → getIssue
```

---

## Example Prompts

**From Jira ticket:**
> Implement JIRA-1234: Add email verification endpoint

**From dev notes:**
> Fix: Password reset tokens always rejected even when valid.
> Files: authController.js, authService.js
> Expected: Valid tokens should allow password reset

**Quick task:**
> Add a new GET /api/users/:id endpoint that returns user profile data
