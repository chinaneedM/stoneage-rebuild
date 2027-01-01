"""Read-only contact tests on five disposable saves from the same run.

The ordinary gate controller deliberately excludes all three special owners.
Its refusal does not establish the native selector outcome. The 812 walks
start on 812 itself and cannot establish an incoming transfer.
"""
from tools import stoneage_quest_event47_evidence as evidence
from tools import stoneage_quest_exchange_runtime as runtime
from tools import stoneage_quest_quiz_corridor_continuous as route
from tools import stoneage_quest_quiz_812_walk as terminal
from tools import stoneage_quest_quiz_ticket_budget as budget
from tools.stoneage_quest_quiz_return_access import restore, encode, xyz
from tools.stoneage_quest_exchange_joint_smoke import _disposable_only
from tools.stoneage_map_world_desktop import SAVE_KEY

require = evidence.require
Point = route.MapPosition


def owners(root, free):
    """Check exact CREATE and live-facing data even for the unvisited 830."""
    originals = [c for c, _ in route.gates.free.sources(root)]
    require(originals == free["configurations"] and not free["event_gate_executed"],
            "different source controls")
    creates = runtime.indexed(runtime.read(runtime.NPC)["create_rows"])
    found = {}
    for c in originals:
        if c["kind"] != "event_held":
            continue
        key = tuple(c["key"])
        floor, x, y = c["position"]
        row = creates[key]
        require(row[9] == 1 and row[10] in range(8) and row[11] == "npcgen_warpman"
                and c["target"] == [812,29,20] and c["delitem"] is None,
                "special source direction or target")
        site = runtime.Site(key, route.gates.free.CREATE_PIN[1], row[4], floor, x, y, row[6])
        stand = Point(floor, *route.gates.front_cell(dict(direction=row[10], xy=(x,y)), 1))
        require(floor not in found, "duplicate special owner")
        found[floor] = (site, stand, c)
    require({f: v[0].key[1] for f,v in found.items()} == {810:16,830:77,850:137},
            "different special gate locations")
    return found


def check_hold(j, site, config):
    terminal.contact(j.app, j.facade, j.pack, site, j.state)
    visible = j._visible(site.key)
    original = encode(j.state)
    require(site.key not in j.gates.source and j.gates.pending is None
            and route.gates.debit_plan(config, j.state, j.gates.views) is None
            and j.gates.open(site.key, j.state, visible) is None
            and j.gates.pending is None and encode(j.state) == original,
            "ordinary controller accepted or changed special contact")
    j._idle()


def check_quiz(j):
    key = j.quiz._sources[812]["key"]
    visible = j._visible(key)
    original = encode(j.state)
    require(not route.counts(j.state)[2753]
            and j.quiz._current(key, j.state, visible, all_targets=True)
            and j.quiz.open(key, j.state, visible) is None and encode(j.state) == original,
            "invalid 812 contact or unexpected second quiz admission")
    j._idle()


def verify(app, facade, pack, workspace, root, free, issuer, exact, visits):
    _disposable_only(app, facade, workspace)
    data = evidence.sources()
    require(free == data["gates"] and exact == budget.accepted_budget()
            and visits == evidence.receipt_812(), "different special access predecessors")
    sites = owners(root, free)
    original_world = dict(facade.coordinator.occupancy_registry.objects)
    player = facade.save_revision(SAVE_KEY)
    approaches, inside = [], []

    def start(key, position, level, gold, bag, spec):
        state, original = restore(facade, key, position, level, gold, bag)
        j = route.Journey(app, facade, pack, root, free, issuer)
        j.state, j.spec, j.save_prefix = state, spec, "quiz-special-" + key
        return j, original

    def finish(j, key, original):
        j._idle()
        require((facade.save_revision(key), encode(facade.continue_game(key))) == original
                and facade.save_revision(SAVE_KEY) == player
                and dict(j.registry.objects) == original_world, "changed prior save or world")
        return dict(source_save=key, bag=route.numeric_bag(j.state), steps=j.commands,
                    readbacks=j.saves, events=j.events)

    for spec in route.BRANCHES:
        first = spec["first"]
        row = evidence.one(exact["rows"], case="exact", branch=first)
        position = row["visit"]["legs"][-1]["stand"]
        site, stand, config = sites[position[0]]
        key = f"quiz-owners-{first}-1"
        j, original = start(key, position, spec["level"], row["gold"], [[5,2754],[17,2479]], spec)
        j.approach([stand])
        check_hold(j, site, config)
        j._save("hold")
        check_hold(j, site, config)
        approaches.append(dict(branch=first, owner=list(site.key), stand=xyz(stand),
                               ordinary_scope_holds=2, **finish(j, key, original)))

    # Confirm the declared landing is connected to the quiz stand by walking
    # in BOTH directions. No player placement at the landing or gate call.
    target = Point(*sites[810][2]["target"])
    for row in visits["rows"]:
        key = f"quiz-world-fixture-{row['source_readback']}"
        j, original = start(key, row["source"], 1, 99, row["inventory"], dict(first=812))
        j.approach([target])
        j._save("target")
        j.approach([Point(*row["source"])])
        check_quiz(j)
        j._save("quiz")
        check_quiz(j)
        inside.append(dict(mode=row["mode"], quiz_refusals=2, **finish(j, key, original)))
    require([r["owner"][1] for r in approaches] == [16,16,137]
            and len(inside) == 2 and inside[0]["events"] == inside[1]["events"],
            "unwitnessed gate or inconsistent 812 walk")
    return dict(verified=True, approaches=approaches, inside=inside, source_only=[830],
                temporary_readbacks=sum(r["readbacks"] for r in approaches + inside),
                special_selector_executed=False, special_warp_executed=False, event_triggered=False,
                natural_route_verified=False, production_handler_enabled=False,
                player_save_modified=False, registry_modified=False, private_text_exported=False)
