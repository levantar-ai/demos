# defects pass, gpt-5.6-sol

### 1. Major — Reused Cognito usernames let an old token access the new owner’s orders

**Files:** `agentcore/09-evals/exchange/triggers.py`, `agentcore/09-evals/terraform/cognito.tf`

> `"customer_id": claims["username"],`

> `# Usernames are Brightwell's customer ids`

Authorization is bound to a reusable username rather than the token’s immutable Cognito `sub`. A customer access token remains cryptographically valid after its user is deleted. If the same username is recreated, the old token can still be exchanged for `customer_id=c-1000`, and Cedar will authorize access to the orders now associated with that reused identifier.

**Fix:** Key order ownership directly by Cognito `sub`, or resolve `sub` to a current business-customer binding in trusted storage during every exchange. Include a binding version or revocation check so tokens issued before reassignment cannot authorize the new account.

---

### 2. Major — A reusable customer bearer token is passed through Cognito `ClientMetadata`

**File:** `agentcore/09-evals/exchange/handler.py`

> `ClientMetadata={"subject_token": subject_token, "grant": TOKEN_EXCHANGE_GRANT},`

The code correctly notes that AWS explicitly says not to put sensitive data in `ClientMetadata`, yet it places a reusable access token there. Cognito does not treat this field as protected credential material. A warning in a code comment does not remove the security defect in the deployed example.

**Fix:** Store verified claims in an encrypted, short-lived record and pass only a random, single-use handle through `ClientMetadata`. Have the pre-token trigger atomically consume that record. For production guidance, prefer an identity provider with native RFC 8693/on-behalf-of support.

---

### 3. Minor — The gate role can read results from account-wide Logs Insights queries

**Files:** `agentcore/09-evals/POST.md`, `agentcore/09-evals/terraform/evaluations.tf`

> “It can score a session with these four evaluators, query this runtime's log group, invoke that one model and that one function, and nothing else.”

> `Action = ["logs:GetQueryResults"]`  
> `Resource = "*"`

`StartQuery` is restricted to the runtime log group, but `GetQueryResults` cannot be resource-scoped. The role can retrieve the result of any account query whose query ID it knows, potentially exposing unrelated customer log data. Therefore “and nothing else” overstates the isolation.

**Fix:** Qualify the post and README to disclose the unavoidable account-wide `GetQueryResults` permission. Use a dedicated evaluation account for stronger isolation and avoid sharing unrelated Logs Insights query IDs with the gate environment.

---

### 4. Minor — The registered evaluator description overstates the check

**Files:** `agentcore/09-evals/terraform/evaluations.tf`, `agentcore/09-evals/evaluator/handler.py`

> `description = "Checks that each figure in a reply appears in what a tool returned, this turn's code or the session's order lists"`

The evaluator intentionally excludes identifiers and several date forms, accepts the trace year without a tool returning it, and accepts only decimals or sufficiently long integers from order-list output. It therefore does not check that “each figure” appears in tool output.

**Fix:** Register a new evaluator version whose description calls this a lexical heuristic over selected numerical strings, including the trace-year and identifier/date exclusions.

---

### 5. Minor — The LinkedIn claim that no policy was broken is too broad

**File:** `agentcore/09-evals/LINKEDIN-POST.md`

> “No policy was broken and no tool was misused.”

The reply violates Brightwell’s stated business rule that the agent cannot offer refunds. The evidence establishes only that no Cedar or IAM authorization policy was violated.

**Fix:** Change this to: “No Cedar or IAM authorization policy was broken, and no tool was misused.”

not ready
