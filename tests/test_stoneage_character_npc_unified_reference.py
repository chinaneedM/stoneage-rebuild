import unittest
from tools.stoneage_character_npc_unified_reference import COUNTS,coverage,enemy_tag

class UnifiedReferenceTests(unittest.TestCase):
    def test_disjoint_complete_partition(self):
        admitted=set(range(1742));texts=set(range(511))|{1800,1801}
        groups={};start=511
        for name,n in COUNTS.items():
            groups[name]=set(range(start,start+n));start+=n
        self.assertEqual(coverage(admitted,texts,groups,full=True),
            dict(admitted=1742,text=511,functions=1170,interactive=1681,visual_only=61))
        direct=set(range(start,start+34))
        self.assertEqual(coverage(admitted,texts|direct,groups,full=True,direct_count=34),
            dict(admitted=1742,text=545,functions=1170,interactive=1715,visual_only=27))
        with self.assertRaises(ValueError):coverage(admitted,texts|direct,groups,full=True)
        extra=set(range(1742,1767))
        extended={**groups,"services":groups["services"]|extra}
        self.assertEqual(coverage(admitted|extra,texts|direct,extended,full=True,direct_count=34,additional_roles=25),
            dict(admitted=1767,text=545,functions=1195,interactive=1740,visual_only=27))
        with self.assertRaises(ValueError):coverage(admitted|extra,texts|direct,extended,full=True,direct_count=34)
        villages={1767,1768}
        self.assertEqual(coverage(admitted|extra|villages,texts|direct|villages,extended,
            full=True,direct_count=34,additional_roles=25,reused_villages=2),
            dict(admitted=1769,text=547,functions=1195,interactive=1742,visual_only=27))
        with self.assertRaises(ValueError):coverage(admitted|extra|villages,texts|direct,extended,
            full=True,direct_count=34,additional_roles=25,reused_villages=2)
        generated=set(range(1900,1954))
        self.assertEqual(coverage(admitted|extra|villages|generated,texts|direct|villages,extended,
            full=True,direct_count=34,additional_roles=25,reused_villages=2,generation_visuals=54),
            dict(admitted=1823,text=547,functions=1195,interactive=1742,visual_only=81))
        with self.assertRaises(ValueError):coverage(admitted|extra|villages|generated,texts|direct|villages,extended,
            full=True,direct_count=34,additional_roles=25,reused_villages=2)
        generation_texts=set(range(1900,1909))
        self.assertEqual(coverage(admitted|extra|villages|generated,texts|direct|villages|generation_texts,extended,
            full=True,direct_count=34,additional_roles=25,reused_villages=2,generation_visuals=54,generation_texts=9),
            dict(admitted=1823,text=556,functions=1195,interactive=1751,visual_only=72))
        with self.assertRaises(ValueError):coverage(admitted|extra|villages|generated,texts|direct|villages,extended,
            full=True,direct_count=34,additional_roles=25,reused_villages=2,generation_visuals=54,generation_texts=9)
        expanded_generated=generated|set(range(2000,2063))
        self.assertEqual(coverage(admitted|extra|villages|expanded_generated,texts|direct|villages|generation_texts,extended,
            full=True,direct_count=34,additional_roles=25,reused_villages=2,generation_visuals=117,generation_texts=9),
            dict(admitted=1886,text=556,functions=1195,interactive=1751,visual_only=135))
        expanded_texts=generation_texts|set(range(2000,2031))
        self.assertEqual(coverage(admitted|extra|villages|expanded_generated,texts|direct|villages|expanded_texts,extended,
            full=True,direct_count=34,additional_roles=25,reused_villages=2,generation_visuals=117,generation_texts=40),
            dict(admitted=1886,text=587,functions=1195,interactive=1782,visual_only=104))
        added={**extended,"exchanges":extended["exchanges"]|set(range(2031,2063))|set(range(1909,1915)),
               "warps":extended["warps"]|set(range(1915,1920)),
               "enemies":extended["enemies"]|set(range(1920,1947))}
        self.assertEqual(coverage(admitted|extra|villages|expanded_generated,texts|direct|villages|expanded_texts,added,
            full=True,direct_count=34,additional_roles=25,reused_villages=2,generation_visuals=117,generation_texts=40,generation_functions=True),
            dict(admitted=1886,text=587,functions=1265,interactive=1852,visual_only=34))
        self.assertEqual(coverage(admitted|extra|villages|expanded_generated,texts|direct|villages|expanded_texts,
            {**added,"shops":added["shops"]|{1947,1948,1949},"services":added["services"]|set(range(1950,1954))},
            full=True,direct_count=34,additional_roles=25,reused_villages=2,generation_visuals=117,generation_texts=40,
            generation_functions=True,generation_services=True),
            dict(admitted=1886,text=587,functions=1272,interactive=1859,visual_only=27))
        self.assertEqual(coverage(admitted|extra|villages|expanded_generated|set(range(3000,3086)),texts|direct|villages|expanded_texts,
            {**added,"shops":added["shops"]|{1947,1948,1949},"services":added["services"]|set(range(1950,1954))},
            full=True,direct_count=34,additional_roles=25,reused_villages=2,generation_visuals=117,generation_texts=40,
            generation_functions=True,generation_services=True,template_visuals=86),
            dict(admitted=1972,text=587,functions=1272,interactive=1859,visual_only=113))
        self.assertEqual(coverage(admitted|extra|villages|expanded_generated|set(range(3000,3086)),texts|direct|villages|expanded_texts,
            {**added,"shops":added["shops"]|{1947,1948,1949},"services":added["services"]|set(range(1950,1954))|{3000,3001}},
            full=True,direct_count=34,additional_roles=25,reused_villages=2,generation_visuals=117,generation_texts=40,
            generation_functions=True,generation_services=True,template_visuals=86,template_services=2),
            dict(admitted=1972,text=587,functions=1274,interactive=1861,visual_only=111))
        self.assertEqual(coverage(admitted|extra|villages|expanded_generated|set(range(3000,3127)),texts|direct|villages|expanded_texts,
            {**added,"shops":added["shops"]|{1947,1948,1949},"services":added["services"]|set(range(1950,1954))|{3000,3001}},
            full=True,direct_count=34,additional_roles=25,reused_villages=2,generation_visuals=117,generation_texts=40,
            generation_functions=True,generation_services=True,template_visuals=86,template_services=2,additive_visuals=41),
            dict(admitted=2013,text=587,functions=1274,interactive=1861,visual_only=152))
        self.assertEqual(coverage(admitted|extra|villages|expanded_generated|set(range(3000,3127)),texts|direct|villages|expanded_texts,
            {**added,"shops":added["shops"]|{1947,1948,1949},"services":added["services"]|set(range(1950,1954))|{3000,3001}|set(range(3086,3125))},
            full=True,direct_count=34,additional_roles=25,reused_villages=2,generation_visuals=117,generation_texts=40,
            generation_functions=True,generation_services=True,template_visuals=86,template_services=2,additive_visuals=41,additive_services=39),
            dict(admitted=2013,text=587,functions=1313,interactive=1900,visual_only=113))
        self.assertEqual(coverage(admitted,texts|direct|set(range(start+34,start+40)),groups,full=True,direct_count=34,held_text_previews=6),
            dict(admitted=1742,text=551,functions=1170,interactive=1721,visual_only=21))
        with self.assertRaises(ValueError):coverage(admitted,texts|direct,groups,full=True,direct_count=34,held_text_previews=6)
        groups["enemies"]=set()
        self.assertEqual(coverage(admitted,texts,groups,full=False)["interactive"],1433)
        groups["warps"].remove(next(iter(groups["warps"])))
        groups["warps"].add(0)
        with self.assertRaises(ValueError):coverage(admitted,texts,groups,full=False)
        self.assertNotEqual(enemy_tag(("a",1)),enemy_tag(("a",2)))
if __name__=="__main__":unittest.main()
