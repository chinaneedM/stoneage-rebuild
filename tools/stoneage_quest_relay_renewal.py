"""Replay the later 2603 request with the previous exact numeric end states.

The counter revisit and recipient confirmation are alternative tests, not a
travel route. The existing probe stops before random item creation. Neither
branch is written to a session or taken as evidence of real inventory or flags.
"""
from tools import stoneage_quest_relay_evidence as archived
from tools import stoneage_quest_request_condition_coverage as coverage
from tools import stoneage_quest_request_message_debits as debit
from tools import stoneage_quest_request_service_decisions as service
from tools import stoneage_quest_request_unnumbered as issuer
from tools.stoneage_quest_request_relay import FROM, TO

require = archived.require


def states(data):
    relay = data["relay"]["observation"]["main"]
    chains = data["sequence"]["observation"]["entrance"]["chains"]
    yield "relay", relay[-1]["post"]
    yield "before_interlock", chains["relay_first"][6]["post"]
    for name in ("relay_first","interlock_first"):
        yield name, chains[name][-1]["post"]


def start(snapshot):
    slots, now, end, level, field = snapshot
    require([p[0] for p in slots] == list(range(5,5+len(slots))), "non-contiguous predecessor")
    result = issuer.Start(tuple(p[1] for p in slots),tuple(now),tuple(end),level,field)
    require(issuer._post(result) == snapshot, "lossy reconstruction")
    return result


def revisit(probe, script, snapshot):
    record, bag, _ = probe.step(script, *probe.start(start(snapshot)), None,None,None)
    require(not record["writes"] and not record["prices"] and probe.gold == probe.fixture_gold,
            "revisit changed wallet")
    return dict(stop=record["stop"], checks=record["checks"],
                groups=record["returns"]["ExChangeManEventCheck"], header=record["header"],
                ops=probe.ops, cleared=record["cleared"], credit=record["requested"],
                inserted=record["inserted"], post=probe.state(bag))


def observe(probe, receiver, scripts, snapshot, grant, reopen, reference):
    """Every branch starts from the same grant. Only the issued slot varies."""
    slot = 5+len(snapshot[0])
    post = [snapshot[0]+[[slot,2603]], *snapshot[1:]]
    decline = issuer.compact(issuer.talk(probe,scripts[FROM],*probe.start(start(snapshot)),option=8)[0])
    require(decline["post"] == snapshot and decline["selected"][0] == [4,2]
            and decline["replies"] == [32,8] and not decline["changes"], "unexpected refusal")
    accepted = issuer.compact(issuer.talk(probe,scripts[FROM],*probe.start(start(snapshot)))[0])
    require(accepted == dict(grant, inserted=[slot], post=post), "different unnumbered grant")
    held = accepted["post"]
    removed = revisit(probe, scripts[FROM], held)
    require(removed == dict(reopen, cleared=[slot], post=snapshot), "different issuer revisit")
    # Fork BEFORE the contact that removed the voucher. Do not restore an item.
    case = dict(reference, state=start(held))
    scans, reads = service._trial(receiver,scripts[TO],case)
    expected = service._load(service.NAME,service.BLOB)["trials"][58]
    require(scans[:-1] == expected[0][:-1] and scans[-1][:6] == expected[0][-1][:6]
            and scans[-1][4] == service.RANDOM and scans[-1][6] == [slot]
            and len(scans[-1][7]) == 1 and reads == expected[1], "different recipient stop")
    return dict(before=snapshot, accepted=held, inserted=slot, decline_unchanged=True,
                issuer_open_removed=removed["cleared"], issuer_post=removed["post"],
                recipient_declined=True, recipient_confirm_removed=scans[-1][6],
                recipient_stopped=True, recipient_successor=False,
                trace_sha256=service.digest([decline,accepted,removed,scans,reads]))


def verify(root):
    archived.report()
    data = archived.records()
    raw, scripts = issuer.sources(root, (FROM,TO))
    symbols = issuer.symbols(raw)
    probe = issuer._Probe(raw,symbols)
    receiver = service.pets._ReadOnlyProbe(raw,symbols)
    case = service.cases()[58]
    require(case["script"] == TO and case["ordinal"] == 4 and case["group"] == 1
            and not case["roster"], "unexpected service reference")
    receiver.allowed_flags = service.ordinary.FLAGS | frozenset((4,32,33,34,41,42,105,172,173))
    grant = coverage.load_report()["second_unnumbered"][FROM+"#4"]
    reopen, = [r for r in debit.load_report()["openings"]
               if r.get("post") == [[],[],[4,32,33,34],1,20] and r["checks"] == [3,3]]
    baseline = [[],[],[4,32,33,34],1,20]
    rows = []
    for name, snapshot in [("control",baseline), *states(data)]:
        first = observe(probe,receiver,scripts,snapshot,grant,reopen,case)
        require(first == observe(probe,receiver,scripts,snapshot,grant,reopen,case),
                "inconsistent 2603 branches")
        rows.append(dict(case=name, **first))
    require([r["inserted"] for r in rows] == [5,8,8,9,9], "different carried positions")
    return dict(verified=True, rows=rows, repeat_count=2, synthetic_services=True,
                sentinel_semantics_proven=False, travel_verified=False, random_service_executed=False,
                reward_granted=False, player_save_modified=False, production_handler_enabled=False,
                private_text_exported=False)
