"""
Memory Agent (Bonus)
Persists known field mapping issues, past validation failures, and resolutions
across runs in a local JSON store.
"""
import json
import os
from datetime import datetime
from dataclasses import dataclass, asdict


MEMORY_FILE = os.path.join(os.path.dirname(__file__), "..", "outputs", "memory_store.json")


@dataclass
class MemoryEntry:
    timestamp: str
    type: str           # "mismatch" | "validation_failure" | "resolution"
    field: str
    description: str
    resolution: str = ""


class MemoryAgent:
    name = "Memory Agent"

    def __init__(self):
        self.entries: list[MemoryEntry] = []
        self._load()

    def _load(self):
        if os.path.exists(MEMORY_FILE):
            try:
                with open(MEMORY_FILE) as f:
                    raw = json.load(f)
                self.entries = [MemoryEntry(**e) for e in raw]
                print(f"[{self.name}] Loaded {len(self.entries)} memory entries.")
            except Exception:
                self.entries = []
        else:
            print(f"[{self.name}] No existing memory store. Starting fresh.")

    def _save(self):
        os.makedirs(os.path.dirname(MEMORY_FILE), exist_ok=True)
        with open(MEMORY_FILE, "w") as f:
            json.dump([asdict(e) for e in self.entries], f, indent=2)

    def remember(self, type: str, field: str, description: str, resolution: str = ""):
        entry = MemoryEntry(
            timestamp=datetime.utcnow().isoformat(),
            type=type,
            field=field,
            description=description,
            resolution=resolution,
        )
        # Deduplicate by field + description
        exists = any(e.field == field and e.description == description for e in self.entries)
        if not exists:
            self.entries.append(entry)
            self._save()
            print(f"[{self.name}] Remembered: [{type}] {field}")

    def recall(self, field: str) -> list[MemoryEntry]:
        return [e for e in self.entries if field.lower() in e.field.lower()]

    def recall_all_failures(self) -> list[MemoryEntry]:
        return [e for e in self.entries if e.type == "validation_failure"]

    def ingest_validation_report(self, report) -> None:
        """Auto-store all ERROR/WARNING issues from a ValidationReport."""
        for issue in report.issues:
            if issue.severity in ("ERROR", "WARNING"):
                self.remember(
                    type="validation_failure",
                    field=issue.field,
                    description=issue.message,
                    resolution=issue.suggestion,
                )

    def get_context_for_llm(self) -> str:
        """Returns a compact summary of past failures for prompt injection."""
        failures = self.recall_all_failures()
        if not failures:
            return "No prior validation failures on record."
        lines = ["Known issues from previous runs:"]
        for e in failures[-10:]:  # last 10
            lines.append(f"- {e.field}: {e.description}" + (f" → Fix: {e.resolution}" if e.resolution else ""))
        return "\n".join(lines)
