"""Exact derived quest inputs for the existing code-only Windows executable.

No raw scripts, game binary, private art, player data or arbitrary directory
scan is admitted. Reuse the authoritative pin constants from the existing
courier and exchange readers. The frozen selftest executes those readers
from the packaged metadata without relying on a repository checkout.
"""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from tools.stoneage_quest32_module_audit import REC,SPECS,git_blob
from tools.stoneage_quest_exchange_audit import NPC,REPORTS
from tools.stoneage_character_npc_world_census import PINS as NPC_PINS
from tools.stoneage_character_npc_exchange_reference import CATALOGUE,CATALOGUE_BLOB
from tools.stoneage_quest_exchange_sites import PINS as SITE_PINS
from tools.stoneage_quest_exchange_initialization import PINS as ITEM_PINS
from tools.stoneage_quest_exchange_handoff_sources import SITE_RECEIPT,SITE_BLOB,FIRST_SHARD,FIRST_BLOB
from tools.stoneage_quest_exchange_handoff import NAME as HANDOFF_NAME
from tools.stoneage_quest_exchange_remaining_sources import HANDOFF_BLOB,SHARDS
from tools.stoneage_quest_exchange_remaining import NAME as REMAINING_NAME,BLOB as REMAINING_BLOB
from tools.stoneage_quest_courier_reference import INDEX,PINS as COURIER_PINS,contract
from tools.stoneage_quest_courier_grant import PINS as GRANT_PINS,source_contract
from tools import stoneage_quest_exchange_runtime as exchange

ROOT=Path(__file__).resolve().parents[1]
EXPECTED_FILES=44
EXPECTED_BYTES=7057227


def require(ok,why):
    if not ok:raise ValueError(why)


def metadata_pins():
    from tools import stoneage_quest_exchange_empty_tickets as ticket
    pins={}
    def add(name,blob):
        p=Path(name)
        require(not p.is_absolute() and ".." not in p.parts and p.suffix in (".json",".txt")
                and type(blob) is str and len(blob)==40 and all(c in "0123456789abcdef" for c in blob),
                "invalid derived quest metadata identity")
        key=(REC/p).as_posix()
        require(key not in pins or pins[key]==blob,"conflicting derived quest metadata pin")
        pins[key]=blob
    require({q for q,_,_ in SPECS}==REPORTS.keys(),"different quest report population")
    for q,name,_ in SPECS:
        add(f"STONEAGE-QUEST{q}-{name}-R1.json",REPORTS[q])
    add(CATALOGUE,CATALOGUE_BLOB)
    add(ticket.GATES,ticket.GATES_BLOB)
    add(ticket.tickets.NAME,ticket.tickets.BLOB)
    add(NPC,NPC_PINS[NPC])
    for source in (SITE_PINS,ITEM_PINS,COURIER_PINS,GRANT_PINS):
        for name,blob in source.items():add(name,blob)
    for name,blob in ((SITE_RECEIPT,SITE_BLOB),(FIRST_SHARD,FIRST_BLOB),
                      (HANDOFF_NAME,HANDOFF_BLOB),(REMAINING_NAME,REMAINING_BLOB)):
        add(name,blob)
    for n,blob in SHARDS.items():
        add(f"item-module-01/STONEAGE-ITEM01-ORIGINAL-ITEM-ID-DERIVED-INDEX-{n}-R1.json",blob)
    require(len(pins)==EXPECTED_FILES,"different portable quest metadata population")
    return dict(sorted(pins.items()))


def metadata_manifest(root=ROOT):
    root=Path(root).resolve()
    result={}
    for name,pin in metadata_pins().items():
        p=(root/name).resolve()
        require(p.is_relative_to(root/REC),"derived metadata outside package root")
        raw=p.read_bytes()
        require(git_blob(raw)==pin,"quest metadata blob drift: "+name)
        result[name]=dict(bytes=len(raw),blob=pin)
    require(sum(r["bytes"] for r in result.values())==EXPECTED_BYTES,
            "different portable quest metadata size")
    return result


