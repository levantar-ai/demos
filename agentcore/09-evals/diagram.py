"""Generate the architecture diagram for post 09.

Run from this directory: python3 diagram.py
Produces architecture.png referenced by POST.md.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))

from diagram_sizing import cluster_margin
from diagram_sizing import fs as _fs
from diagram_sizing import node_height as _h
from diagrams import Cluster, Diagram, Edge
from diagrams.aws.compute import Lambda
from diagrams.aws.management import Cloudwatch
from diagrams.aws.ml import Bedrock
from diagrams.programming.language import Python

graph_attr = {
    "pad": "0.6",
    "nodesep": "0.9",
    "ranksep": "1.4",
    "fontsize": _fs(20),
    "fontcolor": "#0e1216",
    "labelloc": "t",
    # Curved edges, so a connector passes beside a label rather than
    # through it on the way into the node.
    "splines": "spline",
    "compound": "true",
}
node_attr = {"fontsize": _fs(13)}
edge_attr = {"fontsize": _fs(12), "fontcolor": "#4a5158"}

# Post 08's agent, unchanged. The gate replays a golden dataset against it,
# reads the spans each session left in CloudWatch and has AgentCore
# Evaluations score them. The online evaluation scores live sessions with
# the same custom evaluators.

with Diagram(
    "The agent of post 08, scored from its traces by AgentCore Evaluations",
    filename=os.environ.get("DIAGRAM_OUT", "architecture"),
    outformat="png",
    show=False,
    direction="LR",
    graph_attr=graph_attr,
    node_attr=node_attr,
    edge_attr=edge_attr,
):
    gate = Python("the gate\nreplays the golden dataset", height=_h(2))
    agent = Bedrock("the order agent\non AgentCore Runtime", height=_h(2))
    traces = Cloudwatch("CloudWatch\nthe spans of each session", height=_h(2))

    with Cluster(
        "AgentCore Evaluations",
        graph_attr={"fontsize": _fs(15), "margin": cluster_margin(40), "bgcolor": "#f6f3ec"},
    ):
        evaluate = Bedrock("Evaluate, on demand\nas the gate's role", height=_h(2))
        online = Bedrock("online evaluation\nlive sessions, once idle", height=_h(2))

    with Cluster(
        "the evaluators",
        graph_attr={"fontsize": _fs(15), "margin": cluster_margin(40), "bgcolor": "#eef3f1"},
    ) as evaluators:
        builtin = Bedrock("built-in\ncorrectness, goal, trajectory", height=_h(2))
        judge = Bedrock("custom judge\nClaude Haiku 4.5", height=_h(2))
        figures = Lambda("figures check\na Lambda, no model", height=_h(2))

    gate >> Edge(label="each turn,\na customer's JWT") >> agent
    agent >> Edge(label="spans", style="dashed") >> traces
    traces >> Edge(label="a session's spans", style="dashed") >> gate
    gate >> Edge(label="spans and\nthe expected answers") >> evaluate
    traces >> Edge(label="sampled sessions", style="dashed") >> online
    # One edge from each to the evaluators as a group, cut off at the
    # cluster's edge, so no connector runs through an evaluator's label.
    evaluate >> Edge(label="all five", lhead=evaluators.name) >> judge
    online >> Edge(label="those needing\nno expected answer", lhead=evaluators.name) >> judge
