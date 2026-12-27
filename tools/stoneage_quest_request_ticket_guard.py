"""Test publication of isolated order controls, never a returned character.

These synthetic profiles start at the inert sequence fixture. The numeric tax
reply is an experimental input only. Nothing in this lab qualifies an offer,
creates a service receipt or admits a traveler to the other side.
"""
from collections import Counter
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from tools import stoneage_quest_request_sequence_lab as seq
from tools import stoneage_quest_request_ticket_joint as joint
from tools.stoneage_quest_request_checkpoint import save_verified
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_relay import serialize

PROFILE = "isolated-2422-control"
PREFIX = joint.items.IDS[:-1]
GOLD = joint.wallet.birth.LIMIT
SLOT = "order"


def _inspect(row):
    """Compare the requested quantity, observed slot changes and actual balance."""
    n, occupied, before = row["quantity"], row["occupied"], row["before"]
    if row["result"] == 0:
        return "partial" if row["slots"] or before != row["after"] else "declined"
    expected = list(range(5+occupied, 5+occupied+n))
    if row["compared"] != n:
        return "reduced"
    if row["slots"] != expected or expected[-1] > 19:
        return "slot_mismatch"
    if row["amount"] != n*200 or row["calls"][-1:] != [["debit", n*200, 1]]:
        return "no_debit"
    if row["after"] != before-n*200:
        return "balance_mismatch"
    return "consistent_control"


def _fixture(ids, gold):
    return seq._fixture(PROFILE, seq.Start(ids, field17=60), tuple(enumerate(ids, 5)), gold=gold)


def _image(ids, gold):
    return seq.encode_local_runtime_save(_fixture(ids, gold))


def _stage(before, row):
    """Stage the observed effects even on a failed return, on a clone only."""
    player = seq.clone_transaction_state(before.session.player_state)
    for physical, _, item in row["added"]:
        slot = seq._slot(physical)
        require(slot not in player.inventory, "would overwrite a held item")
        player.inventory[slot] = replace(seq.base._reward(item), slot=slot)
    player.character = seq.PlayerState({**player.character.fields, "gold": row["gold"]})
    return replace(before, session=replace(before.session, player_state=player))


def _try(store, row):
    # All possible inputs are local test vectors. The bytes are verified both
    # against the initial image and against a separately built final image.
    original = _image(PREFIX, GOLD)
    if store.load(SLOT) != original:
        return "stale"
    if not any(serialize(row) == serialize(v) for v in joint._expected()):
        return "unmeasured"
    snapshot = seq._decode(PROFILE, original)
    draft = seq.encode_local_runtime_save(_stage(snapshot, row))
    require(seq.encode_local_runtime_save(snapshot) == original, "draft mutated input")
    count = row["case"][2]
    expected = _image(PREFIX + (joint.TICKET,)*count, GOLD-count*200)
    if row["result"] != 1 or row["debit"] != [1] or draft != expected:
        return "aborted"
    if store.load(SLOT) != original:
        return "stale"
    try:
        save_verified(store, SLOT, draft)
    except OSError:
        require(store.load(SLOT) == original, "test write was not isolated")
        return "write_failed"
    return "control_saved"


def _exercise(row):
    with TemporaryDirectory(prefix="isolated-order-") as d:
        store = seq.LocalFilesystemPersistenceStore(Path(d))
        original = _image(PREFIX, GOLD)
        store.save(SLOT, original)
        if row["result"]:
            failing = Mock(wraps=store)
            failing.save.side_effect = OSError("test only")
            require(_try(failing, row) == "write_failed", "unexpected write result")
        result = _try(store, row)
        fresh = seq.LocalFilesystemPersistenceStore(Path(d))
        data = fresh.load(SLOT)
        count, capacity = row["case"][2:]
        if capacity == 24:
            require(result == "control_saved" and _try(fresh, row) == "stale"
                    and data == _image(PREFIX + (2422,)*count, GOLD-count*200)
                    and data == fresh.load(SLOT), "duplicate or incomplete order")
        else:
            require(result == "aborted" and data == original, "partial order persisted")
        session = seq._decode(PROFILE, data).session
        require(session.player_position == seq.MapPosition(0, 0, 0) and session.world_flags == seq.KEEP | seq.base._flags(seq.Start()),
                "fixture moved or changed a flag")
        return result


def report():
    selection = joint.shop.report()
    counts = Counter(map(_inspect, selection["trials"]))
    require(sum(counts.values()) == selection["per_counter"] and counts["partial"] == 12
            and counts["consistent_control"] == 8, "changed selector classes")
    controls = joint.report()["rows"]
    checks = Counter(map(_exercise, controls))
    require(checks == {"control_saved": 8, "aborted": 8}, "publication results")
    return dict(schema="stoneage.quest.request-ticket-guard.r1", joint_sha256=joint.OBS,
                selection_sha256=joint.shop.OBS, per_counter=counts, disposable_orders=checks,
                failed_write_controls=8, stale_retries=8, second_failure_rollbacks=4,
                limits=dict(offer=False, actual_tax=False, real_purchase=False, returned_profile=False,
                            native_rollback=False, gate_admission=False, player_write=False))


if __name__ == "__main__":
    print(serialize(report()))
