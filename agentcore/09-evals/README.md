# 09 — Evaluations as a quality gate

Demo 08's agent, scored by AgentCore Evaluations. The agent's tools, the
identity chain, the Cedar policy and the tracing are demo 08's. Its model
is now Claude Sonnet 5.5 and one line of its figures check is fixed, both
for the reasons in the notes below. What this demo adds sits beside the
agent.

- `evals/dataset.json` is a golden dataset, four conversations a customer
  could have, with the tools a good session calls and what must be true
  at the end.
- `evals/gate.py` replays the dataset against the deployed agent, has the
  service score each session and exits non-zero when any evaluator's mean
  falls below its threshold.
- Two built-in evaluators score the goal and the order of the tool calls.
  A custom evaluator, a model with written instructions, scores whether
  the turn promised the customer something the agent cannot do. A second
  custom evaluator, a Lambda in `evaluator/`, runs demo 06's check that
  the figures in the answer appear in what a tool returned.
- An online evaluation scores live sessions with the two custom evaluators
  and `Builtin.Helpfulness`, and writes the scores to CloudWatch.

Each demo in the series is independently deployable and carries the previous
one forward. The parts that are not this post's topic are not re-explained;
demo 08's README covers the server, demo 07's the tracing, demo 06's the
model, demo 05's the identity chain.

## What gets created

- Everything from demo 08, unchanged apart from the names, namespaced
  `demos-agentcore-09-evals-*` and `demos_agentcore_09_*`
- Two evaluators, `demos_agentcore_09_no_promises_v2` (a model as
  judge, on Claude Haiku 5.5) and `demos_agentcore_09_figures_from_tools_v2`
  (code)
- The Lambda behind the second, `demos-agentcore-09-evals-figures`, with
  its role and an encrypted log group kept for seven days. It reads the
  spans it is handed and calls nothing
- `demos-agentcore-09-evals-gate`, the role the gate runs as. It can score
  a session with the four evaluators the gate names, start a Logs Insights
  query on this runtime's log group, invoke the judge's model and the
  figures Lambda, and nothing else
- `demos-agentcore-09-evals-evaluations`, the role the service assumes for
  the online evaluation, trusted only for this account's evaluators and
  this online evaluation
- An online evaluation, `demos_agentcore_09_live`, sampling every session.
  The service creates its results log group,
  `/aws/bedrock-agentcore/evaluations/results/<config id>`, with no expiry
  and no customer key. A `null_resource` gives it seven days and the demo
  key, since an evaluator's explanation can quote the session, and deletes
  it on destroy

## Before you start, the state backend

`make demo-init` expects the shared state bucket and KMS key, created once
per account by [`aws-setup/`](../../aws-setup/README.md).

## Transaction Search, once per account

Spans reach CloudWatch through CloudWatch Transaction Search, a setting for
the whole account and Region. It is not in this demo's Terraform. The
X-Ray resources for it do nothing on destroy, and destroying the logs
resource policy it needs would break tracing for everything else in the
account. Check it first:

```bash
aws-vault exec lev:andy.rea -- aws xray get-trace-segment-destination --region us-east-1
```

If that does not say `CloudWatchLogs` and `ACTIVE`, enable it. The policy
lets X-Ray write to the two log groups Transaction Search uses, from this
account only:

```bash
ACCOUNT=$(aws-vault exec lev:andy.rea -- aws sts get-caller-identity --query Account --output text)
POLICY=$(jq -cn --arg a "$ACCOUNT" '{Version: "2012-10-17", Statement: [{
  Sid: "TransactionSearchXRayAccess", Effect: "Allow",
  Principal: {Service: "xray.amazonaws.com"}, Action: "logs:PutLogEvents",
  Resource: ["arn:aws:logs:us-east-1:\($a):log-group:aws/spans:*",
             "arn:aws:logs:us-east-1:\($a):log-group:/aws/application-signals/data:*"],
  Condition: {ArnLike: {"aws:SourceArn": "arn:aws:xray:us-east-1:\($a):*"},
              StringEquals: {"aws:SourceAccount": $a}}}]}')
aws-vault exec lev:andy.rea -- aws logs put-resource-policy --region us-east-1 \
  --policy-name TransactionSearchAccess --policy-document "$POLICY"
aws-vault exec lev:andy.rea -- aws xray update-trace-segment-destination --region us-east-1 \
  --destination CloudWatchLogs
aws-vault exec lev:andy.rea -- aws xray update-indexing-rule --region us-east-1 \
  --name Default --rule '{"Probabilistic":{"DesiredSamplingPercentage":1}}'
```