def metadata_files(root=ROOT):
    return set(metadata_manifest(root))


def source_preflight():
    files=metadata_manifest()
    cases=tuple(exchange.catalogue().values())
    refs,held=contract(ROOT/REC/INDEX)
    grants,held_grants=source_contract()
    require(len(exchange.ticket_issues())==4 and len(cases)==55 and len({(p.script,p.ordinal) for p in cases})==14
            and len({p.site.key for p in cases})==12
            and sum(bool(p.keyword) for p in cases)==6
            and set(n for p in cases for n in (*p.ids,*p.requested))<=exchange.item_sources().keys()
            and len(refs)==len(held)==len(grants)==len(held_grants)==4
            and sum(len(r["stages"]) for r in refs.values())==12,"different source transaction scope")
    return dict(metadata_files=len(files),metadata_bytes=sum(r["bytes"] for r in files.values()),
                exchange_cases=len(cases),exchange_sections=14,exchange_sites=12,keyword_cases=6,
                empty_ticket_issues=4,courier_grants=4,courier_recipients=4,courier_stages=12,
                private_resources_loaded=False,native_callback=False,gameplay_verified=False)


def owner_start_args(bundle):
    # Fail before starting the UI if the code-only source contract is absent.
    source_preflight()
    from tools.stoneage_map_world_npc_reference_materials import full_start_args
    args=full_start_args(bundle)
    require(all(k in args for k in ("--bundle","--expansion-1067","--npc-live-reference","--npc-fixed-reference",
                "--npc-shop-itemset","--npc-shop-catalogue","--npc-enemy-data"))
            and not set(args)&{"--quest-reference","--quest-runtime","--quest-exchange-runtime","--saves"},
            "invalid fixed full NPC start")
    return [*args,"--quest-reference",str(ROOT/REC/INDEX),"--quest-runtime","--quest-exchange-runtime"]


def isolated_save_selftest():
    from tools.stoneage_map_world_start import (configure_expansion,quest_exchange_saves,quest_courier_saves,
                default_saves,expansion_saves,fixed_npc_saves,full_npc_saves)
    with TemporaryDirectory(prefix="stoneage-quest-portable-layout-") as tmp,patch.dict("os.environ",{"LOCALAPPDATA":tmp}):
        root=Path(tmp)
        files=[root/n for n in ("carrier.rar","first.zip","residual.zip")]
        for p in files:p.write_bytes(b"layout fixture only")
        old=(default_saves(),expansion_saves(),fixed_npc_saves(),full_npc_saves(),quest_courier_saves())
        for p in old:
            p.mkdir(parents=True,exist_ok=True);(p/"preserve.fixture").write_bytes(b"unchanged")
        opts=dict(expansion_1067=True,expansion_carrier=files[0],expansion_first=files[1],expansion_residual=files[2],
                  npc_fixed_reference=True,quest_reference=ROOT/REC/INDEX,quest_runtime=True,quest_exchange_runtime=True,
                  priority_ingress=None,saves=None)
        a=SimpleNamespace(**opts)
        require(configure_expansion(a) and a.saves==quest_exchange_saves() and a.saves not in old
                and not a.saves.exists(),"quest combined save isolation")
        for changes in (dict(quest_runtime=False),dict(saves=old[-1]),dict(expansion_1067=False)):
            try:configure_expansion(SimpleNamespace(**dict(opts,**changes)))
            except ValueError:pass
            else:raise ValueError("unsafe quest start accepted")
        require(all((p/"preserve.fixture").read_bytes()==b"unchanged" for p in old),"old saves changed")
    return True


def frozen_selftest(receipt):
    import sys
    require(getattr(sys,"frozen",False),"frozen application required")
    result=dict(source_preflight(),frozen=True,combined_save_isolated=isolated_save_selftest())
    with Path(receipt).open("x",encoding="utf-8") as out:
        json.dump(result,out,sort_keys=True)
    return result
