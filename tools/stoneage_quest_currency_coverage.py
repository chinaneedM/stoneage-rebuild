"""Compare PC currency declarations, initial offers and isolated balance writes."""
import argparse
from collections import Counter
from hashlib import sha256

from tools import stoneage_quest_current_coverage as current
from tools import stoneage_quest_quiz_admission_ticket as quiz
from tools import stoneage_quest_request_garuna_cost_inputs as costs
from tools import stoneage_quest_request_minus_ticket_checks as tickets
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-STAGE-A-OFFLINE-WORLD-CONTENT-22-QUEST-CURRENCY-SOURCE-R1.json"
PIN = "bd75399f750990a8cc11cf2909f5dac85d91566b"
QUIZ = "STONEAGE-QUEST-QUIZ-EXTERNAL-TICKET-CALLBACKS-20261231.json"
QUIZ_PIN = "95b517e2d9fa332aab523f44ee5d264582cd3c75"


def _source(doc, blocks, coverage):
    lines = {(b["script_path"], b["source_type_line"]): (i, b) for i, b in enumerate(blocks)}
    view = {(b["script"], b["ordinal"]): b for b in coverage}
    require(len(lines) == len(blocks) == 1349 and len(view) == len(coverage) == 575, "ambiguous owner")
    credits = {k for k, (_, b) in lines.items() if "GetStone" in b["source_operations"]}
    rows = {}
    for i, src in enumerate(doc["source_scripts"]):
        path = src["path"]
        for j, r in enumerate(src["branches"]):
            line, op, literal = r["currency_line"], r["directive"], r["literal"]
            key = path, r["type_line"]
            fields = r["ordered_control_fields"]
            kind, = [f for f in fields if f["key"] == "TYPE"]
            number, = [f for f in fields if f["key"] == "EventNo"]
            fee, = [f for f in fields if f["key"] == op]
            require(key not in rows and fee == dict(line=line, key=op, value=literal,
                    source_line_sha256=r["source_line_sha256"]) and kind["line"] == key[1]
                    and kind["value"] == r["type_literal"] and number["line"] == r["scope_first_line"]
                    and number["line"] < key[1] < line < r["scope_last_line"] and r["source_EventEnd_found"],
                    "wrong order or ambiguous directive")
            amount = r["amount"]
            fixed, factor = amount.get("integer"), amount.get("level_multiplier_literal")
            require((type(fixed) is int and factor is None and literal == str(fixed))
                    or (type(factor) is int and fixed is None and literal == f"LV*{factor}" and op == "DelStone"),
                    "amount differs from literal")
            row = rows[key] = dict(script=path, script_sha256=src["source_sha256"], type_line=key[1],
                source=[i, j], trace=digest(r), line=line, role=kind["value"], number=int(number["value"]),
                directive=op, literal=literal, fixed=fixed, multiplier=factor, ordinal=None, section=None,
                catalogue_index=None, groups=[], opening=None, trials=[])
            require(r["previous_QUEST01_block_present"] == (key in lines), "catalogue membership changed")
            if key not in lines:
                require(op == "DelStone" and row["role"] == "REQUEST" and not r["previous_QUEST01_currency_field_count"],
                        "unexpected unmatched directive")
                continue
            idx, b = lines[key]
            owner = view[path, b["script_block_ordinal"]]
            declared = b["source_operations"].get(op, 0)
            require(b["source_file_sha"] == src["source_sha256"] and b["source_eventno_line"] == number["line"]
                    and owner["role"] == b["raw_type"] == row["role"] and b["source_End_found"] and owner["closed"]
                    and owner["number"] == b["event_number"] == row["number"]
                    and owner["section"] == b[tickets.positions.SECTION]
                    and sha256(r["event_predicate_literal"].encode()).hexdigest()
                    == b["condition_expression_decoded_cp950_UTF8_sha256"]
                    and declared == r["previous_QUEST01_currency_field_count"] == int(op == "GetStone"),
                    "changed file, condition, section or amount coverage")
            if op == "GetStone":
                require(b["item_numeric_refs"][op] == [fixed], "different credit")
                credits.remove(key)
            row.update(ordinal=owner["ordinal"], section=owner["section"], catalogue_index=idx,
                       groups=[[g["group"], g["status"]] for g in owner["groups"]])
    require(not credits and len(rows) == 115, "unaccounted declaration")
    return list(rows.values())


def _openings(targets, scans, preview):
    for s in scans:
        key = s["script"], s["ordinal"]
        if key not in targets:
            continue
        row = targets[key]
        require(row["opening"] is None and row["role"] == "ACCEPT" and s["status"] == "selected"
                and s["section"] == s["selected_section"] == row["section"]
                and s["physical_selected"] == [key[1], 1] and s["group"] == 1, "wrong initial selection")
        level = s["before"][3]
        if row["multiplier"] is not None:
            require(s["display"] == [level * row["multiplier"]], "different initial display")
        else:
            require(s["index"] == preview["index"] == 321 and s["section"] == preview["section"]
                    and s["before"] == preview["before"] and not s["display"] and preview["effects"] is None
                    and preview["status"] == "charge_preview" and preview["responses"][0]["declared"] == row["fixed"]
                    and preview["responses"][0]["source_line"] == row["line"], "wrong held preview")
        row["opening"] = dict(index=s["index"], trace=s["trace"], level=level, display=s["display"])
    require(sum(bool(r["opening"]) for r in targets.values()) == 9, "missing opening")


