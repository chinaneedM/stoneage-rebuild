"""Modern, immutable quiz round model. No production handler or save effects.

Question and message bytes are loaded only from the exact private source.
The original callback evidence determines the numeric rules; RNG is an
explicit injected service, not a claim to reproduce the original generator.
"""
from dataclasses import dataclass, field as hidden
from hashlib import sha256
from pathlib import Path
from types import MappingProxyType
import re

from tools import stoneage_quest_quiz_question_pool as pool
from tools import stoneage_quest_quiz_choice_permutation as shuffle
from tools import stoneage_quest_quiz_first_admission as first
from tools import stoneage_quest_quiz_full_round as full
from tools import stoneage_quest_quiz_next_question as n
from tools import stoneage_quest_quiz_entry_prerequisite as entry
from tools import stoneage_quest_quiz_result_observation as result
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_inputs import checked
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, digest
from tools.stoneage_quiz_usage_probe import field

# Modern protective limit, not an original rule. Exhaustion rejects the
# transition; it must never silently select a fallback question.
DRAW_BUDGET=4096


@dataclass(frozen=True)
class Rule:
    floor:int
    source_sha256:str
    count:int
    entry_item:int
    eligible:tuple
    border:tuple=hidden(repr=False)
    reward:tuple|None=None
    warps:tuple=()


@dataclass(frozen=True)
class Shown:
    index:int
    kind:int
    permutation:tuple
    displayed:int


@dataclass(frozen=True)
class Round:
    rule:Rule
    history:tuple
    score:int
    shown:Shown
    done:bool=False


@dataclass(frozen=True)
class QuestionView:
    number:int
    count:int
    kind:int
    text:str=hidden(repr=False)
    options:tuple=hidden(repr=False)


@dataclass(frozen=True)
class Settlement:
    score:int
    passed:bool
    reward:int|None
    warp:tuple|None
    requires_reward_success:bool
    message:str|None=hidden(repr=False)


def _decode(value):
    return value.decode("cp950","strict")


def _draw(source,modulus):
    value=source()
    require(type(value) is int and 0<=value<=0x7fffffff,"unqualified random input")
    return value%modulus


def _first_match(score,rows):
    return next((payload for minimum,payload in rows if score>=minimum),None)


