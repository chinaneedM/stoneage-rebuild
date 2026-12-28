"""Join CLEAN inputs to exact retained delivery endpoints and revisit windows.

No new callback, original server, save or actor writes. Five-field state
equality is an independent comparison, not a claim of a continuous trial.
The wider event-2 window replay retains its own ordered trial addresses.
"""
import argparse
from collections import Counter
from functools import cache
import json

from tools import stoneage_quest_request_branching as branch
from tools import stoneage_quest_request_cleanup as clean
from tools import stoneage_quest_request_cleanup_revisit as revisit
from tools import stoneage_quest_request_collections as collections
from tools import stoneage_quest_request_foreign_writers as foreign
from tools import stoneage_quest_request_jaruga as jaruga
from tools import stoneage_quest_request_two_windows as windows
from tools.stoneage_character_npc_exchange_reference import CATALOGUE_BLOB
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_index import _key
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

FLAGS = {2, 13, 18, 19}
SECTION = "source_section_decoded_cp950_normalized_UTF8_sha256"
OWNERS = {(branch.PATHS[21], 1): 2, (branch.PATHS[22], 1): 2,
          (collections.PATHS[13], 0): 13, (jaruga.PATHS[1], 1): 19,
          (jaruga.PATHS[3], 2): 18, (jaruga.PATHS[3], 3): 18}
FIELDS = ("slots", "now", "end", "level", "field17", "field30")


def _declarations(blocks):
    actual = {_key(b): b for b in blocks if FLAGS.intersection(b["end_set_flags"])}
    require(actual.keys() == OWNERS.keys(), "changed CLEAN-related writers")
    for key, b in actual.items():
        require(b["raw_type"] == "ACCEPT" and b["end_set_flags"] == [OWNERS[key]]
                and b["event_number"] == (-1 if key == (jaruga.PATHS[3], 3) else OWNERS[key]),
                "different writer identity")
    return actual


def _at(doc, position):
    for key in position:
        doc = doc[key]
    return doc


def _samples(j, b, c):
    # Full positions within independently validated raw receipts. A named
    # control is not appended to a carried route.
    for prefix, seq in [(["route"], j["route"]),
                        *[(["loaded", k], v) for k, v in sorted(j["loaded"].items())]]:
        for i in range(3, len(seq)):
            yield jaruga, [*prefix, i], jaruga.PATHS[jaruga.ORDER[i]], jaruga.SECTIONS[i], None, seq[i]
    for tag, site, _, _, _ in jaruga.controls():
        if tag.startswith(("3_", "4_")) or tag == "missing_2463":
            yield jaruga, ["controls", tag], jaruga.PATHS[site], 1 if site == 1 else 2, None, j["controls"][tag]

    for value, order in branch.ORDERS.items():
        yield branch, ["2", "routes", str(value), 1], branch.PATHS[order[-1]], 1, value, b["2"]["routes"][str(value)][1]
    for tag, site, _, field, _ in branch.controls(2):
        if tag.startswith("delivery_"):
            yield branch, ["2", "controls", tag], branch.PATHS[site], 1, field, b["2"]["controls"][tag]
    for tag, data in sorted(b["cross"].items()):
        field = int(tag.split("-")[0])
        i = data["order"].index(branch.ORDERS[field][-1])
        yield branch, ["cross", tag, "rows", i], branch.PATHS[data["order"][i]], 1, field, data["rows"][i]

    for label in ("matrix", "controls"):
        for tag, row in sorted(c["13"][label].items()):
            if row["selected"][0] == [0, 1]:
                yield collections, ["13", label, tag], collections.PATHS[13], 0, None, row


def _compare(post, field, target):
    start = target["outcomes"]["accept"]["before"]
    require(len(post) == len(start) == 5, "invalid actor image")
    return [name for name, a, b in zip(FIELDS, [*post, field], [*start, target["field30"]], strict=True)
            if not _same(a, b)]


def _endpoints(declarations, targets, samples):
    result, seen = [], set()
    for module, position, path, ordinal, field, raw in samples:
        key = path, ordinal
        address = module.BLOB, tuple(position)
        require(key in declarations and address not in seen, "unknown writer or duplicate position")
        seen.add(address)
        b = declarations[key]
        n = OWNERS[key]
        # The supplied source verifies other selections as negative controls;
        # do not assign their result to the target declaration.
        if not _same(raw["selected"][0], [ordinal, 1]):
            continue
        require(raw["stop"] == "return" and "post" in raw, "delivery did not return")
        post = raw["post"]
        finish = [op[1] for _, actions in raw["changes"] for op in actions if op[0] == "finish"]
        require(finish in ([], [n]) and (n in post[2]) == bool(finish)
                and (not finish or n not in post[1]), "wrong finish target or returned flags")
        require(all(v in b["item_numeric_refs"]["GetItem"] for v in raw["requested"])
                and len(raw["inserted"]) <= len(raw["requested"]), "unbound reward")
        status = ("no_finish" if not finish else "complete_grant" if len(raw["inserted"]) == len(raw["requested"])
                  else "short_grant")
        links = []
        for i, t in enumerate(targets):
            if t["flag"] != n:
                continue
            diff = _compare(post, field, t)
            links.append(dict(clean_index=i, script=t["script"], ordinal=t["ordinal"],
                              branch=t["branch"], field30=t["field30"], guarded=t["guarded"],
                              differences=diff, same_input=not diff))
        result.append(dict(source=module.NAME, blob=module.BLOB, position=["observations", *position],
                           trace=digest(raw), script=path, ordinal=ordinal, number=b["event_number"],
                           section=b[SECTION], flag=n, field30=field, status=status, post=post,
                           requested=raw["requested"], inserted=raw["inserted"], cleared=raw["cleared"],
                           finish=finish, comparisons=links))
    return result


