"""Original numeric quiz choice permutation, private loaded source only.

All original loaded two/three-choice rows are replayed with bounded synthetic
rand residues. Record only source ordinals and choice permutation, never
question or option strings. No question draw, live session, score, ticket,
network or warp runs here.
"""
from collections import Counter,defaultdict
from hashlib import sha256
from pathlib import Path
import re
import struct

from tools import stoneage_quest_quiz_question_pool as pool
from tools import stoneage_quest_station_three_five_native as native
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked,EXPECTED
from tools.stoneage_quest_exchange_probe import RAM,STACK,END,EXE_EXPECTED_SHA,digest,symbols

SHUFFLE="_NPC_QuizRandAnswer"
HASH="b78d9f583a8bab56c233037ebc9c6e78bee6f73671dca45fae3dbcad68f72357"
OUTPUT=(RAM+0x1000,RAM+0x1100,RAM+0x1200)
CAPACITY=128
OFFSETS=(532,660,788)


def controls(mode):
    require(mode in (2,3),"unqualified numeric answer mode")
    return [(a,) for a in range(2)] if mode==2 else [(a,b) for a in range(3) for b in range(2)]


def descendant_order(mode,correct,draws):
    """Comparison only: fixed descendant has a duplicated 3→1 ordering."""
    require(1<=correct<=mode and draws in controls(mode),"different reference control")
    pos=draws[0]+1
    rest=[i for i in range(1,mode+1) if i!=correct]
    if mode==3 and draws[1]==1 and not (correct==3 and pos==1):
        rest.reverse()
    rest.insert(pos-1,correct)
    return rest


class _Shuffle(pool._Questions):
    extra_entries=frozenset((SHUFFLE,))

    def __init__(self,raw,functions,stream,filename):
        original,=[f for f in functions if f["symbol"]==SHUFFLE]
        require(digest(original["instructions"])==HASH,"different original shuffle helper")
        ins=original["instructions"]
        self.callers={name:{ins[i+1][0] for i,(_,op) in enumerate(ins[:-1])
                            if op.startswith("call") and op.endswith("<"+name+">")}
                      for name in ("_rand","_strcpy")}
        require(len(self.callers["_rand"])==10 and len(self.callers["_strcpy"])==18,
                "different shuffle direct call scope")
        super().__init__(raw,functions,stream,filename)

    def visit(self,cpu,pc,size,user):
        if self.phase!="shuffle":
            return super().visit(cpu,pc,size,user)
        name=self.names.get(pc)
        if name:
            self.last=name if re.fullmatch(r"[A-Za-z0-9_@$?.]+",name) else "unknown"
        if name==SHUFFLE:
            sp=cpu.reg_read(self.sp)
            ret,*args=struct.unpack("<7I",cpu.mem_read(sp,28))
            require(ret==END and sp==STACK and tuple(args)==(0,self.index,self.mode,*OUTPUT)
                    and not self.entered,"different original public shuffle entry")
            self.entered=True
        if pc in self.allowed:
            return super().visit(cpu,pc,size,user)
        sp=cpu.reg_read(self.sp)
        ret,a,b=struct.unpack("<3I",cpu.mem_read(sp,12))
        require(name in self.callers and ret in self.callers[name],"unreviewed shuffle helper")
        if name=="_rand":
            require(self.rng_used<len(self.draws),"excess shuffle random call")
            value=self.draws[self.rng_used]
            self.rng_used+=1
        elif name=="_strcpy":
            start=pool.TABLE+self.index*pool.STRIDE
            sources={start+offset:i+1 for i,offset in enumerate(OFFSETS[:self.mode])}
            require(a in OUTPUT[:self.mode] and b in sources and a not in self.copied,
                    "unqualified original choice copy")
            ordinal=sources[b]
            data=self.string(b)
            require(len(data)<CAPACITY and data==self.texts[ordinal-1],
                    "private choice bytes changed")
            self.write(a,data+b"\0")
            self.copied[a]=ordinal
            value=a
        self.hooks[name]+=1
        cpu.reg_write(self.ax,value&0xffffffff)
        cpu.reg_write(self.sp,sp+4)
        cpu.reg_write(self.ip,ret)

    def sample(self,index,meta,texts,draws):
        from unicorn import UcError
        mode={1:2,2:3}[meta[3]]
        require(draws in controls(mode) and 1<=meta[4]<=mode and len(texts)==4,
                "unqualified original shuffle inputs")
        self.phase="shuffle"
        self.boundary=None
        self.pending={}
        self.results={}
        self.index,self.mode,self.texts,self.draws=index,mode,texts[1:],draws
        self.entered,self.rng_used,self.copied=False,0,{}
        self.last=SHUFFLE
        for p in OUTPUT:
            self.write(p,b"\xa5"*CAPACITY)
        value=None
        try:
            self.invoke(SHUFFLE,0,index,mode,*OUTPUT)
            value=self.cpu.reg_read(self.ax)
            status=self.boundary
        except (ValueError,UnicodeError,UcError,native._Boundary):
            status="unmeasured:"+self.last
        permutation=[self.copied.get(p) for p in OUTPUT[:mode]]
        correct_copies=all(p in self.copied and
                   self.string(p)==self.texts[self.copied[p]-1] for p in OUTPUT[:mode])
        untouched=all(bytes(self.cpu.mem_read(p,CAPACITY))==b"\xa5"*CAPACITY for p in OUTPUT[mode:])
        require(sha256(bytes(self.cpu.mem_read(pool.TABLE,self.table_extent))).hexdigest()==self.table_digest,
                "shuffle changed original loaded table")
        return dict(status=status,returned=value,entered=self.entered,rng_used=self.rng_used,
                    permutation=permutation,private_output_bytes_match=correct_copies,unused_outputs_unchanged=untouched)


