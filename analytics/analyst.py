"""Retrieve a metric definition, call its read-only aggregate, optionally narrate with Vertex AI."""
import argparse
import json
import os
from pathlib import Path
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from sklearn.feature_extraction.text import TfidfVectorizer

CATALOG = {
    "orders": "How many orders were placed? Count distinct orders including refunds.",
    "refunds": "How many orders were refunded? Count full refunds and refunded orders.",
    "net_paise": "What were net sales or revenue in rupees? Sales exclude refunds.",
}
vectors = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
SEARCH_TERMS = {
    "orders": "order count number placed orders total orders",
    "refunds": "refunds refunded orders refund count full refunds",
    "net_paise": "net sales revenue rupees net sales amount",
}
catalog_index = vectors.fit_transform([SEARCH_TERMS[key] for key in CATALOG])


class State(TypedDict, total=False):
    question: str
    city: str
    metric: str
    answer: str
    evidence: dict


def build(report, narrator=None):
    rows = report["daily"]
    cities = {row["city"] for row in rows}

    def retrieve(state):
        if state["city"] != "All" and state["city"] not in cities:
            return {"answer": "Unknown city. Choose All, " + ", ".join(sorted(cities))}
        scores = (catalog_index @ vectors.transform([state["question"]]).T).toarray().ravel()
        best = scores.argsort()[::-1]
        if scores[best[0]] < 0.15 or scores[best[0]] - scores[best[1]] < 0.04:
            return {"answer": "Choose one supported metric: order count, refunds, or net sales."}
        return {"metric": list(CATALOG)[best[0]]}

    def aggregate(state):
        metric = state["metric"]
        chosen = [r for r in rows if state["city"] in ("All", r["city"])]
        value = sum(r[metric] for r in chosen)
        display = f"INR {value/100:,.2f}" if metric == "net_paise" else str(value)
        return {"answer": f"{metric}: {display}", "evidence": {
            "source": "report.json", "city": state["city"], "period": "November 2026",
            "metric": metric, "definition": CATALOG[metric], "value": value, "city_days": len(chosen)}}

    graph = StateGraph(State)
    graph.add_node("retrieve", retrieve)
    graph.add_node("aggregate", aggregate)
    graph.add_edge(START, "retrieve")
    graph.add_conditional_edges("retrieve", lambda s: "aggregate" if s.get("metric") else END)
    if narrator:
        graph.add_node("narrate", lambda s: {"answer": narrator(s["evidence"])})
        graph.add_edge("aggregate", "narrate")
        graph.add_edge("narrate", END)
    else:
        graph.add_edge("aggregate", END)
    return graph.compile()


def vertex_narration(evidence):
    from google import genai
    client = genai.Client(vertexai=True, project=os.environ["GOOGLE_CLOUD_PROJECT"],
                          location=os.environ["GOOGLE_CLOUD_LOCATION"])
    reply = client.models.generate_content(model=os.environ["VERTEX_MODEL"], contents=
        "Summarize this single synthetic monthly metric in one sentence. Convert net_paise "
        "to INR by dividing by 100. Cite report.json. Evidence: " + json.dumps(evidence))
    return reply.text


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Monthly metric lookup. Specify the city with --city.")
    p.add_argument("metric_question", help="Question identifying one metric only")
    p.add_argument("--city", default="All")
    p.add_argument("--vertex", action="store_true")
    args = p.parse_args()
    report = json.loads(Path(__file__).with_name("report.json").read_text())
    app = build(report, vertex_narration if args.vertex else None)
    print(json.dumps(app.invoke({"question": args.metric_question, "city": args.city}), indent=2))