class Book:
    def __init__(self,questions,rules):
        self._questions=tuple((tuple(meta),tuple(texts)) for meta,texts in questions)
        require(self._questions and len(self._questions)<=149,"unqualified question count")
        for meta,texts in self._questions:
            require(len(meta)==5 and len(texts)==4 and meta[3] in (1,2,4)
                    and 1<=meta[4]<={1:2,2:3,4:1}[meta[3]]
                    and all(type(s) is bytes and b"\0" not in s for s in texts)
                    and texts[0] and (meta[3]!=4 or texts[1]),"unqualified question")
            for text in texts:
                _decode(text)
        rules=tuple(rules)
        require(len({r.floor for r in rules})==len(rules),"duplicate quiz rules")
        for r in rules:
            require(1<=r.count<=100 and r.count<=len(r.eligible)==len(set(r.eligible))
                    and all(type(i) is int and 0<=i<len(self._questions) for i in r.eligible)
                    and r.entry_item in (2752,2753) and len(r.border)==2
                    and 1<=r.border[0][0]<=r.count and r.border[1][0]==0
                    and all(type(s) is bytes and s for _,s in r.border),
                    "unqualified quiz rules")
            if r.reward is not None:
                require(len(r.reward)==2 and 0<=r.reward[0]<=r.count and r.reward[1] in (2754,2759),
                        "unqualified reward intent")
            require(all(len(g)==4 and all(type(x) is int and 0<=x<=65535 for x in g)
                        and g[0]<=r.count for g in r.warps),"unqualified warp intent")
        self.rules=MappingProxyType({r.floor:r for r in rules})

    def _validate(self,state):
        require(type(state) is Round and self.rules.get(state.rule.floor) is state.rule
                and type(state.done) is bool and type(state.score) is int
                and type(state.history) is tuple and 1<=len(state.history)<=state.rule.count
                and len(state.history)==len(set(state.history))
                and set(state.history)<=set(state.rule.eligible)
                and 0<=state.score<=len(state.history)-int(not state.done)
                and (not state.done or len(state.history)==state.rule.count)
                and state.shown.index==state.history[-1],"unqualified round state")
        shown=state.shown
        meta,_=self._questions[shown.index]
        require(shown.kind==meta[3],"unqualified shown kind")
        if shown.kind==4:
            require(shown.permutation==() and 0<=shown.displayed<=3,"unqualified text question")
        else:
            mode={1:2,2:3}[shown.kind]
            require(sorted(shown.permutation)==list(range(1,mode+1))
                    and 1<=shown.displayed<=mode and shown.permutation[shown.displayed-1]==meta[4],
                    "unqualified shown choices")

    def _next(self,rule,history,score,previous_displayed,source):
        used=set(history)
        require(len(history)<rule.count and len(used)==len(history),"unqualified draw history")
        target=None
        for _ in range(DRAW_BUDGET):
            offset=_draw(source,len(rule.eligible)+1)
            if offset and rule.eligible[offset-1] not in used:
                target=rule.eligible[offset-1]
                break
        require(target is not None,"modern draw budget exhausted")
        meta,_=self._questions[target]
        kind=meta[3]
        displayed=previous_displayed
        order=()
        if kind==1:
            residues=(_draw(source,2),)
            order=tuple(shuffle.descendant_order(2,meta[4],residues))
            displayed=residues[0]+1
        elif kind==2:
            _draw(source,3) # Original selector's extra draw before shuffle.
            residues=(_draw(source,3),_draw(source,2))
            order=tuple(shuffle.descendant_order(3,meta[4],residues))
            displayed=residues[0]+1
        next_state=Round(rule,history+(target,),score,Shown(target,kind,order,displayed))
        self._validate(next_state)
        return next_state

    def begin(self,floor,source):
        require(type(floor) is int and floor in self.rules,"unqualified quiz owner")
        return self._next(self.rules[floor],(),0,0,source)

    def present(self,state):
        self._validate(state)
        require(not state.done,"round already settled")
        _,texts=self._questions[state.shown.index]
        return QuestionView(len(state.history),state.rule.count,state.shown.kind,_decode(texts[0]),
                            tuple(_decode(texts[i]) for i in state.shown.permutation))

    def advance(self,state,response,source):
        self._validate(state)
        require(not state.done,"round already settled")
        shown=state.shown
        _,texts=self._questions[shown.index]
        if shown.kind==4:
            require(type(response) is str,"text response required")
            raw=response.encode("cp950","strict")
            require(len(raw)<512 and b"\0" not in raw,"unqualified text response")
            correct=texts[1] in raw
        else:
            # Modern UI only submits a valid choice index. The original
            # numeric-prefix/zero diagnostics are not exposed as UI inputs.
            require(type(response) is int and 1<=response<=len(shown.permutation),
                    "unqualified choice response")
            correct=response==shown.displayed
        score=state.score+int(correct)
        if len(state.history)==state.rule.count:
            ended=Round(state.rule,state.history,score,state.shown,True)
            self._validate(ended)
            return ended
        return self._next(state.rule,state.history,score,shown.displayed,source)

    def settlement(self,state):
        self._validate(state)
        require(state.done,"round not complete")
        r=state.rule
        reward=r.reward[1] if r.reward is not None and state.score>=r.reward[0] else None
        warp=_first_match(state.score,tuple((g[0],g[1:]) for g in r.warps))
        message=_first_match(state.score,r.border)
        return Settlement(state.score,state.score>=r.border[0][0],reward,warp,
                          reward is not None,_decode(message) if message is not None else None)


def _merged(raw):
    parts=b""
    for line in raw.split(b"\n"):
        line=line.rstrip(b"\r\n")
        if not line or line.startswith(b"#"):
            continue
        if parts and not parts.endswith(b"|"):
            parts+=b"|"
        parts+=line
    return parts


