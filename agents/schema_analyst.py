"""
Schema Analyst Agent
Reads source/target schemas and field mapping, extracts structure,
and detects type mismatches or missing mappings.
"""
import json
import csv
from dataclasses import dataclass, field
from llm_client import chat


@dataclass
class SchemaAnalysis:
    source_tables: list[dict]
    target_objects: list[dict]
    mappings: list[dict]
    mismatches: list[dict]
    unmapped_fields: list[dict]
    summary: str


class SchemaAnalystAgent:
    name = "Schema Analyst Agent"

    def __init__(self, source_path: str, target_path: str, mapping_path: str):
        self.source_path = source_path
        self.target_path = target_path
        self.mapping_path = mapping_path

    def _load_source(self) -> dict:
        with open(self.source_path) as f:
            return json.load(f)

    def _load_target(self) -> dict:
        with open(self.target_path) as f:
            return json.load(f)

    def _load_mappings(self) -> list[dict]:
        with open(self.mapping_path, newline="") as f:
            return list(csv.DictReader(f))

    def _detect_type_mismatches(self, mappings: list[dict]) -> list[dict]:
        """Rule-based pre-check before sending to LLM."""
        risky_pairs = [
            ("DECIMAL", "Text"),
            ("INT", "Text"),
            ("TEXT", "Text("),    # TEXT to short Text — possible truncation
            ("VARCHAR(200)", "Text(40)"),
            ("VARCHAR(100)", "Text(40)"),
            ("BIT", "Checkbox"),  # Different representation
            ("CHAR(2)", "Text(80)"),  # Code vs full name
        ]
        issues = []
        for row in mappings:
            src_type = row.get("source_type", "")
            tgt_type = row.get("target_type", "")
            for s, t in risky_pairs:
                if s in src_type and t in tgt_type:
                    issues.append({
                        "source": f"{row['source_table']}.{row['source_field']}",
                        "target": f"{row['target_object']}.{row['target_field']}",
                        "source_type": src_type,
                        "target_type": tgt_type,
                        "risk": "Type conversion required",
                        "note": row.get("notes", ""),
                    })
                    break
        return issues

    def _detect_unmapped(self, source: dict, mappings: list[dict]) -> list[dict]:
        mapped = {
            (r["source_table"], r["source_field"])
            for r in mappings
            if r.get("target_field")
        }
        unmapped = []
        for table in source.get("tables", []):
            for f in table.get("fields", []):
                key = (table["name"], f["name"])
                if key not in mapped:
                    unmapped.append({"table": table["name"], "field": f["name"], "type": f["type"]})
        return unmapped

    def run(self) -> SchemaAnalysis:
        print(f"[{self.name}] Loading schemas and mapping...")
        source = self._load_source()
        target = self._load_target()
        mappings = self._load_mappings()

        mismatches = self._detect_type_mismatches(mappings)
        unmapped = self._detect_unmapped(source, mappings)

        # Ask LLM for a holistic analysis summary
        schema_context = {
            "source_tables": [t["name"] for t in source.get("tables", [])],
            "target_objects": [o["name"] for o in target.get("objects", [])],
            "total_mappings": len(mappings),
            "type_mismatches_detected": len(mismatches),
            "unmapped_fields": len(unmapped),
            "mismatch_examples": mismatches[:3],
        }

        messages = [
            {
                "role": "system",
                "content": (
                    "You are a Schema Analyst Agent for a CRM data migration project. "
                    "Your job is to review schema metadata and produce a concise technical summary "
                    "of migration readiness, risks, and key observations. Be precise and direct."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Analyze this schema migration context and produce a 3–5 sentence summary "
                    f"covering: table/object alignment, type conversion risks, and any critical gaps.\n\n"
                    f"Context:\n{json.dumps(schema_context, indent=2)}"
                ),
            },
        ]

        summary = chat(messages, temperature=0.1)
        print(f"[{self.name}] Analysis complete. {len(mismatches)} mismatches, {len(unmapped)} unmapped fields.")

        return SchemaAnalysis(
            source_tables=source.get("tables", []),
            target_objects=target.get("objects", []),
            mappings=mappings,
            mismatches=mismatches,
            unmapped_fields=unmapped,
            summary=summary,
        )
