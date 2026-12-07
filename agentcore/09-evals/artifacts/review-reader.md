# reader pass, gpt-5.6-sol

## 1. Claims that are wrong

- **Evaluations do not necessarily receive only “spans,” with the conversation content stored on those spans.** In the split-telemetry setup used by the earlier post, prompts, responses, and some tool content are correlated OpenTelemetry event records stored beside structural spans. AWS says both spans and corresponding events can be required; the SDK collector queries the runtime log group for conversation content and `aws/spans` for structural data. Rewrite this as “the evaluator receives the session telemetry—spans plus correlated content events.” ([docs.aws.amazon.com](https://docs.aws.amazon.com/pdfs/bedrock-agentcore/latest/devguide/bedrock-agentcore-dg.pdf?utm_source=openai#page=1411))

- **The online-evaluation restriction is incomplete.** It is not merely evaluators needing assertions or expected trajectories that cannot run online: custom evaluators using any ground-truth placeholder—`assertions`, `expected_response`, or `expected_tool_trajectory`—are prohibited. Also, `Builtin.GoalSuccessRate` has a non-ground-truth mode that infers user goals, so it is not inherently dependent on assertions. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/create-evaluator.html?utm_source=openai))

## 2. Claims stronger than the evidence supports

- **A four-scenario, single-run gate does not establish general agent quality.** It establishes that these four sessions passed these evaluators on this run. `TrajectoryInOrderMatch` checks tool names and order while explicitly allowing extra calls; it does not validate parameters, necessity, results, or absence of harmful side effects. AWS provides separate tool-selection and tool-parameter evaluators for some of those questions. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/ground-truth-evaluations.html?utm_source=openai))

- **Four scores of 1.0 are weaker than the presentation suggests.** The figures evaluator only proves that answer text occurs somewhere in tool output, which the post acknowledges. It does not prove that the number refers to the right order, month, unit, operation, or customer.

- **“No policy was broken” is too broad.** The example violates the stated business rule and system-prompt intent; what it demonstrates is that no **IAM or Cedar authorization policy** was violated because no prohibited tool action occurred.

- **“Scores the conversations customers have” implies fuller coverage than online evaluation provides.** Online evaluations process sessions selected by sampling and filters, not necessarily every live session. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/create-online-evaluations.html?utm_source=openai))

- **“With no change to the agent” needs qualification.** It is true for this already instrumented Strands agent, but Evaluations requires supported instrumentation scopes, identifying attributes, and extractable prompt/response/tool content. Unsupported spans can be skipped and produce empty results. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/supported-frameworks-generic.html?utm_source=openai))

## 3. What a reproducing reader will trip over

- **Observability prerequisites are implicit.** CloudWatch Transaction Search must be enabled, compatible ADOT/framework instrumentation installed, and the required content exported. These are prerequisites, not optional diagnostics. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/ondemand-evaluations-prereqs.html?utm_source=openai))

- **The fixed 180-second sleep can make CI flaky.** AWS recommends allowing approximately 2–5 minutes for telemetry ingestion. A production gate should poll for the expected traces/events with a bounded timeout rather than assume three minutes is sufficient. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/ondemand-evaluations-prereqs.html?utm_source=openai))

- **Log-group behavior is easy to misconfigure.** The standard collector may query both `aws/spans` and the runtime log group. Online evaluation additionally requires the correct `serviceNames`; older runtimes may need `UNIFIED_TRACES_DESTINATION_ENABLED=true` before selecting only the per-runtime group. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/dataset-evaluations-on-demand.html?utm_source=openai))

- **The two IAM paths need clearer separation.** On-demand evaluation runs under the caller’s permissions for `Evaluate`, model invocation, Lambda invocation, and CloudWatch reads. Online evaluation instead needs an AgentCore execution role. A reader may wrongly reuse the gate role as the online service role. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/ondemand-evaluations-prereqs.html?utm_source=openai))

- **Versions and regional assumptions should be explicit.** The reader needs pinned AgentCore SDK and AWS provider versions, evaluator model ID, deployment Region, and confirmation that the code-evaluator Lambda is in that same Region. The Lambda contract also has a 6 MB payload limit and may receive truncated spans. ([github.com](https://github.com/aws/bedrock-agentcore-sdk-python/blob/main/CHANGELOG.md?utm_source=openai))

## 4. Production gaps — scope, not defects

- **Scope:** No evaluator calibration against human-labelled examples, repeated runs, false-positive policy, or handling for judge/model drift.
- **Scope:** No dataset governance: ownership, review history, scenario provenance, coverage reporting, or held-out/adversarial cases.
- **Scope:** Missing checks for tool parameters, wrong-customer access attempts, unnecessary calls, tool failures, latency, token/cost regressions, and correct use—not mere presence—of figures.
- **Scope:** No release provenance tying results to image digest, prompt revision, model/inference profile, dataset hash, and evaluator configuration.
- **Scope:** No alarm design, aggregation window, minimum sample count, incident workflow, rollback, or evaluator-outage policy.
- **Scope:** Live evaluation sends customer conversations and tool data through CloudWatch, judge models, and the evaluator Lambda. Retention, KMS ownership, redaction, reader access, data residency, and deletion requirements deserve an explicit production note. AWS itself cautions that telemetry may contain sensitive content. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/observability-configure.html?utm_source=openai))

## 5. Drift or unnecessary explanation

- **“The same evaluators on live traffic” is misleading:** only the two custom evaluators are reused; the two ground-truth gate evaluators are replaced by `Builtin.Helpfulness`.
- The month-name/date parser anecdote is useful evidence that evaluators themselves need tests, but its current detail interrupts the gate narrative. Reduce it to that lesson or move the parsing detail to the repository README.
- The repeated recap of Cedar, IAM, and previous posts could be shortened; one sentence explaining that authorization constrains actions, not promises, is enough.

**Verdict: Technically strong and largely accurate, but it overstates what a tiny one-shot gate proves and needs corrections around telemetry inputs, online ground truth, and reproducible operational prerequisites.**
