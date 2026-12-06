---
name: worktree-close
description: Close out a Jira ticket workspace — remove its git worktrees from ~/Documents/dev-workspace/<repo>/<TICKET[_desc]>/, prune stale worktree metadata, and delete the ticket's branches in pristine if their PR is merged. Use when finished with a ticket, or when the user says "close worktree", "clean up TIF-123", "remove the worktree for BREW-1234", or "delete the merged branches".
allowed-tools: Bash Read Glob
argument-hint: <TICKET-KEY> [repo...]
---

# Close Worktrees for a Jira Ticket

Tear down the isolated worktrees created by `/worktree-create` and delete the
branches behind them **only if their PR has been merged**. This is the inverse
of `worktree-create`, and uses the same layout.

> **Git: no commits, no pushes.** This skill never runs `git commit`, `git push`, `gh pr create`,
> `gh pr merge`, or anything that rewrites history (`--amend`, rebase, force-push). Leave the changes
> in the working tree and give the user the exact commands to run. Only do one of these if the user
> asks for that exact action in their current message — approval from earlier doesn't carry over.

## Why deleting the folder by hand isn't enough

A worktree is just a linked working directory pointing back to the **one** repo
under `~/Documents/pristine/.../<repo>/.git`. Branches live in that shared repo,
not in the worktree folder. So `rm -rf`-ing the folder leaves two things behind:

1. **Stale worktree metadata** in `.git/worktrees/<name>` → cleaned with `git worktree prune`.
2. **The branch ref** itself → still shows in `git branch` until `git branch -D` deletes it.

This skill always does both.

## Layout (must match worktree-create)

- **Source (pristine)**: `~/Documents/pristine/frontEnd/<repo>` or `~/Documents/pristine/backEnd/<repo>` — NEVER modify the working tree/HEAD here; only `worktree`/`branch`/`fetch` operations.
- **Worktrees**: `~/Documents/dev-workspace/<repo>/<TICKET[_desc]>/`
  - `galaxy` → `frontEnd/galaxy`; everything else → `backEnd/<repo>`.
  - Folder names may carry a descriptor: `TIF-33_pdf-sms`, `TIF-11-image-sharing`. Match `<TICKET>` exactly or `<TICKET>` followed by `_`/`-` and a suffix.

## Where to run it

Doesn't matter — every command uses absolute paths (`git -C "$SRC" …`, `$HOME/…`),
so the current working directory is irrelevant. Do **not** `cd` into pristine or
into a worktree first; in particular never run this from inside a worktree that
is about to be removed.

## Inputs

1. **Ticket key** (required) — e.g. `TIF-33`. Case-sensitive, as typed.
2. **Repos** (optional) — short names to limit the cleanup to (`/worktree-close TIF-33 galaxy sms`).
   - If the user **lists repos**, act only on those.
   - If the user **omits repos**, discover every repo under `~/Documents/dev-workspace/` with a folder matching the ticket, **show that list to the user, and ask which ones to close** (default: all). Do not remove anything until they confirm.

## Workflow

Treat each worktree independently — one failure must not block the others.
Collect results and summarise at the end.

### 1. Discover the ticket's worktrees

For each repo dir under `~/Documents/dev-workspace/` (or only the repos the user
named), find folders matching the ticket:

```bash
TICKET="TIF-33"                       # as the user typed it
WS="$HOME/Documents/dev-workspace"
PRISTINE="$HOME/Documents/pristine"

# folders named exactly $TICKET or $TICKET[_-]<desc>
find "$WS" -mindepth 2 -maxdepth 2 -type d \
  \( -name "$TICKET" -o -name "${TICKET}_*" -o -name "${TICKET}-*" \) 2>/dev/null
```

Each hit is a `DEST` like `~/Documents/dev-workspace/galaxy/TIF-33_pdf-sms`; its
repo short-name is the parent dir name (`galaxy`). If nothing matches, tell the
user and stop — there is nothing to close.

**Then put the user in control of the selection:**

- For every match, show: repo short-name, folder path, the branch it's on
  (`git -C "$DEST" rev-parse --abbrev-ref HEAD`), and whether a merged PR exists.
- If the user named specific repos in the input, narrow the list to those and proceed.
- Otherwise present the full list and **ask which repos to close** (offer "all" as
  the default). Wait for their answer — remove nothing until they pick.

