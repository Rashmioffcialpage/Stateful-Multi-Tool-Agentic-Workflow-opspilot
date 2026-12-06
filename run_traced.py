import json
from functools import wraps
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv
from langfuse import get_client
from langgraph.checkpoint.sqlite import SqliteSaver

from tool_tracing import trace_tools
from workflow import build_workflow

ROOT = Path(__file__).resolve().parent


def main():
    load_dotenv(ROOT / ".env")
    client = get_client()
    thread_id = f"traced-{uuid4()}"
    database = ROOT / "data" / "checkpoints.sqlite"
    database.parent.mkdir(exist_ok=True)

    def wrap_node(name, function):
        @wraps(function)
        def traced(state):
            with client.start_as_current_observation(
                as_type="span",
                name=f"opspilot.{name}",
                input={"service": state["service"]},
            ) as span:
                with trace_tools(client):
                    output = function(state)
                recorded = {}
                for field in ("plan", "result", "trace", "errors"):
                    if field in output:
                        recorded[field] = output[field]
                span.update(output=recorded)
                if output.get("errors"):
                    span.update(
                        level="ERROR",
                        status_message="Evidence collection reported errors.",
                    )
                return output
        return traced

    try:
        if not client.auth_check():
            raise SystemExit("Langfuse authentication failed.")

        with client.start_as_current_observation(
            as_type="span",
            name="opspilot.investigation",
            input={"service": "checkout"},
            metadata={
                "thread_id": thread_id,
                "data": "fictional",
                "planner": "gemini",
            },
        ) as root_span:
            with SqliteSaver.from_conn_string(str(database)) as saver:
                graph = build_workflow(
                    checkpointer=saver,
                    use_llm=True,
                    enable_followup=True,
                    node_wrapper=wrap_node,
                )
                output = graph.invoke(
                    {
                        "service": "checkout",
                        "goal": "Investigate checkout errors after deployment.",
                    },
                    config={"configurable": {"thread_id": thread_id}},
                )
                root_span.update(output=output["result"])

            print("Thread:", thread_id)
            print(json.dumps(output["result"], indent=2))
            if output["errors"]:
                raise SystemExit("Investigation reported tool errors.")
            print("\nInvestigation completed; check Langfuse for its trace.")
    finally:
        client.flush()
        client.shutdown()


if __name__ == "__main__":
    main()
