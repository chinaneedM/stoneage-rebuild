"""Replay original offers up to the transfer service. Do not supply a return."""
import argparse
from collections import Counter
from pathlib import Path

from tools import stoneage_quest_request_debit_exceptions as controls
from tools import stoneage_quest_request_minus_openings as openings
from tools import stoneage_quest_request_minus_other_evidence as earlier
from tools import stoneage_quest_request_minus_warp_checks as declarations
from tools import stoneage_quest_request_poru as confirmation
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_probe import RequestProbe, digest, sources, symbols
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_ruri import SERVICE

PIN = "a50b73a32ed1505acb550827e070a0cf63dc6c1961c3d158b8763fe72dddb7e3"


def targets():
    manifest = openings.collect()
    approved = openings._targets()
    cases = list(openings._cases(openings._keys(approved), manifest["inputs"]))
    blocks = frozen_catalogue()["source_event_blocks"]
    old = {r["index"]:r for r in earlier.report()["entries"] if r["family"] == "NpcWarp"}
    pins, result = [], {}
    for r in sorted(declarations.report()["entries"], key=lambda x:x["index"]):
        i = r["index"]
        key, tag, actor, word = cases[i]
        ref = old.pop(i)
        scan = manifest["scans"][i]
        b = blocks[r["catalogue_index"]]
        require(key == (r["script"],r["ordinal"],r["group"]) and tag == "standard" and not word
                and scan == [scan[0], key[2], [0,12,235], []]
                and r["selected"] == [scan[0][-1],scan[1]] == r["physical_selected"]
                and digest(scan) == ref["trace"] == r["trace"] and r["fixture_gold"] == 99
                and ref["before"] == r["before"] == openings._post(actor)
                and ref["section"] == r["section"] == b[declarations.positions.SECTION], "different opening")
        require(set(b["source_operations"]) <= {"EVENT","TYPE","EventNo","DelItem","GetItem","NpcWarp"}
                and b["source_operations"]["NpcWarp"] == 1 and "PET" not in b["condition_keywords"]
                and b["item_numeric_refs"]["GetItem"] == r["declared_items"], "different transfer scope")
        pins.append([i,key,r["before"],scan,r["declared_items"]])
        result[i] = r, actor, scan, ref["result"]
    require(not old and len(result) == 69 and digest(pins) == PIN, "transfer inputs changed")
    return result, approved, manifest


class OfferCheck(RequestProbe):
    """Retain only the exact numeric opening selection from each existing test."""
    def stage(self, script, bag, work, header=None, reply=None, fault=None):
        row, post, work = super().stage(script, bag, work, header, reply, fault)
        if header is None:
            checks, group, offer, prices = self.scan
            require(row["checks"] == checks*2 and row["header"] == offer and row["prices"] == prices
                    and row["returns"]["ExChangeManEventCheck"] == ([-1]*(len(checks)-1)+[group])*2
                    and row["state"] == self.before, "changed first scan")
        return row, post, work


def _prefix(row, ref, fault):
    require(row["stop"] == SERVICE and "post" not in row and "again" not in row
            and row["selected"] == [ref["physical_selected"]]*2, "different stop")
    if fault is None:
        require(row["decline"] and row["headers"] == [ref["header"], [0,1,430]]
                and row["replies"] == [4,1], "different offered response")
    ops = row["calls" if fault is None else "ops"]
    require(row["requested"] == ref["declared_items"]
            and all(type(k) is int and k in dict(ref["before"][0]) for k in row["cleared"])
            and len(set(row["cleared"])) == len(row["cleared"])
            and all(type(k) is int and 5 <= k < 20 for k in row["inserted"]),
            "unbound pre-transfer inventory")
    return dict(ops=ops, **{k:row[k] for k in ("selected","stop","cleared","requested","inserted")})


def verify(root):
    targets_by_scan, approved, manifest = targets()
    raw, scripts = sources(root, (p for p, _ in approved))
    inputs, _ = openings._read(scripts, approved)
    require(serialize(inputs) == serialize(manifest["inputs"]), "different transfer conditions")
    allowed = {f for _, now, end, _ in inputs for f in now+end} | {9,12,18,37,38,105,123,160,173,177,180}
    names = symbols(raw)
    records, failed = [], []
    for i, (ref, actor, scan, old) in targets_by_scan.items():
        script = scripts[ref["script"]]

        def observe(fault):
            probe = OfferCheck(raw, names)
            probe.allowed_flags = frozenset(allowed)
            probe.before, probe.scan = ref["before"], scan
            if fault is None:
                row = confirmation._service(probe, script, *probe.start(actor))
            else:
                row = controls._observe(probe, script, actor, fault)
            return _prefix(row, ref, fault)

        def trial():
            return [observe(fault) for fault in (None, "factory", "insert")]

        try:
            observed = trial()
            require(serialize(observed) == serialize(trial()), "different repeat")
        except ValueError as exc:
            safe = {"different repeat", "different stop", "changed first scan", "different offered response",
                    "unbound pre-transfer inventory", "unclosed window", "auxiliary service no longer stops",
                    "unreviewed task flag", "auxiliary decision", "unexpected decision", "unreviewed boundary"}
            print("TRANSFER_UNRESOLVED", i, str(exc) if str(exc) in safe else "unverified", flush=True)
            failed.append(i)
            continue
        record = [i, digest([ref["section"],ref["before"],scan,old]), *observed]
        records.append(record)
        print("TRANSFER_PREFIX " + serialize(record), flush=True)
    require(not failed, f"unverified transfer inputs {failed}")
    return dict(schema="stoneage.quest.transfer-inputs.r1", inputs=PIN, openings=openings.BLOB, repeat=2,
                rows=len(records), sha256=digest(records), prior=dict(Counter(v[-1] for v in targets_by_scan.values())),
                service_return=False, destination_observed=False, player_write=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    print("TRANSFER_SUMMARY " + serialize(verify(parser.parse_args().root)))
