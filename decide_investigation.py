import argparse
import json
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from workflow import build_workflow


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("decision", choices=["approve", "reject"])
    parser.add_argument("--thread", required=True)
    args = parser.parse_args()

    database = Path(__file__).resolve().parent / "data" / "checkpoints.sqlite"
    if not database.is_file():
        raise SystemExit("No investigation database found.")

    config = {"configurable": {"thread_id": args.thread}}

    with SqliteSaver.from_conn_string(str(database)) as saver:
        graph = build_workflow(checkpointer=saver)
        snapshot = graph.get_state(config)

        if not snapshot.values:
            raise SystemExit("Investigation not found.")
        if snapshot.next != ("approval",):
            raise SystemExit(
                "No pending approval. No decision or action recorded."
            )
        if not snapshot.values.get("approval_request"):
            raise SystemExit("Approval request missing; refusing to continue.")

        print("Pending request:")
        print(json.dumps(snapshot.values["approval_request"], indent=2))

        output = graph.invoke(
            Command(resume=args.decision),
            config=config,
        )
        print("\nDecision:", output["approval_decision"])
        print("Outcome:", output["simulation_outcome"])


if __name__ == "__main__":
    main()
