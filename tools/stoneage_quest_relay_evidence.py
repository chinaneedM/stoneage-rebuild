"""Compare 2603 in three numbered deliveries and the later independent offer.

Only compare complete archived post-states. A shared flag, item, or reward
list does not authorize splicing separate fixtures into one player history.
"""
import json

from tools import stoneage_quest_event47_evidence as evidence

require = evidence.require
PINS = {
    "sequence": ("SEQUENCE-20261225", "ee9f25a6b51924f2cfa2bdb36c1b4f97f4a421f8"),
    "lab": ("FULLBAG-20261225", "737c2ec0c7a74c988a5be0117c84d1c3499cb69f"),
    "relay": ("RELAY-20261225", "3e9c86cfb56fca025d28ad8bcd70e201f3df1589"),
    "offers": ("MINUS-OPENINGS-20261226", "41ab00734d550a1c8f7afe4e7b42748e0769d9c3"),
}
ITEMS = [2606,2605,2604]


def records():
    return {k:evidence.pinned("STONEAGE-QUEST-REQUEST-"+name+".json", sha)
            for k,(name,sha) in PINS.items()}


def fixed(entrance, lab):
    take, issue, finish, blocked = entrance["full_relay"]
    bag = [[slot,2417] for slot in range(5,20)]
    active = [bag,[4],[],1,20]
    ended = [bag,[],[4],1,20]
    require(take["post"] == [[],[4],[],1,20] and issue["post"] == active
            and issue["inserted"] == list(range(5,20)) and finish["post"] == ended
            and finish["requested"] == [2418] and not finish["cleared"] and not finish["inserted"]
            and blocked["post"] == ended and blocked["selected"][0] == [2,1]
            and not blocked["requested"] and not blocked["changes"], "fixed full bag or relay block")
    guard = lab["lab"]
    require(guard["sequence_blob"] == PINS["sequence"][1] and guard["rejected_deliveries"] == 2
            and guard["retained"] == dict(end=[],items_2417=15,now=[4])
            and guard["observed"] == dict(cleared=0,end=[4],inserted=0,requested=[2418])
            and not lab["summary"]["safe_to_promote"] and not guard["limits"]["native_rollback"],
            "isolated stop was promoted to a player delivery")
    return dict(archived_end=ended[2], lab_active=active[1], retained_slots=15,
                reward_inserted=False, next_issue_observed=False)


def series(steps, level, preceding, extra_flags, field):
    """Keep physical positions and carry unrelated equipment-free bag entries."""
    require(len(steps)==6, "six alternating steps required")
    finished = [4]+extra_flags
    bag = [[5+i,v] for i,v in enumerate(preceding)]
    for i, reward in enumerate(ITEMS):
        n, slot = 32+i, 5+len(bag)
        opened, paid = steps[i*2:i*2+2]
        require(opened["requested"] == [2603] and opened["inserted"] == [slot]
                and opened["post"] == [bag+[[slot,2603]],[n],sorted(finished),level,field]
                and opened["selected"][0] == [2-i,1], "wrong numbered issue")
        finished.append(n)
        bag.append([slot,reward])
        require(paid["requested"] == [reward] and paid["cleared"] == paid["inserted"] == [slot]
                and paid["post"] == [bag,[],sorted(finished),level,field]
                and paid["selected"][0] == [3-i,1], "wrong relay reward or flag")
    return steps[-1]["post"]


