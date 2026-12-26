"""Ask event 2 at two independent stations with 1100 numeric readbacks.

Only the integer getter sees the decoded actor. An event-1 end flag, item
IDs, window answers and the effects of item/flag calls are local fixtures.
No walking, gate reply, returnee or persistent state is accepted.
"""
import argparse
from pathlib import Path
import struct

from tools import stoneage_quest_request_ticket_readthrough as ticket
from tools import stoneage_quest_request_two_inputs as task
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_request_relay import serialize

win = task.win
MODES = ("original", "no_field30", "no_last_item")
OBS = "3545d20f01543f919529f70857f847d6168de5a857c8c4177df422cced20ed8f"


class _Contact(task._Actor):
    allowed_flags = frozenset((1, 2))
    fixture_gold = ticket.PAID


def _bind(row):
    require(row["mode"] in MODES and row["case"] in ([3, 0, 1, 24], [4, 0, 1, 24])
            and any(serialize(row) == serialize({**r, "gates": []}) for r in ticket._expected())
            and ticket.digest(ticket._expected()) == ticket.OBS, "unmeasured station input")
    return task.Start(tuple(row["ids"]), end=(1,), field17=60)


def _contact(actor, scripts, row, data):
    start = _bind(row)
    require([struct.unpack_from("<I", data, 4+4*k)[0] for k in (8, 9, 17, 30, 59)]
            == [1, ticket.PAID, 60, row["field30"], row["case"][0]-1], "different integer projection")
    actor.bind(data)
    hits = []
    for site, path in win.PATHS.items():
        bag, work = actor.start(start)
        result, post, _ = actor.stage(scripts[path], bag, work)
        require(result["fields"] == [8, 30] and post == bag and not result["ops"], "opening effect")
        if result["header"] is not None:
            hits.append(site)
        else:
            require(result["stop"] == "_rand" and win._selected(result) == [-1, -1], "different stop")
    # A ticket missing from a paid readback is a negative control only.
    # Inspect dry selection on that bag without accepting or completing.
    attempts = []
    if row["mode"] == "original":
        site, = hits
        for fresh in (False, True):
            bag, work = actor.start(start)
            pair = []
            for where in (site, win.OTHER[site]):
                trace, bag, work = task.talk(actor, scripts[win.PATHS[where]], bag, {} if fresh else work,
                                            decline=True)
                pair.append(dict(task.compact(trace), fields=[p["fields"] for p in trace["phases"]]))
            attempts.append(pair)
        require(attempts[0] == attempts[1], "different cleared-work control")
    return dict(birth=row["case"][0], mode=row["mode"], gold=row["gold"], field30=row["field30"],
                item_count=len(start.ids), openings=hits, trials=len(attempts), pair=attempts[0] if attempts else [])


def _measure(root, source):
    raw, functions, table, drafts = ticket.inv._sources(root)
    carrier, scripts = task.sources(root, win.PATHS.values())
    require(carrier == raw, "counter and stations differ")
    points = ticket.points
    rows = points._projections(points.checked(source, "data/fmpointdir/db_fmpoint", points.POINTS))
    projection = b"".join(r.ljust(1024, b"\0") for r in rows[points.CASES.index("projected")])
    argument = ticket._argument(root, 1100)
    results = []
    for i in (3, 4):
        order = ticket._Order(raw, functions, table).encode_order(
            [i, 0, 1, 24], drafts[i], projection, argument, ticket.counter._Selection(raw, functions))
        for mode in MODES:
            row, data = ticket._Reload(raw, functions, table).inspect(*order, mode)
            results.append(_contact(_Contact(raw, functions), scripts, row, data))
    return results


def _expected():
    rows = []
    for i, site, target in ((3, 21, 22), (4, 22, 21)):
        origin = 1 << (i-1)
        require(win.branch.ORDERS[origin] == (site, target), "station polarity")
        ids = (*task.PRESENT, 2427, 2422)
        issued, returned = win.hand.ITEM[site], win.hand.ITEM[target]
        active = task.Start(ids + (issued,), now=(2,), end=(1,), field17=60)
        done = task.Start(ids + (returned,), end=(1, 2), field17=60)
        pair = [dict(win.hand._request(2, issued, active, 13), fields=[[8, 30], [8, 30], []]),
                dict(win.hand._delivery(returned, done, [13]), fields=[[], [], []])]
        for mode in MODES:
            complete = mode == "original"
            missing = mode == "no_field30"
            rows.append(dict(birth=i, mode=mode, gold=ticket.PAID, field30=0 if missing else origin,
                             item_count=7 if mode == "no_last_item" else 8, openings=[] if missing else [site],
                             trials=2 if complete else 0, pair=pair if complete else []))
    return rows


def report(root=None, source=None):
    require((root is None) == (source is None), "two input roots required")
    require(digest(task.report()["cases"]) == task.OBS and digest(ticket._expected()) == ticket.OBS,
            "changed input evidence")
    expected = _expected()
    rows = expected if root is None else _measure(Path(root).resolve(), Path(source).resolve())
    require(digest(rows) == OBS and serialize(rows) == serialize(expected), "changed response")
    return dict(schema="stoneage.quest.request-ticket-contact.r1", observations_sha256=OBS,
                inputs_sha256=task.OBS, readthrough_sha256=ticket.OBS, order_floor=1100, event=2,
                initial_completed=[1], work_modes=["retained", "cleared"], rows=rows,
                limits=dict(real_purchase=False, actual_start=False, walked=False, crossed=False,
                            gate_condition_proven=False, actor_item_mutation=False, actual_quest=False,
                            player_write=False, resumed_returnee=False, player_session=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    cli.add_argument("--points", type=Path)
    args = cli.parse_args()
    print(serialize(report(args.root, args.points)))
