"""Separate conflicting, partial and material-dependent PC request branches."""
import argparse
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path

from tools import stoneage_quest_request_uncertain as stops
from tools.stoneage_quest_exchange_audit import CARRIER, NPC, frozen_catalogue, git_blob, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_first import _post
from tools.stoneage_quest_request_garuna import GarunaProbe
from tools.stoneage_quest_request_probe import Start, compact, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize

NAME = "STONEAGE-QUEST-REQUEST-DIVERGENT-20261226.json"
BLOB = '9b4dec5b3305d00cc4b00262cd0fdb0ae8475346'
PATHS = {**{i:f"jaruga/event/event20_{i}" for i in range(1,7)},
         7:"giiru/event/giruev2_1", 8:"giiru/event/giruev2_2",
         9:"jaruga/event/hekisei", 10:"jaruga/event/hekisei01",
         11:"jaruga/event/hekisei03", 12:"jaruga/event/hekisei04"}


class _Probe(GarunaProbe):
    allowed_flags = frozenset((4,20,21,22,27,39,40,42,46,160,161))


def cases():
    yield "initial", Start(), (1,2,3,4,6,5), 1, None
    yield "later", Start(now=(21,), end=(20,22)), (6,1,2), 1, None
    yield "without_22", Start(now=(21,), end=(20,)), (6,), 1, None
    yield "missing20", Start(), (2,), 1, None
    yield "request27", Start(level=30), (7,8), 1, None
    yield "zero27", Start(level=30), (7,8), 0, None
    yield "low27", Start(level=29), (7,), 1, None
    yield "exchange27", Start((2534,),level=30), (7,8), 1, None
    yield "exchange_both", Start((2534,2536),level=30), (7,8), 1, None
    yield "finish27", Start((2533,),level=30), (7,), 1, None
    yield "finish_active", Start((2533,),(27,),level=30), (7,), 1, None
    for i in (39,40,42):
        yield f"from{i}", Start(end=(4,i),level=65), (9,11,10), 1, None
    for k,state in (("priority", Start(end=(4,39,40,42),level=65)),
                    ("priority40", Start(end=(4,40,42),level=65)), ("missing4", Start(end=(39,),level=65)),
                    ("low46", Start(end=(4,39),level=64)), ("only4", Start(end=(4,),level=65))):
        yield k, state, (9,), 1, None
    for ids in ((2767,), (2768,), (2767,2768), (2769,)):
        yield "items"+str(len(ids))+"-"+str(ids[0]), Start(ids,(46,),(4,39),65), (11,), 1, None
    yield "via_aux", Start(now=(46,),end=(4,39),level=65), (12,11), 1, None
    for fault in ("factory","insert"):
        yield "end_"+fault, Start((2769,),(46,),(4,39),65), (10,), 1, fault
        yield "swap_"+fault, Start((2767,2768),(46,),(4,39),65), (11,), 1, fault


def _observe(root):
    raw, scripts = sources(root, PATHS.values())
    probe = _Probe(raw, symbols(raw))
    results = {}
    for key, start, order, sentinel, fault in cases():
        probe.sentinel_result = sentinel
        bag, work = probe.start(start)
        rows = []
        for station in order:
            trace, bag, work = talk(probe, scripts[PATHS[station]], bag, work, fault=fault)
            rows.append(compact(trace))
        if key == "initial":
            require(probe.state(bag) == _post(Start(now=(21,),end=(20,))), "missing pre-reward state")
            # This caller has a different event identity. Observe only until
            # the unresolved random function and never supply a result.
            script = scripts[PATHS[4]]
            offer, bag, work = probe.stage(script, bag, work)
            button, bag, work = probe.stage(script, bag, work, offer["header"], 4)
            require(offer["header"] == [0,12,235] and button["header"] == [0,1,430]
                    and offer["state"] == button["state"] == rows[-1]["post"], "random boundary prompts")
            try:
                probe.stage(script, bag, work, button["header"], 1)
            except ValueError as exc:
                if not str(exc).startswith("unsupported call " + stops.RANDOM + " at "):
                    raise
            else:
                raise ValueError("reward boundary changed")
            require(not any((probe.ops,probe.writes,probe.prices,probe.added,probe.removed,probe.requested))
                    and probe.gold == 99 and probe.state(bag) == rows[-1]["post"], "unexpected reward")
            rows.append(dict(stop=stops.RANDOM, headers=[offer["header"],button["header"]],
                             replies=[4,1], calls=[]))
        results[key] = rows
    return results