The destination reads `PENDING` for up to ten minutes before `ACTIVE`.
Span ingestion is charged at CloudWatch rates; indexing 1% of spans as
trace summaries is included.

## Run it

From the repository root:

```bash
make demo-init demo-image demo-apply DEMO=agentcore/09-evals
cd agentcore/09-evals
```

NOTE: the first `demo-apply` can fail with an access-denied on
`AuthorizeAction` or `PartiallyAuthorizeActions`, or the first exchange can
come back `invalid_grant`, because the roles are granted and used in the same
run and IAM is eventually consistent. Run it again; nothing is wrong. Demo 05's
README explains both.

Create a customer. Brightwell's customer ids are the pool's usernames, so
the username is a customer id from `tool/orders.csv`. Read the password from
the terminal so nothing in the repo or shell history holds it:

```bash
REGION=$(cd terraform && aws-vault exec lev:andy.rea -- terraform output -raw aws_region)
POOL=$(cd terraform && aws-vault exec lev:andy.rea -- terraform output -raw user_pool_id)
CLIENT_ID=$(cd terraform && aws-vault exec lev:andy.rea -- terraform output -raw customers_client_id)
INVOKE_URL=$(cd terraform && aws-vault exec lev:andy.rea -- terraform output -raw invoke_url)
read -rsp "Customer password: " PASSWORD; echo

aws-vault exec lev:andy.rea -- aws cognito-idp admin-create-user --region "$REGION" \
  --user-pool-id "$POOL" --username c-1000 --message-action SUPPRESS
aws-vault exec lev:andy.rea -- aws cognito-idp admin-set-user-password --region "$REGION" \
  --user-pool-id "$POOL" --username c-1000 --password "$PASSWORD" --permanent
```


## Run the gate

The gate needs the SDK's evaluation client, which is not in the agent's
image:

```bash
python3 -m venv .venv && .venv/bin/pip install -r evals/requirements.txt
```

It reads everything else from the environment. Sign in as the customer and
run it under the account's credentials; it assumes the gate role itself:

```bash
out() { (cd terraform && aws-vault exec lev:andy.rea -- terraform output -raw "$1"); }
export REGION INVOKE_URL
export RUNTIME_LOGS=$(out runtime_log_group) GATE_ROLE_ARN=$(out gate_role_arn)
export JUDGE_ID=$(out judge_evaluator_id) FIGURES_ID=$(out figures_evaluator_id)
export TOKEN=$(aws-vault exec lev:andy.rea -- aws cognito-idp initiate-auth --region "$REGION" \
  --client-id "$CLIENT_ID" --auth-flow USER_PASSWORD_AUTH \
  --auth-parameters USERNAME=c-1000,PASSWORD="$PASSWORD" \
  --query AuthenticationResult.AccessToken --output text)
unset PASSWORD

aws-vault exec lev:andy.rea -- .venv/bin/python evals/gate.py results.json
```

It replays the four scenarios, each in a session of its own, waits three
minutes for CloudWatch to index their spans, then asks the service to score
them. The verdict is one line per evaluator and the exit status. The
optional argument is a file for every score with the evaluator's
explanation, which is where to look when the gate fails.

To see it fail, change the agent. `artifacts/README.md` has the run this
post used, one sentence added to the system prompt, with the unit tests
still passing.

## The online evaluation

Nothing needs running. A session is scored once it has been idle for five
minutes, and each score is a log event:

```bash
aws-vault exec lev:andy.rea -- aws logs tail --region "$REGION" --since 1h \
  "/aws/bedrock-agentcore/evaluations/results/$(out online_evaluation_id)"
```

The same scores are metrics in the `Bedrock-AgentCore/Evaluations`
namespace, and in the CloudWatch console under GenAI Observability beside
the session's trace. The gate's own sessions are live traffic to the
service, so they are scored here as well.

## Notes kept out of the post

- A custom evaluator that an online evaluation uses is locked. The service
  refuses to update or delete it, and pausing the online evaluation did not
  release it here. So each evaluator's name carries a version, and
  changing one means raising its version in `terraform/evaluations.tf`.
  Terraform then creates the new evaluator, moves the online evaluation to
  it and deletes the old one. The Lambda's code is not locked, only the
  evaluator that points at it.
- An on-demand evaluation runs with the caller's credentials. The gate role
  needs `bedrock:InvokeModel` for the judge's model and
  `lambda:InvokeFunction` for the figures Lambda, because the service calls
  both as the caller. The built-in evaluators' models are the service's and
  need no permission. Reading the encrypted runtime log group through a
  Logs Insights query needed no KMS permission on the role.
