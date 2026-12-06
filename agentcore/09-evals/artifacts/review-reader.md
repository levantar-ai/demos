# reader pass, gpt-5.6-sol

## 1. Claims that are wrong

- **The build role is not limited to “this runtime’s log group … and nothing else.”** The documented `CloudWatchAgentSpanCollector` queries both the runtime log group and the account-shared `aws/spans` group. Granting Logs Insights access to `aws/spans` exposes structural spans for other agents in that account and Region; filtering by session ID is not an IAM boundary. Use a dedicated staging account, unified trace destination plus a custom collector, or acknowledge the broader read scope. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/dataset-evaluations-on-demand.html))

No other clear factual errors stood out.

## 2. Claims stronger than the evidence supports

- **“A check that can be written as code … returns the same answer every time.”** That is true only for deterministic code given identical, complete input. Code-based evaluators may call external APIs, fail or time out, and their session spans may be truncated above the 6 MB Lambda payload limit. The specific numeric check may be deterministic; code-based evaluators generally are not guaranteed to be. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/code-based-evaluators.html))
- **“A custom evaluator used by an online evaluation is locked against changes.”** More precisely, it is locked while referenced by an **enabled/active** online evaluation. The unconditional wording is too broad. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/create-online-evaluations.html))
- **“With no change to the agent”** is true for this already-instrumented agent, not generally. Evaluations require supported, correctly attributed telemetry and Transaction Search; unsupported scopes or missing content produce empty or failed evaluations. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/diagnose-evaluation-skill-source.html?utm_source=openai))

## 3. What a reader reproducing it would trip over

- **The trajectory scenario split is essential but unexplained.** Current dataset-runner documentation says that if a trajectory evaluator is selected, every scenario must have a non-empty `expected_trajectory`. The friend scenario intentionally has none. A single ordinary runner configuration containing all five evaluators therefore will not reproduce the described behavior; the script must split/filter scenarios or run evaluator subsets separately. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/dataset-evaluations-schema.html?utm_source=openai))
- **Telemetry prerequisites are inherited from earlier posts.** The reader needs Transaction Search, Strands OTEL support/ADOT, observability enabled, supported instrumentation scopes, and captured prompt/tool/result content. Merely having ordinary application logs is insufficient. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/diagnose-evaluation-skill-source.html?utm_source=openai))
- **A fixed 180-second wait can make CI flaky.** It is the runner default, but AWS separately advises allowing two to five minutes for telemetry ingestion. Missing-score fail-closed behavior can therefore block a good build because of ingestion lag rather than agent quality. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/dataset-evaluations-on-demand.html))
- **Evaluator replacement needs Terraform lifecycle handling.** `evaluator_name` forces replacement, while an active online evaluation prevents modification or deletion. Versioning the name may require `create_before_destroy` or a staged disable/update/delete sequence. ([github.com](https://github.com/hashicorp/terraform-provider-aws/blob/main/website/docs/r/bedrockagentcore_evaluator.html.markdown?utm_source=openai))
- **The complete on-demand IAM requirements are easy to miss:** `bedrock-agentcore:Evaluate`, model invocation, Lambda invocation for code evaluators, and access to both CloudWatch groups. The Lambda must also be in the same Region. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/ondemand-evaluations-prereqs.html?utm_source=openai))

## 4. Production gaps — scope, not defects

- **Dataset strength:** four scenarios and one run each provide a smoke gate, not strong regression evidence. Production teams would add repeated runs, more boundary cases, held-out cases, baseline comparison and judge-to-human calibration.
- **Version provenance:** record the exact dataset revision, agent image digest, prompt, application model, judge model, evaluator IDs and SDK/provider versions in the result artifact.
- **Operational policy:** define retries for missing spans and throttling separately from genuine low scores, plus alarms for online-evaluation errors and stale/no-result conditions. AgentCore has explicit evaluation quotas that can matter at CI or production scale. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/get-online-evaluations.html?utm_source=openai))
- **Privacy and retention:** prompts, replies and tool inputs/results are copied into traces and evaluation outputs. A production treatment should cover redaction, CloudWatch retention, KMS keys and who may read judge explanations. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/supported-frameworks-generic.html?utm_source=openai))
- **Promotion mechanics:** the post stops at exit status; it does not cover immutable staging targets, rollback, waivers or distinguishing a flaky evaluation from a candidate regression.

## 5. Drift or excess detail

- No material subject drift. The online-evaluation section broadens beyond the build gate, but it is promised in the TL;DR and completes the lifecycle.
- The IAM/shared-log-group paragraph is denser than the gate narrative needs and contains the misleading least-privilege claim; it belongs in a setup/security appendix.
- The note describing how the first dataset missed the attempted tool call is especially useful and should remain.

**Verdict: Technically sound as a small demonstrator, but the shared-log-group security claim and unexplained trajectory-run split should be fixed before publication.**
