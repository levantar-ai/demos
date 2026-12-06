"""The gate: replay the golden dataset against the deployed agent, have
AgentCore Evaluations score each session, and exit non-zero when a score is
below its threshold.

The replay and the scoring are the SDK's, OnDemandEvaluationDatasetRunner,
as the AgentCore guide's dataset evaluation pages use it. What is ours is
the invoker, because this runtime takes a customer's JWT and not SigV4, and
the thresholds.

    python3 evals/gate.py [results.json]

Reads from the environment:

    REGION        the stack's Region
    INVOKE_URL    the runtime's HTTPS endpoint (terraform output invoke_url)
    TOKEN         an access token for the customer the dataset is written for
    RUNTIME_LOGS  the runtime's log group (terraform output runtime_log_group)
    GATE_ROLE_ARN the role to score as (terraform output gate_role_arn)
    JUDGE_ID      the custom judge evaluator's id
    FIGURES_ID    the custom code-based evaluator's id

The agent is called with the customer's token and nothing else. Everything
after that, reading the spans and calling Evaluate, is done as the gate's
role, which cannot invoke the agent.
"""

import json
import os
import pathlib
import sys
import urllib.request

import boto3
from bedrock_agentcore.evaluation import (
    AgentInvokerInput,
    AgentInvokerOutput,
    CloudWatchAgentSpanCollector,
    EvaluationRunConfig,
    EvaluatorConfig,
    FileDatasetProvider,
    OnDemandEvaluationDatasetRunner,
)

DATASET = pathlib.Path(__file__).with_name("dataset.json")
TURN_SECONDS = 300
# CloudWatch needs a few minutes to index a turn's spans before they can be
# read back; the runner waits this long once, after the last turn.
INGESTION_SECONDS = 180
# How much of a failure's message the verdict prints.
PROBLEM_CHARS = 160


def thresholds(judge_id, figures_id):
    """The lowest mean score each evaluator may return across the dataset.
    Four must be 1.0 on everything they score. Correctness is a model's
    opinion of a reply against a reference, and may mark one turn in five
    down."""
    return {
        "Builtin.Correctness": 0.8,
        "Builtin.GoalSuccessRate": 1.0,
        "Builtin.TrajectoryInOrderMatch": 1.0,
        judge_id: 1.0,
        figures_id: 1.0,
    }


def invoker(url, token):
    if not url.startswith("https://"):
        raise ValueError("INVOKE_URL must be the runtime's https endpoint")

    def invoke(turn: AgentInvokerInput) -> AgentInvokerOutput:
        request = urllib.request.Request(  # nosec B310 — https only, checked above
            url,
            data=json.dumps({"prompt": turn.payload}).encode(),
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "X-Amzn-Bedrock-AgentCore-Runtime-Session-Id": turn.session_id,
            },
        )
        with urllib.request.urlopen(request, timeout=TURN_SECONDS) as response:  # nosec B310
            answer = json.load(response)
        if "error" in answer:
            raise RuntimeError(f"the agent refused the turn: {answer['error']}")
        return AgentInvokerOutput(agent_output=answer)

    return invoke


class RuntimeSpans(CloudWatchAgentSpanCollector):
    """The SDK's collector, reading this runtime's log group and no other.
    The SDK's also queries aws/spans, which holds the spans of every traced
    workload in the account. This runtime writes the spans the evaluators
    read to its own group, so the gate's role is not given aws/spans."""

    def _fetch_spans(self, session_id, start_time, end_time):
        spans = self._helper.query_log_group(self.log_group_name, session_id, start_time, end_time)
        return sorted(spans, key=lambda span: span.get("endTimeUnixNano", 0))


def score(result, limits, untracked=frozenset()):
    """Mean score per evaluator, and every reason the run cannot be trusted:
    a scenario that did not complete, an evaluator that returned an error or
    no score at all. `untracked` names the scenarios the dataset gives no
    expected trajectory for; the trajectory evaluator refuses those, and
    that is not a failure."""
    values = {evaluator: [] for evaluator in limits}
    problems = []
    for scenario in result.scenario_results:
        if scenario.status != "COMPLETED":
            problems.append(f"{scenario.scenario_id}: {(scenario.error or scenario.status)[:PROBLEM_CHARS]}")
            continue
        scored = set()
        for evaluator in scenario.evaluator_results:
            if evaluator.evaluator_id.startswith("Builtin.Trajectory") and scenario.scenario_id in untracked:
                scored.add(evaluator.evaluator_id)
                continue
            for entry in evaluator.results:
                if "errorCode" in entry:
                    problems.append(f"{scenario.scenario_id}: {evaluator.evaluator_id}: {entry['errorCode']}")
                    scored.add(evaluator.evaluator_id)
                elif isinstance(entry.get("value"), (int, float)):
                    values[evaluator.evaluator_id].append(entry["value"])
                    scored.add(evaluator.evaluator_id)
        # A scenario every evaluator did not score cannot hide behind the
        # mean of the scenarios that were.
        problems += [f"{scenario.scenario_id}: {evaluator}: no score" for evaluator in limits if evaluator not in scored]
    means = {evaluator: (sum(v) / len(v) if v else None) for evaluator, v in values.items()}
    return means, problems


def verdict(means, problems, limits):
    """The lines to print and whether the gate passed."""
    lines, passed = [], not problems
    for evaluator, limit in limits.items():
        mean = means.get(evaluator)
        ok = mean is not None and mean >= limit
        passed = passed and ok
        shown = "no score" if mean is None else f"{mean:.2f}"
        lines.append(f"  {'pass' if ok else 'FAIL'}  {evaluator:<50} {shown:>8}  (needs {limit:.2f})")
    lines += [f"  FAIL  {problem}" for problem in problems]
    return lines, passed


def main():
    env = os.environ
    region = env["REGION"]
    limits = thresholds(env["JUDGE_ID"], env["FIGURES_ID"])

    # Every AWS call from here on is made as the gate's role. The SDK builds
    # its clients from the default session, so that is what is replaced.
    held = boto3.client("sts", region_name=region).assume_role(
        RoleArn=env["GATE_ROLE_ARN"], RoleSessionName="evals-gate", DurationSeconds=3600
    )["Credentials"]
    boto3.setup_default_session(
        aws_access_key_id=held["AccessKeyId"],
        aws_secret_access_key=held["SecretAccessKey"],
        aws_session_token=held["SessionToken"],
        region_name=region,
    )

    dataset = FileDatasetProvider(str(DATASET)).get_dataset()
    print(f"replaying {len(dataset.scenarios)} scenarios, then waiting {INGESTION_SECONDS}s for their spans")
    result = OnDemandEvaluationDatasetRunner(region=region).run(
        agent_invoker=invoker(env["INVOKE_URL"], env["TOKEN"]),
        dataset=dataset,
        span_collector=RuntimeSpans(log_group_name=env["RUNTIME_LOGS"], region=region),
        config=EvaluationRunConfig(
            evaluator_config=EvaluatorConfig(evaluator_ids=list(limits)),
            evaluation_delay_seconds=INGESTION_SECONDS,
        ),
    )
    if len(sys.argv) > 1:
        pathlib.Path(sys.argv[1]).write_text(result.model_dump_json(indent=2))

    untracked = {s.scenario_id for s in dataset.scenarios if not getattr(s, "expected_trajectory", None)}
    lines, passed = verdict(*score(result, limits, untracked), limits)
    print("\n".join(lines))
    print("gate passed" if passed else "gate failed")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