def _scope(root=None):
    cat, npc = frozen_catalogue(), read(NPC)
    pins = {r[0]: tuple(r[1:3]) for r in npc["source_files"]}
    owners = []
    for i, path in sorted(PATHS.items()):
        row, = [r for r in npc["create_rows"] if any(x[0] == path for x in r[15])]
        require(row[11] == "changeevent" and
                row[15] == [[path,"EXACT_SAME_NPC_SUBTREE_PATH",pins[path][1]]], "owner")
        if root is not None:
            raw = checked(root, "data/npc/" + row[0], pins[row[0]])
            require(sha256(raw[row[2]:row[3]]).hexdigest() == row[4], "owner bytes")
        owners.append([i,row[0],row[1],row[5],row[4],pins[path][1]])
    sections = []
    for b in cat["source_event_blocks"]:
        if b["event_number"] in (20,21,27,46) and b["raw_type"] in ("REQUEST","ACCEPT"):
            path = b["script_path"]
            require(path in PATHS.values() and pins[path][1] == b["source_file_sha"], "unbound script")
            sections.append([b["event_number"], b["raw_type"], path, b["script_block_ordinal"],
                             b["condition_expression_decoded_cp950_UTF8_sha256"]])
    require(len(sections) == 18 and sum(s[1]=="REQUEST" for s in sections) == 6, "section count")
    return dict(owners=owners, sections=sections)


def _checked_ops(row, fault):
    """These two receipt sets have at most one item request per interaction."""
    cleared, inserted, requested = row["cleared"], row["inserted"], row["requested"]
    for slots in (cleared, inserted):
        require(type(slots) is list and all(type(k) is int and 5 <= k < 20 for k in slots)
                and len(slots) == len(set(slots)), "invalid physical slots")
    require(type(requested) is list and all(type(n) is int and n > 0 for n in requested)
            and fault in (None, "factory", "insert") and len(requested) <= 1
            and len(requested) == len(inserted) + (fault is not None), "unmatched item request")

    # In these observations the item calls precede any flag writes. An
    # insertion fault still reaches insert but leaves no physical slot.
    expected = [["remove"]] * len(cleared)
    if requested:
        expected.append(["create"])
        if fault != "factory":
            expected.append(["insert"])
    changes = row["changes"]
    require(type(changes) is list and len(changes) <= 1, "unexpected change phases")
    ops = []
    if changes:
        require(type(changes[0]) is list and len(changes[0]) == 2, "invalid change record")
        phase, ops = changes[0]
        require(type(phase) is int and 0 <= phase < len(row["selected"])
                and row["selected"][phase] is not None and type(ops) is list and ops
                and all(s is None for s in row["selected"][phase+1:]),
                "invalid change phase")
    require(ops[:len(expected)] == expected, "item calls do not match physical slots")
    writes = ops[len(expected):]
    require(all(type(op) is list and len(op) == 2 and type(op[1]) is int for op in writes)
            and [op[0] for op in writes] in ([], ["take"], ["clear", "finish"],
                                             ["clear", "finish", "field17"]), "invalid flag writes")
    if len(writes) >= 2:
        require(writes[0][1] == writes[1][1], "different cleared and completed flags")
    return writes


def _delta(before, row, fault=None):
    writes = _checked_ops(row, fault)
    slots, now, end, level, field = before
    require(all(type(k) is int and 5 <= k < 20 and type(n) is int and n > 0 for k,n in slots),
            "invalid initial slot")
    inv, active, done = dict(slots), set(now), set(end)
    require(len(slots) == len(inv), "duplicate initial slot")
    for k in row["cleared"]:
        require(k in inv, "unknown removed slot")
        del inv[k]
    for k,n in zip(row["inserted"], row["requested"][:len(row["inserted"])], strict=True):
        require(k == next((x for x in range(5,20) if x not in inv),None), "wrong inserted slot")
        inv[k] = n
    for action, n in writes:
        if action == "field17":
            require(n == field + 1, "field delta")
            field = n
        elif action == "take":
            if n != -1:
                active.add(n)
        elif action == "clear":
            active.discard(n)
        elif action == "finish":
            done.add(n)
    after = [[list(t) for t in sorted(inv.items())],sorted(active),sorted(done),level,field]
    require(not active & done and serialize(row["post"]) == serialize(after), "unexplained post state")
    return after


def _contacts():
    """Recorded choices, in original receipt order. The site alone does not identify a window."""
    def offer(i, item=None, group=1):
        return "accept", i, group, item

    def request(i, item=None):
        return "request", i, 1, item

    def notice(i):
        return "notice", i, 1, None

    stopped = ("unselected", -1, -1, None)
    ask27 = ("paged_request", 3, 1, None)
    end27 = ("paged_accept", 1, 1, 2527)
    swap = offer(1, 2769, 2)
    finish = offer(0, 2770)
    return {
        "initial": (offer(2, 2486), request(1), offer(0, 2487), offer(0), request(2), offer(1)),
        "later": (offer(0, 2488), offer(0), offer(0, 2489)),
        "without_22": (("silent", 3, 1, None),),
        "missing20": (stopped,), "low27": (stopped,),
        "request27": (ask27, request(5, 2536)), "zero27": (ask27, request(5, 2536)),
        "exchange27": (ask27, offer(3, 2535)), "exchange_both": (ask27, offer(3, 2535)),
        "finish27": (end27,), "finish_active": (end27,),
        "from39": (request(0), swap, finish), "from40": (request(1), swap, finish),
        "from42": (request(2), swap, finish), "priority": (request(0),), "priority40": (request(1),),
        "missing4": (notice(4),), "low46": (notice(4),), "only4": (notice(4),),
        "items1-2767": (swap,), "items1-2768": (swap,), "items2-2767": (offer(1, 2769),),
        "items1-2769": (notice(2),), "via_aux": (offer(1, 2768), swap),
        "end_factory": (finish,), "end_insert": (finish,),
        "swap_factory": (offer(1, 2769),), "swap_insert": (offer(1, 2769),),
    }


