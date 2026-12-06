---
name: worktree-create
description: Create one or more git worktrees from pristine repos into ~/Documents/dev-workspace/<repo>/<TICKET[_desc]>/ for parallel work on a Jira ticket. Use when the user wants to start work on a ticket and asks for a worktree, or says things like "spin up a worktree", "create workspace for BREW-1234", or names a ticket plus one or more repos (sms, galaxy, conversation, etc.).
---

# Create Worktrees for a Jira Ticket

Creates isolated git worktrees off of pristine repos so the user can work on multiple tickets in parallel without disturbing the master checkout.

> **Git: no commits, no pushes.** This skill never runs `git commit`, `git push`, `gh pr create`,
> `gh pr merge`, or anything that rewrites history (`--amend`, rebase, force-push). Leave the changes
> in the working tree and give the user the exact commands to run. Only do one of these if the user
> asks for that exact action in their current message — approval from earlier doesn't carry over.

## Layout

- **Source (pristine)**: `~/Documents/pristine/backEnd/<repo>` and `~/Documents/pristine/frontEnd/<repo>`
- **Destination (workspace)**: `~/Documents/dev-workspace/<repo>/<TICKET[_desc]>/`
- **Repo short names** map to a parent dir:
  - `galaxy` → `frontEnd/galaxy`
  - everything else (`sms`, `conversation`, `facebook`, `email`, `ai-assistants`, `ai-assistants-config`, `configuration-management`, `mscli`, `vendastaapis`, `prompt-advisor-mcp`) → `backEnd/<repo>`
  - If the user names something not in pristine, list `~/Documents/pristine/backEnd` and `~/Documents/pristine/frontEnd` and ask them to pick.

Existing examples on this machine: `~/Documents/dev-workspace/sms/TIF-23_RegistrationFailingIOL/`, `~/Documents/dev-workspace/galaxy/TIF-11-image-sharing/`.

## Inputs

The user provides:

1. **Ticket key** (required) — e.g. `BREW-2457`. Optionally followed by a short descriptor: `BREW-2457 image-sharing` produces a folder named `BREW-2457_image-sharing`. Bare ticket → folder named `BREW-2457`.
2. **Repos** (required) — one or more short names, comma- or space-separated: `sms`, `sms,galaxy`, `sms galaxy conversation`. Each gets its own worktree under the same ticket folder name.
3. **Branch name** (optional) — if omitted, default to the ticket key (`BREW-2457`). Same branch name is used for every repo unless the user passes per-repo branches (rare; only handle this if explicitly asked).

If any required input is missing, ask once before doing anything destructive.

## Workflow

For **each** requested repo, run these steps in order. Treat repos independently — one failure shouldn't block the others. Collect results and summarise at the end.

### 1. Resolve the source repo path

```bash
REPO=<short-name>
if [ -d "$HOME/Documents/pristine/frontEnd/$REPO/.git" ]; then
  SRC="$HOME/Documents/pristine/frontEnd/$REPO"
elif [ -d "$HOME/Documents/pristine/backEnd/$REPO/.git" ]; then
  SRC="$HOME/Documents/pristine/backEnd/$REPO"
else
  echo "✗ no pristine repo named $REPO"
  # skip this one; continue to next
fi
```

### 2. Fetch origin in the pristine repo

```bash
git -C "$SRC" fetch --quiet origin || { echo "✗ fetch failed for $REPO"; }
```

If fetch fails, skip this repo and report it. Don't try to recover.

### 3. Determine the default branch

`master` if `refs/remotes/origin/master` exists, else `main`. If neither exists, skip and report.

### 4. Build destination path and verify it doesn't exist

```bash
FOLDER=<TICKET>[_<desc>]    # e.g. BREW-2457 or BREW-2457_image-sharing
DEST="$HOME/Documents/dev-workspace/$REPO/$FOLDER"
if [ -e "$DEST" ]; then
  echo "✗ $DEST already exists — skipping"
  # skip; do NOT overwrite
fi
mkdir -p "$HOME/Documents/dev-workspace/$REPO"
```

Never delete an existing destination. If it's there, report and move on — the user resolves it.

### 5. Create the worktree

Branch policy (user-supplied; new branch off origin/<default> if absent):

