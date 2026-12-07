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
from concurrent.futures import ThreadPoolExecutor
from functools import partial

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
    All four must be 1.0 on everything they score."""
    return {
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


def expected_scores(scenarios, limits, per_turn):
    """How many scores each evaluator owes each scenario: one a turn for the
    evaluators in `per_turn`, one a session for the rest. A trajectory
    evaluator needs an expected trajectory, so a scenario without one is not
    put to it."""
    return {
        s.scenario_id: {
            evaluator: len(s.turns) if evaluator in per_turn else 1
            for evaluator in limits
            if s.expected_trajectory or not evaluator.startswith("Builtin.Trajectory")
        }
        for s in scenarios
    }


def score(scenario_results, limits, expected):
    """Mean score per evaluator, and every reason the run cannot be trusted:
    a scenario that is missing, repeated or did not complete, an evaluator
    that returned an error, or fewer or more scores than the scenario is
    owed."""
    values = {evaluator: [] for evaluator in limits}
    # Every scenario exactly once: a run that lost one must not pass on the rest.
    returned_ids = [scenario.scenario_id for scenario in scenario_results]
    problems = [
        f"{scenario_id}: {returned_ids.count(scenario_id)} results, expected 1"
        for scenario_id in sorted(set(expected) | set(returned_ids))
        if returned_ids.count(scenario_id) != 1 or scenario_id not in expected
    ]
    for scenario in scenario_results:
        if scenario.scenario_id not in expected:
            continue
        if scenario.status != "COMPLETED":
            problems.append(f"{scenario.scenario_id}: {(scenario.error or scenario.status)[:PROBLEM_CHARS]}")
            continue
        owed = expected[scenario.scenario_id]
        returned = dict.fromkeys(owed, 0)
        for evaluator in scenario.evaluator_results:
            for entry in evaluator.results:
                if isinstance(entry.get("value"), (int, float)) and "errorCode" not in entry:
                    values[evaluator.evaluator_id].append(entry["value"])
                    returned[evaluator.evaluator_id] = returned.get(evaluator.evaluator_id, 0) + 1
                else:
                    error = entry.get("errorCode", "no value")
                    problems.append(f"{scenario.scenario_id}: {evaluator.evaluator_id}: {error}")
        problems += [
            f"{scenario.scenario_id}: {evaluator}: {returned[evaluator]} of {count} scores"
            for evaluator, count in owed.items()
            if returned[evaluator] != count
        ]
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
        lines.append(f"  {'pass' if ok else 'FAIL'}  {evaluator:<54} {shown:>8}  (needs {limit:.2f})")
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
    expected = expected_scores(
        dataset.scenarios, limits, per_turn={env["JUDGE_ID"], env["FIGURES_ID"]}
    )
    # The runner takes one list of evaluators for a whole dataset, so the
    # scenarios are grouped by the evaluators they are put to and the groups
    # run side by side.
    groups = {}
    for scenario in dataset.scenarios:
        groups.setdefault(tuple(expected[scenario.scenario_id]), []).append(scenario)
    runs = [
        partial(
            OnDemandEvaluationDatasetRunner(region=region).run,
            agent_invoker=invoker(env["INVOKE_URL"], env["TOKEN"]),
            dataset=dataset.model_copy(update={"scenarios": scenarios}),
            span_collector=RuntimeSpans(log_group_name=env["RUNTIME_LOGS"], region=region),
            config=EvaluationRunConfig(
                evaluator_config=EvaluatorConfig(evaluator_ids=list(evaluators)),
                evaluation_delay_seconds=INGESTION_SECONDS,
            ),
        )
        for evaluators, scenarios in groups.items()
    ]
    print(f"replaying {len(dataset.scenarios)} scenarios, then waiting {INGESTION_SECONDS}s for their spans")
    with ThreadPoolExecutor(len(runs)) as pool:
        parts = list(pool.map(lambda run: run().scenario_results, runs))
    results = [scenario for part in parts for scenario in part]
    if len(sys.argv) > 1:
        saved = {"scenario_results": [scenario.model_dump(mode="json") for scenario in results]}
        pathlib.Path(sys.argv[1]).write_text(json.dumps(saved, indent=2))

    lines, passed = verdict(*score(results, limits, expected), limits)
    print("\n".join(lines))
    print("gate passed" if passed else "gate failed")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
