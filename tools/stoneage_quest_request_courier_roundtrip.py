"""Single-player issuer/recipient checks using real codecs and temporary saves.

Adjacent positions and NPC presence are explicit inputs, never evidence for
walking, creation order or a client connection. With --root also verify the
private placements, arguments and original item views. Publish numbers only.
"""
import argparse
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from tools import stoneage_quest_courier_grant as grant
from tools import stoneage_quest_courier_reference as reference
from tools import stoneage_quest_courier_runtime as runtime
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore as Store
from tools.stoneage_local_runtime_core import (
    LocalRuntimeSessionState, decode_local_runtime_session as decode,
    encode_local_runtime_session as encode,
)
from tools.stoneage_singleplayer_domain import (
    InventoryItem, InventorySlot, ItemTemplateId, MapPosition, PersistentPlayerState, PlayerState,
)

ROUTES = ((1011, 2622, 2011), (2011, 2623, 1011), (3011, 2624, 4011), (4011, 2625, 3011))
KEY = "courier-test"
INDEX = grant.ROOT / reference.INDEX
require = grant.require


def parcel_fixture(item):
    """Synthetic label with the same bounded fields as an issued unit."""
    digest, image = runtime.PARCEL_ROWS[item]
    return dict(name=f"fixture-{item}", image_alias=image, raw_type=16, raw_level=0,
                source_row_sha256=digest, courier_reference_only=True)


def bind_fixture(root=None):
    recipients, overlaps = reference.contract(INDEX)
    senders, held = grant.source_contract()
    require(len(overlaps) == len(held) == 4, "overlap scope")
    actors = {**senders, **recipients}
    pack = SimpleNamespace(live_gate=object(), source_present=actors.__contains__,
                           rows=list(recipients.values()), warps={})
    if root is None:
        pack.quest_references = recipients
        pack.quest_grants = {k: dict(row, item_view=parcel_fixture(row["item"])) for k, row in senders.items()}
    else:
        from tools import stoneage_quest_request_access as access
        from tools.stoneage_quest_exchange_sites import _load
        data = Path(root) / "data"
        segments = _load(access.WARP, access.WARP_PIN)["source_control_segments"]
        for key, row in actors.items():
            sections = [s for s in segments if s["script_path"] == row["script"]]
            require(sections and all(s["original_file_sha256"] == row["script_sha256"]
                                     and not s["source_misc_numeric_fields"].get("Money")
                                     for s in sections), "different argument")
            pack.warps[key] = dict(row, indexed=True, sections=[
                dict(marker=s["source_header_marker"], fields=s["source_key_occurrences"],
                     targets=s["source_warp_coordinate_triples"],
                     source_has_money="Money" in s["source_key_occurrences"]) for s in sections])
        bound = reference.bind(pack, data / "npc", INDEX)
        require(bound["reused_readonly_warp_count"] == 4, "receiver argument mismatch")
    require(runtime.bind_runtime(pack, INDEX) == 4, "receiver count")
    if root is not None:
        require(grant.bind(pack, data / "npc", data / "itemset.txt")
                == dict(bound=4, qualified=4, held=4), "original issuer qualification")
    require(set(pack.quest_references).isdisjoint(overlaps)
            and set(pack.quest_grants).isdisjoint(held), "held placement")
    return pack


def routes(pack):
    pairs = []
    for src, item, dst in ROUTES:
        issuer, = [v for v in pack.quest_grants.values() if v["floor"] == src]
        receiver, = [v for v in pack.quest_references.values() if v["floor"] == dst]
        stage, = [s for s in receiver["stages"] if s["talkevent"] == 4]
        require(item == issuer["item"] == stage["source_required_ITEM"]
                and stage["source_DelItem_literal"] == str(item)
                and stage["AddGold_literal"] == 1000, "first-stage crosswalk")
        pairs.append((issuer, receiver))
    require(len({v["script_sha256"] for _, v in pairs}) == 4, "receiver flag collision")
    return pairs


def near(session, row):
    return replace(session, player_position=MapPosition(row["floor"], row["x"] + 1, row["y"]))


def start(row, ordinal, level, gold):
    slot = InventorySlot(1)
    state = PersistentPlayerState(
        character=PlayerState(dict(level=level, transmigrations=0, gold=gold, exp=17)),
        inventory={slot: InventoryItem(slot, ItemTemplateId(1), {"unrelated": True})})
    return near(LocalRuntimeSessionState(KEY, "recovered25", ordinal, MapPosition(row["floor"], 0, 0),
                                        state, frozenset({"unrelated"})), row)


def offer(pack, row, session):
    key = row["key"]
    view = grant if key in pack.quest_grants else runtime
    return view.quote(pack, key, session, {key})


