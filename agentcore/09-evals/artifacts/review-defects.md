# defects pass, gpt-5.6-sol

### 1. Major — The customer bearer token is still sent through Cognito `ClientMetadata`

**File:** `agentcore/09-evals/exchange/handler.py`

> `ClientMetadata={"subject_token": subject_token, "grant": TOKEN_EXCHANGE_GRANT},`

The source itself acknowledges:

> “Cognito's API reference says not to send sensitive information in ClientMetadata ... and a bearer token is sensitive.”

This deployable stack nevertheless places the raw customer access token in a field Cognito explicitly says is not encrypted, validated, or stored securely. Labeling the exchange a teaching component does not remove the credential exposure.

**Fix:** Pass only a random, short-lived, single-use handle in `ClientMetadata`. Have the verify trigger validate the challenge token and store the verified claims under that handle in an encrypted TTL store; have the pre-token trigger atomically consume the record. Alternatively, use a managed IdP with supported token exchange.

---

### 2. Major — The figures evaluator can use evidence produced after the answer it is scoring

**File:** `agentcore/09-evals/evaluator/handler.py`

> `elif tool == LIST_ORDERS:`  
> `    support |= read_figures(text)`

The evaluator receives all spans in the session but applies neither a trace restriction nor a timestamp cutoff to `list_orders` results. Consequently, when scoring an earlier trace, an order result from a later turn can retroactively support a figure in the earlier answer. A hallucinated figure can therefore pass if it happens to appear in a subsequent tool result.

This does not implement the post’s claimed provenance check:

**File:** `agentcore/09-evals/POST.md`

> “every calculated figure in its reply appears in what a tool returned”

Evidence returned after the reply cannot support that reply.

**Fix:** First identify the final answer and its timestamp, then accept tool evidence only from successful calls completed before that answer. Keep `run_python` restricted to the target trace, and permit order-list evidence only from the target or preceding serialized traces—not later traces. Add a test where a later turn returns the previously unsupported figure.

---

### 3. Major — The default model is Legacy, while validation rejects active successor families

**File:** `agentcore/09-evals/terraform/variables.tf`

> `default = "us.anthropic.claude-opus-4-5-20251101-v1:0"`

> `claude-(sonnet|haiku|opus)-4-5-...`

Claude Opus 4.5 is now a Legacy Bedrock model. New or inactive accounts can therefore encounter the same access failure already captured for Sonnet 4.5. In addition, the validation permits only Claude 4.5 profiles, preventing users from selecting an active successor model outside that naming pattern.

The captured successful run only establishes that this account could invoke Opus 4.5 at that time; it does not support it as a currently deployable default.

**Fix:** Change the runtime default to a currently Active inference profile available in the target Region. Relax validation to accept supported system inference-profile IDs rather than hard-coding the Claude 4.5 family. Apply the same lifecycle review to the judge default.

---

### 4. Minor — The “every figure came from a tool” description remains factually inaccurate

**Files:** `agentcore/09-evals/README.md`, `agentcore/09-evals/terraform/evaluations.tf`

> “every figure in the answer came from a tool”

> `description = "Checks that each figure in a reply appears in what a tool returned..."`

The implementation intentionally exempts identifiers and date forms, accepts the trace year without a tool result, and rejects short whole numbers found in order rows. The tests demonstrate both mismatches:

**File:** `agentcore/09-evals/evaluator/test_handler.py`

> `assert h.unsupported(spans + [answer("Order 1059 had 2 items.")], TRACE) == ["2"]`

> `assert h.unsupported([answer("Nothing yet in 2026.")], TRACE) == []`

Thus not every accepted figure came from a tool, and not every figure that came from a tool is accepted. The detailed README notes disclose these limitations, but the summary and evaluator metadata still make a stronger claim.

**Fix:** Consistently describe it as a lexical heuristic for unsupported calculated-number strings, including its year/date/identifier exemptions and treatment of short integers. Update the README summary and evaluator description; version the evaluator if its service-side metadata must be replaced.

not ready
