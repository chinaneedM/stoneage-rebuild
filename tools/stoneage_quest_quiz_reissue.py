"""Read-only comparison of event 47 openings before and after a lost ticket.

Use the already qualified MESSAGE harness. Each row is a new synthetic actor
at the script boundary. No player state, live owner, reward or travel changes.
"""
from tools import stoneage_quest_event47_evidence as evidence
from tools import stoneage_quest_request_message_credits as credits
from tools.stoneage_quest_request_probe import Start, sources, symbols

PATH = "quiz/equiz_02"
KEY = (PATH, 2, 1)
MEMBERS = ((12,0,77),)
require = evidence.require


def cases():
    # Initial issue versus a retry with identical inventory, roster and ended flag.
    yield "initial", Start(end=(44,)), MEMBERS
    active = Start(now=(47,), end=(44,))
    yield "active", active, MEMBERS
    yield "last_free", Start((2479,)*14, (47,), (44,)), MEMBERS
    yield "full", Start((2479,)*15, (47,), (44,)), MEMBERS
    yield "ticket_present", Start((2753,), (47,), (44,)), MEMBERS
    yield "proof_present", Start((2759,), (47,), (44,)), MEMBERS
    yield "both_present", Start((2753,2759), (47,), (44,)), MEMBERS
    yield "ended", Start(end=(44,47)), MEMBERS
    yield "no_member", active, ()
    yield "direct_template_control", active, ((14,0,77),)
    yield "field67_one", active, ((12,1,77),)
    yield "level76", active, ((12,0,76),)
    yield "level78", active, ((12,0,78),)
    yield "fifth", active, ((14,0,77),)*4 + MEMBERS


def classify(state, observation):
    before = credits._post(state)
    post = observation["post"]
    require(observation["stop"] == "return" and post[2:] == before[2:], "unexpected actor fields")
    if not observation["inserted"]:
        require(not observation["requested"] and not observation["ops"] and post == before,
                "unresolved partial service effect")
        return "selected_no_grant" if observation["selected"] == [2,1] else "other_section"
    slot = 5 + len(state.ids)
    require(slot <= 19 and not {2753,2759}.intersection(state.ids)
            and observation["selected"] == [2,1] and observation["inserted"] == [slot]
            and observation["requested"] == [2753] and observation["ops"] in
                ([["create"],["insert"]], [["create"],["insert"],["take",47]])
            and post[0] == before[0] + [[slot,2753]] and post[1] == [47],
            "wrong grant, duplicate item, unexpected flag or inventory")
    return "reissued" if state.now == (47,) else "initial_issue"


def verify(root):
    archives = evidence.sources()
    evidence.inspect(archives)
    prior = evidence.one(archives["credit"]["entries"], script=PATH, ordinal=2)
    raw, scripts = sources(root, (PATH,))
    probe = credits.roster._ReadOnlyProbe(raw, symbols(raw))
    probe.allowed_flags = frozenset((44,47))
    rows = []
    for name, state, members in cases():
        row = credits._open(probe, scripts[PATH], KEY, state, members)
        require(row == credits._open(probe, scripts[PATH], KEY, state, members),
                "event 47 opening changed on repeat")
        if name == "initial":
            require(all(prior[k] == v for k, v in row.items()), "different initial issue reference")
        rows.append(dict(case=name, before=credits._post(state), roster=[list(m) for m in members],
                         outcome=classify(state, row), observation=row))
    return dict(verified=True, rows=rows, synthetic_inventory=True, synthetic_roster=True,
                reply_sent=False, battle_executed=False, player_save_modified=False,
                natural_acquisition=False, pet_granted=False, special_gate_executed=False,
                production_handler_enabled=False, private_text_exported=False)
