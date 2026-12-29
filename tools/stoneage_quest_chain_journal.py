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
# Exact ordinary gates from #1515 and #1509; never include the held gate.
FOLLOWUP_GATES={
    1784:((200,421,577),(20301,18,6)),
    1789:((20301,281,125),(200,501,647)),
    1179:((200,433,742),(20801,33,69)),
    1182:((20801,12,4),(20802,10,3)),
    1184:((20802,5,40),(20803,21,7)),
    1186:((20803,37,4),(20804,33,4)),
    1188:((20804,11,37),(20805,36,3)),
    1190:((20805,44,21),(20806,46,32)),
    1192:((20806,46,12),(20807,5,38)),
}
FOLLOWUP_REFS={3:(1823,1784,1789,1179),4:(1825,1784,1789,1179)}
INSIDE_REFS=(1182,1184,1186,1188,1190,1192)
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
    followup:str|None=None

    @property
    def status(self):
        return chain.STATUS[self.phase]

    @property
    def label(self):
        return "6/7/8/17号任务" if self.followup else "6/7/8号任务"

    @property
    def followup_route(self):
        if self.phase!=7 or self.followup not in ("ready","active"):
            return ()
        from tools import stoneage_quest_seventeen_runtime as task
        gates={**GATES,**FOLLOWUP_GATES}
        inside=Leg("到17号材料门",task.STAND,INSIDE_REFS,tuple(gates[n] for n in INSIDE_REFS),
                   task.GATE_STAND,task.GATE_POINT,"东")
        if self.followup=="active":
            return (inside,)
        refs=FOLLOWUP_REFS[self.home]
        return (Leg("接取17号",chain.STEPS[-1].stand,refs,tuple(gates[n] for n in refs),
                    task.STAND,task.SITE[:3],"东"),inside)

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
        followup=None
        from tools import stoneage_quest_seventeen_runtime as task
        next_binding=getattr(adapter,"seventeen",None)
        if type(next_binding) is task.Binding and next_binding.chain is binding:
            q=task.stage(next_binding,session)
            if q in ("ready","active"):
                contact=next_binding.people[0]
                site,actor=contact.site,contact.actor
                reg=adapter._gate.registry_provider()
                if (site.key==task.KEY and task.KEY not in adapter._sites
                        and (site.floor,site.x,site.y,site.graphic)==task.SITE
                        and pack.source_present(task.KEY) and _live_object(adapter._gate,site)==actor
                        and _row_signature(pack.exchanges[task.KEY],site)==contact.signature
                        and tuple(o for o in reg.query(actor.position).objects if o.kind==CHARACTER)==(actor,)
                        and task.gate_live(pack,adapter,next_binding,reg)):
                    followup=q
                    if q=="active":
                        phase=7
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
        return Entry(session.hometown_ordinal,pos,phase,followup)
    except (AttributeError,IndexError,KeyError,TypeError,ValueError):
        return None
