"""Explicit owner-local quiz candidate, not a default or release receipt.

Only two numeric evidence files are required by the quiz runtime. Exact
private source inputs are owner-local. No migration, default activation,
original random source, proprietary text distribution or user save test.
"""
from hashlib import sha1,sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import json
import os
import secrets
import sys

from tools import stoneage_quest_quiz_owner_inputs as owner
from tools import stoneage_quest_quiz_world_transaction as world
from tools import stoneage_quest_quiz_desktop as desktop
from tools.stoneage_quest_exchange_audit import require

ROOT=Path(__file__).resolve().parents[1]
REC="research/recovered"
PINS={f"{REC}/{owner.NAME}":owner.BLOB,f"{REC}/{world.LIVE_ARCHIVE}":world.LIVE_BLOB}


def metadata_manifest(root=ROOT):
    result={}
    for name,blob in PINS.items():
        raw=(Path(root)/name).read_bytes()
        require(sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==blob,
                "different quiz portable metadata")
        result[name]=dict(bytes=len(raw),sha256=sha256(raw).hexdigest())
    return result


def source_preflight():
    rows=metadata_manifest()
    m=owner.manifest()
    live=world.accepted_live()
    require(len(rows)==2 and len(m["sites"])==live["qualified_contacts"]==22
            and live["target_requests"]==36 and m["loaded_rows"]==149
            and len(m["items"])==4,"different quiz portable scope")
    return dict(metadata_files=len(rows),metadata_bytes=sum(v["bytes"] for v in rows.values()),
                configurations=22,loaded_rows=149,items=4,targets=36,
                private_resources_loaded=False,gameplay_verified=False)


def owner_start_args(bundle):
    from tools.stoneage_quest_portable_metadata import owner_start_args as combined
    source_preflight()
    paths=owner.owner_paths(bundle)
    args=combined(bundle)
    require("--quest-exchange-runtime" in args and "--npc-raw8-client" in args
            and not set(args)&{"--quiz-question","--saves"},
            "different combined owner entry")
    return [*args,"--quiz-question",str(paths["question"])]


def bind(facade,pack,setup,npc_dir,itemset,question,*,source=None):
    """Explicit private binding; live geometry/occupancy rechecked per command."""
    source_preflight()
    require(pack is not None and getattr(pack,"quest_quiz_desktop",None) is None
            and pack.live_gate.registry_provider() is facade.coordinator.occupancy_registry,
            "different quiz desktop owner")
    base,sources=owner.load_private(setup,npc_dir,itemset,question)
    receipt=world.accepted_live()
    a=world.WorldController(facade,pack,base._book,base._sites,base._views,sources,receipt)
    require(len(a.admitted_floors)==22,"different accepted candidate scope")
    for spec in sources.values():
        key=spec["key"]
        rows=[r for r in pack.rows if tuple(r["key"])==key]
        gate=pack.live_gate
        require(len(rows)==1 and world.bindings.visual_service_identity(
                    rows[0],pack.services.get(key),spec)
                and key not in gate.shared_appearances
                and int(key in gate.seeds)+int(key in gate.additions)==1,
                "different current visual/function source binding")
    b=desktop.DesktopBinding(a,desktop.starts(npc_dir),
                             source if source is not None else lambda:secrets.randbelow(1<<31))
    pack.quest_quiz_desktop=b
    return b


def isolated_save_selftest():
    from tools.stoneage_map_world_start import (configure_expansion,quiz_saves,quest_exchange_saves,
        default_saves,expansion_saves,fixed_npc_saves,full_npc_saves,quest_courier_saves)
    from unittest.mock import patch
    with TemporaryDirectory(prefix="stoneage-quiz-layout-") as tmp,patch.dict(os.environ,{"LOCALAPPDATA":tmp}):
        root=Path(tmp)
        files=[root/n for n in ("carrier.rar","first.zip","residual.zip","question.txt")]
        for p in files:p.write_bytes(b"layout fixture only")
        old=(default_saves(),expansion_saves(),fixed_npc_saves(),full_npc_saves(),
             quest_courier_saves(),quest_exchange_saves())
        for p in old:
            p.mkdir(parents=True);(p/"preserve.fixture").write_bytes(b"unchanged")
        opts=dict(expansion_1067=True,expansion_carrier=files[0],expansion_first=files[1],
            expansion_residual=files[2],npc_fixed_reference=True,npc_live_reference=True,
            npc_raw8_client=root,quest_reference=root/"index",quest_runtime=True,
            quest_exchange_runtime=True,priority_ingress=None,saves=None,quiz_question=files[3])
        a=SimpleNamespace(**opts)
        require(configure_expansion(a) and a.saves==quiz_saves() and a.saves not in old
                and not a.saves.exists(),"different quiz save isolation")
        for change in (dict(quest_runtime=False),dict(quest_exchange_runtime=False),
                       dict(npc_live_reference=False),dict(npc_fixed_reference=False),
                       dict(npc_raw8_client=None),dict(saves=old[-1]),
                       dict(expansion_1067=False),dict(quiz_question=root/"missing")):
            try:configure_expansion(SimpleNamespace(**dict(opts,**change)))
            except ValueError:pass
            else:raise ValueError("unsafe quiz start accepted")
        b=SimpleNamespace(**dict(opts,quiz_question=None))
        require(configure_expansion(b) and b.saves==quest_exchange_saves(),"ordinary combined path changed")
        require(all((p/"preserve.fixture").read_bytes()==b"unchanged" for p in old),"previous save changed")
    return True


