"""Check the 45 pending station inputs against the same curated observations."""
from tools import stoneage_quest_nonstation_exact_reply_matches as shared
from tools import stoneage_quest_request_station_outcomes as stations
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same


def report():
    doc, targets = shared._pending(True)
    station = stations.report()
    original = [r for r in station["entries"] if r["status"] == "opening_only"]
    # Station outcomes omit header and field30. Read both from verified openings.
    for entry, target in zip(original, targets, strict=True):
        require(all(_same(entry[k], target[k]) for k in ("index", "script", "ordinal", "group", "before",
                                                          "section", "number", "site", "point", "witnesses"))
                and _same(target["header"], stations.service.OFFER) and target["field30"] is None,
                "station opening identity changed")
    pins = dict(opening_outcomes_sha256=doc["scope_sha256"], unresolved_sha256=doc["sha256"],
                station_outcomes=station["sources"], station_outcomes_sha256=station["sha256"])
    return shared.scan("station", targets, pins, dict(unresolved_station_targets=len(targets)))


def verify(document=None):
    return shared.checked(report(), document)


if __name__ == "__main__":
    shared.print_summary(verify())
