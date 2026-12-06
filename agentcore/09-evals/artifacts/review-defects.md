# defects pass, gpt-5.6-sol

### 1. Major — The gate still permits missing scores for individual turns

**File:** `agentcore/09-evals/evals/gate.py`

> `scored = set()`  
> `...`  
> `values[evaluator.evaluator_id].append(entry["value"])`  
> `scored.add(evaluator.evaluator_id)`  
> `...`  
> `if evaluator not in scored`

The fix detects an evaluator missing from an entire scenario, but not a partial result within a multi-turn scenario. The dataset has five traces across four scenarios. For TRACE-level evaluators such as Correctness, the custom judge and the figures evaluator, one numeric result in the two-turn scenario marks that evaluator as `scored`, even if the second trace produced no result. The passing result can therefore hide a missing turn.

This contradicts the post’s claim:

**File:** `agentcore/09-evals/POST.md`

> “An evaluator that returns an error or no score fails the gate as well.”

**Fix:** Validate expected result targets, not just evaluator IDs. Require one result for every trace for TRACE-level evaluators and one result per scenario for SESSION-level evaluators. Prefer matching returned trace IDs to the scenario’s expected trace IDs so duplicates cannot satisfy the count. Keep only the documented no-trajectory exemption.

---

### 2. Major — The figures evaluator still does not implement the stated “every figure was returned by a tool” check

**Files:** `agentcore/09-evals/POST.md`, `agentcore/09-evals/evaluator/handler.py`

> “the agent has checked that every figure in its reply appears in what a tool returned”

> `return {"label": "PASS", "value": 1.0, "explanation": "Every figure in the answer was returned by a tool."}`

The implementation deliberately does something narrower and can produce both kinds of error:

- It accepts the trace year without any tool returning it:
  > `support.add(str(datetime.fromtimestamp(...).year))`
- It excludes identifiers and several date forms from checking.
- It accepts only decimals or whole numbers with at least three digits from order rows:
  > `return {f for f in figures_in(text) if "." in f or len(f) >= READ_FIGURE_DIGITS}`

The tests demonstrate the contradiction:

**File:** `agentcore/09-evals/evaluator/test_handler.py`

> `assert h.unsupported(spans + [answer("Order 1059 had 2 items.")], TRACE) == ["2"]`

Here `2` was returned by the order tool, but the evaluator fails it.

> `assert h.unsupported([answer("Nothing yet in 2026.")], TRACE) == []`

Here `2026` was not returned by any tool, but the evaluator passes it.

The Terraform metadata is also knowingly inaccurate:

**File:** `agentcore/09-evals/terraform/evaluations.tf`

> `description = "Checks that every figure in an answer was returned by a tool in the same turn"`

Order-row values from earlier traces in the session are accepted.

**Fix:** Either implement structured provenance from `run_python` and order tools, or consistently describe this as a lexical heuristic for unsupported calculated-number strings. Update the evaluator label, explanation, post, README and Terraform description to document the year/date/identifier exemptions, short-integer false negatives, and reuse of order results from earlier turns. Because the evaluator is locked by online evaluation, create a versioned replacement and move the online configuration to it.

---

### 3. Major — The raw customer bearer token is still passed through Cognito `ClientMetadata`

**File:** `agentcore/09-evals/exchange/handler.py`

> `ClientMetadata={"subject_token": subject_token, "grant": TOKEN_EXCHANGE_GRANT}`

The source itself acknowledges the issue:

> “Cognito's API reference says not to send sensitive information in ClientMetadata (it is not stored, validated or encrypted by Cognito), and a bearer token is sensitive.”

This deployable stack nevertheless sends the customer’s access token through that field. The fact that the component is labelled “TEACHING” does not remove the credential-handling risk, and the limitation is not prominently disclosed in the post or README.

**Fix:** Implement the mitigation already described in the source: place verified claims in a short-lived encrypted store under a random, single-use handle; pass only that handle in `ClientMetadata`; have the pre-token trigger atomically consume and delete it. Continue validating the challenge answer independently. At minimum, do not present this exchange component as suitable beyond a synthetic demo until that is implemented.

---

### 4. Major — The default runtime model is also Legacy, and the lifecycle rule is stated incorrectly

**Files:** `agentcore/09-evals/README.md`, `agentcore/09-evals/terraform/variables.tf`

> “Bedrock now marks Claude Sonnet 4.5 ... as legacy and refuses it to an account that has not used it in the last 30 days”

> `default = "us.anthropic.claude-opus-4-5-20251101-v1:0"`

AWS’s published Legacy-model policy uses a 15-day recent-use criterion and describes access as potentially being removed; the observed 30-day provider error in `artifacts/README.md` does not establish a universal AWS rule. More importantly, Claude Opus 4.5 is itself now Legacy. A new or inactive account can therefore encounter the same failure with the current default.

The validation also prevents choosing an active successor outside the Claude 4.5 naming pattern:

> `claude-(sonnet|haiku|opus)-4-5-...`

**Fix:** Select an currently Active Bedrock inference profile for both runtime and judge defaults. Relax validation so supported active successor models can be supplied, and describe the lifecycle behavior using AWS’s current documented wording rather than generalizing the one captured provider error.

not ready
