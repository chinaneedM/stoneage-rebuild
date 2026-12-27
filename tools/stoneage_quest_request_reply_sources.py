"""Read fixed numerical controls for unresolved opening inputs.

The tuples keep script, module, receipt position, actor, field 30,
observation and control label. Never carry state between trials.
"""
from tools import stoneage_quest_request_branching as branches
from tools import stoneage_quest_request_collections as collection
from tools import stoneage_quest_request_divergent as divergent
from tools import stoneage_quest_request_garuna as garuna
from tools import stoneage_quest_request_jaruga as jaruga
from tools import stoneage_quest_request_quartet as quartet
from tools import stoneage_quest_request_quartet_handoffs as handoffs
from tools import stoneage_quest_request_relay as relay
from tools import stoneage_quest_request_routes as routes
from tools import stoneage_quest_request_ruri as ruri
from tools import stoneage_quest_request_sequence as sequence
from tools import stoneage_quest_request_station_outcomes as station
from tools import stoneage_quest_request_supplied_handoffs as supplied
from tools import stoneage_quest_request_ticket_contact as ticket
from tools import stoneage_quest_request_two_inputs as inputs
from tools import stoneage_quest_request_two_windows as windows
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post


def _prior(rows, i):
    require(0 < i < len(rows) and rows[i-1]["stop"] == "return", "missing prior return")
    return rows[i-1]["post"]


def _retained(source, position, path, rows, step):
    return path, source, ["observations", *position, step], _prior(rows, step), None, rows[step], ""


def _village_contacts():
    data = garuna.load_report()["observations"]
    for a, b in garuna.CASES:
        name = f"{a}-{b}"
        rows, order = data["routes"][name], garuna.sequence(a, b)
        for i in (1, 4):
            yield _retained(garuna, ["routes", name], garuna.PATHS[order[i]], rows, i)
    for a, b in garuna.CONTROLLED:
        for tag, site, actor, fault in garuna._controls(a, b):
            row = data["controls"][str(b)][tag]
            yield (garuna.PATHS[site], garuna, ["observations", "controls", str(b), tag],
                   _post(actor), None, row, fault or "")

    data = jaruga.load_report()["observations"]
    for i in (3, 4):
        path = jaruga.PATHS[jaruga.ORDER[i]]
        yield _retained(jaruga, ["route"], path, data["route"], i)
        for pad, rows in data["loaded"].items():
            if len(rows) > i:
                yield _retained(jaruga, ["loaded", pad], path, rows, i)
    for tag, site, actor, fault, target in jaruga.controls():
        row = data["controls"][tag]
        yield (jaruga.PATHS[site], jaruga, ["observations", "controls", tag],
               _post(actor), None, row, f"{fault}_{target}" if fault else "")


def _linked(tr, verified):
    data = quartet.load_report()["observations"]
    for _, group, key, start, order, _ in handoffs._cases():
        before = _post(start)
        for i, (site, row) in enumerate(zip(order, data[group][key], strict=True)):
            if site in (9, 10, 11):
                yield quartet.PATHS[site], quartet, ["observations", group, key, i], before, None, row, ""
            before = row["post"]
    for key, site, state, fault, _ in quartet.controls():
        if site in (9, 10, 11):
            yield (quartet.PATHS[site], quartet, ["observations", "controls", key],
                   _post(state), None, data["controls"][key], fault or "")

    transfer = routes.transfer
    part = tr["observation"]["transfer"]
    path = transfer.PATHS[2]
    for i, n in enumerate(transfer.ORDER):
        if n == 2:
            yield (path, routes, ["observation", "transfer", "main", i],
                   _prior(part["main"], i), None, part["main"][i], "")
    for control in transfer.checks():
        if control.path == path:
            yield (path, routes, ["observation", "transfer", "controls", control.tag],
                   _post(control.start), None, part["controls"][control.tag],
                   control.fault or ("drift" if control.drift else ""))
    origin = verified["observation"]["origin"]["results"]
    for key in ("23", "24"):
        rows = origin[key]["route"]
        for i, n in enumerate(transfer.ORDER, 1):
            if n == 2:
                yield (path, sequence, ["observation", "origin", "results", key, "route", i],
                       _prior(rows, i), None, rows[i], "")

    data = branches.load_report()["observations"]
    path = branches.PATHS[21]
    for field, order in branches.ORDERS.items():
        rows = data["2"]["routes"][str(field)]
        i = order.index(21)
        yield (path, branches, ["observations", "2", "routes", str(field), i],
               _prior(rows, i) if i else _post(branches.Start()), field, rows[i], "")
    for key, trial in data["cross"].items():
        field = int(key.split("-")[0])
        rows = trial["rows"]
        i = trial["order"].index(21)
        yield (path, branches, ["observations", "cross", key, "rows", i],
               _prior(rows, i) if i else _post(branches.Start()), field, rows[i], "")
    for key, site, state, field, options in branches.controls(2):
        if site == 21:
            yield (path, branches, ["observations", "2", "controls", key],
                   _post(state), field, data["2"]["controls"][key], options.get("fault", ""))


