from __future__ import annotations

from triage.models import TriageReport

ORDER = {"product_regression": 0, "infrastructure": 1, "test_flake": 2, "environment": 3, "unclassified": 4}


def to_markdown(r: TriageReport) -> str:
    lines = [
        "# Nightly regression triage",
        "",
        (f"Builds {r.builds[0]}-{r.builds[-1]} · {r.total_results} results · {r.total_failures} not passing · "
         f"{len(r.clusters)} failure clusters"),
        "",
        "## Failure clusters",
    ]
    for d in sorted(r.clusters, key=lambda d: (ORDER[d.diagnosis.category], -d.cluster.count)):
        c, x = d.cluster, d.diagnosis
        lines += [
            "",
            f"### {x.category.replace('_', ' ')} ({x.confidence} confidence) - {c.protocol}, {c.count} failures",
            f"- Example: `{c.example}`",
            (f"- Nodes: {', '.join(c.nodes)} · builds {c.first_bad_build}-{c.last_bad_build} "
             f"({c.builds_failed}/{c.builds_seen}) · flip rate {c.flip_rate}"),
            f"- Likely cause: {x.root_cause}",
            f"- Next step: {x.next_action}",
        ]
    lines += ["", "## Coverage gaps"]
    lines += [f"- {g.protocol}: no `{g.missing_check}` check" for g in r.gaps] or ["- none"]
    lines += ["", "## Proposed new tests"]
    for t in r.proposed_tests:
        lines += [f"- **{t.name}** ({t.protocol}): {t.assertion} _Scenario:_ {t.scenario} _Why:_ {t.reason}"]
    if not r.proposed_tests:
        lines.append("- none")
    return "\n".join(lines) + "\n"
