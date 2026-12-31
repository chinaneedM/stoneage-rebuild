"""Eleven exact corridor gate callbacks and in-caller original item deletion.

Execute only the original selector, confirmation, condition, dispatcher,
deletion and warp-message functions in an isolated CPU. Inventory slots,
coordinate validity and external effects are bounded synthetic services;
stop at the original warp request, never move a real actor. Preserve
numeric observations for both valid and invalid coordinate replies.
"""
from pathlib import Path
from hashlib import sha256
import json,re,struct

from tools.stoneage_map_world_10202_gate_replay import NPC,PERSON,FD,START,RETURN,SCRATCH,FRAME,STACK,BUF,single_point
from tools.stoneage_map_world_10202_predicate import PASS,SELECT,CALLBACK,require,inventory
from tools.stoneage_recovered25_enemy_exp_binary_preflight import sections
from tools.stoneage_transport_usage_probe import field
from tools.stoneage_map_world_priority_warpman import key_fields
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import symbols
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_courier_action_frontier import PINS
from tools import stoneage_quest_quiz_corridor_gates as free
from tools import stoneage_quest_quiz_issuer_world as issuer

DELETE="_NPC_ActionDelItem"
TIME_CHECK="_check_TimeTicketMap"
TIME_RETURN=4874318
LOG_READ_RETURNS=frozenset((5145067,5145098,5145124,5145690,5145716,5145735))
BAD_POINT_ACTOR_RETURN=4879234
ARCHIVE="STONEAGE-QUEST-QUIZ-ISSUER-WORLD-20261231.json"
ARCHIVE_BLOB="4f17a3415e94e64311ba9471b5c0cbf0e6c372ad"


def accepted_issuer_world():
    r=_load(ARCHIVE,ARCHIVE_BLOB);o=r["observation"]
    require(r["workflow_conclusion"]=="success" and r["checks_passed"]==7
            and o["verified"] and o["controls"]==len(o["rows"])==102
            and len(o["sites"])==4 and all(x["qualified"] for x in o["sites"])
            and o["counts"]==dict(purchased=30,funds_held=12,capacity_held=6,cancelled=6,
                                  non_sale=24,transaction_held=12,stale_or_held=12)
            and o["temporary_save_readbacks"]==30 and o["protected_failed_issuance"]==12
            and all(x["prior_save_unchanged"] for x in o["rows"])
            and not any(o[k] for k in ("production_handler_enabled","natural_ticket_obtained",
                "natural_route_verified","actual_wallet_debited","actual_ticket_issued",
                "player_save_modified","registry_modified","private_text_exported")),
            "different accepted issuer world")
    return o


def _fingerprint(f):
    return sha256(json.dumps(f["instructions"],separators=(",",":")).encode()).hexdigest()


def split_one(value,delimiter,index):
    require(delimiter in (b",",b"&",b"=",b">",b"<",b"*") and 1<=index<=5,
            "unqualified corridor token")
    parts=value.split(delimiter)
    return parts[index-1] if index<=len(parts) else None


def signed32(value):
    require(type(value) is int and 0<=value<=0xffffffff,"invalid original integer")
    return value if value<0x80000000 else value-0x100000000


def format_count_message(fmt,value,source_messages):
    """One exact original source message with one signed %4d.

    The synthetic frame begins at the accepted FREE anchor, after the
    floor-count preparation. The operand is NOT a measured population.
    """
    require(type(fmt) is bytes and fmt in source_messages
            and fmt.count(b"%4d")==1 and fmt.count(b"%")==1
            and b"\0" not in fmt and len(fmt)<1024,
            "unqualified original count format")
    number=signed32(value)
    result=fmt.replace(b"%4d",("%4d"%number).encode("ascii"))
    require(len(result)<1024,"different count message extent")
    return result


def allowed_items(c):
    if c["kind"]=="entrance":return {int(c["delitem"].split("*")[0])}
    require(c["kind"] in ("exit","cleanup"),"event gate held")
    return {2751,2752,2754}


def expected_deletion(c,bag):
    slots=[i for item in sorted(allowed_items(c)) for i in sorted(bag)
           if 5<=i<=19 and bag[i]==item]
    return (slots[:1] if c["kind"]=="entrance" else slots)


DIAGNOSTIC_ARCHIVE="STONEAGE-QUEST-QUIZ-CORRIDOR-CALLBACK-DIAGNOSTIC-20261231.json"
DIAGNOSTIC_BLOB="a5aa453cdb060c6b5b8a896684d696b69440a697"


def diagnostic():
    r=_load(DIAGNOSTIC_ARCHIVE,DIAGNOSTIC_BLOB);o=r["observation"]
    require(r["workflow_conclusion"]=="failure" and r["early_joint_identical"]
            and r["boundary_counts"]=={"RETURN":15,"unmeasured:_CHAR_getInt":95,
                 "unmeasured:__CHAR_CHECKINDEX":6,"unmeasured:_check_TimeTicketMap":12}
            and o["verified"] is False and o["selector_controls"]==o["confirm_controls"]==73
            and o["cancel_controls"]==11 and o["invalid_coordinate_controls"]==43
            and o["additional_cleanup_controls"]==12 and len(o["observations"])==11
            and not any(o[k] for k in ("actual_ticket_consumed","actual_transfer_executed",
                "actual_currency_debited","event_gate_executed","production_handler_enabled",
                "player_save_modified","private_text_exported")),"different third corridor diagnostic")
    return o


