"""LLM access behind one tiny interface, so the graph never imports a provider SDK.

`GeminiLLM` is the live backend. `RuleBasedLLM` is a deterministic stand-in used by the tests and by
`--offline`, so the whole pipeline runs without a key or network access.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Protocol


class LLM(Protocol):
    def complete_json(self, system: str, prompt: str, schema: dict[str, Any]) -> str:
        """Return a JSON string that should match `schema`."""
        ...


class GeminiLLM:
    def __init__(self, model: str | None = None) -> None:
        from google import genai  # imported lazily so offline runs need no key

        self.model = model or os.environ.get("TRIAGE_MODEL", "gemini-3.5-flash-lite")
        self.client = genai.Client()

    def complete_json(self, system: str, prompt: str, schema: dict[str, Any]) -> str:
        interaction = self.client.interactions.create(
            model=self.model,
            input=prompt,
            system_instruction=system,
            response_format={"type": "text", "mime_type": "application/json", "schema": schema},
            generation_config={"temperature": 0.1, "max_output_tokens": 1200},
        )
        if str(interaction.status) == "incomplete":
            raise ValueError("model output was truncated")
        return interaction.output_text or ""


_DATA = re.compile(r"<data>(.*?)</data>", re.DOTALL)


class RuleBasedLLM:
    """Deterministic fake: reads the JSON payload in the prompt and answers by simple rules."""

    def complete_json(self, system: str, prompt: str, schema: dict[str, Any]) -> str:
        payload = json.loads(_DATA.search(prompt).group(1))  # type: ignore[union-attr]
        if schema.get("title") == "Diagnosis":
            return json.dumps(self._diagnose(payload))
        return json.dumps(self._propose(payload))

    @staticmethod
    def _diagnose(c: dict[str, Any]) -> dict[str, str]:
        sig = c["signature"]
        if "timeout" in sig and "ready" in sig:
            return {"category": "infrastructure", "confidence": "medium",
                    "root_cause": "Pods did not become ready in time; failures are spread across unrelated nodes and builds.",
                    "next_action": "Check cluster capacity and pod scheduling events for the affected builds."}
        if c["flip_rate"] >= 0.3:
            return {"category": "test_flake", "confidence": "medium",
                    "root_cause": "The failure appears and disappears between builds without a code change pattern.",
                    "next_action": "Add a retry with diagnostics to the check and quarantine it until stable."}
        if c["builds_failed"] >= 3 and c["last_bad_build"] - c["first_bad_build"] + 1 == c["builds_failed"]:
            return {"category": "product_regression", "confidence": "high",
                    "root_cause": f"Started in build {c['first_bad_build']} and fails consistently since; limited to {', '.join(c['nodes'])}.",
                    "next_action": f"Bisect the changes between build {c['first_bad_build'] - 1} and {c['first_bad_build']}."}
        return {"category": "unclassified", "confidence": "low",
                "root_cause": "Not enough evidence to separate a regression from noise.",
                "next_action": "Collect device logs for the next occurrence."}

    @staticmethod
    def _propose(p: dict[str, Any]) -> dict[str, Any]:
        tests = []
        for g in p.get("gaps", [])[:3]:
            tests.append({"name": f"{g['protocol']}_{g['missing_check']}", "protocol": g["protocol"],
                          "scenario": "Emulated spine-leaf fabric after a clean install.",
                          "assertion": f"{g['protocol']}: {g['missing_check'].replace('_', ' ')} holds on every node.",
                          "reason": "Coverage gap: no test checks this today."})
        return {"tests": tests}
