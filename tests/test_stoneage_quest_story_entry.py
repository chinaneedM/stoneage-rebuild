"""Exact source-metadata joins only: no native/runtime or official deployment claim."""
import hashlib
import json
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
REC="research/recovered/"
INDEX=REC+"STONEAGE-QUEST-STORY-ENTRY-COURIER-BINDINGS-20261225.json"

class QuestEntry(unittest.TestCase):
    def test_exact_sources_and_courier_projection(self):
        idx=json.loads((ROOT/INDEX).read_bytes())
        self.assertEqual(idx["status"],"SOURCE_METADATA_REFERENCE_ONLY")
        self.assertTrue(all(v is False for v in idx["negative_boundaries"].values()))
        src={}
        for path,oid in idx["source_blobs"].items():
            raw=(ROOT/path).read_bytes()
            self.assertEqual(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest(),oid)
            src[path]=json.loads(raw)
        base=src[REC+"STONEAGE-QUEST06-FOUR-VILLAGE-MAMMOTH-COURIER-SOURCE-R1.json"]
        hints=src[REC+"STONEAGE-QUEST06-R2-ORIGINAL-COURIER-ITEM-HINT-GRAPH-R1.json"]
        audit=src[REC+"STONEAGE-QUEST32-MODULE-DEDUPE-AUDIT-R1.json"]["derived"]
        self.assertEqual(idx["source_carrier"],base["carrier"]["source_era_label"])
        self.assertEqual(idx["census"],dict(source_scripts=audit["catalogue_scripts"],source_event_sections=audit["catalogue_event_TYPE_sections"],prior_selected_paths=audit["matched_catalogue_paths"],prior_unselected_paths=audit["catalogue_not_selected"]))
        expected=[]
        for row in base["source_village_scripts"]:
            pointer=row["original_source_script_file"]; sha=row["original_source_script_sha256"]
            placements=[dict(floor=p["source_floor_id"],borncenter=p["original_borncenter"],graphic=p["source_original_graphicname"],create_ordinal=p["original_CREATE_block_ordinal"]) for p in base["source_CREATEs"] if p["source_original_script_pointer"]==pointer and p["source_original_script_sha256"]==sha]
            self.assertEqual(len(placements),2)
            expected.append(dict(script=pointer,sha256=sha,placements=placements,source_stage_literals=row["source_quest_stages"]))
        self.assertEqual(idx["scripts"],expected)
        self.assertEqual(len(expected),4)
        self.assertEqual(sum(len(r["source_stage_literals"]) for r in expected),12)
        self.assertEqual(idx["candidate_links"],hints["derived_candidate_script_pairs"])
        self.assertEqual(len(idx["candidate_links"]),4)
        cross=idx["npc_source_crosswalk"]
        raw=(ROOT/cross["source_path"]).read_bytes()
        self.assertEqual(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest(),cross["source_blob"])
        npc=json.loads(raw)
        self.assertEqual(cross["source_scope"],npc["source_scope"])
        self.assertEqual(npc["original_rar_sha256"],base["carrier"]["mixed25_preserved_original_RAR_sha256"])
        expected_cross=[]
        for script in expected:
            for p in script["placements"]:
                rows=[r for r in npc["create_rows"] if r[0]=="sa60/newbie/newbie2.create" and r[1]==p["create_ordinal"] and r[5]==p["floor"] and r[6]==p["graphic"] and any(ref[0]==script["script"] and ref[2]==script["sha256"] for ref in r[15])]
                self.assertEqual(len(rows),1)
                r=rows[0]
                expected_cross.append(dict(create_path=r[0],ordinal=r[1],block_sha256=r[4],floor=r[5],graphic=r[6],script=script["script"],script_sha256=script["sha256"],template=r[11],template_candidates=r[13],npc_index_borncenter=r[8],quest_source_borncenter=p["borncenter"],live_binding_verified=False))
        self.assertEqual(cross["rows"],expected_cross)
        self.assertEqual(cross["matched_source_placements"],len(expected_cross))
        self.assertEqual(len(expected_cross),8)
        # Same item literal is a candidate link, not an executed transaction.
        self.assertFalse(hints["summary"]["original_NPC_trigger_and_action_executed"])
        self.assertFalse(base["bounds"]["reward_gold_exp_or_item_loss_at_runtime_verified"])

if __name__=="__main__":
    unittest.main()
