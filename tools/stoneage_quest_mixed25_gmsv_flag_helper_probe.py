from __future__ import annotations
import argparse, json, struct, hashlib, zlib
from pathlib import Path
import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_ESP, UC_X86_REG_EIP

EXE = Path('gmsv.exe')
ACTOR = 42
STOP = 0x60000000
STACK_BASE = 0x70000000
STACK_SIZE = 0x20000
CHAR_GET = 0x42DB90
CHAR_SET = 0x42DCF0
ADD_FM_ADV = 0x48FF50
UTIL_GET_STR = 0x48F3C0
ATOI = 0x55AFE0
NPC_MSG_DISP = 0x4AE190
FUNCS = {
    'now_set': 0x48FCC0,
    'now_toggle': 0x48FD40,
    'now_check': 0x48FDC0,
    'clean_both': 0x48FE20,
    'end_set': 0x4900D0,
    'end_check': 0x48FC60,
}


def run(name, args, initial):
    pe = pefile.PE(str(EXE), fast_load=True)
    uc = Uc(UC_ARCH_X86, UC_MODE_32)
    image_base = pe.OPTIONAL_HEADER.ImageBase
    image_size = (pe.OPTIONAL_HEADER.SizeOfImage + 0xFFF) & ~0xFFF
    uc.mem_map(image_base, image_size)
    for sec in pe.sections:
        data = sec.get_data()
        if data:
            uc.mem_write(image_base + sec.VirtualAddress, data)
    uc.mem_map(STACK_BASE, STACK_SIZE)
    uc.mem_map(STOP, 0x1000)
    state = dict(initial)
    calls = []
    ret_stack = STACK_BASE + STACK_SIZE - 0x100
    words = [STOP, *(int(x) & 0xffffffff for x in args)]
    uc.mem_write(ret_stack, struct.pack('<' + 'I'*len(words), *words))
    uc.reg_write(UC_X86_REG_ESP, ret_stack)
    uc.reg_write(UC_X86_REG_EIP, FUNCS[name])

    def hook(emu, address, size, user):
        if address == STOP:
            emu.emu_stop(); return
        sp = emu.reg_read(UC_X86_REG_ESP)
        if address == CHAR_GET:
            ret, actor, field = struct.unpack('<3I', emu.mem_read(sp, 12))
            if actor != ACTOR: raise AssertionError(('CHAR_get actor', actor))
            value = state.get(field, 0)
            calls.append(['get', field, value])
            emu.reg_write(UC_X86_REG_EAX, value)
            emu.reg_write(UC_X86_REG_ESP, sp + 4)
            emu.reg_write(UC_X86_REG_EIP, ret)
            return
        if address == CHAR_SET:
            ret, fileptr, line, actor, field, value = struct.unpack('<6I', emu.mem_read(sp, 24))
            if actor != ACTOR: raise AssertionError(('CHAR_set actor', actor))
            calls.append(['set', field, value, line])
            state[field] = value
            emu.reg_write(UC_X86_REG_EAX, 1)
            emu.reg_write(UC_X86_REG_ESP, sp + 4)
            emu.reg_write(UC_X86_REG_EIP, ret)
            return
        if address == ADD_FM_ADV:
            ret, actor, flag = struct.unpack('<3I', emu.mem_read(sp, 12))
            if actor != ACTOR: raise AssertionError(('AddFMAdv actor', actor))
            calls.append(['add_fm_adv', flag])
            emu.reg_write(UC_X86_REG_EAX, 1)
            emu.reg_write(UC_X86_REG_ESP, sp + 4)
            emu.reg_write(UC_X86_REG_EIP, ret)
            return
        # Internal instructions are allowed; every dependency entry point used by
        # these isolated helpers is explicitly hooked above. Any out-of-image call fails.
        if not (image_base <= address < image_base + image_size):
            raise AssertionError(('unmodelled external call', hex(address)))

    uc.hook_add(UC_HOOK_CODE, hook)
    uc.emu_start(FUNCS[name], STOP + 1, count=20000)
    return {'state': state, 'calls': calls, 'eax': uc.reg_read(UC_X86_REG_EAX)}



