import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from tools.stoneage_character_npc_missing_graphics_same_carrier_census import IDS,inventory
class CarrierCensusTests(unittest.TestCase):
    def test_exact_namespace_scope(self):
        self.assertEqual(IDS,{1440,13052,16139,16170,16171,16354,16496})
    def test_member_inventory(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);paths=[]
            for n in ("adrn_15.bin","real_15.bin","Palet_1.sap","spradrn_5.bin","spr_4.bin","adrn_16.bin","ignored.txt"):
                p=root/n;p.write_bytes(n.encode());paths.append(p)
            rows=inventory(root,paths[:5])
            self.assertEqual(len(rows),6)
            self.assertEqual(sum(r["primary"] for r in rows),5)
