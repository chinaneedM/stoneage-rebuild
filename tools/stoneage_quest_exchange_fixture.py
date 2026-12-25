"""Isolated exchange experiment on marked, single-unit test inventory.

Run without arguments to exercise every qualified site, or use --case N to
inspect and confirm a single numbered experiment. No save path or private
source is accepted. Section choice and adjacency are explicit test inputs.
"""
import argparse
from collections import Counter
from dataclasses import dataclass, replace
from functools import cache
import json

from tools.stoneage_exchangeman_condition_model import ExchangeState, ItemState, evaluate_event_expression
from tools.stoneage_exchangeman_mutation_model import event_add_trace
from tools.stoneage_local_runtime_core import (
    LocalRuntimeSessionState, decode_local_runtime_session, encode_local_runtime_session,
)
from tools.stoneage_quest_courier_runtime import clone_transaction_state, revision
from tools.stoneage_quest_exchange_audit import Case, Site, audit, require
from tools.stoneage_singleplayer_domain import (
    InventoryItem, InventorySlot, ItemTemplateId, MapPosition, PersistentPlayerState, PlayerState,
)

CONTRACT = "quest-exchange-research-fixture-r1"
PROFILE = "exchange-fixture"
SLOTS = 15


@dataclass(frozen=True)
class Quote:
    case: Case
    site: Site
    branch: int
    version: str
    remove: tuple[InventorySlot, ...]
    insert: tuple[InventorySlot, ...]


def unit(slot, item_id):
    return InventoryItem(slot, ItemTemplateId(item_id), {"fixture": CONTRACT})


def fixture(case, site, *, fill=False):
    ids = list(Counter(dict(case.required)).elements())
    if fill:
        ids += [0] * (SLOTS - len(ids))
    inventory = {InventorySlot(i): unit(InventorySlot(i), n) for i, n in enumerate(ids)}
    state = PersistentPlayerState(character=PlayerState({"level": 1, "gold": 99}), inventory=inventory)
    position = MapPosition(site.floor, site.x + 1, site.y)
    return LocalRuntimeSessionState(CONTRACT, PROFILE, 1, position, state, frozenset({"fixture:keep"}))


def roundtrip(session):
    return decode_local_runtime_session(encode_local_runtime_session(session),
                                        expected_contract_id=CONTRACT, expected_world_profile=PROFILE)


def propose(case, site, session, visible):
    # Accept only an independently audited pair. Never take operand lists
    # or a replacement argument string from the caller as authoritative.
    canonical = next((p for p in pairs() if p == (case, site)), None)
    if canonical is None:
        return None
    case, site = canonical
    if (session.contract_id, session.world_profile) != (CONTRACT, PROFILE):
        return None
    pos = session.player_position
    if (site not in case.sites or site.key not in visible or pos.floor_id != site.floor
            or max(abs(pos.x - site.x), abs(pos.y - site.y)) != 1):
        return None
    state = session.player_state
    fields = state.character.fields if state.character else {}
    level = fields.get("level")
    if (type(level) is not int or level <= 0 or type(fields.get("gold")) is not int
            or fields["gold"] < 0 or fields.get("dead") or fields.get("battle_mode")):
        return None
    inv = state.inventory
    if any(not isinstance(k, InventorySlot) or k.value >= SLOTS or not isinstance(v, InventoryItem)
           or k != v.slot or v.view != {"fixture": CONTRACT}
           or not isinstance(v.template_id, ItemTemplateId) or type(v.template_id.value) is not int
           or v.template_id.value < 0 for k, v in inv.items()):
        return None
    slots = tuple(InventorySlot(i) for i in range(SLOTS))
    ids = tuple(inv[k].template_id.value if k in inv else None for k in slots)
    model = ExchangeState(level=level, items=tuple(ItemState(i) for i in ids if i is not None))
    branch = evaluate_event_expression(case.condition, model)
    if branch < 1:
        return None
    # Test only the quantity actually specified for deletion. Some conditions
    # check extra items which must remain present after settlement.
    remove = []
    for item, count in case.debit:
        matches = [slot for slot, value in zip(slots, ids) if value == item]
        if len(matches) < count:
            return None
        remove.extend(matches[:count])
    free = [k for k in slots if k not in inv or k in remove]
    if len(free) < case.credit[1]:
        return None
    # Compare to the existing descendant model, without asserting a native
    # callback, production item factory or automatic branch selection.
    trace = event_add_trace(case.args, mode=0, level=level, gold=fields["gold"],
                            carried_item_ids=ids, event_branch_index=branch,
                            post_delete_empty_slots=len(free))
    if not trace["success"]:
        return None
    return Quote(case, site, branch, revision(session), tuple(remove), tuple(free[:case.credit[1]]))


def confirm(case, site, session, visible, expected, *, confirmed):
    if not confirmed:
        return session, "cancelled"
    current = propose(case, site, session, visible)
    if current is None or current != expected:
        return session, "stale_or_ineligible"
    staged = clone_transaction_state(session.player_state)
    for k in current.remove:
        del staged.inventory[k]
    for k in current.insert:
        require(k not in staged.inventory, "occupied output slot")
        staged.inventory[k] = unit(k, current.case.credit[0])
    updated = replace(session, player_state=staged)
    encode_local_runtime_session(updated)
    return updated, "settled"


@cache
def pairs():
    _, candidates = audit()
    return tuple((c, site) for _, c in sorted(candidates.items()) if isinstance(c, Case)
                 for site in c.sites)


def counts(session):
    return Counter(v.template_id.value for v in session.player_state.inventory.values())


def replay(case, site, *, interactive=False):
    visible = {site.key}
    start = roundtrip(fixture(case, site))
    before = encode_local_runtime_session(start)
    proposal = propose(case, site, start, visible)
    require(proposal is not None, "positive fixture rejected")
    if interactive:
        print(f"独立测试 Q{case.report}，段号 {case.ordinal}，NPC 配置 {site.key}")
        print(f"测试持有量 {dict(case.required)}，命中条件分支 {proposal.branch}")
        print(f"扣除 {dict(case.debit)}，获得 {dict([case.credit])}")
    ok = not interactive or input("仅修改测试副本。输入 y 确认，其他输入取消 > ").strip().lower() == "y"
    updated, status = confirm(case, site, start, visible, proposal, confirmed=ok)
    require(encode_local_runtime_session(start) == before, "original changed")
    if not ok:
        require(updated is start and status == "cancelled", "cancellation changed state")
        if interactive:
            print("已取消，测试背包保持原样。")
        return status
    loaded = roundtrip(updated)
    expected = counts(start)
    expected.subtract(dict(case.debit))
    expected.update(dict([case.credit]))
    require(status == "settled" and counts(loaded) == expected
            and loaded.world_flags == start.world_flags
            and loaded.player_state.character == start.player_state.character, "settlement mismatch")
    require(confirm(case, site, loaded, visible, proposal, confirmed=True)[0] is loaded,
            "stale confirmation accepted after reload")
    if interactive:
        print(f"读档后测试背包 {dict(counts(loaded))}，旧确认已失效。")
    return status


if __name__ == "__main__":
    experiments = pairs()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", type=int, choices=range(1, len(experiments) + 1))
    choice = parser.parse_args().case
    if choice:
        print(replay(*experiments[choice - 1], interactive=True))
    else:
        print(json.dumps(dict(scope=CONTRACT, results=Counter(replay(*p) for p in experiments))))
