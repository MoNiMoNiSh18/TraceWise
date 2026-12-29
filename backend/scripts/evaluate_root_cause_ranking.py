
import csv
import json
import sys

from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import NAMESPACE_URL, uuid5

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.services.root_cause_ranking import (
    calculate_candidate_factors,
    calculate_candidate_score,
)


SCENARIO_COUNT = 20

ROOT_SEVERITIES = ["CRITICAL", "HIGH", "MEDIUM", "LOW"]

SCENARIO_TYPES = [
    "upstream_dependency",
    "downstream_dependent",
    "direct_root_evidence",
    "multiple_impacted_services",
    "competing_dependencies",
]


def stable_id(value):
    """Generate a repeatable UUID for evaluation data."""
    return uuid5(NAMESPACE_URL, f"tracewise-evaluation:{value}")


def make_anomaly(scenario_number, role, service_id, detected_at, severity, index):
    return SimpleNamespace(
        id=stable_id(f"{scenario_number}:{role}:anomaly:{index}"),
        service_id=service_id,
        detected_at=detected_at,
        severity=severity,
    )


def build_scenario(number):
    """Build a deterministic scenario using production candidate rules."""

    base_time = datetime(2026, 1, 1, tzinfo=timezone.utc)
    base_time += timedelta(days=number)

    scenario_type = SCENARIO_TYPES[(number - 1) % len(SCENARIO_TYPES)]
    root_severity = ROOT_SEVERITIES[(number - 1) % len(ROOT_SEVERITIES)]

    services = {
        role: stable_id(f"{number}:{role}")
        for role in [
            "root-service",
            "impacted-service",
            "impacted-service-b",
            "neighbor-service",
        ]
    }

    root_id = services["root-service"]
    impacted_id = services["impacted-service"]
    impacted_b_id = services["impacted-service-b"]
    neighbor_id = services["neighbor-service"]

    anomalies_by_service = {}
    service_names = {service_id: name for name, service_id in services.items()}

    def add_anomalies(role, service_id, entries):
        anomalies_by_service[service_id] = [
            make_anomaly(
                number,
                role,
                service_id,
                base_time + timedelta(seconds=offset),
                severity,
                index,
            )
            for index, (offset, severity) in enumerate(entries)
        ]

    dependency_edges = []
    direct_anomaly_ids = set()

    def add_direct_anomalies(role, service_id, entries):
        add_anomalies(role, service_id, entries)
        direct_anomaly_ids.update(
            anomaly.id for anomaly in anomalies_by_service[service_id]
        )

    if scenario_type == "upstream_dependency":
        # The impacted application calls its upstream root dependency.
        add_direct_anomalies(
            "impacted",
            impacted_id,
            [(10, "CRITICAL"), (15, "CRITICAL"), (20, "HIGH")],
        )
        add_anomalies("root", root_id, [(0, root_severity)])
        add_anomalies(
            "neighbor",
            neighbor_id,
            [(2, "HIGH"), (4, "MEDIUM")],
        )

        dependency_edges = [
            SimpleNamespace(
                source_service_id=impacted_id,
                target_service_id=root_id,
            ),
            SimpleNamespace(
                source_service_id=impacted_id,
                target_service_id=neighbor_id,
            ),
        ]

    elif scenario_type == "downstream_dependent":
        # The root service is called by the impacted application.
        add_direct_anomalies(
            "impacted",
            impacted_id,
            [(10, "CRITICAL"), (15, "HIGH")],
        )
        add_anomalies("root", root_id, [(0, root_severity), (1, root_severity)])
        add_anomalies(
            "neighbor",
            neighbor_id,
            [(2, "HIGH"), (3, "MEDIUM")],
        )

        dependency_edges = [
            SimpleNamespace(
                source_service_id=root_id,
                target_service_id=impacted_id,
            ),
            SimpleNamespace(
                source_service_id=neighbor_id,
                target_service_id=impacted_id,
            ),
        ]

    elif scenario_type == "direct_root_evidence":
        # Both services have original incident evidence.
        add_direct_anomalies(
            "impacted",
            impacted_id,
            [(10, "CRITICAL"), (15, "HIGH")],
        )
        add_direct_anomalies(
            "root",
            root_id,
            [(0, root_severity)],
        )
        add_anomalies(
            "neighbor",
            neighbor_id,
            [(3, "HIGH")],
        )

        dependency_edges = [
            SimpleNamespace(
                source_service_id=impacted_id,
                target_service_id=root_id,
            ),
            SimpleNamespace(
                source_service_id=impacted_id,
                target_service_id=neighbor_id,
            ),
        ]

    elif scenario_type == "multiple_impacted_services":
        # Two directly impacted services share an upstream dependency.
        add_direct_anomalies(
            "impacted",
            impacted_id,
            [(10, "CRITICAL"), (15, "HIGH")],
        )
        add_direct_anomalies(
            "impacted-b",
            impacted_b_id,
            [(12, "CRITICAL"), (17, "HIGH")],
        )
        add_anomalies("root", root_id, [(0, root_severity)])
        add_anomalies(
            "neighbor",
            neighbor_id,
            [(4, "HIGH"), (6, "MEDIUM")],
        )

        dependency_edges = [
            SimpleNamespace(
                source_service_id=impacted_id,
                target_service_id=root_id,
            ),
            SimpleNamespace(
                source_service_id=impacted_b_id,
                target_service_id=root_id,
            ),
            SimpleNamespace(
                source_service_id=impacted_id,
                target_service_id=neighbor_id,
            ),
        ]

    else:
        # Both root and a competing dependency are connected candidates.
        add_direct_anomalies(
            "impacted",
            impacted_id,
            [(10, "CRITICAL"), (15, "CRITICAL")],
        )
        add_anomalies("root", root_id, [(0, root_severity)])
        add_anomalies(
            "neighbor",
            neighbor_id,
            [(1, "CRITICAL"), (2, "CRITICAL"), (3, "HIGH")],
        )

        dependency_edges = [
            SimpleNamespace(
                source_service_id=impacted_id,
                target_service_id=root_id,
            ),
            SimpleNamespace(
                source_service_id=impacted_id,
                target_service_id=neighbor_id,
            ),
        ]

    # Match production candidate discovery:
    # impacted services plus both endpoints of edges touching them.
    impacted_ids = {
        anomaly.service_id
        for service_id, anomalies in anomalies_by_service.items()
        for anomaly in anomalies
        if anomaly.id in direct_anomaly_ids
    }

    candidate_ids = set(impacted_ids)

    for edge in dependency_edges:
        if (
            edge.source_service_id in impacted_ids
            or edge.target_service_id in impacted_ids
        ):
            candidate_ids.add(edge.source_service_id)
            candidate_ids.add(edge.target_service_id)

    # Only candidates discovered by the production-style rule are evaluated.
    candidate_anomalies = {
        service_id: anomalies_by_service[service_id]
        for service_id in candidate_ids
        if service_id in anomalies_by_service
    }

    all_anomalies = [
        anomaly
        for group in candidate_anomalies.values()
        for anomaly in group
    ]

    return {
        "number": number,
        "scenario_type": scenario_type,
        "actual_root_id": root_id,
        "actual_root_name": "root-service",
        "impacted_ids": impacted_ids,
        "candidate_ids": candidate_ids,
        "direct_anomaly_ids": direct_anomaly_ids,
        "anomalies_by_service": candidate_anomalies,
        "all_anomalies": all_anomalies,
        "dependency_edges": dependency_edges,
        "service_names": service_names,
        "root_severity": root_severity,
    }


