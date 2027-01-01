"""Read-only replay of archived unnumbered openings without a display amount.

Never supply payment, team or service inputs. Three notices expose no
choice. Keep these distinct from a confirmed or declined prompt.
"""
import argparse
from collections import Counter
from pathlib import Path

from tools import stoneage_quest_request_debit_exceptions as exceptions
from tools import stoneage_quest_request_grant_operands as operands
from tools import stoneage_quest_request_minus_openings as openings
from tools import stoneage_quest_request_minus_positions as positions
from tools import stoneage_quest_request_minus_other_evidence as other
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_probe import compact, digest, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize

PIN = "2326c2b9cbdcaafc51da302289ab7c6f805165e37e76f2e499a6f58a53885bf0"
EXCLUDED = (0, 2, 4, 6, 8, 334, 335, 336)
NOTICES = (210, 211, 212)


def currency_controls(selected):
    """Cross-check separate currency declarations before any final answer."""
    tables = operands._load(operands.NAME, operands.BLOB)["files"]
    blocks = frozen_catalogue()["source_event_blocks"]
    lines = {}
    for script in tables:
        for block in script[5]:
            fields = block["ordered_other_control_fields"]
            lines[script[0], block["type_line"]] = [r[:3] for r in fields if r[1] in ("DelStone", "GetStone")]
    hits = {}
    for i, (ref, _, _, _) in selected.items():
        block = blocks[ref["catalogue_index"]]
        key = (ref["script"], block["source_type_line"])
        if lines.get(key):
            hits[i] = lines[key]
    require(hits == {321:[[13, "DelStone", "50"]]}, "different currency declaration")
    return hits


def targets():
    data = openings.collect()
    keys = openings._keys(openings._targets())
    vectors = list(openings._cases(keys, data["inputs"]))
    base = positions.report()["entries"]
    remaining = {r["index"]: r for r in other.report()["entries"] if r["family"] == "other"}
    blocks = frozen_catalogue()["source_event_blocks"]
    selected, displayed, pins = {}, [], []
    for r in sorted(base, key=lambda v:v["index"]):
        i = r["index"]
        if r["category"] != "prior_exchange" and i not in remaining:
            continue
        if r["display"]:
            displayed.append(i)
            continue
        key, tag, actor, keyword = vectors[i]
        scan = data["scans"][i]
        block = blocks[r["catalogue_index"]]
        require(key == (r["script"], r["ordinal"], r["group"]) and r["status"] == "selected"
                and tag == "standard" and keyword == r["keyword"] and r["before"] == openings._post(actor)
                and scan == [scan[0], r["group"], r["header"], []] and scan[0][-1] == r["ordinal"]
                and r["trace"] == digest(scan) and r["selected_number"] == -1,
                "different ordinary input")
        require(block["raw_type"] == "ACCEPT" and block["event_number"] == -1
                and not set(block["source_operations"]).intersection(
                    ("GetStone", "GetPet", "DelPet", "GetRandItem", "NpcWarp"))
                and "PET" not in block["condition_keywords"]
                and r["section"] == block[positions.SECTION], "unreviewed service")
        earlier = remaining[i]["result"] if i in remaining else "comparison_only"
        selected[i] = (r, actor, scan, earlier)
        pins.append([i, key, r["before"], scan])
    require(len(remaining) == 72 and len(selected) == 124 and tuple(displayed) == EXCLUDED
            and tuple(i for i, (r, *_) in selected.items() if r["header"] == [0, 1, 231]) == NOTICES
            and digest(pins) == PIN, "changed opening population")
    currency_controls(selected)
    return selected, data


