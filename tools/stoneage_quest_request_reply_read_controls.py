"""Independent numerical opening observations referenced by the reply audit.

These records are keyed to their own input, not to any corresponding reply.
In particular a recorded boolean for field 30 says nothing about field 17.
"""
from collections import defaultdict

from tools import stoneage_quest_request_condition_coverage as conditions
from tools import stoneage_quest_request_message_flags as messages
from tools import stoneage_quest_request_minus_openings as minus
from tools import stoneage_quest_request_reply_sources as sources
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import Start, digest


def _record(module, position, path, actor, field, selected, header, reading, raw):
    require(header is None or (type(header) is list and len(header) == 3
                              and all(type(v) is int for v in header)), "invalid opening header")
    require(reading.get("stop", "return") in ("return", "_rand"), "invalid opening stop")
    return dict(source=module.NAME, blob=module.BLOB, position=position, trace=digest(raw),
                script=path, before=_post(actor), field30=field, selected=selected,
                header=header, reading=reading)


def _observations():
    doc = messages.collect()
    cases = messages._cases(messages._targets(), doc["inputs"])
    for i, (case, row) in enumerate(zip(cases, doc["observations"], strict=True)):
        (path, _), _, actor, _ = case
        yield _record(messages, ["observations", i], path, actor, None, row["selected"], row["header"],
                      dict(flags=row["reads"], stop=row["stop"]), row)

    doc = conditions.load_report()
    refs = conditions.request_index()["requests"]
    cases = conditions._cases(conditions._resolve(refs, doc["supplements"]))
    for i, (case, row) in enumerate(zip(cases, doc["observations"], strict=True)):
        key, _, _, actor, bits = case
        path = key.rsplit("#", 1)[0]
        field = bits if path in (sources.branches.PATHS[21], sources.branches.PATHS[22]) else None
        selected, stop, header, read, _ = row
        require(type(read) is bool, "invalid field 30 observation")
        yield _record(conditions, ["observations", i], path, actor, field, selected, header,
                      dict(field30=read, stop=stop), row)

    doc = minus.collect()
    targets = minus._targets()
    cases = minus._cases(minus._keys(targets), doc["inputs"])
    records = minus._entries(targets, doc["inputs"], doc["scans"])
    for i, (case, record, row) in enumerate(zip(cases, records, doc["scans"], strict=True)):
        yield _record(minus, ["scans", i], record["script"], case[2], None, record["selected"],
                      record["header"], dict(batch_flag_digest=doc["flag_reads_sha256"], stop="return"), row)

    branch = sources.branches
    two = branch.load_report()["observations"]["2"]
    for group in ("matrix", "clean"):
        for key, data in two[group].items():
            value = int(key)
            empty = group == "matrix"
            actor = Start() if empty else Start(end=(2,))
            sites = (21, 22) if empty else (branch.ORDERS[value][-1],)
            for i, (site, row) in enumerate(zip(sites, data if empty else [data], strict=True)):
                selected, header, stop, read = row
                require(type(read) is bool, "invalid branching observation")
                pos = ["observations", "2", group, key] + ([i] if empty else [])
                yield _record(branch, pos, branch.PATHS[site], actor, value, selected, header,
                              dict(field30=read, stop=stop), row)


def nearby(entries):
    by_script = defaultdict(list)
    for e in entries:
        by_script[e["script"]].append(e)
    seen = set()
    for row in _observations():
        targets = by_script.get(row["script"])
        if not targets:
            continue
        key = row["source"], tuple(row["position"])
        require(key not in seen, "duplicate independent observation")
        seen.add(key)
        actual = [row["before"], row["field30"], row["selected"], row["header"]]
        matched = [e["index"] for e in targets if _same(
            [e["before"], e["field30"], [e["ordinal"], e["group"]], e["header"]], actual)]
        yield dict(row, indices=[e["index"] for e in targets], same_opening=matched)


def expected_pages(entry):
    """The 41 canonical expectations retain fields, separately from all JSON receipts."""
    if not entry["expectations"]:
        return []
    require(entry["index"] == 47, "unreviewed field expectations")
    records = {}
    for path, module, position, before, field, row, label in sources.expectations():
        require(path == entry["script"], "different expected script")
        records[module.__name__, tuple(position)] = (field, row)
    pages = []
    for c in entry["expectations"]:
        field, row = records[c["source"], tuple(c["position"])]
        require(c["trace"] == digest(row) and _same(c["differences"]["field30"], field)
                and _same(row["fields"], [[], [], []]), "changed delivery expectation")
        pages.append(dict(source=c["source"], position=c["position"], trace=c["trace"],
                          field30=field, fields=row["fields"], category=c["category"]))
    return pages
