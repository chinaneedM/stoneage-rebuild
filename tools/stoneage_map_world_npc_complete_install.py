"""One-command offline owner NPC upgrade; previously verified stages retained.

No network, overwrite, save migration, or original client launch. A failed
stage stops the sequence; the previous complete stage may safely be reused.
"""
import argparse,json
from pathlib import Path
from tools.stoneage_map_world_bundle import default_bundle
from tools.stoneage_map_world_portable_npc import install as legacy_install,INPUT_ARCHIVE
from tools.stoneage_map_world_npc_full_visual_provision import install as visual_install,ARCHIVE as VISUAL_ARCHIVE
from tools.stoneage_map_world_npc_reference_materials import install as material_install,ARCHIVE as MATERIAL_ARCHIVE,full_start_args
from tools.stoneage_map_world_portable_npc import report_input as legacy_report
from tools.stoneage_map_world_npc_full_visual_provision import report_input as visual_report
from tools.stoneage_map_world_npc_reference_materials import report_input as material_report

def install_complete(bundle,inputs=None,extractor=None):
    bundle=Path(bundle).resolve(strict=True);inputs=Path(inputs).resolve(strict=True) if inputs else bundle
    # Validate all derived archives before touching any private directory.
    a=legacy_report(inputs/INPUT_ARCHIVE);b=visual_report(inputs/VISUAL_ARCHIVE);material_report(inputs/MATERIAL_ARCHIVE)
    if not all(a[k]==b[k] for k in set(a)&set(b)):raise ValueError("derived source reports disagree")
    legacy=legacy_install(bundle,inputs=inputs/INPUT_ARCHIVE,extractor=extractor)
    visual=visual_install(bundle,inputs=inputs/VISUAL_ARCHIVE,extractor=extractor)
    materials=material_install(bundle,inputs=inputs/MATERIAL_ARCHIVE,extractor=extractor)
    full_start_args(bundle)
    return dict(legacy=legacy,full_visuals=visual,reference_materials=materials,full_start_args_verified=True,
                actual_gameplay_verified=False,save_modified=False,original_client_launched=False)

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bundle",type=Path,default=default_bundle());p.add_argument("--inputs-dir",type=Path);p.add_argument("--extractor",type=Path)
    a=p.parse_args(argv)
    if a.bundle is None:p.error("specify --bundle")
    print(json.dumps(install_complete(a.bundle,a.inputs_dir,a.extractor),sort_keys=True))
    return 0
if __name__=="__main__":main()
