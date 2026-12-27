"""Exercise the 111 pinned random-service inputs on disposable saves.

Removals are replayed on a detached copy up to the observed call. Its
remaining physical slots are a prefix check only, never a returned state.
"""
from collections import Counter
from functools import cache
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import MappingProxyType

from tools import stoneage_quest_request_delivery_restart as restart
from tools import stoneage_quest_request_service_variants as audit
from tools.stoneage_local_filesystem_persistence import LocalFilesystemPersistenceStore
from tools.stoneage_quest_courier_runtime import clone_transaction_state
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

base, seq = audit.base, restart.seq
SLOT = "service-variant"
OWNER = ("script", "ordinal", "group", "section")


@cache
def _plans():
    # Reuse one verified input expansion for both public receipt matrices.
    inputs = base.cases()
    previous = _load(base.NAME, base.BLOB)
    rebuilt, entries = base._package(inputs, previous["trials"])
    require(serialize(rebuilt) == serialize(previous), "changed service decisions")
    controls = tuple(audit._variants(inputs, entries))
    doc = _load(audit.NAME, audit.BLOB)
    observations = audit.codec._expand(doc)
    rebuilt, rows = audit._package(controls, observations)
    require(serialize(rebuilt) == serialize(doc), "changed variant evidence")

    plans = {}
    for (case, prior, tag, _), row, (scans, reads) in zip(controls, rows, observations, strict=True):
        owner = [row[k] for k in OWNER]
        require(owner == [prior[k] for k in OWNER]
                and prior["stop"] == base.RANDOM and not prior["roster"]
                and reads == prior["reads_sha256"], "wrong baseline")
        repeated = serialize(prior["before"]) == serialize(row["before"])
        require(not repeated or tag == "permutation", "unexpected baseline match")
        record = dict(row, repeated_input=repeated, scans=scans, reads_sha256=reads)
        name = "random-variant-" + digest([owner, row["before"]])
        require(name not in plans, "duplicate ordered input")
        plans[name] = case["state"], serialize(record)
    require(len(plans) == 111, "missing controls")
    return MappingProxyType(plans)


def check_observation(row):
    """Check against the ordered input, even if the supplied scan digest agrees."""
    require(type(row) is dict, "invalid variant record")
    name = "random-variant-" + digest([[row.get(k) for k in OWNER], row.get("before")])
    plans = _plans()
    require(name in plans and _same(row, json.loads(plans[name][1])), "unknown or changed random control")


def _slots(player):
    pairs = []
    for slot, item in player.inventory.items():
        physical = slot.value + 5
        require(item.slot == slot and item.view == restart._origin(physical, 0),
                "foreign or relocated item")
        pairs.append([physical, item.template_id.value])
    return sorted(pairs)


def _prefix(row, player):
    """Check both alternatives at the offer, apply only the confirmed prefix."""
    check_observation(row)
    scans = row["scans"]
    require("post" not in row and digest([scans, row["reads_sha256"]]) == row["scan_sha256"]
            and _slots(player) == row["before"][0], "changed service evidence")
    declines = [i for i, scan in enumerate(scans) if scan[0] == 8]
    require(len(declines) == 1 and 0 < declines[0] < len(scans)-2, "missing independent cancellation")
    i = declines[0]
    require(scans[i-1][3] == base.OFFER and scans[i] == [8, [], {}, None, "return", [], [], []]
            and scans[i+1][0] == 4 and scans[-2][3] == base.FINAL
            and all(s[4] == "return" and not any(s[5:]) for s in scans[:-1]),
            "unexpected change before confirmation")
    reply, checks, results, header, stop, ops, cleared, retired = scans[-1]
    require(reply == 1 and header is None and stop == base.RANDOM and "AcceptDel" not in results
            and results.get("EventFile") == [row["group"]]
            and [checks[-1], results["ExChangeManEventCheck"][-1]] == row["selection"]
            == [row["ordinal"], row["group"]], "unverified final selection or service return")
    expected = {"earlier": [5], "later": [6], "two": [5, 6], "permutation": [], "supplied_38": []}
    require(cleared == row["cleared"] == expected.get(row["control"]) and retired == [1000+s for s in cleared]
            and ops == [["remove"]] * len(cleared)
            and results.get("EventDelItem") == (None if row["control"] == "supplied_38" else [1]),
            "different debit prefix")

    draft = clone_transaction_state(player)
    for physical in cleared:
        slot = seq._slot(physical)
        require(slot in draft.inventory, "missing or repeated removal")
        del draft.inventory[slot]
    remaining = _slots(draft)
    require(remaining == row["observed_remaining"] and _slots(player) == row["before"][0],
            "changed surviving slots or original inventory")
    return remaining


