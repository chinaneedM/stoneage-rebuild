"""Deduplicate controlled MESSAGE inputs across long condition lists before acknowledging."""
import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from tools import stoneage_quest_request_message_long as previous
from tools import stoneage_quest_station_message_replies as ordinary
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_probe import digest, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize


def targets():
    doc, entries = previous.collect()
    _, table = previous.index.collect()
    vectors = list(previous._vectors(previous._targets(table),doc["supplement"]))
    addresses = previous._unique(vectors)
    scans = previous._expand(doc)
    blocks = {(b["script_path"],b["script_block_ordinal"]):b for b in frozen_catalogue()["source_event_blocks"]}
    indices = {key:i for i,key in enumerate(addresses)}
    owners = defaultdict(list)
    for k,((p,i,j,state,_),r) in enumerate(zip(vectors,entries,strict=True)):
        idx = indices[p,state]
        raw = scans[idx]
        require((p,i,j) == (r["script"],r["ordinal"],r["group"])
                and r["selected"] == [raw[0][-1],raw[1][-1]]
                and r["header"] == raw[2] == [0,4,231] and raw[3:] == ["return",None]
                and ((r["status"]=="selected") == (r["selected"]==[i,j])),
                "unbound long message input")
        owners[idx].append(k)
    cases = {}
    for idx,(p,state) in enumerate(addresses):
        raw = scans[idx]
        selection = [raw[0][-1],raw[1][-1]]
        block = blocks[p,selection[0]]
        require(block["raw_type"]=="MESSAGE" and owners[idx], "different selected type")
        ref = dict(script=p,section=block["source_section_decoded_cp950_normalized_UTF8_sha256"],
                   selected=selection,positions=owners[idx],header=raw[2])
        cases[idx] = ref,state,raw
    require(len(cases)==722 and sum(len(r["positions"]) for r,_,_ in cases.values())==786,
            "unverified overlap count")
    return cases


def _batch(job):
    raw,script,cases = job
    probe = previous.index.debits._Opening(raw,symbols(raw))
    result = []
    for i,target in cases:
        ref,state,scan = target

        def trial():
            trace, _, _ = talk(probe,script,*probe.start(state))
            require(probe.gold==probe.fixture_gold, "balance changed")
            return ordinary._flow(target,trace["phases"])

        try:
            actions = trial()
            require(actions==[4] and trial()==actions, "wrong reply")
        except ValueError:
            raise ValueError(f"unverified long message {i}") from None
        result.append([i,actions,digest([ref,previous._post(state),scan,actions])])
    return result


def verify(root):
    cases = targets()
    raw,scripts = sources(root,(ref["script"] for ref,*_ in cases.values()))
    grouped = defaultdict(list)
    for i,target in cases.items():
        grouped[target[0]["script"]].append((i,target))
    jobs = [(raw,scripts[path],entries) for path,entries in grouped.items()]
    with ProcessPoolExecutor(max_workers=4) as pool:
        records = sorted(row for batch in pool.map(_batch,jobs) for row in batch)
    require([r[0] for r in records]==list(cases), "missing observation")
    for row in records:
        print("LONG_MESSAGE_REPLY "+serialize(row))
    return dict(schema="stoneage.quest.long-message-replies.r1",base=previous.BLOB,rows=len(records),
                repeat=2,sha256=digest(records),service_return=False,player_write=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",required=True,type=Path)
    print("LONG_MESSAGE_SUMMARY "+serialize(verify(parser.parse_args().root)))
