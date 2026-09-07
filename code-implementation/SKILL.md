---
name: code-implementation
description: >-
  Implement code changes for bugs, features, or tasks from Jira tickets or dev notes.
  Use when the user asks to implement a feature, fix a bug, build something from a ticket,
  or pastes a Jira link/description. Guides structured implementation with context gathering,
  requirements extraction, and pattern-following code generation.
---

# Code Implementation

Guides structured code implementation for bugs, new features, or tasks from Jira tickets or dev notes.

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

### 8. Follow-up Tasks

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
4. Clarify ambiguous requirements
```

### During Implementation
```
1. Follow existing code style exactly
2. Handle errors appropriately
3. Keep functions focused and small (~20 lines; extract named helpers per phase)
4. Add tests alongside code - cover the branchy orchestrator, not just the pure helpers
5. Name each test after the rule it enforces ("... because ..."); no comments in test files
6. Name every function and method verb-first (renderX / handleX / resolveX, never a bare noun)
7. Touched a vendastaapis .proto? Bump <package>/vN/VERSION.md and add a short CHANGELOG.md entry
```

### After Implementation
```
1. Run linter: check for issues
2. Run tests: verify nothing broke
3. Review your own changes
4. Document follow-up tasks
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