def _check_window(row, contact):
    from tools.stoneage_quest_request_delivery_evidence import _same

    kind, ordinal, group, item = contact
    sel = [ordinal, group]
    selected, headers, replies = {
        "unselected": ([sel], [], []),
        "silent": ([sel], [], []),
        "notice": ([sel, None], [[4, 231]], [4]),
        "accept": ([sel]*3, [[12, 235], [1, 430]], [4, 1]),
        "request": ([sel, sel, None], [[12, 234], [1, 231]], [4, 1]),
        "paged_accept": ([sel]*4, [[12, 235], [32, 430], [1, 430]], [4, 32, 1]),
        "paged_request": ([sel, None, sel, None], [[32, 234], [12, 234], [1, 231]], [32, 4, 1]),
    }[kind]
    expected = dict(selected=selected, headers=headers, replies=replies, decline=False,
                    stop="_rand" if kind == "unselected" else "return",
                    requested=[] if item is None else [item])
    require(type(row) is dict and set(row) == set(expected) | {"changes", "cleared", "inserted", "post"}
            and all(_same(row[k], v) for k, v in expected.items()), "changed contact or confirmation")


def _package(data, source):
    from tools.stoneage_quest_request_delivery_evidence import _same

    contacts = _contacts()
    require(set(data) == set(contacts) == {k for k,*_ in cases()}, "case count")
    specs = []
    for k,s,order,flag,fault in cases():
        specs.append([k,asdict(s),list(order),flag,fault])
        before = _post(s)
        require(len(data[k]) == len(order) + (k=="initial"), "sequence length")
        for row, contact in zip(data[k][:len(order)], contacts[k], strict=True):
            _check_window(row, contact)
            before = _delta(before, row, fault)
    # These rows can be compared but not spliced into one history.
    require(_same(data["via_aux"][1], data["items1-2768"][0])
            and _same(data["from39"][0]["post"], _post(next(s for k, s, *_ in cases() if k == "via_aux"))),
            "changed auxiliary input")
    early, late = data["initial"], data["later"]
    require([r["post"][0] for r in early[:-1]] == [[[5,2486]],[],[[5,2487]],[[5,2487]],[],[]]
            and early[-2]["post"] == [[],[21],[20],1,20]
            and _same(early[-1], dict(stop=stops.RANDOM, headers=[[0,12,235],[0,1,430]], replies=[4,1], calls=[]))
            and not data["without_22"][0]["changes"]
            and late[-1]["post"] == [[[5,2489]],[],[20,21,22],1,20], "20/21 phases")
    require(data["zero27"] == data["request27"] and data["request27"][1]["post"] == [[[5,2536]],[27],[],30,20]
            and not data["exchange27"][1]["cleared"] and data["exchange_both"][1]["cleared"] == [6]
            and all(data[k][1]["post"][0] == [[5,2534],[6,2535]] for k in ("exchange27","exchange_both"))
            and all(data[k][0]["post"] == [[[5,2527]],[],[27],30,20] for k in ("finish27","finish_active")),
            "27 effective debit")
    for index,n in enumerate((39,40,42)):
        ask, mid, last = data[f"from{n}"]
        require(ask["selected"][0] == [index,1] and ask["post"] == [[],[46],[4,n],65,20]
                and mid["selected"][0] == [1,2] and not mid["cleared"] and mid["inserted"] == [5]
                and last["post"] == [[[5,2770]],[],[4,n,46],65,21], "46 input or grant")
    require(data["priority"][0]["selected"][0] == [0,1] and data["priority40"][0]["selected"][0] == [1,1]
            and all(not data[k][0]["changes"] for k in ("low46","only4","missing4"))
            and data["items2-2767"][0]["cleared"] == [5,6]
            and data["items2-2767"][0]["selected"][0] == [1,1]
            and all(data["items1-"+str(i)][0]["cleared"] == [5] for i in (2767,2768))
            and data["via_aux"][0]["requested"] == [2768], "46 alternatives")
    return dict(schema="stoneage.quest.request-divergent.r1", carrier=CARRIER, cases=specs,
                sources=source, observations=data,
                limits=dict(random_selected=False, obtained_end22=False, sentinel_meaning=False,
                            material_origin=False, earned_prerequisites=False, verified_debit_rule=False,
                            live_route=False, player_write=False))


def private_check(root):
    root = Path(root).resolve()
    return _package(_observe(root), _scope(root))


def verify(doc):
    require(serialize(doc) == serialize(_package(doc["observations"], _scope()))
            and git_blob((serialize(doc)+"\n").encode()) == BLOB, "window receipt")
    return doc


def load_report():
    return verify(_load(NAME, BLOB))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root")
    root = parser.parse_args().root
    print(serialize(verify(private_check(root)) if root else load_report()))
