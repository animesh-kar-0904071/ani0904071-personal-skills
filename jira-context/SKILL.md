---
name: jira-context
description: Fetch complete Jira issue context including all attachments, screenshots, comments, and external downloadable files. Use when you need to understand a Jira issue before making changes.
allowed-tools: Bash, Read, Glob
---

# Instructions

1. Run the fetch script with the issue key or URL:
   ```bash
   python3 scripts/fetch_issue.py <ISSUE>
   ```

2. Read the generated context:
   ```
   .claude/jira-context/<ISSUE-KEY>/ISSUE_CONTEXT.md
   ```

3. View all images in the attachments folder using the Read tool:
   ```
   .claude/jira-context/<ISSUE-KEY>/attachments/
   ```

4. Summarize your understanding to the user before taking action.

## What Gets Fetched

- Issue details, description, comments
- All Jira attachments (screenshots, documents)
- Linked issues, remote links
- External file links (PDFs, images, documents) from description/comments

## Prerequisites

Requires environment variables: `ATLASSIAN_EMAIL`, `ATLASSIAN_API_TOKEN`, `ATLASSIAN_DOMAIN`
