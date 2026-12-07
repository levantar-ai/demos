# defects pass, gpt-5.6-sol

### 1. Major — The gate can pass when an entire scenario is missing

**Files:** `agentcore/09-evals/evals/gate.py`, `agentcore/09-evals/POST.md`

> `for scenario in scenario_results:`

> “The gate also counts the scores … and fails on an error or a missing score.”

`score()` validates score counts only for scenario results that the runner returned. It never compares returned scenario IDs with `expected`. If one of the four scenarios is omitted entirely, the remaining scenarios can all score 1.0 and the gate passes. Duplicate or unknown scenario results are likewise not rejected.

**Fix:** Before scoring, compare a `Counter` of returned scenario IDs with the expected scenario IDs, requiring each exactly once. Record missing, duplicate and unknown scenarios as problems. Add tests for an omitted scenario and a duplicated scenario.

---

### 2. Major — Reusing a Cognito username allows an old token to access the reused customer identity

**Files:** `agentcore/09-evals/exchange/triggers.py`, `agentcore/09-evals/agent/main.py`

> `"customer_id": claims["username"],`

> “an administrator can delete a username and create it again for someone else”

Order authorization uses the mutable/reusable Cognito username, while the customer token is validated offline. A still-valid token issued before deletion remains cryptographically valid and can be exchanged again. If `c-1000` is recreated for another person, the old token still mints `customer_id=c-1000`, and Cedar permits access to that customer ID’s orders. Keying memory by `sub` does not protect the order service.

This also weakens the post’s claim that Cedar bounds the agent to the signed-in customer’s orders: Cedar correctly compares the claim, but the claim is not bound to the current owner of the username.

**Fix:** Authorize orders using the immutable Cognito `sub`, or resolve `sub` to a business customer ID through trusted storage and verify that the binding is current during every exchange. Include a binding/version check so tokens issued before reassignment are rejected. The minted `customer_sub` claim is already available but currently unused by Cedar and the order store.

---

### 3. Major — A customer bearer token is put in Cognito `ClientMetadata`

**File:** `agentcore/09-evals/exchange/handler.py`

> `ClientMetadata={"subject_token": subject_token, "grant": TOKEN_EXCHANGE_GRANT},`

The code itself notes AWS’s warning:

> “Cognito's API reference says not to send sensitive information in ClientMetadata … and a bearer token is sensitive.”

Cognito does not treat `ClientMetadata` as protected credential material: it does not validate, store securely, or encrypt the value as sensitive data. The implementation nevertheless places a reusable customer access token there and exposes it to the trigger path.

**Fix:** Put only a random, short-lived, single-use handle in `ClientMetadata`. Store the verified claims under that handle in an encrypted TTL store, have the verification trigger mark the record valid, and have the pre-token trigger atomically consume it. Prefer a managed identity provider with supported RFC 8693 token exchange for a non-demo deployment.

---

### 4. Minor — The registered figures-evaluator description overstates what it checks

**Files:** `agentcore/09-evals/terraform/evaluations.tf`, `agentcore/09-evals/evaluator/handler.py`

> `description = "Checks that each figure in a reply appears in what a tool returned..."`

The evaluator intentionally does not check every figure. It excludes identifiers and several date forms, accepts the trace year without a tool returning it, and accepts only decimals or sufficiently long integers from order rows:

> `support.add(str(datetime.fromtimestamp(...).year))`

> `return {f for f in figures_in(text) if "." in f or len(f) >= READ_FIGURE_DIGITS}`

The README’s detailed notes describe these exceptions, but the description registered with AgentCore remains factually inaccurate.

**Fix:** Describe it as a lexical heuristic over selected numerical strings, using current-turn code output, prior order-list output and the trace year, with the date/identifier and short-integer exclusions. Because the evaluator is referenced by an enabled online evaluation, create a new evaluator version when changing the description.

not ready
