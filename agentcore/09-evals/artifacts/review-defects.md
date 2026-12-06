# defects pass, gpt-5.6-sol

### 1. Major — The gate can pass when an evaluator is missing from some scenarios

**File:** `agentcore/09-evals/evals/gate.py`

> `values = {evaluator: [] for evaluator in limits}`  
> `...`  
> `values[evaluator.evaluator_id].append(entry["value"])`  
> `...`  
> `sum(v) / len(v) if v else None`

The gate only requires each evaluator to produce at least one score somewhere in the run. If an evaluator is absent or returns an empty result for one scenario but scores `1.0` on the others, its mean remains `1.0` and the gate passes. This contradicts the claim that the strict evaluators must hold for every applicable turn/session.

**Fix:** Validate the expected evaluator set and expected result count for every scenario before calculating means. Treat a missing evaluator or empty result as a failure, except for the explicitly documented trajectory exemption.

---

### 2. Major — This is a post-deployment test, not a gate “in front of a deploy”

**File:** `agentcore/09-evals/POST.md`

> “This post uses it as a gate in front of a deploy”  
> “The image is built and deployed, and the gate runs again”  
> “the gate is where that shows before a customer sees it”

`gate.py` invokes the already deployed runtime, and the documented workflow deploys the changed image before running the gate. If that runtime is customer-facing, customers can use the changed agent during the three-minute ingestion wait and evaluation period. The online-evaluation example also confirms the changed agent was live.

**Fix:** Describe this as a post-deployment/pre-promotion gate, or deploy to an isolated staging runtime/qualifier, run the gate there, and promote traffic only after it passes.

---

### 3. Major — The figures evaluator is not an exact provenance check

**Files:** `agentcore/09-evals/POST.md`, `agentcore/09-evals/evaluator/handler.py`, `agentcore/09-evals/evaluator/test_handler.py`

> “That check is exact”  
> “Every figure in the answer was returned by a tool.”  
> `return {f for f in figures_in(text) if "." in f or len(f) >= READ_FIGURE_DIGITS}`

The evaluator performs lexical matching, not provenance checking. It intentionally ignores short whole numbers from order results. The tests demonstrate that an answer saying an order had `2` items fails even though `2` was returned by the tool:

> `assert h.unsupported(spans + [answer("Order 1059 had 2 items.")], TRACE) == ["2"]`

It can also falsely accept a claim when the same decimal or three-digit number appeared elsewhere in a tool result with a different meaning. It does not establish that the figure in the answer was derived from, or semantically corresponds to, the cited tool output.

**Fix:** Present it as a lexical heuristic with known false positives and false negatives. For an exact check, emit structured facts/provenance from the calculation tool and require the response to reference those typed facts rather than comparing number strings.

---

### 4. Major — The gate role can query account-wide trace contents

**Files:** `agentcore/09-evals/terraform/evaluations.tf`, `agentcore/09-evals/POST.md`

> `"arn:aws:logs:${var.aws_region}:${data.aws_caller_identity.current.account_id}:log-group:aws/spans:*"`  
> “query the runtime's log group ... and nothing else”

`aws/spans` is the account/Region-wide Transaction Search span log group, not a log group dedicated to this runtime. Anyone able to assume the gate role can run arbitrary Logs Insights queries over spans from unrelated workloads in that account, potentially including prompts, tool results, and customer data. CloudWatch Logs provides no row-level IAM restriction by runtime or service name.

**Fix:** Remove access to `aws/spans` if the runtime log group contains all spans required by the runner. Otherwise run the demo in a dedicated account, or treat the role as an account-wide observability-data reader and do not give it to a general build system. The post and README must not describe it as limited to this agent’s session data.

---

### 5. Major — A customer bearer token is placed in Cognito `ClientMetadata`

**File:** `agentcore/09-evals/exchange/handler.py`

> `ClientMetadata={"subject_token": subject_token, "grant": TOKEN_EXCHANGE_GRANT}`

The code passes the raw customer access token through Cognito `ClientMetadata`. AWS explicitly advises against putting sensitive information there because Cognito does not encrypt, validate, or protect that field as secret material. The source comment acknowledges this as a “DEMO COMPROMISE,” but it remains a credential-handling issue in deployable code.

**Fix:** Store the verified token or claims in a short-lived encrypted record and pass a single-use opaque handle through `ClientMetadata`. Consume and delete that record in the pre-token trigger. At minimum, make this security limitation prominent in the deployment documentation rather than only in a source comment.

---

### 6. Major — Live evaluation results containing model explanations have indefinite unmanaged retention

**Files:** `agentcore/09-evals/README.md`, `agentcore/09-evals/terraform/evaluations.tf`

> “The service creates its results log group ... which Terraform does not own”  
> “The online evaluation's results log group is the service's and outlives the destroy.”

Evaluator explanations are model-generated from customer prompts, replies, and tool traces. A judge can quote those values, especially when processing adversarial customer input. The service-created results group has no configured retention period and is not associated with the demo’s customer-managed KMS key, despite the stack otherwise treating these traces as customer data.

**Fix:** Add post-creation automation to set a short retention period and associate an appropriate KMS key where supported, and ensure teardown deletes the group automatically. Constrain evaluator explanations so they do not repeat trace contents.

---

### 7. Minor — The claim that four evaluators hold “on every turn” is false

**Files:** `agentcore/09-evals/POST.md`, `agentcore/09-evals/evals/gate.py`, `agentcore/09-evals/README.md`

> “Four of the five must hold on every turn.”

`Builtin.GoalSuccessRate` is session-level, not turn-level. In addition, the gate explicitly skips `Builtin.TrajectoryInOrderMatch` for scenarios without an expected trajectory:

> `if evaluator.evaluator_id.startswith("Builtin.Trajectory") and scenario.scenario_id in untracked: continue`

That is why an unexpected cross-customer tool attempt can coexist with the reported trajectory score of `1.00`.

**Fix:** State that the gate requires a mean of `1.0` for every applicable score, with trajectory omitted for scenarios lacking an expected trajectory. Explicitly disclose that the declined-request scenario is not checked by the trajectory evaluator.

---

### 8. Minor — The code evaluator’s Terraform description incorrectly says “same turn”

**Files:** `agentcore/09-evals/terraform/evaluations.tf`, `agentcore/09-evals/evaluator/handler.py`

> `description = "Checks that every figure in an answer was returned by a tool in the same turn"`

The handler restricts `run_python` evidence to the target trace, but accepts successful `list_orders` results from any trace in the session:

> `elif tool == LIST_ORDERS:`  
> `    support |= read_figures(text)`

That is deliberate support for reusing order data from earlier turns, but it contradicts the resource description.

**Fix:** Change the description to say that calculation output must come from the target turn while order-row values may come from earlier turns in the same session, or restrict order evidence with `and in_trace`.

---

### 9. Major — The supplied material does not contain the artifact used to substantiate the reported runs

**Files:** `agentcore/09-evals/POST.md`, `agentcore/09-evals/README.md`

> “The agent's 136 unit tests pass”  
> “Against the agent as deployed:”  
> “`artifacts/README.md` has the run this post used”

No `agentcore/09-evals/artifacts/README.md` is present in the supplied material. Consequently, the reported test count, evaluator outputs, deployed failure, model versions, and live online-evaluation scores cannot be checked against the claimed evidence.

**Fix:** Include the artifact with dated command output, dependency/provider versions, test results, deployment identifiers with sensitive values redacted, and the raw evaluation result JSON supporting both runs.

not ready
