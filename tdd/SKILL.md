---
name: my-tdd
description: >-
  Test-first loop for Go services and Galaxy Angular: write one failing test, watch it fail for the
  right reason, write the least code that passes, repeat case by case (green, red, edge). Use when the
  user says "tdd", "test first", "red-green", when /my-code-implementation reaches its code+tests steps,
  and when /my-pr-review checks whether the new tests can actually fail.
---

# Test-First (TDD)

Built from obra/superpowers `test-driven-development` and aihero.dev `/tdd`, cut down to how we
work: **every function gets green, red and edge cases, and every case is written before the code
that makes it pass.** The case rules themselves (3+ per function, cases on the boundary, tables,
"because" names, no comments in tests) live in `~/.claude/CLAUDE.md`. This skill is the order you
apply them in. There is no separate tidy-up phase; the size and naming rules in CLAUDE.md cover it.

Stack details: `go.md` (Go services) and `galaxy-angular.md` (Galaxy, Jest + TestBed), next to this file.

## Two words that mean different things

- **Case kind**: green (works as intended), red (error / refusal / guard stops it), edge (boundary,
  empty, nil, odd state). This is *what* a test covers.
- **Loop step**: *fails first*, then *passes*. This is *when* you write it.

A red case also goes through "fails first": you write the error-path test, watch it fail, then add
the error handling. In hand-offs say "the red case for X failed first with ...", never just "it's red".

## The one rule

**No production line without a test that failed first because that line was missing.**

If you wrote code before its test: copy it to the scratchpad, delete it from the file, write the
test, watch it fail, then put the code back. Don't keep it in place and write tests around it.
Tests written after the code pass on the first run, so they prove nothing about whether they can
catch a bug. (Never `git stash` or unstage for this; only remove code *you* wrote.)

**What the test needs just to compile is allowed first**: the function signature with a zero-value
body, new types, interfaces, struct fields and sentinel errors (`var ErrX = errors.New(...)`).
Their *behaviour* (any `if`, any call, any returned value other than zero) still waits for a test.

**Skips the loop** (no test needed first): generated code (mockgen/mockery mocks, proto output),
config and YAML, `en_devel.json` strings, plain wiring (route registration, DI providers,
`main.go`), and a throwaway spike the user asked for. If it has an `if` in it, it isn't wiring.

## Step 1: Pick where the tests go in, and plan the cases (before any test file)

1. **Test entry point**: start with the function that makes the decisions (the branchy
   orchestrator), not the easy leaf helper. Then plan rows for each helper you extract too
   (3+ each, per CLAUDE.md).
2. **Case plan**: one row per case, named the way the test will be named:

```markdown
## Case plan: `resolveSubaccountSID` (service.go)
| # | Kind  | Test name (… because …)                                                              | Should fail first with           |
|---|-------|---------------------------------------------------------------------------------------|----------------------------------|
| 1 | green | stored SID is returned without calling Twilio because the row is the source of truth  | got "", want "AC123"             |
| 2 | red   | Twilio lookup error is returned wrapped because the caller retries on it               | err nil, want wrapped lookup err |
| 3 | edge  | empty account ID is refused before any lookup because it would match every row        | lookup called once, want 0 calls |
```

3. For every bound in the requirements (`<= 200`, max 3 retries, 600KB), add rows **on** the bound
   (199/200/201 style), not only well outside it.
4. Standalone `/my-tdd`: show the plan and wait for an OK before writing tests. Inside
   `/my-code-implementation`: put the plan in the implementation plan; if that plan was already agreed,
   don't ask again. Running as a sub-agent with no user to ask: write the plan into the report and
   carry on.
5. A helper with its own bound or its own error path that the entry point can't reach (e.g. a
   negative size when the caller passes `len(x)`) gets its own table.

## Step 2: The loop, one case at a time

One test, then its code, then the next test. **Never write all the tests first and then all the
code.** The later tests end up shaped by guesses, and you lose the "watched it fail" proof for each.

Order: green row first (it proves the wiring end to end), then the red rows, then the edge rows.
Exception: when the stub's zero value already *is* the green answer (a validator that returns only
`error`, so `nil` means "accepted"), start with a red row. The green row will pass first; prove it
with a slip (below).

**Rows that pass first by design.** An accepted value sitting on a bound (exactly 600KB, exactly
1 byte) usually passes as soon as the "over the line" row's code exists. That's expected, not a
warning sign. Prove it straight away: apply the matching slip (`>` → `>=`), see that row fail,
undo, and log it as `passed first, proved by slip: > → >=`.

