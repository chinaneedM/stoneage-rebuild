"""Check the interrupted voucher exchange against the carried physical slots.

Only the level and bag come from the disposable walk. Other actor fields, the
wallet and flags retain the accepted service-test fixtures. The existing probe
stops before the random-item service can run. No interim inventory is committed.
"""
from tools import stoneage_quest_event47_evidence as evidence
from tools import stoneage_quest_quiz_voucher_contact as desks
from tools import stoneage_quest_quiz_corridor_continuous as route
from tools import stoneage_quest_quiz_ticket_budget as budget
from tools import stoneage_quest_request_service_decisions as service
from tools.stoneage_quest_exchange_joint_smoke import _disposable_only
from tools.stoneage_quest_quiz_return_access import restore, encode
from tools.stoneage_map_world_desktop import SAVE_KEY

require = evidence.require


def replay(probe, script, case, inventory, reference):
    """Use the original branch/decline/continue sequence with a sparse bag."""
    start = case["state"]
    template, work = probe.start(start)
    require(start.ids == (2754,) and template == {5:(2754,1)} and not case["roster"]
            and inventory == [[5,2754],[17,2479]], "different voucher or control slots")
    bag = {slot:(item,1) for slot,item in inventory}
    before = probe.state(bag)
    require(before[0] == inventory and before[1:] == probe.state(template)[1:],
            "sparse slot conversion changed inputs")
    phases, reads = [], []
    header = None
    for reply, expected in zip((None,8,4,1), reference[0], strict=True):
        result, after, following, trace = service._stage(probe, script, bag, work, header, reply)
        require(result == expected, "carried voucher prefix differs from archived control")
        phases.append(result)
        reads.append(trace)
        if reply == 1:
            require(result[4] == service.RANDOM and result[5:] == [[["remove"]],[5],[1005]]
                    and after is None and following is None, "missing interruption before reward")
        elif reply == 8:
            require(result[3] is None and probe.state(after) == before, "decline changed sparse input")
        else:
            require(probe.state(after) == before and result[3] ==
                    (service.OFFER if reply is None else service.FINAL), "unqualified continuation")
            bag, work, header = after, following, result[3]
    require(service.digest(reads) == reference[1], "different flag or team reads")
    return dict(trace_sha256=service.digest([phases,reads]), cleared_before_stop=phases[-1][6],
                declined_without_effect=True, stopped_before_service=True, successor_available=False)


def verify(app, facade, pack, workspace, root, visits):
    _disposable_only(app, facade, workspace)
    require(visits == evidence.voucher_visits(), "changed voucher visit")
    raw, scripts = service.sources(root,[desks.SCRIPT])
    trials = service._load(service.NAME,service.BLOB)["trials"]
    cases = service.cases()
    symbols = service.symbols(raw)
    before = dict(facade.coordinator.occupancy_registry.objects)
    player = facade.save_revision(SAVE_KEY)
    rows = []
    budgets = budget.accepted_budget()["rows"]
    for row in visits["rows"]:
        ordinal = row["comparison_section"]
        i = 48 + ordinal
        case, ref = cases[i], trials[i]
        require(ordinal in (0,1,2) and case["script"] == desks.SCRIPT and case["ordinal"] == ordinal
                and case["state"].level == row["level"] and case["service"] == "GetRandItem",
                "wrong physical section, level or service")
        # Match the accepted numerical baseline before varying its physical bag.
        probe = service.pets._ReadOnlyProbe(raw,symbols)
        probe.allowed_flags = frozenset(case["state"].now + case["state"].end) | service.ordinary.FLAGS
        require(service._trial(probe,scripts[desks.SCRIPT],case) == ref, "voucher control drift")
        key = f"quiz-voucher-contact-{row['branch']}"
        paid = evidence.one(budgets, case="exact", branch=row["branch"])
        state, original = restore(facade,key,row["stand"],row["level"],paid["gold"],row["bag"])
        results = []
        for _ in range(2):
            terminal = facade.continue_game(key)
            require(terminal == state and not terminal.world_flags, "different voucher save")
            results.append(replay(probe, scripts[desks.SCRIPT], case, route.numeric_bag(terminal), ref))
            require((facade.save_revision(key),encode(facade.continue_game(key))) == original
                    and encode(terminal) == original[1] and facade.save_revision(SAVE_KEY) == player
                    and before == dict(facade.coordinator.occupancy_registry.objects),
                    "interrupted exchange affected a save or the registry")
        require(results[0] == results[1], "different retry prefix")
        rows.append(dict(branch=row["branch"], level=row["level"], ordinal=ordinal, bag=row["bag"],
                         owner=row["owner"], reference_index=i, attempts=len(results), save_unchanged=True,
                         **results[0]))
    return dict(verified=True, rows=rows, reference_trials=3, interrupted_trials=6,
                synthetic_non_inventory_fields=True, reward_service_executed=False,
                voucher_committed=False, reward_granted=False, natural_route_verified=False,
                player_save_modified=False, private_text_exported=False, production_handler_enabled=False)
