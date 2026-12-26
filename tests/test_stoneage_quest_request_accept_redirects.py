from collections import Counter
from copy import deepcopy
import unittest

from tools import stoneage_quest_request_accept_redirects as audit


class AcceptRedirects(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = audit.report()
        cls.paired = audit.paired.collect()
        _,table = audit.paired.index.collect()
        cls.targets = audit.paired._targets(table)
        cls.sites = audit.stations.load_report()

    def test_standard_redirects_keep_each_source_identity(self):
        actual = self.doc["entries"]
        prior = [r for r in audit.offers.report()["entries"]
                 if r["case"]=="standard" and r["status"]=="redirected"]
        fields = ("script","ordinal","group","section","selected","header")
        self.assertEqual([[r[k] for k in fields] for r in actual],[[r[k] for k in fields] for r in prior])
        self.assertEqual(self.doc["counts"],dict(same_order=4,same_terms=1,extra_active_29=1,
                                                    item_contrast=1,observed_counts=9))
        self.assertEqual({r["script"] for r in actual if r["script"] in audit.SINK},audit.SINK)
        self.assertFalse(any(self.doc["limits"].values()))

    def test_counts_and_item_redirect_are_observations(self):
        rows = self.doc["entries"]
        pairs = Counter((r["baseline_units"],r["target_units"]) for r in rows if r["reason"]=="observed_counts")
        self.assertEqual(pairs,{(11,12):3,(11,13):3,(9,10):3})
        row, = [r for r in rows if r["reason"]=="item_contrast"]
        self.assertEqual((row["script"],row["ordinal"],row["group"]),audit.offers.WITH_ITEM)
        self.assertEqual((row["selected"],row["control_selected"]),([2,1],[0,1]))
        self.assertNotEqual(row["selected_section"],row["control_section"])

    def test_two_distinct_observations_for_every_masked_group(self):
        rows = self.doc["stations"]
        self.assertEqual(self.doc["station_controls"],46)
        self.assertEqual(len(rows),23)
        self.assertEqual({(r["script"],r["ordinal"],r["group"]) for r in rows},set(self.paired["masked"]))
        for site,row in enumerate(rows,1):
            self.assertEqual(row["reason"],"dual_priority")
            self.assertEqual(row["same_items"],[])
            self.assertEqual(row["same_selected"],[2,1])
            self.assertEqual(row["earlier_selected"],[int(site==5),1])
            self.assertEqual(row["earlier_items"],[audit.stations._material(site)[0]+int(site==5)])
            self.assertEqual(row["section"],self.targets[row["script"],2]["section"])
            self.assertEqual(row["earlier_section"],self.targets[row["script"],int(site==5)]["section"])

    def test_fifth_station_cannot_borrow_first_material_scan(self):
        p = audit.stations.PATHS[5]
        doc = deepcopy(self.paired)
        vectors = list(audit.paired._vectors(self.targets,doc["inputs"]))
        idx = next(k for k,(path,i,j,s) in enumerate(vectors) if path==p and i==1)
        doc["openings"][idx] = [[0,1],[0,12,235],[0,0],[1,1]]
        with self.assertRaises(ValueError):
            audit._station_rows(doc,self.targets,self.sites)
        sites = deepcopy(self.sites)
        next(r for r in sites["observations"]["matrix"] if r[:2]==[5,1])[2] = [2507]
        with self.assertRaises(ValueError):
            audit._station_rows(self.paired,self.targets,sites)

    def test_changed_mask_scan_or_owner_fails(self):
        doc = deepcopy(self.paired)
        doc["masked"].pop()
        with self.assertRaises(ValueError):
            audit._station_rows(doc,self.targets,self.sites)
        doc = deepcopy(self.paired)
        first = next(k for k,(p,i,j,s) in enumerate(audit.paired._vectors(self.targets,doc["inputs"]))
                     if p==audit.stations.PATHS[1] and not s.ids)
        doc["openings"][first][3][-1] = True
        with self.assertRaises(ValueError):
            audit._station_rows(doc,self.targets,self.sites)
        targets = deepcopy(self.targets)
        targets[audit.stations.PATHS[1],2]["owners"][0][1] = 2
        with self.assertRaises(ValueError):
            audit._station_rows(self.paired,targets,self.sites)

    def test_sink_hash_and_competing_selection_must_agree(self):
        doc = audit.offers.collect()
        targets = audit.offers._targets()
        cases = audit.offers._cases(audit.offers._keys(targets),doc["inputs"])
        rows = audit.offers._entries(targets,doc["inputs"],doc["scans"])
        main,controls = {},{}
        for (key,tag,s,_),row in zip(cases,rows,strict=True):
            if tag=="standard":
                main[key] = row,s
            else:
                controls[key,tag] = row,s
        blocks,prior = audit.offers.index._sources(audit.frozen_catalogue())
        blocks["giiru/event/sink/sink044a",3]["condition_expression_decoded_cp950_UTF8_sha256"] = ""
        with self.assertRaises(ValueError):
            audit._groups(("giiru/event/sink/sink044a",3),blocks,prior,main)
        key = audit.offers.WITH_ITEM
        controls[key,"with2769"][0]["selected"] = [2,2]
        with self.assertRaises(ValueError):
            audit._review(key,main[key],blocks,prior,main,controls)


if __name__=="__main__":
    unittest.main()
