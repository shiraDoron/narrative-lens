"""Aggregate hierarchy coverage for local, AI-annotated Train evidence units.

This diagnostic reads only a local annotation bundle and its private blind-ID
crosswalk. Source text and narrative/topic values do not define the groups or
enter the outputs. The crosswalk supplies author/source support counts only.
Output contains counts only; the script does not open Development or Test.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any


UNRESOLVED = {"other", "unknown", "new"}
FIELDS = (
    "domain",
    "event_type",
    "relation",
    "participant_pattern",
    "target_type",
    "scope",
)
MAPS = {
    "domain_family": {
        "governance": "public_institutions",
        "law_rights": "public_institutions",
        "economy": "economic_activity",
        "security_foreign_relations": "security_external",
        "environment_science": "environment_science",
        "health_services": "health_services",
        "media_information": "media_communication",
    },
    "event_family": {
        "decision": "policy_intervention",
        "proposal": "policy_intervention",
        "action": "occurrence",
        "interaction": "occurrence",
        "condition": "state_or_result",
        "outcome": "state_or_result",
        "allegation": "assertion_or_assessment",
        "evaluation": "assertion_or_assessment",
    },
    "participant_family": {
        "actor_to_group": "agent_to_collective",
        "institution_to_public": "agent_to_collective",
        "policy_to_outcome": "cause_or_policy_to_result",
        "event_to_cause": "cause_or_policy_to_result",
    },
    "target_family": {
        "person": "social_entity",
        "group": "social_entity",
        "institution": "social_entity",
        "policy": "proposition_or_intervention",
        "claim": "proposition_or_intervention",
        "resource": "material_or_place",
        "place": "material_or_place",
    },
}


def _load(path: Path) -> Any:
    if "local" not in path.parts:
        raise ValueError("Inputs must remain under local/")
    with path.open(encoding="utf-8-sig") as stream:
        return json.load(stream)


def _signature(unit: dict[str, Any], level: str) -> tuple[str, ...]:
    context = unit["context_u"]
    if set(context) != set(FIELDS):
        raise ValueError("Unexpected context-U schema")
    if level == "U_full":
        return tuple(context[field] for field in FIELDS)

    # Unknown and catch-all categories do not establish shared meaning. Keep
    # those units as individual singletons instead of merging on missingness.
    if any(value in UNRESOLVED for value in context.values()):
        return ("__UNCLUSTERED__", unit["blind_id"], unit["unit_id"])

    key: dict[str, str] = {
        "domain_family": MAPS["domain_family"].get(
            context["domain"], context["domain"]
        ),
        "event_family": MAPS["event_family"].get(
            context["event_type"], context["event_type"]
        ),
        "relation_exact": context["relation"],
    }
    if level == "U_intermediate":
        key["participant_family"] = MAPS["participant_family"].get(
            context["participant_pattern"], context["participant_pattern"]
        )
        key["target_family"] = MAPS["target_family"].get(
            context["target_type"], context["target_type"]
        )
        key["scope_exact"] = context["scope"]
    order = (
        ("domain_family", "event_family", "relation_exact", "participant_family", "target_family", "scope_exact")
        if level == "U_intermediate"
        else ("domain_family", "event_family", "relation_exact")
    )
    return tuple(key[field] for field in order)


def summarize(annotations: dict[str, Any], crosswalk: dict[str, Any]) -> dict[str, Any]:
    units: list[dict[str, Any]] = []
    for source in annotations["sources"]:
        blind_id = source["blind_id"]
        if blind_id not in crosswalk:
            raise ValueError("Annotation bundle and private crosswalk do not match")
        for item in source["units"]:
            units.append({"blind_id": blind_id, "unit_id": item["evidence_unit_id"], **item})
    if len(annotations["sources"]) != 20 or len(units) != 29:
        raise ValueError("Expected the frozen pilot of 20 sources and 29 units")

    result: dict[str, Any] = {
        "experiment_id": "EXP-CONTEXT-U-HIERARCHY-PILOT-001",
        "annotation_status": "AI only; not human validated",
        "source_count": len(annotations["sources"]),
        "unit_count": len(units),
        "labels_or_predictions_read": False,
        "levels": {},
    }
    for level in ("U_full", "U_intermediate", "U_reduced"):
        groups: dict[tuple[str, ...], list[dict[str, Any]]] = defaultdict(list)
        for unit in units:
            groups[_signature(unit, level)].append(unit)
        stats = []
        clusterable_groups: dict[tuple[str, ...], list[dict[str, Any]]] = defaultdict(list)
        for members in groups.values():
            blind_ids = {member["blind_id"] for member in members}
            authors = {crosswalk[blind_id]["author"] for blind_id in blind_ids}
            stats.append((len(members), len(blind_ids), len(authors)))
            for member in members:
                if not any(value in UNRESOLVED for value in member["context_u"].values()):
                    clusterable_groups[_signature(member, level)].append(member)
        singleton_units = sum(count == 1 for count, _, _ in stats)
        clusterable_units = sum(map(len, clusterable_groups.values()))
        clusterable_singletons = sum(
            len(members) for members in clusterable_groups.values() if len(members) == 1
        )
        result["levels"][level] = {
            "group_count": len(stats),
            "singleton_groups": singleton_units,
            "singleton_unit_fraction": round(singleton_units / len(units), 6),
            "clusterable_units": clusterable_units,
            "clusterable_groups": len(clusterable_groups),
            "clusterable_singleton_units": clusterable_singletons,
            "clusterable_singleton_fraction": round(
                clusterable_singletons / clusterable_units, 6
            ),
            "multi_unit_groups": sum(count > 1 for count, _, _ in stats),
            "groups_with_multiple_sources": sum(source_count > 1 for _, source_count, _ in stats),
            "groups_with_multiple_authors": sum(author_count > 1 for _, _, author_count in stats),
            "groups_by_source_count": {
                str(count): sum(source_count == count for _, source_count, _ in stats)
                for count in sorted({source_count for _, source_count, _ in stats})
            },
            "groups_by_author_count": {
                str(count): sum(author_count == count for _, _, author_count in stats)
                for count in sorted({author_count for _, _, author_count in stats})
            },
            "maximum_sources_per_group": max(source_count for _, source_count, _ in stats),
            "maximum_authors_per_group": max(author_count for _, _, author_count in stats),
            "units_unclustered": sum(
                1
                for unit in units
                if level != "U_full"
                and _signature(unit, level)[0] == "__UNCLUSTERED__"
            ),
        }
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--annotations", type=Path, required=True)
    parser.add_argument("--crosswalk", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if "local" not in args.out.parts:
        raise SystemExit("Output must remain under local/")
    result = summarize(_load(args.annotations), _load(args.crosswalk))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
