"""Bind replies to verified handoff images and sites in disposable profiles.

A seed index selects a fixture only. Several contact records can share that
image. Resolve the recorded branches by site and the actual reply, never by
advancing an unseen contact. No menu position is persisted.
"""
from collections import Counter
from functools import cache
from pathlib import Path
from tempfile import TemporaryDirectory

from tools import stoneage_quest_request_handoff_declines as declines
from tools import stoneage_quest_request_handoff_recovery as handoff
from tools import stoneage_quest_request_handoff_reoffers as reoffers
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_request_checkpoint import CheckpointGuard
from tools.stoneage_quest_request_relay import serialize

disk = handoff.disk


class IncompleteAward(ValueError):
    """The observed fault cannot replace the full exchange."""


def _candidates(plan, positions, site):
    return tuple(i for i in positions if i < len(plan.steps) and plan.steps[i].site == site)


def checkpoint(store, plan):
    """Return recorded alternatives at this exact image, with no inferred current location."""
    positions = handoff._read(store, plan)
    sites = sorted({plan.steps[i].site for i in positions if i < len(plan.steps)})
    return dict(positions=positions, terminal=len(plan.steps) in positions,
                contacts={site: _candidates(plan, positions, site) for site in sites})


class Contact:
    """Open the recorded site at one trusted, possibly shared, checkpoint."""
    def __init__(self, name, index):
        require(type(name) is str and type(index) is int, "invalid fixture")
        self.plan = self._plan = handoff._plan(name)
        require(0 <= index < len(self.plan.steps), "unknown handoff contact")
        self._index = index
        self._busy = False
        self._site = self.plan.steps[index].site
        self._guard = CheckpointGuard(self.plan.images[index])
        self._temp = TemporaryDirectory(prefix="quest-handoff-window-")
        try:
            self.store = self._store = disk.LocalFilesystemPersistenceStore(Path(self._temp.name))
            require(self.store.load(handoff.SLOT) is None, "occupied handoff slot")
            self._seed()
            self.reload()
        except BaseException:
            self._temp.cleanup()
            raise

    def _seed(self):
        self.store.save(handoff.SLOT, self.plan.images[self._index])

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._pending = None
        self._temp.cleanup()
        self._temp = None

    def _positions(self):
        require(self._temp is not None and self.plan is self._plan and self.store is self._store,
                "closed or changed confirmation owner")
        require(type(self._index) is int and 0 <= self._index < len(self._plan.steps)
                and type(self._site) is int and self._site == self._plan.steps[self._index].site,
                "changed handoff site")
        return handoff._read(self._store, self._plan)

    def reload(self):
        return self._restore()

    def _restore(self, expected_first=None):
        self._pending = None
        positions = self._positions()
        # An unchanged revisit may share the committed image. Check its first
        # position before replacing the live actor with a different checkpoint.
        require(expected_first is None or positions[0] == expected_first, "unverified committed result")
        raw = self.plan.images[positions[0]]
        actor = disk.seq._decode(self.plan.profile, raw)
        self._guard.confirm(raw)
        self.actor = self._actor = actor
        return positions

    def _check(self, expected):
        positions = self._positions()
        self._guard.check(self.plan.images[positions[0]])
        require(expected in positions and self.actor is self._actor
                and disk.encode(self.actor) == self.plan.images[expected], "stale confirmation actor")
        return positions

    def _issue(self, candidates, j, expected):
        steps = [self.plan.steps[i] for i in candidates]
        require(steps and all(j < len(s.headers) == len(s.replies) for s in steps),
                "missing handoff page")
        header = steps[0].headers[j]
        require(all(s.headers[j] == header for s in steps), "ambiguous handoff window")
        page = disk._Page(self._index, j, header)
        self._pending = (page, candidates, j, expected)
        return page

    def open(self):
        require(not self._busy and self._pending is None, "already open")
        positions = self._check(self._index)
        view = checkpoint(self.store, self.plan)
        require(view["positions"] == positions and self._site in view["contacts"], "unbound site")
        return self._issue(view["contacts"][self._site], 0, self._index)

    def _commit(self, i, fault):
        step = self.plan.steps[i]
        if fault is not None:
            require(type(fault) is tuple and len(fault) == 2 and type(fault[0]) is str
                    and type(fault[1]) is int, "invalid fault selector")
            observed = handoff._faults().get((self.plan.name, i, *fault))
            require(observed is not None, "unobserved award failure")
            require(not handoff._publish(self.store, self.plan, i, observed), "failed award published")
            self._check(i)
            raise IncompleteAward("incomplete award refused")
        original = self.actor

        def validate():
            require(self.actor is original, "reloaded during staging")
            self._check(i)

        require(handoff._publish(self.store, self.plan, i, step, validate=validate, guard=self._guard),
                "incomplete exchange")
        self._restore(i+1)

    def respond(self, page, site, button, *, fault=None):
        pending, self._pending = self._pending, None
        require(pending is not None and page is pending[0] and type(page) is disk._Page,
                "foreign or consumed confirmation")
        _, candidates, j, expected = pending
        header = self._plan.steps[candidates[0]].headers[j]
        require(type(site) is int and site == self._site and type(button) is int
                and all(self._plan.steps[i].site == site for i in candidates)
                and type(page.index) is type(page.offset) is int and page.index == self._index
                and page.offset == j and type(page.header) is tuple and page.header == header
                and all(type(v) is int for v in page.header), "changed site, response or page")
        self._check(expected)
        if button == 8 and header in declines.OFFERS:
            require(fault is None and len(candidates) == 1
                    and (self.plan.name, candidates[0], j) in offer_pages(),
                    "unverified decline")
            return None
        matches = tuple(i for i in candidates if button == self.plan.steps[i].replies[j])
        require(len(matches) == 1, "unknown or ambiguous response")
        i, = matches
        step = self.plan.steps[i]
        if j == step.commit_index:
            self._busy = True
            try:
                self._commit(i, fault)
            finally:
                self._busy = False
            expected = i+1
        else:
            require(fault is None, "fault outside a commit")
        if j+1 < len(step.replies):
            return self._issue(matches, j+1, expected)
        return None


