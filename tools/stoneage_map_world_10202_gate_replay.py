"""Bounded, in-memory PC checks for 10202. No live character, server or network.

Run the original predicate and the caller's response branch. Supply synthetic
actor fields, string primitives and a recording work-state interface. Stop before
the first window request. In separate fixtures, use the captured parameters
to check the response handler up to the first effect boundary.
"""
import struct
from hashlib import sha256
import json

from tools.stoneage_recovered25_enemy_exp_binary_preflight import sections
from tools.stoneage_map_world_10202_predicate import PASS, SELECT, CALLBACK, require
from tools.stoneage_transport_usage_probe import field
from tools.stoneage_map_world_10202_access import GATES
from tools.stoneage_map_world_priority_warpman import key_fields

NPC, PERSON, FD = 17, 29, 31
START, RETURN = 0x4a5576, 0x4a55b7
# All non-code buffers are copied to a new synthetic frame before each case.
SCRATCH = 0x20000000
FRAME = SCRATCH + 65536
STACK = FRAME - 0x5000
BUF = FRAME - 0x3018


def split_one(value, delimiter, index):
    require(delimiter in (b",", b"&", b"=", b">") and 1 <= index <= 3, "unexpected token")
    parts = value.split(delimiter)
    return parts[index-1] if index <= len(parts) else None


def single_point(value, expected):
    """Decode one literal from the caller. Never choose among multiple destinations."""
    parts = value.split(b",")
    require(len(parts) == 3 and all(p.isdigit() for p in parts), "non-single warp")
    result = tuple(map(int, parts))
    require(result == expected and value == b",".join(str(n).encode() for n in result),
            "unverified warp coordinates")
    return result


