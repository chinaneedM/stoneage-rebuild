"""Read-only F6 route guidance for the source-bound chain.

Fixed directed placement pairs come from already accepted ordinary walk
receipts. No pathfinder, native source, private text or transaction is
executed by this portable display adapter.
"""
from dataclasses import dataclass

from tools import stoneage_quest_chain_runtime as chain
from tools.stoneage_runtime_occupancy_registry import CHARACTER
from tools.stoneage_quest_exchange_runtime import Runtime,LocalRuntimeSessionState,_live_object,_row_signature
from tools.stoneage_quest_station_directions import Point,Gate

# The 19 unique directed placements exercised by the two profiles.
GATES={
    4257:((3006,20,21),(3000,90,60)),
    4303:((4006,10,20),(4000,80,90)),
    1071:((3000,56,117),(200,570,376)),
    1089:((4000,104,55),(200,304,599)),
    1087:((200,303,599),(4000,103,55)),
    1822:((200,98,425),(20401,29,49)),
    1823:((20401,29,49),(200,98,425)),
    1824:((200,99,425),(20401,28,49)),
    1825:((20401,28,49),(200,99,425)),
    1828:((20401,42,10),(20402,42,10)),
    1829:((20402,42,10),(20401,42,10)),
    1830:((20402,12,7),(20403,14,5)),
    1831:((20403,14,5),(20402,12,7)),
    1834:((20403,46,31),(20404,6,35)),
    1835:((20404,6,35),(20403,46,31)),
    1836:((20404,20,7),(20405,12,29)),
    1837:((20405,12,29),(20404,20,7)),
    1838:((20405,38,9),(20406,23,34)),
    1839:((20406,23,34),(20405,38,9)),
}
STARTS={3:(3006,21,16),4:(4006,14,20)}
ROUTES={
    3:((4257,1071,1822),(1823,1087),(1089,1822),
       (1828,1830,1834),(1836,1838),(),(1839,1837,1835,1831,1829)),
    4:((4303,1089,1824),(1825,1087),(1089,1824),
       (1828,1830,1834),(1836,1838),(),(1839,1837,1835,1831,1829)),
}
TITLES=("接取6号","领取两件2414","接取7号","领取2424","交付7号","接取8号","交付8号")
FACING={"q":"北","Up":"东北","Right":"东南"}

@dataclass(frozen=True,slots=True)
class Leg:
    title:str
    start:Point
    placements:tuple[int,...]
    gates:tuple[Gate,...]
    end:Point
    speaker:Point
    facing:str

@dataclass(frozen=True,slots=True)
class Entry:
    home:int
    position:Point
    phase:int

    @property
    def status(self):
        return chain.STATUS[self.phase]

    @property
    def route(self):
        rows=[]
        for index in range(self.phase,len(chain.STEPS)):
            step=chain.STEPS[index]
            refs=ROUTES[self.home][index]
            start=STARTS[self.home] if index==0 else chain.STEPS[index-1].stand
            speaker=chain.PEOPLE[step.person][3][:3]
            rows.append(Leg(TITLES[index],start,refs,tuple(GATES[n] for n in refs),
                            step.stand,speaker,FACING[step.pose]))
        return tuple(rows)


def entry(pack,session):
    adapter=getattr(pack,"quest_exchange_transactions",None)
    binding=getattr(adapter,"chain",None)
    try:
        if (type(adapter) is not Runtime or type(binding) is not chain.Binding
                or adapter._pack is not pack or adapter._gate is not pack.live_gate
                or adapter.one is not binding.one or pack.quest_runtime_enabled is not True
                or type(session) is not LocalRuntimeSessionState
                or set(binding.people)!=set(range(5)) or set(binding.items)!=set(chain.ITEM_ROWS)):
            return None
        phase=chain.stage(binding,session)
        if phase is None:
            return None
        p=session.player_position
        pos=p.floor_id,p.x,p.y
        if any(type(n) is not int for n in pos):
            return None
        registry=adapter._gate.registry_provider()
        for n,contact in binding.people.items():
            site,actor=contact.site,contact.actor
            create,ordinal,arg,point,_=chain.PEOPLE[n]
            key=site.key
            if (key!=(create,ordinal) or (site.floor,site.x,site.y,site.graphic)!=point
                    or key in adapter._sites or not pack.source_present(key)
                    or _live_object(adapter._gate,site)!=actor
                    or _row_signature(pack.exchanges[key],site)!=contact.signature
                    or tuple(o for o in registry.query(actor.position).objects if o.kind==CHARACTER)!=(actor,)):
                return None
        return Entry(session.hometown_ordinal,pos,phase)
    except (AttributeError,IndexError,KeyError,TypeError,ValueError):
        return None
