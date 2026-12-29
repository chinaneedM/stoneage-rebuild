"""Public, read-only crosswalk for four empty-bag ticket observations.

These rows describe the recorded level-1, 99-stone inputs. They are neither
runtime plans nor a grant policy. No native calls, live objects or saves.
"""
from dataclasses import asdict, dataclass
from hashlib import sha256
import json

from tools import stoneage_quest_exchange_remaining as remaining
from tools import stoneage_quest_exchange_runtime as exchange
from tools import stoneage_quest_exchange_ticket as tickets
from tools.stoneage_map_world_chatroom_approach import CREATE_ISSUER, CREATE_HASHES, PINS, front_cell
from tools.stoneage_quest_exchange_audit import CARRIER, Site, require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_reconcile import REPLAY
from tools.stoneage_quest_exchange_sites import _load


GATES = "STONEAGE-O80-ORIGINAL-CHATROOM-TICKET-GATES-R1.json"
GATES_BLOB = "28ff91838691c8abe546a0846fdb64dad431db25"


@dataclass(frozen=True)
class EmptyTicket:
    site: Site
    script: str
    script_sha256: str
    section_sha256: str
    item: int
    item_row_sha256: str
    level: int
    gold: int
    post: tuple[tuple[int, int], ...]  # Original physical slot, item number.
    reference_counter: tuple[int, int, int]
    matching_input_floors: tuple[int, ...]


def _one(rows, **criteria):
    found = [r for r in rows if all(r[k] == v for k, v in criteria.items())]
    require(len(found) == 1, "missing or ambiguous ticket evidence")
    return found[0]


def _check_window(path, item, prior, current):
    """Join exact original inputs to their second observation and controls."""
    old = _one(prior["windows"], path=path)
    new = _one(current["windows"], path=path)
    pairs = list(zip(remaining.vectors(path), old["rows"], new["rows"], strict=True))
    require(len(pairs) == 11 and not new["conditions"]
            and all(v.tag == first[0] and digest(first) == digest(second[0])
                    for v, first, second in pairs), "different ticket windows")
    inputs = {v.tag: v for v, _, _ in pairs}
    rows = {v.tag: row for v, _, row in pairs}
    case = inputs["empty"]
    require(len(inputs) == 11 and case.ids == () and case.level == 1 and case.gold == 99
            and case.failure is None and case.changed is None and case.late_word == case.keyword == 0,
            "not an isolated empty ticket input")
    reward = [[5, item]]
    expected = [["empty", [[0, 1]] * 3, [12, 1], "return", True, [], [], 99, 1, [],
                 [item], [5], 1, 1, reward], ["make", "put"], [[0, 1], [0, 12, 235], []], None]
    # Plain Python equality would conflate booleans, integers and floats.
    require(digest(rows["empty"]) == digest(expected), "empty ticket observation drift")
    require(not remaining._eligible(path, case, remaining._fields(rows["empty"][0])),
            "old nonempty exchange boundary changed")
    double = reward + [[6, item]]
    require(rows["own"][0][-1] == rows["changed"][0][-1] == double
            and rows["other"][3] == [[0, 1], None, ["make", "put"], double, 99]
            and rows["zero"][0][3] == "_rand"
            and all(rows[tag][0][-4:] == [[], 0, 1, []] for tag in ("factory", "insert")),
            "different duplicate, reply or failed grant control")
    return case, tuple(map(tuple, rows["empty"][0][-1]))


def _crosswalk(prior, current, sources, gates, plans, items):
    require(len(plans) == 55 and all(p.ids for p in plans), "changed 55-case exchange scope")
    require(gates["source"]["whole_sha256"] == sources["carrier_sha256"] == CARRIER
            and gates["negative"]["no_ticket_award_or_consume_runtime"]
            and prior["inputs"]["max_gold_stub"] == 100000, "different source or wallet controls")
    results = []
    for i, (floor, item, _, script_hash, _, _) in enumerate(PINS):
        path = f"chatroom/ticket{floor}"
        key = (CREATE_ISSUER, 2*i)
        script = _one(sources["scripts"], path=path)
        section = _one(sources["sections"], path=path, ordinal=0)
        ref = script["site"]
        site = Site(tuple(ref["key"]), ref["file_sha256"], ref["block_sha256"],
                    ref["floor"], ref["x"], ref["y"], ref["graphic"])
        require(site.key == key and site.file_sha == CREATE_HASHES[CREATE_ISSUER]
                and (site.floor, site.x, site.y, ref["direction"]) == (floor, 18, 16, 6)
                and ref["time"] == 0 and ref["population_cap"] == 1
                and section["decision"] == REPLAY and section["replay_inputs"] == 4
                and section["condition_sha256"] == sha256(b"LV>0").hexdigest()
                and section["script_sha256"] == script["script_sha256"] == script_hash
                and section["GetItem"] == [[item, None]] and script["reward"] == item,
                "different indoor ticket counter")
        city = _one(gates["cities"], floor=floor)
        source = items[item]
        require(city["ticket_id"] == source["id"] == item and city["original_vendor_xy"] == [18, 16]
                and city["original_vendor_graphic_alias"] == site.graphic
                and city["source_file_pointers"][0] == path
                and city["item_master_row"] == source["line"]
                and city["item_master_row_sha256"] == source["sha256"]
                and city["item_master_graphic_number"] == source["imagenumber"], "ticket item source drift")
        existing = [p for p in plans if p.site.key == key]
        require(len(existing) == 4 and all(
            p.site == site and p.script == path and p.script_sha == script_hash
            and p.section == section["section_sha256"] and p.ordinal == p.keyword == 0
            and p.branch == 1 and p.requested == (item,) and p.inserted == (0,) for p in existing),
            "indoor counter differs from the existing exchange catalogue")
        case, post = _check_window(path, item, prior, current)
        matches = tuple(sorted(p.site.floor for p in plans if p.ids == (item,) and not p.keyword))
        counter = front_cell(dict(xy=(site.x, site.y), direction=ref["direction"]), 2)
        results.append(EmptyTicket(site, path, script_hash, section["section_sha256"], item,
                                   source["sha256"], case.level, case.gold, post, (floor, *counter), matches))
    require(tuple(r.matching_input_floors for r in results) == ((2012, 3012, 4012), (1012,), (), ()),
            "different complete single-ticket inputs")
    return tuple(results)


def observations():
    """Return four immutable records, keeping the 55 exchange plans untouched."""
    prior, current = remaining.load_report(), tickets.load_report()
    remaining.verify(prior)
    paid = tickets.verify(current)
    require(len(paid) == 36 and {p["map"] for p in paid} == {1000, 2000, 3000, 4000},
            "different paid ticket controls")
    return _crosswalk(prior, current, tickets.source_report(), _load(GATES, GATES_BLOB),
                      tuple(exchange.catalogue().values()), exchange.item_sources())


def audit():
    rows = observations()
    return dict(schema="stoneage.quest.exchange.empty-tickets.r1",
                evidence=[remaining.BLOB, tickets.BLOB, GATES_BLOB], rows=[asdict(r) for r in rows],
                matching_bags=sum(len(r.matching_input_floors) for r in rows),
                existing_exchange_cases=55, new_exchange_cases=0,
                limits=dict(birth_wallet_verified=False, live_presence=False, native_facing=False,
                            native_insertion=False, route_verified=False, repeated_issue_allowed=False,
                            catalogue_promotion=False, production_write=False))


if __name__ == "__main__":
    print(json.dumps(audit(), sort_keys=True))
