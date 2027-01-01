"""Isolated checks of the archived level-one GetStone offers. No player data."""
import argparse
from dataclasses import replace
from pathlib import Path

from tools import stoneage_quest_request_minus_credits as credits
from tools import stoneage_quest_request_minus_openings as openings
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_probe import RequestProbe, compact, digest, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize

PIN = "11da159ec297473fbfa673ee41c022aa475d71aa12906d4acf5e75fc2de7571c"


def targets():
    data = openings.collect()
    source = openings._targets()
    vectors = list(openings._cases(openings._keys(source), data["inputs"]))
    blocks = frozen_catalogue()["source_event_blocks"]
    selected, pins = {}, []
    for row in sorted(credits.report()["entries"], key=lambda x:x["index"]):
        i = row["index"]
        key, tag, actor, word = vectors[i]
        scan = data["scans"][i]
        b = blocks[row["catalogue_index"]]
        amount = row["getstone"]
        require(i not in selected and tag == "standard" and not word and not row["keyword"]
                and key == (row["script"], row["ordinal"], row["group"])
                and scan == [scan[0], key[2], [0,12,235], []] and row["trace"] == digest(scan)
                and row["physical_selected"] == [scan[0][-1], key[2]]
                and openings.roster._logical(key[0], row["physical_selected"]) == list(key[1:])
                and row["before"] == openings._post(actor) and row["before"][1:] == [[], [], 1, 20]
                and row["fixture_gold"] == 99, "different initial input")
        require(row["section"] == b[credits.positions.SECTION] and b["raw_type"] == "ACCEPT"
                and b["event_number"] == -1 and b["item_numeric_refs"]["GetStone"] == [amount]
                and type(amount) is int and 0 < amount <= 50000
                and set(b["source_operations"]) <= {"EVENT","EventNo","TYPE","DelItem","GetItem","GetStone"}
                and "PET" not in b["condition_keywords"], "different credit source")
        selected[i] = row, actor, scan
        pins.append([i, key, row["before"], scan, amount])
    require(len(selected) == 87 and digest(pins) == PIN, "different offer set")
    return selected, source, data


class CreditCheck(RequestProbe):
    """Permit one numeric credit only on the final answer of the selected offer."""

    def stage(self, script, bag, work, header=None, reply=None, fault=None):
        before, balance = self.state(bag), self.gold
        row, post, work = self.step(script, bag, work, header, reply, fault)
        require(row["stop"] == "return", "callback stopped")
        if header != [0,1,430] or reply != 1:
            require(not any((self.ops, row["writes"], row["cleared"], row["inserted"], row["requested"]))
                    and self.gold == balance and self.state(post) == before, "early change")
        require(self.gold in (self.fixture_gold, self.fixture_gold+self.display)
                and row["writes"] in ([], [self.fixture_gold+self.display])
                and all(v == self.display for v in row["prices"]), "unmatched balance")
        row.update(ops=self.ops, state=self.state(post), balance=self.gold)
        return row, post, work


def measure(probe, script, target, option):
    ref, actor, scan = target
    probe.display = ref["getstone"]
    probe.display_numbers = (probe.display,)
    trace, _, _ = talk(probe, script, *probe.start(actor), option=option)
    phases = trace["phases"]
    first = phases[0]
    row = compact(trace)
    require(first["header"] == scan[2] and first["checks"] == scan[0]*2 and first["prices"] == []
            and first["returns"]["ExChangeManEventCheck"] == ([-1]*(len(scan[0])-1)+[scan[1]])*2
            and first["state"] == ref["before"] and row["selected"][0] == ref["physical_selected"]
            and row["replies"][0] == option and phases[-1]["header"] is None, "other opening")
    writes = [v for phase in phases for v in phase["writes"]]
    require(writes in ([], [99+ref["getstone"]]) and probe.gold == (writes or [99])[0],
            "unreconciled writes")
    if option == 8:
        require(not writes and not row["changes"] and row["post"] == ref["before"]
                and row["headers"] == [[12,235]], "decline changed input")
    row["balances"] = [[p["prices"],p["writes"],p["balance"]] for p in phases]
    return row


def contrasts(entries):
    # Only append into an empty slot. 163 already occupies all fifteen.
    require(len(entries[163][1].ids) == 15, "different full inventory")
    for i in (14, *range(164,177)):
        ref, actor, scan = entries[i]
        item = 20025 if i == 14 else 2467
        terms = dict(ref["debit"]["terms"])
        if i == 14:
            require(terms[item] == 2 and actor.ids.count(item) == 1, "different explicit shortfall")
        else:
            require((item not in terms) == (i == 165) and item not in actor.ids
                    and terms.get(item) is None, "different omitted operand")
        changed = replace(actor, ids=(*actor.ids, item))
        require(len(changed.ids) <= 15, "contrast outside bag")
        yield i, item, (dict(ref, before=openings._post(changed)), changed, scan)


def verify(root):
    entries, source, data = targets()
    raw, scripts = sources(root, (path for path, _ in source))
    inputs, _ = openings._read(scripts, source)
    require(serialize(inputs) == serialize(data["inputs"]), "different source conditions")
    allowed = {v for _, now, end, _ in inputs for v in now+end} | {9,12,18,37,38,105,123,160,173,177,180}
    names = symbols(raw)
    records, failed = [], []
    controls = []
    cases = [(i, None, target) for i, target in entries.items()] + list(contrasts(entries))
    for i, item, target in cases:
        ref, _, scan = target
        def attempt():
            probe = CreditCheck(raw, names)
            probe.allowed_flags = frozenset(allowed)
            return [measure(probe, scripts[ref["script"]], target, option) for option in (4, 8)]
        try:
            pair = attempt()
            require(serialize(pair) == serialize(attempt()), "different repeat")
        except ValueError as exc:
            safe = {"unexpected numeric display", "unrecognized display number", "callback stopped",
                    "early change", "unmatched balance", "other opening", "unreconciled writes",
                    "decline changed input", "different repeat", "unreviewed task flag",
                    "unexpected nonnumeric operand", "unknown display format", "unknown task window"}
            print("CREDIT_UNRESOLVED", i, item, str(exc) if str(exc) in safe else "unverified", flush=True)
            failed.append([i, item])
            continue
        record = [i, digest([ref["section"], ref["before"], scan, ref["getstone"]]), *pair]
        if item is None:
            print("CREDIT_REPLY " + serialize(record), flush=True)
            records.append(record)
        else:
            control = [item, *record]
            print("CREDIT_CONTROL " + serialize(control), flush=True)
            controls.append(control)
    require(not failed, f"unverified credit inputs {failed}")
    return dict(schema="stoneage.quest.credit-inputs.r1", inputs=PIN, openings=openings.BLOB,
                repeat=2, rows=len(records), sha256=digest(records), controls=len(controls),
                controls_sha256=digest(controls), player_write=False, live_wallet=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    print("CREDIT_SUMMARY " + serialize(verify(parser.parse_args().root)))