def _trial(probe, script, target, option, word):
    ref, actor, scan, _ = target
    probe.word = word
    probe.display = None
    require(bool(word) == ref["keyword"], "wrong keyword scope")
    if ref["index"] == 321 and option == 4:
        # The separate charge line is absent from the section operation counts.
        # Stop before the final response. Never infer the debit from its text.
        opening, bag, work = probe.stage(script, *probe.start(actor))
        require(opening["header"] == scan[2] == [0, 12, 235]
                and opening["checks"] == scan[0]*2 and openings._selected(opening) == ref["physical_selected"]
                and not opening["ops"] and opening["state"] == ref["before"], "different charge offer")
        page, _, _ = probe.stage(script, bag, work, opening["header"], 4)
        require(page["header"] in ([0, 1, 430], [0, 32, 430]) and page["state"] == ref["before"]
                and not page["ops"] and probe.gold == probe.fixture_gold, "different charge preview")
        return dict(stop="before_charge_response", header=page["header"], reply=4,
                    source_line=13, declared=50, initial=probe.fixture_gold)
    trace, _, _ = talk(probe, script, *probe.start(actor), option=option)
    row = compact(trace, reads="pages")
    phases = trace["phases"]
    first = phases[0]
    checks, group, header, display = scan
    expected = ([-1]*(len(checks)-1) + [group])*2
    require(first["checks"] == checks*2 and first["returns"]["ExChangeManEventCheck"] == expected
            and first["header"] == header and first["prices"] == display == []
            and not first["ops"] and first["state"] == ref["before"]
            and row["selected"][0] == ref["physical_selected"] and row["stop"] == "return"
            and phases[-1]["header"] is None and probe.gold == probe.fixture_gold, "wrong scan or stop")
    if ref["index"] in NOTICES:
        require(row["headers"] == [[1, 231]] and row["replies"] == [1], "different notice")
    else:
        require(row["headers"].count([12, 235]) == 1
                and row["replies"][row["headers"].index([12, 235])] == option, "missing choice")
    if option == 8 or ref["index"] in NOTICES:
        require(row["post"] == ref["before"] and not any(row[k] for k in
                ("changes", "cleared", "requested", "inserted")), "unexpected acknowledgement effect")
    return [row["selected"], row["headers"], row["replies"], row["changes"], row["cleared"],
            row["requested"], row["inserted"], row["post"], digest(row["read_pages"])]


def verify(root):
    rows, data = targets()
    table = openings._targets()
    raw, scripts = sources(root, (p for p, _ in table))
    inputs, words = openings._read(scripts, table)
    require(serialize(inputs) == serialize(data["inputs"]), "wrong original conditions")
    flags = {n for _, now, end, _ in inputs for n in now + end}
    allowed = frozenset(flags | {9, 12, 18, 37, 38, 105, 123, 160, 173, 177, 180})
    names = symbols(raw)
    records, failed = [], []
    for i, target in rows.items():
        ref, _, scan, earlier = target
        probe = openings.OpeningProbe(raw, names)
        probe.allowed_flags = allowed
        if i == 277:
            require((ref["script"], ref["ordinal"]) == (exceptions.KING, 1), "different flag control")
            # Only the existing KING inputs include these additional reviewed flags.
            probe.allowed_flags = frozenset((4, 69, 70, 71, 122, 123))
        word = words[ref["script"], ref["ordinal"]] if ref["keyword"] else b""
        print("ORDINARY case", i, flush=True)

        def trial():
            options = (4,) if i in NOTICES else (4, 8)
            return [_trial(probe, scripts[ref["script"]], target, option, word) for option in options]

        try:
            observed = trial()
            require(serialize(observed) == serialize(trial()), "different repeated result")
        except ValueError as exc:
            # Fail the batch after checking unrelated cases with fresh observers.
            # Do not emit private strings, arguments or diagnostic addresses.
            reasons = ("unexpected nonnumeric operand", "unreviewed task flag", "wallet effect",
                       "unreviewed boundary", "unknown task window", "missing choice",
                       "wrong scan or stop", "unexpected early mutation", "different repeated result",
                       "unexpected acknowledgement effect", "different notice")
            reason = str(exc) if str(exc) in reasons else "unverified"
            failed.append(i)
            print("ORDINARY unresolved", i, reason, flush=True)
            continue
        row = [i, digest([ref, scan, earlier]), *observed]
        records.append(row)
        print("ORDINARY_REPLY " + serialize(row), flush=True)
    require(not failed and len(records) == len(rows), f"unverified ordinary positions {failed}")
    return dict(schema="stoneage.quest.ordinary-replies.r1", inputs=PIN, openings=openings.BLOB,
                earlier=dict(Counter(r[-1] for r in rows.values())), repeat=2, rows=len(records),
                sha256=digest(records), service_return=False, gameplay=False, player_write=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    print("ORDINARY_SUMMARY " + serialize(verify(parser.parse_args().root)))