def extends_diagnostic(old,new):
    """All old completed rows remain exact; incomplete rows retain their observed prefix."""
    if (old["key"]!=new["key"] or old["source_sha256"]!=new["source_sha256"]
            or old["selectors"]!=new["selectors"]
            or any(new["callback_fingerprints"].get(k)!=v for k,v in old["callback_fingerprints"].items())):
        return False
    extra=("log_actor_reads","actor_checks","time_ticket_checks")
    def check(a,b):
        if a is None or b is None:return False
        p={k:v for k,v in b.items() if k not in extra}
        if not a["boundary"].startswith("unmeasured:"):
            # The earlier probe already provided this actor-index service,
            # but did not log it. Only the exact fifteen counted-item
            # refusal cases may gain this one observation; all old fields
            # and the other added arrays must still be identical/empty.
            refused=(a["boundary"]=="RETURN" and a.get("case") in
                     ("missing","wrong","equipment_only") and a["choice"]==4
                     and a["checks"]==[[PASS,0],[DELETE,0]] and not a["removed"]
                     and a["after"]==a["items"])
            actor=[[5144275,PERSON]] if refused else []
            return (p==a and b["actor_checks"]==actor
                    and not b["log_actor_reads"] and not b["time_ticket_checks"])
        fixed=("case","choice","valid","level","items","events")
        lists=("effects","checks","removed","retired","slots","item_reads","actor_reads",
               "work_reads","work_writes","coordinate_requests","suppressed","hits",
               "item_notices","point_keys")
        counts=("field_queries","point_checks","logs","talks")
        return (all(a.get(k)==b.get(k) for k in fixed)
                and all(b[k][:len(a[k])]==a[k] for k in lists)
                and all(b[k]>=a[k] for k in counts)
                and all(k not in a or a[k]==b.get(k) for k in ("literal_point","requested"))
                and (not a["delitem_queried"] or b["delitem_queried"])
                and all(pair in a["after"] for pair in b["after"]))
    if not check(old["cancel"],new["cancel"]):return False
    for key in ("confirmations","invalid_coordinates","extra_cleanup"):
        if len(old[key])!=len(new[key]) or not all(check(a,b) for a,b in zip(old[key],new[key],strict=True)):
            return False
    return True


COMPLETE_DIAGNOSTIC_ARCHIVE="STONEAGE-QUEST-QUIZ-CORRIDOR-CALLBACK-COMPLETE-DIAGNOSTIC-20261231.json"
COMPLETE_DIAGNOSTIC_BLOB="7d26cac88e3a602c45f211f0eaca0256b78fe688"


def complete_diagnostic():
    r=_load(COMPLETE_DIAGNOSTIC_ARCHIVE,COMPLETE_DIAGNOSTIC_BLOB)
    o=r["observation"]
    require(r["workflow_conclusion"]=="failure" and r["early_joint_identical"]
            and r["stats"]==dict(warp=64,returned=64,failed_condition_warp=15,
                failed_condition_debit=9,invalid=49,invalid_deleted=43,total_deleted=167,
                time_ticket_floors=[800,811,820,840,851],all_time_zero=True)
            and o["verified"] is False and len(o["observations"])==11
            and o["selector_controls"]==o["confirm_controls"]==73
            and o["cancel_controls"]==11 and o["invalid_coordinate_controls"]==43
            and o["additional_cleanup_controls"]==12
            and sum(x["verified"] for x in o["observations"])==6
            and not any(o[k] for k in ("actual_ticket_consumed","actual_transfer_executed",
                "actual_currency_debited","event_gate_executed","production_handler_enabled",
                "player_save_modified","private_text_exported")),"different complete fourth diagnostic")
    # Re-evaluate the fourth observed payload with the corrected strict
    # prefix comparator and the independently declared numeric oracle.
    third={tuple(x["key"]):x for x in diagnostic()["observations"]}
    free_receipt=issuer.accepted_free()
    specs={tuple(c["key"]):c for c in free_receipt["configurations"] if c["kind"]!="event_held"}
    selectors={tuple(x["key"]):x for x in free_receipt["observations"]}
    require(set(specs)==set(third)==set(selectors)=={tuple(x["key"]) for x in o["observations"]},
            "different archived gate identities")
    for x in o["observations"]:
        k=tuple(x["key"])
        require(extends_diagnostic(third[k],x)
                and verify_observation(specs[k],selectors[k],x),
                "different archived original observations")
    return o


