"""Inventory boundaries of the accepted, controlled, no-resupply journeys.

Use actual admission and R2 readback, never an exception as evidence of a
missing ticket. No battle, random outcome, natural acquisition or live save.
"""
from collections import Counter

ARCHIVE = "STONEAGE-QUEST-QUIZ-CONTINUOUS-20270101.json"
BLOB = "eae9f7a8c9dde05906584f4d549cc40edb688726"
# label, initial quiz tickets, initial Janken tickets, completed floors, refused item
CASES = (
    ("exact", 7, 3, 10, None),
    ("quiz", 6, 3, 9, 2752),
    ("hand", 7, 2, 7, 2751),
    ("empty", 0, 0, 0, 2752),
)


def check(condition, message):
    if not condition:
        raise ValueError(message)


def accepted():
    from tools.stoneage_quest_exchange_sites import _load
    record = _load(ARCHIVE, BLOB)
    ref = record["observation"]
    check(record["workflow_conclusion"] == "success" and record["checks_passed"] == 7
          and ref["verified"] and ref["temporary_save_readbacks"] == 69
          and ref["successful_exits"] == 3 and ref["initial_internal_ticket_fixtures"]
          and not ref["natural_ticket_obtained"] and not ref["player_save_modified"],
          "continuous predecessor not accepted")
    return ref


def accepted_budget():
    from tools.stoneage_quest_exchange_sites import _load
    record = _load("STONEAGE-QUEST-QUIZ-TICKET-BUDGET-20270101.json",
                   "4e81df568f3591158d1d3d6414e69108f1111b95")
    check(record["workflow_conclusion"] == "success" and record["checks_passed"] == 7
          and record["observation"]["verified"], "unaccepted ticket budget")
    return record["observation"]


def initial_bag(quiz, hands):
    return {**{5+i: 2752 for i in range(quiz)},
            **{13+i: 2751 for i in range(hands)}, 17: 2479}


def projection(reference, bag):
    """Keep the witnessed movement and outcomes. Recompute every carried slot."""
    bag = dict(bag)
    events = []
    for original in reference["events"]:
        event = dict(original)
        kind = event["kind"]
        if kind in ("ordinary_approach", "classic_transfer"):
            events.append(event)
            continue
        if kind == "purchase":
            bag[next(i for i in range(5, 20) if i not in bag)] = event["item"]
        elif kind == "entrance":
            external = events[0]["item"]
            slot = min(i for i, item in bag.items() if item == external)
            event["removed"] = [[slot, bag.pop(slot)]]
        elif kind in ("quiz", "janken"):
            ticket = 2752 if kind == "quiz" else 2751
            slots = [i for i, item in bag.items() if item == ticket]
            if not slots:
                return events, (event["floor"], ticket)
            del bag[min(slots)]
            if event.get("reward") is not None:
                bag[next(i for i in range(5, 20) if i not in bag)] = event["reward"]
        else:
            check(kind == "exit", "unknown continuous event")
            event["removed"] = []
            for item in (2751, 2752, 2754):
                for i in sorted(k for k, value in bag.items() if value == item):
                    event["removed"].append([i, bag.pop(i)])
        event["after"] = sorted([k, v] for k, v in bag.items())
        events.append(event)
    check(events[-1]["kind"] == "exit" and bag == {17: 2479}, "incomplete exit")
    return events, None


def refused_twice(journey, floor, ticket):
    """Prove valid owner, position and targets before and after disk reload."""
    from tools import stoneage_quest_quiz_corridor_continuous as base
    quiz = ticket == 2752
    controller, key, _ = (journey.quiz_contact if quiz else journey.janken_contact)(floor)
    contact = controller._current if quiz else controller._contact
    check(journey.state.player_position.floor_id == floor and not base.counts(journey.state)[ticket],
          "different refusal position or inventory")
    unchanged = base.encode_local_runtime_session(journey.state)
    for attempt in range(2):
        if attempt:
            journey._save("refused")
        state = journey.state
        visible = journey._visible(key)
        check(contact(key, state, visible, all_targets=True), "invalid contact cannot prove shortage")
        check(controller.open(key, state, visible) is None, "missing ticket admitted")
        journey._idle()
        check(base.encode_local_runtime_session(journey.state) == unchanged,
              "denied admission changed state")
    return base.quiz.bindings.xyz(journey.state.player_position)


