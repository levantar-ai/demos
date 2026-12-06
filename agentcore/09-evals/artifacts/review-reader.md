# reader pass, gpt-5.6-sol

## 1. Claims that are wrong

- **The model-lifecycle note is incorrect and already stale.** AWS says Legacy models may lose access after **15 days**, not 30, of inactivity; it does not say refusal is guaranteed. Claude Sonnet 4.5 entered Legacy on **October 8, 2026**. More importantly, the replacement named in the post—Claude Opus 4.5—also entered Legacy on **November 23, 2026**. ([docs.aws.amazon.com](https://docs.aws.amazon.com/en_en/bedrock/latest/userguide/model-lifecycle-legacy.html))
- **“Four of the five must hold on every turn” is false.** Correctness is trace-level, while GoalSuccessRate and both trajectory evaluators are session-level. The displayed `0.75` and `0.80` are aggregate results over four sessions and five traces respectively, not five checks applied to every turn. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/ground-truth-evaluations.html?utm_source=openai))
- **The on-demand service does not itself read CloudWatch spans in this runner.** `OnDemandEvaluationDatasetRunner` collects them client-side and then calls `Evaluate`. The documented collector queries both `aws/spans` for structural spans and the agent log group for conversation content, so the claim that the gate role only queries the runtime log group is incomplete. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/dataset-evaluations-on-demand.html?utm_source=openai))

## 2. Claims stronger than the evidence supports

- **“Before it ships” / “in front of a deploy”** needs qualification. The runner must invoke a running agent and collect its telemetry, so this gates *promotion* after deployment to a staging or candidate endpoint—not deployment in the absolute sense. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/dataset-evaluations-on-demand.html?utm_source=openai))
- **`TrajectoryInOrderMatch` is described too much like exact comparison.** It permits additional tool calls between expected calls. Consequently, it cannot enforce “no unexpected tool calls”; that explains why it passes the unauthorized attempt. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/ground-truth-evaluations.html?utm_source=openai))
- **“That check is exact” and “cannot be argued with” overclaim what is shown.** The Lambda is deterministic, but the post does not establish that its number extraction is sound for currencies, dates, IDs, ranges, rounding or alternate formatting.
- **“No new instrumentation”** is true only because post 07 already provided supported ADOT/OpenTelemetry telemetry. It is not an inherent property of Evaluations. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/evaluations-terminology.html?utm_source=openai))

## 3. Reproduction traps

- A reader must enable CloudWatch Transaction Search and allow roughly **2–5 minutes** for complete telemetry; a fixed 180-second sleep can still be flaky. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/ondemand-evaluations-prereqs.html?utm_source=openai))
- The gate role needs CloudWatch query access to all log groups used by the collector, plus `bedrock-agentcore:Evaluate`, judge-model invocation and Lambda invocation—not merely access to one runtime log group. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/ondemand-evaluations-prereqs.html?utm_source=openai))
- The stated five-minute live-session delay must be explicitly configured. Current online-evaluation defaults use a **15-minute** idle timeout. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/create-online-evaluations.html))
- The gate must fail closed on missing spans and evaluator errors. A scenario can be reported `COMPLETED` while an individual evaluator result contains `errorCode`/`errorMessage`. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/dataset-evaluations-on-demand.html?utm_source=openai))
- The suggested runtime model is itself Legacy, so new or inactive accounts may fail to reproduce the example without selecting an Active model. ([docs.aws.amazon.com](https://docs.aws.amazon.com/en_en/bedrock/latest/userguide/model-lifecycle-legacy.html))

## 4. Production gaps — scope, not defects

- **Scope, not defect:** Four scenarios are enough for a mechanism demo, not a credible release benchmark. AWS guidance suggests starting with 20–50 cases and using repeated trials for nondeterministic agents. ([aws.amazon.com](https://aws.amazon.com/blogs/machine-learning/evaluating-ai-agents-a-production-blueprint-with-strands-and-agentcore/?utm_source=openai))
- **Scope, not defect:** No judge calibration against human labels, repeated-run variance, dataset versioning or treatment of model/judge drift.
- **Scope, not defect:** No operational design for staging isolation, promotion, rollback, minimum sample counts or alarms when evaluation itself stops producing results.
- **Scope, not defect:** Costs, quotas, retention, encryption and redaction are omitted even though evaluation telemetry can contain prompts, responses and tool inputs/results. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/observability-get-started.html?utm_source=openai))

## 5. Drift or unnecessary explanation

- The model-migration note interrupts the evaluation subject and should be a README prerequisite; it is also the least durable passage.
- “Cannot be argued with by the reply it is reading” is rhetoric rather than useful technical explanation.
- Otherwise the post stays focused; the failed-regression walkthrough is the strongest and most necessary section.

**Verdict: A clear, useful demo with one material lifecycle error and misleading gate/IAM semantics that should be corrected before publication.**
