"""Numeric reply checks for ordinary MESSAGE inputs that selected their own window.

Do not follow redirected windows or supply replies to silent returns.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from tools import stoneage_quest_request_message_alternates as alternate
from tools import stoneage_quest_request_message_openings as ordinary
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_probe import digest, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize

BASE = "4f33a9e81ac996174de5bf230f6aa0950ec2a8ab2125f3dff66959385b6f1266"


def targets():
    catalogue, redirected = alternate._original()
    baseline = ordinary.collect()
    other, _ = alternate.collect()
    more = [(k,s) for k,tag,s in alternate._cases(redirected,other["supplements"]) if s is not None]
    vectors = ordinary._vectors(ordinary._keys(catalogue),baseline["inputs"])
    cases, silent, owners, pins = {}, [], set(), []
    for kind, inputs, data in (("base",vectors,baseline),("alternate",more,other)):
        for i, ((key,state),row) in enumerate(zip(inputs,ordinary.long._expand(data),strict=True)):
            ref = ordinary._entry(catalogue,key,state,row)
            if ref["status"] != "selected":
                continue
            require(key not in owners and ref["stop"] == "return" and ref["effect"] is None
                    and ref["selected"] == list(key[1:]), "unverified message ownership")
            owners.add(key)
            if ref["header"] is None:
                silent.append((kind,i))
                continue
            require(ref["header"] in ([0,4,231],[0,32,231]), "unreviewed window")
            if kind == "base":
                pins.append([i,key,baseline["inputs"][i],row])
            cases[kind,i] = ref, state, row
    require(digest(pins) == BASE and Counter(k for k,_ in cases) == {"base":948,"alternate":34}
            and Counter(k for k,_ in silent) == {"base":42,"alternate":13}
            and len(owners)==1037, "different visible or silent scope")
    return cases, silent


def _flow(target, phases):
    ref, state, original = target
    first = phases[0]
    before = ordinary._post(state)
    require([first["checks"],first["returns"]["ExChangeManEventCheck"],first["header"],first["stop"],None]
            == original and first["response"] is None, "changed opening")
    require(all(p["stop"] == "return" and p["state"] == before and not any(p[k] for k in
                ("ops","requested","inserted","cleared","retired","deletion_flags","prices","writes"))
                for p in phases), "unexpected message effect")
    headers = [p["header"] for p in phases]
    require(len(headers)>=2 and headers[-1] is None and headers[-2] in ([0,4,231],[0,1,231],[0,32,231])
            and all(h == [0,32,231] for h in headers[:-2])
            and [p["response"] for p in phases[1:]] == [h[1] for h in headers[:-1]], "unreviewed reply")
    for previous, current in zip(phases,phases[1:]):
        checks = current["checks"]
        values = current["returns"].get("ExChangeManEventCheck",[])
        if not checks and not values:
            continue
        require(previous["header"] == [0,32,231] and original[:2] == [[0],[1]]
                and len(checks) in (1,2) and checks == [0]*len(checks) and values == [1]*len(checks),
                "different page selection")
    return [h[1] for h in headers[:-1]]


def _batch(job):
    raw, script, cases = job
    probe = ordinary.roster._ReadOnlyProbe(raw,symbols(raw))
    probe.allowed_flags = ordinary.FLAGS
    probe.roster = ()
    records = []
    for (kind,i),target in cases:
        ref, state, original = target

        def trial():
            trace, _, _ = talk(probe,script,*probe.start(state))
            require(probe.gold == probe.fixture_gold, "balance drift")
            phases = trace["phases"]
            try:
                actions = _flow(target,phases)
            except ValueError:
                if kind=="base" and i in (716,717):
                    # Fixed numeric projection only, without message content.
                    steps = [[p["response"],p["header"],p["checks"],
                              p["returns"].get("ExChangeManEventCheck",[])] for p in phases]
                    print("DIALOGUE_UNRESOLVED",i,serialize(steps),flush=True)
                raise
            # Preserve the page checks for both nonstandard first windows.
            counts = [len(p["checks"]) for p in phases] if actions[0]==32 else []
            return actions, counts

        try:
            actions, counts = trial()
            require((actions, counts) == trial(), "different repeat")
        except ValueError as exc:
            allowed = ("balance drift","different repeat","changed opening","unexpected message effect",
                       "unreviewed reply","different page selection","unknown task window","unclosed task window")
            reason = str(exc) if str(exc) in allowed else "unexpected result"
            raise ValueError(f"unverified message {kind} {i} {reason}") from None
        address = digest([ref,ordinary._post(state),original,actions,counts])
        records.append([kind,i,actions,address,counts])
    return records


def verify(root):
    cases, silent = targets()
    raw,scripts = sources(root,(r["script"] for r,_,_ in cases.values()))
    grouped = defaultdict(list)
    for key,target in cases.items():
        grouped[target[0]["script"]].append((key,target))
    jobs = [(raw,scripts[path],group) for path,group in grouped.items()]
    with ProcessPoolExecutor(max_workers=4) as pool:
        results = [r for batch in pool.map(_batch,jobs) for r in batch]
    by_address = {(r[0],r[1]):r for r in results}
    require(len(results) == len(by_address) == len(cases) and by_address.keys()==cases.keys(), "missing address")
    pages = [[kind,i,by_address[kind,i][4]] for kind,i in cases if by_address[kind,i][4]]
    require([p[:2] for p in pages] == [["base",716],["base",717]], "unexpected page cases")
    rows = [by_address[k][:4] for k in cases]
    for r in rows:
        print("DIALOGUE_REPLY "+serialize(r))
    return dict(schema="stoneage.quest.message-replies.r1",base=ordinary.BLOB,alternate=alternate.BLOB,
                silent=digest(silent),page_checks=pages,rows=len(rows),repeat=2,sha256=digest(rows),
                service_return=False,player_write=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",required=True,type=Path)
    print("DIALOGUE_SUMMARY "+serialize(verify(parser.parse_args().root)))
