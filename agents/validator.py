"""
Validation Agent
Checks the generated SQL against schema analysis:
- Type compatibility
- Missing required fields
- Transformation correctness
Returns a structured validation report and a pass/fail flag.
"""
import json
import re
from dataclasses import dataclass, field
from agents.schema_analyst import SchemaAnalysis
from agents.sql_generator import SQLResult
from llm_client import chat


@dataclass
class ValidationIssue:
    severity: str        # ERROR | WARNING | INFO
    field: str
    message: str
    suggestion: str = ""


@dataclass
class ValidationReport:
    passed: bool
    issues: list[ValidationIssue]
    llm_feedback: str
    summary: str


class ValidationAgent:
    name = "Validation Agent"

    # Required fields that must appear in generated SQL
    REQUIRED_FIELDS = {
        "Contact": ["LastName", "Legacy_Constituent_ID__c"],
        "Opportunity": ["Amount", "CloseDate", "StageName", "Legacy_Gift_ID__c"],
        "npsp__Address__c": ["npsp__MailingStreet__c", "npsp__Default_Address__c"],
    }

    def _rule_based_checks(
        self, analysis: SchemaAnalysis, sql_result: SQLResult
    ) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        sql_upper = sql_result.sql.upper()

        # Check required fields are referenced
        for obj, fields in self.REQUIRED_FIELDS.items():
            for f in fields:
                if f.upper() not in sql_upper:
                    issues.append(ValidationIssue(
                        severity="ERROR",
                        field=f"{obj}.{f}",
                        message=f"Required field '{f}' not found in generated SQL for {obj}.",
                        suggestion=f"Add {f} to the INSERT statement for {obj}.",
                    ))

        # Check known type conversions are present
        for mismatch in analysis.mismatches:
            src = mismatch["source"].split(".")[-1].upper()
            if src == "IS_PRIMARY" and "CASE WHEN" not in sql_upper:
                issues.append(ValidationIssue(
                    severity="ERROR",
                    field=mismatch["source"],
                    message="BIT field IS_PRIMARY must use CASE WHEN conversion to Boolean.",
                    suggestion="Use: CASE WHEN IS_PRIMARY = 1 THEN TRUE ELSE FALSE END",
                ))
            if src == "GIFT_AMOUNT" and "DECIMAL" in mismatch["source_type"].upper():
                # Decimal → Currency is safe; just an informational note
                issues.append(ValidationIssue(
                    severity="INFO",
                    field=mismatch["source"],
                    message="DECIMAL mapped to Currency — compatible, verify precision (10,2 → 16,2 is safe).",
                ))

        # Check CITY truncation risk
        for row in analysis.mappings:
            if row.get("source_field") == "CITY" and "Text(40)" in row.get("target_type", ""):
                issues.append(ValidationIssue(
                    severity="WARNING",
                    field="ADDRESS.CITY → npsp__Address__c.npsp__MailingCity__c",
                    message="Source VARCHAR(100) may truncate to target Text(40) for long city names.",
                    suggestion="Add: LEFT(CITY, 40) in the SELECT clause.",
                ))

        return issues

    def run(self, analysis: SchemaAnalysis, sql_result: SQLResult) -> ValidationReport:
        print(f"[{self.name}] Running validation checks...")

        rule_issues = self._rule_based_checks(analysis, sql_result)

        issues_text = "\n".join(
            f"- [{i.severity}] {i.field}: {i.message}"
            for i in rule_issues
        ) or "No rule-based issues found."

        messages = [
            {
                "role": "system",
                "content": (
                    "You are a SQL Migration Validation Agent. Review the generated SQL and "
                    "field mappings for correctness. Identify any additional issues beyond "
                    "what rule-based checks already found. Focus on: data type compatibility, "
                    "NULL handling, missing transformations, and logical correctness."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Generated SQL:\n```sql\n{sql_result.sql}\n```\n\n"
                    f"Known Type Mismatches:\n"
                    + json.dumps(analysis.mismatches, indent=2)
                    + f"\n\nRule-based issues already found:\n{issues_text}\n\n"
                    "List any ADDITIONAL issues you find. For each issue state:\n"
                    "- Severity: ERROR / WARNING / INFO\n"
                    "- Field affected\n"
                    "- What the problem is\n"
                    "- How to fix it\n\n"
                    "If no additional issues exist, respond with: 'No additional issues found.'"
                ),
            },
        ]

        llm_feedback = chat(messages, temperature=0.1, max_tokens=1500)

        # Combine into summary
        error_count = sum(1 for i in rule_issues if i.severity == "ERROR")
        warning_count = sum(1 for i in rule_issues if i.severity == "WARNING")
        passed = error_count == 0

        summary = (
            f"Validation {'PASSED' if passed else 'FAILED'}: "
            f"{error_count} error(s), {warning_count} warning(s), "
            f"{len(rule_issues) - error_count - warning_count} info note(s)."
        )

        print(f"[{self.name}] {summary}")
        return ValidationReport(
            passed=passed,
            issues=rule_issues,
            llm_feedback=llm_feedback,
            summary=summary,
        )

    def format_feedback_for_reprompt(self, report: ValidationReport) -> str:
        """Formats validation issues for the SQL Generator's retry prompt."""
        lines = [report.summary, ""]
        for issue in report.issues:
            if issue.severity in ("ERROR", "WARNING"):
                lines.append(f"[{issue.severity}] {issue.field}: {issue.message}")
                if issue.suggestion:
                    lines.append(f"  Fix: {issue.suggestion}")
        lines.append("")
        lines.append("LLM Review:")
        lines.append(report.llm_feedback)
        return "\n".join(lines)
