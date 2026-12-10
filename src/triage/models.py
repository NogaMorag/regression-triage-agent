"""Data models. Everything the LLM returns is validated against these before the agent trusts it."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field

Status = Literal["pass", "fail", "error"]
Category = Literal["product_regression", "test_flake", "infrastructure", "environment", "unclassified"]
Confidence = Literal["high", "medium", "low"]


class TestResult(BaseModel):
    """One assertion result from one nightly run of the emulated-fabric suite."""

    __test__ = False  # not a pytest class

    run_id: str
    build: int
    test_id: str
    protocol: str
    node: str
    status: Status
    message: str = ""


_IP = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}(?:/\d+)?\b")
_IFACE = re.compile(r"\b(?:eth|et|ge\d*-|swp|Ethernet)[\w/.-]*\d\b")
_NODE = re.compile(r"\b(?:leaf|spine|ssp)-?\d+\b")
_NUM = re.compile(r"\b\d+\b")


def signature(message: str) -> str:
    """Normalise a failure message so the same failure on different nodes/IPs/ASNs groups together."""
    s = _IP.sub("<ip>", message)
    s = _NODE.sub("<node>", s)
    s = _IFACE.sub("<if>", s)
    s = _NUM.sub("<n>", s)
    return re.sub(r"\s+", " ", s).strip().lower()


class Cluster(BaseModel):
    signature: str
    protocol: str
    count: int
    nodes: list[str]
    tests: list[str]
    first_bad_build: int
    last_bad_build: int
    builds_failed: int
    builds_seen: int
    flip_rate: float = Field(description="Share of consecutive builds where the failure toggles. High = flaky.")
    example: str


class Diagnosis(BaseModel):
    category: Category
    root_cause: str = Field(description="One or two sentences, grounded only in the cluster evidence given.")
    confidence: Confidence
    next_action: str = Field(description="One concrete next step for an engineer.")


class ProposedTest(BaseModel):
    name: str = Field(description="snake_case test name")
    protocol: str
    scenario: str = Field(description="What topology/state the test sets up.")
    assertion: str = Field(description="What the test checks, concretely.")
    reason: str = Field(description="Which cluster or coverage gap this addresses.")


class ProposedTests(BaseModel):
    tests: list[ProposedTest] = Field(max_length=5)


class DiagnosedCluster(BaseModel):
    cluster: Cluster
    diagnosis: Diagnosis


class CoverageGap(BaseModel):
    protocol: str
    missing_check: str


class TriageReport(BaseModel):
    builds: list[int]
    total_results: int
    total_failures: int
    clusters: list[DiagnosedCluster]
    gaps: list[CoverageGap]
    proposed_tests: list[ProposedTest]
