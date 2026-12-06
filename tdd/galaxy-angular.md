# TDD in Galaxy (Angular, Jest + TestBed)

Read `frontEnd/galaxy/CLAUDE.md` and `frontEnd/galaxy/.claude/skills/` first (e.g. the `i18n` skill
bans `instant()`). Galaxy tests use **Jest 30 with plain Angular `TestBed`** (no Spectator); spec
files sit next to the source as `*.spec.ts`.

## Run one case, then the spec file

Use **Node 22** (`nvm use 22`). On Node 20 every run fails with `'ts-node' is required`, which is
a tooling error, not a "fails first".

```bash
# one case: use --testNamePattern (nx swallows -t, and then every test in the file runs)
npx nx test <project> --testPathPatterns=inbox-top-bar.component.spec.ts \
  --testNamePattern='spam button is hidden because the user cannot mark spam' \
  --runInBand --passWithNoTests=false --skip-nx-cache

# the whole spec file after the case passes
npx nx test <project> --testPathPatterns=inbox-top-bar.component.spec.ts \
  --runInBand --passWithNoTests=false --skip-nx-cache
```

- The flag is **plural**: `--testPathPatterns`. Jest 30 silently ignores `--testPathPattern` and
  runs the whole project, which won't fit in memory for business-center-client.
- `--passWithNoTests=false` only catches a wrong *file* pattern. A typo in `--testNamePattern`
  still "succeeds" with every test skipped. Check the summary says `1 failed` or `1 passed`, not
  `skipped`.
- `--skip-nx-cache`: nx caches test results, and a cached pass is not a run (same as Go's `-count=1`).
- One nx process at a time.

## Pick the cheapest seam

- **Logic with no Angular in it** (mapping, filters, validation, limits) → its own `*.ts` file with
  no Angular imports, tested as plain functions. No TestBed, sub-second runs, so the loop stays fast.
  Do this split first, then run the loop on the function.
- **Service** logic → test the service with its API client mocked.
- **Component** → only for what the user sees or clicks: what renders, what's disabled, what gets
  emitted. Children you don't assert on are swapped with `TestBed.overrideComponent`.

## Getting to an assertion failure

TypeScript won't compile a spec that calls a missing method, and that's a compile error, not a
"fails first". Add the method/input/output with an empty body or a default value first:

```ts
canMarkSpam = computed(() => false);
```

The stub returns the "nothing happens" value, so the green row ("button shows") fails on its
assertion. A stub that returns the right answer makes the green row pass before any code exists.

## Table shape

```ts
it.each([
  { name: 'spam button shows because the user has the inbox permission', canMark: true, expected: 1 },
  { name: 'spam button is hidden because the user cannot mark spam', canMark: false, expected: 0 },
  { name: 'spam button is hidden while permissions load because a click would fail', canMark: undefined, expected: 0 },
])('$name', async ({ canMark, expected }) => { … });
```

Add one object at a time and run it before adding the next.

## Query like a user

- Galaxy's pattern is `within` from `@testing-library/dom` on the fixture (see
  `libs/config-manager/.../config-source/source.component.spec.ts`):
  `within(fixture.nativeElement as HTMLElement).getByRole('button', { name: /mark as spam/i })`,
  or `getByLabelText` — not `By.css('.spam-btn')` or `data-testid`. Tests tied to CSS classes
  break on a restyle and pass when the button is there but unlabeled.
- `queryByRole(...)` + `toBeNull()` for "is not shown" rows.
- Assert what the user gets (rendered text, disabled state, emitted value), not that an internal
  method was called.

## Mocks

- Give every `jest.mock()` a factory — without one Jest loads the real module to build the automock.
- Mock the API/SDK service (`*ApiService`, proto SDK clients), not the component's own methods.
  Return a full response object, not `{}` — a half-filled response hides "field missing" bugs.
- Check the arguments on the call that matters:
  `expect(api.setSpamStatus).toHaveBeenCalledWith({ conversationId: 'C-1', isSpam: true })`.
  For "must not call" edge rows: `expect(api.setSpamStatus).not.toHaveBeenCalled()`.
- Time: `jest.useFakeTimers()` + `jest.advanceTimersByTime(...)` (or `fakeAsync`/`tick`), so the
  debounce/timeout row can sit exactly on the limit (299ms vs 300ms).

## Signals and observables

- After changing an input signal or `fixture.componentRef.setInput(...)`, call
  `fixture.detectChanges()` (or `await fixture.whenStable()`) before asserting, or the case passes
  or fails on stale DOM.
- Red rows for observables: make the mock return `throwError(() => new Error('boom'))` and assert
  what the user sees (snackbar, error state), not just that `catchError` ran.

## PR review (Galaxy)

- Run the changed spec files with the command above (Node 22, `--skip-nx-cache`). Guards worth
  breaking: `@if (...)` in the template, a `disabled` binding, a filter or `computed`.
- Queries by CSS class / `data-testid` where a role or label exists → 🟢 or 🟡 depending on whether
  the test would pass with the feature broken.
- Pure logic tested through a full component TestBed → 🟡 with the file to move it into (slow specs
  is a real cost here, see galaxy `CLAUDE.md` "Fast specs").