For each row:

1. **Name the break.** Before writing the test body, say what production change should make it
   fail: "drop the `if accountID == \"\"` guard", "return `nil` instead of the wrapped error". If you
   can't name one, the test checks nothing real.
2. **Write the test.** Expected values are typed by hand (literals, fixtures you checked). Never
   compute them by calling the code under test or copying its formula.
3. **Run just that test. It must fail, and fail on the assertion.** A compile error, a panic or a
   tooling error (wrong Node version, wrong pattern) is not "fails first". Add the signature with a
   body that returns zero values (see `go.md` / `galaxy-angular.md`) and run again until the failure
   is the one in your plan.
   - **It passed straight away?** Either the test doesn't touch what you think (fix the test), or the
     behaviour already exists. If it already exists, break the line it guards, see the test fail,
     undo, and put that break in the log. "It already worked" with no break shown doesn't count.
4. **Write the least code that passes it.** No extra options, no handling for cases that have no
   test yet. Those are the next rows. "Least" never means throwing an error away: return it, and
   let the red row check the wrapping.
5. **Run the whole package / spec file.** Earlier rows must still pass. Fix the code, not the test,
   unless the test was wrong. If so, say so in the log.
6. **Add the row to the test-first log. Paste the failure line exactly as the run printed it.**
   Never retype or reword it from memory. Every row needs its own run: either its pasted failure, or
   `passed first, proved by slip: …`. Adding a row in the same step as the previous row's code, or
   several rows at once, skips that proof.

## Step 3: Bug fixes start with the bug

Write a test that reproduces the reported behaviour and fails **on the current code**. That run is
the proof the bug is real and that the test can catch it. Then fix. Then add the red and edge rows
the fix touches.

## Step 4: Break-it check before handing off

Go over each finished function. For each realistic slip, at least one test must fail:

- `<` ↔ `<=`, `>` ↔ `>=` on every bound
- an `if` flipped or removed (guards, feature-flag checks, permission checks)
- an error swallowed: `return nil` instead of `return err`, a dropped `%w`
- an empty / zero result returned (`""`, `nil`, `[]`, `0`, `of([])`, `EMPTY`)
- a field not set, a call not made (the write, the publish, the emit)
- the wrong argument passed to a collaborator (wrong ID, wrong partner)

Actually apply at least the bound and guard slips: change the line, run, see it fail, undo.
A slip no test catches → add the missing row, and it goes through the loop like any other.

**A slip that breaks the build proves nothing.** Keep the code compiling (an import that's now
unused, a variable that's now unread), and check the run shows a failed test (`--- FAIL` in Go,
`1 failed` in Jest), not `[build failed]` or a TypeScript error.

## Mocks: only for what the code under test calls out to

- Mock what the code reaches out to: other services' clients, repository interfaces when testing
  the service layer, Temporal, Redis, time, randomness, HTTP. Interfaces the code takes in are fine
  to mock, even when they're declared in the same package.
- Don't mock or spy on the code under test's own functions or methods, and don't assert call counts
  on your own private helpers. Those tests break on every rename and pass when the logic is wrong.
- Pin the argument that matters (the ID, the partner, the payload), not "any". Return realistic,
  fully filled responses; a half-filled fake hides missing-field bugs.
- If the mock setup is bigger than the test, the function is doing too much. Split it (~20-line
  rule) rather than writing a bigger mock.

## Hand-off: the test-first log

End the implementation hand-off with this table, one row per test. It's the proof the loop was
followed, and the PR description's "how it was tested" section can be built from it.

```markdown
## Test-first log
| Test | Kind | Failed first with (pasted) | Passes after |
|------|------|----------------------------|--------------|
| empty account ID is refused before any lookup because … | edge | `lookup called 1 time, want 0` | guard in `resolveSubaccountSID` |
| … | red | … | … |

Break-it check: flipped `<=` on the 600KB cap → `TestValidateMedia/exactly_600KB…` failed ✔;
removed `%w` → `…wrapped…` failed ✔.
```

A test written after its code gets `written after the code` in the "Failed first with" cell, plus
the break that made it fail. Never leave the cell blank.

## /my-pr-review

The review checks live in my-pr-review's "Each new test can fail" section, plus the "PR review" part
of `go.md` / `galaxy-angular.md`. Whether the author worked test-first can't be seen from a diff
and is never a finding by itself.
