"""Evidence for two event-4 entry conditions, isolated from all player state.

The alternative source supplies a short center, not a verified fixed site.
Full-bag results describe the controlled one-unit insertion and retirement
callbacks, without attributing storage or rollback to the original program.
"""
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
import re

from tools import stoneage_quest_request_interlock as inter
from tools import stoneage_quest_request_relay as relay
from tools import stoneage_quest_request_routes as routes
from tools.stoneage_character_npc_exchange_reference import CATALOGUE_BLOB
from tools.stoneage_npc_world_graph_probe import iter_blocks
from tools.stoneage_quest_exchange_audit import CARRIER, NPC, bindings, frozen_catalogue, indexed, read, require
from tools.stoneage_quest_exchange_inputs import EXPECTED, checked, operands, table_audit
from tools.stoneage_quest_exchange_probe import digest, symbols
from tools.stoneage_quest_request_index import _terms
from tools.stoneage_quest_request_probe import Check, RequestProbe, Start, compact, sources, talk

FIRST, SECOND, ALTERNATE = 'jaruga/event/event04_1', 'jaruga/event/event04_2', 'my/chengren/chengren.arg'
FIXED = (FIRST, SECOND, FIRST)
RELAY = (relay.FROM, relay.TO) * 3
BAG = (2417,) * 15
ORDERS = {'interlock_first': (ALTERNATE,) + inter.ORDER + RELAY,
          'relay_first': (ALTERNATE,) + RELAY + inter.ORDER}
BLOCKED = {'full_relay': FIXED + (relay.FROM,), 'full_interlock': FIXED + inter.ORDER[:3]}


class EntranceProbe(RequestProbe):
    allowed_flags = relay.RelayProbe.allowed_flags | inter.InterlockProbe.allowed_flags


def controls():
    active = Start(now=(4,))
    loaded = Start(BAG, (4,))
    yield Check('level0', FIRST, Start(level=0))
    yield Check('no-task', SECOND, Start())
    yield Check('one-occupied', SECOND, Start((2479,), (4,)))
    yield Check('one-held', SECOND, Start((2417,), (4,)))
    yield Check('already-full', SECOND, loaded)
    yield Check('without-flag', FIRST, Start(BAG))
    yield Check('fourteen', FIRST, Start(BAG[:14], (4,)), option=8)
    yield Check('fourteen-inactive', FIRST, Start(BAG[:14]), option=8)
    yield Check('cancel', FIRST, Start(BAG[:14], (4,)))
    yield Check('with-end', FIRST, Start(BAG, end=(4,)), option=8)
    yield Check('no-room', SECOND, active, drift=(2, (2479,)))
    for at in (1, 2):
        yield Check('lost-' + str(at), FIRST, loaded, drift=(at, BAG[:14]))
    for fault in ('factory', 'insert'):
        yield Check('mid-' + fault, SECOND, active, fault=fault)
        yield Check('end-' + fault, FIRST, loaded, fault=fault)
    for level in (1, 29, 30, 31):
        yield Check('alternate-' + str(level), ALTERNATE, Start(level=level))
    yield Check('alternate-again', ALTERNATE, Start(end=(4,), level=30))
    yield Check('alternate-active', ALTERNATE, Start(now=(4,), level=30))
    yield Check('alternate-loaded', ALTERNATE, Start(BAG, (4,), level=30))


def _detail(trace):
    row = compact(trace)
    row["attempts"] = [[i, p["deletion_flags"], p["before_add"], p["retired"], p["returns"]]
                       for i, p in enumerate(trace["phases"]) if p["ops"] or p["deletion_flags"]]
    return row


