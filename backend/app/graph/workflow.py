"""The analysis graph (replaces the old planner). The graph is fixed by code: no LLM decides what runs.

START -> start -> recall -> tag -> prices -+-> report <-> judge -> accept_report -+
                                           +-> charts ---------------------------+-> save -> remember -> END
                                           +-> retirement -----------------------+

report <-> judge: a draft scoring below JUDGE_RETRY_BELOW is rewritten with the judge's
feedback, up to JUDGE_MAX_ATTEMPTS drafts. save waits for all three branches.
"""

from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy

from app.graph import nodes
from app.graph.state import AnalysisState

# Retry steps that only talk to our database/APIs and do not catch their own errors
DB_RETRY = RetryPolicy(max_attempts=3, initial_interval=1.0)


def build_graph(checkpointer=None, store=None):
    g = StateGraph(AnalysisState)
    g.add_node("start", nodes.start, retry_policy=DB_RETRY)
    g.add_node("recall", nodes.recall, retry_policy=DB_RETRY)
    g.add_node("tag", nodes.tag, retry_policy=DB_RETRY)
    g.add_node("prices", nodes.update_prices, retry_policy=DB_RETRY)
    g.add_node("report", nodes.report)
    g.add_node("judge", nodes.review)
    g.add_node("accept_report", nodes.accept_report)
    g.add_node("charts", nodes.charts)
    g.add_node("retirement", nodes.retirement_plan)
    g.add_node("save", nodes.save, retry_policy=DB_RETRY)
    g.add_node("remember", nodes.remember, retry_policy=DB_RETRY)

    g.add_edge(START, "start")
    g.add_conditional_edges("start", lambda s: END if s.get("status") == "missing" else "recall", ["recall", END])
    g.add_edge("recall", "tag")
    g.add_edge("tag", "prices")
    for branch in ("report", "charts", "retirement"):  # three branches run at the same time
        g.add_edge("prices", branch)
    g.add_edge("report", "judge")
    g.add_conditional_edges("judge", nodes.after_review, ["report", "accept_report"])
    g.add_edge(["accept_report", "charts", "retirement"], "save")  # wait for all three
    g.add_edge("save", "remember")
    g.add_edge("remember", END)
    return g.compile(checkpointer=checkpointer, store=store, name="analysis")


# For `langgraph dev` / LangGraph Studio (langgraph.json). Studio adds its own persistence.
graph = build_graph()
