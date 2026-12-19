from unittest import TestCase
from tools.stoneage_map_world_combined_expansion_assets import join_records,select_layout

class CombinedExpansionAssetsTests(TestCase):
    def test_exact_common_records_only(self):
        a={1:{"sha":"same","late":False},2:{"sha":"x"}}
        b={1:{"sha":"same","late":False},3:{"sha":"y"}}
        result,shared=join_records(a,b)
        self.assertEqual(set(result),{1,2,3})
        self.assertEqual(shared,{1})
        with self.assertRaisesRegex(ValueError,"cross-pack image identity conflict"):
            join_records(a,{1:{"sha":"same","late":True}})

    def test_147_requires_explicit_variant(self):
        floors={147:["extra","family"],40:["DAT/40"]}
        layouts={"extra":{"floor":147},"family":{"floor":147},"DAT/40":{"floor":40}}
        self.assertEqual(select_layout(floors,layouts,40),"DAT/40")
        self.assertEqual(select_layout(floors,layouts,147,"family"),"family")
        with self.assertRaisesRegex(ValueError,"no default layout"):
            select_layout(floors,layouts,147)
        with self.assertRaisesRegex(ValueError,"explicit layout outside"):
            select_layout(floors,layouts,40,"extra")
