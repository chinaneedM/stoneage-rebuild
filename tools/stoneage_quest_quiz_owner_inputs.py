"""Compact exact source binding for owner-local quiz runtime inputs.

Original question/answer text stays in owner-local files. This module is
not an activation switch. It supports split existing owner paths without
copying or bundling the historical acceptance reports into a release.
"""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import MappingProxyType
import re

from tools import stoneage_quest_quiz_local_model as model
from tools import stoneage_quest_quiz_local_transaction as tx
from tools import stoneage_quest_quiz_live_bindings as live
from tools import stoneage_quest_quiz_next_question as n
from tools import stoneage_quest_quiz_question_pool as pool
from tools import stoneage_quest_quiz_entry_prerequisite as entry
from tools.stoneage_quest_exchange_audit import require
from tools.stoneage_quest_exchange_probe import digest
from tools.stoneage_quest_exchange_runtime import check_setup, parse_items, INDEX, EXPECTED
from tools.stoneage_map_world_owner_migrate import ordinary
from tools.stoneage_singleplayer_domain import MapPosition
from tools.stoneage_quiz_usage_probe import field

R1_NAME="STONEAGE-QUEST-QUIZ-OWNER-INPUTS-R1.json"
R1_BLOB="11aa313cdc88cbe8b85bbeb40eaafd5ffde94fc7"
NAME="STONEAGE-QUEST-QUIZ-OWNER-INPUTS-R2.json"
BLOB="da9e11904dc9521e2e37126f0b21f7c36d35d5a8"
DIRECTORY="quiz-extension"
QUESTION_NAME="question.txt"
ROOT=Path(__file__).resolve().parents[1]


def manifest():
    from tools.stoneage_private_scene_source_r2 import BUNDLE_SIZE,BUNDLE_SHA
    doc=n._load(NAME,BLOB)
    sites=doc["sites"]
    require(doc["schema"]=="stoneage.quest.quiz.owner_inputs.r2"
            and re.fullmatch(r"[0-9a-f]{64}",doc["carrier"]["sha256"]) is not None
            and doc["carrier"]=={"bytes":BUNDLE_SIZE,"sha256":BUNDLE_SHA}
            and tuple(doc["pins"]["question"])==pool.QUESTION
            and tuple(doc["pins"]["setup"])==EXPECTED["setup.cf"]
            and tuple(doc["pins"]["itemset"])==EXPECTED["data/itemset.txt"]
            and doc["question_member"]=="gmsv/data/question.txt"
            and doc["loaded_rows"]==149 and doc["short_rows"]==[8]
            and len(sites)==len({r["floor"] for r in sites})==22
            and len({tuple(r["create_key"]) for r in sites})==22
            and sum(r["count"] for r in sites)==199
            and len(doc["items"])==4 and {r["id"] for r in doc["items"]}==set(tx.ITEM_IDS)
            and all(r["create_key"][0]==doc["pins"]["create"]["path"] for r in sites),
            "different compact source scope")
    return doc


def read_exact(path,pin):
    path=Path(path).absolute()
    for parent in reversed(path.parents):
        ordinary(parent)
    ordinary(path)
    require(path.is_file(),"private original file required")
    raw=path.read_bytes()
    require((len(raw),sha256(raw).hexdigest())==tuple(pin),"private original identity mismatch")
    return raw


def child(root,name):
    root=Path(root).absolute()
    candidate=root/name
    require(not Path(name).is_absolute() and ".." not in Path(name).parts
            and candidate.resolve().is_relative_to(root.resolve()),"private NPC input escaped root")
    return candidate


def setup_check(raw):
    check_setup(raw)
    rows=[line.partition(b"=")[2].strip() for original in raw.splitlines()
          if (line:=original.split(b"#",1)[0].strip()).partition(b"=")[0].strip().lower()==b"quizfile"]
    require(len(rows)==1 and rows[0] in (b"data/question.txt",b"./data/question.txt"),
            "different configured quiz table")