def evaluate_scenario(scenario):
    anomalies = scenario["all_anomalies"]

    first_seen = min(item.detected_at for item in anomalies)
    last_seen = max(item.detected_at for item in anomalies)

    ranked = []

    for service_id, service_anomalies in scenario["anomalies_by_service"].items():
        factors = calculate_candidate_factors(
            anomalies=service_anomalies,
            global_first_seen=first_seen,
            global_last_seen=last_seen,
            impacted_service_ids=scenario["impacted_ids"],
            dependency_edges=scenario["dependency_edges"],
            service_id=service_id,
            direct_anomaly_ids=scenario["direct_anomaly_ids"],
        )

        score = calculate_candidate_score(factors)

        ranked.append({
            "service_id": service_id,
            "service_name": scenario["service_names"][service_id],
            "score": score,
            "factors": factors,
            "first_seen": min(
                item.detected_at for item in service_anomalies
            ),
        })

    # Match production ranking tie-break rules.
    ranked.sort(
        key=lambda item: (
            -item["score"],
            item["first_seen"],
            str(item["service_id"]),
        )
    )

    actual_rank = next(
        index
        for index, candidate in enumerate(ranked, start=1)
        if candidate["service_id"] == scenario["actual_root_id"]
    )

    return {
        "scenario": scenario["number"],
        "scenario_type": scenario["scenario_type"],
        "root_severity": scenario["root_severity"],
        "candidate_count": len(ranked),
        "direct_service_count": len(scenario["impacted_ids"]),
        "actual_root_cause": scenario["actual_root_name"],
        "predicted_top1": ranked[0]["service_name"],
        "actual_rank": actual_rank,
        "top1_correct": actual_rank == 1,
        "top3_correct": actual_rank <= 3,
        "reciprocal_rank": 1 / actual_rank,
        "ranking": [item["service_name"] for item in ranked],
        "scores": {
            item["service_name"]: round(item["score"], 4)
            for item in ranked
        },
        "factors": {
            item["service_name"]: item["factors"]
            for item in ranked
        },
    }


