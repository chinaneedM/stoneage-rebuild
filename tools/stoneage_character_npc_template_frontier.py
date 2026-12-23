"""Read all exact template variants for 116 held NPC source blocks.

Distinguish a deliberately empty functionset from an unresolved reference,
and identical parsed definitions from conflicting duplicate definitions.
No inferred callbacks, generation, entity creation or publication of raw text.
"""
import argparse
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
from tools.stoneage_character_npc_world_census import ROOT,PINS,read,indexed,require
from tools.stoneage_map_world_gate_facing_replay import pinned
from tools.stoneage_npc_world_graph_probe import iter_blocks,magic_kind,DIRECT_FUNC_KEYS
from tools.stoneage_character_npc_spawn_qualification import inventory
from tools.stoneage_character_npc_nonfixed_frontier import run as frontier

def digest(raw):return sha256(raw).hexdigest()

def template_shape(entries):
    fields=dict(entries)
    fs=fields.get(b"functionset")
    role=fs.decode("ascii","replace") if fs else None
    callbacks={k.decode("ascii"):digest(v) for k,v in entries if k in DIRECT_FUNC_KEYS and v}
    return dict(functionset=role,functionset_status="MISSING" if fs is None else "EMPTY" if not fs else "EXPLICIT",
                direct_callback_hashes=callbacks,template_name_present=bool(fields.get(b"name")),
                template_graphic_numeric=int(fields[b"graphicname"]) if fields.get(b"graphicname",b"").isdigit() else None,
                parsed_fields_sha256=digest(json.dumps([[k.hex(),v.hex()] for k,v in entries],
                    separators=(",",":")).encode()))

def classification(variants):
    if not variants:return "NO_MAGIC_TEMPLATE"
    if len(variants)==1:
        return "EMPTY_ROLE_WITH_DIRECT_CALLBACK" if not variants[0]["functionset"] and variants[0]["direct_callback_hashes"] else "EMPTY_ROLE_WITHOUT_DIRECT_CALLBACK" if not variants[0]["functionset"] else "UNIQUE_EXPLICIT_ROLE"
    if len({v["parsed_fields_sha256"] for v in variants})==1:return "DUPLICATE_IDENTICAL_PARSED_FIELDS"
    if len({v["functionset"] for v in variants})==1:return "DUPLICATE_SAME_ROLE_DIFFERENT_FIELDS"
    return "DUPLICATE_CONFLICTING_ROLE"

def run(npc,spawn):
    proof=pinned(ROOT/"STONEAGE-CHARACTER-NPC-NONFIXED-FRONTIER-CI-20261223.json","8e404c54d69cf7d0991a5c79df423858fad08c24")
    require(proof["run_id"]==51290150841 and proof["job_id"]==158439007881,"accepted frontier receipt")
    report=frontier(spawn);raw=json.dumps(report,sort_keys=True,separators=(",",":")).encode()
    require(len(raw)==proof["result"]["report_bytes"] and digest(raw)==proof["result"]["report_sha256"],"accepted complete frontier report")
    wanted=[r for r in report["rows"] if r["lane"]=="TEMPLATE_ROLE_EVIDENCE"]
    require(len(wanted)==116,"exact template frontier scope")
    npc=Path(npc).resolve();ix=read(next(iter(PINS)));source=indexed(ix["create_rows"])
    actual,kinds=inventory(npc,ix)
    require(len(actual)==2205 and kinds=={"create":187,"template":49},"exact original subtree membership")
    files={r[0]:r for r in ix["source_files"]};templates=defaultdict(list)
    for ref,p in sorted(actual.items()):
        if magic_kind(p)!="template":continue
        for ordinal,entries in enumerate(iter_blocks(p)):
            name=dict(entries).get(b"templatename",b"").lower()
            if not name:continue
            templates[name].append(dict(key=[ref,ordinal],file_sha256=files[ref][2],**template_shape(entries)))
    require(sum(map(len,templates.values()))==131 and sum(len(v)>1 for v in templates.values())==8,"exact magic template extent")
    rows=[];cache={};details={}
    for row in wanted:
        key=tuple(row["key"]);ref,ordinal=key;s=source[key]
        if ref not in cache:cache[ref]=(actual[ref].read_bytes(),list(iter_blocks(actual[ref])))
        raw,blocks=cache[ref];entries=blocks[ordinal]
        require(digest(raw[s[2]:s[3]])==s[4]==row["block_sha256"],"exact create source block")
        tokens=[v.partition(b"|")[0].strip().lower() for k,v in entries if k==b"enemy"]
        require(len(tokens)==1,"exact template token extent")
        token=tokens[0]
        require(token==s[11].encode("ascii").lower(),"exact original template token")
        variants=templates[token]
        require(len(variants)==row["template_variant_count"],"prior variant denominator")
        label=classification(variants);name=token.decode("ascii")
        details[name]=dict(classification=label,variants=variants)
        rows.append(dict(key=list(key),floor=row["floor"],source_role=row["source_role"],
                         graphic=row["graphic"],direction=row["direction"],block_sha256=s[4],
                         template_token=name,variant_count=len(variants),classification=label,issues=row["issues"]))
    require(sum(r["template_token"]=="npcgen_mugon" for r in rows)==86,"silent-template scope")
    return dict(schema="stoneage.character-npc.template-frontier.r1",rows=rows,templates=details,
                source_blocks=116,classification_counts=dict(Counter(r["classification"] for r in rows)),
                source_template_counts=dict(Counter(r["template_token"] for r in rows)),
                native_template_lookup_verified=False,new_runtime_admissions=0,
                combat_enabled=False,quest_unlocked=False,raw_assets_published=False)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("npc","spawn","output"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();result=run(a.npc,a.spawn)
    raw=json.dumps(result,sort_keys=True,separators=(",",":")).encode()
    with a.output.open("xb") as f:f.write(raw)
    print(json.dumps({**{k:v for k,v in result.items() if k!="rows"},"report_bytes":len(raw),
        "report_sha256":digest(raw)},sort_keys=True))
