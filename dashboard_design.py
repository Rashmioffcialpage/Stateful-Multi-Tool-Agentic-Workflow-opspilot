from html import escape

import streamlit as st


def render_header():
    st.markdown("""
<style>
.stApp { background: #f3f6fa; color: #18263a; }
.block-container {
    max-width: 1320px;
    padding-top: 2rem;
    padding-bottom: 3rem;
}
h1, h2, h3 { letter-spacing: -.035em; }
[data-testid="stSidebar"] {
    background: #eaf0f6;
    border-right: 1px solid #d6e0eb;
}
[data-testid="stForm"] {
    background: white;
    border: 1px solid #dce5ef;
    border-radius: 20px;
    padding: 24px;
    box-shadow: 0 8px 28px #18263a05;
}
[data-testid="stMetric"] {
    background: white;
    border: 1px solid #dce5ef;
    border-radius: 16px;
    padding: 20px;
}
[data-testid="stMetricValue"] {
    font-size: clamp(1.1rem, 2vw, 1.65rem);
    font-weight: 650;
    color: #172d45;
}
button[kind="primary"],
[data-testid="stBaseButton-primaryFormSubmit"] {
    background: #087f8c !important;
    border-color: #087f8c !important;
    color: white !important;
    border-radius: 10px;
}
button[kind="primary"]:hover {
    background: #066775 !important;
    border-color: #066775 !important;
}
.ops-hero {
    background: linear-gradient(120deg, #11243b, #173c52);
    border: 1px solid #24465b;
    border-radius: 24px;
    padding: 36px;
    margin-bottom: 26px;
    color: #fff;
    position: relative;
    overflow: hidden;
}
.ops-hero::after {
    content: "";
    position: absolute;
    width: 240px; height: 240px;
    right: -60px; top: -100px;
    border: 40px solid #43c8bc12;
    border-radius: 50%;
    pointer-events: none;
}
.ops-eyebrow {
    font-size: .72rem;
    letter-spacing: .16em;
    font-weight: 700;
    color: #91e0d8;
    margin-bottom: 12px;
}
.ops-hero h1 {
    color: white;
    font-size: clamp(2.2rem, 5vw, 3.6rem);
    line-height: 1.05;
    padding: 0;
    margin: 0 0 14px;
}
.ops-hero p {
    color: #c3d5e2;
    max-width: 670px;
    line-height: 1.7;
    margin: 0;
}
.ops-tags { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 24px; }
.ops-tag {
    border: 1px solid #ffffff29;
    background: #ffffff08;
    border-radius: 100px;
    padding: 6px 12px;
    font-size: .75rem;
    color: #dcebf3;
}
.ops-evidence {
    background: #fff;
    border: 1px solid #dce5ef;
    border-left: 3px solid #087f8c;
    border-radius: 14px;
    padding: 18px 22px;
    margin-bottom: 12px;
}
.ops-source {
    color: #087584;
    font-size: .7rem;
    font-weight: 750;
    letter-spacing: .1em;
    text-transform: uppercase;
    margin-bottom: 8px;
}
.ops-finding { color: #24374c; line-height: 1.65; font-size: .95rem; }
.ops-event {
    display: flex;
    gap: 14px;
    align-items: baseline;
    padding: 11px 4px;
    border-bottom: 1px solid #e1e8f0;
}
.ops-number {
    font-family: monospace;
    font-size: .75rem;
    color: #087584;
    background: #e2f3f1;
    border-radius: 6px;
    padding: 3px 7px;
    flex-shrink: 0;
}
.ops-event-text {
    font-family: monospace;
    font-size: .82rem;
    color: #30465c;
    overflow-wrap: anywhere;
}
@media (max-width: 640px) {
    .ops-hero { padding: 25px; border-radius: 18px; }
    [data-testid="stForm"] { padding: 16px; }
    .block-container { padding-top: 1rem; }
}
</style>

<div class="ops-hero">
  <div class="ops-eyebrow">OPSPILOT / INVESTIGATION WORKSPACE</div>
  <h1>Evidence before action.</h1>
  <p>Investigate service incidents, follow the evidence,
  and keep every decision reviewable.</p>
  <div class="ops-tags">
    <span class="ops-tag">Fictional operational data</span>
    <span class="ops-tag">Persistent investigations</span>
    <span class="ops-tag">Human review · Simulated actions</span>
  </div>
</div>
""", unsafe_allow_html=True)


def render_evidence(item):
    source = escape(str(item["source"]).replace("_", " "))
    finding = escape(str(item["finding"]))
    st.markdown(
        f'<div class="ops-evidence">'
        f'<div class="ops-source">{source}</div>'
        f'<div class="ops-finding">{finding}</div></div>',
        unsafe_allow_html=True,
    )


def render_timeline(events):
    rows = []
    for index, event in enumerate(events, 1):
        rows.append(
            f'<div class="ops-event">'
            f'<span class="ops-number">{index:02d}</span>'
            f'<span class="ops-event-text">{escape(str(event))}</span>'
            f'</div>'
        )
    st.markdown("".join(rows), unsafe_allow_html=True)
