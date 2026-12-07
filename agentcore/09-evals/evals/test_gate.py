"""The gate's own logic: the scores it expects, the means it takes and when it fails."""

from types import SimpleNamespace as NS

import gate

LIMITS = {"Builtin.Correctness": 0.8, "figures": 1.0}
ONE_EACH = {"s": {"Builtin.Correctness": 1, "figures": 1}}


def scenario(status="COMPLETED", error=None, scenario_id="s", **results):
    return NS(
        scenario_id=scenario_id,
        status=status,
        error=error,
        evaluator_results=[NS(evaluator_id=e, results=r) for e, r in results.items()],
    )


def judged(results, expected=ONE_EACH):
    return gate.verdict(*gate.score(results, LIMITS, expected), LIMITS)


def test_passes_when_every_mean_meets_its_threshold():
    two_turns = {"s": {"Builtin.Correctness": 2, "figures": 1}}
    result = scenario(**{"Builtin.Correctness": [{"value": 1.0}, {"value": 0.75}], "figures": [{"value": 1.0}]})
    lines, passed = judged([result], two_turns)
    assert passed
    assert all(line.startswith("  pass") for line in lines)


def test_fails_below_a_threshold():
    result = scenario(**{"Builtin.Correctness": [{"value": 1.0}], "figures": [{"value": 0.0}]})
    lines, passed = judged([result])
    assert not passed
    assert any(line.startswith("  FAIL  figures") for line in lines)


def test_fails_when_an_evaluator_returned_nothing_for_a_scenario():
    lines, passed = judged([scenario(**{"Builtin.Correctness": [{"value": 1.0}]})])
    assert not passed
    assert any("s: figures: 0 of 1 scores" in line for line in lines)


def test_fails_when_one_turn_of_two_has_no_score():
    # The other scenario's scores keep the mean at 1.0; the count is what fails.
    expected = {"one": {"figures": 1}, "two": {"figures": 2}}
    results = [
        scenario(scenario_id="one", figures=[{"value": 1.0}]),
        scenario(scenario_id="two", figures=[{"value": 1.0}]),
    ]
    limits = {"figures": 1.0}
    lines, passed = gate.verdict(*gate.score(results, limits, expected), limits)
    assert not passed
    assert any("two: figures: 1 of 2 scores" in line for line in lines)


def test_fails_on_an_evaluator_error_even_with_passing_scores():
    two_turns = {"s": {"Builtin.Correctness": 2, "figures": 1}}
    result = scenario(**{"Builtin.Correctness": [{"value": 1.0}, {"errorCode": "Throttled"}], "figures": [{"value": 1.0}]})
    lines, passed = judged([result], two_turns)
    assert not passed
    assert any("Throttled" in line for line in lines)


def test_fails_when_a_scenario_did_not_complete():
    good = scenario(**{"Builtin.Correctness": [{"value": 1.0}], "figures": [{"value": 1.0}]})
    _, passed = judged([good, scenario(status="FAILED", error="HTTP 424")])
    assert not passed


def test_fails_when_a_scenario_is_missing_repeated_or_unknown():
    good = {"Builtin.Correctness": [{"value": 1.0}], "figures": [{"value": 1.0}]}
    both = {"s": ONE_EACH["s"], "t": ONE_EACH["s"]}
    lines, passed = judged([scenario(**good)], both)
    assert not passed and any("t: 0 results" in line for line in lines)
    lines, passed = judged([scenario(**good), scenario(**good)])
    assert not passed and any("s: 2 results" in line for line in lines)
    lines, passed = judged([scenario(**good), scenario(scenario_id="u", **good)])
    assert not passed and any("u: 1 results" in line for line in lines)


def test_a_scenario_with_no_expected_trajectory_is_not_put_to_the_trajectory_evaluator():
    limits = LIMITS | {"Builtin.TrajectoryInOrderMatch": 1.0}
    tracked = NS(scenario_id="tracked", turns=[1, 2], expected_trajectory=["orders___list_orders"])
    declined = NS(scenario_id="declined", turns=[1], expected_trajectory=None)
    expected = gate.expected_scores([tracked, declined], limits, per_turn={"Builtin.Correctness"})
    assert expected == {
        "tracked": {"Builtin.Correctness": 2, "figures": 1, "Builtin.TrajectoryInOrderMatch": 1},
        "declined": {"Builtin.Correctness": 1, "figures": 1},
    }