def replay(raw, functions, script, config, predicate):
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE, UC_HOOK_MEM_WRITE, UC_PROT_READ, UC_PROT_EXEC, UC_PROT_WRITE
    from unicorn.x86_const import (
        UC_X86_REG_EAX, UC_X86_REG_EDX, UC_X86_REG_EDI, UC_X86_REG_EBP, UC_X86_REG_ESP, UC_X86_REG_EIP,
    )

    base, pieces = sections(raw)
    cpu = Uc(UC_ARCH_X86, UC_MODE_32)
    size = max(rva + length for _, rva, length, _, _ in pieces)
    cpu.mem_map(base, (size + 4095) & ~4095, UC_PROT_READ | UC_PROT_EXEC)
    for _, rva, length, offset, _ in pieces:
        if length:
            cpu.mem_write(base + rva, raw[offset:offset+length])
    cpu.mem_map(SCRATCH, 0x11000, UC_PROT_READ | UC_PROT_WRITE)
    context = cpu.context_save()
    names = {f["va"]: f["symbol"] for f in functions}
    predicates = {PASS, "_NPC_ActionBigSmallCheck", "_NPC_ActionFreeIfCheck",
                  "_NPC_ActionItemCheck", "_NPC_ActionLevelCheck", "_NPC_ActionBigSmallLastCheck"}
    common = {pc for fn in functions if fn["symbol"] in predicates for pc, _ in fn["instructions"]}
    allowed = common | {pc for fn in functions if fn["symbol"] == SELECT for pc, _ in fn["instructions"]}
    action = "_Action_RunDoEventAction"
    response, = (fn for fn in functions if fn["symbol"] == CALLBACK)
    dispatch, = (fn for fn in functions if fn["symbol"] == action)
    warp, = (fn for fn in functions if fn["symbol"] == "_NPC_WarpMsg")
    extra_points, = (fn for fn in functions if fn["symbol"] == "_ActionNpc_WarpPoint")
    deletion, = (fn for fn in functions if fn["symbol"] == DELETE)
    time_check, = (fn for fn in functions if fn["symbol"] == TIME_CHECK)
    require(time_check["va"]==4413776 and 1<=len(time_check["instructions"])<=300,"different original time-ticket function")
    require(_fingerprint(deletion)==PINS[DELETE] and _fingerprint(response)==PINS[CALLBACK]
            and _fingerprint(dispatch)==PINS[action],"different original callback/deletion functions")
    probe, = (fn["va"] for fn in functions if fn["symbol"] == "___chkstk")
    response_allowed = common | {pc for fn in (response, dispatch, extra_points, warp, deletion,time_check)
                                 for pc, _ in fn["instructions"]}
    for fn in functions:
        if fn["symbol"] in {"___chkstk", "probe", "last", "done"} and probe <= fn["va"] < probe+128:
            for address, op in fn["instructions"]:
                require(probe <= address < probe+128 and not op.startswith("call"), "stack helper scope")
                response_allowed.add(address)
    source_messages={v for k,values in key_fields(script).items()
                     if k in (b"freemsg",b"paymsg",b"moneymsg") for v in values}
    # Some original fields can have the same text. Count fields, not unique messages.
    require(sum(b"%4d" in v for k,values in key_fields(script).items()
                if k in (b"freemsg",b"paymsg",b"moneymsg") for v in values)==
            (3 if config["kind"]=="entrance" else 0),"different source count-message scope")
    selector_fn,=[f for f in functions if f["symbol"]==SELECT]
    require(_fingerprint(selector_fn)=="f89462dfa68559bc2c7726d7b0813a15e251a7af56276554b05483c4431e6a49",
            "different accepted selector identity")
    direct={}
    for fn in [selector_fn,response,dispatch,extra_points,warp,deletion,time_check,
               *[f for f in functions if f["symbol"] in predicates]]:
        ins=fn["instructions"]
        for i,(pc,op) in enumerate(ins[:-1]):
            hit=re.fullmatch(r"call\s+[0-9a-fA-F]+\s+<([^>]+)>",op)
            if hit:
                direct[fn["symbol"],ins[i+1][0]]=hit[1]
    require(direct.get(("_NPC_WarpMsg",TIME_RETURN))==TIME_CHECK
            and all(direct.get((DELETE,ret))=="_CHAR_getInt" for ret in LOG_READ_RETURNS)
            and direct.get((CALLBACK,BAD_POINT_ACTOR_RETURN))=="__CHAR_CHECKINDEX",
            "different observed external call anchors")
    state = {}

    def string(p):
        require(base <= p < base+size or SCRATCH <= p < FRAME, "unexpected string pointer")
        limit = (base+size if p < SCRATCH else FRAME) - p
        data = bytes(cpu.mem_read(p, min(1024, limit)))
        require(b"\0" in data, "unbounded string")
        return data.partition(b"\0")[0]

    def copy(p, value, capacity):
        require(SCRATCH <= p < FRAME and len(value) < capacity and p+len(value) < FRAME,
                "unexpected buffer")
        cpu.mem_write(p, value+b"\0")

    def word(p, value):
        cpu.mem_write(p, struct.pack("<I", value))

    def visit(uc, pc, size, user):
        if pc in (0x4a5b7c, 0x4a5cfd):
            state["minus_test"] = True
        if pc == RETURN:
            state["passed"] = uc.reg_read(UC_X86_REG_EAX)
        name = names.get(pc)
        if name:state["last"]=name if re.fullmatch(r"[A-Za-z0-9_@$?.]+",name) else "unknown"
        in_response = "response" in state
        active = response_allowed if in_response else allowed
        if in_response and state.get("measure"):
            if state["pending"] and state["pending"][-1][0] == pc:
                _, tested = state["pending"].pop()
                value=uc.reg_read(UC_X86_REG_EAX)
                state["checks"].append([tested,value])
                if tested==DELETE:state["response"]["effects"].append(["delete_return",value])
                if tested==TIME_CHECK:
                    require(value in (0,1),"unexpected original time-ticket predicate")
                    state["response"]["time_ticket_checks"].append([config["target"][0],value])
                    state["response"]["effects"].append(["time_ticket_check",value])
                    if value:
                        # A required ticket is a new dependency, not permission.
                        state["response"]["boundary"]="time_ticket_required_held"
                        uc.emu_stop()
                        return
            if name in (PASS, "_NPC_ActionItemCheck", "_NPC_ActionLevelCheck", DELETE, TIME_CHECK):
                caller, = struct.unpack("<I", uc.mem_read(uc.reg_read(UC_X86_REG_ESP), 4))
                require(caller in response_allowed, "predicate outside response")
                state["pending"].append((caller, name))
                if name==TIME_CHECK:
                    ret,floor=struct.unpack("<2I",uc.mem_read(uc.reg_read(UC_X86_REG_ESP),8))
                    require(ret==TIME_RETURN and floor==config["target"][0]
                            and state["response"]["coordinate_requests"]==[config["target"]+[True]]
                            and not state["response"]["time_ticket_checks"],
                            "unqualified original time-ticket call")
                if name==DELETE:
                    _,a,b=struct.unpack("<3I",uc.mem_read(uc.reg_read(UC_X86_REG_ESP),12))
                    require(a==PERSON and string(b)==config["delitem"].encode("ascii"),"different original delete operand")
                    state["response"]["effects"].append(["delete_enter"])
        if in_response and name == "_ActionNpc_WarpPoint":
            state["response"]["point_checks"] += 1
        if in_response and name == action:
            state["response"]["events"] += 1
        if pc in active:
            if name in predicates:
                state["visited"].append(name)
            return
        sp = uc.reg_read(UC_X86_REG_ESP)
        ret, a, b, c, d, e, f, g = struct.unpack("<8I", uc.mem_read(sp, 32))
        state["last_external"]=[name if name and re.fullmatch(r"[A-Za-z0-9_@$?.]+",name) else "unknown",pc,ret]
        require(ret in active, "unexpected original call site")
        result=None
        if in_response and name == "_getfdFromCharaIndex":
            require(a == PERSON, "fixture actor")
            result = FD
        elif in_response and name == "_NPC_Util_CharDistance":
            require({a, b} == {NPC, PERSON}, "distance pair")
            result = 1
        elif in_response and name == "_NPC_Util_GetArgStr":
            require(a == NPC, "argument owner")
            copy(b, state["script"], c)
            result = b
        elif in_response and name == "_CONNECT_getCharaindex":
            require(a == FD, "fixture actor lookup")
            result = PERSON
        elif in_response and name == "_NPC_Util_GetStrFromStrWithDelim":
            key = string(b)
            data = string(a)
            require(data == state["script"] and key.isascii(), "unexpected script input")
            value = field(data, key)
            state["keys"].append(key)
            if value is None:
                result = 0
            else:
                require(key.lower() in (b"free", b"money", b"warp", b"freemsg", b"paymsg",b"delitem"),
                        "unexpected action field")
                state["response"]["hits"].append(key.decode())
                copy(c, value, d)
                result = c
        elif in_response and name in ("__CHAR_complianceParameter", "_CHAR_send_P_StatusString"):
            # The fixture has no character backend or status client. Record both
            # requests explicitly, never run those state/UI side effects.
            require(a == PERSON,
                    f"unexpected refresh actor {a} {c}")
            state["response"]["suppressed"].append(name)
            result = 1
        elif in_response and name == "_GetRand_WarpPoint":
            # Each original script has exactly one destination. No random choice.
            point = single_point(string(a), state["destination"])
            require(len({b, c, d}) == 3 and all(SCRATCH <= p <= FRAME-4 for p in (b, c, d)),
                    "unexpected point buffers")
            for p, n in zip((b, c, d), point):
                word(p, n)
            state["response"]["literal_point"] = list(point)
            result = 1
        elif in_response and name=="_MAP_IsValidCoordinate":
            require([a,b,c]==config["target"] and not state["response"].get("coordinate_requests"),
                    "different original coordinate request")
            state["response"]["coordinate_requests"].append([a,b,c,state["valid"]])
            state["response"]["effects"].append(["coordinate",state["valid"]])
            result=int(state["valid"])
        elif in_response and name=="__CHAR_warpToSpecificPoint":
            require(c==PERSON and [d,e,f]==config["target"] and state["valid"]
                    and state["response"]["coordinate_requests"]==[[d,e,f,True]]
                    and state["response"]["time_ticket_checks"]==[[d,0]],
                    "different original warp request")
            state["response"]["requested"]=[d,e,f]
            state["response"]["effects"].append(["warp_request",d,e,f])
            state["response"]["boundary"]=name
            uc.emu_stop()
            return
        elif in_response and name=="__CHAR_CHECKINDEX":
            if ret==BAD_POINT_ACTOR_RETURN:
                require(direct.get((CALLBACK,ret))==name and not state["valid"]
                        and c==NPC
                        and state["response"]["coordinate_requests"]==[config["target"]+[False]],
                        "unqualified invalid-coordinate actor check")
            else:
                require(c==PERSON and direct.get((DELETE,ret))==name,"unexpected actor lookup")
            state["response"]["actor_checks"].append([ret,c])
            result=1
        elif in_response and name in ("__CHAR_setItemIndex","__CHAR_DelItem"):
            require(c==PERSON and 5<=d<=19 and d in state["items"]
                    and state["items"][d] in allowed_items(config)
                    and (name=="__CHAR_DelItem" or e==0xffffffff),"unexpected synthetic deletion")
            item=state["items"].pop(d)
            state["response"]["removed"].append([d,item])
            state["response"]["effects"].append(["clear_slot" if name=="__CHAR_setItemIndex" else "delete_service",d,item])
            result=1
        elif in_response and name=="__ITEM_endExistItemsOne":
            require(a-1000 in state["original_items"] and a-1000 not in state["items"]
                    and a not in state["response"]["retired"],"unexpected synthetic handle retirement")
            state["response"]["retired"].append(a)
            state["response"]["effects"].append(["retire",a])
            result=1
        elif in_response and name in ("_ITEM_getChar","__CHAR_getChar"):
            index,key=(a,b) if name=="_ITEM_getChar" else (c,d)
            require(0<=key<1024 and (index-1000 in state["original_items"] if name=="_ITEM_getChar" else index==PERSON),
                    "unexpected private log operand")
            result=SCRATCH+128
        elif in_response and name=="_sprintf":
            require(direct.get((DELETE,ret))=="_sprintf" and len(string(b))<1024,
                    "unqualified deletion log format")
            copy(a,b"isolated",1024);result=8
        elif in_response and name=="_LogItem":
            state["response"]["logs"]+=1
            require(state["response"]["logs"]<=15,"unexpected repeated item logging")
            result=0
        elif in_response and name=="_CHAR_sendItemDataOne":
            require(a==PERSON and 5<=b<=19,"unexpected isolated inventory refresh")
            state["response"]["item_notices"].append(b)
            result=0
        elif in_response and name=="_CHAR_talkToCli":
            require(a==PERSON,"unexpected dialogue actor")
            state["response"]["talks"]+=1
            require(state["response"]["talks"]<=16,"unexpected dialogue count")
            result=0
        elif in_response and name in ("___getreent","_fprintf","_fwrite"):
            # Only fixed original call sites; no diagnostic strings exported.
            result=SCRATCH+256 if name=="___getreent" else 0
        elif in_response and name=="_memset":
            require(0<=c<=32768 and SCRATCH<=a<=FRAME-c,"unexpected memset")
            uc.mem_write(a,bytes([b&255])*c);result=a
        elif in_response and name=="_strlen":
            result=len(string(a))
        elif in_response and name in ("__CHAR_DelGold","_NPC_ERR_DiSP","_lssproto_WN_send"):
            state["response"]["boundary"]=name
            uc.emu_stop()
            return
        elif name == "_NPC_Util_GetStrFromStrWithDelim":
            key = string(b).lower()
            require(a == BUF and key in (b"free", b"money", b"freemsg", b"paymsg"), "field scope")
            state["fields"].append(key.decode("ascii"))
            copy(c, state["fields_in"][key], d)
            result = c
        elif name == "_getStringFromIndexWithDelim_body":
            part = split_one(string(a), string(b), c)
            copy(d, part or b"", e)
            result = int(part is not None)
        elif name in ("_strstr", "_strchr"):
            offset = string(a).find(string(b) if name == "_strstr" else bytes([b]))
            result = 0 if offset < 0 else a + offset
        elif name == "_strcmp":
            left, right = string(a), string(b)
            result = int(left > right) - int(left < right)
        elif name == "_atoi":
            result = int(string(a))
        elif name=="_sprintf" and not in_response:
            require(config["kind"]=="entrance" and direct.get((SELECT,ret))=="_sprintf",
                    "unqualified selector count format call")
            fmt=string(b)
            formatted=format_count_message(fmt,c,source_messages)
            copy(a,formatted,1024)
            state["formats"].append(dict(direct_return=ret,value=signed32(c),
                source_sha256=sha256(fmt).hexdigest(),result_sha256=sha256(formatted).hexdigest()))
            result=len(formatted)
        elif name == "_strcpy":
            copy(a, string(b), 1024)
            result = a
        elif name == "_CHAR_getInt":
            if in_response and ret in LOG_READ_RETURNS:
                require(a==PERSON and b in (4,5,6) and direct.get((DELETE,ret))==name,
                        "unqualified original deletion actor log")
                floor,x,y=config["position"]
                result={4:floor,5:x-1,6:y}[b]
                state["response"]["log_actor_reads"].append([ret,b,result])
            else:
                require(a==PERSON and b in (4,8),"unexpected original actor field")
                state["reads"].append(b)
                result=state["level"] if b==8 else state["floor"]
        elif name == "__CHAR_getItemIndex":
            require(c == PERSON and d < 128, f"unexpected actor or slot {c} {d}")
            state["slots"].append(d)
            result = 1000+d if d in state["items"] else -1
        elif name == "__ITEM_CHECKINDEX":
            require(c == 0xffffffff or c-1000 in state.get("original_items",state["items"]), "unexpected item handle")
            result = int(c-1000 in state["items"])
        elif name == "__ITEM_getInt":
            known=state.get("original_items",state["items"])
            require(c-1000 in known and d==0,"unexpected item read")
            state["item_reads"].append(c-1000)
            result=known[c-1000]
        elif name == "__CHAR_setWorkInt":
            signed=e if e < 0x80000000 else e-0x100000000
            require(c==PERSON and (d,signed) in ((96,0),(96,1),(89,-1),(87,2),(87,-1)),
                    "unexpected material selector/response work write")
            state["work"].append([c,d,signed])
            result = 1
        elif name == "__CHAR_getWorkInt":
            if in_response:
                require(c in (NPC, PERSON), "fixture work read")
                result = next((v for who, slot, v in reversed(state["work"]) if (who, slot) == (c, d)), 0)
                state["response"]["work_reads"].append([c, d, result])
            else:
                require(c == NPC and d == 0x46, f"unexpected work read {c} {d}")
                result = 77
        elif name in ("_CONNECT_set_pass", "_CONNECT_set_first_warp"):
            require(a == FD, "fixture connection changed")
            state["flags"].append([name, b])
            result = 1
        elif name == "_lssproto_WN_send":
            require(a == FD and e == 77, f"unexpected window owner {a} {e}")
            state["window"] = [b, c, d]
            uc.emu_stop()
            return
        else:
            raise ValueError("unmeasured original callback service")
        require(type(result) is int,"unmeasured service return")
        uc.reg_write(UC_X86_REG_EAX, result & 0xffffffff)
        uc.reg_write(UC_X86_REG_ESP, sp+4)
        uc.reg_write(UC_X86_REG_EIP, ret)

    def scratch_only(uc, access, address, count, value, user):
        require(SCRATCH<=address and address+count<=SCRATCH+0x11000,
                "material callback write outside synthetic memory")
    cpu.hook_add(UC_HOOK_MEM_WRITE,scratch_only)
    cpu.hook_add(UC_HOOK_CODE, visit)

    def sample(script, level, items, override=None, *, floor=10202):
        fields = {k: values[0] for k, values in key_fields(script).items()
                  if k in (b"free", b"money", b"freemsg", b"paymsg")}
        require(fields[b"money"] == b"-1", "unexpected original MONEY")
        require(override is None, "no altered fee control in this source scope")
        cpu.context_restore(context)
        cpu.mem_write(SCRATCH, bytes(0x11000))
        word(FRAME-0x3aa4, NPC)
        word(FRAME-0x3ab0, FD)
        copy(BUF, script, 0x3000)
        for reg, value in ((UC_X86_REG_EDX, 0x400), (UC_X86_REG_EDI, PERSON),
                           (UC_X86_REG_EBP, FRAME), (UC_X86_REG_ESP, STACK)):
            cpu.reg_write(reg, value)
        state.clear()
        state.update(fields_in=fields, level=level, items=items, slots=[], item_reads=[], flags=[],
                     reads=[], work=[], fields=[], visited=[], minus_test=False,formats=[],last=SELECT)
        state["floor"]=floor
        from unicorn import UcError
        try:
            cpu.emu_start(START,0,count=60000)
            require("window" in state and state.get("passed") in (0,1),"no window request or result")
            status="window"
        except (ValueError,UnicodeError,UcError):
            status="unmeasured:"+state["last"]
        return dict(status=status,**{k:v for k,v in state.items()
                    if k not in ("fields_in","items","floor","last")})

    def respond(script, chosen, items, choice, destination, *, level=None, floor=10202, valid=True):
        require(chosen["passed"] == 1 and chosen["window"] == [0, 12, 271], "non-confirming window")
        cpu.context_restore(context)
        cpu.mem_write(SCRATCH, bytes(0x11000))
        origin = FRAME - 128
        cpu.mem_write(origin, struct.pack("<6I", 0, NPC, PERSON, chosen["window"][2], choice, FRAME-16))
        cpu.reg_write(UC_X86_REG_ESP, origin)
        state.clear()
        copy(SCRATCH+128,b"isolated",32)
        result = dict(choice=choice, suppressed=[], events=0, point_checks=0, hits=[], work_reads=[],
                      effects=[],removed=[],retired=[],logs=0,item_notices=[],talks=0,coordinate_requests=[],
                      log_actor_reads=[],actor_checks=[],time_ticket_checks=[])
        state.update(response=result, destination=destination, script=script, keys=[],
                     level=chosen["level"] if level is None else level,
                     measure=level is not None, pending=[], checks=[], floor=floor,
                     items=dict(items),original_items=dict(items),valid=valid,last=CALLBACK,
                     work=chosen["work"].copy(), reads=[], item_reads=[], slots=[], visited=[])
        from unicorn import UcError
        try:
            cpu.emu_start(response["va"], 0, count=200000)
            if "boundary" not in result:
                require(cpu.reg_read(UC_X86_REG_EIP)==0,"response not terminated")
                result["boundary"]="RETURN"
            if state["measure"]:require(not state["pending"],"predicate did not finish")
        except (ValueError,UnicodeError,UcError):
            result["boundary"]="unmeasured:"+state["last"]
        result["after"]=sorted([k,v] for k,v in state["items"].items())
        result["valid"]=valid
        if result["boundary"].startswith("unmeasured:"):
            result["last_external"]=state.get("last_external")
        result.update(field_queries=len(state["keys"]), item_reads=state["item_reads"],
                      delitem_queried=b"delitem" in [key.lower() for key in state["keys"]],
                      point_keys=[key.decode() for key in state["keys"] if key in (b"NPC_POINT", b"WARPPOINT")],
                      work_writes=state["work"][len(chosen["work"]):])
        if state["measure"]:
            result.update(checks=state["checks"], slots=state["slots"], actor_reads=state["reads"],
                          level=level, items=sorted([k, v] for k, v in items.items()))
        return result

    selectors=[];confirmations=[];invalid=[];extra=[]
    controls=free.cases(config)
    old={r["case"]:r for r in predicate["rows"]}
    good=next((label,level,bag) for label,level,bag,want in controls if want==1)
    chosen=sample(script,good[1],good[2],floor=config["position"][0])
    destination=tuple(config["target"])
    floor=config["position"][0]
    def repeated(level,bag,choice,valid=True):
        x=respond(script,chosen,bag,choice,destination,level=level,floor=floor,valid=valid)
        require(x==respond(script,chosen,bag,choice,destination,level=level,floor=floor,valid=valid),
                "nondeterministic original callback")
        return x
    for label,level,bag,want in controls:
        row=sample(script,level,bag,floor=floor)
        require(row==sample(script,level,bag,floor=floor),"nondeterministic selector")
        selectors.append(dict(case=label,**row))
        if chosen["status"]=="window" and chosen["passed"]==1 and chosen["window"]==[0,12,271]:
            confirmations.append(dict(case=label,**repeated(level,bag,4)))
            if want:invalid.append(dict(case=label,**repeated(level,bag,4,False)))
    qualified=(chosen["status"]=="window" and chosen["passed"]==1 and chosen["window"]==[0,12,271])
    if qualified and config["kind"]!="entrance":
        bag={0:2751,4:2754,5:2755,6:2756,7:2752,8:2752,12:2757,13:2754,19:2754}
        extra=[dict(case="equipped_and_external",**repeated(99,bag,4,v)) for v in (True,False)]
    cancel=repeated(good[1],good[2],8) if qualified else None
    return dict(key=config["key"],source_sha256=config["source_sha256"],
                selectors=selectors,confirmations=confirmations,invalid_coordinates=invalid,
                extra_cleanup=extra,cancel=cancel,
                callback_fingerprints={fn["symbol"]:_fingerprint(fn)
                  for fn in (response,dispatch,extra_points,warp,deletion,time_check)})

