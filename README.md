# Personal Claude Code Skills

These are the skills I use with [Claude Code](https://claude.com/claude-code). They exist because
I kept doing the same things by hand — reading a Jira ticket, pulling logs, spinning up a worktree,
writing the same weekly update — and none of it needed my full attention.

Each skill is a written-down version of how *I* want a job done, so I don't have to explain it again
every session. A lot of them carry review feedback I've been given over the years: naming rules,
test-coverage expectations, changelog habits. That feedback used to live in my head and get applied
unevenly. Now it's in the skill, and it gets applied every time.

This is my ongoing move from doing repetitive work to describing it once and checking the result.

## How a skill works

A skill is a folder with a `SKILL.md` inside. The file has a short description at the top saying
when to use it, and then the steps. Claude reads the description, decides the skill fits what I
asked for, and follows the steps. Some skills carry extra files — examples, templates, or a Python
script — that the main file points at.

To use these, copy the folders into `~/.claude/skills/`.

## What each skill does

### `code-implementation`
Turns a ticket or a set of dev notes into actual code. It gathers context first, pulls the real
requirements out of the description, finds the existing patterns in the codebase, and then writes
code that matches them instead of inventing a new style. Carries my standards as a checklist —
small functions, verb-first names, three-plus tests per function, short doc comments, no swallowed
parse errors. Ships with `examples.md` and `templates.md`.

### `pr-review`
Reviews a pull request. Checks out the branch, reads the diff, and gives feedback on correctness,
conventions, and things worth simplifying. The comment style is deliberate: what's wrong → what
actually breaks for a user → what to do instead. No jargon, no severity labels, no pattern names.

### `tdd`
Test-first loop for Go services and Angular. Write one failing test, check it fails for the right
reason, write the least code that makes it pass, then repeat for the next case — always covering a
normal path, a failure path and an odd input. Ships with `go.md` and `galaxy-angular.md` for the
test setup in each language.

### `jira-context`
Pulls everything attached to a Jira issue in one go — the description, every comment, screenshots,
and any files hanging off it. I use it before touching code so I'm not working from a one-line
summary. Uses a small Python script and needs Atlassian credentials set as environment variables.

### `gconsole-logs`
Takes one or more Google Cloud logging URLs, downloads what's behind them, and reads through the
results. Built for the moment someone drops three console links in a thread and asks what happened.

### `tse-log-triage`
The wider version of log work: given logs, an error message, or just an ID, it figures out what
went wrong, reads the relevant service code, and suggests a sharper log filter to narrow things
down. Comes with a `reference.md` of log fields and query shapes I always forget.

### `worktree-create`
Sets up git worktrees for a ticket so I can work on several repos side by side without stashing or
switching branches. One command, consistent folder layout, branch already named after the ticket.

### `worktree-close`
The cleanup half. Removes the worktrees for a finished ticket, tidies up the leftover git metadata,
and deletes the branches whose pull requests have already merged. Stops old workspaces piling up.

### `sync-pristine`
Pulls the latest master into every repo in my local mirror, in one pass. I run it in the morning so
that whatever I branch from that day isn't days behind.

### `lattice-update`
Writes my weekly update. It looks at what I actually shipped and reviewed over a date range, pairs
that with the tickets I worked on and any notes I add by hand, and drafts the wins, priorities, and
blockers. Beats trying to remember on a Friday afternoon what I did on Monday.

## A note on what's in here

These are written for the way I work — my folder layout, my repos, my employer's conventions. They
are useful as a *shape* to copy rather than something to drop in and run unchanged. There are no
credentials or API keys anywhere in this repo; where a skill needs a token, it reads it from an
environment variable.