def measure(p, scripts):
    chains, variants = {}, {}
    for key, paths in {**ORDERS, **BLOCKED}.items():
        bag, work = p.start(Start(level=30 if key in ORDERS else 1))
        traces = []
        for path in paths:
            trace, bag, work = talk(p, scripts[path], bag, work, decline=True)
            traces.append(trace)
        chains[key] = traces
    for case in controls():
        trace, _, _ = talk(p, scripts[case.path], *p.start(case.start), option=case.option,
                           fault=case.fault, drift=case.drift)
        variants[case.tag] = trace
    return dict(chains={k: [compact(x) if k in ORDERS else _detail(x) for x in v] for k, v in chains.items()},
                controls={k: _detail(v) for k, v in variants.items()},
                inputs_sha256=digest([asdict(c) for c in controls()]), trace_sha256=digest([chains, variants]))


TRACE_SHA256 = "cc1d9bc192baf4328a9f4b2473b6f89f484367f348d01511f32d52c6d43db659"
ITEMS = (
    (2417, 2000, "b173108c0d1d356a7b3a4285c89e4ac59626e07de89b237480d0e68deffe8d5a"),
    (2418, 2001, "bebf335822beb8523a202f1bf178cb07b7b93e87f9d533316c995dd1fe29b9a9"),
)
# Script, section, kind, ordered predicate operands, debit, grant, finish.
# A missing multiplier stays absent. It is distinct from an explicit one.
SECTIONS = (
    (FIRST, 0, "ACCEPT", [("ITEM", "=", 2417, 15)], [[2417, 15]], [[2418, None]], [4]),
    (FIRST, 1, "REQUEST", [("LV", ">", 0, None)], [], [], []),
    (FIRST, 2, "MESSAGE", [("ENDEV", "=", 4, None)], [], [], []),
    (SECOND, 0, "ACCEPT", [("NOWEV", "=", 4, None), ("ITEM", "!=", 2417, None)], [], [[2417, 15]], []),
    (ALTERNATE, 0, "ACCEPT", [("LV", ">", 29, None)], [], [], [4]),
    (ALTERNATE, 1, "MESSAGE", [("ENDEV", "=", 4, None)], [], [], []),
)


def _blocks(cat):
    return {(b["script_path"], b["script_block_ordinal"]): b for b in cat["source_event_blocks"]
            if b["script_path"] in (FIRST, SECOND, ALTERNATE)}


def source_scope():
    cat, npc = frozen_catalogue(), read(NPC)
    fixed, _, _ = bindings(cat, npc)
    creates = indexed(npc["create_rows"])
    pins = {r[0]: r[2] for r in npc["source_files"]}
    blocks, sites, sections = _blocks(cat), [], []
    for path in (FIRST, SECOND, ALTERNATE):
        ref, = [r for r in cat["source_creation_references"] if r["original_script_path"] == path]
        key = ref["create_source_path"], ref["create_brace_ordinal"]
        row = creates[key]
        floor, graphic, corner, center, cap, direction = row[5:11]
        require(ref["create_source_sha"] == pins[key[0]] and ref["original_script_sha"] == pins[path]
                and row[15] == [[path, "EXACT_SAME_NPC_SUBTREE_PATH", pins[path]]]
                and (ref["floorid"], ref["graphic_alias_numeric"], cap) == (floor, graphic, 1),
                "event 4 owner identity")
        short = ref["borncenter_numeric"]
        if path == ALTERNATE:
            require(not fixed.get(path) and floor == 2000 and short == [54, 50] and
                    corner is center is None, "short center promoted to a fixed site")
        else:
            site, = fixed[path]
            require(site.key == key and site.block_sha == row[4] and site.file_sha == pins[key[0]]
                    and center is short is None and floor == 10204 and corner == [site.x, site.y] * 2,
                    "event 4 fixed point")
        sites.append(dict(path=path, key=list(key), floor=floor, graphic=graphic, direction=direction,
                          borncorner=corner, borncenter=short, population_cap=cap, time=0,
                          qualification="short_center" if short else "fixed_reference",
                          create_sha256=pins[key[0]], block_sha256=row[4], script_sha256=pins[path]))
    for path, ordinal, kind, terms, debit, grant, finish in SECTIONS:
        block = blocks.pop((path, ordinal))
        number = -1 if kind == "MESSAGE" else 4
        expression = "&".join(f"{field}{op}{n}" + (f"*{qty}" if qty else "") for field, op, n, qty in terms)
        cond = sha256(expression.encode()).hexdigest()
        refs = dict(predicate_ITEM=[n for field, _, n, _ in terms if field == "ITEM"])
        for name, commands in (("DelItem", debit), ("GetItem", grant)):
            if commands:
                refs[name] = [cmd[0] for cmd in commands]
        require(block["source_file_sha"] == pins[path] and block["raw_type"] == kind
                and block["event_number_literals"] == [number] and block["source_End_found"]
                and block["condition_expression_decoded_cp950_UTF8_sha256"] == cond
                and block["item_numeric_refs"] == refs and block["end_set_flags"] == finish,
                "event 4 source section")
        sections.append(dict(path=path, ordinal=ordinal, type=kind, event_number=number,
                             section_sha256=block["source_section_decoded_cp950_normalized_UTF8_sha256"],
                             condition_sha256=cond, conditions=_terms(expression), DelItem=[r[:] for r in debit],
                             GetItem=[r[:] for r in grant], end_flags=finish[:]))
    require(not blocks, "unreviewed event 4 section")
    return dict(carrier_sha256=CARRIER, catalogue_blob=CATALOGUE_BLOB, sites=sites, sections=sections,
                table_sha256=EXPECTED["data/itemset.txt"][1], items=[list(row) for row in ITEMS])


