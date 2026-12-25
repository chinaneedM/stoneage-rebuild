"""Bound additional frozen desktop metadata and full-reference save gate.

Public derived evidence only. Actual original-source runtime acceptance is
a separate gate; this selftest does not load private resources.
"""
import json
from pathlib import Path
from hashlib import sha1
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
from tools.stoneage_map_world_start import configure_expansion,default_saves,expansion_saves,fixed_npc_saves,full_npc_saves
from tools.stoneage_character_npc_visual_layer import require

ROOT=Path(__file__).resolve().parents[1]
PINS={
    "research/recovered/STONEAGE-MAP-WORLD-10202-CONDITIONS-CI-20261222.json":(10500,"8f77e1cb19b485c0a4eec42fa85ac8503bf58ff9"),
    "research/recovered/STONEAGE-MAP-WORLD-10202-RESPONSE-CI-20261222.json":(6323,"2758fb6a5877b9b1a2078755bb64ae51bd452cf4"),
    "research/recovered/STONEAGE-MAP-WORLD-10202-RECHECK-CI-20261222.json":(12125,"fe7274ce130d68800ef4da2c7a27bbb4db697580"),
    "research/recovered/STONEAGE-CHARACTER-NPC-WALK-OBJECT-FLAG-REPLAY-CI-20261223.json":(873,"152680559502c0539c3b39757ab9f27d7393bca2"),
    "research/recovered/STONEAGE-CHARACTER-NPC-FIXED-GAP-CI-20261223.json":(24461,"858984adefb2f066a4adb958f1c6dfd89cb89df5"),
    "research/recovered/STONEAGE-CHARACTER-NPC-FIXED-ROLE-CANDIDATE-CI-20261223.json":(6954,"a5488108993c13a2ab3a804248b2d490e603230e"),
    "research/recovered/STONEAGE-CHARACTER-NPC-GENERATION-INTERACTIONS-CI-20261223.json":(41146,"1cda642e8413ed5d3b0b7a635514aa1827e26ab9"),
    "research/recovered/STONEAGE-CHARACTER-NPC-GENERATION-NEW-INTERACTIONS-CI-20261223.json":(43461,"c8128e0e80fc9fd571d8c73fa942d82c90c710bb"),
    "research/recovered/STONEAGE-CHARACTER-NPC-GENERATION-NEW-VISUAL-CI-20261223.json":(20703,"e4d8d14162cb7f267d5a8520cb50fa66ef696bc4"),
    "research/recovered/STONEAGE-CHARACTER-NPC-GENERATION-REMAINING-SERVICES-CI-20261223.json":(3812,"ed37b1b1309e0a73802ddc46725fd5d13d913817"),
    "research/recovered/STONEAGE-CHARACTER-NPC-GENERATION-REUSE-CI-20261223.json":(40516,"c18392f8b546aafe109137b964a8807af3cfb503"),
    "research/recovered/STONEAGE-CHARACTER-NPC-GENERATION-SOURCE-CI-20261223.json":(152394,"65ea22a70bad6d12b6f57e3d27950962f8ec6076"),
    "research/recovered/STONEAGE-CHARACTER-NPC-HELD-TEXT-SHAPES-CI-20261223.json":(11197,"d2218cb1789c94f3c2db43df36351c8bc9db8b5a"),
    "research/recovered/STONEAGE-CHARACTER-NPC-MULTIPLIER-FEE-SOURCE-CI-20261223.json":(27382,"8c21d228de84e612ffdb3d0851051c6341888244"),
    "research/recovered/STONEAGE-CHARACTER-NPC-POSITION-GAP-CI-20261223.json":(8273,"20b43871b2460ed770f9e8758d1131682e11d99b"),
    "research/recovered/STONEAGE-CHARACTER-NPC-REMAINING-TEXT-CI-20261223.json":(29744,"d26fe50eb6e8ddbc63dedba942b2acf6199b4d41"),
    "research/recovered/STONEAGE-CHARACTER-NPC-RESIDUAL-DIRECTION-CI-20261223.json":(8172,"8b620364d9113dfcd098aee8bcf285a6d0adf518"),
    "research/recovered/STONEAGE-CHARACTER-NPC-TEMPLATE-ADDITIVE-CI-20261223.json":(7160,"4634e978eda12a1813e2e30850fb5490c8f41b9c"),
    "research/recovered/STONEAGE-CHARACTER-NPC-TEMPLATE-FRONTIER-CI-20261223.json":(6740,"caf1b8744c803b6f92081ddaee3753595f51fd94"),
    "research/recovered/STONEAGE-CHARACTER-NPC-TEMPLATE-INIT-FLAGS-CI-20261223.json":(4214,"69290f5e9ff35372e79fa1d77d507078ecf844cf"),
    "research/recovered/STONEAGE-CHARACTER-NPC-TEMPLATE-INTERACTION-SOURCES-CI-20261223.json":(30357,"1bc7f1931f54cbbf20925316d0e55364b17aa057"),
    "research/recovered/STONEAGE-CHARACTER-NPC-TEMPLATE-TYPE-FLAGS-CI-20261223.json":(8305,"6f3f6d80bcfa2ffd741778e7613188140e5eea41"),
    "research/recovered/STONEAGE-CHARACTER-NPC-TRANSPORT-PARAMETER-SHAPES-CI-20261223.json":(27719,"7791269d5049fad3728806fd1c5381062cf49649"),
    "research/recovered/STONEAGE-CHARACTER-NPC-TRANSPORT-PLACEMENT-CI-20261223.json":(6693,"c0a3abf12679e38994e6acc25addb3f684a6a7ef"),
    "research/recovered/STONEAGE-CHARACTER-NPC-TRANSPORT-SOURCE-CI-20261223.json":(18351,"c3c3f1e0cc7e92e23837310d0e87de7de01f4466"),
    "research/recovered/STONEAGE-CHARACTER-NPC-TRANSPORT-VISUAL-CI-20261223.json":(2875,"b791f29670d6fa54edcd558f7c1c991fa5794464"),
    "research/recovered/STONEAGE-CHARACTER-NPC-WALLET117-DOMAIN-CI-20261223.json":(56488,"ddecddb30577619200853aebf2472e2d1cde156f"),
    "research/recovered/STONEAGE-CHARACTER-NPC-NEGATIVE-LEVEL-SOURCE-CI-20261222.json":(95141,"698f549548f0321655504aa9899d4296a7dc42ad"),
    "research/recovered/STONEAGE-MAP-WORLD-10202-ACCESS-SOURCE-CI-20261221.json":(2998,"7ef94a96b83d3f6ab0643e570f3ca5ad652c7ad9"),
    "research/recovered/STONEAGE-MAP-WORLD-ORIGINAL-117-FEE-HANDOFF-CI-20261221.json":(5775,"ae1b04a332ea229131cc60b898858ea4558affc9"),
}

