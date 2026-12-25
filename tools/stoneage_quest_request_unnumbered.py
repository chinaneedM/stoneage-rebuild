"""One read-only numeric request trial per explicit -1 section.

The literal is neither a missing key nor a new task. The observer records the
flag-call operand but never sets a negative number in the active flag set.
"""
import argparse
from hashlib import sha256
from pathlib import Path

from tools.stoneage_quest_exchange_audit import CARRIER, NPC, git_blob, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_divergent import _delta
from tools.stoneage_quest_request_first import _post
from tools.stoneage_quest_request_garuna import GarunaProbe
from tools.stoneage_quest_request_index import request_index, _terms
from tools.stoneage_quest_request_probe import Start, compact, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-UNNUMBERED-20261226.json"
BLOB = '1ca72ed0ee010567aebd211f7d2f29871d6469ca'


class _Probe(GarunaProbe):
    allowed_flags = frozenset((1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,
                               20,21,22,23,24,25,26,27,32,33,34,35,38,39,40,41,42,44))


def _key(r):
    return r["path"]+"#"+str(r["ordinal"])


def _inputs(terms):
    # Only the first conjunction supplies the controlled values.
    first = terms[0]
    require(all(key in ("LV","ITEM","NOWEV","ENDEV") and interval is count is None
                and (op==">" if key=="LV" else op in ("=","!="))
                and type(v) is int for group in terms for key, op, v, interval, count in group), "condition")
    def positives(field):
        return tuple(sorted(v for key, op, v, _, _ in first if key == field and op == "="))
    return Start(positives("ITEM"), positives("NOWEV"), positives("ENDEV"),
                 next((v+1 for key,_,v,_,_ in first if key=="LV"),1))


def _scope(expressions, root=None):
    doc = request_index()
    rows = [r for r in doc["requests"] if r["event_number"] == -1]
    npc = read(NPC)
    pins = {r[0]:tuple(r[1:3]) for r in npc["source_files"]}
    require(len(rows) == 23 and set(expressions) == {_key(r) for r in rows}, "section count")
    selected = []
    for r in rows:
        path, k = r["path"], _key(r)
        expr = expressions[k]
        require(r["closed"] and not r["end_flags"] and r["script_sha256"] == pins[path][1]
                and sha256(expr.encode()).hexdigest() == r["condition_sha256"], "condition identity")
        owner, = [a for a in npc["create_rows"] if any(v[0] == path for v in a[15])]
        require(owner[11] == "changeevent" and owner[15][0][2] == pins[path][1], "owner")
        if root is not None:
            raw = checked(root, "data/npc/" + owner[0], pins[owner[0]])
            require(sha256(raw[owner[2]:owner[3]]).hexdigest() == owner[4], "CREATE range")
            data = checked(root, "data/npc/" + path, pins[path])
            require(b"EVENT:"+expr.encode("ascii") in data.splitlines(), "condition source")
        selected.append(dict(key=k, ordinal=r["ordinal"], owner=owner[:2], block=owner[4],
                             section=r["section_sha256"], condition=expr,
                             issued=r["item_refs"]["GetItem"], debit=r["item_refs"].get("DelItem",[])))
    return selected


def _package(data, scope):
    require(set(data) == {s["key"] for s in scope}, "missing trial")
    no_grant, retained, cleared = [], [], []
    for s in scope:
        key = s["key"]
        row = data[key]
        before = _post(_inputs(_terms(s["condition"])))
        require(row["selected"][0] == [s["ordinal"],1] and row["stop"] == "return"
                and row["post"][1:] == before[1:] and len(row["requested"]) == len(row["inserted"]),
                "wrong section or persistent flags")
        _delta(before, row)
        if not row["requested"]:
            require(not row["changes"] and row["post"] == before, "silent debit")
            no_grant.append(key)
        else:
            require(row["requested"] == s["issued"] and row["changes"][-1][1][-1] == ["take",-1],
                    "unexpected grant or sentinel")
            if s["debit"]:
                if row["cleared"]:
                    require([dict(before[0])[i] for i in row["cleared"]] == s["debit"], "different item")
                    cleared.append(key)
                else:
                    require(all(n in dict(row["post"][0]).values() for n in s["debit"]), "unseen loss")
                    retained.append(key)
    require((len(no_grant),len(retained),len(cleared)) == (5,5,2), "observed scope")
    return dict(schema="stoneage.quest.request-unnumbered.r1", carrier=CARRIER, sections=scope,
                observations=data, no_grant=no_grant, held_debit=retained, cleared_debit=cleared,
                limits=dict(negative_flag_stored=False, sentinel_meaning=False, all_branches=False,
                            debit_semantics=False, native_inventory=False, player_write=False))


def private_check(root):
    root = Path(root).resolve()
    requests = [r for r in request_index()["requests"] if r["event_number"] == -1]
    raw, scripts = sources(root, [r["path"] for r in requests])
    expr = {}
    for r in requests:
        # sources() pins the entire script first. Retain only the matching
        # numeric predicate, in the same grammar as the public index.
        path = root / "data/npc" / r["path"]
        matches = {v[6:] for v in path.read_bytes().splitlines()
                   if v.startswith(b"EVENT:") and sha256(v[6:]).hexdigest() == r["condition_sha256"]}
        value, = matches
        expr[_key(r)] = value.decode("ascii")
    scope = _scope(expr, root)
    probe = _Probe(raw, symbols(raw))
    data = {}
    for r in requests:
        k = _key(r)
        state = _inputs(_terms(expr[k]))
        data[k] = compact(talk(probe, scripts[r["path"]], *probe.start(state))[0])
    return _package(data, scope)


def verify(report):
    expressions = {s["key"]:s["condition"] for s in report["sections"]}
    expected = _package(report["observations"], _scope(expressions))
    require(serialize(report) == serialize(expected)
            and git_blob((serialize(report)+"\n").encode()) == BLOB, "unnumbered receipt")
    return report


def load_report():
    return verify(_load(NAME, BLOB))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root")
    root = parser.parse_args().root
    print(serialize(verify(private_check(root)) if root else load_report()))