def load_private(setup,npc_dir,itemset,question):
    """Read only exact private files; no whole preservation tree required."""
    doc=manifest()
    pins=doc["pins"]
    setup_check(read_exact(setup,pins["setup"]))
    questions,short=pool.projection(read_exact(question,pins["question"]))
    require(len(questions)==doc["loaded_rows"] and short==doc["short_rows"],
            "different loaded question population")
    meta=[r[0] for r in questions]
    create=read_exact(child(npc_dir,pins["create"]["path"]),pins["create"]["pin"])
    rules,sites,sources=[],{},{}
    for row in doc["sites"]:
        f,x,y=row["floor"],*row["site"]
        begin,end,block_sha=row["create_slice"]
        require(0<=begin<end<=len(create) and sha256(create[begin:end]).hexdigest()==block_sha,
                "different private CREATE block")
        raw=read_exact(child(npc_dir,row["argument"]),row["argument_pin"])
        script=model._merged(raw)
        fields=tuple(field(script,k) for k in (b"Type",b"Answer",b"Level"))
        require(all(isinstance(v,bytes) and re.fullmatch(rb"-?[0-9]+",v) for v in fields),
                "different compact quiz masks")
        masks=tuple(map(int,fields))
        eligible=tuple(pool.expected_pool(meta,masks))
        require(list(masks)==row["masks"] and len(eligible)==row["eligible"]
                and digest(list(eligible))==row["indices_sha256"]
                and field(script,b"EntryItem")==f'{row["entry_item"]}*1'.encode()
                and field(script,b"Quiznum")==str(row["count"]).encode()
                and field(script,b"EntryStone") is None,"different compact quiz inputs")
        border=entry.pairs(field(script,b"Border"))
        require(len(border)==2 and border[0][0]==row["threshold"] and border[1][0]==0,
                "different compact border")
        warp=field(script,b"Warp")
        warps=() if warp is None else tuple((score,*map(int,value.split(b".")))
                                            for score,value in entry.pairs(warp))
        require([list(g) for g in warps]==row["warps"],"different compact warp")
        reward=field(script,b"GetItem")
        rewards=() if reward is None else entry.pairs(reward)
        require(len(rewards)<=1,"different compact reward population")
        reward_pair=(rewards[0][0],int(rewards[0][1])) if rewards else None
        require((list(reward_pair) if reward_pair else None)==row["reward"],
                "different compact reward")
        digest_arg=row["argument_pin"][1]
        rules.append(model.Rule(f,digest_arg,row["count"],row["entry_item"],eligible,border,
                                reward_pair,warps))
        sites[f]=tx.Site(f,x,y,digest_arg)
        sources[f]=dict(key=tuple(row["create_key"]),position=MapPosition(f,x,y),
                        graphic=row["graphic"],source_sha256=digest_arg,create_sha256=block_sha,
                        warps=tuple(tuple(g[1:]) for g in warps))
    items,count=parse_items(read_exact(itemset,pins["itemset"]))
    require(count==len(items)==13252,"different compact itemset population")
    views={}
    for r in doc["items"]:
        item=r["id"]
        _,_,body,cells=items[item]
        require(sha256(body).hexdigest()==r["sha256"]
                and not any(cells[INDEX[k]] for k in ("initfunc","upinums","campile")),
                "different compact item row")
        nums={k:int(cells[INDEX[k]]) for k in ("id","imagenumber","type","level")
              if cells[INDEX[k]].isdigit()}
        require(nums==dict(id=item,imagenumber=r["image_alias"],type=r["raw_type"],
                           level=r["raw_level"]),"different compact item fields")
        name=cells[INDEX["name"]].decode("cp950","strict").strip()
        require(bool(name),"missing compact item name")
        views[item]=dict(name=name,image_alias=nums["imagenumber"],raw_type=nums["type"],
                         raw_level=nums["level"],source_row_sha256=r["sha256"])
    return tx.Controller(model.Book(questions,rules),sites,views),MappingProxyType(sources)


def validate_question_dir(directory,pin):
    directory=Path(directory)
    ordinary(directory)
    require(directory.is_dir() and {p.name for p in directory.iterdir()}=={QUESTION_NAME},
            "unexpected private quiz extension inventory")
    path=directory/QUESTION_NAME
    read_exact(path,pin)
    return path


def _install_one(root,carrier,seven,pin,member):
    """One staged exact file; caller qualifies actual carrier separately."""
    from tools.stoneage_map_world_portable_npc import archive_members, extract_exact
    root=Path(root).resolve(strict=True)
    target=root/DIRECTORY
    if target.exists() or target.is_symlink():
        validate_question_dir(target,pin)
        return False
    lock=root/".quiz-install-lock"
    lock.mkdir()
    try:
        if target.exists() or target.is_symlink():
            validate_question_dir(target,pin)
            return False
        rows=archive_members(seven,carrier)
        with TemporaryDirectory(prefix=".quiz-stage-",dir=root) as tmp:
            stage=Path(tmp)/DIRECTORY
            stage.mkdir()
            extract_exact(seven,carrier,rows,"/"+member,pin,stage/QUESTION_NAME)
            validate_question_dir(stage,pin)
            require(not target.exists() and not target.is_symlink(),"existing quiz extension not overwritten")
            stage.rename(target)
            try:
                validate_question_dir(target,pin)
            except BaseException:
                target.rename(stage)
                raise
        return True
    finally:
        lock.rmdir()


