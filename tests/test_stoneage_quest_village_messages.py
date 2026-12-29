"""Synthetic private fields and the public five-actor evidence only."""
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import MappingProxyType
import unittest
from unittest.mock import Mock, patch

from tests.test_stoneage_quest_mine_messages import example
from tests.test_stoneage_quest_ticket_walk import FixtureFacade
from tools import stoneage_quest_mine_messages as notes
from tools import stoneage_quest_village_message_evidence as evidence
from tools.stoneage_map_world_desktop import MapWorldDesktop
from tools.stoneage_singleplayer_domain import MapPosition


class VillageSources(unittest.TestCase):
    def test_each_private_pin_agrees_with_its_public_record(self):
        rows=evidence.audit()["rows"]
        for src,row in zip(notes.VILLAGES,rows,strict=True):
            self.assertEqual((src.key,src.site,src.graphic,src.script,src.ordinal,src.line,src.opening,
                              src.section_sha,src.create_pin),
                             (tuple(row["key"]),tuple(row["site"]),row["graphic"],row["script"],row["ordinal"],
                              row["source_line"],row["opening"],row["section_sha256"],
                              (row["create_bytes"],row["create_sha256"])))
            self.assertTrue(0<=src.span[0]<src.span[1]<=row["script_bytes"])
            self.assertEqual(src.parts,9 if src.opening==717 else 1)
        self.assertEqual(len(notes.ALL),7)

    def test_nine_independent_fields_require_exact_labels_and_order(self):
        fields=["NomalWindowMsg"+(str(i) if i else "")+f":合成文字{i}" for i in range(9)]
        def decode(rows):
            piece=("\n".join(["EventNo:-1","TYPE:MESSAGE","EVENT:LV>0",*rows,"EventEnd"])+"\n").encode("cp950")
            src=replace(notes.VILLAGES[1],line=2,span=(0,len(piece)),raw_sha=sha256(piece).hexdigest(),
                        section_sha=sha256(piece.decode("cp950").encode()).hexdigest())
            return notes.decode_note(piece,src)
        note=decode(fields)
        self.assertEqual(note.parts,9)
        self.assertEqual(note.text,"\n\n".join(f"合成文字{i}" for i in range(9)))
        self.assertNotIn("合成",repr(note))
        for changed in (fields[:-1],fields[:1]+fields,fields[-1:]+fields[:-1],fields[:-1]+["GetItem:1"],
                        fields[:-1]+["NomalWindowMsg8:"],fields[:-1]+fields[-2:-1]):
            with self.assertRaises(ValueError):
                decode(changed)

    def test_distinct_actor_bindings_preserve_old_adjacent_access(self):
        pack,reg=example()
        rt=pack.quest_exchange_transactions
        facade=FixtureFacade(Path(self.enterContext(TemporaryDirectory())))
        facade.coordinator.occupancy_registry=reg
        app=object.__new__(MapWorldDesktop)
        app.facade,app.root,app.npc_visuals=facade,object(),pack
        app.ready,app.dirty,app.pose_key,app.status=True,False,"n",Mock()
        app._position_label=lambda:"fixture"
        data={}
        for src in notes.VILLAGES:
            f,x,y=src.site
            key=src.key
            position=MapPosition(f,x,y)
            site=notes.Site(key,"fixture","fixture",f,x,y,src.graphic)
            actor=reg.register_character(object_id=f"example-{f}",position=position,
                                         overable=True,provenance="fixture")
            pack.live_gate.additions[key]=actor
            row=dict(key=key,role="ExChangeMan",indexed=True,floor=f,x=x,y=y,graphic=src.graphic,
                     sections=[dict(number=src.ordinal+1,branch="MESSAGE",source_line=src.line)])
            pack.exchanges[key]=row
            data[key]=notes.Bound(site,notes.exchange._row_signature(row,site),actor,
                                  notes.Note(src.title,src.site,"synthetic",src.parts))
        rt.village_notes=MappingProxyType(data)
        pack.generation_visual_keys=frozenset(data)
        app.npc_visible_keys=set(data)
        for src in notes.VILLAGES:
            f,x,y=src.site
            key=src.key
            app.session=state=replace(facade.new_game(1),player_position=MapPosition(f,x,y+1))
            with patch("tools.stoneage_quest_mine_message_desktop.show_note") as visit, \
                    patch("tools.stoneage_character_npc_exchange_reference.show_exchange") as previous:
                app._open_original_exchange(key)
                self.assertEqual(visit.call_count,1)
                self.assertIs(visit.call_args.args[1],data[key].note)
                previous.assert_not_called()
                reference=visit.call_args.kwargs["reference"]
                reference()
                self.assertEqual(previous.call_count,1)
                original=pack.generation_visual_keys
                pack.generation_visual_keys=original-{key}
                reference()
                self.assertEqual(previous.call_count,1)
                self.assertIsNone(notes.lookup(pack,key,state,{key},reg,"n"))
                pack.generation_visual_keys=original
                app.session=replace(state,world_flags=frozenset({"elsewhere"}))
                app._open_original_exchange(key)
                self.assertEqual(previous.call_count,2)
                self.assertEqual(visit.call_count,1)
                self.assertFalse(app.dirty)
                wrong=replace(state,player_position=MapPosition(f,x,y+2))
                self.assertIsNone(notes.lookup(pack,key,wrong,{key},reg,"n"))
