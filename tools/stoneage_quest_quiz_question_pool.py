"""Original quiz table loader and question-pool filter, isolated from gameplay.

The exact configured private question file is supplied via a bounded memory
stream. No host file service runs in the emulated program. Only the two
authenticated loader data words and synthetic scratch may change. Retain
numeric aggregate counts and hashes, never the question or answer text.
"""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re
import struct

from tools import stoneage_quest_quiz_entry_prerequisite as prerequisite
from tools import stoneage_quest_station_three_five_native as native
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked,EXPECTED
from tools.stoneage_quest_exchange_probe import NPC,RAM,SIZE,STACK,END,Probe,EXE_EXPECTED_SHA,digest,symbols
from tools.stoneage_recovered25_enemy_exp_binary_preflight import sections
from tools.stoneage_quiz_usage_probe import field,merge_file

LOADER="_QUIZ_initQuiz"
POOL="_NPC_GetQuestion"
LOADER_HASH="c796305888113aea4d635b64bc9411dd0746304f613d8cfc993df7f3dd65e1a6"
QUESTION=(10821,"b6486de2e11a10fa4e1562864a3f5547999dfd817084506941ad0bd0737a4073")
FILENAME=RAM+100
TABLE=RAM+0x4000
STRIDE=916
CAPACITY=151*STRIDE
MASK_KEYS=(b"Type",b"Answer",b"Level")
STORE=re.compile(r"^(?:mov|inc|dec|add|sub)\s+(?:DWORD PTR )?ds:(0x[0-9a-fA-F]+)(?:,|$)")


def projection(raw):
    """Source row expectations, not a substitute for the native loader."""
    require(raw.endswith(b"\n") and raw.decode("cp950").encode("cp950")==raw,
            "unqualified original question stream")
    records=[]
    short=[]
    for line,row in enumerate(raw.splitlines(),1):
        f=row.split(b",")
        require(len(f) in (8,9) and all(re.fullmatch(rb"[0-9]+",v) for v in f[:5])
                and int(f[0])==line,"different original question layout")
        if len(f)==8:
            short.append(line)
            continue
        n=tuple(map(int,f[:5]))
        require(n[1]==1 and n[2] in (1,2,4,8,16) and n[3] in (1,2,4)
                and n[4] in (1,2,3) and not (n[3]==1 and n[4]==3)
                and not (n[3]==4 and n[4]!=1),"different source numeric answer shape")
        records.append((n,f[5:9]))
    return records,short


def expected_pool(rows,masks):
    t,a,l=(v if v>0 else 0xffff for v in masks)
    return [i for i,r in enumerate(rows) if (t&(1<<(r[1]-1)))==(1<<(r[1]-1))
            and (a&r[3])==r[3] and (l&r[2])==r[2]]


def global_words(raw,functions):
    original,=[f for f in functions if f["symbol"]==LOADER]
    require(digest(original["instructions"])==LOADER_HASH,"different original quiz loader")
    words=sorted({int(m[1],16) for _,op in original["instructions"] if (m:=STORE.match(op))})
    require(len(words)==2,"unexpected original loader global word count: "+str(len(words)))
    base,parts=sections(raw)
    pages={p&~4095 for p in words}
    # Exact stores are within the mapped image; data pages must not overlap
    # any disassembled executable body, and must never be executable here.
    require(all(base<=p and p+4<=base+max(rva+n for _,rva,n,_,_ in parts) and p%4==0 for p in words)
            and not any(pc&~4095 in pages for f in functions for pc,_ in f["instructions"]),
            "original loader globals not qualified as data")
    return words


