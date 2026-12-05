import argparse
import json
from pathlib import Path
from typing import TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt


class ApprovalState(TypedDict, total=False):
    service: str
    target_version: str
    decision: str
    outcome: str
    simulated: bool


def approval_node(state: ApprovalState) -> dict:
    decision = interrupt({
        "action": "SIMULATED rollback",
        "service": state["service"],
        "target_version": state["target_version"],
        "notice": "Training exercise. No deployment will be changed.",
        "allowed_decisions": ["approve", "reject"],
    })
    if decision not in ("approve", "reject"):
        raise ValueError("Decision must be approve or reject.")
    return {"decision": decision}


def finish_node(state: ApprovalState) -> dict:
    # No HTTP request, shell command, or deployment change occurs here.
    if state["decision"] == "approve":
        outcome = (
            f"SIMULATED rollback of {state['service']} "
            f"to {state['target_version']}."
        )
    else:
        outcome = "Rejected. No simulated rollback performed."
    return {"outcome": outcome, "simulated": True}


def build_approval_graph(saver):
    builder = StateGraph(ApprovalState)
    builder.add_node("approval", approval_node)
    builder.add_node("finish", finish_node)
    builder.add_edge(START, "approval")
    builder.add_edge("approval", "finish")
    builder.add_edge("finish", END)
    return builder.compile(checkpointer=saver)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["propose", "approve", "reject", "show"])
    parser.add_argument("--thread", required=True)
    args = parser.parse_args()

    database = Path(__file__).resolve().parent / "data" / "approvals.sqlite"
    database.parent.mkdir(exist_ok=True)
    config = {"configurable": {"thread_id": args.thread}}

    with SqliteSaver.from_conn_string(str(database)) as saver:
        graph = build_approval_graph(saver)
        snapshot = graph.get_state(config)

        if args.command == "propose":
            if snapshot.values:
                parser.error("Thread already exists; choose a new ID.")
            output = graph.invoke(
                {"service": "checkout", "target_version": "v1.1.0"},
                config=config,
            )
            for pending in output.get("__interrupt__", []):
                print(json.dumps(pending.value, indent=2))

        elif args.command in ("approve", "reject"):
            if not snapshot.values or not snapshot.next:
                parser.error("No pending approval for this thread.")
            graph.invoke(Command(resume=args.command), config=config)

        snapshot = graph.get_state(config)
        if not snapshot.values:
            parser.error("Thread not found.")

        print("Thread:", args.thread)
        print("Pending nodes:", snapshot.next)
        print(json.dumps(snapshot.values, indent=2))


if __name__ == "__main__":
    main()