def inspect(d, catalogue):
    setters = [r for r in catalogue["source_event_blocks"] if 4 in r["end_set_flags"]]
    expected = {"jaruga/event/event04_1":10204, "my/chengren/chengren.arg":2000}
    require(len(setters) == 2 and {r["script_path"] for r in setters} == set(expected),
            "different event 4 setters")
    for r in setters:
        ref = evidence.one(catalogue["source_creation_references"],original_script_path=r["script_path"])
        require(r["event_number"] == 4 and ref["original_script_sha"] == r["source_file_sha"]
                and ref["floorid"] == expected[r["script_path"]], "event 4 source mismatch")
    sequence, relay = d["sequence"], d["relay"]
    require(not any(sequence["limits"][k] for k in ("live_alternate_position","travel","level_earned"))
            and not any(relay["limits"][k] for k in ("event4_reached","live_sites","repeatable_reward")),
            "fixtures not a natural route")
    chains = sequence["observation"]["entrance"]["chains"]
    stuck = fixed(chains,d["lab"])
    first, last = chains["relay_first"], chains["interlock_first"]
    require(len(first) == len(last) == 11 and first[0]["post"] == last[0]["post"] == [[],[],[4],30,20]
            and last[4]["post"] == [[[5,2735]],[],[4,41,42],30,22], "wrong alternate predecessor")
    series(first[1:7],30,[],[],20)
    series(last[5:],30,[2735],[41,42],22)
    a, b = first[-1]["post"], last[-1]["post"]
    require(a[1:] == b[1:] == [[],[4,32,33,34,41,42],30,22]
            and a[0] == [[5,2606],[6,2605],[7,2604],[8,2735]]
            and b[0] == [[5,2735],[6,2606],[7,2605],[8,2604]], "lost branch-specific slot order")
    anchor = series(relay["observation"]["main"],1,[],[],20)
    decline = relay["observation"]["controls"]["later-branch"]
    require(decline["replies"] == [32,8] and decline["post"] == anchor and not decline["requested"]
            and decline["selected"][0] == [4,2], "declined reissue is not a fourth 2603")
    offers = d["offers"]
    # Six earlier contrast cases precede both seimu inputs in the scan list.
    require(len(offers["inputs"]) == 411 and len(offers["scans"]) == 417
            and offers["summary"]["contrasts"] == 6
            and offers["inputs"][408:410] == [[[2603],[],[4,32,33,34],1],[[2603],[],[],35]]
            and offers["scans"][414:416] == [[[0,4],1,[0,32,235],[]],[[0,1,2,3,4],2,[0,32,235],[]]]
            and not offers["limits"]["confirmation"] and not offers["limits"]["reward"],
            "different independent offer observations")
    require(not any(item == 2603 for state in (a,b,anchor) for _,item in state[0]),
            "unexpected fourth voucher")
    return dict(fixed=stuck, source_floors=expected, observed_level_30_orders=[a[0],b[0]],
                numbered_rewards=ITEMS, end_flags=a[2], field17=a[4], active_vouchers_remaining=0,
                independent_openings=2, fourth_voucher_obtained=False, continuous_reward_verified=False,
                alternate_live_contact_verified=False, player_save_written=False)


def renewal_receipt():
    record = evidence.pinned("STONEAGE-QUEST-RELAY-RENEWAL-20270101.json",
                             "b5751c562cd636da12ce3135b4f73ec0e55a4829")
    require(record["workflow_conclusion"] == "success" and record["checks_passed"] == 5,
            "unaccepted renewal")
    return record["observation"]


def renewal_summary(d, result):
    """Compare both independent contact outcomes with the exact pre-grant bag."""
    require(result["verified"] and result["repeat_count"] == 2 and result["synthetic_services"]
            and not any(result[k] for k in ("sentinel_semantics_proven","travel_verified",
                "random_service_executed","reward_granted","player_save_modified",
                "production_handler_enabled","private_text_exported")), "renewal scope")
    chains = d["sequence"]["observation"]["entrance"]["chains"]
    before = {
        "control": [[],[],[4,32,33,34],1,20],
        "relay": d["relay"]["observation"]["main"][-1]["post"],
        "before_interlock": chains["relay_first"][6]["post"],
        "relay_first": chains["relay_first"][-1]["post"],
        "interlock_first": chains["interlock_first"][-1]["post"],
    }
    require(len(result["rows"]) == len(before), "renewal case count")
    slots = {}
    for name, state in before.items():
        row = evidence.one(result["rows"], case=name)
        slot = len(state[0])+5
        after = [state[0]+[[slot,2603]],*state[1:]]
        require(row["before"] == state and row["accepted"] == after and row["inserted"] == slot
                and row["decline_unchanged"], "wrong renewal slot, predecessor or flags")
        require(row["issuer_open_removed"] == [slot] and row["issuer_post"] == state,
                "wrong issuer opening debit")
        require(row["recipient_declined"] and row["recipient_confirm_removed"] == [slot]
                and row["recipient_stopped"] and not row["recipient_successor"],
                "interrupted recipient cannot supply a successor")
        slots[name] = slot
    return dict(control_slot=slots.pop("control"), carried_slots=slots, repetitions=2,
                issuer_opening_removed=True, recipient_service_return=False, real_route_verified=False)


def report():
    data = records()
    earlier = inspect(data, evidence.pinned(*evidence.PINS["catalogue"]))
    return dict(earlier_observations=earlier,
                later_isolated_renewal=renewal_summary(data, renewal_receipt()))


if __name__ == "__main__":
    print(json.dumps(report(),sort_keys=True,indent=2))
