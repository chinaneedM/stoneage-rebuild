"""Bounded 41/42 observations. Inventory, flags and actor fields are controlled inputs.

The public verifier checks only this finite matrix. In particular, an observed
write to field 17 does not establish the meaning or persistence of that field.
"""
from dataclasses import asdict, replace

from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import digest, symbols
from tools.stoneage_quest_request_index import request_index
from tools.stoneage_quest_request_probe import Check, RequestProbe, Start, compact, sources, talk
from tools.stoneage_quest_request_sites import paired_sites

FIRST, SECOND, THIRD = ("sainasu/event/" + name for name in ("genou_1", "genou_3", "event12"))
ORDER = (FIRST, SECOND, THIRD, FIRST)
ORDINALS = (3, 1, 3, 0)
STARTS = (Start(end=(4,)), Start(now=(41,), end=(4,)), Start(now=(41, 42), end=(4,)),
          Start((2736,), (42,), (4, 41), field17=21))
LOST = replace(STARTS[-1], ids=())
DONE = Start((2735,), end=(4, 41, 42), field17=22)
REOPEN = (FIRST, SECOND, THIRD)
TRACE_SHA256 = "4cd0938955a3858ea981f06a792059e8872614c849fbd695842e67de31c7586b"


class InterlockProbe(RequestProbe):
    allowed_flags = frozenset((4, 9, 10, 11, 12, 41, 42))


def source_scope():
    """Identify the four public sections and three fixed references, without inferring travel."""
    pairs = {p["event_number"]: p for p in request_index()["pairs"]}
    rows = []
    for i, event in enumerate((41, 42, 41, 42)):
        key = "request" if i < 2 else "accept"
        section, site = pairs[event][key], paired_sites(event)[int(i >= 2)]
        require(section["path"] == site["path"] == ORDER[i] and section["ordinal"] == ORDINALS[i]
                and section["type"] == key.upper() and section["event_number"] == event
                and section["end_flags"] == ([] if i < 2 else [event])
                and site["qualification"] == "fixed_reference", "41/42 reference identity")
        rows.append({**{k: section[k] for k in ("event_number", "path", "ordinal", "type",
                                                "script_sha256", "section_sha256", "item_refs")},
                     **{k: site[k] for k in ("key", "floor", "x", "y")}})
    require(rows[0]["key"] == rows[3]["key"] and rows[2]["item_refs"]["GetItem"] == [2736]
            and rows[3]["item_refs"] == dict(DelItem=[2736], GetItem=[2735], predicate_ITEM=[2736]),
            "41/42 references or handoff")
    return rows


def checks():
    """Separate initial states. A tuple of several checks carries the actual callback state."""
    initial, single, both, delivery = STARTS
    for i, (path, state) in enumerate(zip(ORDER, STARTS, strict=True)):
        yield (Check(f"no-4-{i}", path, replace(state, end=state.end[1:])),)
        yield (Check(f"zero-{i}", path, replace(state, level=0)),)
    yield (Check("request-42-no-41", SECOND, initial),)
    yield (Check("accept-41-no-41", THIRD, replace(both, now=(42,))),)
    yield (Check("accept-41-no-42", THIRD, single),)
    yield (Check("accept-42-no-42", FIRST, replace(delivery, now=())),)
    yield (Check("accept-42-before-41", FIRST, replace(delivery, end=(4,), field17=20)),)
    for option in (4, 8):
        for label, state in (("single", single), ("both", both)):
            yield (Check(f"active-41-{label}-{option}", FIRST, state, option),)
    yield (Check("active-42", SECOND, both),)
    yield (Check("active-42-after-41", SECOND, LOST),)
    yield (Check("missing-2736", FIRST, LOST),)
    yield (Check("held-2736", THIRD, delivery),)
    yield (Check("reissue", THIRD, LOST),)
    yield (Check("reissue-no-4", THIRD, replace(LOST, end=(41,))),)
    yield (Check("reissue-no-42", THIRD, replace(LOST, now=())),)
    yield (Check("held-before-41", THIRD, replace(both, ids=(2736,))),)
    yield (Check("held-before-42", FIRST, replace(delivery, ids=(2736, 2735))),)
    yield (Check("missing-2735", FIRST, replace(DONE, ids=())),)

    # event12 #0 can pre-empt both #3 and #2. Isolate the three extra flags,
    # the prior finish and each of the two items independently.
    extra = (9, 10, 11)
    overlap = replace(both, now=extra + both.now)
    yield (Check("priority-12", THIRD, overlap),)
    yield (Check("priority-12-reissue", THIRD, replace(LOST, now=extra + LOST.now)),)
    for n in extra:
        yield (Check(f"priority-no-{n}", THIRD, replace(overlap, now=tuple(x for x in overlap.now if x != n))),)
    for n in (2419, 2420):
        yield (Check(f"priority-held-{n}", THIRD, replace(overlap, ids=(n,))),)
    yield (Check("priority-done-12", THIRD, replace(overlap, end=(4, 12))),)

    full = (2479,) * 15
    for label, state in (("41", both), ("reissue", LOST)):
        yield (Check(label + "-last", THIRD, replace(state, ids=full[:-1])),)
        yield (Check(label + "-full", THIRD, replace(state, ids=full)),)
    yield (Check("42-full", FIRST, replace(delivery, ids=(2736,) + full[:-1])),)
    for at in (1, 2):
        yield (Check(f"41-fills-{at}", THIRD, both, drift=(at, full)),)
        yield (Check(f"42-removed-{at}", FIRST, delivery, drift=(at, ())),)
        yield (Check(f"42-double-{at}", FIRST, delivery, drift=(at, (2736, 2736))),)
        yield (Check(f"reissue-held-{at}", THIRD, LOST, drift=(at, (2736,))),)
    for fault in ("factory", "insert"):
        # No restart between failed delivery, failed replacement, retry and final hand-in.
        yield (Check("41-" + fault, THIRD, both, fault=fault),
               Check("reissue-" + fault, THIRD, LOST, fault=fault),
               Check("retry-" + fault, THIRD, LOST),
               Check("finish-" + fault, FIRST, delivery))
        yield (Check("42-" + fault, FIRST, delivery, fault=fault),)