def _choice(site, field, post):
    path = branch.PATHS[site]
    flag, item, masks = clean.TARGETS[path, 0]
    if flag not in post[2] or any(v == item for _, v in post[0]):
        return None
    return next((j for j, bit in enumerate(masks, 1) if field & bit), None)


def _windows(doc):
    require(doc["cases_sha256"] == windows.TRACE and digest(doc["cases"]) == windows.TRACE,
            "wrong event-2 replay")
    output = []
    for i, case in enumerate(doc["cases"]):
        if "delivery" not in case:
            continue
        field = case["field30"]
        origin = case["origin"]
        for mode, result in [("normal", case), *sorted(case["faults"].items())]:
            delivery = result["delivery"]
            post = delivery["post"]
            require(delivery["stop"] == "return" and 2 in post[2] and 2 not in post[1]
                    and len(result["revisit"]) == 2, "invalid event-2 delivery post")
            for k, raw in enumerate(result["revisit"]):
                site, selected, header, stop, fields = raw
                require(site == (origin if k == 0 else windows.OTHER[origin]), "wrong revisit site")
                group = _choice(site, field, post)
                expected = [[0, group], clean.OFFER, "return"] if group is not None else [[-1, -1], None, "_rand"]
                require(_same([selected, header, stop], expected), "CLEAN predicate does not explain recorded window")
                require((group is None or 30 in fields) and (group is not None or header is None),
                        "CLEAN window without field read")
                output.append(dict(case_index=i, mode=mode, contact_index=k, script=branch.PATHS[site],
                                   field30=field, post=post, delivery_trace=digest(delivery),
                                   selected=selected, header=header, stop=stop, reads=fields,
                                   trial_trace=digest(case), prior_confirmation=False))
    return output


def _shadow(j):
    rows = []
    for i, tag in ((3, "repeat_19"), (4, "return_19")):
        raw = j["controls"][tag]
        route = j["route"][i]
        require(route["stop"] == "return" and raw["stop"] == "return"
                and _same(route["post"], raw["post"]) and 19 in raw["post"][2]
                and _same(raw["selected"][0], [3, 1])
                and not raw["changes"] and _same(raw["headers"], [[4, 231]]),
                "changed independent event-19 comparison")
        rows.append(dict(source=jaruga.NAME, blob=jaruga.BLOB, post_position=["observations", "route", i],
                         comparison_position=["observations", "controls", tag], trace=digest(raw),
                         script=jaruga.PATHS[1], clean_ordinal=7, actual=[3, 1], post=raw["post"],
                         same_input=True, consecutive=False))
    return rows


def _summary(entries, links, shadows, alternate):
    exact = [r for r in entries if any(c["same_input"] for c in r["comparisons"])]
    return dict(writers=len(OWNERS), observed_writer_sections=len({(r["script"], r["ordinal"]) for r in entries}),
                endpoint_positions=len(entries), by_flag=dict(Counter(r["flag"] for r in entries)),
                outcomes=dict(Counter(r["status"] for r in entries)),
                exact_independent_positions=len(exact),
                exact_independent_matches=sum(c["same_input"] for r in entries for c in r["comparisons"]),
                actual_revisit_positions=len(links),
                actual_revisit_offers=dict(Counter(r["mode"] for r in links if r["header"])),
                shadow_comparisons=len(shadows), alternate_opening_only=int(not alternate["post_observed"]))


@cache
def _public():
    declarations = _declarations(frozen_catalogue()["source_event_blocks"])
    source, targets = revisit.collect()
    require(len(targets) == 14 and digest(targets) == source["entries_sha256"], "wrong CLEAN input scope")
    j, b, c = (m.load_report()["observations"] for m in (jaruga, branch, collections))
    entries = _endpoints(declarations, targets, _samples(j, b, c))
    links = _windows(windows.report())
    shadows = _shadow(j)
    alternate_doc = foreign.report()
    alternate, = [r for r in alternate_doc["entries"] if r["flag"] == 18]
    require(_same([alternate["script"], alternate["ordinal"], alternate["number"]],
                  [jaruga.PATHS[3], 3, -1]) and alternate["status"] == "opening_only"
            and alternate["finish_observed"] is False and alternate["post_observed"] is False,
            "alternate writer has no verified return")
    summary = _summary(entries, links, shadows, alternate)
    require(summary["observed_writer_sections"] == 5 and summary["endpoint_positions"] == 38
            and summary["exact_independent_positions"] == summary["exact_independent_matches"] == 4
            and summary["actual_revisit_positions"] == 144
            and summary["actual_revisit_offers"] == dict(normal=18, factory=42, insert=42),
            "changed CLEAN delivery evidence scope")
    return serialize(dict(schema="stoneage.quest.request-cleanup-delivery-links.r1",
                          sources=dict(catalogue=CATALOGUE_BLOB, cleanup=revisit.BLOB,
                                       branch=branch.BLOB, jaruga=jaruga.BLOB, collections=collections.BLOB,
                                       windows=windows.TRACE, foreign=alternate_doc["sha256"]),
                          entries=entries, revisits=links, shadows=shadows, alternate=alternate, summary=summary,
                          sha256=digest([entries, links, shadows, alternate]),
                          limits=dict(native_actor=False, native_services=False, same_input_is_same_trial=False,
                                      original_walk=False, natural_field30=False, all_inputs=False,
                                      player_write=False, gameplay=False)))


def report():
    return json.loads(_public())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    data = report()
    print(serialize(data if parser.parse_args().details else {k: data[k] for k in ("summary", "sha256")}))