class _Trial:
    def __init__(self, name):
        require(type(name) is str and name in _plans(), "unknown service input")
        self.name, self.closed = name, False
        self.state, self.text = _plans()[name]
        self.original = restart._image(name, self.state, tuple(enumerate(self.state.ids, 5)), {})
        self.temp = TemporaryDirectory(prefix="service-variant-")
        try:
            self.store = LocalFilesystemPersistenceStore(Path(self.temp.name))
            require(self.store.load(SLOT) is None, "occupied temporary slot")
            self.store.save(SLOT, self.original)
            self.reopen()
        except Exception:
            self.temp.cleanup()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.temp.cleanup()

    def _read(self):
        payload = self.store.load(SLOT)
        require(payload == self.original, "partial or foreign service save")
        snapshot = seq._decode(self.name, payload)
        session, state = snapshot.session, self.state
        player = session.player_state
        require(_slots(player) == base._post(state)[0] and session.world_flags == seq.KEEP | seq.base._flags(state)
                and player.character.fields == dict(level=state.level, field17=state.field17, gold=99)
                and restart.encode(snapshot) == payload, "changed saved actor")
        return player

    def reopen(self):
        self.store = LocalFilesystemPersistenceStore(Path(self.temp.name))
        return self._read()

    def apply(self, row):
        player = self._read()
        if self.closed:
            return "closed"
        if serialize(row) != self.text:
            return "unexpected"
        _prefix(row, player)
        self.closed = True
        return "service_refused"


def report():
    controls, repeated = Counter(), []
    holes = duplicates = cleared = remaining = 0
    for name, (_, text) in _plans().items():
        row = json.loads(text)
        tag = row["control"]
        with _Trial(name) as trial:
            require(trial.apply(row) == "service_refused", "service not refused")
            player = trial.reopen()
            require(_slots(player) == row["before"][0] and trial.apply(row) == "closed",
                    "saved or reused a partial result")
        if row["repeated_input"]:
            repeated.append([row["script"], row["ordinal"], row["group"]])
        controls[tag] += 1
        cleared += len(row["cleared"])
        remaining += len(row["observed_remaining"])
        holes += row["observed_remaining"] == [[6, audit.CONTROL_ITEM]]
        duplicates += len({template for _, template in row["before"][0]}) < len(row["before"][0])
    require(controls == dict(later=26, earlier=26, two=26, permutation=32, supplied_38=1)
            and (holes, duplicates, cleared) == (26, 26, 104)
            and len(repeated) == len(set(map(tuple, repeated))) == 5, "wrong variant coverage")
    return dict(schema="stoneage.quest.request-service-variants-lab.r1", source=audit.BLOB,
                baseline=base.BLOB, profiles=len(_plans()), controls=dict(controls),
                repeated_inputs=len(repeated), repeated_groups=repeated, new_inputs=len(_plans()) - len(repeated),
                cleared_slots=cleared, remaining_slots_before_stop=remaining, holes=holes,
                duplicate_templates=duplicates, service_refused=len(_plans()),
                limits=dict(service_return=False, reward=False, final_inventory=False,
                            player_write=False, native_rollback=False, gameplay_enabled=False))


if __name__ == "__main__":
    print(serialize(report()))