class _Questions(native._Parser):
    extra_entries=frozenset()

    def __init__(self,raw,functions,stream,filename):
        from unicorn import UC_PROT_READ,UC_PROT_WRITE,UC_HOOK_MEM_WRITE
        available={f["symbol"] for f in functions}
        self.native_functions=({LOADER,POOL,"_dchop","_replaceString"}|native.PURE|self.extra_entries)&available
        require(({LOADER,POOL,"_dchop","_replaceString"}|self.extra_entries)<=self.native_functions,
                "missing original question functions")
        self.words=global_words(raw,functions)
        self.fingerprints={f["symbol"]:digest(f["instructions"]) for f in functions
                           if f["symbol"] in (LOADER,POOL)}
        Probe.__init__(self,raw,functions)
        for page in {p&~4095 for p in self.words}:
            self.cpu.mem_protect(page,4096,UC_PROT_READ|UC_PROT_WRITE)
        self.cpu.hook_add(UC_HOOK_MEM_WRITE,self._writes)
        self.stream,self.filename=stream.splitlines(keepends=True),filename
        self.reset(b"",{})
        self.write(FILENAME,filename+b"\0")
        for p in self.words:
            self.cpu.mem_write(p,b"\0"*4)
        self.phase="load"
        self.pos=0
        self.eof_reads=0
        self.allocations=[]
        self.global_writes=[]
        self.fields=[]
        self.last=LOADER

    def _writes(self,cpu,access,address,size,value,user):
        if RAM<=address and address+size<=RAM+SIZE:
            return
        require(self.phase=="load" and size==4 and address in self.words,
                "question code wrote outside two original loader words")
        # Record only role-neutral word identity and numeric count or
        # approved scratch handle, not arbitrary original memory values.
        require(value==TABLE or 0<=value<=151,"unexpected question global write")
        self.global_writes.append([self.words.index(address),-1 if value==TABLE else value])

    def visit(self,cpu,pc,size,user):
        name=self.names.get(pc)
        if name:
            self.last=name if re.fullmatch(r"[A-Za-z0-9_@$?.]+",name) else "unknown"
        if pc in self.allowed or name in native.STUBS:
            return native._Parser.visit(self,cpu,pc,size,user)
        ret,a,b,c,d,e=struct.unpack("<6I",cpu.mem_read(cpu.reg_read(self.sp),24))
        require(ret in self.allowed,"unexpected original question caller")
        result=0
        if name=="_fopen":
            require(self.phase=="load" and a==FILENAME and self.string(b)==b"r"
                    and self.hooks[name]==0,"unqualified memory stream")
            result=1
        elif name=="_fgets":
            require(self.phase=="load" and b==512 and c==1,"unexpected question line request")
            if self.pos<len(self.stream):
                line=self.stream[self.pos]
                require(len(line)<b,"question source row too large")
                self.write(a,line+b"\0")
                self.pos+=1
                result=a
            else:
                self.eof_reads+=1
        elif name=="_fseek":
            require(self.phase=="load" and (a,b,c)==(1,0,0) and self.pos==len(self.stream)
                    and self.eof_reads==1 and self.hooks[name]==0,"unexpected question rewind")
            self.pos=0
        elif name=="_fclose":
            require(self.phase=="load" and a==1 and self.pos==len(self.stream)
                    and self.eof_reads==2 and self.hooks[name]==0,"incomplete question stream")
        elif name=="_allocateMemory":
            self.allocations.append(a)
            require(self.phase=="load" and self.allocations==[CAPACITY]
                    and TABLE+CAPACITY<STACK-65536,"unexpected original question record extent")
            result=TABLE
        elif name=="_memcpy":
            require(0<c<=CAPACITY and RAM<=a<=STACK-c and RAM<=b<=STACK-c,
                    "question copy outside scratch")
            self.write(a,bytes(cpu.mem_read(b,c)))
            result=a
        elif name=="_NPC_Util_GetArgStr":
            require(self.phase=="pool" and a==NPC and len(self.script)<c,"unexpected quiz mask source")
            self.write(b,self.script+b"\0")
            result=b
        elif name=="_NPC_Util_GetStrFromStrWithDelim":
            key=self.string(b)
            require(self.phase=="pool" and self.string(a)==self.script and
                    key in (*MASK_KEYS,b"Scope") and 0<d<=32768,"unexpected mask field lookup")
            value=field(self.script,key)
            self.fields.append([key.decode("ascii"),value is not None])
            if value is not None:
                require(len(value)<d,"mask operand extent")
                self.write(c,value+b"\0")
                result=c
        elif name in ("___getreent","_fprintf","_fwrite"):
            return Probe.visit(self,cpu,pc,size,user)
        else:
            raise native._Boundary(self.last)
        self.hooks[name]+=1
        cpu.reg_write(self.ax,result&0xffffffff)
        cpu.reg_write(self.sp,cpu.reg_read(self.sp)+4)
        cpu.reg_write(self.ip,ret)

    def run_loader(self,expected):
        from unicorn import UcError
        try:
            self.invoke(LOADER,FILENAME)
            require(self.boundary=="return" and self.cpu.reg_read(self.ax)==1
                    and self.allocations==[CAPACITY] and self.hooks["_fgets"]==302
                    and self.hooks["_fclose"]==self.hooks["_fseek"]==1,"incomplete original question loader")
            values=[struct.unpack("<I",self.cpu.mem_read(p,4))[0] for p in self.words]
            require(sorted(values)==sorted((TABLE,len(expected))),"unexpected original question global values")
            record_bytes=bytes(self.cpu.mem_read(TABLE,len(expected)*STRIDE))
            meta=[]
            text_match=0
            for i,(fields,texts) in enumerate(expected):
                row=record_bytes[i*STRIDE:(i+1)*STRIDE]
                numbers=struct.unpack_from("<5i",row)
                require(numbers==fields,"original question numeric row mismatch at loaded index "+str(i))
                meta.append(numbers)
                stored=[row[start:start+n].split(b"\0",1)[0] for start,n in
                        ((20,512),(532,128),(660,128),(788,128))]
                text_match+=sum(a==b for a,b in zip(stored,texts,strict=True))
            self.table_digest=sha256(record_bytes).hexdigest()
            self.table_extent=len(record_bytes)
            self.meta=meta
            return dict(status="returned",loaded_rows=len(meta),physical_rows=len(self.stream),
                        allocated_bytes=CAPACITY,record_stride=STRIDE,
                        two_pass_reads=self.hooks["_fgets"],numeric_meta_sha256=digest(meta),
                        exact_text_field_matches=text_match,total_text_fields=len(meta)*4,
                        global_writes_sha256=digest(self.global_writes),
                        source_short_row_skipped=True,original_loader_return=1)
        except (ValueError,UnicodeError,UcError,native._Boundary):
            return dict(status="unmeasured:"+self.last,allocation_requests=self.allocations,
                        physical_lines_seen=self.pos,eof_reads=self.eof_reads)

    def pool(self,arg,expected,masks):
        from unicorn import UcError
        self.phase="pool"
        self.script=arg
        self.boundary=None
        self.pending={}
        self.results={}
        self.fields=[]
        self.last=POOL
        try:
            self.invoke(POOL,NPC)
            ptr=self.cpu.reg_read(self.ax)
            require(self.boundary=="return" and RAM<=ptr<=STACK-4 and ptr%4==0,
                    "unqualified original returned pool")
            n,=struct.unpack("<I",self.cpu.mem_read(ptr,4))
            require(1<=n<=150 and ptr+4*n<=STACK,"unqualified original returned pool extent")
            actual=list(struct.unpack("<"+"I"*(n-1),self.cpu.mem_read(ptr+4,4*(n-1))))
            # Read immediately, never retain or reuse the original pointer.
            require(actual==expected and all(0<=i<len(self.meta) for i in actual)
                    and len(actual)==len(set(actual)),"original question pool differs")
            require(sha256(bytes(self.cpu.mem_read(TABLE,self.table_extent))).hexdigest()==self.table_digest,
                    "original question pool modified loaded table")
            return dict(status="returned",masks=list(masks),eligible=len(actual),
                        indices_sha256=digest(actual),fields=self.fields,original_return_size=n)
        except (ValueError,UnicodeError,UcError,native._Boundary):
            return dict(status="unmeasured:"+self.last,masks=list(masks),fields=self.fields)


