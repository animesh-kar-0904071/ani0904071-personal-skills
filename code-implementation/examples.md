# Code Implementation Examples

Real-world examples of well-structured implementation prompts.

---

## Example 1: Bug Fix (Go Backend)

```markdown
## Task: Fix password reset token validation

**Source:** JIRA-4567
**Type:** Bug Fix

---

### Problem
Password reset tokens are always rejected even when valid.

### Expected Behavior
If the token exists and is not expired, allow the user to reset password.

---

### Project Context

**Tech Stack:**
- Go 1.21
- Echo framework
- PostgreSQL
- GORM

**Project Structure:**
- handlers/ - HTTP handlers
- services/ - Business logic
- repositories/ - Data access
- models/ - GORM models

---

### Relevant Files

**Read for patterns:**
- services/authService.go (existing auth patterns)

**Modify:**
- services/passwordResetService.go
- handlers/passwordResetHandler.go

---

### Requirements

1. Validate reset token exists in database
2. Check token expiry timestamp (24h validity)
3. Allow password update if valid
4. Hash password using bcrypt
5. Remove token after successful reset
6. Return appropriate errors for:
   - Token not found (404)
   - Token expired (400)
   - Invalid new password (400)

---

### Implementation Rules

- Follow existing service pattern in authService.go
- Use existing password hashing utility
- Do not change database schema
- Keep functions modular and testable
- Add structured logging

---

### Test Cases

| Scenario | Input | Expected |
|----------|-------|----------|
| Valid token | Existing, non-expired | Password updated, token deleted |
| Invalid token | Non-existent token | 404 error |
| Expired token | Token older than 24h | 400 "Token expired" |
| Weak password | "123" | 400 validation error |
```

---

## Example 2: New Feature (TypeScript/Angular)

```markdown
## Task: Implement user email verification

**Source:** JIRA-1234
**Type:** New Feature

---

### Goal
Create an API endpoint and UI flow that verifies a user's email using a token sent via email.

---

### Project Context

**Tech Stack:**
- Angular 17
- Node.js/Express backend
- PostgreSQL
- Prisma ORM

**Frontend Structure:**
- src/app/auth/ - Auth-related components
- src/app/shared/ - Shared components
- src/app/core/services/ - API services

**Backend Structure:**
- routes/
- controllers/
- services/
- prisma/

---

### Relevant Files

**Backend - Read:**
- services/authService.ts (auth patterns)
- controllers/authController.ts (handler patterns)

**Backend - Create:**
- services/emailVerificationService.ts
- routes/verificationRoutes.ts

**Frontend - Read:**
- src/app/auth/login/ (auth flow patterns)

**Frontend - Create:**
- src/app/auth/verify-email/

---

### Requirements

#### Backend
1. GET /api/auth/verify-email?token=xxx
2. Validate token from database
3. If valid:
   - Mark email_verified = true
   - Delete verification token
   - Return success
4. If invalid: Return 400 with message
5. If expired: Return 400 "Token expired"

#### Frontend
1. Route: /verify-email?token=xxx
2. On load: Call verification API
3. Show loading state
4. On success: Show success message, redirect to login
5. On error: Show error with retry option

---

### Implementation Rules

- Follow existing service-controller pattern
- Use async/await
- Use existing Angular HTTP interceptors
- Follow project linting rules
- Reuse existing token utility from utils/token.ts

---

### Test Cases

| Scenario | Expected Result |
|----------|-----------------|
| Valid token | Email verified, redirect to login |
| Invalid token | Error message displayed |
| Expired token | "Token expired" message |
| Network error | Retry option shown |
```

---

## Example 3: From Pasted Jira Content

**User pastes:**
> **MEGA-2457: Add reasoning display to AI chat**
> 
> Description:
> When the AI returns a response with reasoning (thinking process), we should display it in a collapsible section above the answer.
> 
> Acceptance Criteria:
> - Reasoning appears in a collapsible "Thinking" section
> - Collapsed by default
> - Styled consistently with existing chat UI
> - Only shows if reasoning is present

**Extracted implementation prompt:**

```markdown
## Task: Add reasoning display to AI chat

**Source:** MEGA-2457
**Type:** New Feature

---

### Goal
Display AI reasoning (thinking process) in a collapsible section when present in responses.

---

### Requirements (from Acceptance Criteria)

1. Add collapsible "Thinking" section above AI answer
2. Collapsed by default
3. Style matches existing chat UI
4. Only render if reasoning is present

---

### Relevant Files

**Read for patterns:**
- src/app/chat/message-bubble/
- src/app/shared/collapsible/

**Modify:**
- src/app/chat/ai-message/ai-message.component.ts
- src/app/chat/ai-message/ai-message.component.html
- src/app/chat/ai-message/ai-message.component.scss

---

### Implementation Rules

- Use existing CollapsibleComponent from shared
- Follow existing chat message styling patterns
- Use @if for conditional rendering
- No new dependencies

---

### Test Cases

| Scenario | Expected |
|----------|----------|
| Response with reasoning | Collapsible section shown |
| Response without reasoning | No thinking section |
| Click to expand | Reasoning text visible |
| Click to collapse | Reasoning hidden |
```

---

## Example 4: Quick Task (Minimal Context)

**User says:**
> Add a GET /api/users/:id endpoint that returns user profile

**Response structure:**

```markdown
## Task: Add GET /api/users/:id endpoint

**Type:** New Feature

---

### Investigation Needed

Before implementing, I need to:
1. Find existing endpoint patterns in this project
2. Identify the User model/schema
3. Check authentication requirements

Let me search for existing patterns...

[After investigation]

---

### Implementation Plan

Based on existing patterns in `handlers/productHandler.go`:

**Create:** handlers/userHandler.go

```go
func (h *Handler) GetUser(c echo.Context) error {
    id := c.Param("id")
    
    user, err := h.userService.GetByID(c.Request().Context(), id)
    if err != nil {
        if errors.Is(err, ErrNotFound) {
            return c.JSON(404, ErrorResponse{Message: "User not found"})
        }
        return c.JSON(500, ErrorResponse{Message: "Internal error"})
    }
    
    return c.JSON(200, user.ToPublicProfile())
}
```

**Register route:**
```go
api.GET("/users/:id", handler.GetUser)
```

---

### Follow-up
- [ ] Add tests
- [ ] Document in API spec
- [ ] Consider caching for frequently accessed profiles
```

---

## Example 5: Refactoring Task

```markdown
## Task: Extract email sending to separate service

**Source:** Tech debt discussion
**Type:** Refactor

---

### Current State
Email sending logic is scattered across:
- authController.ts (password reset)
- userController.ts (welcome email)
- orderController.ts (order confirmation)

Each duplicates SMTP configuration and template rendering.

---

### Target State
Single EmailService that:
- Centralizes SMTP configuration
- Handles template rendering
- Provides typed methods for each email type
- Adds proper error handling and retries

---

### Files to Create
- services/emailService.ts
- services/emailService.test.ts
- templates/emails/ (move existing templates)

### Files to Modify
- authController.ts (use new service)
- userController.ts (use new service)
- orderController.ts (use new service)

---

### Implementation Rules
- No behavior changes to existing functionality
- All existing email tests must pass
- Add retry logic with exponential backoff
- Add structured logging

---

### Refactoring Steps
1. [ ] Create EmailService with basic send method
2. [ ] Add template rendering
3. [ ] Migrate password reset email
4. [ ] Migrate welcome email
5. [ ] Migrate order confirmation
6. [ ] Remove old inline email code
7. [ ] Add comprehensive tests
```
