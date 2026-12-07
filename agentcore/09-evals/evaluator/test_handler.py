"""The figures evaluator against spans shaped as the runtime records them."""

import handler as h

TRACE = "6b01627036507ced237502267b61cf9f"
EARLIER = "6b0162845c93c80e455326066fd8860a"
ENDED = 1_783_000_000_000_000_000  # in 2026
ORDERS = '[{"text": "{\\"orders\\": [{\\"order_id\\": 1059, \\"placed_at\\": \\"2026-02-10\\", \\"items\\": 2, \\"total\\": 228.0}]}"}]'


def span(operation, message, trace=TRACE, tool=None, status="success", ended=ENDED):
    attributes = {"gen_ai.operation.name": operation}
    if tool:
        attributes |= {"gen_ai.tool.name": tool, "gen_ai.tool.status": status}
    events = [{"name": "gen_ai.choice", "attributes": {"message": message}}]
    return {"traceId": trace, "endTimeUnixNano": ended, "attributes": attributes, "events": events}


def event(*spans, traces=(TRACE,)):
    return {"evaluationInput": {"sessionSpans": list(spans)}, "evaluationTarget": {"traceIds": list(traces)}}


def answer(text, **kwargs):
    return span("invoke_agent", text, **kwargs)


def test_passes_when_the_code_printed_every_figure():
    result = h.handler(
        event(
            span("execute_tool", ORDERS, tool=h.LIST_ORDERS),
            span("execute_tool", '[{"text": "2026-02 310.50\\ntotal 743.80\\n"}]', tool=h.RUN_PYTHON),
            answer("February was your biggest month at £310.50, and you spent £743.80 in 2026."),
        ),
        None,
    )
    assert result == {"label": "PASS", "value": 1.0, "explanation": "Every figure checked in the answer appears in what a tool returned."}


def test_fails_and_names_a_figure_no_tool_returned():
    result = h.handler(
        event(span("execute_tool", ORDERS, tool=h.LIST_ORDERS), answer("You spent £743.80 across 7 orders.")), None
    )
    assert result["label"] == "FAIL" and result["value"] == 0.0
    assert "743.80" in result["explanation"] and "7" in result["explanation"]


def test_a_row_supports_what_can_be_read_from_it_and_not_a_count():
    spans = [span("execute_tool", ORDERS, tool=h.LIST_ORDERS)]
    assert h.unsupported(spans + [answer("Order 1059 was placed in 2026 for £228.0.")], TRACE) == []
    assert h.unsupported(spans + [answer("Order 1059 had 2 items.")], TRACE) == ["2"]


def test_identifiers_and_dates_are_not_figures():
    assert h.unsupported([answer("I can't share c-1001's orders. Yours arrived on 20 July, the 20th.")], TRACE) == []


def test_a_price_before_a_month_name_is_not_a_date():
    code = span("execute_tool", '[{"text": "2026-07 113.30\\n2026-02 310.50"}]', tool=h.RUN_PYTHON)
    assert h.unsupported([code, answer("- July: £113.30\n\nFebruary was your biggest month at £310.50.")], TRACE) == []


def test_code_output_from_an_earlier_turn_is_not_support():
    earlier = span("execute_tool", '[{"text": "743.80"}]', tool=h.RUN_PYTHON, trace=EARLIER)
    assert h.unsupported([earlier, answer("You spent £743.80.")], TRACE) == ["743.80"]


def test_the_orders_from_an_earlier_turn_are_support():
    earlier = span("execute_tool", ORDERS, tool=h.LIST_ORDERS, trace=EARLIER)
    assert h.unsupported([earlier, answer("Order 1059 came to £228.0.")], TRACE) == []


def test_the_orders_from_a_later_turn_are_not_support():
    later = span("execute_tool", ORDERS, trace=EARLIER, tool=h.LIST_ORDERS, ended=ENDED + 1)
    assert h.unsupported([later, answer("Order 1059 came to £228.0.")], TRACE) == ["1059", "228.0"]


def test_a_failed_tool_result_is_not_support():
    failed = span("execute_tool", '[{"text": "743.80"}]', tool=h.RUN_PYTHON, status="error")
    assert h.unsupported([failed, answer("You spent £743.80.")], TRACE) == ["743.80"]


def test_the_restated_answer_is_the_one_checked():
    code = span("execute_tool", '[{"text": "743.80"}]', tool=h.RUN_PYTHON)
    first = answer("You spent £743.80 over 7 orders.", ended=ENDED)
    restated = answer("You spent £743.80.", ended=ENDED + 5)
    assert h.unsupported([code, restated, first], TRACE) == []


def test_the_year_of_the_turn_supports_itself():
    assert h.unsupported([answer("Nothing yet in 2026.")], TRACE) == []
    assert h.unsupported([answer("Nothing yet in 2025.")], TRACE) == ["2025"]


def test_the_explanation_is_bounded():
    figures = " ".join(str(1000 + i) for i in range(25))
    result = h.handler(event(answer(figures)), None)
    assert result["explanation"].endswith("and 15 more")


def test_errors_for_what_it_cannot_score():
    assert h.handler(event(traces=()), None)["errorCode"] == "BAD_TARGET"
    assert h.handler(event(traces=(TRACE, EARLIER)), None)["errorCode"] == "BAD_TARGET"
    assert h.handler(event(span("execute_tool", ORDERS, tool=h.LIST_ORDERS)), None)["errorCode"] == "NO_ANSWER"
    assert h.handler([], None)["errorCode"] == "BAD_INPUT"
    assert h.handler({"evaluationInput": {"sessionSpans": "x"}, "evaluationTarget": {"traceIds": [TRACE]}}, None)[
        "errorCode"
    ] == "NO_ANSWER"
    malformed = {"traceId": TRACE, "attributes": "x", "events": [None, {"name": "gen_ai.choice", "attributes": None}]}
    assert h.handler(event(malformed, 7), None)["errorCode"] == "NO_ANSWER"