def metadata_files(root=ROOT):
    for n,(size,sha) in PINS.items():
        raw=(Path(root)/n).read_bytes()
        blob=sha1(("blob "+str(len(raw))).encode()+b"\x00"+raw).hexdigest()
        require((len(raw),blob)==(size,sha),"full desktop metadata identity: "+n)
    return set(PINS)

def save_selftest():
    with TemporaryDirectory(prefix="stoneage-full-save-") as tmp,patch.dict("os.environ",{"LOCALAPPDATA":tmp}):
        root=Path(tmp);resources=[root/n for n in ("carrier.rar","first.zip","residual.zip")]
        for p in resources:p.write_bytes(b"layout fixture")
        old=(default_saves(),expansion_saves(),fixed_npc_saves())
        for d in old:
            d.mkdir(parents=True);(d/"private.fixture").write_bytes(b"preserve")
        args=SimpleNamespace(expansion_1067=True,expansion_carrier=resources[0],expansion_first=resources[1],expansion_residual=resources[2],
                             saves=None,priority_ingress=None,npc_fixed_reference=True,npc_raw8_client=root/"original")
        require(configure_expansion(args) and args.saves==full_npc_saves(),"full independent save directory")
        require(not args.saves.exists(),"no save creation during argument selection")
        require(all((d/"private.fixture").read_bytes()==b"preserve" for d in old),"legacy save unchanged")
        for full in (False,True):
            a=SimpleNamespace(expansion_1067=True,expansion_carrier=resources[0],expansion_first=resources[1],expansion_residual=resources[2],
                saves=None,priority_ingress=None,npc_fixed_reference=full,npc_raw8_client=None)
            require(configure_expansion(a) and a.saves==(fixed_npc_saves() if full else expansion_saves()),"legacy directory retained")
        for q in (*old[1:],full_npc_saves()):
            a=SimpleNamespace(expansion_1067=False,expansion_carrier=None,expansion_first=None,expansion_residual=None,saves=q,priority_ingress=None)
            try:configure_expansion(a)
            except ValueError:pass
            else:raise ValueError("formal mode accepted isolated save")
        return True

def frozen_selftest(receipt):
    import sys
    import capstone,unicorn
    require(getattr(sys,"frozen",False),"frozen application required")
    paths=metadata_files();require(save_selftest(),"save isolation")
    from tools.stoneage_map_world_10202_predicate import accepted_cases,accepted_replies,accepted_changes
    from tools.stoneage_character_npc_additive_unified_visual import verify_evidence
    require(all((accepted_cases(),accepted_replies(),accepted_changes(),verify_evidence())),"runtime predicate and collision evidence")
    # Instantiate the two native libraries, but do not execute a client.
    from capstone import Cs,CS_ARCH_X86,CS_MODE_32
    from unicorn import Uc,UC_ARCH_X86,UC_MODE_32
    Cs(CS_ARCH_X86,CS_MODE_32);Uc(UC_ARCH_X86,UC_MODE_32)
    result=dict(frozen=True,additional_derived_metadata_files=len(paths),full_save_isolated=True,
        legacy_save_paths_unchanged=True,capstone_version=capstone.__version__,unicorn_version=unicorn.__version__,
        original_private_inputs_loaded=False,actual_gameplay_verified=False)
    Path(receipt).write_text(json.dumps(result,sort_keys=True),encoding="utf-8")
