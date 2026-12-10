"""Synthetic nightly results for a small spine-leaf fabric. No real or proprietary data.

Injected on purpose, so the agent has something to find:
  * product regression  - from build 107, leaf-3 reports an ASN mismatch on both spines
  * flaky test          - LLDP neighbour check on leaf-2 fails at random
  * infrastructure      - builds 104 and 111 lose several checks to a pod-readiness timeout
  * coverage gaps       - nothing tests ECMP, MTU, explicit ASN checks or EVPN
"""

from __future__ import annotations

import random
from pathlib import Path

from triage.models import TestResult

LEAVES = [f"leaf-{i}" for i in range(1, 5)]
SPINES = ["spine-1", "spine-2"]
BUILDS = list(range(100, 115))
INFRA_BUILDS = {104, 111}
REGRESSION_FROM = 107


def generate(seed: int = 7) -> list[TestResult]:
    rng = random.Random(seed)
    out: list[TestResult] = []
    for build in BUILDS:
        run_id = f"nightly-{build}"

        def add(test_id: str, protocol: str, node: str, status: str = "pass", message: str = "",
                *, run_id: str = run_id, build: int = build) -> None:
            out.append(TestResult(run_id=run_id, build=build, test_id=test_id, protocol=protocol,
                                  node=node, status=status, message=message))

        for leaf in LEAVES:
            for n, spine in enumerate(SPINES, start=1):
                peer = f"10.0.{LEAVES.index(leaf)}.{n}"
                if build in INFRA_BUILDS and rng.random() < 0.5:
                    add("bgp.session_established", "bgp", leaf, "error",
                        f"timeout after 300s waiting for pod {leaf} to become ready")
                elif leaf == "leaf-3" and build >= REGRESSION_FROM:
                    add("bgp.session_established", "bgp", leaf, "fail",
                        f"BGP session to {peer} ({spine}) not established: expected ASN 6510{n}, got 6501{n}")
                else:
                    add("bgp.session_established", "bgp", leaf)
            if leaf == "leaf-2" and rng.random() < 0.35:
                add("lldp.neighbor_matches_cabling", "lldp", leaf, "fail",
                    f"LLDP neighbor missing on eth{rng.randint(1, 4)}: expected spine-{rng.randint(1, 2)}")
            elif build in INFRA_BUILDS and rng.random() < 0.5:
                add("lldp.neighbor_matches_cabling", "lldp", leaf, "error",
                    f"timeout after 300s waiting for pod {leaf} to become ready")
            else:
                add("lldp.neighbor_matches_cabling", "lldp", leaf)
            add("link.oper_up", "link", leaf)
    return out


def write_jsonl(path: Path, results: list[TestResult]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(r.model_dump_json() for r in results) + "\n", encoding="utf-8")


def read_jsonl(path: Path) -> list[TestResult]:
    return [TestResult.model_validate_json(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