def _originals(root):
    scope, npc, blocks = source_scope(), read(NPC), _blocks(frozen_catalogue())
    pins = {r[0]: (r[1], r[2]) for r in npc["source_files"]}
    creates, scripts = indexed(npc["create_rows"]), {}
    for site in scope["sites"]:
        path, (file, index) = site["path"], site["key"]
        scripts[path] = checked(root, "data/npc/" + path, pins[path]).decode("cp950").splitlines()
        raw = checked(root, "data/npc/" + file, pins[file])
        start, end = creates[file, index][2:4]
        entries = list(iter_blocks(root / "data/npc" / file))[index]
        fields = dict(entries)
        shape = "borncenter" if site["borncenter"] else "borncorner"
        require(sha256(raw[start:end]).hexdigest() == site["block_sha256"] and len(entries) == len(fields)
                and fields[b"enemy"] == b"changeevent|file:" + path.encode()
                and int(fields[b"time"]) == site["time"] and int(fields[b"createnum"]) == site["population_cap"]
                and int(fields[b"floorid"]) == site["floor"] and (b"borncenter" in fields) != (b"borncorner" in fields)
                and list(map(int, re.findall(rb"-?[0-9]+", fields[shape.encode()]))) == site[shape],
                "event 4 original CREATE")
    for row in scope["sections"]:
        lines = scripts[row["path"]]
        start = blocks[row["path"], row["ordinal"]]["source_eventno_line"] - 1
        end = next(i for i in range(start, len(lines)) if lines[i].strip() == "EventEnd")
        section = "\n".join(lines[start:end + 1]) + "\n"
        entries = [s.strip().split(":", 1) for s in lines[start:end] if ":" in s]
        fields = {k: v.strip() for k, v in entries}
        require(len(entries) == len(fields) and sha256(section.encode()).hexdigest() == row["section_sha256"]
                and int(fields["EventNo"]) == row["event_number"] and fields["TYPE"] == row["type"]
                and sha256(fields["EVENT"].encode()).hexdigest() == row["condition_sha256"]
                and _terms(fields["EVENT"]) == row["conditions"]
                and all((operands(fields[k]) if k in fields else []) == row[k] for k in ("DelItem", "GetItem"))
                and ([int(fields["EndSetFlg"])] if "EndSetFlg" in fields else []) == row["end_flags"],
                "event 4 original command or quantity")
    raw = checked(root, "data/itemset.txt", EXPECTED["data/itemset.txt"])
    items = table_audit(raw, {2417, 2418})["items"]
    require([[r["id"], r["line"], r["sha256"]] for r in items] == scope["items"], "event 4 item identity")