def replay(raw, functions, scripts, *, negative_level_cases=None):
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE, UC_PROT_READ, UC_PROT_EXEC, UC_PROT_WRITE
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
    probe, = (fn["va"] for fn in functions if fn["symbol"] == "___chkstk")
    response_allowed = common | {pc for fn in (response, dispatch, extra_points, warp)
                                 for pc, _ in fn["instructions"]}
    for fn in functions:
        if fn["symbol"] in {"___chkstk", "probe", "last", "done"} and probe <= fn["va"] < probe+128:
            for address, op in fn["instructions"]:
                require(probe <= address < probe+128 and not op.startswith("call"), "stack helper scope")
                response_allowed.add(address)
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
        in_response = "response" in state
        active = response_allowed if in_response else allowed
        if in_response and state.get("measure"):
            if state["pending"] and state["pending"][-1][0] == pc:
                _, tested = state["pending"].pop()
                state["checks"].append([tested, uc.reg_read(UC_X86_REG_EAX)])
            if name in (PASS, "_NPC_ActionItemCheck", "_NPC_ActionLevelCheck"):
                caller, = struct.unpack("<I", uc.mem_read(uc.reg_read(UC_X86_REG_ESP), 4))
                require(caller in response_allowed, "predicate outside response")
                state["pending"].append((caller, name))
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
        require(ret in active, f"unexpected call {name} at {ret:x}")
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
                require(key.lower() in (b"free", b"money", b"warp", b"freemsg", b"paymsg"),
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
        elif in_response and name in ("_MAP_IsValidCoordinate", "__CHAR_DelGold", "_NPC_ERR_DiSP",
                                     "__CHAR_warpToSpecificPoint", "_NPC_ActionDelItem",
                                     "_CHAR_talkToCli", "_lssproto_WN_send"):
            if name == "_MAP_IsValidCoordinate":
                state["response"]["requested"] = [a, b, c]
            if name == "__CHAR_warpToSpecificPoint":
                require(c == PERSON, "unexpected warp actor")
                state["response"]["requested"] = [d, e, f]
            state["response"]["boundary"] = name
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
        elif name == "_strcpy":
            copy(a, string(b), 1024)
            result = a
        elif name == "_CHAR_getInt":
            require(a == PERSON and b in (4, 8), f"actor field {a} {b}")
            state["reads"].append(b)
            result = state["level"] if b == 8 else state["floor"]
        elif name == "__CHAR_getItemIndex":
            require(c == PERSON and d < 128, f"unexpected actor or slot {c} {d}")
            state["slots"].append(d)
            result = 1000+d if d in state["items"] else -1
        elif name == "__ITEM_CHECKINDEX":
            require(c == 0xffffffff or c-1000 in state["items"], "unexpected item handle")
            result = int(c != 0xffffffff)
        elif name == "__ITEM_getInt":
            require(c-1000 in state["items"] and d == 0, f"unexpected item read {c} {d}")
            state["item_reads"].append(c-1000)
            result = state["items"][c-1000]
        elif name == "__CHAR_setWorkInt":
            require(c in (PERSON, NPC), "unexpected work write")
            state["work"].append([c, d, e if e < 0x80000000 else e-0x100000000])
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
            raise ValueError(f"outside condition scope: {name or hex(pc)} at {ret:x}")
        uc.reg_write(UC_X86_REG_EAX, result & 0xffffffff)
        uc.reg_write(UC_X86_REG_ESP, sp+4)
        uc.reg_write(UC_X86_REG_EIP, ret)

    cpu.hook_add(UC_HOOK_CODE, visit)

    def sample(script, level, items, override=None, *, floor=10202):
        fields = {k: values[0] for k, values in key_fields(script).items()
                  if k in (b"free", b"money", b"freemsg", b"paymsg")}
        require(fields[b"money"] == b"-1", "unexpected original MONEY")
        if override is not None:
            require(override == 1, "only the positive fee control")
            fields[b"money"] = b"1"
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
                     reads=[], work=[], fields=[], visited=[], minus_test=False)
        state["floor"]=floor
        cpu.emu_start(START, 0, count=30000)
        require("window" in state and state.get("passed") in (0, 1), "no window request or result")
        return {k: v for k, v in state.items() if k not in ("fields_in", "items", "floor")}

    def respond(script, chosen, items, choice, destination, *, level=None, floor=10202):
        require(chosen["passed"] == 1 and chosen["window"] == [0, 12, 271], "non-confirming window")
        cpu.context_restore(context)
        cpu.mem_write(SCRATCH, bytes(0x11000))
        origin = FRAME - 128
        cpu.mem_write(origin, struct.pack("<6I", 0, NPC, PERSON, chosen["window"][2], choice, FRAME-16))
        cpu.reg_write(UC_X86_REG_ESP, origin)
        state.clear()
        result = dict(choice=choice, suppressed=[], events=0, point_checks=0, hits=[], work_reads=[])
        state.update(response=result, destination=destination, script=script, keys=[],
                     level=chosen["level"] if level is None else level,
                     measure=level is not None, pending=[], checks=[], floor=floor,
                     items=items, work=chosen["work"].copy(), reads=[], item_reads=[], slots=[], visited=[])
        cpu.emu_start(response["va"], 0, count=50000)
        if "boundary" not in result:
            require(cpu.reg_read(UC_X86_REG_EIP) == 0, "response not terminated")
            result["boundary"] = "RETURN"
        result.update(field_queries=len(state["keys"]), item_reads=state["item_reads"],
                      delitem_queried=b"delitem" in [key.lower() for key in state["keys"]],
                      point_keys=[key.decode() for key in state["keys"] if key in (b"NPC_POINT", b"WARPPOINT")],
                      work_writes=state["work"][len(chosen["work"]):])
        if state["measure"]:
            require(not state["pending"], "predicate did not finish")
            result.update(checks=state["checks"], slots=state["slots"], actor_reads=state["reads"],
                          level=level, items=sorted([k, v] for k, v in items.items()))
        return result

    if negative_level_cases is not None:
        require(not scripts, "do not mix the original 10202 receipt replay with the new scope")
        results=[]
        for key, site, script, destination, threshold in negative_level_cases:
            # Test only the original legal level domain. LV>0 has no legal
            # negative witness; do not invent a rejection on that domain.
            require(threshold in (0,4,49), "unexpected pending level literal")
            levels=sorted({1,160,threshold+1}|({threshold} if threshold else set()))
            observed={}
            for level in levels:
                outcome=sample(script,level,{},floor=site[0])
                passed=int(level>threshold)
                require(outcome["passed"]==passed and outcome["minus_test"]==(not passed)
                        and outcome["window"]==[0,12 if passed else 1,271]
                        and [w for w in outcome["work"] if w[1]==89]==([[29,89,-1]] if passed else [])
                        and outcome["fields"]==(["free","freemsg"] if passed else ["free","paymsg","money"]),
                        "pending original selector boundary: "+str(key))
                observed[str(level)]=outcome
            chosen=observed[str(threshold+1)]
            cancel=respond(script,chosen,{},8,destination,floor=site[0])
            confirm=respond(script,chosen,{},4,destination,floor=site[0])
            require(cancel["boundary"]=="RETURN" and cancel["events"]==0
                    and cancel["point_checks"]==0 and "requested" not in cancel,
                    "pending cancel boundary: "+str(key))
            require(confirm["boundary"]=="_MAP_IsValidCoordinate"
                    and confirm["requested"]==list(destination) and confirm["literal_point"]==list(destination)
                    and confirm["work_reads"][-1:]==[[29,89,-1]]
                    and confirm["hits"]==["FREE","WARP"] and confirm["delitem_queried"],
                    "pending confirm boundary: "+str(key))
            results.append(dict(key=list(key),site=site,target=list(destination),threshold=threshold,
                                selector=observed,cancel=cancel,confirm=confirm))
        require(len(results)==19, "pending level scope")
        return results

    rows, replies, changes = [], [], []
    for site, script in scripts:
        if site[1] == 22:
            empty = sample(script, 1, {})
            slots = empty["slots"]
            require(slots and slots == list(range(slots[0], slots[-1]+1)), "unexpected slot walk")
            first, last = slots[0], slots[-1]
            cases = [("empty", empty), ("other", sample(script, 1, {first: 2421})),
                     ("first", sample(script, 1, {first: 2422})),
                     ("last", sample(script, 1, {first: 2423, last: 2422})),
                     ("outside", sample(script, 1, {first-1: 2422, last+1: 2422}))]
        else:
            cases = [(str(level), sample(script, level, {})) for level in (1, 28, 29, 30, 31, 160)]
        cases.append(("positive_fee_control", sample(script, 1, {}, 1)))
        rows.append(dict(site=site, cases=dict(cases)))
        chosen = dict(cases)["first" if site[1] == 22 else "30"]
        items = {first: 2422} if site[1] == 22 else {}
        destination, = (target for _, pt, target, _ in GATES if list(pt) == site[1:])
        replies.append([respond(script, chosen, items, n, destination) for n in (8, 4)])

        # Keep the window and its saved work values fixed. Only the fixture's
        # condition inputs differ when the confirm callback is entered.
        variants = (("empty", 1, {}), ("moved", 1, {last: 2422})) if site[1] == 22 else (
            ("29", 29, {}), ("31", 31, {}))
        changes.append(dict(site=site, cases={
            label: respond(script, chosen, bag, 4, destination, level=lv)
            for label, lv, bag in variants
        }))

    def fingerprint(fn):
        return sha256(json.dumps(fn["instructions"], separators=(",", ":")).encode()).hexdigest()

    return rows, dict(warp_sha256=fingerprint(warp), extra_points_sha256=fingerprint(extra_points),
                      dispatch_sha256=fingerprint(dispatch), responses=replies), changes
