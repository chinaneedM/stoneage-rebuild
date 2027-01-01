"""Check existing material fixtures without stitching independent actors together."""
import argparse
from pathlib import Path

from tools import stoneage_quest_accept_evidence as accepted
from tools import stoneage_quest_request_divergent as prior
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_probe import compact, digest, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize

SCENARIOS = ("from39", "items1-2767", "items1-2768", "items2-2767", "via_aux",
             "swap_factory", "swap_insert")
FIELDS = ("slots", "now", "end", "level", "field17")
TRACE = ("selected", "headers", "replies", "changes", "cleared", "requested", "inserted", "post")


def _before(start):
    return [[[slot, value] for slot, value in enumerate(start["ids"], 5)],
            start["now"], start["end"], start["level"], start["field17"]]


def _compare(doc, entries):
    old = doc["observations"]
    cases = {tag:(spec, path, sentinel, fault) for tag, spec, path, sentinel, fault in doc["cases"]}
    sections = doc["sources"]["sections"]
    blocks = {(b["script_path"], b["script_block_ordinal"]): b for b in frozen_catalogue()["source_event_blocks"]}
    anchors = ((12, "exchange27", 1), (39, "items2-2767", 0), (40, "from39", 1))
    pairs = []
    for index, tag, pos in anchors:
        row = entries[index]
        start, path, sentinel, fault = cases[tag]
        block = blocks[row["script"], row["ordinal"]]
        condition = block["condition_expression_decoded_cp950_UTF8_sha256"]
        before = old[tag][pos-1]["post"] if pos else _before(start)
        contact = old[tag][pos]
        require(sentinel == 1 and fault is None and row["field30"] is None
                and prior.PATHS[path[pos]] == row["script"]
                and block["source_section_decoded_cp950_normalized_UTF8_sha256"] == row["section"]
                and [row["number"], "ACCEPT", row["script"], row["ordinal"], condition] in sections,
                "unrelated material comparison")
        require(serialize(row["confirm"][:7]) == serialize([contact[k] for k in TRACE[:-1]]),
                "different response operations")
        def differences(left, right):
            return [field for field, a, b in zip(FIELDS, left, right, strict=True) if serialize(a) != serialize(b)]
        diff = differences(before, row["before"])
        expected = ["level"] if index == 12 else ["end"]
        require(diff == expected == differences(contact["post"], row["confirm"][7]),
                "actor difference lost")
        pairs.append(dict(index=index, other=[tag, pos], differs=diff, prior_before=before, before=row["before"],
                          prior_contact=digest(contact), comparison=digest(row["confirm"])))
    return pairs


def _controls(doc):
    old = doc["observations"]
    cases = {tag:(start, order, sentinel, fault) for tag, start, order, sentinel, fault in doc["cases"]}
    result = []
    for tag in ("exchange27", "exchange_both", "from39", "items1-2767", "items1-2768", "items2-2767", "via_aux"):
        start, order, sentinel, fault = cases[tag]
        pos = int(tag in ("exchange27", "exchange_both", "from39", "via_aux"))
        before = old[tag][pos-1]["post"] if pos else _before(start)
        row = old[tag][pos]
        require(sentinel == 1 and fault is None and order[pos] == (8 if tag.startswith("exchange") else 11)
                and row["stop"] == "return", "changed control")
        result.append(dict(tag=tag, position=pos, before=before, selected=row["selected"][0],
                           cleared=row["cleared"], inserted=row["inserted"], post=row["post"]))
    for batch in (result[:2], result[2:]):
        require(all(r["before"][1:] == batch[0]["before"][1:] and r["post"] == batch[0]["post"]
                    for r in batch), "different controlled fields or results")
    require(old["via_aux"][1] == old["items1-2768"][0], "different single-material control")
    return result


def report():
    doc = prior.load_report()
    data = accepted.report()
    pairs = _compare(doc, {r["index"]:r for r in data["entries"]})
    controls = _controls(doc)
    return dict(schema="stoneage.quest.material-comparisons.r1", pairs=pairs, controls=controls,
                sha256=digest([pairs, controls]), prior=prior.BLOB, comparison=data["sha256"],
                limits=dict(same_actor_between_archives=False, continuous_revisit=False,
                            universal_quantity_rule=False, player_write=False, gameplay=False))


def _verify_sequence(tag, trace, old):
    require(tag in SCENARIOS, "unknown control")
    expected = list(old[tag][:2] if tag == "from39" else old[tag])
    if tag.startswith("swap_"):
        require(expected[-1]["post"] == old["from39"][0]["post"], "different failed actor")
        expected.append(old["from39"][1])
    else:
        expected.append(old["items1-2769"][0])
    expected.extend((old["items1-2769"][0], old["from39"][2]))
    require(serialize(trace) == serialize(expected), "different actual contacts for "+tag)
    first = len(trace)-4
    require(sum(len(row["inserted"]) for row in trace[first:-1]) == 1 and not trace[-2]["changes"]
            and trace[-1]["cleared"] == [5], "wrong grant count")
    return dict(tag=tag, contacts=[digest(r) for r in trace], first=first,
                cleared=[r["cleared"] for r in trace[first:]], inserted=[r["inserted"] for r in trace[first:]],
                final=trace[-1]["post"])


def verify(root):
    old = prior.load_report()["observations"]
    fixtures = {k: (start, order, flag, fault) for k, start, order, flag, fault in prior.cases()}
    raw, scripts = sources(root, [prior.PATHS[i] for i in (9, 10, 11, 12)])
    names = symbols(raw)
    entries = []
    for tag in SCENARIOS:
        start, order, flag, fault = fixtures[tag]
        prefix = tuple(order[:2]) if tag == "from39" else tuple(order)
        require(prefix[-1] == 11 and flag == 1 and bool(fault) == tag.startswith("swap_"), "changed prefix")
        repeats = []
        for _ in range(2):
            probe = prior._Probe(raw, names)
            probe.sentinel_result = flag
            bag, work = probe.start(start)
            trace = []
            for index, station in enumerate((*prefix, 11, 11, 10)):
                active_fault = fault if index == len(prefix)-1 else None
                contact, bag, work = talk(probe, scripts[prior.PATHS[station]], bag, work, fault=active_fault)
                trace.append(compact(contact))
            repeats.append(_verify_sequence(tag, trace, old))
        require(repeats[0] == repeats[1], "unstable revisit")
        entries.append(repeats[0])
    return dict(schema="stoneage.quest.material-revisits.r1", prior=prior.BLOB, repeat=2, entries=entries,
                sha256=digest(entries), natural_route=False, original_save=False, player_write=False, gameplay=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    args = parser.parse_args()
    if args.root is None:
        print(serialize(report()))
    else:
        print("MATERIAL_REVISIT " + serialize(verify(args.root)))
