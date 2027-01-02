"""Audit how prior source observations are distributed across the 241 service stops.

Preserve every observation reference. A second reference is not automatically an
independent experiment; compare exact source name, offset and trace digest.
"""
from collections import Counter
import json

from tools import stoneage_quest_delivery_service_evidence as delivery
from tools import stoneage_quest_service_operand_crosswalk as operands
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_probe import digest


def report():
    evidence = delivery.report()
    crosswalk = operands.report()
    stops = { (row["script"], row["ordinal"], row["group"]): row
              for row in evidence["entries"] }
    source_rows = { (row["script"], row["ordinal"], row["group"]): row
                    for row in crosswalk["rows"] }
    require(len(stops) == len(source_rows) == 241 and stops.keys() == source_rows.keys(),
            "service-stop target keys differ between evidence layers")

    rows = []
    source_totals = Counter()
    service_totals = Counter()
    multiplicity = Counter()
    multi_source = []
    repeated_source = []
    repeated_trace = []
    for key in sorted(stops):
        stop = stops[key]
        source = source_rows[key]
        observations = stop["observations"]
        require(observations and len(observations) == source["prior_observation_count"]
                and [item["source"] for item in observations] == source["observation_sources"],
                "observation references differ from operand crosswalk")
        service = stop["service"]
        service_totals[service] += 1
        multiplicity[len(observations)] += 1
        source_totals.update(item["source"] for item in observations)
        sources = Counter(item["source"] for item in observations)
        traces = Counter(item["trace"] for item in observations)
        normalized_observations = []
        for item in observations:
            index_field = "offset" if "offset" in item else "index" if "index" in item else None
            require(index_field is not None and type(item[index_field]) is int,
                    "observation reference has no numeric source index")
            normalized_observations.append(dict(
                source=item["source"], reference_field=index_field,
                reference_index=item[index_field], stop_types=item["stops"],
                trace_sha256=item["trace"]))
        row = dict(
            script=key[0], ordinal=key[1], group=key[2],
            section_sha256=stop["section"], service=service,
            observation_count=len(observations),
            distinct_source_count=len(sources),
            distinct_trace_count=len(traces),
            observations=[
                dict(
                    source=item["source"],
                    reference_kind="prior_offset" if "offset" in item else "current_index",
                    offset=item["offset"] if "offset" in item else item["index"],
                    stop_types=item["stops"], trace_sha256=item["trace"],
                )
                for item in observations
            ],
            service_return_observed=False,
            destination_observed=False,
            player_write=False,
            task_completion=False,
        )
        rows.append(row)
        if len(observations) > 1:
            multi_source.append(dict(key=list(key), service=service,
                                     observation_count=len(observations),
                                     sources=dict(sorted(sources.items())),
                                     distinct_trace_count=len(traces)))
        if any(count > 1 for count in sources.values()):
            repeated_source.append(dict(key=list(key), service=service,
                                        repeated_sources={name: count for name, count in sorted(sources.items())
                                                          if count > 1}))
        if any(count > 1 for count in traces.values()):
            repeated_trace.append(dict(key=list(key), service=service,
                                       repeated_trace_counts=sorted(count for count in traces.values()
                                                                    if count > 1)))

    expected_services = {"roster_check": 78, "random_item": 76,
                         "transfer": 70, "add_pet": 17}
    expected_sources = {
        "alternative": 2, "minus": 77, "nonpairs": 6, "others": 5,
        "outcomes": 12, "response": 34, "rosters": 38,
        "supplements": 3, "transfer": 69,
    }
    require(dict(service_totals) == expected_services,
            "service stop population changed")
    require(dict(source_totals) == expected_sources and sum(source_totals.values()) == 246,
            "prior observation source population changed")
    require(sum(multiplicity.values()) == 241 and
            sum(n * count for n, count in multiplicity.items()) == 246,
            "observation multiplicity arithmetic changed")
    require(all(row["observation_count"] >= 1 for row in rows),
            "service stop without a prior observation reference")
    summary = dict(
        service_stops=len(rows),
        observation_references=sum(source_totals.values()),
        extra_references=sum(source_totals.values()) - len(rows),
        service_counts=dict(sorted(service_totals.items())),
        source_counts=dict(sorted(source_totals.items())),
        observation_multiplicity=dict(sorted(multiplicity.items())),
        multi_observation_groups=len(multi_source),
        groups_with_repeated_source=len(repeated_source),
        groups_with_repeated_trace=len(repeated_trace),
        service_returns=0,
        destinations=0,
        player_writes=0,
        completed_tasks=0,
    )
    document = dict(
        schema="stoneage.quest.service-observation-multiplicity.r1",
        delivery_evidence_sha256=evidence["sha256"],
        operand_rows_sha256=crosswalk["rows_sha256"],
        summary=summary,
        multi_observation_groups=multi_source,
        repeated_source_groups=repeated_source,
        repeated_trace_groups=repeated_trace,
        rows=rows,
        limits=dict(
            repeated_reference_is_independent_experiment=False,
            source_metadata_is_service_return=False,
            pre_service_inventory_callback_is_service_result=False,
            later_public_source_is_current_handler=False,
            player_write_proven=False,
            task_completion_proven=False,
        ),
    )
    document["sha256"] = digest(document)
    return document


if __name__ == "__main__":
    print(json.dumps(report(), ensure_ascii=False, sort_keys=True, separators=(",", ":")))
