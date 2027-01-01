import unittest
from copy import deepcopy

from tools import stoneage_quest_playable_routes as routes


def fixture():
    # Minimal invented quantities for mutation tests. No saved inventory or player data.
    shared=dict(actual_modern_ui=True,actual_pet_created=False,battle_run=False,
                position_substitutions=0,user_save_modified=False)
    a=dict(shared,provided_2414=False,rows=[])
    b=dict(shared,material_obtained=False,warp_executed=False,rows=[])
    for birth in (3,4):
        a["rows"].append(dict(birth=birth,completed=[1,7,8],active=[6],held_reward_contacts=1,items=[1,2,3,4],
                              rows=[dict(step=i,readbacks=1,walk_steps=i) for i in range(7)],
                              transactions=7,save_readbacks=7,walk_steps=21,journal_views=8))
        b["rows"].append(dict(birth=birth,completed=[1,7,8],active=[6,17],gate_readonly=1,items=[1,2,3,4,5],
                              transactions=1,readbacks=2,journal_views=3,total_steps=7,approach_steps=5,inside_steps=2))
    return a,b


class BoundaryTests(unittest.TestCase):
    def test_chain_uses_each_start_and_excludes_inventory(self):
        a,b=fixture()
        reduced=routes._chain(a,b)
        self.assertEqual([r["birth"] for r in reduced],[3,4])
        self.assertTrue(all(r["carried_slots"]==4 for r in reduced))
        self.assertNotIn("items",str(reduced))

    def test_cannot_claim_pet_warp_or_material(self):
        for key in ("material_obtained","warp_executed","actual_pet_created","battle_run","user_save_modified"):
            a,b=fixture()
            b[key]=True
            with self.subTest(key=key), self.assertRaises(ValueError):
                routes._chain(a,b)

    def test_reject_artificial_completion_lost_inventory_and_duplicate_birth(self):
        for field,value in (("items",[1,3,2,4,5]),("active",[17]),("completed",[1,6,7,8]),
                            ("birth",3),("gate_readonly",0),("readbacks",1)):
            a,b=fixture()
            b["rows"][1][field]=value
            with self.subTest(field=field), self.assertRaises(ValueError):
                routes._chain(a,b)

    def test_each_step_needs_its_own_reload(self):
        a,b=fixture()
        steps=a["rows"][0]["rows"]
        steps[0]["readbacks"],steps[1]["readbacks"]=0,2
        with self.assertRaisesRegex(ValueError,"step readback"):
            routes._chain(a,b)

    def test_courier_requires_both_directions(self):
        track=dict(requests=2,deliveries=2,save_reloads=4,injected_items=0,position_substitutions=0,
                   wallet_changes=0,timed_entries=0,
                   rows=[dict(birth=i,station=s) for i,s in ((1,22),(1,21),(2,21),(2,22))])
        self.assertEqual(routes._courier(track,2)["births"],[1,2])
        for field,value in (("save_reloads",3),("injected_items",1),("position_substitutions",False),
                            ("rows",track["rows"][:2]*2)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                routes._courier(dict(track,**{field:value}),2)

    def test_exchange_recheck_cannot_disagree(self):
        x=dict(cases=55,keyword_cases=6,sections=14,settled_sections=14,settled_sites=12,settled_keyword_cases=6,
               results=dict(settled_and_reloaded=55),
               binding=dict(bound_cases=55,bound_sites=12,held_sites=0,keyword_cases_bound=6,keyword_cases_held=0))
        y=deepcopy(x)
        self.assertEqual(routes._exchange([x,y])["cases"],55)
        y["results"]["settled_and_reloaded"]=54
        for pair in ([x,y],[y,y],[x]):
            with self.assertRaises(ValueError):
                routes._exchange(pair)


class RouteArchive(unittest.TestCase):
    def test_accepted_runs_match(self):
        doc=routes.report()
        self.assertEqual([r["pr"] for r in doc["sources"]],[1591,1592,1593,1594])
        for key in ("job","run","commit"):
            self.assertEqual(len({r[key] for r in doc["sources"]}),4)
        self.assertFalse(any(doc["limits"].values()))
        observed=doc["observed"]
        self.assertEqual(observed["one"]["save_reloads"],8)
        self.assertEqual(observed["two"]["save_reloads"],4)
        self.assertEqual(observed["exchanges"],dict(cases=55,settled_and_reloaded=55,sites=12,sections=14,keywords=6))
        stages=observed["continuation"]
        self.assertEqual([r["birth"] for r in stages],[3,4])
        self.assertEqual(sum(r["chain"]["walk_steps"] for r in stages),4044)
        self.assertEqual(sum(r["seventeen"]["total_steps"] for r in stages),3334)
        for r in stages:
            self.assertEqual(r["chain"]["active"],[6])
            self.assertEqual(r["seventeen"]["active"],[6,17])
            self.assertEqual(r["seventeen"]["completed"],[1,7,8])