- Let `BR` be the user's branch name, or the ticket key if they didn't provide one.
- If `origin/$BR` already exists on the remote → check out the existing branch:
  ```bash
  git -C "$SRC" worktree add "$DEST" -B "$BR" --track "origin/$BR"
  ```
- Else if a local branch `$BR` already exists in the pristine repo (could be stale from a prior aborted attempt) → fail with a clear message; don't reuse it silently.
- Otherwise → create a fresh branch off the freshly-fetched default:
  ```bash
  git -C "$SRC" worktree add -b "$BR" "$DEST" "origin/$DEFAULT_BRANCH"
  ```

### 6. Confirm

After each worktree is created, print the destination path and the branch it's on. The user typically `cd`s into it next.

## Putting it together

A reasonable single-shot script for the common case (ticket + repo list + optional branch). Substitute the variables at the top:

```bash
TICKET="BREW-2457"           # required
DESC=""                      # optional; "" means no suffix
REPOS=(sms galaxy)           # one or more
BR=""                        # empty → default to $TICKET

WORKSPACE="$HOME/Documents/dev-workspace"
PRISTINE="$HOME/Documents/pristine"
FOLDER="$TICKET${DESC:+_$DESC}"
BR="${BR:-$TICKET}"

for REPO in "${REPOS[@]}"; do
  echo "=== $REPO ==="

  if [ -d "$PRISTINE/frontEnd/$REPO/.git" ]; then
    SRC="$PRISTINE/frontEnd/$REPO"
  elif [ -d "$PRISTINE/backEnd/$REPO/.git" ]; then
    SRC="$PRISTINE/backEnd/$REPO"
  else
    echo "  ✗ no pristine repo named '$REPO' — skipping"
    continue
  fi

  git -C "$SRC" fetch --quiet origin || { echo "  ✗ fetch failed — skipping"; continue; }

  if git -C "$SRC" show-ref --verify --quiet refs/remotes/origin/master; then
    DEFAULT=master
  elif git -C "$SRC" show-ref --verify --quiet refs/remotes/origin/main; then
    DEFAULT=main
  else
    echo "  ✗ no origin/master or origin/main — skipping"; continue
  fi

  DEST="$WORKSPACE/$REPO/$FOLDER"
  if [ -e "$DEST" ]; then
    echo "  ✗ $DEST already exists — skipping"; continue
  fi
  mkdir -p "$WORKSPACE/$REPO"

  if git -C "$SRC" show-ref --verify --quiet "refs/remotes/origin/$BR"; then
    if git -C "$SRC" worktree add "$DEST" -B "$BR" --track "origin/$BR"; then
      echo "  ✓ worktree at $DEST tracking origin/$BR"
    else
      echo "  ✗ worktree add failed for existing remote branch $BR"
    fi
  elif git -C "$SRC" show-ref --verify --quiet "refs/heads/$BR"; then
    echo "  ✗ local branch '$BR' already exists in pristine — pick a different branch name or delete it first"
    continue
  else
    if git -C "$SRC" worktree add -b "$BR" "$DEST" "origin/$DEFAULT"; then
      echo "  ✓ worktree at $DEST on new branch $BR (off origin/$DEFAULT)"
    else
      echo "  ✗ worktree add failed for new branch $BR"
    fi
  fi
done
```

## Report

After all repos are processed, summarise:

- Worktrees created (path + branch).
- Anything skipped or failed (repo name + reason — pristine missing, fetch failed, dest exists, branch collision, etc.).
- Suggest `cd <first-dest>` so the user can jump in.

## Rules

- **Never** modify the pristine checkout's working tree or HEAD. `git fetch` and `git worktree add` are the only mutations allowed.
- **Never** overwrite an existing destination directory. If `$DEST` exists, skip and report.
- **Never** force-create a branch (`-B` is fine when tracking an existing remote branch, but never `-B` to clobber a local branch the user already has work on).
- **Don't** auto-stash or auto-fix problems. Report and move on.
- One invocation can create multiple worktrees (one per repo) under the same ticket folder name. Run independently — one repo's failure doesn't abort the others.
- Treat the ticket key case-sensitively as the user typed it. Don't uppercase/lowercase.
