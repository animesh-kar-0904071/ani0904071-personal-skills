---
name: lattice-update
description: Draft a Lattice weekly update (wins, team-goal contribution, priorities, blockers, anything-else) from a date range of GitHub activity across the pristine repos, a set of Jira tickets (provided manually or pulled from active sprints), plus any free-form notes about manual work. Use when the user asks to "write my Lattice update", "do my weekly update", "draft my wins for the week", or pastes a date range / ticket list for a status writeup.
---

# Lattice Weekly Update

Generates a draft for the five Lattice weekly-update questions from three inputs:

1. **A GitHub date range** — usually one work week (Mon–Fri). Drives commit / PR / review gathering across the pristine repos.
2. **Jira tickets** — provided manually by the user, and/or pulled from the user's active sprint(s).
3. **Free-form notes** — anything done manually that isn't in GitHub or Jira (investigations, partner escalations, pairing, design docs, meetings, decisions). The user supplies these as input.

The output answers these questions (verbatim from Lattice):

- **What were your wins last week?**
- **How did your work contribute to the team's goals?**
- **What are your priorities for this week?**
- **What challenges or blockers are you facing, and what support would help?**
- **Is there anything else you'd like to share or discuss?**
- (Mood: *How are you feeling this week?* — leave to the user; optionally suggest based on the week.)

## Identity & scope (do not re-discover these each run)

- **GitHub login:** `animesh-kar-0904071`
- **Jira / email:** `akar@vendasta.com`
- **Pristine repos** (the allowlist — org-wide GitHub searches must be filtered down to these):
  `ai-assistants-config`, `ai-assistants`, `automata`, `configuration-management`, `conversation`, `email`, `facebook`, `generated-mobile-artifacts`, `mscli`, `sica-mobile-artifacts`, `sms`, `vendastaapis`, `galaxy` (all under `vendasta/`, except `sica-mobile-artifacts` under `sicamarketing/`). `prompt-advisor-mcp` is a personal repo — include only if the user asks.

## Workflow

### 1. Resolve inputs

**Cadence (important):** this update is written on **Monday**, looking back. The Lattice "last week" questions always cover the **previous completed Mon–Fri** — i.e. the work week *before* the one we're in now. The "priorities for this week" question covers the **current** week (the week the update is being generated in). So unless the user gives an explicit range, the GitHub/Jira window is the prior Mon–Fri, and priorities point at the week that just started.

Ask for / confirm:

