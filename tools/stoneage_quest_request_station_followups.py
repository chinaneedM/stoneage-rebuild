"""Separate five 31 offers, independent service decisions and preset messages.

The station save and four revisit fixtures each own their starting image.
A callback post-image does not establish a saved successor. All reads and
writes below use existing public receipts or disposable test directories.
"""
import argparse
from collections import defaultdict

from tools import stoneage_quest_request_message_special as special
from tools import stoneage_quest_request_revisit_guard as guard
from tools import stoneage_quest_request_section_saves as saves
from tools import stoneage_quest_request_station_outcomes as outcomes
from tools import stoneage_quest_request_stations as stations
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_delivery_evidence import _same
from tools.stoneage_quest_request_garuna import _post
from tools.stoneage_quest_request_probe import digest
from tools.stoneage_quest_request_relay import serialize

SITES = range(25, 30)


def _messages(entries, sections):
    """The last site has only its empty-bag message, in group one."""
    source = _load(special.NAME, special.BLOB)["entries"]
    positions = [i for i, r in enumerate(entries) if r["script"] in stations.PATHS[25:]]
    require(positions == list(range(9)), "missing or duplicate message position")
    grouped = defaultdict(list)
    for pos in positions:
        row = entries[pos]
        require(_same(row, source[pos]), "different message input, owner or recorded action")
        site = stations.PATHS.index(row["script"])
        declared, _, code = stations.FINALS[site-25]
        group = row["group"]
        slots = [[5, declared]] if site != 29 and group == 1 else []
        empty = row["empty"]
        require(row["ordinal"] == 1 and row["section"] == sections[site, 1][-1]
                and row["input"] == [slots, [], [28, 31], 1, 20] and row["roster"] == [[code, 0, 1]]
                and row["selected"] == [1, group] and row["header"] == [0, 4, 231]
                and row["stop"] == "return" and not row["ops"] and row["accept_del"] == [1]
                and empty["selected"] == [-1, -1] and empty["stop"] == "_rand"
                and empty["header"] is None and not empty["ops"], "different message controls")
        grouped[site].append(dict(position=pos, group=group, before=row["input"], roster=row["roster"],
                                  selected=row["selected"], header=row["header"], trace=row["trace_sha256"],
                                  empty_stop=empty["stop"], empty_trace=empty["trace_sha256"]))
    require([[r["group"] for r in grouped[i]] for i in SITES] == [[1, 2]]*4 + [[1]], "message scope")
    return grouped


def _sites(doc, messages, sections):
    table = outcomes.report()
    offers = {r["site"]: r for r in table["different_inputs"] if r["source"] == "offers"}
    stops = {r["site"]: r for r in table["entries"] if r["number"] == 31}
    data = doc["observations"]
    for i, site in enumerate(SITES):
        offer, opening = offers[site], stops[site]
        witness, = opening["witnesses"]
        accept = sections[site, 0]
        require(doc["offer_sites"][i] == site and offer["position"] == i
                and digest(data["offers"][i]) == offer["trace"] and offer["replies"] == [8]
                and offer["before"] == offer["post"] == data["chain"][-1]["post"]
                and offer["script"] == opening["script"] == stations.PATHS[site]
                and opening["section"] == accept[-1] and opening["before"] == [[[5, 2517]], [31], [28], 1, 20]
                and witness["replies"] == [4, 1] and witness["position"] == 13+i
                and witness["stop"] == outcomes.service.PET and witness["debit"] == "not_entered",
                "mismatched offer and service references")
        yield dict(site=site, script=opening["script"], offer=i, declined_input=offer["before"],
                   opening=opening["index"], trial=witness["position"], confirmation_input=opening["before"],
                   service_stop=witness["stop"], declared_item=accept[5], declared_pet=accept[6],
                   messages=messages[site])


def _checkpoint(chain):
    # The final row lies outside the save plan. Verify its provenance even
    # though the trial must reject every contact after the retained row.
    require(_same(chain, _load(stations.NAME, stations.BLOB)["observations"]["chain"]),
            "different station contacts")
    expected = ["returned"]*6 + ["retained", "closed"]
    with saves._Trial("stations") as trial:
        results = []
        for i, (row, reason) in enumerate(zip(chain, expected, strict=True)):
            prior = trial.last
            result = trial.apply(row)
            trial.reopen()
            require(result == reason
                    and (prior != trial.last) == (i < 6)
                    and _same(_post(trial.state), chain[min(i, 5)]["post"]), "station save boundary")
            results.append(result)
        return dict(results=results, last_saved_step=5, readback=_post(trial.state),
                    observed_after_28=chain[6]["post"], observed_after_31_request=chain[7]["post"])


def _revisits():
    for ref in outcomes.handoff()["pairs"]:
        pair = guard._pair(ref["case"])
        first, again = (guard._record(pair, k) for k in ("first", "again"))
        require([digest(pair[k]) for k in ("first", "again")] == [ref["first"], ref["again"]]
                and _same(pair["again"]["post"], ref["after"]), "different revisit pair")
        with guard._Trial(pair["key"]) as trial:
            before = trial.store.load(guard.SLOT)
            result = trial.check(first)
            follow = trial.check(again)
            require(result == ("retained" if ref["insertion_step"] == 0 else "incomplete")
                    and follow == "orphan" and trial.store.load(guard.SLOT) == before,
                    "revisit saved an unverified successor")
            yield dict(index=ref["index"], case=ref["case"], insertion_step=ref["insertion_step"],
                       first=result, again=follow, readback=pair["before"], observed_after=ref["after"])


def report():
    doc = stations.load_report()
    sections = {(r[0], r[1]): r for r in doc["sections"]}
    grouped = _messages(special.report()["entries"], sections)
    sites = list(_sites(doc, grouped, sections))
    messages = [m for s in sites for m in s["messages"]]
    checkpoint = _checkpoint(doc["observations"]["chain"])
    pairs = list(_revisits())
    require(all(_same(r["readback"], checkpoint["readback"]) for r in pairs[:3])
            and all(_same(r["observed_after"], checkpoint["observed_after_31_request"]) for r in pairs[:3])
            and len(pairs) == 4 and pairs[3]["observed_after"][1] == [], "different saved or observed state")
    summary = dict(declines=len(sites), independent_stops=len(sites), preset_messages=len(messages),
                   with_preset_item=sum(bool(m["before"][0]) for m in messages),
                   empty_roster_stops=sum(m["empty_stop"] == "_rand" for m in messages),
                   distinct_message_traces=len({m["trace"] for m in messages}),
                   distinct_empty_traces=len({m["empty_trace"] for m in messages}),
                   last_saved_step=checkpoint["last_saved_step"], orphan_revisits=len(pairs))
    return dict(schema="stoneage.quest.request-station-followups.r1", summary=summary,
                sources={m.NAME: m.BLOB for m in (stations, special, outcomes.service, guard.audit)},
                sites=sites, checkpoint=checkpoint, revisits=pairs,
                limits=dict(joined=False, service_return=False, message_reply=False, pet_received=False,
                            earned_31_completion=False, player_write=False, gameplay=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    result = report()
    print(serialize(result if args.details else result["summary"]))
