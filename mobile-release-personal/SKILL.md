---
name: mobile-release-personal
description: Cut a Business Center mobile app release (Capacitor iOS/Android) — bump version, write changelog, verify native permissions, and open the release PR. Use when asked to "do a mobile release", "bump the mobile app version", "release latest changes to mobile", or prep a mobile-release/mobile-app-release PR in galaxy.
---

# Mobile App Release (Business Center)

Personal workflow for shipping a new Business Center mobile app version. The app is a
white-label Capacitor app (iOS + Android) with four brand variants (ABC, NBLY, SICA,
GREY-LABEL). Releases are cut by bumping two files in galaxy and merging — Cloud Build
then regenerates native artifacts downstream.

Reference PR pattern: https://github.com/vendasta/galaxy/pull/32413

## Key facts (verified)

- **Source of truth** lives in galaxy, NOT at repo root:
  - `apps/business-center-client/mobile-version.md` — `VERSION_CODE` (int) + `VERSION_NAME` (x.y.z)
  - `apps/business-center-client/mobile-change-logs.md` — newest entry at top of `## Versions`
- **Release mechanism**: bump those two files → merge to master → `Cloud Build → generated-mobile-artifacts` produces the iOS/Android bundles.
- **generated-mobile-artifacts** repo (`~/Documents/pristine/backEnd/generated-mobile-artifacts`, team: warped-tour) holds the build OUTPUT under `generated_artifacts/{ABC,NBLY,SICA,GREY-LABEL}/{ios,android}/`. Its `CLAUDE.md` says: **do not hand-edit `generated_artifacts/`** — upstream Cloud Build overwrites it. Native config (Info.plist / AndroidManifest.xml) flows from galaxy source.
- Changelog entries are **public-facing** release notes — write user-friendly wording, not commit messages.

## Steps

### 0. Preflight: check the `tar` override won't break Capacitor sync
**Do this FIRST, before bumping anything.** The mobile Cloud Build fails at the `capacitor-sync` step with
`TypeError: Cannot read properties of undefined (reading 'extract')` whenever `@capacitor/cli` resolves to
**tar v7**. Capacitor 6's CLI (`tar: ^6.1.11`) calls the v6 default-export `tar.extract`, which v7 removed.
This has broken releases repeatedly (1.3.12, 1.3.15, and again July 2026) because well-meaning security
bumps keep widening the `tar` override to v7 across the whole tree.

```bash
# The @capacitor/cli override MUST pin tar to v6 (e.g. ^6.2.1), NOT v7:
node -e "const p=require('$HOME/Documents/pristine/frontEnd/galaxy/package.json'); console.log('cli tar override:', p.overrides?.['@capacitor/cli']?.tar ?? 'MISSING')"
```

If it prints v7 (or MISSING), fix it in `galaxy/package.json` `overrides` — keep the top-level `tar` on v7
(runtime tree stays secure) but scope Capacitor's CLI to v6:
```json
"tar": "^7.5.16",
"@capacitor/cli": { "tar": "^6.2.1" }
```
Then regenerate the lockfile (Cloud Build uses `npm ci`, so `package.json` alone is not enough — the fix must
be in `package-lock.json`): `npm install --package-lock-only --ignore-scripts`. Verify:
```bash
node -e "const l=require('$HOME/Documents/pristine/frontEnd/galaxy/package-lock.json'); for(const[k,v]of Object.entries(l.packages||{}))if(k.endsWith('node_modules/tar'))console.log(k,'=>',v.version)"
# want: node_modules/@capacitor/cli/node_modules/tar => 6.x  AND  node_modules/tar => 7.x
```
`@capacitor/cli` tar is **build-time only** (template extraction during `cap sync`) — it never ships in the
app, so pinning it to v6 does not reintroduce a runtime vuln. Commit `package.json` + `package-lock.json` together.
Per galaxy's CLAUDE.md, also update `docs/VULNERABILITIES.md` (the Capacitor CLI / node-tar section) whenever
this override changes — a v6 pin means the tar CRITICAL is a dev-only residual again.

**How the override actually resolves (so you can diagnose, not just paste):** npm `overrides` force a version
on any package anywhere in the tree, including transitive deps like `tar` that nothing installs directly. There
are two layers here and **the more-specific one wins**:
- `"tar": "^7.5.16"` (top level) → *every* tar consumer in the tree gets patched v7.
- `"@capacitor/cli": { "tar": "^6.2.1" }` (scoped) → *only* tar requested **under `@capacitor/cli`** gets v6.