def private_check(root,receipt):
    root=Path(root).resolve()
    require(receipt["summary"]["entry_all_returned"] and receipt["summary"]["threshold_all_returned"]
            and receipt["source_configs"]==22,"unqualified original quiz predecessor")
    setup=checked(root,"setup.cf",EXPECTED["setup.cf"])
    settings=[line.partition(b"=")[2].strip() for raw in setup.splitlines()
              if (line:=raw.split(b"#",1)[0].strip()).partition(b"=")[0].strip().lower()==b"quizfile"]
    require(len(settings)==1 and settings[0] in (b"data/question.txt",b"./data/question.txt"),
            "different configured original question file")
    questions=checked(root,"data/question.txt",QUESTION)
    rows,short=projection(questions)
    require(len(rows)==149 and short==[8] and Counter(r[0][2] for r in rows)=={1:42,2:25,4:30,8:29,16:23}
            and Counter(r[0][3] for r in rows)=={1:22,2:84,4:43},"different pinned question population")
    configs,pins=prerequisite.sources(root)
    raw=checked(root,"gmsv.exe",(1897867,EXE_EXPECTED_SHA))
    funcs=symbols(raw)
    def run():
        probe=_Questions(raw,funcs,questions,settings[0])
        loaded=probe.run_loader(rows)
        samples=[]
        if loaded["status"]=="returned":
            for path,config in sorted(configs.items()):
                arg=merge_file(root/"data/npc"/path)
                masks=tuple(int(field(arg,k)) for k in MASK_KEYS)
                expected=expected_pool(probe.meta,masks)
                sample=probe.pool(arg,expected,masks)
                samples.append(dict(path=path,source_sha256=config["source_sha256"],
                                   required_questions=config["questions"],**sample))
        return loaded,samples,probe.fingerprints
    loaded,samples,hashes=run()
    require((loaded,samples,hashes)==run(),"nondeterministic question evidence")
    complete=loaded["status"]=="returned" and loaded.get("loaded_rows")==149
    return dict(carrier_sha256=EXE_EXPECTED_SHA,question_sha256=QUESTION[1],config_verified=True,
                loader=loaded,pools=samples,fingerprints=hashes,
                summary=dict(original_loader_verified=complete,
                    original_pool_verified=complete and len(samples)==22 and all(
                        row["status"]=="returned" and row["eligible"]>=row["required_questions"]
                        for row in samples),
                    original_question_sessions=False,actual_score=False,question_text_exported=False,
                    actual_ticket_consumed=False,actual_warp=False),
                synthetic_memory_stream=True,original_files_modified=False,production_handler_enabled=False,
                save_modified=False)