def _inputs():
    return digest([ORDER, list(map(asdict, STARTS)), REOPEN, asdict(DONE),
                   [[asdict(c) for c in group] for group in checks()]])


def _state(s):
    return [[[i, n] for i, n in enumerate(s.ids, 5)], list(s.now), list(s.end), s.level, s.field17]


def private_check(root):
    """Use verified local sources and isolated callbacks only. No files are emitted."""
    raw, scripts = sources(root, ORDER)
    probe = InterlockProbe(raw, symbols(raw))
    main, controls = [], {}
    bag, work = probe.start(STARTS[0])
    for path, before in zip(ORDER + REOPEN, STARTS + (DONE,) * len(REOPEN), strict=True):
        require(probe.state(bag) == _state(before), "41/42 route continuity")
        trace, bag, work = talk(probe, scripts[path], bag, work, decline=len(main) < len(ORDER))
        main.append(trace)
    for group in checks():
        bag, work = probe.start(group[0].start)
        for case in group:
            require(probe.state(bag) == _state(case.start), "41/42 control continuity")
            trace, bag, work = talk(probe, scripts[case.path], bag, work, option=case.option,
                                    fault=case.fault, drift=case.drift, decline=case.tag == "reissue")
            controls[case.tag] = trace
    return dict(main=[compact(t) for t in main], controls={k: compact(t) for k, t in controls.items()},
                inputs_sha256=_inputs(), trace_sha256=digest([main, controls]))


def _selection(path, state):
    """Expected (ordinal, branch) for just the supplied test vectors."""
    now, end, ids = state.now, state.end, state.ids
    if state.level == 0:
        return [-1, -1]
    if path == FIRST:
        if 42 in end:
            return [2, 1]
        if 4 in end and 41 in end and 42 in now and 2736 in ids:
            return [0, 1]
        if 4 in end and 41 not in end:
            return [3, 1]
        return [4, 1]
    if path == SECOND:
        if 42 in now:
            return [0, 1]
        if 4 in end and 41 in now and 42 not in end:
            return [1, 1]
        return [2, 1]
    require(path == THIRD, "41/42 path")
    if 12 not in end and {9, 10, 11}.issubset(now) and not {2419, 2420}.intersection(ids):
        return [0, 1]
    if 41 in end:
        if 2736 in ids:
            return [1, 3]
        return [2, 1] if 4 in end and 42 in now else [4, 2]
    return [3, 1] if 4 in end and {41, 42}.issubset(now) else [-1, -1]


