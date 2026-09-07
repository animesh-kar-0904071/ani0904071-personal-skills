---
name: g-console-logs
description: Download and analyze logs from multiple Google Cloud Console URLs. Use when given console.cloud.google.com/logs/query URLs (one or more), when debugging production issues, investigating errors, or when the user asks to "check gconsole", "analyze these logs", or "triage these log URLs".
---

# Google Cloud Console Log Triage

Parse and analyze logs from multiple Google Cloud Console URLs. Designed for triaging issues by correlating logs across different queries, services, or time windows.

## Workflow

When given GConsole URLs (1 or more) with optional context:

### 1. Gather Context

Before diving into logs, understand what you're looking for:

- **User-provided context**: Issue description, ticket ID, customer ID, conversation ID, etc.
- **Expected behavior**: What should happen vs what's happening
- **Timeline**: When did the issue start? Intermittent or consistent?

### 2. Parse All URLs

Use the multi-URL parser to fetch logs from all sources:

```bash
# Parse and show info for multiple URLs
python3 ~/.cursor/skills/gconsole-logs/scripts/parse_url.py "URL1" "URL2" "URL3"

# Execute all queries and save to files
python3 ~/.cursor/skills/gconsole-logs/scripts/parse_url.py "URL1" "URL2" --execute

# With custom limit per query
python3 ~/.cursor/skills/gconsole-logs/scripts/parse_url.py "URL1" "URL2" --execute --limit 200
```

Output files are saved as `logs_1.json`, `logs_2.json`, etc. in the current directory.

### 3. Triage and Analyze

#### Quick Overview

```bash
# Count logs by severity across all files
for f in logs_*.json; do echo "=== $f ===" && cat "$f" | jq -r '.[].severity' | sort | uniq -c | sort -rn; done

# Extract all errors
for f in logs_*.json; do cat "$f" | jq -r '.[] | select(.severity == "ERROR") | "\(.timestamp) \(.textPayload // .jsonPayload.message // "no message")"'; done | sort

# Find common trace IDs (useful for request correlation)
for f in logs_*.json; do cat "$f" | jq -r '.[].trace // empty'; done | sort | uniq -c | sort -rn | head -10
```

#### Correlation Analysis

Look for patterns that connect logs across different queries:

```bash
# Find logs with specific conversation/message ID
CONV_ID="your-conversation-id"
for f in logs_*.json; do cat "$f" | jq --arg id "$CONV_ID" '.[] | select(.textPayload | contains($id) // false)'; done

# Timeline across all logs (unified view)
for f in logs_*.json; do cat "$f"; done | jq -s 'flatten | sort_by(.timestamp) | .[] | "\(.timestamp) [\(.severity)] \(.resource.labels.namespace_name // "unknown") - \(.textPayload // .jsonPayload.message // "no message")"' -r
```

#### Error Deep Dive

```bash
# Stack traces from errors
cat logs_*.json | jq -s 'flatten | .[] | select(.severity == "ERROR") | .textPayload // .jsonPayload.message' | head -50

# Group errors by message pattern
cat logs_*.json | jq -s 'flatten | [.[] | select(.severity == "ERROR")] | group_by(.textPayload | split(":")[0]) | .[] | {pattern: .[0].textPayload | split(":")[0], count: length}' 
```

### 4. Provide Triage Report

Structure your findings:

```markdown
## Triage Report

**Issue**: [Brief description from user context]
**Log Sources**: [N URLs analyzed]
**Time Range**: [Start] to [End]

### Key Findings

1. **[Finding Category]**: [Description]
   - Evidence: `[timestamp]` in logs_N.json
   - Impact: [What this means]

2. ...

### Error Summary

| Error Type | Count | First Seen | Last Seen |
|------------|-------|------------|-----------|
| [error]    | N     | timestamp  | timestamp |

### Correlation

[How logs from different sources relate to each other]

### Timeline

1. `[timestamp]` - [Event description]
2. `[timestamp]` - [Event description]
...

### Root Cause Hypothesis

[Based on the evidence, what likely caused the issue]

### Recommended Actions

1. [Action item]
2. [Action item]
```

## URL Structure Reference

Console URLs encode query parameters in the path:

```
https://console.cloud.google.com/logs/query;query=<encoded>;cursorTimestamp=<ts>;duration=<dur>?project=<proj>
```

| Component | Description |
|-----------|-------------|
| `query` | URL-encoded log filter (newlines as `%0A`) |
| `cursorTimestamp` | ISO timestamp for log cursor position |
| `duration` | Time window (e.g., `PT1M` = 1 min, `PT1H` = 1 hour, `P1D` = 1 day) |
| `project` | GCP project ID |

## Common Query Patterns

| Pattern | Meaning |
|---------|---------|
| `"text"` | Contains exact text |
| `--"text"` | Exclude text (negation) |
| `field="value"` | Exact field match |
| `field:"value"` | Field contains value |
| `severity="ERROR"` | Match severity |
| `severity>=ERROR` | ERROR or higher |

## Common Namespaces (Vendasta)

| Service | Prod | Demo |
|---------|------|------|
| Conversation | `conversation-prod` | `conversation-demo` |
| AI Assistants | `ai-assistants-prod` | `ai-assistants-demo` |
| SMS | `sms-prod` | `sms-demo` |
| Email | `email-prod` | `email-demo` |
| Facebook | `facebook-prod` | `facebook-demo` |

## Tips

- **Start with errors**: Filter by `severity>=ERROR` first to find the smoking gun
- **Use trace IDs**: If logs have trace IDs, use them to follow a request across services
- **Look for timing**: Issues often appear in sequence - build a timeline
- **Check resource labels**: `namespace_name`, `pod_name` help identify which service/instance
- **Correlate by IDs**: Conversation ID, message ID, customer ID appear in logs - grep for them
- **Save intermediate results**: Large log sets are expensive to re-fetch
