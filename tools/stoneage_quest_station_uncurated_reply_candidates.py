"""Resolve reply-shaped addresses left outside the 425 observed positions.

Check the owner before comparing state. Never use post-state as pre-state.
"""
from collections import Counter
import json

from tools import stoneage_quest_station_reply_corpus_audit as corpus
from tools import stoneage_quest_request_carried_stops as stops
from tools import stoneage_quest_request_chain as chain
from tools import stoneage_quest_request_first as first
from tools import stoneage_quest_request_flag_71 as flag
from tools import stoneage_quest_request_flag_masks as masks
from tools import stoneage_quest_request_jaruga_material as material
from tools import stoneage_quest_request_other_debits as other
from tools import stoneage_quest_request_parallel as parallel
from tools import stoneage_quest_request_poru as poru
from tools import stoneage_quest_request_reply_sources as src
from tools import stoneage_quest_request_sink as sink
from tools import stoneage_quest_request_uncertain as uncertain
from tools import stoneage_quest_request_unpaired as unpaired
from tools import stoneage_quest_station_raw_source_replay as station
from tools.stoneage_quest_nonstation_source_branch_inventory import digest, require, pending_targets


def _scopes():
    # A set can only rule an owner out. It cannot identify a particular NPC.
    return {
        chain.NAME: set(chain.ORDER), first.NAME: set(first.PATHS.values()),
        flag.NAME: set(flag.ORDER), masks.NAME: {flag.A}, material.NAME: {material.PATH},
        other.NAME: {other.PATH}, sink.NAME: set(sink.PATHS.values()),
        uncertain.NAME: {uncertain.PET, uncertain.MAIL, uncertain.HAND},
        poru.NAME: {*poru.ASK.values(), *poru.GIVE.values(), poru.AUX},
        stops.NAME: {path for *_, ask, give in stops._inputs() for path in (ask, give)},
    }