def install_question(bundle,extractor=None):
    """Opt-in owner-local extraction, no download or original program launch."""
    from tools.stoneage_map_world_bundle import resolve_bundle
    from tools.stoneage_map_world_expansion_owner_layout import resolve_expansion_bundle
    from tools.stoneage_map_world_portable_npc import find_extractor
    from tools.stoneage_private_scene_source_r2 import qualify_carrier
    ordinary(Path(bundle))
    root=Path(bundle).resolve(strict=True)
    require(root!=ROOT and ROOT not in root.parents,"private quiz output must be outside source repository")
    doc=manifest()
    pins=doc["pins"]
    paths=resolve_bundle(root)
    setup_check(read_exact(paths["setup"],pins["setup"]))
    if (root/DIRECTORY).exists() or (root/DIRECTORY).is_symlink():
        validate_question_dir(root/DIRECTORY,pins["question"])
        return dict(installed=False,verified=True,save_modified=False,raw_published=False)
    carrier=resolve_expansion_bundle(root)["expansion_carrier"]
    require(qualify_carrier(carrier)==doc["carrier"],"different owner preservation carrier")
    seven=Path(extractor) if extractor is not None else find_extractor()
    ordinary(seven)
    installed=_install_one(root,carrier,seven,tuple(pins["question"]),doc["question_member"])
    return dict(installed=installed,verified=True,save_modified=False,raw_published=False)


def owner_paths(bundle):
    from tools.stoneage_map_world_bundle import resolve_bundle
    from tools.stoneage_map_world_portable_npc import extension_paths
    root=Path(bundle).resolve(strict=True)
    paths=resolve_bundle(root)
    extension=extension_paths(root)
    question=validate_question_dir(root/DIRECTORY,manifest()["pins"]["question"])
    return dict(setup=paths["setup"],npc_dir=paths["npc_dir"],
                itemset=extension["npc_shop_itemset"],question=question)


def historical_projection(receipt):
    """Prove the corrected input differs from R1 only at the carrier typo/schema.

    Research replay only; the owner runtime reads just the corrected file.
    Never accept a truncated or otherwise altered hash as a carrier identity.
    """
    old=n._load(R1_NAME,R1_BLOB)
    current=manifest()
    require(old["schema"]=="stoneage.quest.quiz.owner_inputs.r1"
            and old["carrier"]=={"bytes":current["carrier"]["bytes"],
                                "sha256":current["carrier"]["sha256"]+"f"}
            and current==dict(old,schema="stoneage.quest.quiz.owner_inputs.r2",
                             carrier=current["carrier"]),
            "different compact manifest correction")
    require(receipt["compact_blob"]==BLOB and receipt["manifest_bytes"]==22107,
            "different corrected compact receipt")
    return dict(receipt,compact_blob=R1_BLOB,manifest_bytes=22108)


def private_check(root):
    """Compare compact split-path binding with the accepted full source path."""
    root=Path(root).resolve()
    old=tx.private_controller(root)
    old_sources=live.source_sites(root)
    compact,sources=load_private(root/"setup.cf",root/"data/npc",root/"data/itemset.txt",
                                 root/"data/question.txt")
    require(compact._book._questions==old._book._questions
            and dict(compact._book.rules)==dict(old._book.rules)
            and dict(compact._sites)==dict(old._sites)
            and dict(compact._views)==dict(old._views)
            and dict(sources)==dict(old_sources),"compact private binding differs from full evidence")
    return dict(verified=True,configurations=len(sources),loaded_rows=len(compact._book._questions),
                items=len(compact._views),manifest_bytes=(ROOT/"research/recovered"/NAME).stat().st_size,
                compact_blob=BLOB,production_handler_enabled=False,actual_install=False,
                raw_published=False,save_modified=False)


def main(argv=None):
    """Explicit owner-local resource command; does not enable a handler."""
    import argparse
    import json
    from tools.stoneage_map_world_bundle import default_bundle
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle",type=Path,default=default_bundle())
    parser.add_argument("--extractor",type=Path)
    parser.add_argument("--install",action="store_true",
                        help="install the exact original question table from the owner carrier")
    args=parser.parse_args(argv)
    if args.bundle is None:
        parser.error("specify --bundle")
    if args.install:
        receipt=install_question(args.bundle,args.extractor)
    else:
        paths=owner_paths(args.bundle)
        controller,sources=load_private(**paths)
        receipt=dict(verified=True,configurations=len(sources),
                     loaded_rows=len(controller._book._questions),items=len(controller._views),
                     installed=False,save_modified=False,raw_published=False)
    print(json.dumps(receipt,sort_keys=True))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