def verify_observation(c,old,observed):
    """First-run hypotheses, separately record any original discrepancy."""
    controls=free.cases(c)
    if observed["key"]!=c["key"] or observed["source_sha256"]!=c["source_sha256"]:return False
    if len(observed["selectors"])!=len(controls) or len(observed["confirmations"])!=len(controls):return False
    for a,b,(label,level,bag,want) in zip(observed["selectors"],old["rows"],controls,strict=True):
        if not (a["status"]=="window" and a["case"]==b["case"]==label and a["passed"]==want
                and a["slots"]==b["slots"] and a["item_reads"]==b["item_reads"]
                and a["reads"]==b["actor_reads"] and a["window"]==[0,12 if want else 1,271]
                and len(a["formats"])==(1 if c["kind"]=="entrance" else 0)
                and a["fields"]==(["free","freemsg"] if want else ["free","paymsg","money"])
                and a["work"]==([[PERSON,96,1],[PERSON,89,-1],[PERSON,87,2]] if want else [[PERSON,96,0]])):
            return False
    cancel=observed["cancel"]
    if not (cancel is not None and cancel["choice"]==8 and cancel["boundary"]=="RETURN"
            and cancel["events"]==cancel["point_checks"]==cancel["field_queries"]==0
            and cancel["work_writes"]==[[PERSON,87,-1]]
            and cancel["after"]==cancel["items"] and not cancel["effects"] and not cancel["checks"]):
        return False
    def matches(row,bag,level,want,valid):
        slots=expected_deletion(c,bag)
        # Task17's exact original callback previously reached coordinate
        # validation even after a failed FREE recheck. The deletion helper
        # may itself stop a missing counted item. This hypothesis is tested,
        # not an assertion that bypass should be reproduced in the game.
        rc=int(bool(slots) or c["kind"]!="entrance")
        removed=[[i,bag[i]] for i in slots]
        if not (row["choice"]==4 and row["level"]==level and row["valid"] is valid
                and row["items"]==sorted([i,v] for i,v in bag.items())
                and row["checks"]==([[PASS,want],[DELETE,rc]]+([[TIME_CHECK,0]] if rc and valid else []))
                and row["removed"]==removed
                and row["after"]==sorted([i,v] for i,v in bag.items() if i not in slots)
                and row["retired"]==([1000+i for i in slots] if c["kind"]=="entrance" else [])
                and row["logs"]==len(slots) and row["events"]==1
                and row["boundary"]==("__CHAR_warpToSpecificPoint" if rc and valid else "RETURN")
                and row["time_ticket_checks"]==([[c["target"][0],0]] if rc and valid else [])
                and len(row["log_actor_reads"])==3*len(slots)
                and row["actor_checks"]==[[5144275,PERSON]]+([[BAD_POINT_ACTOR_RETURN,NPC]] if rc and not valid else [])):
            return False
        e=[["delete_enter"]]
        for i in slots:
            e.append(["clear_slot" if c["kind"]=="entrance" else "delete_service",i,bag[i]])
            if c["kind"]=="entrance":e.append(["retire",1000+i])
        e.append(["delete_return",rc])
        if rc:e.append(["coordinate",valid])
        if rc and valid:e.extend([["time_ticket_check",0],["warp_request",*c["target"]]])
        return (row["effects"]==e and row["coordinate_requests"]==([c["target"]+[valid]] if rc else [])
                and row.get("requested")== (c["target"] if rc and valid else None))
    for row,(label,lv,bag,want) in zip(observed["confirmations"],controls,strict=True):
        if row["case"]!=label or not matches(row,bag,lv,want,True):return False
    accepted=[r for r in controls if r[3]]
    if len(observed["invalid_coordinates"])!=len(accepted):return False
    for row,(label,lv,bag,want) in zip(observed["invalid_coordinates"],accepted,strict=True):
        if row["case"]!=label or not matches(row,bag,lv,want,False):return False
    extras=observed["extra_cleanup"]
    if c["kind"]=="entrance":return extras==[]
    bag={0:2751,4:2754,5:2755,6:2756,7:2752,8:2752,12:2757,13:2754,19:2754}
    return len(extras)==2 and all(r["case"]=="equipped_and_external" and matches(r,bag,99,1,v)
                                 for r,v in zip(extras,(True,False),strict=True))


