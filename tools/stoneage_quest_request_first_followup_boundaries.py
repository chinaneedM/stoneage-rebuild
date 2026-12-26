"""Offline follow-up receipts for 6 and 17, preserving the event 1 reward.

Observe the service entry only. The original partial issue and a protected
temporary transaction have distinct failure semantics.
"""
import argparse
from copy import deepcopy
from pathlib import Path

from tools import stoneage_quest_request_branching as branch
from tools import stoneage_quest_request_first_alternatives as alternatives
from tools import stoneage_quest_request_service_decisions as service
from tools.stoneage_quest_exchange_audit import NPC, frozen_catalogue, read, require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_request_probe import compact, digest, talk
from tools.stoneage_quest_request_relay import serialize

prior = alternatives.prior
PATHS = {k: branch.PATHS[k] for k in (61, 62, 171, 172, 173, 174)}
TRACE = "b1b0a867961b3eed72bec52145756a9672756852707b5db9e28560e695918336"
FAULTS = ("factory", "insert", "next_factory", "next_insert")
RETRY = "682179b00bdd0b6472dab002176d16e97ec3d60bb6357df671969c5a37e5a3c2"
RETURNS = "cf432238b55e177512b1800102762ac92b061d1c9f8638f13ff268664a6a0769"
SECTIONS = "87d3b079454257179f519f2edc30143af3deaf04913d1240941523803b34e3e9"
FULL = [[[5, 2427], [6, 2414], [7, 2414]], [6], [1], 1, 20]


def _materials(blocks):
    selected = [r for r in blocks if r["script_path"] in PATHS.values()]
    require(len(blocks) == 1349 and digest(selected) == SECTIONS, "changed task sections")
    expected = {(PATHS[i], 0, op) for i in branch.REWARDS for op in ("predicate_ITEM", "DelItem")}
    for item in branch.MATERIALS:
        refs = [(r["script_path"], r["script_block_ordinal"], op) for r in blocks
                for op, ids in r["item_numeric_refs"].items() if item in ids]
        require(len(refs) == len(expected) and set(refs) == expected, "review material references")
    return list(branch.MATERIALS)


class _IssueProbe(service.pets._ReadOnlyProbe):
    """The standard fault acts on the first unit. Also test just the second."""
    def reset(self, script, bag, failure=None):
        self.second = failure[5:] if failure in FAULTS[2:] else None
        super().reset(script, bag, None if self.second else failure)

    def visit(self, cpu, pc, size, user):
        if self.second and len(self.added) == 1:
            self.failure, self.second = self.second, None
        return super().visit(cpu, pc, size, user)


def _boundary(probe, script, bag, work):
    scans, pins = [], []
    for header, reply in ((None, None), (service.OFFER, 8), (service.OFFER, 4), (service.FINAL, 1)):
        phase, post, carry, reads = service._stage(probe, script, dict(bag), deepcopy(work), header, reply)
        require((post is None) == (carry is None) == (reply == 1), "return boundary")
        scans.append([phase[0], phase[1], *phase[3:]])
        pins.append([digest(phase[2]), digest(reads)])
        if reply != 8:
            work = carry
    require(digest(pins) == RETURNS, "condition reads or intermediate results")
    return scans


