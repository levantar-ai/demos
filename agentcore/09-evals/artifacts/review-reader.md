# reader pass, gpt-5.6-sol

Checked against current AWS documentation and SDK behavior as of **December 6, 2026**.

## 1. Claims that are wrong

- **The no-tool scenario is not validly covered by `Builtin.TrajectoryInOrderMatch`.** Current dataset-runner documentation says that when a trajectory evaluator is selected, **every scenario must provide a non-empty `expected_trajectory`**. More importantly, an omitted trajectory does not assert “no calls”; it leaves the unauthorized call unchecked, exactly as the post’s changed-agent example demonstrates. Put no-tool scenarios in a separate evaluation using an assertion or custom code evaluator. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/dataset-evaluations-schema.html?utm_source=openai))

- **The stated gate-role permissions are incomplete.** The post says the role can query only the runtime log group, invoke one model and one Lambda, and score the evaluators “and nothing else.” The current CloudWatch collector queries both `aws/spans` and the agent log group. The SDK runner also calls the control-plane `GetEvaluator` API to discover each evaluator’s level. The role therefore needs corresponding CloudWatch access and `bedrock-agentcore:GetEvaluator`, in addition to `Evaluate`, Bedrock and Lambda permissions. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/dataset-evaluations-on-demand.html))

- **“The same evaluators then score live sessions” is inaccurate in the TL;DR.** The live configuration described later uses the two custom evaluators plus `Builtin.Helpfulness`; it does not use the gate’s Correctness, GoalSuccessRate and trajectory evaluator with their golden-data semantics. Ground-truth-dependent custom evaluators cannot be used online, and built-ins such as Correctness change behavior when ground truth is absent. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/ground-truth-evaluations.html))

## 2. Claims stronger than the shown evidence supports

- **“An agent that is already traced needs nothing more.”** It must use supported instrumentation or semantic conventions, have AgentCore observability and CloudWatch Transaction Search configured, emit the required span content, and wait for ingestion. Ordinary application tracing is not automatically sufficient. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/ondemand-evaluations-prereqs.html))

- **“Returns a number and an explanation” is too general.** Custom evaluators may use categorical scales, while a code evaluator’s numeric `value` and `explanation` are optional. It is true for the evaluators shown, not for AgentCore Evaluations generally. ([github.com](https://github.com/hashicorp/terraform-provider-aws/blob/main/website/docs/r/bedrockagentcore_evaluator.html.markdown?utm_source=openai))

- **The figures evaluator proves textual occurrence, not factual support.** A number appearing somewhere in a tool result does not prove that the reply uses it in the right context, unit or calculation. Numbers in error messages, dates, IDs or unrelated records can create false passes; formatting differences can create false failures.

- **“Returns the same answer every time” is only established if all omitted helpers are pure and the Lambda reads no external state.** The shown handler suggests determinism, but the implementations of `_spans()` and `unsupported()` are not shown in the post.

## 3. What a reproducing reader would trip over

- **The described mixed dataset conflicts with the current trajectory-dataset requirement.** The friend scenario needs redesign or separation before using the current documented dataset runner. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/dataset-evaluations-schema.html?utm_source=openai))
- **The fixed 180-second wait can be flaky.** AWS advises allowing **2–5 minutes** for telemetry ingestion; initial Transaction Search enablement can take about ten minutes. Polling with a timeout is safer than relying solely on one sleep. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/ondemand-evaluations-prereqs.html))
- **IAM setup is underspecified:** access to both relevant log groups, `GetEvaluator`, `Evaluate`, the exact judge model or inference profile, and the exact Lambda are required. The agent invoker also needs whatever is required to acquire and refresh the “customer token.” ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/dataset-evaluations-on-demand.html))
- **Versions should be stated.** Ground-truth support for `OnDemandEvaluationDatasetRunner` was added in AgentCore SDK 1.5.0, and the Terraform resources require a sufficiently recent AWS provider. Without pins, examples may fail or change behavior. ([github.com](https://github.com/aws/bedrock-agentcore-sdk-python/blob/main/CHANGELOG.md?utm_source=openai))
- **The Lambda must be in the same Region as the Evaluations resources**, and the chosen judge model must be available and authorized there. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/code-based-evaluators.html))

## 4. Production gaps — scope, not defects

- **[Scope] Evaluator calibration:** validate judge results against human-labelled examples, test false positives/negatives, and run repeated trials. AWS-managed built-in evaluator configurations may be improved over time, so gate scores can drift without an agent change. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/evaluators.html?utm_source=openai))
- **[Scope] Data governance:** address PII in prompts, tool arguments/results and judge explanations; CloudWatch retention, encryption, redaction and access; and what the judge model and Lambda may receive.
- **[Scope] Operational controls:** cost budgets, model/Lambda throttling, failed-evaluation alarms, sampling bias, delayed or missing spans, and dashboards for evaluator errors as well as low scores.
- **[Scope] Release engineering:** immutable model/prompt/tool versions, staging-production parity, data fixture snapshots, canary/rollback behavior and endpoint readiness.
- **[Scope] Dataset quality:** four scenarios are a useful demonstration, not production coverage; add adversarial authorization cases, malformed tool output, partial failures, retries, multi-turn identity changes and regression cases harvested from live traffic.

## 5. Drift or unnecessary explanation

No material subject drift. The exact “136 unit tests” count adds little, and the two full command outputs plus the long judge explanation could be shortened. The maxim about putting code-checkable rules in code is also repeated in the conclusion.

**Verdict: Strong, practical demonstration, but the no-tool trajectory case and incomplete IAM/logging account prevent it from being a reliable current reproduction guide.**