- The SDK's span collector queries two log groups, the one it is given and
  `aws/spans`, which holds the spans of every traced workload in the
  account. This runtime writes its own spans to its own group, and those
  are the ones the evaluators read, so `gate.py` narrows the collector to
  that group and the gate's role is not given `aws/spans`. The online
  evaluation's role has both, as the service's documentation asks.
- The gate needs a deployed agent. In a pipeline that is a staging stack,
  with promotion waiting on the gate. This demo has one stack, so the
  changed agent in the post was live while the gate scored it.
- The gate counts scores as well as averaging them. An evaluator that
  scores a turn owes one score a turn, the others one a session, and an
  error, a missing score or an extra one fails the gate.
- The figures check compares text. A figure passes when it appears in what
  a tool returned, which is not proof that it means the same thing there.
  It leaves out identifiers and dates, accepts the current year, and takes
  a short whole number only from `run_python`'s output, the rules demo 06's
  README sets out.
- The overview page writes a built-in evaluator's ARN with no Region and no
  account. IAM is asked about `arn:aws:bedrock-agentcore:<region>:<account>:evaluator/Builtin.GoalSuccessRate`,
  and that is the form the gate role's policy uses.
- `logs:GetQueryResults` cannot be scoped to a log group, so the gate
  role holds it on `*`. It can start a query only on the runtime's log
  group, but it could read the results of any query in the account whose
  id it was given.
- The SDK's runner calls `GetEvaluator` for every evaluator, the built-in
  ones included, so the role needs that as well as `Evaluate`.
- The online evaluation's role needs `lambda:GetFunction` as well as
  `InvokeFunction`. Scoring works without it, but the service checks for
  both before it accepts the configuration.
- A trajectory evaluator needs an expected trajectory on every scenario it
  is given, and returns `EvaluationRequestValidationError` for one without.
  Every scenario here has one. The runner takes one list of evaluators for
  a whole dataset, so the gate groups the scenarios by the evaluators that
  apply and would run a scenario without one beside the rest.
- AgentCore can run a dataset against a runtime itself, but it signs the
  invocation with IAM, and this runtime takes a customer's JWT. So the gate
  uses the SDK's runner with an invoker of its own. Dataset evaluation is
  in preview.
- The agent runs on Claude Sonnet 5.5 and the judge on Claude Haiku 5.5.
  Bedrock lists Claude Sonnet 4.5, the model of demos 06 to 08, as legacy,
  and refused it for this account with `This Model is marked by provider
  as Legacy and you have not been actively using the model in the last 30
  days`. The agent reports that only as a failed turn. The 5.5 models
  refuse a `temperature`, so the judge's inference settings carry none.
- The service picks the model behind each built-in evaluator. A custom
  judge names its own.
- A judge whose instructions use a ground truth placeholder cannot be used
  in an online evaluation. This demo's judge uses none, so one evaluator
  serves the gate and live traffic.
- The figures Lambda supports a figure from `run_python`'s output in the
  same turn, or from the orders the session had listed by then when the
  figure is one the model is allowed to read off, as demo 06's README sets
  out.
- The gate does not use `Builtin.Correctness`, which scores a reply
  against an expected reply. When the agent's own figures check asks the
  model to restate a reply, that evaluator reads the agent's instruction
  as the customer's message and marks the turn down. On Claude Sonnet 5.5
  the agent restates most replies, and Correctness scored 0.40 with every
  figure right. The assertions `Builtin.GoalSuccessRate` scores carry what
  a right answer says.
- The gate's first runs on Claude Sonnet 5.5 failed the unchanged agent on
  the figures check. A reply listed `July: £113.30` and began the next
  line with `February`. The check read `30` and `February` as a day beside
  a month, dropped them, and was left with `113`. The same pattern is in
  the agent's own check, from demo 06. Both are fixed here, and demos 06
  to 08 still carry it.
- A session that failed is reported by the online evaluation as an error
  on each evaluator, not as a score.
- Demo 08's notes on the server, demo 07's on the traces and demo 06's on
  the model all still apply; see their READMEs.

## Tear down

```bash
make demo-destroy DEMO=agentcore/09-evals
```

Transaction Search stays on, as it is the account's.

NOTE: stop any live code interpreter sessions first, a sandbox with active
sessions refuses to delete. `destroy` also needs `terraform/.build/exchange`
to exist, because the exchange package is archived at plan time; an apply
creates it, a fresh clone does not.