def _owners(name, p, doc, scopes):
    """Only called on the remaining, manifest-pinned selector/header candidates."""
    if name in scopes:
        return scopes[name]
    if name == src.station.stations.NAME:
        require(p[:2] == ["observations", "offers"], "unreviewed station control")
        return {src.station.stations.PATHS[doc["offer_sites"][p[2]]]}
    if name == parallel.NAME:
        require(p[0] == "runs" and p[2:] == ["rows", 0], "unreviewed parallel position")
        return {parallel.PATHS[4]}
    if name == unpaired.NAME:
        require(p[1] == "writers", "unreviewed unpaired position")
        return {unpaired.WRITERS[tuple(map(int, p[2].split("/")))][0]}
    if name == src.collection.NAME:
        return {src.collection.PATHS[int(p[1])]}
    if name == src.ruri.NAME:
        if p[1] in ("boundary", "service_controls"):
            return {src.ruri.PATHS[3]}
        require(p[1] == "controls", "unreviewed Ruri position")
        return {src.ruri.PATHS[i] for tag, i, *_ in src.ruri.controls() if tag == p[2]}
    if name == src.supplied.NAME:
        number, = [n for tag, n, _ in src.supplied._cases() if tag == p[1]]
        module, _, order = src.supplied.SCRIPTS[number]
        return {module.PATHS[order[p[3]]]}
    if name == src.jaruga.NAME:
        require(p[1] in ("loaded", "route"), "unreviewed Jaruga position")
        return {src.jaruga.PATHS[src.jaruga.ORDER[p[-1]]]}
    if name == src.quartet.NAME:
        if p[1] == "controls":
            return {src.quartet.PATHS[i] for tag, i, *_ in src.quartet.controls() if tag == p[2]}
        return {src.quartet.PATHS[order[p[3]]] for _, group, key, _, order, _ in src.handoffs._cases()
                if [group, key] == p[1:3]}
    if name == src.branches.NAME:
        b = src.branches
        if p[1] == "cross":
            site = doc["observations"]["cross"][p[2]]["order"][p[-1]]
            return {b.PATHS[site]}
        n = int(p[1])
        if p[2] == "controls":
            return {b.PATHS[i] for tag, i, *_ in b.controls(n) if tag == p[3]}
        if n == 2 and p[2] == "routes":
            return {b.PATHS[b.ORDERS[int(p[3])][p[4]]]}
        require(n in (6, 17), "unreviewed branch position")
        return {path for site, path in b.PATHS.items() if site // 10 == n}
    if name == src.routes.NAME:
        mod = src.routes.ROUTES[p[1]]
        if p[2] == "main":
            site = mod.ORDER[p[3]]
            return {mod.PATHS[site] if mod is src.routes.transfer else site}
        require(p[2] == "controls", "unreviewed route position")
        checks = (mod.checks() if mod is src.routes.transfer
                  else (case for group in mod.checks() for case in group))
        return {case.path for case in checks if case.tag == p[3]}
    if name == src.sequence.NAME:
        if p[1] == "origin":
            require(p[4] == "route" and p[5] > 0, "unreviewed origin position")
            tr = src.routes.transfer
            return {tr.PATHS[tr.ORDER[p[5]-1]]}
        entrance = src.sequence.entrance
        require(p[1] == "entrance", "unreviewed sequence position")
        if p[2] == "chains":
            return {(entrance.ORDERS | entrance.BLOCKED)[p[3]][p[4]]}
        require(p[2] == "controls", "unreviewed entrance position")
        return {c.path for c in entrance.controls() if c.tag == p[3]}
    raise ValueError(f"unreviewed source position {name} {p}")


def _exception(pointer, doc):
    p = pointer["position"]
    if pointer["kind"] == "boolean":
        require(p == ["limits"] and doc["limits"]["replies"] is False, "review flag")
        return "limit_flag", set()
    if p == ["separate_message"]:
        require(doc[p[0]]["replies"] == [], "review separate message")
        return "empty_message", set()
    if p[:2] == ["quantity", "windows"]:
        return "quantity_view", {doc["quantity"]["source"]["path"]}
    require(pointer["source"] == src.divergent.NAME and p == ["observations", "initial", 6]
            and doc["observations"]["initial"][6]["stop"] == "_NPC_RandItemGet", "review interruption")
    return "other_service_stop", {src.divergent.PATHS[4]}


def _exclude(owners, targets):
    require(bool(owners) and owners.isdisjoint(targets), "possible owner overlap requires input review")


def report():
    audit = corpus.report()
    scopes, loaded, entries = _scopes(), {}, []
    inputs = pending_targets() + station.targets()
    targets = {e["script"] for e in inputs}
    for pointer in audit["positions"]:
        if pointer.get("curated"):
            continue
        exceptional = pointer["kind"] in ("nonstandard", "boolean")
        if not exceptional and not (pointer["station_signature"] or pointer["nonstation_signature"]):
            continue
        source, path = pointer["source"], pointer["position"]
        if source not in loaded:
            raw = (corpus.REC / source).read_bytes()
            require(corpus.git_blob(raw) == pointer["blob"], "source changed after scan")
            loaded[source] = json.loads(raw, object_pairs_hook=corpus._unique)
        doc = loaded[source]
        row = doc
        for key in path:
            row = row[key]
        require(digest(row) == pointer["trace"], "different candidate trace")
        if exceptional:
            reason, owners = _exception(pointer, doc)
        else:
            reason, owners = "other_script_scope", _owners(source, path, doc, scopes)
        if reason not in ("limit_flag", "empty_message"):
            _exclude(owners, targets)
        entries.append(dict(pointer, reason=reason, possible_scripts=sorted(owners)))
    summary = dict(inputs=len(inputs), files_checked=audit["summary"]["files"],
                   reasons=dict(Counter(e["reason"] for e in entries)),
                   station_signature=sum(e["station_signature"] for e in entries),
                   nonstation_signature=sum(e["nonstation_signature"] for e in entries),
                   surviving_candidates=0)
    return dict(summary=summary, entries=entries, positions_sha256=audit["positions_sha256"],
                sha256=digest(entries), establishes_return=False, player_write=False)


if __name__ == "__main__":
    print(json.dumps({k: v for k, v in report().items() if k != "entries"}, sort_keys=True))
