"""Compare pinned relay controls with the existing disposable relay lab.

One script observation can correspond to two local desks. Opening a local
page requires the complete expected fixture. The receipt alone never grants
that permission. The older lab does not store field 17.
"""
from collections import Counter, defaultdict
from dataclasses import replace

from tools import stoneage_quest_request_relay as relay
from tools import stoneage_quest_request_relay_lab as lab
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_relay import serialize


def _local(start):
    require(start.level == 1 and start.field17 == 20, "unreviewed actor fields")
    return lab.base._State(start.ids, start.now, start.end)


def _compare(snapshot, post):
    slots, now, end, level, field17 = post
    player = snapshot.session.player_state
    actual = sorted([[k.value+5, v.template_id.value] for k, v in player.inventory.items()])
    flags = lab.base._flags(lab.base._State((), tuple(now), tuple(end)))
    require(serialize(actual) == serialize(slots) and flags == snapshot.session.world_flags
            and player.character.fields == {"level": level, "gold": 99} and field17 == 20,
            "wrong relay inventory, flags or actor")


def _held(cases, rows, main):
    # Indexed by the input fields available in both sources, before looking
    # at a result. The local checks use two distinct fixed delivery sites.
    starts = {(c.path, _local(c.start)): c.tag for c in cases.values()
              if not c.fault and not c.drift and c.option == 4}
    matched, extra = defaultdict(list), []
    for i, (label, state, site) in enumerate(lab._controls()):
        path = relay.FROM if site in lab._legs()[0].sites else relay.TO
        tag = starts.get((path, state))
        if tag is None:
            require(label == "full" and state.ids == (2479,)*15 and not state.now
                    and state.end in ((4, 32), (4, 32, 33)), "unexpected local-only control")
            extra.append(list(state.end))
        else:
            matched[tag].append(site.floor)
        with lab._Trial(control=i) as trial:
            initial = trial.store.load(lab.SLOT)
            for _ in range(2):
                require(trial.snapshot == lab._fixture(state, site) and trial.clean()
                        and trial.open(site.key) == "held" and trial.respond(site.key, None, 32) == "stale",
                        "local control admitted")
                trial.reload()
                require(trial.store.load(lab.SLOT) == initial and trial.clean(), "held fixture changed")

    expected = {"no-prerequisite": [6000], "unearned": [41, 42], "full": [6000]}
    differences = []
    for i in (1, 3, 5):
        for kind, copies in (("missing-now", 1), ("duplicated", 2)):
            tag = f"{i}-{kind}"
            expected[tag] = [41, 42]
            case, row = cases[tag], rows[tag]
            leg = lab._legs()[i]
            old = replace(leg.before, now=()) if copies == 1 else replace(
                leg.before, ids=leg.before.ids + (2603,))
            slots = [s for s, n in enumerate(case.start.ids, 5) if n == 2603]
            # Both controls finish with the same inventory and flags as the
            # normal delivery. Their inputs and debit counts are different.
            require(_local(case.start) == old and len(slots) == copies and row["cleared"] == slots
                    and row["inserted"] == slots[:1] and row["requested"] == [leg.after.ids[-1]]
                    and row["selected"] == main[i]["selected"] and row["stop"] == "return"
                    and serialize(row["post"]) == serialize(main[i]["post"]), "wrong delivery contrast")
            differences.append(dict(tag=tag, event=leg.event, active=list(case.start.now),
                                    cleared=slots, grant=[slots[0], leg.after.ids[-1]],
                                    completed=row["post"][2], locally_held_at=matched[tag]))
    for tag in ("no-prerequisite", "unearned", "full"):
        require(not rows[tag]["changes"] and rows[tag]["post"] == _post(cases[tag].start),
                "changed control baseline")
    require(dict(matched) == expected and extra == [[4, 32], [4, 32, 33]], "relay control pairing")
    return matched, extra, differences


