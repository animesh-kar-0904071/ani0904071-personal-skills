# Code Implementation Templates

Detailed templates for different implementation scenarios.

## Full Implementation Prompt Template

Use this structure when implementing from a Jira ticket or detailed task:

```markdown
## Task: [Title]
**Source:** [JIRA-XXX / Dev Notes / Slack thread]
**Type:** [Bug Fix / New Feature / Refactor / Enhancement]

---

### 1. Task Overview
[Clear description of what needs to be built or fixed]

**Goal:**
[High-level objective - what success looks like]

---

### 2. Project Context

**Tech Stack:**
- Language: [Go / TypeScript / Python / etc.]
- Framework: [Express / Angular / FastAPI / etc.]
- Database: [PostgreSQL / MongoDB / Firestore / etc.]
- ORM/SDK: [Prisma / GORM / Mongoose / etc.]

**Project Structure:**
```
project/
├── handlers/     # HTTP handlers
├── services/     # Business logic
├── repositories/ # Data access
├── models/       # Data models
└── tests/        # Test files
```

---

### 3. Relevant Files

**Read for patterns:**
- [path/to/similar/implementation.go]
- [path/to/related/service.go]

**Modify:**
- [path/to/file/to/change.go]

**Create:**
- [path/to/new/file.go]

---

### 4. Requirements

#### Functional Requirements
1. [What the code must do]
2. [Another requirement]

#### Validation Rules
- [Input validation requirement]
- [Business rule validation]

#### Error Handling
- [How to handle error case 1]
- [How to handle error case 2]

#### Edge Cases
- [Edge case 1 and how to handle]
- [Edge case 2 and how to handle]

---

### 5. Implementation Rules

- Follow existing [pattern name] pattern
- Use [specific library/utility] for [purpose]
- Do NOT modify [specific constraint]
- Reuse existing [utility/helper] from [location]
- Follow project linting rules
- Keep functions under [N] lines

---

### 6. Expected Output

- Provide only the code changes
- Show changes per file
- Add comments for non-obvious logic
- Include error handling
- Include type annotations

---

### 7. Test Cases

| # | Scenario | Input | Expected |
|---|----------|-------|----------|
| 1 | [Happy path] | [Valid input] | [Success] |
| 2 | [Invalid input] | [Bad data] | [Error] |
| 3 | [Edge case] | [Boundary] | [Result] |
```

---

## Bug Fix Detailed Template

```markdown
## Bug Fix: [Title]
**Ticket:** [JIRA-XXX]
**Severity:** [P0/P1/P2/P3]
**Reported By:** [Person/System]

---

### Current Behavior (Bug)
[Detailed description of what's happening wrong]

**Error Message (if any):**
```
[Error output or stack trace]
```

**Reproduction Steps:**
1. [Step 1]
2. [Step 2]
3. [Observe: bug happens]

---

### Expected Behavior
[What should happen instead]

---

### Investigation

**Affected Files:**
- [file1.go] - [why it's relevant]
- [file2.go] - [why it's relevant]

**Root Cause:**
[After investigation - why this bug occurs]

**Related Code:**
```[language]
// The problematic code
[code snippet]
```

---

### Fix Approach

**Option 1 (Recommended):**
[Description of fix approach]

**Option 2 (Alternative):**
[Alternative approach if applicable]

---

### Implementation Rules
- [Constraint 1]
- [Constraint 2]

---

### Verification
- [ ] Bug no longer reproduces
- [ ] Related functionality unaffected
- [ ] Unit tests pass
- [ ] Integration tests pass
- [ ] Edge cases handled
```

---

## API Endpoint Template

For implementing new API endpoints:

```markdown
## New Endpoint: [METHOD] [/path]
**Ticket:** [JIRA-XXX]

---

### Endpoint Specification

**Method:** [GET/POST/PUT/PATCH/DELETE]
**Path:** [/api/v1/resource/:id]
**Auth:** [Required/Optional/None]
**Permissions:** [List of required permissions]

---

### Request

**Path Parameters:**
| Param | Type | Required | Description |
|-------|------|----------|-------------|
| id | string | Yes | Resource ID |

**Query Parameters:**
| Param | Type | Required | Default | Description |
|-------|------|----------|---------|-------------|
| limit | int | No | 20 | Page size |

**Request Body:**
```json
{
  "field1": "string (required)",
  "field2": "number (optional)"
}
```

---

### Response

**Success (200):**
```json
{
  "data": {
    "id": "string",
    "field1": "value"
  }
}
```

**Error (400):**
```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Field 'field1' is required"
  }
}
```

---

### Implementation Checklist
- [ ] Route registration
- [ ] Request validation
- [ ] Authorization check
- [ ] Business logic
- [ ] Response formatting
- [ ] Error handling
- [ ] Logging
- [ ] Tests
```

---

## Database Migration Template

```markdown
## Migration: [Description]
**Ticket:** [JIRA-XXX]

---

### Schema Changes

**New Table:**
```sql
CREATE TABLE table_name (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  field1 VARCHAR(255) NOT NULL,
  created_at TIMESTAMP DEFAULT NOW()
);
```

**Alter Table:**
```sql
ALTER TABLE existing_table
ADD COLUMN new_field VARCHAR(255);
```

---

### Data Migration
[If data needs to be migrated]

---

### Rollback Plan
```sql
-- Rollback script
DROP TABLE IF EXISTS table_name;
```

---

### Verification
- [ ] Migration runs successfully
- [ ] Rollback works
- [ ] Existing data preserved
- [ ] Application still works
```

---

## Refactoring Template

```markdown
## Refactor: [What's being refactored]
**Ticket:** [JIRA-XXX]
**Reason:** [Why refactoring is needed]

---

### Current State
[Description of current implementation problems]

**Current Code:**
```[language]
// Existing problematic code
```

---

### Target State
[Description of desired state after refactoring]

**Proposed Structure:**
```[language]
// Proposed new structure
```

---

### Refactoring Steps
1. [ ] [Step 1]
2. [ ] [Step 2]
3. [ ] [Step 3]

---

### Risks
- [Risk 1 and mitigation]
- [Risk 2 and mitigation]

---

### Verification
- [ ] All existing tests pass
- [ ] No behavior changes
- [ ] Performance maintained or improved
```