def load(root):
    """Private binding only; no native execution and no live NPC activation."""
    root=Path(root).resolve()
    accepted=full.accepted_first()
    evidence=n._load(n.SCORE_SOURCE,n.SCORE_BLOB)
    old=first.diagnostic()
    require(accepted["verified"] and accepted==dict(old["observation"],verified=True),
            "different first admission receipt")
    source,pins=entry.sources(root)
    setup=checked(root,"setup.cf",entry.EXPECTED["setup.cf"])
    filename,=[line.partition(b"=")[2].strip() for raw_line in setup.splitlines()
              if (line:=raw_line.split(b"#",1)[0].strip()).partition(b"=")[0].strip().lower()==b"quizfile"]
    require(filename in (b"data/question.txt",b"./data/question.txt"),"different question file")
    questions,short=pool.projection(checked(root,"data/question.txt",pool.QUESTION))
    require(len(questions)==149 and short==[8],"different loaded question population")
    meta=[row[0] for row in questions]
    by_path={r["path"]:r for r in old["independent_pools"]}
    rules=[]
    for c in evidence["configurations"]:
        path="genout/quz_{}_{}_{}".format(c["floor"],*c["site"])
        raw=checked(root,"data/npc/"+path,pins[path])
        require(sha256(raw).hexdigest()==source[path]["source_sha256"]==c["source_sha256"],
                "different quiz script")
        script=_merged(raw)
        p=by_path[path]
        mask_fields=tuple(field(script,k) for k in (b"Type",b"Answer",b"Level"))
        require(all(isinstance(x,bytes) and re.fullmatch(rb"-?[0-9]+",x) for x in mask_fields),
                "different quiz masks")
        masks=tuple(map(int,mask_fields))
        eligible=tuple(pool.expected_pool(meta,masks))
        require(list(masks)==p["masks"] and len(eligible)==p["eligible"]==c["eligible"]
                and digest(list(eligible))==p["indices_sha256"],"different question pool")
        require(field(script,b"EntryItem")==f'{c["entry_item"]}*1'.encode()
                and field(script,b"Quiznum")==str(c["questions"]).encode()
                and field(script,b"EntryStone") is None,"different admission fields")
        border=entry.pairs(field(script,b"Border"))
        require(border[0][0]==c["threshold"] and border[1][0]==0,"different border")
        warp=field(script,b"Warp")
        warp_groups=() if warp is None else tuple((minimum,*map(int,operand.split(b".")))
                                                for minimum,operand in entry.pairs(warp))
        require([list(g) for g in warp_groups]==c["warp_literal_groups"],"different warp fields")
        reward=field(script,b"GetItem")
        rewards=() if reward is None else entry.pairs(reward)
        require(len(rewards)<=1,"unqualified reward fields")
        reward_pair=(rewards[0][0],int(rewards[0][1])) if rewards else None
        require((list(reward_pair) if reward_pair else None)==c["reward_literal"],"different reward fields")
        rules.append(Rule(c["floor"],c["source_sha256"],c["questions"],c["entry_item"],
                          eligible,border,reward_pair,warp_groups))
    require(len(rules)==22,"different rule population")
    return Book(questions,rules)


def _inputs(row,baseline):
    first_index=baseline["index"]
    eligible=row["eligible_indices"]
    sequence=[eligible.index(first_index)+1,*baseline["extra_selector_draws"]]
    if baseline["shuffle"] is not None:
        sequence.extend(baseline["shuffle"]["draws"])
    for step in row["steps"]:
        next_window=step["next_window"]
        if next_window is None:
            continue
        sequence.extend(next_window["draw_values"])
        sequence.extend(next_window["extra_selector_draws"])
        if next_window["shuffle"] is not None:
            sequence.extend(next_window["shuffle"]["draws"])
    return sequence


FULL_ARCHIVE="STONEAGE-QUEST-QUIZ-FULL-ROUND-20261231.json"
FULL_BLOB="5483eb4c2f02596e8e68e982cbe3bf59ba441fde"