Only the repos the user confirms move on to steps 2–6.

### 2. Resolve the pristine source and the real branch name

The branch is **not** always the ticket key — read it from the worktree itself
(while it still exists). The repo short-name is the parent dir of `DEST`.

```bash
REPO=$(basename "$(dirname "$DEST")")
if [ -d "$PRISTINE/frontEnd/$REPO/.git" ]; then SRC="$PRISTINE/frontEnd/$REPO"
elif [ -d "$PRISTINE/backEnd/$REPO/.git" ]; then SRC="$PRISTINE/backEnd/$REPO"
else echo "✗ no pristine repo for $REPO — skipping"; fi

BR=$(git -C "$DEST" rev-parse --abbrev-ref HEAD 2>/dev/null)   # the actual branch
```

If the folder was already deleted by hand (so `DEST` has no git), fall back to
reading the branch from `git -C "$SRC" worktree list --porcelain` for that path.

### 3. Guard against losing work

Before removing anything, check the worktree for uncommitted or unpushed work:

```bash
git -C "$DEST" status --porcelain                       # uncommitted?
git -C "$SRC" fetch --quiet origin
git -C "$DEST" log --oneline "@{upstream}..HEAD" 2>/dev/null \
  || git -C "$DEST" log --oneline "origin/master..HEAD" 2>/dev/null   # unpushed?
```

If either is non-empty, **WARN the user**, list exactly what would be lost, and
get confirmation before continuing. Do not auto-stash or auto-push.

### 4. Remove the worktree and prune

```bash
git -C "$SRC" worktree remove "$DEST"      # add --force ONLY after user confirms (dirty tree)
git -C "$SRC" worktree prune               # clear stale metadata (covers hand-deleted folders too)
```

### 5. Delete the branch only if its PR is merged

Determine merged-ness two ways and delete if **either** says merged (galaxy and
most repos squash-merge, which `git branch -d` cannot detect on its own):

```bash
DEFAULT=master
git -C "$SRC" show-ref --verify --quiet refs/remotes/origin/master || DEFAULT=main

MERGED=no
# (a) squash/normal merge via GitHub PR (run from $SRC so gh detects the repo)
if [ -n "$(cd "$SRC" && gh pr list --head "$BR" --state merged --json number --jq '.[].number' 2>/dev/null)" ]; then
  MERGED=yes
fi
# (b) true ancestor merge into the default branch
if git -C "$SRC" branch --merged "origin/$DEFAULT" | grep -qx "  $BR"; then
  MERGED=yes
fi

if [ "$MERGED" = yes ]; then
  git -C "$SRC" branch -D "$BR" && echo "✓ deleted merged branch $BR"
else
  echo "• kept $BR — no merged PR found and not merged into origin/$DEFAULT"
fi
```

- Never delete a branch that is still checked out in another live worktree — `git worktree remove` must have run first (it has, in step 4).
- Never delete `master`/`main`, or the branch the pristine checkout itself is on.
- If `gh` is unavailable or unauthenticated, fall back to (b) only and tell the user squash-merged branches couldn't be verified.

### 6. Remove the empty ticket folder shells

After removing all worktrees for the ticket, drop the now-empty `DEST` folders if
git left anything behind, but never delete a non-empty/unexpected directory:

```bash
rmdir "$DEST" 2>/dev/null || true
```

## Report

Summarise:

- Worktrees removed (path + repo).
- Branches deleted (merged) vs. kept (not merged — name the open/unmerged ones so the user can decide).
- Any worktrees skipped + why (work would be lost, pristine missing, etc.).
- Anything pruned for folders that had already been hand-deleted.

## Rules

- **ALWAYS** check for uncommitted/unpushed work before removing a worktree.
- **ALWAYS** run `git worktree prune` so hand-deleted folders stop lingering.
- **ONLY** delete a branch when a merged PR exists or it's merged into the default branch. When unsure, keep it and report.
- **NEVER** use `worktree remove --force` or `branch -D` on unmerged work without explicit user confirmation.
- **NEVER** modify the pristine working tree/HEAD beyond `worktree`, `branch`, and `fetch`.
- Process repos independently; one failure doesn't abort the rest.
- Treat the ticket key case-sensitively as the user typed it.