Because the two majors differ, npm can't dedupe to one copy, so it installs a **private nested** copy at
`node_modules/@capacitor/cli/node_modules/tar` (v6); everything else uses the top-level `node_modules/tar` (v7).
Node resolution walks up from the CLI's folder and finds the nested v6 first, so Capacitor's `require('tar')`
gets v6 while the rest of the build gets v7. Inspect the actual resolved tree with `npm ls tar` (expect two
entries) or the lockfile check above. The recurring break is a well-meaning security bump widening the scoped
override back to v7 (see #33457) — the fix is always to re-scope the CLI to v6, never to bump Capacitor 6's CLI.

### 1. Worktree off fresh master
Use the `worktree-create` skill (or do it manually). Branch `mobile-release` off freshly-fetched `origin/master`. Don't reuse the stale `origin/mobile-app-release` branch from a prior merged release — start clean.

```bash
git -C ~/Documents/pristine/frontEnd/galaxy fetch --quiet origin
git -C ~/Documents/pristine/frontEnd/galaxy worktree add -b mobile-release \
  ~/Documents/dev-workspace/galaxy/mobile-release origin/master
```

### 2. Bump the version
`mobile-version.md` — increment both numbers (e.g. `76/1.3.19` → `77/1.3.20`). VERSION_CODE is a plain incrementing int; VERSION_NAME is semver. Preserve the file's no-trailing-newline style if that's how it was.

### 3. Add the changelog entry
Insert a new block at the top of `## Versions` in `mobile-change-logs.md`, matching the existing format:

```
#### Version Code: 77 Version Name: 1.3.20
- <user-facing note>
- Bug fixes and improvements
```

Write notes from the actual merged code, not PR descriptions (PR text is often outdated). To find what shipped since the last release, scan commits by feature author:

```bash
git -C ~/Documents/pristine/frontEnd/galaxy log --all --author="<name>" \
  --format='%h %ad %s' --date=short -i --grep='image\|video\|upload\|compress\|media'
git -C ~/Documents/pristine/backEnd/conversation log --all --author="<name>" \
  --format='%h %ad %s' --date=short -i --grep='compress\|transcode\|media'
```

Don't duplicate notes already listed in the previous version's entry. Combine related bullets into one when the user asks.

### 4. Verify native permissions (both repos)
New device capabilities need permission declarations; size-limit / compression / file-picker changes usually do NOT (the WebView file-input / system photo picker grants per-file access without a storage permission).

```bash
# galaxy source — the source of truth
grep -A1 -iE 'UsageDescription' apps/business-center-client/ios/App/App/Info.plist
grep -iE 'uses-permission' apps/business-center-client/android/app/src/main/AndroidManifest.xml
```

Known baseline (as of 1.3.20):
- **iOS** declares: `NSCameraUsageDescription`, `NSPhotoLibraryUsageDescription`, `NSPhotoLibraryAddUsageDescription`, `NSMicrophoneUsageDescription` — covers pick/capture/save image+video + voice.
- **Android** declares: `INTERNET`, `RECORD_AUDIO`, `MODIFY_AUDIO_SETTINGS`. No `CAMERA` / `READ_MEDIA_*` — fine for gallery/file-picker uploads. Would only be needed if **direct in-app camera capture** is added (this is the one iOS/Android asymmetry to watch).

Cross-check that the generated artifacts match galaxy (they should already, via Cloud Build — don't edit them):
```bash
for B in ABC NBLY SICA GREY-LABEL; do
  grep -ioE 'NS[A-Za-z]*UsageDescription' \
    ~/Documents/pristine/backEnd/generated-mobile-artifacts/generated_artifacts/$B/ios/App/App/Info.plist | sort -u
done
```

Confirm the release's feature PRs didn't change native config (`git show <sha> --stat` should show no `Info.plist`/`AndroidManifest.xml`). If a feature genuinely needs a new permission, add it to **galaxy source**, not the artifacts repo.

### 5. Commit, push, open PR
Conventional commit, no emojis, WHY-focused, with the Co-Authored-By trailer. Don't tag teams/reviewers unless asked.

```bash
git add apps/business-center-client/mobile-version.md apps/business-center-client/mobile-change-logs.md
git commit -m "chore(business-center-client): bump mobile app version to <name> (<code>)"
git push -u origin mobile-release
gh pr create --repo vendasta/galaxy --base master --head mobile-release \
  --title "Bumping Mobile App Version to release latest changes" --body "<see template>"
```

PR body template (mirrors #32413, no `@team` tags):

```
# Purpose
- Bump mobile version so the latest changes reach mobile (iOS/Android) users via `Cloud Build → generated-mobile-artifacts`.
    - <bullet per shipped feature>
    - bug fixes & improvements

## Explanation of Approach
- `mobile-version.md`: <old> → <new>
- `mobile-change-logs.md`: new v<code> entry
```

### 6. After merge (native version sync)
Per `mobile-change-logs.md`, the native iOS/Android versions get synced with:
```bash
npx capacitor-set-version -v <VersionName> -b <VersionCode>
```
Publishing steps (TestFlight / Play) are in the Confluence links inside `mobile-change-logs.md`.

## Gotchas
- **`tar` v7 breaks Capacitor sync** (recurring — see Step 0). If a build dies at `capacitor-sync` with
  `Cannot read properties of undefined (reading 'extract')`, the `@capacitor/cli` tar override drifted back to
  v7. A *local* build can pass while Cloud Build fails, because local `node_modules` is stale and Cloud Build
  does a fresh `npm ci`. Fix = scope `@capacitor/cli` to tar v6 + regenerate the lockfile.
- `gh pr view`/`gh` GraphQL can 401 even when `gh auth status` is logged in — read PR/commit detail from the local pristine clones instead (richer than PR descriptions anyway).
- Reading a file with `cat` does NOT satisfy the Edit/Write "must Read first" requirement — use the Read tool before editing.
- The version files have NO trailing newline; match it when writing `mobile-version.md`.