def run_request_gate(now_word):
    pe = pefile.PE(str(EXE), fast_load=True)
    uc = Uc(UC_ARCH_X86, UC_MODE_32)
    image_base = pe.OPTIONAL_HEADER.ImageBase
    image_size = (pe.OPTIONAL_HEADER.SizeOfImage + 0xFFF) & ~0xFFF
    uc.mem_map(image_base, image_size)
    for sec in pe.sections:
        data = sec.get_data()
        if data:
            uc.mem_write(image_base + sec.VirtualAddress, data)
    uc.mem_map(STACK_BASE, STACK_SIZE)
    uc.mem_map(STOP, 0x1000)
    state = {73: now_word}
    calls = []
    ret_stack = STACK_BASE + STACK_SIZE - 0x100
    args = [STOP, 100, ACTOR, 0x500000]
    uc.mem_write(ret_stack, struct.pack('<4I', *args))
    uc.reg_write(UC_X86_REG_ESP, ret_stack)
    uc.reg_write(UC_X86_REG_EIP, 0x4B1910)

    def hook(emu, address, size, user):
        if address == STOP:
            emu.emu_stop(); return
        sp = emu.reg_read(UC_X86_REG_ESP)
        if address == UTIL_GET_STR:
            ret, event_file, key_ptr, dest, limit = struct.unpack('<5I', emu.mem_read(sp, 20))
            emu.mem_write(dest, b'2\0')
            calls.append(['get_script_field', 'EventNo', 2])
            emu.reg_write(UC_X86_REG_EAX, 1)
            emu.reg_write(UC_X86_REG_ESP, sp + 4)
            emu.reg_write(UC_X86_REG_EIP, ret)
            return
        if address == ATOI:
            ret, ptr = struct.unpack('<2I', emu.mem_read(sp, 8))
            raw = bytes(emu.mem_read(ptr, 16)).split(b'\0', 1)[0]
            value = int(raw.decode('ascii'))
            calls.append(['atoi', value])
            emu.reg_write(UC_X86_REG_EAX, value)
            emu.reg_write(UC_X86_REG_ESP, sp + 4)
            emu.reg_write(UC_X86_REG_EIP, ret)
            return
        if address == CHAR_GET:
            ret, actor, field = struct.unpack('<3I', emu.mem_read(sp, 12))
            if actor != ACTOR: raise AssertionError(('CHAR_get actor', actor))
            value = state.get(field, 0)
            calls.append(['get_flag_word', field, value])
            emu.reg_write(UC_X86_REG_EAX, value)
            emu.reg_write(UC_X86_REG_ESP, sp + 4)
            emu.reg_write(UC_X86_REG_EIP, ret)
            return
        if address == NPC_MSG_DISP:
            ret, npc, actor, mode = struct.unpack('<4I', emu.mem_read(sp, 16))
            calls.append(['NPC_MsgDisp', mode])
            emu.emu_stop()
            return
        if address == CHAR_SET or address == ADD_FM_ADV:
            raise AssertionError('RequestMain unexpectedly attempted a flag write')
        if not (image_base <= address < image_base + image_size):
            raise AssertionError(('unmodelled external call', hex(address)))

    uc.hook_add(UC_HOOK_CODE, hook)
    uc.emu_start(0x4B1910, STOP + 1, count=20000)
    return calls

def word_field(kind, flag):
    return (73 if kind == 'now' else 67) + flag // 32


def bit(flag): return 1 << (flag % 32)