def main():
    results = [
        evaluate_scenario(build_scenario(number))
        for number in range(1, SCENARIO_COUNT + 1)
    ]

    total = len(results)

    top1_count = sum(result["top1_correct"] for result in results)
    top3_count = sum(result["top3_correct"] for result in results)

    mrr = sum(result["reciprocal_rank"] for result in results) / total
    top1_accuracy = top1_count / total
    top3_accuracy = top3_count / total

    print("\n" + "=" * 60)
    print("TRACEWISE ROOT-CAUSE RANKING EVALUATION")
    print("=" * 60)

    print(f"Total scenarios : {total}")
    print(f"Top-1 accuracy  : {top1_accuracy:.2%} ({top1_count}/{total})")
    print(f"Top-3 accuracy  : {top3_accuracy:.2%} ({top3_count}/{total})")
    print(f"MRR             : {mrr:.4f}")

    print("\nScenario results:")
    print("-" * 60)

    for result in results:
        status = "PASS" if result["top1_correct"] else "MISS"
        print(
            f"{result['scenario']:02d} | "
            f"{result['scenario_type']:<28} | "
            f"Rank {result['actual_rank']} | "
            f"{status}"
        )

    rank_distribution = Counter(
        result["actual_rank"] for result in results
    )

    type_summary = {}

    for scenario_type in SCENARIO_TYPES:
        group = [
            result for result in results
            if result["scenario_type"] == scenario_type
        ]
        type_summary[scenario_type] = {
            "scenarios": len(group),
            "top1_correct": sum(item["top1_correct"] for item in group),
            "top1_accuracy": round(
                sum(item["top1_correct"] for item in group) / len(group),
                4,
            ),
        }

    report = {
        "evaluation": "TraceWise Root-Cause Ranking",
        "evaluation_type": "deterministic synthetic evaluation",
        "scenarios": total,
        "top1_accuracy": round(top1_accuracy, 4),
        "top3_accuracy": round(top3_accuracy, 4),
        "mean_reciprocal_rank": round(mrr, 4),
        "rank_distribution": dict(rank_distribution),
        "scenario_type_summary": type_summary,
        "results": results,
        "limitations": (
            "This evaluation uses controlled synthetic scenarios and "
            "production-style candidate discovery and evidence classification. "
            "It tests the ranking functions, not database retrieval, the full "
            "incident investigation API, or real production incidents. "
            "Results must not be interpreted as production root-cause accuracy."
        ),
    }

    reports_dir = BACKEND_DIR / "reports"
    reports_dir.mkdir(exist_ok=True)

    json_path = reports_dir / "root_cause_evaluation.json"
    csv_path = reports_dir / "root_cause_evaluation.csv"

    with json_path.open("w", encoding="utf-8") as file:
        json.dump(report, file, indent=4)

    with csv_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "scenario",
                "scenario_type",
                "root_severity",
                "candidate_count",
                "direct_service_count",
                "actual_root_cause",
                "predicted_top1",
                "actual_rank",
                "top1_correct",
                "top3_correct",
                "reciprocal_rank",
                "ranking",
            ],
        )

        writer.writeheader()

        for result in results:
            writer.writerow({
                **{
                    key: result[key]
                    for key in writer.fieldnames
                    if key not in ("ranking",)
                },
                "ranking": " > ".join(result["ranking"]),
            })

    print("\nReports generated:")
    print(json_path)
    print(csv_path)
    print("=" * 60)


if __name__ == "__main__":
    main()
