"""The gate's own logic: the means it takes and when it fails."""

from types import SimpleNamespace as NS

import gate

LIMITS = {"Builtin.Correctness": 0.8, "figures": 1.0}


def run(*scenarios):
    return NS(scenario_results=list(scenarios))


def scenario(status="COMPLETED", error=None, **results):
    return NS(
        scenario_id="s",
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
