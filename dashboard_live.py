import sqlite3

import streamlit as st
from langgraph.checkpoint.sqlite import SqliteSaver

from tools import DATABASE as METRICS_DATABASE


def render_recent(database):
    st.subheader("Recent investigations")
    active_thread = st.session_state.get("thread_id")
    if active_thread:
        st.caption("Currently displayed investigation")
        st.code(active_thread, language=None)
    st.caption(
        "Selecting a history entry previews its details. "
        "Click Open selected investigation to display it."
    )
    entries = {}
    with SqliteSaver.from_conn_string(str(database)) as saver:
        for checkpoint in saver.list(None, limit=200):
            thread = checkpoint.config["configurable"]["thread_id"]
            values = checkpoint.checkpoint.get("channel_values", {})
            if thread in entries or not values.get("service"):
                continue
            result = values.get("result", {})
            entries[thread] = {
                "service": values["service"],
                "outcome": result.get("recommended_action", "in progress"),
                "saved": checkpoint.checkpoint.get("ts", ""),
            }

    if not entries:
        st.caption("Your saved investigations will appear here.")
        return

    selected = st.selectbox(
        "Choose an investigation to open",
        options=list(entries),
        format_func=lambda thread: (
            f"{entries[thread]['service']} · "
            f"{entries[thread]['outcome'].replace('_', ' ')} · "
            f"{thread[-8:]}"
        ),
        key="recent_investigation",
    )
    if selected:
        st.caption("Last checkpoint: " + entries[selected]["saved"])
        if st.button("Open selected investigation", key="open_recent"):
            st.session_state["thread_id"] = selected

    st.caption("History covers the 200 most recent saved checkpoints.")


def run_with_progress(graph, inputs, config):
    names = {
        "save_run_settings": "Execution settings saved",
        "planner": "Plan validated",
        "executor": "Initial evidence collection finished",
        "verifier": "Evidence verified",
        "dependency_followup": "Dependency follow-up finished",
        "approval_gate": "Approval policy checked",
        "approval": "Operator decision recorded",
    }
    with st.status("Investigation running…", expanded=True) as status:
        try:
            # Updates arrive after each graph node completes.
            for update in graph.stream(
                inputs, config=config, stream_mode="updates"
            ):
                for node, output in update.items():
                    if node == "__interrupt__":
                        continue
                    st.write("✓ " + names.get(node, node))
                    if isinstance(output, dict) and output.get("errors"):
                        st.warning("Evidence collection reported an error.")

            snapshot = graph.get_state(config)
            if snapshot.next == ("approval",):
                label = "Paused — operator review required"
            elif snapshot.values.get("errors"):
                label = "Finished with evidence errors"
            else:
                label = "Investigation finished"

            status.update(
                label=label,
                state="error" if snapshot.values.get("errors") else "complete",
                expanded=True,
            )
        except Exception:
            status.update(label="Investigation stopped", state="error")
            raise


def render_metric_charts(state):
    snapshot = state.get("metric_snapshot")
    if not snapshot:
        st.info(
            "This older investigation has no saved chart snapshot. "
            "Start a new investigation to capture one."
        )
        return

    values = snapshot["rows"]
    if not values:
        return

    comparison = state.get("observations", {}).get("deployment_comparison", {})
    cutoff = comparison.get("deployment_time")

    st.subheader("Service signals")
    st.caption(
        "Fictional historical replay · UTC timestamps · "
        "Chart observations were saved at investigation start. "
        "Charts and verification use the same saved metric snapshot."
    )
    st.caption("Snapshot captured: " + snapshot["captured_at"])
    st.caption(
        "These charts remain unchanged when the fixture database changes."
    )

    columns = st.columns(2)
    for column, field, title, color in [
        (columns[0], "error_rate", "Error rate", "#087f8c"),
        (columns[1], "latency_ms", "Latency (ms)", "#5269a7"),
    ]:
        y_axis = {"format": ".0%"} if field == "error_rate" else {}
        line = {
            "data": {"values": values},
            "mark": {
                "type": "line",
                "point": True,
                "color": color,
                "strokeWidth": 3,
            },
            "encoding": {
                "x": {
                    "field": "time",
                    "type": "temporal",
                    "title": "Observation time (UTC)",
                    "scale": {"type": "utc"},
                },
                "y": {
                    "field": field,
                    "type": "quantitative",
                    "title": title,
                    "axis": y_axis,
                    "scale": {"zero": True},
                },
                "tooltip": [
                    {"field": "time", "type": "temporal", "title": "Time"},
                    {"field": field, "type": "quantitative", "title": title},
                ],
            },
        }
        layers = [line]
        if cutoff:
            layers.append({
                "data": {"values": [{"time": cutoff, "label": "Deployment"}]},
                "mark": {
                    "type": "rule",
                    "color": "#bc7742",
                    "strokeDash": [5, 4],
                },
                "encoding": {
                    "x": {
                        "field": "time",
                        "type": "temporal",
                        "scale": {"type": "utc"},
                    },
                    "tooltip": [{"field": "label", "type": "nominal"}],
                },
            })

        with column:
            st.vega_lite_chart(
                {
                    "height": 240,
                    "title": title,
                    "layer": layers,
                    "config": {"view": {"stroke": None}},
                },
                use_container_width=True,
            )

    if cutoff:
        st.caption(
            "Dashed amber line: deployment time. "
            "Temporal association does not establish causation."
        )

    with st.expander("View chart data"):
        st.dataframe(values, use_container_width=True)
