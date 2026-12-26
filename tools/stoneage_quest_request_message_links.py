"""Compare already locked opening and transfer observations. No route is built."""
from tools import stoneage_quest_request_message_credits as credits
from tools import stoneage_quest_request_message_credits_lab as credit_lab
from tools import stoneage_quest_request_message_flags as flags
from tools import stoneage_quest_request_other_accept as other
from tools import stoneage_quest_request_quiz as quiz
from tools import stoneage_quest_request_routes as routes
from tools import stoneage_quest_request_sequence as sequence
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_relay import serialize


def _silent():
    doc = flags.collect()
    cases = flags._cases(flags._targets(), doc["inputs"])
    return {tag: (state, row) for (key, tag, state, _), row in zip(cases, doc["observations"], strict=True)
            if key == flags.SEVEN}


def _seven(samples, transfer, origins):
    side = transfer["numbered_message"]
    earlier = dict(zip(routes.transfer.SIDE, side["openings"], strict=True))
    # Earlier active controls also held other items. Compare identical inputs only.
    for tag in ("base", "absent", "ended"):
        state, row = samples[tag]
        require(row["header"] is None and earlier[state] ==
                [row[k] for k in ("selected", "stop", "reads", "ops", "post")], "silent control mismatch")
    start, base = samples["base"]
    active, repeat = samples["active"]
    require(start == routes.transfer.A and not start.now and base["ops"] == repeat["ops"] == [["take", 7]]
            and base["post"] == _post(active) == repeat["post"] and repeat["header"] is None,
            "activation or reassertion changed")
    cancel, accept = side["follow"], transfer["main"][0]
    require(cancel["selected"][0] == accept["selected"][0] and cancel["headers"][0] == [12, 232]
            and cancel["changes"] == [[1, [["clear", 7], ["field17", 19]]]]
            and not cancel["requested"] and cancel["post"] == [_post(start)[0], [], [], start.level, 19]
            and accept["headers"][0] == [12, 234] and accept["requested"] == [2425]
            and accept["post"] == _post(routes.transfer.B), "cancellation confused with acceptance")
    sources = []
    for name in ("from23", "from24"):
        first, second = origins[name][:2]
        require(not first["before"] and first["after"] == start.ids == second["before"]
                and first["post_now"] == second["now"] == (first["event"],)
                and second["path"] == routes.transfer.PATHS[1] and second["event"] == 7
                and second["after"] == routes.transfer.B.ids, "different controlled origin")
        sources.append(first["event"])
    return dict(input=list(start.ids), controlled_origins=sources, silent_post=base["post"],
                follow_header=cancel["headers"][0], follow_requested=cancel["requested"],
                ordinary_header=accept["headers"][0], ordinary_requested=accept["requested"])


def _offer():
    doc = other.collect()
    targets = other._targets(other.index.collect()[1])
    target, = [r for r in targets.values() if r["number"] == 47]
    require(target["script"] == other.QUIZ and target["group"] == "other_number", "wrong offer owner")
    cases = other._cases(other._terms_for(targets, doc["supplements"]))
    trials = {tag: (state, row) for (p, tag, state, _), row in zip(cases, doc["observations"], strict=True)
              if p == target["script"]}
    state, offer = trials.pop("full")
    require(offer["selected"] == [target["ordinal"], 1] and offer["declined"]
            and len(trials) == 3 and all(r["stop"] == "_rand" for _, r in trials.values()),
            "unconfirmed offer controls")
    return state


def _forty_seven(rows, controls, required):
    changed = [(key, tag, row) for key, r in rows.items() for tag, state, row in credit_lab._variants(r)
               if 47 in row["post"][1] and 47 not in state.now]
    require(len({k for k, _, _ in changed}) == 1 and [tag for _, tag, _ in changed] == ["primary", "one_free"],
            "different group or capacity")
    key = changed[0][0]
    base = rows[key]
    require(key == (quiz.GIVE, 2, 1) and base["roster"] and base["input"] == controls["end1"]["post"]
            and controls["end1"]["selected"][0] != base["selected"] and not controls["end1"]["changes"],
            "roster control conflated")
    require(_post(required) == controls["with47_1"]["post"] and required.ids == (2759,)
            and base["post"][1:] == _post(required)[1:], "different prerequisite")
    for _, _, row in changed:
        require(row["selected"] == list(key[1:]) and row["requested"] == [2753]
                and row["post"][0][-1] == [row["inserted"][0], 2753]
                and not set(required.ids).intersection(n for _, n in row["post"][0]),
                "opening cannot supply the independent offer")
    grants = sum(required.ids[0] in b["item_numeric_refs"].get("GetItem", [])
                 for b in frozen_catalogue()["source_event_blocks"])
    require(grants == 0, "review new fixed-catalogue grant")
    return dict(group=list(key), observations=len(changed), inserted=[r["inserted"][0] for _, _, r in changed],
                issued=base["requested"], offer_required=list(required.ids), catalogue_grants=grants)


def report():
    route_doc = routes.load_report()
    routes.verify(route_doc)
    origins = sequence.verify(sequence.load_report())
    return dict(schema="stoneage.quest.request-message-links.r1",
                sources=[m.BLOB for m in (flags, routes, sequence, credits, quiz, other)],
                seven=_seven(_silent(), route_doc["observation"]["transfer"], origins),
                forty_seven=_forty_seven(credits.by_group(), quiz.load_report()["observations"]["controls"], _offer()),
                limits=dict(natural_acquisition=False, continuous_route=False, same_number_authorization=False,
                            confirmed_47=False, player_write=False))


if __name__ == "__main__":
    print(serialize(report()))