def compare(rows):
    keys={(r["source_row"],tuple(r["draws"])) for r in rows}
    require(len(rows)==len(keys)==548 and len({r["source_row"] for r in rows})==106,
            "incomplete original numeric choice scope")
    groups=defaultdict(list)
    invalid=[]
    for r in rows:
        expected=r["draws"][0]+1
        mode=r["mode"]
        perm=r["permutation"]
        good=(r["status"]=="return" and r["entered"] and r["returned"]==expected
              and r["rng_used"]==len(r["draws"]) and len(perm)==mode
              and None not in perm and sorted(perm)==list(range(1,mode+1))
              and perm[expected-1]==r["correct_source_position"]
              and r["private_output_bytes_match"] and r["unused_outputs_unchanged"])
        if not good:
            invalid.append(dict(row=r["source_row"],mode=mode,draws=r["draws"],status=r["status"],
                                returned=r["returned"],permutation=perm))
        groups[mode,r["correct_source_position"],tuple(r["draws"])].append(r)
    comparison=[]
    for (mode,correct,draws),rs in sorted(groups.items()):
        permutations=sorted({tuple(-1 if x is None else x for x in r["permutation"]) for r in rs})
        comparison.append(dict(mode=mode,correct_source_position=correct,draws=list(draws),
                               rows=len(rs),permutations=[list(v) for v in permutations],
                               matches_descendant=len(permutations)==1
                                  and list(permutations[0])==descendant_order(mode,correct,draws)))
    by_case={(r["mode"],r["correct_source_position"],tuple(r["draws"])):r
             for r in comparison}
    a=by_case.get((3,3,(0,0)))
    b=by_case.get((3,3,(0,1)))
    duplicated=bool(a and b and a["rows"]==b["rows"] and a["permutations"]==b["permutations"]
                    and len(a["permutations"])==1 and not invalid)
    return dict(cases=len(rows),all_original_choices_verified=not invalid,
                unique_source_rows=106,exact_permutation_controls=len(rows)-len(invalid),
                invalid=invalid[:12],comparison_classes=comparison,
                original_correct_position3_draw0_duplicate_order=duplicated,
                all_descendant_order_classes_match=all(r["matches_descendant"] for r in comparison),
                real_random_distribution_verified=False,actual_question_generated=False,
                actual_score=False,actual_ticket_consumed=False,actual_warp=False)


def measure(root,receipt):
    root=Path(root).resolve()
    require(receipt["summary"]["original_loader_verified"] and receipt["summary"]["original_pool_verified"]
            and receipt["loader"]["exact_text_field_matches"]==596,"unqualified question loader evidence")
    setup=checked(root,"setup.cf",EXPECTED["setup.cf"])
    filenames=[line.partition(b"=")[2].strip() for raw in setup.splitlines()
               if (line:=raw.split(b"#",1)[0].strip()).partition(b"=")[0].strip().lower()==b"quizfile"]
    require(len(filenames)==1 and filenames[0] in (b"data/question.txt",b"./data/question.txt"),
            "different original question file")
    raw=checked(root,"gmsv.exe",(1897867,EXE_EXPECTED_SHA))
    questions=checked(root,"data/question.txt",pool.QUESTION)
    rows,short=pool.projection(questions)
    require(len(rows)==149 and short==[8]
            and Counter(n[3] for n,_ in rows)=={1:22,2:84,4:43},
            "different original question population")
    probe=_Shuffle(raw,symbols(raw),questions,filenames[0])
    loaded=probe.run_loader(rows)
    require(loaded==receipt["loader"],"different original loaded question receipt")
    observations=[]
    for index,(meta,texts) in enumerate(rows):
        if meta[3]==4:
            continue
        mode={1:2,2:3}[meta[3]]
        for draws in controls(mode):
            actual=probe.sample(index,meta,texts,draws)
            observations.append(dict(source_row=meta[0],mode=mode,correct_source_position=meta[4],
                                     draws=list(draws),**actual))
    return dict(carrier_sha256=EXE_EXPECTED_SHA,question_sha256=pool.QUESTION[1],
                shuffle_instruction_sha256=HASH,numeric_meta_sha256=loaded["numeric_meta_sha256"],
                observation_sha256=digest(observations),summary=compare(observations),
                synthetic_random_residues=True,question_text_exported=False,
                production_handler_enabled=False,save_modified=False),observations


def private_check(root,receipt):
    return measure(root,receipt)[0]
