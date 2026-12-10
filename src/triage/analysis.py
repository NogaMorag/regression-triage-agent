"""Deterministic analysis: clustering and coverage gaps. No LLM here, so it is cheap and testable."""

from __future__ import annotations

from collections import defaultdict
from itertools import pairwise

from triage.models import Cluster, CoverageGap, TestResult, signature

# What a customer-scale fabric validation suite is expected to check, per protocol.
EXPECTED_CHECKS: dict[str, list[str]] = {
    "bgp": ["session_established", "asn_match", "ecmp_paths"],
    "lldp": ["neighbor_matches_cabling"],
    "link": ["oper_up", "mtu_consistent"],
    "evpn": ["type2_route_advertised"],
}


def cluster_failures(results: list[TestResult]) -> list[Cluster]:
    builds = sorted({r.build for r in results})
    groups: dict[tuple[str, str], list[TestResult]] = defaultdict(list)
    for r in results:
        if r.status != "pass":
            groups[(r.protocol, signature(r.message))].append(r)

    clusters: list[Cluster] = []
    for (protocol, sig), rows in groups.items():
        failed_builds = {r.build for r in rows}
        series = [b in failed_builds for b in builds]
        flips = sum(1 for a, b in pairwise(series) if a != b)
        clusters.append(Cluster(
            signature=sig,
            protocol=protocol,
            count=len(rows),
            nodes=sorted({r.node for r in rows}),
            tests=sorted({r.test_id for r in rows}),
            first_bad_build=min(failed_builds),
            last_bad_build=max(failed_builds),
            builds_failed=len(failed_builds),
            builds_seen=len(builds),
            flip_rate=round(flips / max(len(builds) - 1, 1), 2),
            example=rows[0].message,
        ))
    return sorted(clusters, key=lambda c: c.count, reverse=True)


def find_gaps(results: list[TestResult]) -> list[CoverageGap]:
    seen = {r.test_id for r in results}
    return [
        CoverageGap(protocol=proto, missing_check=check)
        for proto, checks in EXPECTED_CHECKS.items()
        for check in checks
        if f"{proto}.{check}" not in seen
    ]
