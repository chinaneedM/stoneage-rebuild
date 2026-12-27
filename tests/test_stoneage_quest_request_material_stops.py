"""Separate interrupted 2766 debits from returned 2767 observations."""
import unittest

from tools import stoneage_quest_request_debit_operands as debit
from tools import stoneage_quest_request_material_gates as gates
from tools import stoneage_quest_request_random_inputs as random_inputs


class MaterialStopTests(unittest.TestCase):
    def test_2535_argument_reference_is_distinct_from_an_award(self):
        name = "STONEAGE-CHARACTER-NPC-MODULE-09-ORIGINAL-NPCENEMY-ROSTER-BRIDGE-R1.json"
        roster = gates._load(name, "3d827b98d00c3caa6e779f34a36d28bd70945b75")
        mining = gates._load(gates.MINING, gates.SOURCES[gates.MINING])
        npc = gates.read(gates.NPC)
        self.assertEqual(roster["original_rar_sha256"], mining["parent_RAR_sha256"])
        self.assertEqual(len(roster["argument_files"]), 260)
        items = [i for r in roster["argument_files"] for i in r[5]]
        self.assertCountEqual(items, [2697, 2431, 2431, 2431, 2535, 1292, 19622])
        self.assertTrue({2533, 2534, 2766, 2767}.isdisjoint(items))
        path, sha, size, enemies, _, ids = roster["argument_files"][42][:6]
        self.assertEqual((path, size, enemies, ids), ("300/sb_bac.arg", 229, [1004], [2535]))
        record, = [r for r in mining["source_files"] if r["path"] == path]
        self.assertEqual((record["sha256"], record["bytes"]), (sha, size))
        controls = mining["other_original_controls"][path]
        self.assertEqual([(r["line"], r["key"], r["raw_value"]) for r in controls
                          if r["key"] in ("item", "steal", "enemyno")],
                         [(6, "item", "2535"), (7, "steal", "1"), (9, "enemyno", "1004")])
        ref, create = roster["create_refs"][59], npc["create_rows"][59]
        self.assertEqual(ref[:4], [*create[:2], create[4], create[5]])
        self.assertEqual((ref[3], ref[7:]), (31805, [path, sha]))
        self.assertEqual(create[15], [[path, "EXACT_SAME_NPC_SUBTREE_PATH", sha]])
        self.assertIs(mining["boundaries"]["item_2535_enemy_drops_verified"], False)

    def test_2766_clears_ten_slots_before_two_random_services(self):
        controls = {
            "ordinary": ([[5, 2766]], [5], []),
            "later": ([[5, 2416], [6, 2766]], [6], [[5, 2416]]),
            "earlier": ([[5, 2766], [6, 2416]], [5], [[6, 2416]]),
            "two": ([[5, 2766], [6, 2766]], [5, 6], []),
        }
        paths = ("jaruga/event/hekisei05", "jaruga/event/hekisei06")
        sources = debit.by_section()
        self.assertNotEqual(sources[paths[0], 0]["section"], sources[paths[1], 0]["section"])
        rows = [r for r in random_inputs.cases().values()
                if r["script"] in paths or 2766 in dict(r["before"][0]).values()]
        self.assertCountEqual([(r["script"], r["control"]) for r in rows],
                              [(path, tag) for path in paths for tag in controls])
        self.assertEqual(sum(len(r["cleared"]) for r in rows), 10)
        for r in rows:
            with self.subTest(script=r["script"], control=r["control"]):
                source = sources[r["script"], 0]
                self.assertEqual((source["number"], source["line"], source["terms"]), (-1, 15, [[2766, None]]))
                self.assertEqual((r["ordinal"], r["group"], r["section"]), (0, 1, source["section"]))
                self.assertEqual((r["before"][0], r["cleared"], r["remaining"]), controls[r["control"]])
                self.assertEqual(r["kind"], "baseline" if r["control"] == "ordinary" else "variant")
                self.assertIs(r["debit_called"], True)
                self.assertEqual(r["stop"], "_NPC_RandItemGet")
                self.assertNotIn("post", r)
                self.assertNotIn("service_return", r)
                self.assertNotIn("inserted", r)

    def test_2767_four_returned_contacts_have_only_two_insertions(self):
        path = "jaruga/event/hekisei03"
        source = debit.by_section()[path, 1]
        self.assertEqual((source["number"], source["line"], source["terms"]),
                         (46, 24, [[2767, None], [2768, None]]))
        expected = {"items1-2767": (19, 2, None), "items2-2767": (21, 1, None),
                    "swap_factory": (25, 1, "factory"), "swap_insert": (27, 1, "insert")}
        rows = [r for r in gates.report()["inputs"] if 2767 in dict(r["before"][0]).values()]
        self.assertCountEqual([r["case"] for r in rows], expected.keys())
        for r in rows:
            with self.subTest(case=r["case"]):
                index, group, fault = expected[r["case"]]
                self.assertEqual((r["case_index"], r["group"], r["fault"]), (index, group, fault))
                self.assertEqual((r["script"], r["ordinal"], r["section"]), (path, 1, source["section"]))
                self.assertEqual(r["before"][0], [[5, 2767]] if group == 2 else [[5, 2767], [6, 2768]])
                self.assertEqual(r["cleared"], [5] if group == 2 else [5, 6])
                self.assertEqual(r["requested"], [2769])
                self.assertEqual(r["inserted"], [] if fault else [5])
                self.assertEqual(r["post"], [[] if fault else [[5, 2769]], *r["before"][1:]])


if __name__ == "__main__":
    unittest.main()
