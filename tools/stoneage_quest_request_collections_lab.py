"""Independent disposable saves for the recorded 13/45 collection windows.

The empty request and each preloaded subset have distinct profiles. The save
codec's zero position is inert. No item source, walk or service is supplied.
"""
from collections import Counter
from dataclasses import replace
from functools import cache
import json

from tools import stoneage_quest_request_collections as events
from tools import stoneage_quest_request_garuna_lab as travel
from tools import stoneage_quest_request_sequence_lab as seq
from tools.stoneage_quest_exchange_audit import require

EXTRA = ("request", "request_factory", "request_insert", "delivery_factory", "delivery_insert")
PROFILES = {f"{n}-{key}": (n, key) for n, full in events.FULL.items() for key in (*range(full + 1), *EXTRA)}
WRITABLE = ("request", "independent", "replacement")


@cache
def _cases():
    observed = events.load_report()["observations"]
    cases = {}
    for name, (n, key) in PROFILES.items():
        sample = observed[str(n)]
        if type(key) is int:
            before = events.subset(n, key)
            row = sample["matrix"][str(key)]
            status = events._matrix(n, key, row)
        elif key == "request":
            before = events.Start(level=events.LEVELS[n])
            row, status = sample["request"], "request"
        else:
            before = next(start for tag, start, _ in events.controls(n) if tag == key)
            row = sample["controls"][key]
            status = "stopped" if row["stop"] == events.SERVICE else "missing_reward"

        slots = tuple(enumerate(before.ids, 5))
        if status == "stopped":
            # Keep only the two headers before the service. There is no
            # post-image or commit point for these three inputs.
            require("post" not in row and row["cleared"] == [k for k, _ in slots], "service scope")
            after = post_slots = commit = None
        else:
            raw, now, end, level, field = row["post"]
            post_slots = tuple(map(tuple, raw))
            after = events.Start(tuple(item for _, item in raw), tuple(now), tuple(end), level, field)
            require(post_slots == tuple(enumerate(after.ids, 5)), "unexpected slot layout")
            commit = row["changes"][0][0] - 1 if row["changes"] else None
        headers = tuple(tuple(h[-2:]) for h in row["headers"])
        leg = seq._Leg(events.PATHS[n], n, row["selected"][0][0], before, after, slots,
                       post_slots, headers, tuple(row["replies"]), commit)
        require(len(headers) == len(leg.replies) and (commit == -1) == (status == "replacement"),
                "window timing")
        cases[name] = status, leg
    return cases


class _Trial(travel._Trial):
    names = tuple(PROFILES)
    paths = events.PATHS
    family = "collections"

    @staticmethod
    def plan(name):
        status, leg = _cases()[name]
        return travel._Place(leg.event, (0, 0, 0), None), leg.before, (leg,) if status in WRITABLE else ()

    def __init__(self, name):
        super().__init__(name)
        self.status, self.leg = _cases()[name]

    def reopen(self):
        self.store = travel.LocalFilesystemPersistenceStore(self.store.root)
        self.reload()

    def _publish(self, draft):
        return self.next is not None and super()._publish(draft)

    def open(self, path):
        page = super().open(path)
        if page == "held" and path == self.leg.path and self.status not in WRITABLE:
            self.pending = seq._Page(self.leg, 0)
            return self.pending
        if isinstance(page, seq._Page) and self.status == "replacement":
            if not self._publish(seq._stage(self.snapshot, self.leg, None)):
                self.pending = None
                return "rejected"
        return page

    def _partial(self):
        if self.status == "missing_reward":
            return seq._stage(self.snapshot, self.leg, None)
        # Stress a debit-only clone using the slots cleared before the stop.
        # No inferred NPC movement, reward, end flag or service return.
        require(self.status == "stopped", "no interrupted delivery")
        session = self.snapshot.session
        player = travel.clone_transaction_state(session.player_state)
        for physical, item in self.leg.slots:
            require(player.inventory.pop(seq._slot(physical)).template_id.value == item, "service debit")
        return replace(self.snapshot, session=replace(session, player_state=player))

    def respond(self, path, token, button):
        if self.status in WRITABLE:
            return super().respond(path, token, button)
        # The retained subsets actually continue from button 8 to a final
        # acknowledgment. They do not follow the single-page cancellation.
        page, self.pending = self.pending, None
        if (page is None or page is not token or type(path) is not str or path != self.leg.path
                or type(button) is not int or not self.clean()):
            return "stale"
        if self.status == "stopped" and not page.index and button == 8:
            return "cancelled"
        if button != self.leg.replies[page.index]:
            return "invalid_response"
        if page.index + 1 < len(self.leg.replies):
            self.pending = seq._Page(self.leg, page.index + 1)
            return self.pending
        if self.status != "kept":
            require(not self._publish(self._partial()) and self.clean(), "published an incomplete image")
        return self.status


def _trial(n, mask):
    require(type(n) is int and n in events.PATHS and
            (type(mask) is int and 0 <= mask <= events.FULL[n] or type(mask) is str and mask in EXTRA),
            "unobserved collection input")
    return _Trial(f"{n}-{mask}")


def _exercise(n, key):
    with _trial(n, key) as trial:
        leg = trial.leg
        page = trial.open(leg.path)
        for i, button in enumerate(leg.replies):
            require(isinstance(page, seq._Page) and page.index == i and page.leg is leg, "wrong page")
            committed = trial.status in WRITABLE and leg.commit_index < i
            require(trial.index == int(committed) and trial.clean(), "wrong save timing")
            page = trial.respond(leg.path, page, button)
        changed = trial.status in WRITABLE
        require(page in ("closed", "committed") if changed else page == trial.status, "wrong outcome")
        trial.reopen()
        require(trial.index == int(changed) and trial.clean() and trial.next is None, "bad restart")
        if changed:
            require(trial.open(leg.path) == "held", "duplicate grant")
        return trial.status


def lab_report():
    profiles = {name: _exercise(n, key) for name, (n, key) in PROFILES.items()}
    subsets = Counter(profiles[name] for name, (_, key) in PROFILES.items() if type(key) is int)
    counts = Counter(profiles.values())
    require(subsets == dict(kept=38, replacement=7, independent=2, stopped=1)
            and counts == subsets + Counter(request=2, missing_reward=6, stopped=2), "profile coverage")
    return dict(schema="stoneage.quest.request-collections-lab.r1", events_blob=events.BLOB,
                profiles=profiles, subsets=dict(subsets), writes=sum(counts[k] for k in WRITABLE),
                rejected=counts["missing_reward"] + counts["stopped"],
                limits=dict(player_write=False, movement=False, live_presence=False, material_acquisition=False,
                            service_called=False, returned_45_delivery=False, native_rollback=False,
                            continuous_route=False))


if __name__ == "__main__":
    print(json.dumps(lab_report(), sort_keys=True))
