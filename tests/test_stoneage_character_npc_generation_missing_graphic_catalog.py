import unittest
from tools.stoneage_character_npc_generation_missing_graphic_catalog import select,KEYS

class GenerationMissingGraphicTests(unittest.TestCase):
    def fixture(self):
        rows=[dict(key=["a",i],time_status="MISSING",direction=6) for i in range(138)]
        parts=[[dict(r,status="QUALIFIED_TEMPORARY_ADDITION") for r in rows[start:end]]
               for start,end in ((0,54),(54,117),(117,129))]
        parts[0]+=[dict(r,status="SOURCE_CELL_OVERLAP") for r in rows[129:138]]
        for key in sorted(KEYS):
            tiger="tiger" in key[0]
            rows.append(dict(key=list(key),time_status="MISSING",direction=6,birth_rect=[1,2,1,2],
                             graphic=16354 if tiger else 16496,role="WarpMan" if tiger else "ExChangeMan"))
        rows.extend([dict(key=["b",0],time_status="ZERO",direction=4),dict(key=["b",1],time_status="MISSING",direction=8)])
        return rows,parts
    def test_exact_gap(self):
        rows,parts=self.fixture()
        self.assertEqual(len(select(rows,*parts)),8)
    def test_duplicate_admission_and_direction_rejected(self):
        rows,parts=self.fixture()
        parts[1][0]=parts[0][0]
        with self.assertRaises(ValueError):select(rows,*parts)
        rows,parts=self.fixture()
        rows[138]["direction"]=8
        with self.assertRaises(ValueError):select(rows,*parts)
