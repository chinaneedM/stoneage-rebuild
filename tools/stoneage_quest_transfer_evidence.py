"""Compare item callbacks before a transfer without inferring its destination or a post-state."""
from collections import Counter
from copy import deepcopy
import argparse

from tools import stoneage_quest_currency_returns as previous
from tools import stoneage_quest_station_transfer_inputs as inputs
from tools import stoneage_quest_request_debit_operands as debit
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-TRANSFER-PREFIXES-20270101.json"
PIN = "3b05342c234a70555639f6022e1168ae2cac29d6"
FAULTS = ("ordinary", "factory", "insert")


def _inventory(before, block, selection, sample, fault):
    require(set(sample) == {"selected","stop","ops","cleared","requested","inserted"}
            and sample["stop"] == inputs.SERVICE and sample["selected"] == [selection,selection],
            "wrong selection or unsupported post-service data")
    slots = before[0]
    refs = block["item_numeric_refs"]
    declared = refs.get("DelItem",[])
    # Listed operands can remain present. Derive free slots from recorded calls only.
    bag = dict(slots)
    cleared = sample["cleared"]
    require(len(bag) == len(slots) and len(cleared) == len(set(cleared))
            and all(type(slot) is int and slot in bag and bag[slot] in declared for slot in cleared)
            and sample["requested"] == refs["GetItem"], "different pre-service removal")
    removed = [[slot,bag[slot]] for slot in cleared]
    held = {s for s,_ in slots} - set(sample["cleared"])
    free = next(s for s in range(5,20) if s not in held)
    expected = [["remove"]]*len(removed) + [["create"]]
    if fault != "factory":
        expected.append(["insert"])
    inserted = [free] if fault == "ordinary" else []
    require(sample["ops"] == expected and sample["inserted"] == inserted, "different callback order or slot")
    return dict(removed=removed, added=[[s,refs["GetItem"][0]] for s in inserted],
                reused=free in sample["cleared"] and bool(inserted), trace=digest(sample))


def _bind(receipt, targets, blocks):
    records = receipt["records"]
    require(receipt["schema"] == "stoneage.quest.transfer-inputs.r1" and receipt["inputs"] == inputs.PIN
            and receipt["openings"] == inputs.openings.BLOB and receipt["repeat"] == 2
            and receipt["rows"] == len(records) == 69 and receipt["sha256"] == digest(records)
            and [r[0] for r in records] == sorted(targets)
            and all(receipt[k] is False for k in ("service_return","destination_observed","player_write")),
            "different transfer receipt")
    terms = debit.by_section()
    entries = []
    for i, identity, *samples in records:
        ref, _, scan, old = targets[i]
        block = blocks[ref["catalogue_index"]]
        require(identity == digest([ref["section"],ref["before"],scan,old])
                and ref["section"] == block[inputs.declarations.positions.SECTION]
                and ref["declared_items"] == block["item_numeric_refs"]["GetItem"],
                "changed opening input")
        results = {tag:_inventory(ref["before"], block, ref["physical_selected"], sample, tag)
                   for tag,sample in zip(FAULTS,samples,strict=True)}
        spec = terms.get((ref["script"], ref["ordinal"]))
        require(bool(spec) == ("DelItem" in block["source_operations"]) and
                (not spec or spec["section"] == ref["section"]), "different debit address")
        form = spec["form"] if spec else "absent"
        require(all(v["removed"] == results["ordinary"]["removed"] for v in results.values()),
                "different removal in failure control")
        entries.append(dict(index=i, debit_form=form, terms=spec["terms"] if spec else [], script=ref["script"], ordinal=ref["ordinal"], section=ref["section"],
            group=ref["group"], prior="service_stop" if old == "stopped" else old,
            before=ref["before"], stop=inputs.SERVICE, requested=ref["declared_items"], results=results))
    require(receipt["prior"] == dict(Counter(t[-1] for t in targets.values())), "prior status differs")
    return entries


def _coverage(before, entries):
    result = deepcopy(before)
    owners = {(r["script"],r["ordinal"]):r for r in result if r["role"] == "ACCEPT" and r["number"] == -1}
    for r in entries:
        owner = owners[r["script"],r["ordinal"]]
        group, = [g for g in owner["groups"] if g["group"] == r["group"]]
        require(owner["section"] == r["section"] and group["status"] == r["prior"]
                and "transfer" not in group and "settlement" not in group, "unbound or duplicate transfer")
        group.update(status="service_stop", transfer=dict(index=r["index"], trace=digest(r)))
    return result


def _summary(entries):
    normal = [r["results"]["ordinary"] for r in entries]
    return dict(groups=len(entries), scripts=len({r["script"] for r in entries}),
                sections=len({(r["script"],r["ordinal"]) for r in entries}),
                prior=dict(Counter(r["prior"] for r in entries)),
                by_form=dict(Counter(r["debit_form"] for r in entries)),
                cleared=sum(len(e["removed"]) for e in normal), reused=sum(e["reused"] for e in normal),
                added=sum(len(e["added"]) for e in normal),
                slots=dict(Counter(str(s) for e in normal for s,_ in e["added"])),
                failure_samples=sum(len(e["results"])-1 for e in entries),
                with_prior_stop=[e["index"] for e in entries if e["prior"] == "service_stop"])


def report():
    base = previous.report()
    entries = _bind(_load(NAME,PIN), inputs.targets()[0], frozen_catalogue()["source_event_blocks"])
    coverage = _coverage(base["entries"],entries)
    require(base["coverage_sha256"] == digest(base["entries"]), "altered coverage")
    return dict(schema="stoneage.quest.transfer-evidence.r1", sources=dict(prior=base["coverage_sha256"], receipt=PIN),
                entries=entries, sha256=digest(entries), summary=_summary(entries),
                coverage=previous.baseline.current.summary(coverage), coverage_sha256=digest(coverage), groups=coverage,
                limits=dict(final_state=False, service_return=False, destination_inferred=False, player_write=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scan",type=int)
    args=parser.parse_args()
    doc=report()
    out={k:v for k,v in doc.items() if k not in ("entries","groups")}
    if args.scan is not None:
        out["entry"]=next((r for r in doc["entries"] if r["index"]==args.scan),None)
        if out["entry"] is None:
            parser.error("no transfer at this position")
    print(serialize(out))
