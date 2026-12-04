"""
Explainer Agent
Produces a plain-English, audit-ready explanation of the generated SQL.
Covers each INSERT block, transformation rationale, and known risks.
"""
from dataclasses import dataclass
from agents.sql_generator import SQLResult
from agents.validator import ValidationReport
from llm_client import chat


@dataclass
class ExplanationResult:
    markdown: str


class ExplainerAgent:
    name = "Explainer Agent"

    def run(self, sql_result: SQLResult, validation_report: ValidationReport) -> ExplanationResult:
        print(f"[{self.name}] Generating SQL explanation...")

        issues_summary = "\n".join(
            f"- [{i.severity}] {i.field}: {i.message}"
            for i in validation_report.issues
        ) or "No issues detected."

        messages = [
            {
                "role": "system",
                "content": (
                    "You are a SQL Explainer Agent for a data migration audit. "
                    "Your audience is a non-technical project manager or compliance officer. "
                    "Write in clear, simple English. Avoid jargon where possible. "
                    "Structure your output in Markdown with sections and bullet points."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Explain the following SQL migration script in plain English. "
                    f"Your explanation must include:\n"
                    f"1. **Overview** – what this migration does at a high level\n"
                    f"2. **Contact Migration** – what data moves, any transformations applied\n"
                    f"3. **Opportunity (Gift) Migration** – same\n"
                    f"4. **Address Migration** – same\n"
                    f"5. **Data Transformations** – explain each non-trivial change (e.g., BIT to Boolean, type casts)\n"
                    f"6. **Known Risks & Warnings** – based on the validation report below\n"
                    f"7. **Audit Notes** – cross-reference fields (Legacy_ID__c fields) and traceability\n\n"
                    f"SQL:\n```sql\n{sql_result.sql}\n```\n\n"
                    f"Validation Issues:\n{issues_summary}"
                ),
            },
        ]

        markdown = chat(messages, temperature=0.3, max_tokens=2500)
        print(f"[{self.name}] Explanation generated.")
        return ExplanationResult(markdown=markdown)