def _attempt(trial, leg, site, case, row):
    """Compare a failed draft or external bag change with its own control."""
    require(_local(case.start) == leg.before and case.path == (relay.FROM if leg.pages == lab.ASK else relay.TO),
            "wrong callback input")
    initial = trial.store.load(lab.SLOT)
    page, button = lab._before_commit(trial, leg, site)
    if case.fault:
        draft = lab._stage(trial.snapshot, leg, case.fault)
        _compare(draft, row["post"])
        require(not row["inserted"] and bool(row["cleared"]) == (leg.pages == lab.GIVE)
                and trial.respond(site.key, page, button, fault=case.fault) == "aborted",
                "failed grant committed")
    else:
        phase, ids = case.drift
        changed = replace(leg.before, ids=ids)
        require(phase == leg.commit_page+1 and not row["changes"] and not row["cleared"]
                and row["post"] == _post(replace(case.start, ids=ids)), "external change counted as debit")
        trial.snapshot.session.player_state.inventory = lab._fixture(changed, site).session.player_state.inventory
        require(trial.respond(site.key, page, button) == "stale", "changed bag admitted")
    trial.reload()
    require(trial.clean() and trial.store.load(lab.SLOT) == initial
            and trial.respond(site.key, page, button) == "stale", "lost input or reused page")


def _replay(cases, rows, main):
    # One legal local course, alternating the desk on the three deliveries.
    # Interrupted branches all start again at the same saved step.
    seen = set()
    with lab._Trial() as trial:
        for i, leg in enumerate(lab._legs()):
            site = leg.sites[(i//2) % len(leg.sites)]
            require(trial.approach(site.key), "missing relay fixture")
            tags = [f"{i}-factory", f"{i}-insert"]
            if not i or leg.pages == lab.GIVE:
                tags.append(f"{i}-removed" if i else "fills")
            for tag in tags:
                _attempt(trial, leg, site, cases[tag], rows[tag])
                seen.add(tag)

            page, button = lab._before_commit(trial, leg, site)
            result = trial.respond(site.key, page, button)
            if leg.pages == lab.ASK:
                for header, reply in lab.ASK[2:]:
                    require(result.header == header, "wrong receipt")
                    result = trial.respond(site.key, result, reply)
            require(result == ("closed" if leg.pages == lab.ASK else "committed"), "retry failed")
            trial.reload()
            require(trial.clean() and trial.snapshot == lab._fixture(leg.after, site), "changed main step")
            _compare(trial.snapshot, main[i]["post"])
            if leg.pages == lab.ASK:
                tag = f"{i+1}-refuse-stop"
                require(_local(cases[tag].start) == leg.after and rows[tag]["replies"] == [8, 1]
                        and not rows[tag]["changes"] and trial.open(site.key) == "held", "active recontact")
                seen.add(tag)

        for tag, leg in (("later-branch", lab._legs()[0]), ("finished", lab._legs()[-1])):
            require(not rows[tag]["changes"] and rows[tag]["post"] == _post(cases[tag].start),
                    "changed terminal comparison")
            for site in leg.sites:
                require(trial.approach(site.key) and trial.open(site.key) == "complete", "local replay")
                _compare(trial.snapshot, rows[tag]["post"])
            seen.add(tag)
    return seen


def summary():
    doc = relay.load_report()
    relay.verify(doc)
    main, rows = (doc["observation"][k] for k in ("main", "controls"))
    cases = {c.tag: c for c in relay.controls()}
    matched, extra, differences = _held(cases, rows, main)
    replayed = _replay(cases, rows, main)
    require(set(matched).isdisjoint(replayed) and len(replayed) == 21
            and set(rows) - set(matched) - replayed == {"last-slot"}
            and rows["last-slot"]["inserted"] == [19], "unpaired controls")
    faults = Counter(cases[k].fault for k in replayed if cases[k].fault)
    return dict(schema="stoneage.quest.request-relay-guards.r1", source=relay.BLOB,
                controls=len(rows), paired_controls=len(matched)+len(replayed),
                local_held=sum(map(len, matched.values())) + len(extra), held_by_control=dict(matched),
                local_only_full_end=extra, observation_only=["last-slot"], awarded_but_held=differences,
                local_aborts=dict(faults), external_changes_rejected=sum(bool(cases[k].drift) for k in replayed),
                successful_retries=len(main), limits=dict(field17_stored=False, native_guard=False,
                    native_rollback=False, live_travel=False, repeated_reward=False, player_write=False))


if __name__ == "__main__":
    print(serialize(summary()))