def owner_pair(walk, floor):
    rows = [s for s in walk["sites"] if s["site"][0] == floor]
    expected = {810: [1, 2], 850: [4, 5]}
    check(floor in expected and [s["key"] for s in rows] ==
          [["quiz/quiz.create", n] for n in expected[floor]], "wrong terminal pair")
    for i, row in enumerate(rows):
        check(row["site"] == [floor, 29-i, 16] and row["stand"] == [floor, 29-i, 17]
              and row["facing"] == 0, "incorrect source stand")
    return rows


def visit_pair(journey, root):
    """An independent walk from the actual pre-exit readback, never a new placement."""
    from hashlib import sha256
    from tools import stoneage_quest_quiz_corridor_continuous as base
    from tools import stoneage_quest_exchange_runtime as runtime
    from tools.stoneage_quest_exchange_inputs import checked
    from tools.stoneage_quest_exchange_sites import _load
    from tools.stoneage_quest_first_counter_walk import readback

    source = _load("STONEAGE-QUEST-REQUEST-QUIZ-WALK-20261226.json",
                   "5ec93a53188c218651e87b1ddcd57acd3e1310ec")
    npc = runtime.read(runtime.NPC)
    creates = runtime.indexed(npc["create_rows"])
    files = {r[0]: tuple(r[1:3]) for r in npc["source_files"]}
    initial = state = journey.state
    prior = base.encode_local_runtime_session(initial)
    floor = initial.player_position.floor_id
    branch = journey.spec["first"]
    check(floor == (850 if branch == 840 else 810) and
          base.numeric_bag(state) == [[5, 2754], [17, 2479]], "different terminal or reward")
    legs = []
    for i, row in enumerate(owner_pair(source, floor)):
        key = tuple(row["key"])
        script = ("quiz/equiz_01", "quiz/equiz_02")[i]
        create = creates[key]
        raw = checked(root, "data/npc/" + key[0], files[key[0]])
        checked(root, "data/npc/" + script, files[script])
        check(sha256(raw[create[2]:create[3]]).hexdigest() == create[4] == row["block_sha256"]
              and create[5] == floor and create[7] == row["site"][1:]*2
              and create[10:12] == [4, "changeevent"]
              and create[15] == [[script, "EXACT_SAME_NPC_SUBTREE_PATH", row["script_sha256"]]]
              and files[script][1] == row["script_sha256"], "different original pair identity")
        site = runtime.Site(key, files[key[0]][1], create[4], *row["site"], create[6])
        goal = base.MapPosition(*row["stand"])
        path, _, _ = base.same_floor_path(journey.graph, state.player_position, [goal], journey.allowed)
        check(path and (not i or len(path) == 1), "different adjacent owner route")
        state = base.walk(journey.facade, state, path)
        for attempt in range(2):
            if attempt:
                state = readback(journey.facade, f"quiz-owners-{branch}-{i}", state)
            obj = runtime._live_object(journey.pack.live_gate, site)
            visible = base.quiz._visible(journey.facade, journey.pack, state, journey.app.size)
            check(state.player_position == goal and state.player_state == initial.player_state
                  and state.world_flags == initial.world_flags and obj is not None
                  and key in visible and journey.pack.source_present(key)
                  and [o for o in journey.registry.query(obj.position).objects
                       if o.kind == runtime.CHARACTER] == [obj], "terminal owner or carried state drift")
        legs.append(dict(key=list(key), stand=row["stand"], commands=len(path),
                         command_sha256=base.digest([base.quiz.bindings.xyz(p) for p in path])))
    check(journey.state is initial and base.encode_local_runtime_session(initial) == prior,
          "contact walk changed ordinary exit state")
    return dict(branch=branch, start=base.quiz.bindings.xyz(initial.player_position),
                legs=legs, readbacks=2, interaction=False, event_changed=False, pet_granted=False)