class Sequence(Contact):
    """Follow recorded sites in one disposable slot. Never seed a later step."""

    def __init__(self, name):
        super().__init__(name, 0)

    def open_at(self, site):
        require(type(site) is int and not self._busy and self._pending is None,
                "invalid or busy handoff site")
        positions = self._positions()
        self._check(positions[0])
        candidates = _candidates(self._plan, positions, site)
        require(candidates, "no recorded contact at this site")
        # The first index labels the page only. open() retains *all* replies
        # at this site, including keep/cancel on the same unchanged image.
        self._index, self._site = candidates[0], site
        return self.open()


class Trial(Contact):
    """Select a changing fixture while preserving its recorded reply alternatives."""
    def __init__(self, name, index):
        require(type(name) is str and type(index) is int, "invalid fixture")
        steps = handoff._plan(name).steps
        require(0 <= index < len(steps) and steps[index].commit_index >= 0, "no changing contact")
        super().__init__(name, index)


def contacts():
    for source in handoff.SOURCES:
        for name in source.names():
            for index, step in enumerate(handoff._plan(name).steps):
                yield name, index, step


@cache
def offer_pages():
    main, extra = declines.confirmed(), reoffers.confirmed()
    offers = frozenset((name, i, j) for name, i, step in contacts()
                       for j, header in enumerate(step.headers) if header in declines.OFFERS)
    require(len(main) == 148 and len(extra) == 6 and main.isdisjoint(extra)
            and main | extra == offers, "incomplete ordinary decline evidence")
    return offers