def main():
    # Basic read/write checks at word boundaries and across words.
    flags = [0, 2, 13, 18, 19, 31, 32, 34, 63]
    rows = []
    for flag in flags:
        nf, ef = word_field('now', flag), word_field('end', flag)
        mask = bit(flag)
        # NOW set is idempotent OR.
        a = run('now_set', [ACTOR, flag], {nf: 0})
        assert a['state'][nf] == mask
        b = run('now_set', [ACTOR, flag], {nf: mask})
        assert b['state'][nf] == mask
        c = run('now_toggle', [ACTOR, flag], {nf: 0})
        assert c['state'][nf] == mask
        d = run('now_toggle', [ACTOR, flag], {nf: mask})
        assert d['state'][nf] == 0
        # ENDEVENT set is idempotent OR; AddFMAdv occurs only when bit was absent.
        e = run('end_set', [ACTOR, flag], {ef: 0})
        assert e['state'][ef] == mask and any(x[0] == 'add_fm_adv' for x in e['calls'])
        g = run('end_set', [ACTOR, flag], {ef: mask})
        assert g['state'][ef] == mask and not any(x[0] == 'add_fm_adv' for x in g['calls'])
        # CLEAN clears both bitsets if present, preserves unrelated sentinel bits.
        sent = bit(6) | bit(17)
        h = run('clean_both', [ACTOR, flag], {nf: sent | mask, ef: sent | mask})
        assert h['state'][nf] == sent and h['state'][ef] == sent
        i = run('clean_both', [ACTOR, flag], {nf: sent, ef: sent})
        assert i['state'][nf] == sent and i['state'][ef] == sent
        i_now_only = run('clean_both', [ACTOR, flag], {nf: sent | mask, ef: sent})
        assert i_now_only['state'][nf] == sent and i_now_only['state'][ef] == sent
        i_end_only = run('clean_both', [ACTOR, flag], {nf: sent, ef: sent | mask})
        assert i_end_only['state'][nf] == sent and i_end_only['state'][ef] == sent
        j = run('now_check', [ACTOR, flag], {nf: mask})
        k = run('end_check', [ACTOR, flag], {ef: mask})
        assert j['eax'] == 1 and k['eax'] == 1
        rows.append({'flag':flag,'now_set':'OR/idempotent','now_toggle':'XOR/toggle','end_set':'OR/idempotent','clean':'conditional clear of both bitsets','readers':'1 when present'})
    # REQUEST main is a gate/display helper only: absent NOWEVENT -> mode 5; present -> mode 0.
    absent = run_request_gate(0)
    present = run_request_gate(bit(2))
    assert absent[-1] == ['NPC_MsgDisp', 5], absent
    assert present[-1] == ['NPC_MsgDisp', 0], present
    # -1 is a no-op sentinel for both setters/clearers.
    for name in ('now_set','now_toggle','clean_both','end_set'):
        args = [ACTOR, -1]
        before = {73:0x1234, 67:0x5678}
        after = run(name,args,before)
        assert after['state'] == before, (name,after)
    data = EXE.read_bytes()
    report = {
      'schema':'stoneage.quest.mixed25_gmsv_flag_helpers_unicorn_probe.r1',
      'carrier':{'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'crc32':f'{zlib.crc32(data)&0xffffffff:08x}'},
      'execution':{'engine':'Unicorn 2.1.4','architecture':'x86 32-bit','whole_server_started':False,'original_client_started':False,'real_player_save_loaded':False,'actor':ACTOR,'controlled_fields_only':True,'native_functions_executed':list(FUNCS.values())+[0x4B1910],'native_dependencies_hooked':['CHAR_getInt','CHAR_setInt','AddFMAdv','NPC_Util_GetStrFromStrWithDelim','atoi','NPC_MsgDisp'],'unmodelled_calls_allowed':False,'request_main_gate':{'NOWEVENT_absent_message_mode':absent[-1][1],'NOWEVENT_present_message_mode':present[-1][1],'flag_mutations':False}},
      'results':rows,
      'semantics':{'NOWEVENT_set':'idempotent OR','NOWEVENT_setflgcls':'unconditional XOR toggle','ENDEVENT_set':'idempotent OR; calls AddFMAdv only when bit was previously absent','CleanFlg':'conditionally clears the selected bit from both NOWEVENT and ENDEVENT','minus_one':'no-op sentinel','NPC_RequestMain':'reads EventNo and NOWEVENT; dispatches MsgDisp mode 5 when absent and mode 0 when present; does not mutate flags'},
      'limits':{'REQUEST_script_execution_flow_executed':False,'ACCEPT_script_execution_flow_executed':False,'NPC_EventAdd_executed':False,'NPC_AcceptDel_executed':False,'GetItem_failure_branch_executed':False,'item_transactions_executed':False,'persistence_verified':False,'official_deployment_authenticated':False,'gameplay_verified':False}
    }
    print(json.dumps(report,ensure_ascii=False,indent=2,sort_keys=True))

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--gmsv', type=Path, default=EXE)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    EXE = args.gmsv
    if args.output:
        import contextlib
        with args.output.open('w', encoding='utf-8') as fh, contextlib.redirect_stdout(fh):
            main()
    else:
        main()
