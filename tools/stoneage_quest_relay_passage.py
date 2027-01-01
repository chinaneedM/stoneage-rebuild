"""Separate the 2603 numeric handoff from the two unverified route seams.

Read published projections only. A route to a timed tile is not an arrival.
After a conditional ingress the pre- and post-service walks remain separate.
"""
from collections import defaultdict
import json
import re

from tools import stoneage_quest_relay_evidence as relay
from tools import stoneage_quest_quiz_return_lanes as geometry

require = relay.require
CLOCK = ("STONEAGE-QUEST-REQUEST-CLOCK-20261225.json","fd28cff97d70b716a589b24b81948045977719fd")
PASSAGE = ("STONEAGE-QUEST-REQUEST-PASSAGE-20261225.json","5c89509f0e52b502c2794f2a384f27cb80d1ca5a")
# placement, destination, helper code, first measured approach, return approach
EXPECTED = ((2786,41,2,85,84),(2788,41,1,82,81),(2789,41,1,83,82),
            (2791,41,1,85,84),(2843,42,0,96,98))


def external_edges(lines):
    result = {}
    for s in lines:
        if not s.startswith("MATERIALIZABLE_WARP|"):
            continue
        m = re.fullmatch(r"MATERIALIZABLE_WARP\|source=(\d+),(\d+),(\d+)\|placement=(\d+)"
                         r"\|destination=(\d+),(\d+),(\d+)\|conditional_time=([01])", s)
        require(m, "unclassified placement")
        f,x,y,n,t,i,j,clock = map(int,m.groups())
        if t in (41,42) and f != t:
            require(n not in result and f==400 and (i,j)==(11,8) and clock==1,
                    "new or unconditional external ingress")
            result[n] = (x,y,t)
    require({n:edge[2] for n,edge in result.items()} == {r[0]:r[1] for r in EXPECTED},
            "different timed ingress census")
    return result


def compare(lines, clock, passage, renewal):
    require(passage["clock_blob"] == CLOCK[1] and not any(passage["limits"].values())
            and not any(clock["limits"].values()) and not renewal["real_route_verified"]
            and not renewal["recipient_service_return"], "unverified transport or service promoted")
    edges = external_edges(lines)
    data = passage["observation"]
    helper = clock["observation"]["helper"]
    require(data["entry"]["stand"] == [6000,72,54] and data["entry"]["steps"] == 42
            and data["entry"]["reached"] and set(data["approaches"]) == set(data["repeat"]) ==
            {str(n) for n in edges}, "different origin or approach set")
    codes, totals = defaultdict(set), {}
    for k,(n,target,code,first,repeat) in enumerate(EXPECTED):
        x,y,_ = edges[n]
        require(helper["decode"][k][0] == code, "time code changed")
        codes[target].add(code)
        for group, length in (("approaches",first), ("repeat",repeat)):
            r = data[group][str(n)]
            f,i,j = r["stand"]
            require(r["reached"] and f==400 and max(abs(x-i),abs(y-j))==1 and r["steps"] == length
                    and r["crossings"] == ([1318] if target==41 else [1314]), "invalid tile approach")
    counts = helper["counts"]
    for floor in (41,42):
        totals[str(floor)] = sum(counts[c+1] for c in codes[floor])
        require(clock["summary"]["coverage"][str(floor)] ==
                dict(codes=sorted(codes[floor]), matching_seconds=totals[str(floor)]),
                "repeated time code counted more than once")
        controls = data["blocked"][str(floor)]
        require([r["cells"] for r in controls] == ([6077,6079] if floor==41 else [6202,6204])
                and not any(r["reached"] for r in controls), "changed direct reachability")
    require(totals=={"41":2763,"42":2109} and counts[-1]==clock["summary"]["unmatched_seconds"]==528
            and sum(totals.values())+counts[-1] == clock["summary"]["seconds"] == 5400, "period mismatch")
    require(len(data["gates"]) == len(data["deliveries"]) == len(data["returns"]) == 4,
            "service approach scope")
    for k,(gate,desk,back) in enumerate(zip(data["gates"],data["deliveries"],data["returns"],strict=True)):
        floor = 41+k//2
        require(gate["reached"] and gate["stand"] == [floor,33-k%2,42] and gate["steps"] == (33 if floor==41 else 34)
                and desk["reached"] and desk["stand"] == ([41,35,25] if k%2==0 else [41,33,24])
                and desk["steps"] == 16 and not desk["crossings"] and back["reached"]
                and back["stand"] == [6000,74,55] and back["steps"] == 119
                and back["crossings"][-2:] == [2787,1315] and 2790 not in back["crossings"],
                "changed independent service or return leg")
    return dict(carried_states=len(renewal["carried_slots"]), conditional_ingresses=len(edges),
                time_helper_seconds=totals, unmatched_seconds=counts[-1],
                direct_walk_successes=0, post_service_reference_floor=41, return_steps=119,
                timed_crossing_observed=False, battle_transition_observed=False,
                verified_end_to_end_deliveries=0, player_save_written=False)


def report():
    renewal = relay.renewal_summary(relay.records(),relay.renewal_receipt())
    return compare(geometry.lines(geometry.GEOMETRY),relay.evidence.pinned(*CLOCK),
                   relay.evidence.pinned(*PASSAGE),renewal)


if __name__ == "__main__":
    print(json.dumps(report(),sort_keys=True,indent=2))