def frozen_selftest(receipt):
    require(getattr(sys,"frozen",False),"frozen executable required")
    result=dict(source_preflight(),frozen=True,quiz_save_isolated=isolated_save_selftest(),
                owner_install_verified=False,actual_windows_private_gameplay=False)
    Path(receipt).write_text(json.dumps(result,sort_keys=True),encoding="utf-8")


def private_install_check(carrier,npc,setup,itemset):
    """Use accepted original RAR/7z with disposable layout, never user saves."""
    from tools.stoneage_map_world_bundle import REQUIRED_DIRS,REQUIRED_FILES,COMBINED_FILES
    from tools.stoneage_map_world_expansion_owner_layout import EXPANSION_FILES
    from tools.stoneage_map_world_portable_npc import find_extractor
    from tools.stoneage_private_scene_source_r2 import qualify_carrier
    from shutil import copyfile
    carrier=Path(carrier).resolve(strict=True)
    m=owner.manifest()
    require(qualify_carrier(carrier)==m["carrier"],"different original carrier")
    with TemporaryDirectory(prefix="stoneage-quiz-install-",dir=carrier.parent) as folder:
        root=Path(folder)
        for rel in REQUIRED_DIRS.values():(root/rel).mkdir(parents=True)
        for key,rel in (REQUIRED_FILES|COMBINED_FILES).items():
            p=root/rel;p.parent.mkdir(parents=True,exist_ok=True)
            if key=="setup":copyfile(setup,p)
            else:p.write_bytes(b"layout fixture only")
        expansion=root/"expansion";expansion.mkdir()
        os.link(carrier,expansion/EXPANSION_FILES["expansion_carrier"])
        for key in ("expansion_first","expansion_residual"):
            (expansion/EXPANSION_FILES[key]).write_bytes(b"layout fixture only")
        marker=root/"preserve.save.fixture";marker.write_bytes(b"unchanged")
        seven=find_extractor()
        before=owner.install_question(root,seven)
        after=owner.install_question(root,seven)
        require(before==dict(installed=True,verified=True,save_modified=False,raw_published=False)
                and after==dict(installed=False,verified=True,save_modified=False,raw_published=False),
                "different real table installation")
        question=owner.validate_question_dir(root/owner.DIRECTORY,m["pins"]["question"])
        b,sources=owner.load_private(setup,npc,itemset,question)
        require(len(sources)==22 and len(b._book._questions)==149 and len(b._views)==4,
                "installed original question binding incomplete")
        raw=question.read_bytes()
        question.write_bytes(raw+b"fixture")
        try:owner.install_question(root,seven)
        except ValueError:pass
        else:raise ValueError("tampered installed table accepted")
        require(question.read_bytes()==raw+b"fixture" and marker.read_bytes()==b"unchanged"
                and not (root/".quiz-install-lock").exists() and qualify_carrier(carrier)==m["carrier"],
                "installer overwrote prior input or changed save")
    return dict(verified=True,actual_extraction=True,exact_bytes=m["pins"]["question"][0],
                reused=True,tampered_refused=True,configurations=22,loaded_rows=149,items=4,
                layout_fixture=True,owner_pc_verified=False,player_save_modified=False,raw_published=False)


def main(argv=None):
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("carrier","npc","setup","itemset"):p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args(argv)
    print(json.dumps({"quiz_private_install":private_install_check(a.carrier,a.npc,a.setup,a.itemset)},
                     sort_keys=True),flush=True)


if __name__=="__main__":main()