def _transfers(tr, seq, plans):
    # Collection masks follow the receipt's bit order. The independent
    # start does not follow the unreturned transfer.
    doc = collection.load_report()["observations"]["13"]
    for mask in range(collection.FULL[13]+1):
        pos = ["observations", "13", "matrix", str(mask)]
        yield (collection.PATHS[13], collection, pos, _post(collection.subset(13, mask)),
               doc["matrix"][str(mask)], None)
    for tag, start, error in collection.controls(13):
        pos = ["observations", "13", "controls", tag]
        yield collection.PATHS[13], collection, pos, _post(start), doc["controls"][tag], error
    doc = ruri.load_report()["observations"]
    yield ruri.PATHS[1], ruri, ["observations", "independent"], _post(ruri.STATES[2]), doc["independent"], None
    for tag, site, start, options in ruri.controls():
        if site == 1:
            pos = ["observations", "controls", tag]
            yield ruri.PATHS[site], ruri, pos, _post(start), doc["controls"][tag], options.get("fault")

    doc = _load(supplied.NAME, supplied.BLOB)
    supplied._verify(doc)
    for key, number, _ in supplied._cases():
        if number in (13, 39):
            module, _, sites = supplied.SCRIPTS[number]
            for mode, (ask, hand) in doc["trials"][key].items():
                require(_same(ask["result"]["post"], hand["before"]) and hand["site"] == sites[1],
                        "unrelated supplied handoff")
                pos = ["trials", key, mode, 1, "result"]
                yield module.PATHS[sites[1]], supplied, pos, hand["before"], hand["result"], (
                    None if mode == "complete" else mode)

    # Two recovered histories have the same hand-in input but distinct predecessors.
    data, pair = tr["observation"]["interlock"], routes.interlock
    before = _prior(data["main"], 3)
    require(_same(before, _post(pair.STARTS[3])), "wrong interlock predecessor")
    yield pair.FIRST, routes, ["observation", "interlock", "main", 3], before, data["main"][3], None
    for group in pair.checks():
        prior_error = None
        for i, c in enumerate(group):
            before = _post(c.start)
            if i:
                require(_same(data["controls"][group[i-1].tag]["post"], before), "changed retry input")
            if c.path == pair.FIRST:
                kind = c.fault or ("drift" if c.drift else prior_error)
                yield (c.path, routes, ["observation", "interlock", "controls", c.tag],
                       before, data["controls"][c.tag], kind)
            if c.fault:
                prior_error = "retry"

    doc = relay.load_report()
    relay.verify(doc)
    data = doc["observation"]
    for i, start in enumerate(relay.inputs()):
        if i in (3, 5):
            require(_same(_prior(data["main"], i), _post(start)), "wrong relay predecessor")
            yield relay.TO, relay, ["observation", "main", i], _post(start), data["main"][i], None
    for c in relay.controls():
        if c.path == relay.TO:
            yield c.path, relay, ["observation", "controls", c.tag], _post(c.start), data["controls"][c.tag], (
                c.fault or ("drift" if c.drift else None))

    for name, paths in sequence.entrance.ORDERS.items():
        rows = seq["observation"]["entrance"]["chains"][name]
        for i, (path, record) in enumerate(zip(paths, plans[name], strict=True)):
            if record["event"] in (33, 34, 42) and path in (relay.TO, pair.FIRST):
                before = _prior(rows, i)
                expected = [list(map(list, record["slots"])), list(record["now"]),
                            list(record["end"]), record["level"], record["field17"]]
                require(path == record["path"] and _same(before, expected), "different chained input")
                yield path, sequence, ["observation", "entrance", "chains", name, i], before, rows[i], None


def _divergent():
    obs = divergent.load_report()["observations"]
    for name, actor, order, _, fault in divergent.cases():
        before = _post(actor)
        # initial ends with an interruption outside the compact contact array.
        for i, site in enumerate(order):
            row = obs[name][i]
            yield (divergent.PATHS[site], divergent, ["observations", name, i],
                   before, None, row, fault or "")
            if i + 1 < len(order):
                before = _prior(obs[name], i+1)


def observations():
    source = station.stations
    for kind, key, site, before, row in station._station_rows(source.load_report()):
        if kind != "offers":
            yield source.PATHS[site], source, ["observations", kind, key], before, None, row, ""
    yield from _divergent()
    yield from _village_contacts()
    tr, seq = routes.load_report(), sequence.load_report()
    routes.verify(tr)
    plans = sequence.verify(seq)
    yield from _linked(tr, seq)
    for path, source, position, before, row, label in _transfers(tr, seq, plans):
        yield path, source, position, before, None, row, label or ""


# No source roots. These reports verify canonical examples against pinned
# digests. They supply neither new observations nor extra JSON positions.
EXPECTED = {windows: ("cases", windows.TRACE), inputs: ("cases", inputs.OBS), ticket: ("rows", ticket.OBS)}


def expectations():
    path = windows.PATHS[21]
    for i, case in enumerate(windows.report()["cases"]):
        if windows.OTHER[case["origin"]] != 21 or "delivery" not in case:
            continue
        # Each failed delivery starts after a successful request.
        before = case["request"]["post"]
        yield path, windows, ["cases", i, "delivery"], before, case["field30"], case["delivery"], ""
        for tag, fault in case["faults"].items():
            yield (path, windows, ["cases", i, "faults", tag, "delivery"], before,
                   case["field30"], fault["delivery"], tag)

    fields = {d["birth"]: d["field30"] for d in inputs.birth.report()["drafts"]}
    for i, case in enumerate(inputs.report()["cases"]):
        if case["target"] == 21:
            yield (path, inputs, ["cases", i, "pair", 1], case["pair"][0]["post"],
                   fields[case["birth"]], case["pair"][1], "")

    for i, case in enumerate(ticket.report()["rows"]):
        if case["pair"] and _same(case["openings"], [22]):
            yield (path, ticket, ["rows", i, "pair", 1], case["pair"][0]["post"],
                   case["field30"], case["pair"][1], "")
