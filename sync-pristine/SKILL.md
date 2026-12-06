---
name: sync-pristine
description: Pull latest master/main into every git repo under ~/Documents/pristine (all backEnd microservices and frontEnd/galaxy). Use when the user asks to "sync pristine", "pull master", "update pristine repos", or refresh their local mirror of Vendasta repos.
---

# Sync Pristine Repos

Updates every git repository under `/Users/akar/Documents/pristine/` to the latest origin master (or main, whichever the repo uses).

> **Git: no commits, no pushes.** This skill never runs `git commit`, `git push`, `gh pr create`,
> `gh pr merge`, or anything that rewrites history (`--amend`, rebase, force-push). Leave the changes
> in the working tree and give the user the exact commands to run. Only do one of these if the user
> asks for that exact action in their current message — approval from earlier doesn't carry over.

## Layout

- `~/Documents/pristine/backEnd/*` — Vendasta Go microservices (one repo per subdirectory)
- `~/Documents/pristine/frontEnd/*` — frontend repos (currently just `galaxy`)

Each subdirectory is an independent git checkout. The skill should never touch files outside these two parents.

## Workflow

### 1. Run the sync

Execute this single Bash call. It iterates every direct subdirectory under `backEnd/` and `frontEnd/`, skips anything that isn't a git repo, detects the default branch (`master` or `main`), and pulls with `--ff-only` so a dirty or diverged repo fails loudly instead of silently merging.

```bash
ROOT=/Users/akar/Documents/pristine
for parent in backEnd frontEnd; do
  for repo in "$ROOT/$parent"/*/; do
    [ -d "$repo/.git" ] || continue
    name="$parent/$(basename "$repo")"
    echo "=== $name ==="
    git -C "$repo" fetch --quiet origin || { echo "  ✗ fetch failed"; continue; }
    # pick master if it exists on origin, else main
    if git -C "$repo" show-ref --verify --quiet refs/remotes/origin/master; then
      branch=master
    elif git -C "$repo" show-ref --verify --quiet refs/remotes/origin/main; then
      branch=main
    else
      echo "  ✗ no origin/master or origin/main"; continue
    fi
    current=$(git -C "$repo" rev-parse --abbrev-ref HEAD)
    if [ "$current" != "$branch" ]; then
      echo "  ⚠ on '$current', not '$branch' — skipping (checkout manually if you want this updated)"
      continue
    fi
    if ! git -C "$repo" diff --quiet || ! git -C "$repo" diff --cached --quiet; then
      echo "  ⚠ dirty working tree — skipping"
      continue
    fi
    before=$(git -C "$repo" rev-parse HEAD)
    if git -C "$repo" merge --ff-only "origin/$branch" >/dev/null 2>&1; then
      after=$(git -C "$repo" rev-parse HEAD)
      if [ "$before" = "$after" ]; then
        echo "  ✓ already up to date ($branch)"
      else
        count=$(git -C "$repo" rev-list --count "$before..$after")
        echo "  ✓ fast-forwarded $count commit(s) on $branch"
      fi
    else
      echo "  ✗ fast-forward failed (diverged from origin/$branch)"
    fi
  done
done
```

### 2. Report results

After the script finishes, summarise for the user:

- How many repos were fast-forwarded vs. already up to date.
- Any repo that was skipped (wrong branch, dirty tree) or failed (fetch error, diverged) — list these by name so the user can decide what to do.

Keep the summary tight (a few lines). The raw per-repo output is already visible to the user.

## Rules

- **Never** run destructive operations: no `reset --hard`, no `checkout -f`, no stash, no force pull. If a repo can't fast-forward, report it and move on — the user resolves it.
- **Never** switch branches automatically. If a repo is on a feature branch, skip it and tell the user.
- Don't try to "fix" dirty repos — skip them and list them in the summary.
- This skill is read-mostly; the only mutation is `git fetch` + `git merge --ff-only` on the default branch when the working tree is clean and already on that branch.