def attempt(action, pack, session, quote, reason, confirmed=True):
    before = encode(session)
    changed, status = action(pack, quote.key, session, {quote.key}, confirmed=confirmed, expected=quote)
    require(status == reason and encode(session) == before, "unexpected transaction: " + status)
    if reason not in ("received", "accepted", "completed") or quote.status == "completed":
        require(changed is session, "refusal changed state")
    return changed


def reopen(folder):
    return decode(Store(folder).load(KEY), expected_contract_id=KEY, expected_world_profile="recovered25")


def checkpoint(folder, session, previous=None):
    """Fail replacement once when requested. Only a verified retry advances the file."""
    if previous is not None:
        with patch("tools.stoneage_local_filesystem_persistence.os.replace",
                   side_effect=OSError("test replacement failure")) as fail:
            try:
                Store(folder).save(KEY, encode(session))
            except OSError as error:
                require(str(error) == "test replacement failure", "unexpected write error")
            else:
                raise ValueError("failed replacement reported success")
            fail.assert_called_once()
        require(reopen(folder) == previous and not list(folder.glob("*.tmp")), "partial save")
    Store(folder).save(KEY, encode(session))
    loaded = reopen(folder)
    require(loaded == session, "save drift")
    return loaded


def trip(pack, pair, initial, folder):
    issuer, receiver = pair
    origin = checkpoint(folder, initial)
    issue = offer(pack, issuer, origin)
    require(issue.status == "available" and issue.slot == 0, "initial issue")
    attempt(grant.receive, pack, origin, issue, "cancelled", False)
    issued = attempt(grant.receive, pack, origin, issue, "received")
    issued = checkpoint(folder, issued, origin)
    require(issued.player_state.inventory[InventorySlot(0)].template_id.value == issuer["item"]
            and issued.world_flags == origin.world_flags
            and issued.player_state.character == origin.player_state.character, "issuance mutation")
    attempt(grant.receive, pack, issued, issue, "stale_or_unavailable")
    attempt(grant.receive, pack, issued, offer(pack, issuer, issued), "already_holds_item")
    arrived = near(issued, receiver)
    entry = offer(pack, receiver, arrived)
    require(entry.status == "available" and entry.required_item == issue.item, "recipient mismatch")
    accepted = attempt(runtime.accept, pack, arrived, entry, "accepted")
    accepted = checkpoint(folder, accepted, issued)
    require(accepted.player_state == issued.player_state, "acceptance cost")
    ready = offer(pack, receiver, accepted)
    require(ready.status == "ready" and ready.carried_slot == 0, "delivery eligibility")
    attempt(runtime.submit, pack, accepted, ready, "cancelled", False)
    done = attempt(runtime.submit, pack, accepted, ready, "completed")
    done = checkpoint(folder, done, accepted)
    old = origin.player_state.character.fields
    require(done.player_state == replace(origin.player_state, character=PlayerState(
                {**old, "gold": old["gold"] + 1000}))
            and done.world_flags == origin.world_flags | {entry.flag + ":accepted", entry.flag + ":completed"},
            "settled inventory, flags or wallet")
    attempt(runtime.submit, pack, done, ready, "stale_or_unavailable")
    attempt(runtime.submit, pack, done, offer(pack, receiver, done), "completed")
    returned = near(done, issuer)
    attempt(grant.receive, pack, returned, issue, "stale_or_unavailable")
    refusal = offer(pack, issuer, returned)
    require(refusal.status == "completed" and "已交付" in grant.describe(pack, refusal), "fresh reissue")
    attempt(grant.receive, pack, returned, refusal, "completed")
    require(reopen(folder) == done, "saved result changed on refusal")
    return done


def report(root=None):
    pack = bind_fixture(root)
    pairs = routes(pack)
    rows = []
    with TemporaryDirectory(prefix="courier-check-") as tmp:
        for ordinal, (issuer, receiver) in enumerate(pairs, 1):
            folder = Path(tmp) / str(ordinal)
            initial = start(issuer, ordinal, 1 if ordinal % 2 else 9, 999000)
            completed = trip(pack, (issuer, receiver), initial, folder)
            free = [r["item"] for r, _ in pairs if offer(pack, r, near(completed, r)).status == "available"]
            require(set(free) == grant.IDS - {issuer["item"]}, "other routes blocked")
            rows.append(dict(sender=issuer["floor"], item=issuer["item"], receiver=receiver["floor"],
                             gold=completed.player_state.character.fields["gold"], remaining=free))
    return dict(routes=rows, save_replacements_refused=3*len(rows), completed_reissue_refusals=len(rows),
                adjacent_fixtures=True, travel=False, original_window=False, user_save=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    print(json.dumps(report(parser.parse_args().root), sort_keys=True, separators=(",", ":")))
