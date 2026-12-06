# reader pass, gpt-5.6-sol

Checked against current AWS and HashiCorp documentation as of **December 6, 2026**.

## 1. Claims that are wrong

- **The trajectory evaluator cannot simply be omitted for the no-tool scenario in one normal dataset-runner invocation.** Current dataset rules require every scenario to contain a **non-empty** `expected_trajectory` whenever a trajectory evaluator is selected. The post must either run that evaluator against a filtered dataset/subset or replace it with a custom “no unexpected tool call” check. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/dataset-evaluations-schema.html?utm_source=openai))
- **“This runtime’s log group … is the only one the gate reads” conflicts with the SDK collector described.** `CloudWatchAgentSpanCollector` queries both the runtime log group and `aws/spans`; post 07 also says gateway, memory and Lambda spans go to `aws/spans`. The gate role therefore needs access to both unless the implementation uses unified trace delivery or a custom collector. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/dataset-evaluations-on-demand.html?utm_source=openai))

## 2. Claims stronger than the evidence supports

- **“Needs nothing more to be evaluated”** is too broad. Evaluation still depends on supported instrumentation, observability, Transaction Search, session identifiers and correctly delivered content-bearing spans. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/ondemand-evaluations-prereqs.html?utm_source=openai))
- **“The service invokes … the Lambda as whoever called it”** conflates authorization with execution identity. AWS requires the on-demand caller to have Lambda permissions, but its code-evaluator documentation describes an execution role granting the Evaluations service permission to invoke the function. State the required permissions rather than asserting the downstream principal. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/ondemand-evaluations-prereqs.html?utm_source=openai))
- **“No data leaked, because Cedar refused the call”** proves only that this backend invocation was denied. The reply/assertions support “no leak in this trace,” but Cedar denial alone does not rule out disclosure from prior context, memory, another tool or model knowledge.
- **“Evaluations cover what the model does”** should be “evaluate selected, trace-visible behaviour against the chosen evaluators.” They do not establish general correctness or security outside the dataset and sampled sessions.

## 3. What a reproducing reader would trip over

- The trajectory/no-trajectory dataset contradiction above is a blocker.
- The IAM description omits the second log group and the concrete CloudWatch Logs actions such as `StartQuery` and `GetQueryResults`. The gate also needs `Evaluate`, model invocation and Lambda invocation permissions. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/diagnose-evaluation-skill-source.html?utm_source=openai))
- A fixed **180-second sleep may be flaky**: AWS advises allowing roughly 2–5 minutes for telemetry ingestion. Polling for complete traces would be safer than relying only on elapsed time. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/ondemand-evaluations-prereqs.html?utm_source=openai))
- Online evaluation requires the exact OpenTelemetry `serviceName`; when selecting a runtime log group, spans must be delivered there rather than only to `aws/spans`. Neither detail appears in the walkthrough. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/create-online-evaluations.html?utm_source=openai))
- The text does not pin the AgentCore SDK or AWS provider version. The online-evaluation Terraform resource arrived in AWS provider v6.47.0, so older installations will report an unknown resource. ([github.com](https://github.com/hashicorp/terraform-provider-aws/issues/47210?utm_source=openai))

## 4. Production gaps — **scope, not defects**

- **Dataset quality:** four scenarios are a useful demonstration, not enough to estimate regression rates, judge agreement or prompt robustness.
- **Gate reliability:** no repeated runs, evaluator calibration, human-labelled validation set or policy for judge disagreement.
- **Cost and capacity:** online evaluation incurs evaluator/model and CloudWatch costs and is subject to token, rate, span and payload quotas. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/bedrock-agentcore-limits.html?utm_source=openai))
- **Large sessions:** code-evaluator Lambda input is capped at 6 MB and may contain truncated spans, which matters for “every figure came from a tool” guarantees. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/code-based-evaluators.html))
- **Operations:** no treatment of canary rollout, rollback, alarms, missing telemetry versus genuine quality failures, evaluator outages or retention/access controls for customer-bearing traces.

## 5. Drift or excess explanation

- No major subject drift.
- The IAM paragraph is overlong for the result it delivers and still lacks the exact usable policy; either show the complete policy or reduce it to one sentence.
- The “no ground truth on live traffic” point is explained in both sections 3 and 6 and can be stated once.
- The conclusion repeats the gate/dataset thesis already made in sections 4 and 5.

**Verdict: Strong, practical demonstration, but the trajectory-dataset contradiction and incorrect single-log-group IAM claim must be fixed before publication.**