def private_check(root,free_receipt,issuer_world):
    old=issuer.accepted_free()
    require(free_receipt==old and issuer_world==accepted_issuer_world(),
            "different accepted predecessors")
    root=Path(root).resolve()
    specs=free.sources(root)
    require([c for c,_ in specs]==old["configurations"],"different gate sources")
    raw=checked(root,"gmsv.exe",(free.EXE_BYTES,free.EXE_EXPECTED_SHA));functions=symbols(raw)
    old_by={tuple(x["key"]):x for x in old["observations"]}
    prior={tuple(x["key"]):x for x in diagnostic()["observations"]}
    rows=[]
    for c,script in specs:
        if c["kind"]=="event_held":continue
        p=old_by[tuple(c["key"])]
        r=replay(raw,functions,script,c,p)
        prefix=extends_diagnostic(prior[tuple(c["key"])],r)
        rows.append(dict(verified=prefix and verify_observation(c,p,r),prior_prefix_verified=prefix,**r))
    count=lambda k:sum(len(x[k]) for x in rows)
    verified=(len(rows)==11 and count("selectors")==count("confirmations")==73
              and count("invalid_coordinates")==43 and count("extra_cleanup")==12
              and all(x["verified"] for x in rows))
    result=dict(verified=verified,observations=rows,selector_controls=count("selectors"),
                confirm_controls=count("confirmations"),cancel_controls=sum(x["cancel"] is not None for x in rows),
                invalid_coordinate_controls=count("invalid_coordinates"),
                additional_cleanup_controls=count("extra_cleanup"),
                original_public_callback_executed=bool(count("confirmations")),synthetic_inventory=True,
                synthetic_coordinate_service=True,actual_ticket_consumed=False,
                actual_transfer_executed=False,actual_currency_debited=False,
                event_gate_executed=False,production_handler_enabled=False,
                player_save_modified=False,private_text_exported=False)
    previous=complete_diagnostic()
    expected=dict(previous,verified=True,observations=[dict(x,verified=True,prior_prefix_verified=True)
                                                      for x in previous["observations"]])
    # No changes to execution or outcomes are accepted under the corrected
    # comparison. Only the prior-prefix and aggregate verdict can change.
    result["verified"]=verified and result==expected
    return result


if __name__=="__main__":
    # Early diagnostics use already accepted predecessors. The full joint
    # run remains mandatory, including fresh predecessor replays.
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    args=parser.parse_args()
    result=private_check(args.root,issuer.accepted_free(),accepted_issuer_world())
    print(json.dumps({"quiz_corridor_callbacks_early":result},sort_keys=True),flush=True)
