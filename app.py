import os
import sys
import yaml
import pandas as pd
import plotly.express as px
import streamlit as st

# Add src/ to Python path
sys.path.append(os.path.join(os.path.dirname(__file__), "src"))
from agent import MetricForgeAgent

st.set_page_config(
    page_title="MetricForge — Amazon Ads Finance Semantic Engine",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom styling for executive dashboard polish
st.markdown(
    """
    <style>
    .block-container { padding-top: 1.4rem; padding-bottom: 2rem; }
    .status-pill {
        display: inline-block;
        padding: 4px 12px;
        border-radius: 16px;
        font-size: 0.82rem;
        font-weight: 600;
        margin-right: 8px;
        background-color: rgba(16, 185, 129, 0.14);
        color: #10b981;
        border: 1px solid rgba(16, 185, 129, 0.35);
    }
    .role-pill {
        display: inline-block;
        padding: 4px 12px;
        border-radius: 16px;
        font-size: 0.82rem;
        font-weight: 600;
        margin-right: 8px;
        background-color: rgba(59, 130, 246, 0.14);
        color: #60a5fa;
        border: 1px solid rgba(59, 130, 246, 0.35);
    }
    .lineage-box {
        padding: 12px 14px;
        border-radius: 8px;
        background-color: rgba(148, 163, 184, 0.08);
        border: 1px solid rgba(148, 163, 184, 0.25);
        font-size: 0.85rem;
        text-align: center;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource
def load_agent() -> MetricForgeAgent:
    base_dir = os.path.dirname(__file__)
    db_path = os.path.join(base_dir, "data", "metricforge.duckdb")
    if not os.path.exists(db_path):
        from setup_warehouse import build_warehouse
        build_warehouse()
    return MetricForgeAgent(
        yaml_path=os.path.join(base_dir, "semantic", "metrics.yaml"),
        db_path=db_path,
    )


try:
    agent = load_agent()
except Exception as e:
    st.error(f"Initialization Error: {e}")
    st.stop()

# Initialize session state
if "query_text" not in st.session_state:
    st.session_state.query_text = (
        "Compare Q4 Net ROAS vs Budget Pacing across US campaigns broken down by channel"
    )
if "last_result" not in st.session_state:
    st.session_state.last_result = None

# ==========================================
# LEFT SIDEBAR: Context & Metric Catalog
# ==========================================
with st.sidebar:
    st.markdown("## 🗂️ Context & Metric Catalog")
    st.caption("Amazon Ads Marketing Finance | DIGI")

    st.markdown("### Context Configuration")
    role_choice = st.selectbox(
        "Active User Role",
        options=["finance", "marketing"],
        format_func=lambda r: (
            "Finance Partner (GAAP / Accrual)"
            if r == "finance"
            else "Marketing Manager (Real-Time)"
        ),
    )

    region_choice = st.selectbox(
        "Region Filter",
        options=["ALL", "US", "EU", "IN", "JP"],
        index=1,
    )

    quarter_choice = st.selectbox(
        "Fiscal Period",
        options=["ALL", "Q1-2026", "Q2-2026", "Q3-2026", "Q4-2026"],
        index=4,
    )

    st.divider()
    st.markdown("### ✅ Verified Semantic Metrics")
    for metric_name, meta in agent.compiler.catalog["metrics"].items():
        st.markdown(f"- **`{metric_name}`** ({meta.get('unit', '')})")

    st.divider()
    st.markdown("### ⚡ Quick Presets")
    presets = [
        "Compare Q4 Net ROAS vs Budget Pacing by channel",
        "Analyze CPA_Blended and Attributed_Conversions by region",
        "Show Ad_Spend_Net and Net_ROAS across all channels",
    ]
    for idx, preset in enumerate(presets):
        if st.button(preset, key=f"preset_{idx}", use_container_width=True):
            st.session_state.query_text = preset
            st.session_state.trigger_run = True

    st.divider()
    st.markdown("### 🖥️ System Telemetry")
    cache_entries = len(agent.compiler._cache)
    st.caption(
        f"• Schema Version: `v{agent.compiler.version}`\n"
        f"• Engine: `DuckDB Embedded + Parquet`\n"
        f"• Cached Query Plans: `{cache_entries}`\n"
        f"• Free-Form LLM SQL: `Disabled (0% Drift)`"
    )

# ==========================================
# TOP HEADER BAR
# ==========================================
st.markdown("# 📊 MetricForge")
st.caption(
    "Governed Semantic Layer & Context-Aware Agent Engine — Amazon Ads Marketing Finance"
)

role_badge_text = (
    "Finance Partner (Accrual / GAAP)"
    if role_choice == "finance"
    else "Marketing Manager (Real-Time Attributed)"
)

latency_display = (
    f"{st.session_state.last_result['latency_ms']} ms"
    if st.session_state.last_result
    else "Ready"
)
cache_display = (
    "CACHE HIT ⚡"
    if (st.session_state.last_result and st.session_state.last_result["is_cached"])
    else "LIVE QUERY"
)

st.markdown(
    f"""
    <div style="margin-bottom: 1rem;">
        <span class="role-pill">👤 Active Role: {role_badge_text}</span>
        <span class="status-pill">⚡ DuckDB Latency: {latency_display}</span>
        <span class="status-pill">🗄️ Mode: {cache_display}</span>
        <span class="status-pill">📐 Semantic Catalog: v{agent.compiler.version}</span>
    </div>
    """,
    unsafe_allow_html=True,
)

# ==========================================
# MAIN TWO-COLUMN WORKSPACE
# ==========================================
col_main, col_evidence = st.columns([1.65, 1.0], gap="large")

with col_main:
    with st.form(key="query_form", clear_on_submit=False):
        q_col1, q_col2 = st.columns([4.2, 1.0])
        with q_col1:
            user_prompt = st.text_input(
                "Ask anything about Ads Finance metrics:",
                value=st.session_state.query_text,
                label_visibility="collapsed",
                placeholder="e.g., Compare Q4 Net ROAS vs Budget Pacing by channel...",
            )
        with q_col2:
            submitted = st.form_submit_button("▶ Run Query", use_container_width=True)

    should_run = submitted or st.session_state.pop("trigger_run", False) or (st.session_state.last_result is None)

    if should_run and user_prompt.strip():
        st.session_state.query_text = user_prompt.strip()
        with st.spinner("Resolving semantic context & executing deterministic SQL..."):
            try:
                res = agent.ask(
                    user_query=st.session_state.query_text,
                    role=role_choice,
                    context_filters={
                        "region": region_choice,
                        "fiscal_quarter": quarter_choice,
                    },
                )
                st.session_state.last_result = res
            except Exception as err:
                st.error(f"Query Execution Error: {err}")

    res = st.session_state.last_result
    if res:
        # Execution Verification Banner
        st.success(
            f"**Context Resolved:** `{role_badge_text}` | "
            f"**Compiled Metrics:** `{', '.join(res['metrics'])}` | "
            f"**DuckDB Execution:** `{res['latency_ms']} ms` "
            f"({'Cache Hit' if res['is_cached'] else 'Cold Parquet Scan'})"
        )

        # Executive Summary
        st.markdown("### 🧠 Executive Finance Summary")
        st.markdown(res["narrative"])

        df: pd.DataFrame = res["dataframe"]

        # Interactive Chart or KPI Cards
        if not df.empty:
            st.markdown("### 📈 Metric Visualization")
            if res["group_by"]:
                x_col = res["group_by"][0]
                plot_df = df.head(15).copy()
                # If multiple group_by columns exist, create combined label for clean x-axis
                if len(res["group_by"]) > 1:
                    plot_df["segment"] = plot_df[res["group_by"]].astype(str).agg(" | ".join, axis=1)
                    x_col = "segment"

                # Plot up to 2 primary metrics cleanly
                chart_metrics = res["metrics"][:2]
                melted = plot_df.melt(
                    id_vars=[x_col],
                    value_vars=chart_metrics,
                    var_name="Metric",
                    value_name="Value",
                )
                fig = px.bar(
                    melted,
                    x=x_col,
                    y="Value",
                    color="Metric",
                    barmode="group",
                    text_auto=True,
                    template="plotly_dark",
                    height=360,
                )
                fig.update_layout(margin=dict(l=10, r=10, t=25, b=10))
                st.plotly_chart(fig, use_container_width=True)
            else:
                kpi_cols = st.columns(len(res["metrics"]))
                for idx, m in enumerate(res["metrics"]):
                    val = df[m].iloc[0]
                    kpi_cols[idx].metric(label=m, value=f"{val:,}")

            # Verified Data Table + CSV Download
            st.markdown("### 📋 Verified Warehouse Output")
            st.dataframe(df, use_container_width=True, hide_index=True)

            csv_bytes = df.to_csv(index=False).encode("utf-8")
            st.download_button(
                label="⬇️ Download Verified CSV",
                data=csv_bytes,
                file_name="metricforge_verified_output.csv",
                mime="text/csv",
            )

# ==========================================
# RIGHT COLUMN: Evidence & Lineage Trace
# ==========================================
with col_evidence:
    st.markdown("### 🔗 Evidence & Lineage Trace")
    if st.session_state.last_result:
        res = st.session_state.last_result
        tab_sql, tab_yaml = st.tabs(["Compiled SQL", "Metric Definition (YAML)"])

        with tab_sql:
            st.caption(
                f"Deterministically compiled from `metrics.yaml` v{res['schema_version']} (0% LLM SQL drift)"
            )
            st.code(res["compiled_sql"], language="sql")

        with tab_yaml:
            st.caption(f"Governed specification for `{res['primary_metric']}`:")
            yaml_snippet = yaml.dump(
                {res["primary_metric"]: res["metric_yaml_info"]},
                sort_keys=False,
            )
            st.code(yaml_snippet, language="yaml")

        st.markdown("#### 🛤️ Data Lineage Path")
        st.markdown(
            """
            <div class="lineage-box">
                <strong>User Prompt</strong><br/>⬇️<br/>
                <strong>Context Resolver</strong> (Role + Region + Period)<br/>⬇️<br/>
                <strong>Semantic Metric Compiler</strong> (YAML Allowlist)<br/>⬇️<br/>
                <strong>DuckDB Engine</strong> (Partitioned Parquet Lakehouse)
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.caption(f"Intent Mapping Note: *{res['reasoning']}*")
