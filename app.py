"""
Streamlit UI — Multi-Agent SQL Migration Orchestrator
Visualizes all agent outputs in a single dashboard.
Run: streamlit run app.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import streamlit as st
import json

from agents.schema_analyst import SchemaAnalystAgent
from agents.sql_generator import SQLGeneratorAgent
from agents.validator import ValidationAgent
from agents.explainer import ExplainerAgent
from agents.memory_agent import MemoryAgent
from main import build_validation_md, DATA_DIR, MAX_RETRIES

st.set_page_config(
    page_title="AI SQL Migration Orchestrator",
    page_icon="🔄",
    layout="wide",
)

st.title("🔄 AI Data Migration Orchestrator")
st.caption("Multi-Agent System: Raiser's Edge → Salesforce Nonprofit Cloud")

# --- Sidebar controls ---
with st.sidebar:
    st.header("⚙️ Configuration")
    max_retries = st.slider("Max validation retries", 1, 5, MAX_RETRIES)
    run_btn = st.button("▶ Run Pipeline", type="primary", use_container_width=True)
    st.divider()
    st.caption("**Agent Pipeline**")
    st.markdown("""
    1. 📊 Schema Analyst
    2. ✍️ SQL Generator
    3. ✅ Validation Agent (+ auto-retry)
    4. 📝 Explainer Agent
    5. 🧠 Memory Agent
    """)

# --- Tabs ---
tab_schema, tab_sql, tab_validation, tab_explanation, tab_memory = st.tabs([
    "📊 Schema Analysis",
    "✍️ Generated SQL",
    "✅ Validation Report",
    "📝 Explanation",
    "🧠 Memory",
])

# --- State ---
if "pipeline_run" not in st.session_state:
    st.session_state.pipeline_run = False
    st.session_state.analysis = None
    st.session_state.sql_result = None
    st.session_state.validation_report = None
    st.session_state.explanation = None
    st.session_state.memory = MemoryAgent()
    st.session_state.iterations = 0


def run_pipeline():
    memory = st.session_state.memory
    schema_agent = SchemaAnalystAgent(
        str(DATA_DIR / "source_schema.json"),
        str(DATA_DIR / "target_schema.json"),
        str(DATA_DIR / "field_mapping.csv"),
    )
    sql_agent = SQLGeneratorAgent()
    validator = ValidationAgent()
    explainer = ExplainerAgent()

    with st.status("Running pipeline...", expanded=True) as status:
        st.write("📊 Schema Analyst Agent running...")
        analysis = schema_agent.run()
        st.session_state.analysis = analysis

        st.write("✍️ SQL Generator Agent running...")
        sql_result = sql_agent.run(analysis)

        validation_report = None
        for attempt in range(1, max_retries + 1):
            st.write(f"✅ Validation attempt {attempt}/{max_retries}...")
            validation_report = validator.run(analysis, sql_result)
            memory.ingest_validation_report(validation_report)
            if validation_report.passed:
                break
            if attempt < max_retries:
                st.write(f"  ⚠️ Failed — reprompting SQL Generator...")
                feedback = validator.format_feedback_for_reprompt(validation_report)
                feedback += f"\n\n{memory.get_context_for_llm()}"
                sql_result = sql_agent.run(analysis, validation_feedback=feedback, iteration=attempt + 1)

        st.session_state.sql_result = sql_result
        st.session_state.validation_report = validation_report
        st.session_state.iterations = sql_result.iteration

        st.write("📝 Explainer Agent running...")
        explanation = explainer.run(sql_result, validation_report)
        st.session_state.explanation = explanation

        status.update(label="✅ Pipeline complete!", state="complete")
        st.session_state.pipeline_run = True


if run_btn:
    run_pipeline()

# --- Schema Tab ---
with tab_schema:
    if st.session_state.analysis:
        a = st.session_state.analysis
        st.subheader("Analysis Summary")
        st.info(a.summary)

        col1, col2, col3 = st.columns(3)
        col1.metric("Source Tables", len(a.source_tables))
        col2.metric("Type Mismatches", len(a.mismatches))
        col3.metric("Unmapped Fields", len(a.unmapped_fields))

        if a.mismatches:
            st.subheader("⚠️ Type Mismatches")
            st.table(a.mismatches)

        if a.unmapped_fields:
            st.subheader("❓ Unmapped Fields")
            st.table(a.unmapped_fields)

        st.subheader("Field Mappings")
        st.dataframe(a.mappings, use_container_width=True)
    else:
        st.info("Run the pipeline to see schema analysis.")

# --- SQL Tab ---
with tab_sql:
    if st.session_state.sql_result:
        r = st.session_state.sql_result
        st.metric("SQL Generation Iterations", r.iteration)
        st.code(r.sql, language="sql")

        output_path = Path(__file__).parent / "outputs" / "sample_output.sql"
        output_path.parent.mkdir(exist_ok=True)
        output_path.write_text(r.sql)
        with open(output_path, "rb") as f:
            st.download_button("⬇️ Download SQL", f, "sample_output.sql", "text/plain")
    else:
        st.info("Run the pipeline to generate SQL.")

# --- Validation Tab ---
with tab_validation:
    if st.session_state.validation_report:
        vr = st.session_state.validation_report
        status_icon = "✅" if vr.passed else "❌"
        st.subheader(f"{status_icon} {vr.summary}")

        if vr.issues:
            for issue in vr.issues:
                colour = {"ERROR": "red", "WARNING": "orange", "INFO": "blue"}.get(issue.severity, "grey")
                with st.expander(f"[{issue.severity}] `{issue.field}`"):
                    st.write(f"**Issue:** {issue.message}")
                    if issue.suggestion:
                        st.write(f"**Fix:** {issue.suggestion}")

        st.subheader("LLM Review")
        st.markdown(vr.llm_feedback)

        # Save + download
        md = build_validation_md(vr, st.session_state.iterations)
        vpath = Path(__file__).parent / "outputs" / "validation_report.md"
        vpath.parent.mkdir(exist_ok=True)
        vpath.write_text(md)
        st.download_button("⬇️ Download Report", md, "validation_report.md", "text/markdown")
    else:
        st.info("Run the pipeline to see the validation report.")

# --- Explanation Tab ---
with tab_explanation:
    if st.session_state.explanation:
        st.markdown(st.session_state.explanation.markdown)

        epath = Path(__file__).parent / "outputs" / "sql_explanation.md"
        epath.parent.mkdir(exist_ok=True)
        epath.write_text(st.session_state.explanation.markdown)
        st.download_button(
            "⬇️ Download Explanation",
            st.session_state.explanation.markdown,
            "sql_explanation.md",
            "text/markdown",
        )
    else:
        st.info("Run the pipeline to see the SQL explanation.")

# --- Memory Tab ---
with tab_memory:
    mem = st.session_state.memory
    st.metric("Total Memory Entries", len(mem.entries))
    if mem.entries:
        st.subheader("Stored Issues")
        import pandas as pd
        from dataclasses import asdict
        df = pd.DataFrame([asdict(e) for e in mem.entries])
        st.dataframe(df, use_container_width=True)
    else:
        st.info("No memory entries yet. Run the pipeline to populate memory.")