def _expected(c, decline=False):
    s, path = c.start, c.path
    now, end, value = set(s.now), set(s.end), s.field17
    final = replace(s, ids=c.drift[1]) if c.drift else s
    bag = dict(enumerate(final.ids, 5))
    first = _selection(path, s)
    key = path, first[0]
    selected, headers, replies, changes = [first], [], [], []
    cleared, requested, inserted, ops = [], [], [], []
    stop = "return"
    if first == [-1, -1]:
        stop = "_rand"
    elif key in ((FIRST, 3), (SECOND, 1)):
        event = 41 if path == FIRST else 42
        active = event in now
        selected += [first, None]
        headers, replies = [[12, 232 if active else 234], [1, 231]], [c.option, 1]
        if c.option == 4:
            if active:
                now.remove(event)
                value -= 1
                ops = [["clear", event], ["field17", value]]
            else:
                now.add(event)
                ops = [["take", event]]
            changes.append([1, ops])
    elif key in ((FIRST, 0), (THIRD, 0), (THIRD, 2), (THIRD, 3)):
        headers, replies = [[12, 235], [1, 430]], [4, 1]
        selected = [first] * 3
        if c.drift:
            at = c.drift[0]
            selected[at:] = [_selection(path, final)] * (3 - at)
        if selected[-1] == first:
            if path == FIRST:
                cleared = [i for i, n in bag.items() if n == 2736]
                for i in cleared:
                    del bag[i]
                    ops.append(["remove"])
                items = [2735]
            else:
                items = [2419, 2420] if first[0] == 0 else [2736]
            if len(bag) + len(items) > 15:
                selected.append(None)
                headers.append([1, 231])
                replies.append(1)
            else:
                for item in items:
                    requested.append(item)
                    ops.append(["create"])
                    if c.fault != "factory":
                        ops.append(["insert"])
                    if not c.fault:
                        slot = next(i for i in range(5, 20) if i not in bag)
                        inserted.append(slot)
                        bag[slot] = item
                # Controlled insertion failure and absence of space differ at this boundary.
                if path == FIRST or first[0] == 3:
                    event = 42 if path == FIRST else 41
                    now.remove(event)
                    end.add(event)
                    value += 1
                    ops += [["clear", event], ["finish", event], ["field17", value]]
                changes.append([2, ops])
    else:
        headers, replies = [[4, 231]], [4]
        selected.append(None)
    post = [[[i, bag[i]] for i in sorted(bag)], sorted(now), sorted(end), s.level, value]
    return dict(selected=selected, headers=headers, replies=replies, decline=decline, stop=stop,
                changes=changes, cleared=cleared, requested=requested, inserted=inserted, post=post)


def _projection():
    main, controls = [], {}
    for path, start in zip(ORDER + REOPEN, STARTS + (DONE,) * len(REOPEN), strict=True):
        require(not main or main[-1]["post"] == _state(start), "41/42 public continuity")
        main.append(_expected(Check("main", path, start), len(main) < len(ORDER)))
    for group in checks():
        post = _state(group[0].start)
        for case in group:
            require(post == _state(case.start) and case.tag not in controls, "41/42 retry continuity")
            controls[case.tag] = _expected(case, case.tag == "reissue")
            post = controls[case.tag]["post"]
    return dict(main=main, controls=controls, inputs_sha256=_inputs(), trace_sha256=TRACE_SHA256)


def verify_private(data):
    """Validate every compact phase and both digests without reading any private files."""
    require(digest(data) == digest(_projection()), "41/42 observation mismatch")
    main, controls = data["main"], data["controls"]
    sources = source_scope()
    require([row["selected"][0] for row in main[:4]] == [[r["ordinal"], 1] for r in sources],
            "41/42 selected sections")
    cases = [c for group in checks() for c in group]
    faults = [controls[c.tag] for c in cases if c.fault]
    return dict(route_steps=len(ORDER), reopened=len(REOPEN), controls=len(controls),
                declines=sum(row["decline"] for row in main),
                reissue_declines=int(controls["reissue"]["decline"]),
                field17=[STARTS[0].field17] + [row["post"][4] for row in main[:4]],
                inventory_drift=sum(c.drift is not None for c in cases), faults=len(faults),
                failed_grant_but_finished=sum(any(op[0] == "finish" for _, ops in row["changes"] for op in ops)
                                               and not row["inserted"] for row in faults),
                recovered_after_failure=sum(len(group) == 4 and controls[group[-1].tag]["post"] == _state(DONE)
                                            for group in checks()),
                priority_12=sum(row["requested"] == [2419, 2420] for row in controls.values()))