def run_case(journey, spec, ref, case, root):
    from tools import stoneage_quest_quiz_corridor_continuous as base
    label, quiz, hands, completed, missing = case
    bag = initial_bag(quiz, hands)
    expected, stop = projection(ref, bag)
    journey.save_prefix = "quiz-budget-" + label
    floors, initial, position, original = journey.enter(spec, bag)
    check(position == ref["start"] and base.numeric_bag(initial) == sorted([k,v] for k,v in bag.items()),
          "budget initial fixture drift")
    for i in range(completed):
        journey.advance(floors[i], floors[i+1])
    visit = None
    if missing is None:
        check(stop is None and completed == 10, "unexpected shortage")
        visit = visit_pair(journey, root)
        journey.gate((base.gates.free.CREATE, spec["exit"]), "exit", cleanup=(2754,))
        end = base.quiz.bindings.xyz(journey.state.player_position)
        check(end == ref["final_position"] and base.numeric_bag(journey.state) == [[17, 2479]],
              "exact-budget exit drift")
    else:
        check(stop == (floors[completed], missing), "different shortage forecast")
        end = refused_twice(journey, *stop)
        check(base.numeric_bag(journey.state) == next(e["after"] for e in reversed(expected) if "after" in e),
              "refused inventory drift")
    check(journey.events == expected and journey.saves == 3 + 2*completed
          and journey.commands == sum(e.get("commands", 0) for e in expected)
          and journey.state.player_state.character.fields["gold"] == ref["final_gold"]
          and base.encode_local_runtime_session(initial) == original,
          "different continuous prefix, fee, save count or initial state")
    journey._idle()
    return dict(visit=visit, branch=spec["first"], case=label, initial_quiz=quiz, initial_janken=hands,
                completed=completed, refused_item=missing, position=end, gold=ref["final_gold"],
                bag=base.numeric_bag(journey.state), readbacks=journey.saves, commands=journey.commands,
                event_sha256=base.digest(journey.events), refusals=0 if missing is None else 2)


def verify(app, facade, pack, workspace, root, free, issuer, observed):
    from tools import stoneage_quest_quiz_corridor_continuous as base
    from tools.stoneage_map_world_desktop import SAVE_KEY
    from tools.stoneage_quest_exchange_joint_smoke import _disposable_only
    _disposable_only(app, facade, workspace)
    ref = accepted()
    check(observed == ref, "continuous predecessor drift")
    registry = facade.coordinator.occupancy_registry
    before, save = dict(registry.objects), facade.save_revision(SAVE_KEY)
    rows = []
    for spec, branch in zip(base.BRANCHES, ref["branches"], strict=True):
        check(branch["branch"] == spec["first"] and
              projection(branch, base.FIXTURE_BAG) == (branch["events"], None),
              "baseline inventory accounting mismatch")
        for case in CASES:
            journey = base.Journey(app, facade, pack, root, free, issuer)
            row = run_case(journey, spec, branch, case, root)
            check(dict(registry.objects) == before and facade.save_revision(SAVE_KEY) == save,
                  "budget trial changed existing world or save")
            rows.append(row)
    check(len(rows) == 12 and Counter(r["refused_item"] for r in rows) == {None: 3, 2751: 3, 2752: 6},
          "different ticket budget coverage")
    return dict(verified=True, rows=rows,
                owner_readbacks=sum(r['visit']['readbacks'] for r in rows if r['visit']),
                successful_exits=sum(r["refused_item"] is None for r in rows),
                refusals=sum(r["refusals"] for r in rows), readbacks=sum(r["readbacks"] for r in rows),
                controlled_outcomes=True, initial_fixtures=True, natural_ticket_obtained=False,
                actual_battle=False, actual_drop=False, production_handler_enabled=False,
                registry_modified=False, player_save_modified=False, private_text_exported=False)
