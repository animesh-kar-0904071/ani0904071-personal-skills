# TSE Log Triage — Service Reference

All services use GCP project `repcore-prod` for both prod and demo.

## Service Namespaces and Log Names

| Service | Prod Namespace | Demo Namespace | Application Log Name | Repo Path |
|---------|---------------|----------------|---------------------|-----------|
| ai-assistants | `ai-assistants-prod` | `ai-assistants-demo` | `projects/repcore-prod/logs/ai-assistants` | `~/Documents/backEnd/ai-assistants` |
| conversation | `conversation-prod` | `conversation-demo` | `projects/repcore-prod/logs/conversation` | `~/Documents/backEnd/conversation` |
| sms | `sms-prod` | `sms-demo` | `projects/repcore-prod/logs/sms` | `~/Documents/backEnd/sms` |
| email | `email-prod` | `email-demo` | `projects/repcore-prod/logs/email` | `~/Documents/backEnd/email` |
| facebook | `facebook-prod` | `facebook-demo` | `projects/repcore-prod/logs/facebook` | `~/Documents/backEnd/facebook` |

Request logs for all services: `projects/repcore-prod/logs/request`

## Common Log Labels

### All Services

| Label | Description |
|-------|-------------|
| `resource.labels.namespace_name` | Service namespace (e.g. `conversation-prod`) |
| `resource.labels.pod_name` | Pod that produced the log |
| `httpRequest.status` | HTTP/gRPC status code |
| `httpRequest.latency` | Request latency |
| `trace` | Trace ID (`projects/repcore-prod/traces/<hex>`) |
| `severity` | `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL` |

### ai-assistants Specific

| Label | Description |
|-------|-------------|
| `labels.assistant_id` | e.g. `ASSISTANT-chat-receptionist` |
| `labels.assistant_namespace_id` | Account group ID |
| `labels.assistant_namespace_type` | `AccountGroup`, `System` |
| `labels.connection_id` | Channel connection ID |
| `labels.connection_type` | `WhatsApp`, `WebChat`, `SMS`, `Platform` |
| `labels.request_id` | Unique request ID |
| `labels.verror_source_filename` | Source file where error originated |
| `labels.verror_source_line` | Error line number |

### ai-assistants Agent Log Events (in textPayload as JSON)

| eventType | What it tells you |
|-----------|-------------------|
| `user_message` | The user message sent to the AI |
| `context_window_info` | Token/message counts — spot empty or oversized contexts |
| `llm_call` | LLM call result: model, latency, status, error |
| `agent_architecture` | Which agent mode (standard, react, supervisor) |
| `input_validation` | Whether input validation passed |
| `function_call` | Tool/function call details |

### conversation Specific

| Label | Description |
|-------|-------------|
| `jsonPayload.conversationId` | Conversation ID (structured logs) |
| `vendasta.com/temporal_workflow_type` | Temporal workflow name |
| `vendasta.com/temporal_workflow_id` | Temporal workflow ID |
| `vendasta.com/temporal_workflow_run_id` | Temporal run ID |
| `vendasta.com/temporal_activity_name` | Activity that ran |
| `vendasta.com/temporal_activity_attempt` | Retry count (>1 = retries) |

### Temporal Workflow Types (conversation)

| Workflow | Purpose |
|----------|---------|
| `ai-responder-workflow` | PubSub-triggered, routes to V1 or V2 AI response |
| `send-message-openai-workflow` | V1 AI response |
| `send-message-ai-assistant-workflow-v2` | V2 AI response (shell message + stream) |
| `send-message-sms-workflow` | SMS outbound |
| `send-message-email-workflow` | Email outbound |
| `send-message-whatsapp-workflow` | WhatsApp outbound |

## Starter Filter Templates

### Find errors for a conversation

```
resource.type="k8s_container"
resource.labels.namespace_name="conversation-<ENV>"
"<CONVERSATION_ID>"
severity>=ERROR
```

### Find errors for an assistant

```
resource.type="k8s_container"
resource.labels.namespace_name="ai-assistants-<ENV>"
labels.assistant_id="<ASSISTANT_ID>"
severity>=ERROR
```

### Follow a trace across services

```
resource.type="k8s_container"
resource.labels.namespace_name=~"(conversation|ai-assistants|sms|email|facebook)-<ENV>"
trace="projects/repcore-prod/traces/<TRACE_ID>"
```

### Find 500s on a specific endpoint

```
resource.type="k8s_container"
resource.labels.namespace_name="<SERVICE>-<ENV>"
logName="projects/repcore-prod/logs/request"
httpRequest.status=500
```

### Time-bounded error search

```
resource.type="k8s_container"
resource.labels.namespace_name="<SERVICE>-<ENV>"
severity>=ERROR
timestamp>="<START_ISO>"
timestamp<="<END_ISO>"
```

### Temporal workflow failures

```
resource.type="k8s_container"
resource.labels.namespace_name="conversation-<ENV>"
labels."vendasta.com/temporal_workflow_type"="<WORKFLOW_TYPE>"
severity>=ERROR
```

### Exclude noise

```
resource.type="k8s_container"
resource.labels.namespace_name="<SERVICE>-<ENV>"
severity>=WARNING
--"health"
--"readiness"
--"liveness"
```

### LLM call analysis

```
resource.type="k8s_container"
resource.labels.namespace_name="ai-assistants-<ENV>"
textPayload:"llm_call"
"<CONVERSATION_ID_OR_TRACE>"
```

## Common Error Patterns

| Error String | Service | Likely Cause |
|-------------|---------|--------------|
| `context deadline exceeded` | any | Upstream timeout — check latency of dependent calls |
| `Invalid value for 'content': expected a string, got null` | ai-assistants | Empty-body AI messages in chat history |
| `Can only generate chat answer when last message was sent by a user` | ai-assistants | Chat history ordering issue |
| `no assistant configured for this namespace` | conversation | No AI assistant mapped to the connection |
| `no recipient found in conversation for platform channel` | conversation | Missing subject participant |
| `Request Aborted` (409) | ai-assistants | Concurrent request for same session |
| `AIGenerationFailedErr` | conversation | Upstream AI generation call failed |
| `twilio error` | sms | Twilio API failure — check error code |
| `sendgrid` + `4xx`/`5xx` | email | SendGrid delivery failure |

## GCloud CLI Quick Reference

```bash
# Basic read
gcloud logging read '<FILTER>' --project=repcore-prod --limit=50 --format="json"

# With time window
gcloud logging read '<FILTER>' --project=repcore-prod --limit=50 --format="json" --freshness=6h

# Specific fields only
gcloud logging read '<FILTER>' --project=repcore-prod --limit=50 --format='value(timestamp,severity,textPayload)'

# Table format
gcloud logging read '<FILTER>' --project=repcore-prod --limit=50 --format='table(timestamp,severity,textPayload:wrap=80)'

# Long queries
gcloud logging read '<FILTER>' --project=repcore-prod --limit=100 --format="json" --timeout=120
```
