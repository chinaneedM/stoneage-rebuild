import unittest
from types import SimpleNamespace
from tools.stoneage_character_npc_spawn_qualification import inspect_spawn,source_direction

class SpawnQualificationTests(unittest.TestCase):
    def test_original_cp950_direction_whitespace_not_comments(self):
        self.assertEqual(source_direction({b"dir":b"4\xa1@"}),4)
        for raw in (b"6\xac\xdd\xaaO",b"4 comment",b"\xa6\x68",b"\xff",b""):
            self.assertIsNone(source_direction({b"dir":raw}))
        self.assertIsNone(source_direction({b"direction":b"4"}))
        self.assertEqual(source_direction({b"dir":b"46"}),46)

    def test_fixed_position_and_ambiguity(self):
        fields={b"borncorner":b"2,3,2,3",b"createnum":b"1",b"time":b"0",
                b"dir":b"4",b"graphicname":b"16207",b"name":b"fixture"}
        definition=SimpleNamespace(width=10,height=10)
        args=(definition,"TownPeople",[("template",0,b"TownPeople")],1)
        self.assertEqual(inspect_spawn(fields,*args),((2,3,2,3),[]))
        for patch,issue in (({b"borncenter":b"4,4,1,1"},"BIRTH_FIELDS_DISAGREE"),
                            ({b"borncorner":b"2,3,4,5"},"RANDOM_BIRTH_REGION"),
                            ({b"borncorner":b"11,3,11,3"},"BIRTH_OUTSIDE_CANONICAL_MAP"),
                            ({b"createnum":b"2"},"POPULATION_CAP_NOT_ONE"),
                            ({b"time":b"-1"},"RESPAWN_UNRESOLVED_OR_DISABLED"),
                            ({b"dir":b"9"},"DIRECTION_UNRESOLVED")):
            self.assertIn(issue,inspect_spawn(dict(fields,**{})|patch,*args)[1])
        missing=dict(fields);del missing[b"dir"];missing[b"direction"]=b"4"
        self.assertIn("DIRECTION_UNRESOLVED",inspect_spawn(missing,*args)[1])
        self.assertIn("CLASSIC_WARP_SEPARATE",inspect_spawn(fields,definition,"Warp",args[2],1)[1])
        self.assertIn("TEMPLATE_VARIANT_UNRESOLVED",inspect_spawn(fields,definition,"TownPeople",args[2]*2,1)[1])
if __name__=="__main__":unittest.main()
