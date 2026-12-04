"""
Multi-Agent SQL Migration Orchestrator
Raiser's Edge → Salesforce Nonprofit Cloud

Flow:
  Schema Analyst → SQL Generator → Validation Agent (→ retry loop) → Explainer Agent
  Memory Agent runs alongside to persist issues across runs.
"""
import os
import sys
from pathlib import Path

# Ensure project root is on path
sys.path.insert(0, str(Path(__file__).parent))

from agents.schema_analyst import SchemaAnalystAgent
from agents.sql_generator import SQLGeneratorAgent
from agents.validator import ValidationAgent
from agents.explainer import ExplainerAgent
from agents.memory_agent import MemoryAgent

DATA_DIR = Path(__file__).parent / "data"
OUTPUT_DIR = Path(__file__).parent / "outputs"

SOURCE_SCHEMA = DATA_DIR / "source_schema.json"
TARGET_SCHEMA = DATA_DIR / "target_schema.json"
FIELD_MAPPING = DATA_DIR / "field_mapping.csv"

MAX_RETRIES = 3


def save_outputs(sql: str, validation_md: str, explanation_md: str):
    OUTPUT_DIR.mkdir(exist_ok=True)
    (OUTPUT_DIR / "sample_output.sql").write_text(sql)
    (OUTPUT_DIR / "validation_report.md").write_text(validation_md)
    (OUTPUT_DIR / "sql_explanation.md").write_text(explanation_md)
    print(f"\n[Orchestrator] Outputs saved to: {OUTPUT_DIR}")


def build_validation_md(report, iteration: int) -> str:
    lines = [
        "# Validation Report",
        "",
        f"**Result:** {'✅ PASSED' if report.passed else '❌ FAILED'}",
        f"**Final iteration:** {iteration}",
        f"**Summary:** {report.summary}",
        "",
        "## Rule-Based Issues",
        "",
    ]
    if report.issues:
        for issue in report.issues:
            lines.append(f"### [{issue.severity}] `{issue.field}`")
            lines.append(f"- **Issue:** {issue.message}")
            if issue.suggestion:
                lines.append(f"- **Suggestion:** {issue.suggestion}")
            lines.append("")
    else:
        lines.append("No rule-based issues detected.")
        lines.append("")

    lines += [
        "## LLM Review",
        "",
        report.llm_feedback,
    ]
    return "\n".join(lines)


def run():
    print("=" * 60)
    print("  Multi-Agent SQL Migration Orchestrator")
    print("  Raiser's Edge → Salesforce Nonprofit Cloud")
    print("=" * 60)

    # --- Initialize agents ---
    memory = MemoryAgent()
    schema_agent = SchemaAnalystAgent(
        str(SOURCE_SCHEMA), str(TARGET_SCHEMA), str(FIELD_MAPPING)
    )
    sql_agent = SQLGeneratorAgent()
    validator = ValidationAgent()
    explainer = ExplainerAgent()

    # --- Step 1: Schema Analysis ---
    print("\n[Step 1] Running Schema Analyst Agent...")
    analysis = schema_agent.run()
    print(f"  → {analysis.summary[:120]}...")

    # --- Step 2 & 3: SQL Generation + Validation loop ---
    print("\n[Step 2] Running SQL Generator Agent...")
    sql_result = sql_agent.run(analysis)

    validation_report = None
    for attempt in range(1, MAX_RETRIES + 1):
        print(f"\n[Step 3] Validation attempt {attempt}/{MAX_RETRIES}...")
        validation_report = validator.run(analysis, sql_result)
        memory.ingest_validation_report(validation_report)

        if validation_report.passed:
            print("  → Validation PASSED.")
            break

        if attempt < MAX_RETRIES:
            print(f"  → Validation FAILED. Auto-reprompting SQL Generator (attempt {attempt + 1})...")
            feedback = validator.format_feedback_for_reprompt(validation_report)
            # Inject memory context into feedback
            memory_ctx = memory.get_context_for_llm()
            feedback = f"{feedback}\n\n{memory_ctx}"
            sql_result = sql_agent.run(analysis, validation_feedback=feedback, iteration=attempt + 1)
        else:
            print(f"  → Max retries reached. Proceeding with best available SQL.")

    # --- Step 4: Explanation ---
    print("\n[Step 4] Running Explainer Agent...")
    explanation = explainer.run(sql_result, validation_report)

    # --- Save outputs ---
    validation_md = build_validation_md(validation_report, sql_result.iteration)
    save_outputs(sql_result.sql, validation_md, explanation.markdown)

    # --- Print summary ---
    print("\n" + "=" * 60)
    print("  PIPELINE COMPLETE")
    print("=" * 60)
    print(f"  SQL lines generated  : {len(sql_result.sql.splitlines())}")
    print(f"  Validation           : {'PASSED' if validation_report.passed else 'FAILED (see report)'}")
    print(f"  Issues found         : {len(validation_report.issues)}")
    print(f"  Memory entries       : {len(memory.entries)}")
    print(f"\n  Outputs:")
    print(f"    outputs/sample_output.sql")
    print(f"    outputs/validation_report.md")
    print(f"    outputs/sql_explanation.md")
    print("=" * 60)


if __name__ == "__main__":
    run()
