# defects pass, gpt-5.6-sol

### 1. Major — A raw customer bearer token is placed in Cognito `ClientMetadata`

**File:** `agentcore/09-evals/exchange/handler.py`

> `ClientMetadata={"subject_token": subject_token, "grant": TOKEN_EXCHANGE_GRANT},`

The accompanying comment correctly notes that Cognito says not to put sensitive information in `ClientMetadata`. The deployed implementation nevertheless puts the customer’s access token there. Cognito does not encrypt, validate, or securely store this field as sensitive credential material.

**Fix:** Put only a random, short-lived, single-use handle in `ClientMetadata`. After validating the challenge answer, store the verified claims under that handle in an encrypted TTL store; have the pre-token trigger atomically consume them. Alternatively, use an IdP with supported token exchange rather than this custom flow.

---

### 2. Major — Recreating a Cognito username can expose the new customer’s orders to an old token

**Files:** `agentcore/09-evals/agent/main.py`, `agentcore/09-evals/exchange/triggers.py`

> “an administrator can delete a username and create it again for someone else”

> `"customer_id": claims["username"],`

The code recognizes that usernames can be reassigned, but order authorization continues to use that username as the tenant identity. Runtime JWT validation and `subject.validate()` are offline signature/claim checks; they do not verify that the token’s `sub` is still the current owner of the username. A still-valid token issued before deletion can therefore be exchanged again and obtain `customer_id=c-1000`, allowing access to orders assigned to a newly created `c-1000` user.

Keying memory by `sub` avoids this problem for memory but not for the order service or Cedar policy.

**Fix:** Use an immutable tenant binding, preferably the Cognito `sub`, for order ownership and Cedar authorization. If business customer IDs must remain separate, maintain and validate a current `sub`-to-customer binding in trusted storage during exchange, including a binding/version check that invalidates tokens issued before reassignment.

---

### 3. Major — The default runtime model is Legacy, and validation prevents selecting active successor families

**File:** `agentcore/09-evals/terraform/variables.tf`

> `default = "us.anthropic.claude-opus-4-5-20251101-v1:0"`

> `claude-(sonnet|haiku|opus)-4-5-...`

Claude Opus 4.5 is now a Legacy Bedrock model. New or inactive accounts can therefore fail with the same provider lifecycle error already recorded for Sonnet 4.5. The validation also permits only Claude 4.5 IDs, preventing users from selecting an active successor family without editing the module.

The captured successful deployment proves only that this account could invoke Opus 4.5 at the time of that run.

**Fix:** Set the runtime default to a currently Active inference profile available in the target Region. Remove or broaden the family-specific regex and let the `aws_bedrock_inference_profile` lookup and service validation reject unsupported IDs. Apply the same lifecycle review to `judge_model_id`.

---

### 4. Minor — Claims that the post-08 agent is unchanged are false because its model changed

**Files:** `agentcore/09-evals/LINKEDIN-POST.md`, `agentcore/09-evals/README.md`

> “This time nothing in the agent changes.”

> “Demo 08's agent, unchanged”

The artifacts and `POST.md` state that demos 06–08 used Claude Sonnet 4.5 while this demo uses Claude Opus 4.5. Changing the foundation model changes the agent even if its Python code is byte-for-byte identical.

**Fix:** Say that no application code changes, while explicitly noting the model migration from Sonnet 4.5 to Opus 4.5.

---

### 5. Minor — The figures evaluator is described more strongly than it behaves

**Files:** `agentcore/09-evals/README.md`, `agentcore/09-evals/terraform/evaluations.tf`, `agentcore/09-evals/evaluator/handler.py`

> “the figures in the answer appear in what a tool returned”

> `description = "Checks that each figure in a reply appears in what a tool returned..."`

The implementation intentionally:

- excludes identifiers and several date forms;
- accepts the trace year without a tool returning it;
- rejects short whole numbers found in order rows.

The tests demonstrate both mismatches: `2026` can pass with no tool result, while an `items: 2` tool result does not support the answer’s `2`. Therefore it does not check that every figure came from a tool.

**Fix:** Describe it as a lexical heuristic for selected calculated-number strings, using current-trace code output, prior order-list output, and the trace year, with documented identifier/date and short-integer rules. Updating the service-side evaluator description will require a new evaluator version because the online evaluator locks it.

not ready
