---
name: tse-log-triage
description: >-
  Triage production/demo issues by analyzing logs, scanning service code, and
  suggesting targeted GCloud log filters. Use when given GConsole URLs, pasted
  log output, error descriptions, or identifiers (conversation ID, trace ID,
  assistant ID, message ID) and the user wants help filtering logs, understanding
  errors, or building a triage report. Also use when the user says "triage",
  "filter logs", "what does this error mean", "suggest a better query", or
  "help me debug this".
---

# TSE Log Triage

Analyze logs and codebase to help TSE triage production issues. Accepts raw logs,
GConsole URLs, error descriptions, or identifiers — then suggests targeted filters,
explains errors via code references, and produces a structured triage report.

## Inputs

Accept any combination of:

| Input | Example |
|-------|---------|
| GConsole URL | `https://console.cloud.google.com/logs/query;query=...` |
| Pasted log lines | JSON or text log entries in chat |
| Error description | "customer can't send WhatsApp messages since yesterday" |
| Conversation ID | `CONVERSATION-<uuid>` |
| Message ID | `MESSAGE-<uuid>` |
| Trace ID | `projects/repcore-prod/traces/<hex>` |
| Assistant ID | `ASSISTANT-<name>` |
| Account Group ID | `AG-<alphanum>` |

Determine the **environment** (default `prod`) and **service** from context.

## Workflow

### 1. Identify the Service and Environment

Map the issue to one or more services. See [reference.md](reference.md) for full
namespace and log name mappings.

| Keyword clues | Service | Repo path |
|---------------|---------|-----------|
| AI, assistant, LLM, agent, chat answer | ai-assistants | `~/Documents/backEnd/ai-assistants` |
| conversation, inbox, message, participant | conversation | `~/Documents/backEnd/conversation` |
| SMS, text message, twilio | sms | `~/Documents/backEnd/sms` |
| email, sendgrid, gmail, outlook | email | `~/Documents/backEnd/email` |
| WhatsApp, Instagram, Facebook, Messenger | facebook | `~/Documents/backEnd/facebook` |
| UI, frontend, Angular, Galaxy | galaxy | `~/Documents/frontEnd/galaxy` |

### 2. Ingest Logs

**If given GConsole URLs:** Use the gconsole-logs skill to download them.

```bash
python3 ~/.cursor/skills/gconsole-logs/scripts/parse_url.py "URL1" "URL2" --execute
```

**If given pasted logs:** Save to a temp file for structured analysis.

**If given only a description or IDs:** Build an initial broad query (see Step 3)
and fetch logs via gcloud.

### 3. Analyze and Suggest Filters

This is the core value of the skill. Work through these stages:

#### Stage A: Initial broad filter

Start with the widest useful filter for the service + identifier:

```bash
gcloud logging read '
resource.type="k8s_container"
resource.labels.namespace_name="<SERVICE>-<ENV>"
"<IDENTIFIER>"
severity>=WARNING
' --project=repcore-prod --limit=50 --format="json" --freshness=24h
```

#### Stage B: Classify log entries

Read the fetched logs and classify each entry:

- **Severity**: ERROR / WARNING / INFO / DEBUG
- **Source**: Which code file and function produced it (from labels or payload)
- **Category**: Network timeout, validation failure, upstream error, permission denied, data inconsistency, etc.
- **Frequency**: One-off vs. repeating pattern

#### Stage C: Suggest refined filters

Based on what you found, suggest **3-5 progressively narrower filters** that
help the user zero in on the root cause. Format each suggestion as:

```
### Filter: [short name]
**Purpose:** What this filter isolates
**Why:** Why this narrows the search based on what we found

gcloud logging read '
resource.type="k8s_container"
resource.labels.namespace_name="<SERVICE>-<ENV>"
[specific filter criteria]
' --project=repcore-prod --limit=30 --format="json" --freshness=24h

**GConsole equivalent:**
[same filter as a Cloud Console query string the user can paste into the UI]
```

Filter refinement strategies:
- **By error pattern**: Extract the key error string and filter for it
- **By trace**: If a trace ID appears, follow it across services
- **By time window**: Narrow to the 1-2 minute window around the incident
- **By label**: Use specific labels (workflow type, activity name, assistant ID)
- **By exclusion**: Exclude known-noise entries (e.g. `--"health check"`)
- **Cross-service**: If the error originates upstream, suggest a filter in that service's namespace

### 4. Scan Code for Error Origins

For each distinct error found, search the relevant codebase to explain it:

1. Extract the error message or `verror_source_filename` / `verror_source_line` from logs
2. Search the repo for that string or file location
3. Read the surrounding code to understand *why* the error is raised
4. Report: what condition triggers it, what the caller should check

```bash
# Example: find where an error originates
rg "context deadline exceeded" ~/Documents/backEnd/conversation/internal/ -l
rg "no assistant configured" ~/Documents/backEnd/ai-assistants/internal/ -C 3
```

### 5. Produce Triage Report

```markdown
## TSE Triage Report

**Issue:** [Brief description]
**Environment:** prod / demo
**Service(s):** [which services are involved]
**Time range:** [when the issue occurred]

### Error Summary

| Error | Count | Severity | Source File | Line |
|-------|-------|----------|-------------|------|
| ...   | ...   | ...      | ...         | ...  |

### Timeline

1. `[timestamp]` — [what happened]
2. `[timestamp]` — [what happened]
...

### Root Cause Analysis

[What the code does, why it failed, and what condition triggered the error.
Include code references as file:line.]

### Suggested Filters

[The 3-5 refined filters from Stage C, ready to copy-paste]

### Recommended Next Steps

1. [Specific action — e.g. "Check if the assistant is still mapped to this connection"]
2. [Specific action — e.g. "Escalate to Megazord if the Temporal workflow is stuck"]
3. [Specific action — e.g. "Widen the time window to check if this is recurring"]

### Escalation Guidance

- **Megazord team**: Conversation / AI Assistants / Inbox issues
- **Channel-specific team**: SMS, Email, Facebook/WhatsApp/Instagram routing issues
- **Platform team**: IAM, VStore, infrastructure issues
```

## Filter Writing Tips

When suggesting filters, follow these best practices:

- **Quote exact strings**: `textPayload:"exact error message here"`
- **Use field filters over text search**: `labels.assistant_id="ASSISTANT-X"` is faster than `"ASSISTANT-X"`
- **Combine severity with specifics**: `severity>=ERROR` + a label filter is better than just severity alone
- **Prefer `jsonPayload.*` paths** when the log uses structured JSON
- **Use `--freshness`** to scope time: `1h`, `6h`, `24h`, `7d`
- **Exclude noise** with `--`: `--"health"` removes health check logs
- **Cross-service traces**: Always suggest following trace IDs into upstream/downstream services

## Additional Resources

- For full service namespace/log name/label mappings, see [reference.md](reference.md)
