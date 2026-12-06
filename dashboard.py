from metric_snapshots import capture_metrics
from dashboard_live import render_recent, run_with_progress, render_metric_charts
from dashboard_design import render_header, render_evidence, render_timeline
from pathlib import Path
from uuid import uuid4

import streamlit as st
from dotenv import load_dotenv
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from workflow import build_workflow

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
DATABASE = ROOT / "data" / "checkpoints.sqlite"
DATABASE.parent.mkdir(exist_ok=True)

st.set_page_config(page_title="OpsPilot", page_icon="🧭", layout="wide")
render_header()

with st.sidebar:
    st.header("Investigation")
    render_recent(DATABASE)
    st.divider()
    use_llm = st.checkbox("Use Gemini planner", value=False)
    followup = st.checkbox("Allow dependency follow-up", value=True)
    st.caption(
        "Gemini uses your configured API key and may consume quota. "
        "Without Gemini, the planner uses a fixed plan."
    )
    st.divider()
    saved_thread = st.text_input("Open a saved thread")
    if st.button("Load investigation") and saved_thread.strip():
        st.session_state["thread_id"] = saved_thread.strip()

with st.form("new_investigation"):
    scenario = st.selectbox(
        "Incident scenario",
        [
            "Checkout · dependency investigation",
            "Rollback rehearsal · operator approval",
        ],
    )
    selected_service = (
        "checkout-rehearsal"
        if scenario.startswith("Rollback")
        else "checkout"
    )
    st.caption(
        "Both scenarios use fictional historical data. "
        "Enable dependency follow-up for the complete scenario."
    )
    goal = st.text_area(
        "What should OpsPilot investigate?",
        value="Investigate checkout errors after the latest deployment.",
        max_chars=2000,
    )
    st.caption("Choose a scenario above; approval always remains simulated.")
    submitted = st.form_submit_button(
        "Start investigation", type="primary"
    )

if submitted:
    if not goal.strip():
        st.warning("Enter an investigation goal.")
    else:
        thread_id = f"dashboard-{uuid4()}"
        st.session_state["thread_id"] = thread_id
        try:
            with st.spinner("Gathering and verifying evidence..."):
                with SqliteSaver.from_conn_string(str(DATABASE)) as saver:
                    graph = build_workflow(
                        checkpointer=saver,
                        use_llm=use_llm,
                        enable_followup=followup,
                    )
                    run_with_progress(
                        graph,
                        {
                            "service": selected_service,
                            "goal": goal.strip(),
                            "metric_snapshot": capture_metrics(selected_service),
                        },
                        {"configurable": {"thread_id": thread_id}},
                    )
        except Exception as error:
            st.error(
                f"Investigation stopped: {type(error).__name__}. "
                "Check the mock API and local configuration."
            )

thread_id = st.session_state.get("thread_id")
if thread_id:
    st.caption(f"Currently displayed thread: {thread_id}")
    config = {"configurable": {"thread_id": thread_id}}

    with SqliteSaver.from_conn_string(str(DATABASE)) as saver:
        graph = build_workflow(checkpointer=saver)
        snapshot = graph.get_state(config)
        state = snapshot.values

    if not state:
        st.info("No saved investigation found for this thread.")
    else:
        with st.expander("Saved run details"):
            settings = state.get("execution_settings")
            if settings:
                st.json(settings)
            else:
                st.caption("Older investigation: execution settings were not saved.")

            snapshot_info = state.get("metric_snapshot")
            if snapshot_info:
                st.caption(
                    "Metric snapshot captured: "
                    + snapshot_info["captured_at"]
                )
                st.caption(
                    f"Saved observations: {len(snapshot_info['rows'])}"
                )

        result = state.get("result")
        if result:
            st.subheader("Investigation result")
            st.info(result["summary"])

            columns = st.columns(3)
            columns[0].metric(
                "Status", result["status"].replace("_", " ").title()
            )
            columns[1].metric(
                "Recommendation",
                result["recommended_action"].replace("_", " ").title(),
            )
            columns[2].metric(
                "Follow-up rounds", state.get("followup_attempts", 0)
            )

            render_metric_charts(state)
            st.subheader("Evidence")
            for item in result["evidence"]:
                render_evidence(item)

            with st.expander("Limitations"):
                for limitation in result["limitations"]:
                    st.write("• " + limitation)

        request = state.get("approval_request")
        if snapshot.next == ("approval",) and request:
            st.subheader("Operator review")
            st.warning("Simulation only. No deployment will be changed.")
            st.json(request)

            left, right = st.columns(2)
            decision = None
            if left.button("Approve simulation", type="primary"):
                decision = "approve"
            if right.button("Reject simulation"):
                decision = "reject"

            if decision:
                with SqliteSaver.from_conn_string(str(DATABASE)) as saver:
                    graph = build_workflow(checkpointer=saver)
                    current = graph.get_state(config)
                    if current.next == ("approval",):
                        graph.invoke(Command(resume=decision), config=config)
                st.rerun()

        if state.get("simulation_outcome"):
            st.success(state["simulation_outcome"])

        if snapshot.next and snapshot.next != ("approval",):
            st.warning(
                "This investigation is incomplete. "
                "Use the CLI to inspect or resume it."
            )

        with st.expander("Execution trace", expanded=True):
            render_timeline(state.get("trace", []))

        performance = state.get("tool_performance", [])
        if performance:
            st.subheader("Tool performance")
            st.caption(
                "Measured elapsed time includes retries and backoff. "
                "This table covers tool calls, not planner or verifier time."
            )
            st.dataframe(
                [
                    {
                        "Tool": item["tool"],
                        "Status": item["status"],
                        "Attempts": item["attempt_count"],
                        "Retries": item["retry_count"],
                        "Elapsed (ms)": item["elapsed_ms"],
                        "Error": item.get("error_type") or "",
                    }
                    for item in performance
                ],
                use_container_width=True,
                hide_index=True,
            )
            with st.expander("Individual attempt details"):
                st.json(performance)

        with st.expander("Validated plan"):
            st.json(state.get("plan", {}))

        import json
        st.download_button(
            "Download investigation",
            data=json.dumps(state, indent=2, default=str),
            file_name=f"{thread_id}.json",
            mime="application/json",
        )

st.divider()
st.caption(
    "Historical fictional snapshots. Timing does not establish causation. "
    "All rollback outcomes are simulations."
)
