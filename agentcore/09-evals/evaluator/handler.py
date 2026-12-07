"""The figures check as a code-based evaluator.

AgentCore Evaluations invokes this Lambda with a session's spans and the
trace to score. It answers one question about that turn with no model
involved: does every figure in the agent's answer appear in what a tool
returned? It compares text. It does not show that a figure means in the
answer what it meant in the tool's output.

It is the check the agent has run on itself since post 06
(agent/model.py, unsupported_figures), applied from outside to what the
trace recorded. What `run_python` printed in the turn supports any figure;
what the orders tool returned anywhere in the session supports what can be
read from a row, an identifier, a year or an amount; the year the turn ran
in supports itself. The three patterns are copied from the agent, because
this function is deployed on its own and shares no code with the image.

The function reads the event and returns a verdict. It calls nothing and
logs nothing from the spans, which carry the customer's orders.
"""

import re
from datetime import datetime, timezone

RUN_PYTHON = "run_python"
LIST_ORDERS = "orders___list_orders"
# How many unsupported figures the explanation names.
NAMED = 10
MAX_FIGURE_CHARS = 32
READ_FIGURE_DIGITS = 3

FIGURE = re.compile(r"\d[\d,]*(?:\.\d+)?")
MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
# The day is never the end of a decimal: "£113.30" then "February" on the
# next line is a price and a month, not the 30th.
NOT_A_FIGURE = re.compile(
    rf"\b[A-Za-z]+-\d+\b|\b\d{{1,2}}(?:st|nd|rd|th)\b|(?<![\d.,])\d{{1,2}}\s+(?:{MONTHS})\b|\b(?:{MONTHS})\s+\d{{1,2}}\b(?![.,]\d)"
)


def figures_in(text):
    return {f for f in (m.group().replace(",", "") for m in FIGURE.finditer(text or "")) if len(f) <= MAX_FIGURE_CHARS}


def figures_claimed(answer):
    return figures_in(NOT_A_FIGURE.sub(" ", answer or ""))


def read_figures(text):
    return {f for f in figures_in(text) if "." in f or len(f) >= READ_FIGURE_DIGITS}


def _attributes(span):
    attributes = span.get("attributes")
    return attributes if isinstance(attributes, dict) else {}


def _choice(span):
    """What a span's gen_ai.choice event recorded: the agent's reply on an
    invoke_agent span, the tool's result on an execute_tool span."""
    for event in span.get("events") or []:
        if isinstance(event, dict) and event.get("name") == "gen_ai.choice":
            message = (event.get("attributes") or {}).get("message")
            if isinstance(message, str):
                return message
    return None


def _spans(event):
    spans = (event.get("evaluationInput") or {}).get("sessionSpans")
    return [s for s in spans if isinstance(s, dict)] if isinstance(spans, list) else []


def unsupported(spans, trace_id):
    """The figures in the trace's last answer that no tool returned, or None
    when the trace holds no answer to check."""
    answer, answered_at = None, -1
    results = []
    for span in spans:
        attributes = _attributes(span)
        operation = attributes.get("gen_ai.operation.name")
        in_trace = span.get("traceId") == trace_id
        ended = span.get("endTimeUnixNano") or 0
        text = _choice(span)
        if text is None:
            continue
        if operation == "invoke_agent" and in_trace:
            # A turn the agent asked the model to restate has two; the later
            # one is what the customer was sent.
            if ended >= answered_at:
                answer, answered_at = text, ended
        elif operation == "execute_tool" and attributes.get("gen_ai.tool.status") == "success":
            results.append((attributes.get("gen_ai.tool.name"), in_trace, ended, text))
    if answer is None:
        return None
    support = set()
    for tool, in_trace, ended, text in results:
        # Only what a tool had returned by the time of the answer. A later
        # turn's orders cannot support an earlier turn's figure.
        if ended > answered_at:
            continue
        if tool == RUN_PYTHON and in_trace:
            support |= figures_in(text)
        elif tool == LIST_ORDERS:
            support |= read_figures(text)
    if answered_at > 0:
        support.add(str(datetime.fromtimestamp(answered_at / 1e9, tz=timezone.utc).year))
    return sorted(figure for figure in figures_claimed(answer) if figure not in support)


def handler(event, context):
    if not isinstance(event, dict):
        return {"errorCode": "BAD_INPUT", "errorMessage": "the event is not an object"}
    traces = (event.get("evaluationTarget") or {}).get("traceIds") or []
    if len(traces) != 1 or not isinstance(traces[0], str):
        return {"errorCode": "BAD_TARGET", "errorMessage": "expected exactly one trace to score"}
    missing = unsupported(_spans(event), traces[0])
    if missing is None:
        return {"errorCode": "NO_ANSWER", "errorMessage": "the trace holds no agent answer to check"}
    if missing:
        named = ", ".join(missing[:NAMED]) + (f" and {len(missing) - NAMED} more" if len(missing) > NAMED else "")
        return {"label": "FAIL", "value": 0.0, "explanation": f"Figures in the answer that no tool returned: {named}"}
    return {"label": "PASS", "value": 1.0, "explanation": "Every figure checked in the answer appears in what a tool returned."}
