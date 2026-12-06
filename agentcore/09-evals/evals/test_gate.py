"""The gate's own logic: the means it takes and when it fails."""

from types import SimpleNamespace as NS

import gate

LIMITS = {"Builtin.Correctness": 0.8, "figures": 1.0}


def run(*scenarios):
    return NS(scenario_results=list(scenarios))


def scenario(status="COMPLETED", error=None, scenario_id="s", **results):
    return NS(
        scenario_id=scenario_id,
        status=status,
        error=error,
        evaluator_results=[NS(evaluator_id=e, results=r) for e, r in results.items()],
    )


def test_passes_when_every_mean_meets_its_threshold():
    result = run(scenario(**{"Builtin.Correctness": [{"value": 1.0}, {"value": 0.75}], "figures": [{"value": 1.0}]}))
    lines, passed = gate.verdict(*gate.score(result, LIMITS), LIMITS)
    assert passed
    assert all(line.startswith("  pass") for line in lines)


def test_fails_below_a_threshold():
    result = run(scenario(**{"Builtin.Correctness": [{"value": 1.0}], "figures": [{"value": 1.0}, {"value": 0.0}]}))
    lines, passed = gate.verdict(*gate.score(result, LIMITS), LIMITS)
    assert not passed
    assert any(line.startswith("  FAIL  figures") for line in lines)


def test_fails_when_an_evaluator_returned_no_score():
    result = run(scenario(**{"Builtin.Correctness": [{"value": 1.0}]}))
    _, passed = gate.verdict(*gate.score(result, LIMITS), LIMITS)
    assert not passed


def test_fails_on_an_evaluator_error_even_with_passing_scores():
    result = run(
        scenario(**{"Builtin.Correctness": [{"value": 1.0}, {"errorCode": "Throttled"}], "figures": [{"value": 1.0}]})
    )
    lines, passed = gate.verdict(*gate.score(result, LIMITS), LIMITS)
    assert not passed
    assert any("Throttled" in line for line in lines)


def test_fails_when_a_scenario_did_not_complete():
    good = scenario(**{"Builtin.Correctness": [{"value": 1.0}], "figures": [{"value": 1.0}]})
    _, passed = gate.verdict(*gate.score(run(good, scenario(status="FAILED", error="HTTP 424")), LIMITS), LIMITS)
    assert not passed


def test_a_trajectory_error_is_not_a_failure_where_the_dataset_expects_none():
    refused = {"errorCode": "EvaluationRequestValidationError"}
    limits = LIMITS | {"Builtin.TrajectoryInOrderMatch": 1.0}
    scores = {"Builtin.Correctness": [{"value": 1.0}], "figures": [{"value": 1.0}]}
    tracked = scenario(scenario_id="tracked", **scores, **{"Builtin.TrajectoryInOrderMatch": [{"value": 1.0}]})
    declined = scenario(scenario_id="declined", **scores, **{"Builtin.TrajectoryInOrderMatch": [refused]})
    _, passed = gate.verdict(*gate.score(run(tracked, declined), limits, {"declined"}), limits)
    assert passed
    _, passed = gate.verdict(*gate.score(run(tracked, declined), limits), limits)
    assert not passed


def test_a_scenario_an_evaluator_did_not_score_fails_the_gate():
    full = scenario(scenario_id="full", **{"Builtin.Correctness": [{"value": 1.0}], "figures": [{"value": 1.0}]})
    partial = scenario(scenario_id="partial", **{"Builtin.Correctness": [{"value": 1.0}], "figures": []})
    lines, passed = gate.verdict(*gate.score(run(full, partial), LIMITS), LIMITS)
    assert not passed
    assert any("partial: figures: no score" in line for line in lines)