def accepted_full():
    receipt=n._load(FULL_ARCHIVE,FULL_BLOB)
    o=receipt["observation"]
    evidence=n._load(n.SCORE_SOURCE,n.SCORE_BLOB)
    require(receipt["workflow_conclusion"]=="success" and o["verified"]
            and o["carrier_sha256"]==EXE_EXPECTED_SHA and o["answers"]==398
            and full.verify(o["rows"],evidence["configurations"],full.accepted_first()["rows"],
                            first.diagnostic()["independent_pools"])
            and not any(o[k] for k in ("actual_random_draw","actual_allocation","actual_session_committed",
                "actual_network_send","actual_ticket_consumed","actual_reward","actual_warp","actual_free",
                "question_text_exported","save_modified")),
            "different accepted full round")
    return o


def private_check(root,full_round):
    require(full_round==accepted_full(),"different original full round replay")
    accepted=full.accepted_first()
    old=first.diagnostic()
    evidence=n._load(n.SCORE_SOURCE,n.SCORE_BLOB)
    require(full_round["verified"] and full_round["carrier_sha256"]==EXE_EXPECTED_SHA
            and full.verify(full_round["rows"],evidence["configurations"],accepted["rows"],
                            old["independent_pools"]),"unqualified complete original round")
    book=load(root)
    first_rows={(r["floor"],r["answer_type"]):r for r in accepted["rows"]}
    configs={c["floor"]:c for c in evidence["configurations"]}
    summary=[]
    for row in full_round["rows"]:
        baseline=first_rows[row["floor"],row["first_kind"]]
        values=_inputs(row,baseline)
        draws=iter(values)
        state=book.begin(row["floor"],lambda:next(draws))
        expected_order=tuple(baseline["shuffle"]["permutation"]) if baseline["shuffle"] else ()
        for step in row["steps"]:
            shown=state.shown
            require(not state.done and shown.index==step["index"] and shown.kind==step["kind"]
                    and shown.displayed==step["displayed"] and shown.permutation==expected_order
                    and state.score==step["score_before"] and digest(list(state.history))==step["history_sha256"],
                    "modern round disagrees with original window")
            view=book.present(state)
            require(view.number==step["position"] and view.kind==step["kind"],"different modern view")
            _,texts=book._questions[shown.index]
            if shown.kind==4:
                right=texts[1]
                wrong=b"!" if right!=b"!" else b"?"
                require(right not in wrong,"unqualified negative text control")
                response=_decode(right if step["correct"] else wrong)
            else:
                response=shown.displayed if step["correct"] else (1 if shown.displayed!=1 else 2)
            previous=state
            state=book.advance(state,response,lambda:next(draws))
            require(previous.score==step["score_before"] and state.score==step["score_after"],
                    "different modern score or mutated predecessor")
            nxt=step["next_window"]
            if nxt is not None:
                expected_order=tuple(nxt["shuffle"]["permutation"]) if nxt["shuffle"] else ()
                require(not state.done and state.shown.index==nxt["index"]
                        and state.shown.displayed==nxt["commit"]["displayed"],"different modern next question")
            else:
                require(state.done,"modern round did not terminate")
        require(next(draws,None) is None and digest(list(state.history))==row["history_sha256"],
                "different modern draw consumption or history")
        settled=book.settlement(state)
        boundary=["before_reward",settled.reward] if settled.reward is not None else (
            ["before_warp",*settled.warp] if settled.warp is not None else ["return"])
        require(boundary==result.expected_boundary(configs[row["floor"]],row["score"])
                and boundary[0]==row["status"] and settled.score==row["score"],
                "different modern settlement intent")
        summary.append(dict(floor=row["floor"],mode=row["mode"],answers=len(state.history),
                            score=settled.score,history_sha256=row["history_sha256"],boundary=boundary))
    return dict(verified=len(summary)==44 and sum(r["answers"] for r in summary)==398,
                configurations=22,rounds=summary,answers=sum(r["answers"] for r in summary),
                production_handler_enabled=False,question_text_exported=False,save_modified=False,
                actual_ticket_consumed=False,actual_reward=False,actual_warp=False)