def private_check(root):
    root = Path(root).resolve()
    raw, scripts = sources(root, FIXED + ORDERS["relay_first"])
    _originals(root)
    return measure(EntranceProbe(raw, symbols(raw)), scripts)


def _attempt(row, debit=False):
    """Preserve distinct inner and outer returns, even when the grant failed."""
    attempts = []
    if row["changes"]:
        (phase, actions), = row["changes"]
        ordinal = row["selected"][phase][0]
        values = dict(ExChangeManEventCheck=([-1] * ordinal + [1]) * 2, ItemFullCheck=[1], EventFile=[1])
        values["EventAdd" if phase == 1 else "AcceptDel"] = [1]
        if debit:
            values["EventDelItem"] = [1]
        if row["requested"]:
            values["EventAddItem"] = [int(bool(row["inserted"]))]
        # This is a newly created handle, not an old unit or an item-table line.
        retired = [2001] if ["insert"] in actions and not row["inserted"] else []
        attempts.append([phase, [0] if debit else [], 0 if row["requested"] else None, retired, values])
    return dict(row, attempts=attempts)


def _expected(c, decline=False):
    """Finite controls and the common prefixes of the four observations."""
    path, s = c.path, c.start
    ids = c.drift[1] if c.drift else s.ids
    now, end, field = list(s.now), list(s.end), s.field17
    selected, heads, replies, ops, requested, inserted = [], [], [], [], [], []
    stop, debit, phase = "return", False, 2
    if 4 in end:
        selected = [[2 if path == FIRST else 1, 1]]
    elif (not s.level or (path == ALTERNATE and s.level <= 29)
          or (path == SECOND and (4 not in now or 2417 in s.ids))):
        selected, stop = [[-1, -1]], "_rand"
    elif path == FIRST and s.ids != BAG:
        active = 4 in now
        phase = 1
        selected, heads, replies = [[1, 1], None], [[12, 232 if active else 234]], [c.option]
        if active or c.option == 4:
            selected.insert(1, [1, 1])
            heads.append([1, 231])
            replies.append(1)
        if c.option == 4:
            if active:
                field -= 1
                now, ops = [], [["clear", 4], ["field17", field]]
            else:
                now, ops = [4], [["take", 4]]
    else:
        selected, heads, replies = [[0, 1]] * 3, [[12, 235], [1, 430]], [4, 1]
        if path == SECOND and ids:
            selected.append(None)
            heads.append([1, 231])
            replies.append(1)
        elif path == FIRST and c.drift:
            at = c.drift[0]
            selected[at:] = [[1, 1]] * (3 - at)
        else:
            if path != ALTERNATE:
                debit = path == FIRST
                requested = [2418] if debit else ([2417] if c.fault else list(BAG))
                ops = ([["create"]] if c.fault == "factory" else [["create"], ["insert"]]) * len(requested)
                if path == SECOND and not c.fault:
                    ids, inserted = BAG, list(range(5, 20))
            if path != SECOND:
                now, end = [], [4]
                ops += [["clear", 4], ["finish", 4]]
    return _attempt(dict(selected=selected, headers=heads, replies=replies, decline=decline, stop=stop,
                         changes=[[phase, ops]] if ops else [], cleared=[], requested=requested, inserted=inserted,
                         post=[[[i, n] for i, n in enumerate(ids, 5)], now, end, s.level, field]), debit)