def _run(contact, i, *, fault=None):
    step = contact.plan.steps[i]
    page = contact.open()
    for j, button in enumerate(step.replies):
        error = fault if j == step.commit_index else None
        page = contact.respond(page, step.site, button, fault=error)
        expected = i + int(0 <= step.commit_index <= j)
        require(expected in contact._positions() and (page is None) == (j+1 == len(step.replies)),
                "handoff closed or committed at wrong reply")
    require(i+1 in contact.reload(), "missing terminal image")


def _sequences(profiles):
    """Replay actual replies through the window API without reseeding between sites."""
    totals = Counter()
    for name in sorted(profiles):
        with Sequence(name) as trial:
            totals["profiles"] += 1
            for i, step in enumerate(trial.plan.steps):
                page = trial.open_at(step.site)
                for j, button in enumerate(step.replies):
                    require(page.header == step.headers[j], "unexpected sequence window")
                    page = trial.respond(page, step.site, button)
                    expected = i + int(0 <= step.commit_index <= j)
                    require(trial.store.load(handoff.SLOT) == disk.encode(trial.actor)
                            == trial.plan.images[expected], "sequence changed at wrong reply")
                    totals["replies"] += 1
                require(page is None and i+1 in trial.reload(), "lost sequence progress")
                totals["contacts"] += 1
                totals["changes"] += step.commit_index >= 0
                if step.headers[0] == (12, 232):
                    totals[{8: "kept", 4: "cancelled"}[step.replies[0]]] += 1
    require(totals == dict(profiles=44, contacts=174, replies=371, changes=157,
                           kept=4, cancelled=6), "sequence scope")
    return dict(totals)


def report():
    counts = Counter()
    profiles = set()
    for name, i, step in contacts():
        profiles.add(name)
        with Contact(name, i) as contact:
            candidates = _candidates(contact.plan, contact._positions(), step.site)
            if len(candidates) > 1:
                require(len(candidates) == 2 and {contact.plan.steps[k].replies[0] for k in candidates} == {4, 8},
                        "unresolved shared prompt")
                if i == candidates[0]:
                    counts["shared_prompts"] += 1
            _run(contact, i)
        if step.commit_index < 0:
            counts["unchanged"] += 1
            counts["unchanged_pages"] += len(step.replies)
            continue
        counts["commits"] += 1
        counts["debits"] += bool(step.cleared)
        counts["debits_with_flags"] += bool(step.cleared) and (
            step.before.now != step.after.now or step.before.end != step.after.end)
        counts["two_grants"] += len(step.grants) == 2
        counts["pre_commit_pages"] += step.commit_index
        trailing = len(step.replies)-step.commit_index-1
        counts["trailing_pages"] += trailing
        counts["with_trailing"] += bool(trailing)
    counts["profiles"] = len(profiles)

    for (name, i, tag, target), fault in handoff._faults().items():
        with Trial(name, i) as contact:
            step = contact.plan.steps[i]
            cut = step.commit_index+1
            require((step.headers[:cut], step.replies[:cut]) == (fault.headers[:cut], fault.replies[:cut]),
                    "fault belongs to a different prompt")
            try:
                _run(contact, i, fault=(tag, target))
            except IncompleteAward:
                require(i in contact.reload(), "fault damaged input")
            else:
                raise ValueError("missing award rejection")
            _run(contact, i)
            counts["fault_retries"] += 1
            counts["second_item_failures"] += target == 2
    require(counts == dict(profiles=44, commits=157, unchanged=17, unchanged_pages=27,
                           pre_commit_pages=95, trailing_pages=92, with_trailing=83,
                           debits=55, debits_with_flags=49, two_grants=9, shared_prompts=2,
                           fault_retries=104, second_item_failures=4), "handoff window scope")
    return dict(counts=dict(counts), sequences=_sequences(profiles),
                verified_ordinary_declines=len(offer_pages()),
                limits=dict(native_window=False, native_rollback=False,
                player_write=False, persistent_page_cursor=False, automatic_routing=False))


if __name__ == "__main__":
    print(serialize(report()))
