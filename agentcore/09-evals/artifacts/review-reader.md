# reader pass, gpt-5.6-sol

Checked against current AWS documentation and the linked repository on **December 7, 2026**.

## 1. Claims that are wrong

- **“All code for this post is available” at the linked path is currently false.** The repository’s `main` branch describes Claude **Opus 4.5**, an “own orders only” judge, and **five** gate evaluators including `Builtin.Correctness`. The post describes Sonnet 5.5, a “no promises” judge, and four evaluators. The repository dataset also contains `another-customer`, not the shown `faulty-order` scenario. A release tag or commit matching the article is needed. ([raw.githubusercontent.com](https://raw.githubusercontent.com/levantar-ai/demos/main/agentcore/09-evals/README.md))

- **The documented gate-role permissions are incomplete for the code evaluator.** The source grants only `lambda:InvokeFunction`, while current AWS on-demand evaluation prerequisites require both `lambda:InvokeFunction` and `lambda:GetFunction`. The narrower policy may have worked in the recorded run, but it does not match AWS’s documented contract. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/ondemand-evaluations-prereqs.html))

## 2. Claims stronger than the evidence supports

- **“Needs nothing more to be evaluated” is too absolute.** Evaluation also depends on supported instrumentation, enabled CloudWatch Transaction Search, correctly delivered telemetry, and completed ingestion. Those are substantial prerequisites, even if post 07 configured them. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/dataset-evaluations.html))

- **“Returns the same answer for the same spans” applies to the Lambda logic, not necessarily the end-to-end service.** AWS may truncate evaluator input above 6 MB, and invocation or evaluation errors remain possible. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/code-based-evaluators.html))

- **The example proves that this particular run caught this particular regression—not that the four-case, single-run gate is reliably discriminating.** No repeated runs, judge calibration, labelled false-positive set, or comparison against human decisions is shown.

- **The Cedar/IAM containment claim is inherited from post 05 rather than demonstrated here.** That is reasonable series context, but this post alone supplies no evidence that the policies actually enforce the described boundary.

## 3. Reproduction traps

- **The repository mismatch is blocking:** following `main` will not produce the article’s scenarios, model, evaluator names, thresholds, or output.

- **The fixed 180-second sleep can be flaky.** AWS says telemetry ingestion can take **2–5 minutes**; three minutes is not a guarantee. Polling for expected trace IDs, with a bounded retry, would make the gate safer. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/ondemand-evaluations-prereqs.html))

- **Dataset evaluation is currently public preview.** APIs and behavior may change, which matters for both CI reproducibility and production adoption. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/dataset-evaluations.html))

- **The article names Sonnet 5.5 but gives no exact inference-profile ID or Region requirement.** Bedrock access uses specific geo/global profile IDs whose availability depends on source Region; the linked Terraform instead accepts Claude 4.5 profiles. ([docs.aws.amazon.com](https://docs.aws.amazon.com/us_en/bedrock/latest/userguide/model-card-anthropic-claude-sonnet-5-5.html?utm_source=openai))

- A reader must also discover the account-wide Transaction Search setup, Cognito test user, environment variables, Terraform prerequisites, and SDK pins from the repository README rather than the post itself. ([raw.githubusercontent.com](https://raw.githubusercontent.com/levantar-ai/demos/main/agentcore/09-evals/README.md))

## 4. Production-reader gaps — **scope, not defects**

- **Scope:** Dataset governance—versioning, review ownership, holdout cases, coverage by intent/risk, and protection against tuning prompts to four examples.
- **Scope:** Statistical reliability—repeat runs, model/judge variance, confidence bounds, and human calibration before an LLM score blocks releases.
- **Scope:** Data handling—trace redaction, customer-data classification, KMS and retention for source and result logs, and control of explanations that may quote sessions.
- **Scope:** Operations—evaluation cost, quotas, throttling, retry policy, alarms, incident ownership, rollback, and recording the candidate image/prompt/model version beside each result. AWS result events can include cost estimates, and online scores are published to CloudWatch. ([docs.aws.amazon.com](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/results-and-output.html))
- **Scope:** Deployment safety—ensuring the evaluated sessions came only from the candidate staging version and cannot be mixed with another endpoint or concurrent deployment.

## 5. Drift or excess detail

- The anecdote about the figure parser confusing a price followed by a month is interesting but belongs in a brief aside or repository notes; it interrupts the main prompt-regression example.
- The closing teaser for the next multi-agent post is promotional rather than part of the evaluation subject.
- The IAM and log-group narrowing paragraph is dense, but it is relevant and should remain—preferably as a compact “security and prerequisites” box.

**Verdict: Technically sound core example, but not publish-ready until the article is pinned to matching source and the documented IAM and preview/reliability caveats are corrected.**
