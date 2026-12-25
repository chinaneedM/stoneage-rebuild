import unittest
from pathlib import Path
from types import SimpleNamespace
from tools.stoneage_map_world_start import raw8_reference_assets

class Raw8DesktopGateTests(unittest.TestCase):
    def args(self,**kwargs):
        names=("npc_raw8_client","npc_raw8_spr_index","npc_raw8_spr","npc_visual_pack","npc_live_reference","npc_fixed_reference","npc_shop_itemset","npc_shop_catalogue","npc_enemy_data","npc_static_direction_report","npc_static_direction_real","npc_static_direction_palette","npc_random_reference_report","npc_random_reference_real","npc_random_reference_palette")
        data=dict.fromkeys(names,None);data.update(kwargs)
        return SimpleNamespace(**data)
    def test_default_unchanged(self):
        self.assertIsNone(raw8_reference_assets(self.args()))
    def test_incomplete_rejected(self):
        with self.assertRaises(ValueError):raw8_reference_assets(self.args(npc_raw8_client=Path("client")))
    def test_complete_only(self):
        a=self.args()
        for name in vars(a):setattr(a,name,True if name in ("npc_live_reference","npc_fixed_reference") else Path(name))
        self.assertEqual(raw8_reference_assets(a),(a.npc_raw8_client,a.npc_raw8_spr_index,a.npc_raw8_spr))
        for name in vars(a):
            old=getattr(a,name);setattr(a,name,None)
            with self.assertRaises(ValueError):raw8_reference_assets(a)
            setattr(a,name,old)
