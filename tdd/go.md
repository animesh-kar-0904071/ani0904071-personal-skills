# TDD in Go services (conversation, sms, voice, ai-assistants, …)

Read the repo's `CLAUDE.md` for its exact test command first — some repos need `-mod=vendor`,
some need `TEST_MYSQL_DSN` or a Firestore emulator. The commands below are the conversation shape.

## Run one case, then the package

```bash
# one row of a table test: t.Run names have spaces turned into underscores
go test -mod=vendor ./internal/widget/service/ -run 'Test_Update/empty_widget_ID_is_refused' -count=1 -v

# the whole package after the row passes
go test -mod=vendor ./internal/widget/service/... -count=1
```

- `-count=1` stops Go from serving a cached "ok". A cached pass is not a run.
- Spaces in a `t.Run` name become `_`; hyphens, dots and `+` stay.
- `-run` is a regex, matched anywhere in the name. `one_byte` can match two rows, and a name with
  `(600KB)` typed as-is matches **nothing**, while Go still prints `ok`. That looks exactly like
  "passed first". Anchor and escape: `-run '^Test_validateMediaSize$/^exactly_600KB_\(cap\)'`.
- With `-v`, check your row's own `--- FAIL` / `--- PASS` line is there. No line = the pattern
  matched nothing.

## Getting to an assertion failure, not a compile error

Go won't run a test that calls a function that doesn't exist yet. Add the signature with a body
that returns zero values, so the first failure is your assertion:

```go
func (s *Service) resolveSubaccountSID(ctx context.Context, accountID string) (string, error) {
	return "", nil
}
```

Now the green row fails with `expected "AC123", got ""` — that's a real "fails first". A
`return "", errors.New("not implemented")` stub is worse: it makes red rows pass for the wrong reason.

## Table shape

Follow the table that already exists in the package (`internal/widget/service/service_test.go`
uses `deps` + `setupMocks func(d deps)` + `assertions func(t, got, err)`). If the package has none,
use:

```go
func Test_resolveSubaccountSID(t *testing.T) {
	type deps struct{ twilio *mocks.MockTwilioClient }
	cases := []struct {
		name       string
		accountID  string
		setupMocks func(d deps)
		wantSID    string
		wantErr    error
	}{
		{name: "stored SID is returned without calling Twilio because the row is the source of truth", …},
		{name: "Twilio lookup error is returned wrapped because the caller retries on it", …},
		{name: "empty account ID is refused before any lookup because it would match every row", …},
	}
	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) { … })
	}
}
```

You add **one row at a time** to this table and run it before adding the next.

## Assertions that name the rule

- `require.NoError(t, err)` when the rest of the test is meaningless after an error;
  `assert` for the checks after it.
- Add a message when the bare diff wouldn't say what broke:
  `assert.ErrorIs(t, err, ErrEmptyAccountID, "empty ID must be refused before the Twilio lookup")`.
- For wrapped errors use `assert.ErrorIs` / `errors.As`, never string matching on `err.Error()`
  alone.
- A "returned wrapped" red row needs two checks: `assert.ErrorIs(t, err, errUpload)` **and**
  `assert.NotEqual(t, errUpload, err)` (or `assert.ErrorContains(t, err, "upload media")` for the
  wrap's prefix). `ErrorIs` alone passes when the error comes back bare, so the "dropped the wrap"
  slip gets through.

## Mocks (mostly gomock via mockgen; a few mockery)

- Regenerate with `go generate ./<pkg>/...`. Most mocks are `//go:generate mockgen` (gomock);
  `mockery` only covers the few interfaces in `.mockery.yaml`. Generated mocks skip the loop.
- Pin the argument that matters:
  `d.twilio.EXPECT().Lookup(gomock.Any(), "AG-123").Return(…)` (`mock.Anything` in mockery mocks).
  `gomock.Any()` on the account ID lets the "wrong argument passed" slip through.
- "Must not be called" edge rows: set no expectation. With both gomock (`gomock.NewController(t)`)
  and mockery (`NewMockX(t)`), an unexpected call fails the test.
- A hand-written fake (a struct that records its calls) works too, for a small interface with no
  generated mock: `setupMocks` sets its return values, and "must not be called" is
  `assert.Empty(t, fake.calls, "empty recipient must be refused before upload")`.

## Things that look tested but can't fail

- **Temporal test env turns `MaximumAttempts: 0` into 10**, so a workflow-env test can't prove a
  retry limit or a time limit. Test the activity options value instead.
- **Time**: inject a clock (`func() time.Time`) — a test using `time.Now()` around a cut-off is
  flaky, and its "on the boundary" row can't be written.
- **CloudSQL tests skip locally** without `TEST_MYSQL_DSN`. A skipped test did not fail first — say
  so in the log rather than marking it done.
- `_ = json.Unmarshal(…)` in the code under test means the red row "bad payload" can't be written —
  fix the code to return/log the error (CLAUDE.md JSON rule), then the row works.

## PR review (Go)

- Run the package with the PR's tests: `go test -mod=vendor ./<pkg>/... -count=1`.
- A workflow test that claims to prove retries or time limits → check it against the Temporal
  `MaximumAttempts` note above.