def _blocked(paths):
    state = Start()
    for path in paths:
        c = Check("blocked", path, state)
        if path in FIXED:
            row = _expected(c, True)
        elif path == relay.FROM:
            row = _attempt(relay._expected(c, True))
        else:
            row = _attempt(inter._expected(c, True))
        items, now, end, level, field = row["post"]
        state = Start(tuple(n for _, n in items), tuple(now), tuple(end), level, field)
        yield row
    require(state == Start(BAG, () if paths[-1] == relay.FROM else (41, 42), (4,)), "full bag boundary")


def _ordered(paths, parents):
    # Both earlier reports began with only END 4 and empty slots. Prefix the
    # second segment with the first segment's actual retained awards and flags.
    entry = _expected(Check("entry", ALTERNATE, Start(level=30)), True)
    del entry["attempts"]
    yield entry
    bag, now, end, level, field = entry["post"]
    seen = (ALTERNATE,)
    for segment in ((RELAY, inter.ORDER) if paths[1] == relay.FROM else (inter.ORDER, RELAY)):
        seen += segment
        prefix = list(bag)
        prior = set(end) - {4}
        offset = field - 20
        require(not now and level == 30 and 4 in end, "unfinished prior segment")
        for path, (original, reference) in zip(segment, parents[segment], strict=True):
            require(path == reference["path"] and original["selected"][0] == [reference["ordinal"], 1]
                    and bag == prefix + [[i, n] for i, n in enumerate(reference["before"], 5 + len(prefix))]
                    and now == list(reference["now"]) and end == sorted(prior.union(reference["end"])),
                    "parent route order or inventory")
            items, now, endings, prior_level, raw_field = original["post"]
            require(prior_level == 1 and not prior.intersection(endings), "parent scope")
            bag = prefix + [[i + len(prefix), n] for i, n in items]
            end, field = sorted(prior.union(endings)), raw_field + offset
            yield dict(original, post=[bag, now, end, level, field],
                       inserted=[i + len(prefix) for i in original["inserted"]],
                       cleared=[i + len(prefix) for i in original["cleared"]])
    awards = [2735, *relay.REWARDS] if paths[1] == inter.FIRST else [*relay.REWARDS, 2735]
    require(seen == paths and bag == [[i, n] for i, n in enumerate(awards, 5)]
            and not now and end == [4, 32, 33, 34, 41, 42] and field == 22, "ordered terminal state")


def _projection():
    prior, current = relay.load_report(), routes.load_report()
    parents = {RELAY: tuple(zip(prior["observation"]["main"], relay.verify(prior), strict=True)),
               inter.ORDER: tuple(zip(current["observation"]["interlock"]["main"][:4],
                                      routes.verify(current)["interlock"], strict=True))}
    chains = {k: list(_ordered(paths, parents)) for k, paths in ORDERS.items()}
    chains.update({k: list(_blocked(paths)) for k, paths in BLOCKED.items()})
    variants = {c.tag: _expected(c) for c in controls()}
    require(len(variants) == 24 and [len(c) for c in chains.values()] == [11, 11, 4, 6], "entry extent")
    return dict(chains=chains, controls=variants, inputs_sha256=digest([asdict(c) for c in controls()]),
                trace_sha256=TRACE_SHA256)


def verify_private(data):
    require(digest(data) == digest(_projection()), "event 4 observation mismatch")
    successful = [data["chains"][k] for k in ORDERS]
    fixed = data["chains"]["full_relay"][2]
    passed = [n for n in (1, 29, 30, 31) if data["controls"][f"alternate-{n}"]["post"][2] == [4]]
    return dict(controls=len(data["controls"]), completed_chains=len(successful),
                completed_steps=sum(map(len, successful)), blocked_chains=len(BLOCKED),
                blocked_steps=sum(map(len, BLOCKED.values())), alternate_levels_passed=passed,
                fixed_grant_attempted=fixed["requested"][0], fixed_cleared=len(fixed["cleared"]),
                fixed_inserted=len(fixed["inserted"]), retained_2417=sum(n == 2417 for _, n in fixed["post"][0]),
                final_field17=successful[0][-1]["post"][-1])