def _trial(row, pool, address, trace, before, after, writes, inserted, *, level=None, quotes=(), switched=False):
    # Use the supplied balance immediately before the callback, including any explicit replacement.
    price = row["fixed"] if row["fixed"] is not None else row["multiplier"] * level
    require(type(before) is int and type(after) is int and (not writes or type(writes[0]) is int)
            and (writes == [after] and before-after == price > 0 and quotes and quotes[-1] == price
                 or writes == [] and before == after and not inserted), "inconsistent debit")
    row["trials"].append(dict(pool=pool, address=address, trace=trace, before=before, after=after, level=level,
        quotes=list(quotes), charge=price if writes else None, inserted=inserted, switched=switched))


def _join(targets, garuna, chat, external):
    for r in garuna:
        if r["role"] != "REQUEST":
            require(not r["writes"], "charge outside selected request")
            continue
        row = targets[r["script"], r["ordinal"]]
        require(row["section"] == r["section"] == r["target_section"] and row["fixed"] == r["price"],
                "wrong request section")
        _trial(row, "request", r["position"], r["trace"], r["gold_before"], r["gold_after"],
               r["writes"], r["inserted"], quotes=r["prices"])
    for op in chat:
        for r in op["witnesses"] + op["repeated"] + op["other_starts"]:
            # Re-selection may move to a free section, or from a free opening into a fee section.
            if not r["ends_at_target"]:
                require(not r["writes"], "unassigned ticket charge")
                continue
            row = targets.get((op["script"], op["ordinal"]))
            if not row:
                require(not r["writes"], "unmatched ticket charge")
                continue
            require(row["section"] == r["final_section"] == op["section"]
                    and row["opening"]["index"] == op["index"], "different selected ticket")
            _trial(row, "ticket", r["position"], r["trace"], r["supplied_gold"], r["gold"],
                   r["writes"], r["inserted"], level=r["supplied_level"], quotes=r["prices"],
                   switched=not r["starts_at_target"])
    q = external["observation"]
    require(external["workflow_conclusion"] == "success" and q["verified"] and quiz.verify(q["rows"]),
            "unverified quiz result")
    sections = {(s["script"], s["ordinal"]):s for s in q["scope"]["sections"]}
    for i, record in enumerate(q["rows"]):
        c, phases = record["case"], record["observation"]["phases"]
        key = c["path"], phases[0]["selected"][0]
        if key not in targets:
            require(not any(p["writes"] for p in phases), "unassigned quiz charge")
            continue
        row, src = targets[key], sections[key]
        quote = c["level"] * row["multiplier"]
        require(src["source_sha256"] == row["script_sha256"] and src["multiplier"] == row["multiplier"]
                and src["type"] == row["role"] and phases[0]["prices"] == [quote], "wrong quiz source")
        # A declined purchase has no final-response phase.
        final = phases[1 if c["decline"] else 2]
        _trial(row, "quiz", ["observation", "rows", i], digest(record),
               final["gold_before"], final["gold_after"], final["writes"], final["inserted"],
               level=c["level"], quotes=[v for p in phases for v in p["prices"]])


def summary(rows):
    trials = [t for r in rows for t in r["trials"]]
    require(len({(t["pool"], tuple(t["address"])) for t in trials}) == len(trials), "repeated trial address")
    pools = {}
    for k in ("ticket", "quiz", "request"):
        cases = [t for t in trials if t["pool"] == k]
        paid = [t for t in cases if t["charge"] is not None]
        pools[k] = dict(samples=len(cases), writes=len(paid), no_insertion=sum(not t["inserted"] for t in paid),
                        to_zero=sum(t["after"] == 0 for t in paid),
                        switched=sum(t["switched"] for t in paid),
                        repriced=sum(len(set(t["quotes"])) > 1 for t in paid))
    return dict(declarations=len(rows), directives=dict(Counter(r["directive"] for r in rows)),
                unmatched=[r["script"] for r in rows if r["section"] is None],
                openings=sum(bool(r["opening"]) for r in rows),
                with_display=sum(bool(r["opening"] and r["opening"]["display"]) for r in rows),
                with_write=sum(any(t["charge"] is not None for t in r["trials"]) for r in rows),
                without_trials=[r["script"] for r in rows if r["section"] and r["directive"] == "DelStone"
                                and not r["trials"]], pools=pools,
                credit_groups=dict(Counter(status for r in rows if r["directive"] == "GetStone"
                                           for _, status in r["groups"])))


def report():
    view = current.report()
    rows = _source(_load(NAME, PIN), frozen_catalogue()["source_event_blocks"], view["entries"])
    targets = {(r["script"], r["ordinal"]):r for r in rows if r["section"] and r["directive"] == "DelStone"}
    require(len(targets) == 14, "unexpected debit coverage")
    scans, garuna, chat = tickets.positions.report(), costs.report(), tickets.report()
    hold, = [r for r in current.ordinary.report()["entries"] if r["index"] == 321]
    _openings(targets, scans["entries"], hold)
    _join(targets, garuna["entries"], chat["entries"], _load(QUIZ, QUIZ_PIN))
    return dict(schema="stoneage.quest.currency-coverage.r1", entries=rows, sha256=digest(rows), summary=summary(rows),
                sources=dict(currency=PIN, coverage=view["sha256"], scans=scans["sha256"],
                             request=garuna["sha256"], ticket=chat["sha256"], quiz=QUIZ_PIN),
                limits=dict(credit_inferred=False, opening_is_payment=False, player_write=False,
                            identical_inputs_assumed=False, live_wallet=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--script")
    args = parser.parse_args()
    doc = report()
    entries = doc.pop("entries")
    if args.script is not None:
        selected = [r for r in entries if r["script"] == args.script]
        if not selected:
            parser.error("no currency declaration for this script")
        doc.update(scope_sha256=doc["sha256"], entries=selected, sha256=digest(selected), summary=summary(selected))
    print(serialize(doc))
