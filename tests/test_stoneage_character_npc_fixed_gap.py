import unittest
from tools.stoneage_character_npc_fixed_gap import partition

class FixedGapTests(unittest.TestCase):
    def test_no_inferred_admission(self):
        keys=[("source",i) for i in range(6)]
        spawn={"candidates":[dict(source_ref=k[0],ordinal=k[1]) for k in keys]}
        visual=[dict(key=k) for k in keys[:5]]
        statuses=["exact_key_existing_unique","no_existing_key_known_role",
                  "no_existing_key_known_role","no_existing_key_unresolved_role",
                  "exact_key_existing_with_other_occupants"]
        binding={"rows":[[*k,status] for k,status in zip(keys,statuses)]}
        fixed={"added_rows":[list(keys[1])],"held_rows":[[*keys[2],"ACTIVE_WARP_CELL"]]}
        _,_,_,live,gaps=partition(spawn,visual,binding,fixed)
        self.assertEqual(live,{keys[0],keys[1]})
        self.assertEqual(gaps,{keys[2]:"ACTIVE_WARP_CELL",keys[3]:"ROLE_NOT_CLOSED",
                              keys[4]:"EXISTING_CELL_OVERLAP",keys[5]:"GRAPHIC_NOT_QUALIFIED"})
        fixed["added_rows"].append(list(keys[2]))
        with self.assertRaises(ValueError):partition(spawn,visual,binding,fixed)