def _measure(root):
    pins = {p: (size, sha) for p, size, sha, *_ in read(NPC)["source_files"]}
    for file in ("jaruga/event/event06n.create", "jaruga/event/event17.create"):
        checked(root, "data/npc/" + file, pins[file])
    probe, scripts, initial, fields = prior._finish(root, PATHS.values(), prior.first.load_report(),
                                                   _IssueProbe, {1, 6, 17})
    probe.roster = ()
    source = {i: scripts[p] for i, p in PATHS.items()}
    batches = []
    for fresh in (False, True):
        def fork(work):
            return {} if fresh else deepcopy(work)

        def take(key):
            probe.start(prior.first.STATES[-1])
            trace, bag, work = talk(probe, source[key], dict(initial), fork(fields), decline=True)
            return compact(trace), bag, work

        rows, failures = {}, {}
        rows["17"], bag, work = take(174)
        for k in branch.REWARDS:
            trace, _, _ = talk(probe, source[k], dict(bag), fork(work))
            rows[str(k)] = compact(trace)
        rows["6"], bag, work = take(61)
        for fault in FAULTS:
            trial, partial, w = talk(probe, source[62], dict(bag), fork(work), decline=True, fault=fault)
            retry, _, _ = talk(probe, source[62], partial, fork(w), decline=True)
            failures[fault] = [compact(trial), compact(retry)]
        trace, full, w = talk(probe, source[62], dict(bag), fork(work), decline=True)
        rows["grant"] = compact(trace)
        rows["direct"] = branch._refuse(probe, source[61], dict(full), fork(w))
        rows["repeat"], held, later = branch._active(probe, source[62], dict(full), fork(w), 6)
        rows["revisit"] = branch._refuse(probe, source[61], held, fork(later))
        require(probe.state(full) == FULL, "different inventory before service")
        scans = _boundary(probe, source[61], full, fork(w))
        batches.append((rows, failures, scans))
    return batches


def _grant(ordinal, count, fault=None):
    start = 6 if ordinal == 0 else 7
    requested = count if fault is None or fault.startswith("next_") else 1
    inserted = requested - int(fault is not None)
    ops = [["create"], ["insert"]] * inserted
    if fault:
        ops.extend([["create"]] if fault.endswith("factory") else [["create"], ["insert"]])
    post = deepcopy(FULL)
    post[0] = post[0][:start-5+inserted]
    return dict(selected=[[ordinal, 1]]*3, headers=[[12, 235], [1, 430]], replies=[4, 1], decline=True,
                stop="return", changes=[[2, ops]], cleared=[], requested=[2414]*requested,
                inserted=list(range(start, start+inserted)), post=post)


def _expected(confirmations):
    require(digest(confirmations) == alternatives.CONFIRMED, "unverified opening")
    rows = {k: confirmations[k] for k in ("6", "17")}
    for k in branch.REWARDS:
        rows[str(k)] = dict(selected=[[-1, -1]], headers=[], replies=[], decline=False, stop="_rand",
                            changes=[], cleared=[], requested=[], inserted=[], post=rows["17"]["post"])
    rows["grant"] = _grant(0, 2)
    rows["repeat"] = dict(selected=[[1, 1], None], headers=[[4, 231]], replies=[4], decline=False,
                          stop="return", changes=[[0, [["take", 6]]]], cleared=[], requested=[],
                          inserted=[], post=deepcopy(FULL))
    for name in ("direct", "revisit"):
        rows[name] = dict(section=[0, 1], header=service.OFFER, declined_header=None, post=deepcopy(FULL))
    failures = {f: [_grant(0, 2, f), _grant(2, 1) if f.startswith("next_") else _grant(0, 2)] for f in FAULTS}
    require(digest(rows) == TRACE and digest(failures) == RETRY, "grant or retry observations")
    scans = [[None, [0, 0], service.OFFER, "return", [], [], []],
             [8, [], None, "return", [], [], []],
             [4, [0], service.FINAL, "return", [], [], []],
             [1, [0, 0], None, service.PET, [], [], []]]
    return rows, failures, scans


def _check(expected, batches):
    require(serialize(batches) == serialize([expected, expected]), "carrier or restart mismatch")
    rows, failures, scans = batches[0]
    require(all(retry["post"] == FULL for _, retry in failures.values())
            and scans[-1][3] == service.PET and not any(scans[-1][4:]), "unsafe continuation")
    return dict(observations=rows, failures=failures, offer=scans)


def report(root=None):
    materials = _materials(frozen_catalogue()["source_event_blocks"])
    expected = _expected(alternatives.report()["confirmations"])
    batches = _measure(Path(root).resolve()) if root is not None else [expected, expected]
    return dict(schema="stoneage.quest.request-first-followup-boundaries.r1",
                carrier_sha256=prior.first.CARRIER, pins=[SECTIONS, TRACE, RETRY, RETURNS],
                no_indexed_issue=materials, **_check(expected, batches),
                limits=dict(player_write=False, material_origin=False, battle=False, live_travel=False,
                            pet_added=False, service_return=False, second_completion=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path)
    print(serialize(report(parser.parse_args().root)))
