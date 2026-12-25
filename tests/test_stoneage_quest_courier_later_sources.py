import unittest
from tools.stoneage_quest_courier_later_sources import pinned,ROOT,HABITAT,habitat_candidates,atom_vector,INDEX

class LaterSources(unittest.TestCase):
    def test_exact_pet_habitat_chain(self):
        rows=habitat_candidates(pinned(ROOT,HABITAT))
        self.assertEqual({(x["template"],x["enemy"],x["floor"]) for x in rows},{(13,160,100),(292,398,200)})
    def test_atom_vector_not_recipe(self):
        cols=[b""]*94;cols[INDEX["ingname0"]]=b"atom";cols[INDEX["ingvalue0"]]=b"5"
        self.assertEqual(atom_vector(cols),[(b"atom",5)])
        cols[INDEX["ingvalue0"]]=b"x"
        with self.assertRaises(ValueError):atom_vector(cols)
if __name__=="__main__":unittest.main()
