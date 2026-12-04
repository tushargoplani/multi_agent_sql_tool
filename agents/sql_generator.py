"""
SQL Generator Agent
Uses LLM with few-shot prompting to generate SQL SELECT + INSERT statements
based on the schema analysis and field mappings.
"""
import json
from dataclasses import dataclass
from agents.schema_analyst import SchemaAnalysis
from llm_client import chat

FEW_SHOT_EXAMPLES = """
Example 1 — simple field rename + type cast:
Source: SELECT user_id, full_name FROM legacy_users
Mapping: user_id → Legacy_ID__c (cast to varchar), full_name → Name
Output:
INSERT INTO Contact (Legacy_ID__c, Name)
SELECT CAST(user_id AS VARCHAR(20)), TRIM(full_name)
FROM legacy_users;

Example 2 — BIT to Checkbox:
Source: is_active BIT in MEMBERS
Target: IsActive Checkbox in Contact
Output:
INSERT INTO Contact (IsActive)
SELECT CASE WHEN is_active = 1 THEN TRUE ELSE FALSE END
FROM MEMBERS;
"""


@dataclass
class SQLResult:
    sql: str
    tables_covered: list[str]
    iteration: int = 1


class SQLGeneratorAgent:
    name = "SQL Generator Agent"
    max_retries = 3

    def _build_prompt(
        self,
        analysis: SchemaAnalysis,
        validation_feedback: str | None = None,
        iteration: int = 1,
    ) -> list[dict]:
        mappings_text = "\n".join(
            f"  {r['source_table']}.{r['source_field']} ({r['source_type']}) "
            f"→ {r['target_object']}.{r['target_field']} ({r['target_type']}) | "
            f"transform: {r['transformation']} | notes: {r['notes']}"
            for r in analysis.mappings
            if r.get("target_field")
        )

        feedback_section = ""
        if validation_feedback:
            feedback_section = (
                f"\n\n--- VALIDATION FEEDBACK (fix these issues in this iteration) ---\n"
                f"{validation_feedback}\n"
                f"---"
            )

        return [
            {
                "role": "system",
                "content": (
                    "You are an expert SQL migration engineer. Your task is to write clean, "
                    "correct SQL SELECT and INSERT statements to migrate CRM data from "
                    "Raiser's Edge to Salesforce Nonprofit Cloud staging tables. "
                    "Apply all transformations specified in the field mapping. "
                    "Output ONLY valid SQL — no markdown fences, no explanations."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"{FEW_SHOT_EXAMPLES}\n\n"
                    f"Now generate SQL for the following migration.\n"
                    f"Iteration: {iteration}\n\n"
                    f"Field Mappings:\n{mappings_text}"
                    f"{feedback_section}\n\n"
                    "Requirements:\n"
                    "1. Write one INSERT ... SELECT block per target object (Contact, Opportunity, npsp__Address__c).\n"
                    "2. Apply all transformations from the mapping (casts, TRIM, CASE, COALESCE).\n"
                    "3. Add inline comments on non-obvious transformations.\n"
                    "4. Use ANSI SQL compatible syntax.\n"
                    "5. Include a header comment block: -- Migration: Raiser's Edge → Salesforce NPSC\n"
                ),
            },
        ]

    def run(
        self,
        analysis: SchemaAnalysis,
        validation_feedback: str | None = None,
        iteration: int = 1,
    ) -> SQLResult:
        print(f"[{self.name}] Generating SQL (iteration {iteration})...")
        messages = self._build_prompt(analysis, validation_feedback, iteration)
        sql = chat(messages, temperature=0.1, max_tokens=3000)
        tables = ["Contact", "Opportunity", "npsp__Address__c"]
        print(f"[{self.name}] SQL generated ({len(sql.split(chr(10)))} lines).")
        return SQLResult(sql=sql, tables_covered=tables, iteration=iteration)