- **Date range.** Accept formats like `Jun 8 - Jun 12`, `2026-06-08..2026-06-12`, or "last week". **Default = the most recently *completed* Mon–Fri** (the week before today's week, since we generate on Monday). If today is itself a Monday, that's last week (e.g. generated Mon Jun 15 → default range Jun 8–12). Convert to `YYYY-MM-DD..YYYY-MM-DD` for `gh`. Don't ask if you can compute this default — just state the range you used.
- **Jira tickets.** Take any tickets the user pasted. If they say "from my sprint" or give none, run the active-sprint JQL below. Always allow a manual list to override/augment.
- **Notes.** Take whatever free-form text the user provides about manual work. Don't invent items — only use what's supplied or found in GitHub/Jira.

If the user explicitly says a phrase like "last week" that's genuinely ambiguous relative to the Monday cadence, ask once; otherwise proceed with the default and state the range you used.

### 2. Gather GitHub activity

Run these (they are proven to work). Always pass the resolved `START..END`.

**PRs authored (shipped/active in the window):**
```bash
gh search prs --author=animesh-kar-0904071 --owner=vendasta \
  --updated=START..END --limit=100 \
  --json number,title,repository,state,url,updatedAt,closedAt
```

**PRs reviewed/approved by me** (for "wins" — code review is contribution):
```bash
gh search prs --reviewed-by=animesh-kar-0904071 --owner=vendasta \
  --updated=START..END --limit=100 \
  --json number,title,repository,author,url,updatedAt
```
Then, to distinguish a real **approval** from a comment-only review, and to confirm the approval date falls in range, check each candidate (skip PRs the user authored):
```bash
gh api "repos/vendasta/<repo>/pulls/<num>/reviews" --paginate \
  --jq '.[] | select(.user.login=="animesh-kar-0904071") | [.state, .submitted_at] | @tsv'
```
Keep PRs where the latest `APPROVED` `submitted_at` is within `START..END`.

**Commits (optional, noisier — use if PRs alone under-represent the week):**
```bash
gh search commits --author=animesh-kar-0904071 --owner=vendasta \
  --author-date=START..END --limit=100 \
  --json repository,sha,commit,url
```

**Filter everything to the pristine allowlist.** Drop results from repos outside the list (e.g. `voice`) and note that you dropped them.

### 3. Gather Jira

Use the Atlassian MCP (`mcp__claude_ai_Atlassian__*`, cloudId `vendasta.jira.com`).

- For any ticket keys the user gave: `getJiraIssue` (markdown) — pull summary, status, type.
- **Always run the broad "worked by me" query — not just the sprint.** A lot of the user's work (partner escalations, Twilio/SMS investigations, one-off support tickets) is assigned to them and resolved *outside* any active sprint, so an openSprints-only query misses it. The authoritative query for the window is:
  ```
  searchJiraIssuesUsingJql:
    jql: assignee = currentUser() AND updated >= "START" AND updated <= "END" ORDER BY updated DESC
    fields: ["summary","status","issuetype","parent","updated"]
  ```
  Use `END` = day *after* the last work day (e.g. range Jun 1–5 → `updated <= "2026-06-06"`) so the final day isn't truncated. Include every status that changed in the window: Done, Won't Fix, In Progress.
  Only use `sprint in openSprints() AND assignee = currentUser()` as a *supplement* when the user specifically asks "what's in my sprint" — never as the sole source of completed work.
- For a parent story's delivery state, query its subtasks: `parent = TIF-X` and report which are Done vs To Do (signals "main feature delivered, follow-ups remain").
- **Tickets I created this week** (often handed to a teammate, e.g. an RFC ticket for someone else to write):
  `reporter = currentUser() AND created >= "START" AND created <= "END"`.
- **Tickets I reported that someone else fixed.** When the user names one, read its reporter, assignee, created date and comments, and find the fix PR (`gh search prs "<KEY>" --owner=vendasta`). The win is that the user found and wrote up the problem and kept it alive until it got fixed. Say how long it sat.

### 3b. Gather Confluence

A lot of the user's leverage is written, not coded: RFC review comments, ticket breakdowns, PBR docs, playbook pages. Always run:
```
searchConfluenceUsingCql:
  cql: contributor = currentUser() AND lastmodified >= "START" ORDER BY lastmodified DESC
```
Group comments by page. For RFC/spike comments, pull out the 2–4 real problems they caught, in plain words (e.g. "anonymous web chat visitors were filtered out, so most web chat would vanish from every tile"). Those are the business impact of the review.

### 4. Synthesize the draft

Write the five answers. Style rules (the user's stated preference):

- **Bullet points.** Technical, brief, value-forward. "Generous but not too much" — roughly 3–5 bullets per answer.
- **Each win bullet:** lead with the outcome/value, then the technical substance, then ship state (e.g. *Deployed to PROD*, *In review*, *In progress — core delivered, follow-ups open*). Reference ticket keys and PR numbers.
- **Every win states its impact explicitly** — a sub-bullet starting `Impact:` that says who benefits and what changes for them, in plain words. Take the numbers from the ticket's Impact / Problem / Evidence sections (e.g. "~1,000 false 'having trouble' replies a month to website visitors"). If the ticket gives no number, describe the user-visible effect and don't invent one. The reviews bullet gets one too, at the theme level (what the approved PRs unblocked or protected).
- **Wins** = authored PRs that merged/shipped + meaningful reviews/approvals + manual investigations/escalations from notes.
- **List approved PRs explicitly.** In the reviews bullet (or a short sub-list under Wins), give each approved PR as **`#<id>` · `<repo/microservice>` · short name** — e.g. `#2533 · conversation · compress images at upload for multi-image MMS`. The user wants the id, the microservice/repo it's in, and what it was — not a prose blur that hides which PR was which. If there are many, group by repo.
- **Team-goal contribution** = group wins under themes the team cares about: reliability (monitors cleared, error floods stopped), product value (customer-requested features, complaints closed), customer/partner support (escalations unblocked), code quality/velocity (reviews, refactors).
- **Do not repeat the same item across sections.** Each PR/ticket/investigation gets stated once — normally in Wins. The team-goals section should reference the *themes* and name a ticket only as a brief pointer, not re-describe work already in Wins. The same applies within a section: don't list a PR in a prose sentence *and* again in the explicit PR list. If priorities or blockers reference an item from Wins, point to it by key/number rather than restating the description.
- **Priorities this week** = work for the **current** week (the one starting the Monday this update is generated), not the window we reported wins for. Source from open/in-progress tickets, remaining subtasks of delivered stories (e.g. follow-up subtasks still To Do), and anything the user flags in notes. Pull from current-sprint JQL (status In Progress / To Do assigned to me).
- **Blockers** = only real ones from notes or ticket state (e.g. blocked-on-proto-regen, waiting-on-review, cross-team dependency). If none, say so briefly and name support that would help if relevant.
- **Anything else** = optional — process notes, shout-outs, FYIs from the user's notes. Leave empty if nothing.
- **Mood** = don't fabricate. Optionally offer a one-line suggestion ("looks like a heavy reliability week — Good/Neutral?") and let the user pick.

Map ticket/PR work to *value* using the ticket description's Impact/Problem/AC fields, not just the title.

**Always cover both kinds of impact — business AND team.** The user asked for this explicitly; team help alone isn't enough.
- **Business impact:** what changes for customers, partners or the company — money, risk, deadlines, abuse stopped, customer trust. Use the ticket's numbers (e.g. "N businesses affected", "a model that shuts down on <date>").
- **Team impact:** who got unblocked, what got easier to decide, which teammate's work moved because of the user (reviews, RFC feedback, tickets written for others, PBRs run, people brought in).
- **Every win also says what would have happened if it wasn't done, or wasn't done in time** — an `If not done:` line under `Impact:`. Tie it to a real date or number where the ticket gives one (a model shutdown date, a temporary fix that expires, how many people are affected per day). This is what makes the importance obvious to a manager; the outcome alone undersells it. If there's no honest answer, leave the line out rather than inventing a disaster.
- In Wins, each bullet's `Impact:` line names the business side. In "How did your work contribute", group by the user's growth themes below and name the team side.

**Patterns from past updates** (`~/Documents/gp/Lattice_all_AK_Vendasta-Updates-Responses-Log-*.csv`, the user's own Lattice history — read it for tone if unsure):
- **Growth-plan themes** frame the team-goals answer: *Theme 1 — sustain L3 delivery as the work scales* (shipping while interrupted: TSE, escalations), *Theme 2 — scope from feature to system* (RFCs, root causes over patches, one design instead of N tickets), *Theme 3 — from helping to formally multiplying* (tooling, docs, breakdowns, reviews that others build on). Name the theme a win serves.
- **Credit people by name** — who the user paired with, invited, or handed work to (Mason, Brad, Chigozie, Rodrigo…). Collaboration is a win, not a footnote.
- **Investigations count even when no code shipped:** say what was found and how (BigQuery check, logs, Temporal run, Twilio API test). If the answer contradicts what a ticket claimed ("marked done in August, but BigQuery showed 267 still left"), say so — that's the win.
- **Own course corrections honestly and briefly:** "started down X, saw it was the wrong path, switched to Y". It reads as judgment, not failure.
- **Meetings the user ran** (PBR, sprint review, design calls) and decisions they drove go in Wins with who was there and what got decided.
- **Docs and Confluence updates** are wins: link or name the page.

### 5. Present

Output under the five exact Lattice headers so it's paste-ready. Keep it tight. After the draft, briefly list:
- The date range used.
- Sources counted (N authored PRs, N approvals, N tickets, N notes).
- Anything dropped (non-pristine repos, comment-only reviews, out-of-window approvals).

Then offer to adjust tone (more business-facing vs. technical), tighten, or expand any section.

## Rules

- **Never fabricate work.** Only surface PRs/commits/tickets that exist and notes the user supplied. If a section has no real content, say so rather than padding.
- **Approval ≠ review.** Only count a PR as "approved" when there's an actual `APPROVED` review by the user dated in range.
- **Filter to pristine repos.** Org-wide `gh search` pulls in unrelated repos; drop them and say which.
- **Confirm the date range** in the output so the user can catch an off-by-one week.
- Read-only against GitHub and Jira — this skill never edits tickets, posts comments, or pushes code.
