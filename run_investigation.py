import argparse
import json
from pathlib import Path
from uuid import uuid4

from langgraph.checkpoint.sqlite import SqliteSaver

from workflow import build_workflow


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["start", "show", "resume"])
    parser.add_argument("--service", default="checkout")
    parser.add_argument("--thread")
    parser.add_argument("--pause-before-verifier", action="store_true")
    parser.add_argument("--llm", action="store_true")
    parser.add_argument(
        "--followup",
        action="store_true",
        help="Allow one dependency-health follow-up after verification.",
    )
    parser.add_argument(
        "--goal",
        default="Investigate service errors and recent deployments.",
    )
    args = parser.parse_args()

    if args.command != "start" and not args.thread:
        parser.error("show and resume require --thread")
    if args.pause_before_verifier and args.command != "start":
        parser.error("--pause-before-verifier is only for start")

    root = Path(__file__).resolve().parent
    database = root / "data" / "checkpoints.sqlite"
    database.parent.mkdir(exist_ok=True)

    thread_id = args.thread or str(uuid4())
    config = {"configurable": {"thread_id": thread_id}}

    with SqliteSaver.from_conn_string(str(database)) as saver:
        graph = build_workflow(
            checkpointer=saver,
            use_llm=args.llm,
            enable_followup=args.followup,
            interrupt_before=(
                ["verifier"] if args.pause_before_verifier else None
            ),
        )
        snapshot = graph.get_state(config)

        if args.command == "start":
            if snapshot.values:
                parser.error("Thread already exists; choose a new ID.")
            graph.invoke(
                {"service": args.service, "goal": args.goal},
                config=config,
            )

        elif args.command == "resume":
            if not snapshot.values:
                parser.error("No saved investigation for this thread.")
            if not snapshot.next:
                parser.error("Investigation is already complete.")
            graph.invoke(None, config=config)

        snapshot = graph.get_state(config)
        if not snapshot.values:
            parser.error("No saved investigation for this thread.")

        state = snapshot.values
        print("Thread:", thread_id)
        print("Pending nodes:", snapshot.next)

        result = state.get("result")
        if result is None:
            print("Paused — no final result yet.")
        else:
            print(json.dumps(result, indent=2))

        request = state.get("approval_request")
        if request and snapshot.next == ("approval",):
            print("\nPENDING APPROVAL — simulation only:")
            print(json.dumps(request, indent=2))
            print(
                "\nUse decide_investigation.py approve or reject "
                f"--thread {thread_id}"
            )

        if state.get("approval_decision"):
            print("\nApproval decision:", state["approval_decision"])
            print("Outcome:", state.get("simulation_outcome"))

        print("\nSaved execution trace:")
        for event in state.get("trace", []):
            print(" -", event)


if __name__ == "__main__":
    main()
