import argparse, hashlib, json, struct, zlib
from pathlib import Path
import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_EBP, UC_X86_REG_EDI, UC_X86_REG_EIP, UC_X86_REG_ESP

SHA='d5b08dbcbf9e8736ba8598e38e5901f123d2bff544a9cae53a9ff88ce1971e00'
CASES={
 'thanksmsg_request_eventadd_failure':(0x4aea04,0x4ad1d0,0x4ae701,False,[0x48fcc0,0x48fd40,0x4900d0]),
 'thanksmsg_accept_acceptdel_failure':(0x4ae4b1,0x4b0960,0x4ae701,False,[0x48fcc0,0x48fd40,0x4900d0]),
 'acceptmsg_eventadd_zero_return_unchecked':(0x4af0e1,0x4ad1d0,0x4af0e6,True,[]),
 'acceptdel_getitem_zero_return_unchecked':(0x4b187a,0x4aa820,0x4b1132,False,[]),
 'acceptdel_delitem_zero_return_unchecked':(0x4b18be,0x4acb10,0x4b0f82,False,[]),
}
def sha(b): return hashlib.sha256(b).hexdigest()
def run(pe, raw, case):
 start,callee,target,stop_after,forbidden=case; base=pe.OPTIONAL_HEADER.ImageBase
 off=pe.get_offset_from_rva(start-base); window=raw[off:off+16]
 uc=Uc(UC_ARCH_X86,UC_MODE_32); size=(pe.OPTIONAL_HEADER.SizeOfImage+0xfff)&~0xfff
 uc.mem_map(base,size)
 for sec in pe.sections:
  data=sec.get_data()
  if data: uc.mem_write(base+sec.VirtualAddress,data)
 stack=0x70000000; uc.mem_map(stack,0x20000); uc.mem_map(0x71000000,0x1000)
 esp=stack+0x1f000; uc.mem_write(esp,struct.pack('<16I',*([0x500000]*16)))
 uc.reg_write(UC_X86_REG_ESP,esp); uc.reg_write(UC_X86_REG_EBP,esp+0x4000); uc.reg_write(UC_X86_REG_EDI,5); uc.reg_write(UC_X86_REG_EIP,start)
 events=[]; stopped=[]
 def hook(e,a,n,u):
  if a==callee:
   sp=e.reg_read(UC_X86_REG_ESP); ret=struct.unpack('<I',e.mem_read(sp,4))[0]
   events.append({'event':'callee_return_injected','callee':hex(a),'eax':0,'return_to':hex(ret)})
   e.reg_write(UC_X86_REG_EAX,0); e.reg_write(UC_X86_REG_ESP,sp+4); e.reg_write(UC_X86_REG_EIP,ret)
   if stop_after:
    events.append({'event':'immediate_post_call_continuation','address':hex(ret),'eax_after_return':0}); stopped.append(ret); e.emu_stop()
  elif a in forbidden:
   events.append({'event':'unexpected_flag_helper','address':hex(a)}); stopped.append(a); e.emu_stop()
  elif a==target:
   events.append({'event':'expected_continuation','address':hex(a)}); stopped.append(a); e.emu_stop()
  elif not base<=a<base+size: raise AssertionError(('outside-image',hex(a)))
 uc.hook_add(UC_HOOK_CODE,hook); uc.emu_start(start,0x71000001,count=1000)
 assert stopped and stopped[-1]==target,(hex(start),stopped,events)
 assert not any(x['event']=='unexpected_flag_helper' for x in events)
 return {'start':hex(start),'callee':hex(callee),'caller_window':{'raw_offset':hex(off),'bytes_hex':window.hex(),'sha256':sha(window)},'injected_callee_return':0,'observed_target':hex(stopped[-1]),'events':events,'result':'pass'}
def main():
 p=argparse.ArgumentParser(); p.add_argument('--gmsv',type=Path,required=True); p.add_argument('--output',type=Path,required=True); a=p.parse_args()
 raw=a.gmsv.read_bytes(); assert len(raw)==1897867 and sha(raw)==SHA
 crc=f'{zlib.crc32(raw)&0xffffffff:08x}'; assert crc=='6e31b63a'
 pe=pefile.PE(data=raw,fast_load=True); results={k:run(pe,raw,v) for k,v in CASES.items()}
 report={'schema':'stoneage.quest.mixed25_gmsv_delivery_return_edge_probe.r1','carrier':{'bytes':len(raw),'sha256':sha(raw),'crc32':crc,'complete_member_verified':True},'engine':{'name':'Unicorn','version':'2.1.4','architecture':'x86-32','controlled_callsite_windows_only':True},'results':results,'summary':{'cases':5,'passed':5,'thanksmsg_eventadd_zero_blocks_flags':results['thanksmsg_request_eventadd_failure']['observed_target']=='0x4ae701','thanksmsg_acceptdel_zero_blocks_flags':results['thanksmsg_accept_acceptdel_failure']['observed_target']=='0x4ae701','acceptmsg_eventadd_zero_returns_to_unchecked_continuation':results['acceptmsg_eventadd_zero_return_unchecked']['observed_target']=='0x4af0e6','acceptdel_getitem_zero_continues':results['acceptdel_getitem_zero_return_unchecked']['observed_target']=='0x4b1132','acceptdel_delitem_zero_continues':results['acceptdel_delitem_zero_return_unchecked']['observed_target']=='0x4b0f82'},'limits':{'full_NPC_MsgDisp_executed':False,'full_NPC_EventAdd_executed':False,'full_NPC_AcceptDel_executed':False,'full_NPC_EventAddItem_executed':False,'full_NPC_EventDelItem_executed':False,'inventory_mutated':False,'player_save_loaded':False,'whole_server_started':False,'original_client_started':False,'GetItem_or_DelItem_failure_dynamically_triggered':False,'gameplay_verified':False,'official_1_82_deployment_authenticated':False},'method_boundary':'Real caller instructions from the exact GMSV callsites are executed. Only the callee return is injected as zero; the full callee, inventory transaction, and task script are not executed. This tests return propagation, not a real gameplay failure.','tool_sha256':sha(Path(__file__).read_bytes())}
 a.output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8'); print(json.dumps(report['summary'],sort_keys=True))
if __name__=='__main__': main()
