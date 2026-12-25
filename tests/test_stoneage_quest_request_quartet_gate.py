from copy import deepcopy
import unittest

from tools import stoneage_quest_request_quartet_gate as q


class QuartetGateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = q.source_scope()
        cls.quest = q._report("31")
        cls.gate = q.conditions.source_scope()["gates"][2]
        cls.observed = q.event.load_report()["observations"]
        cls.rows = q.indexed(q.read(q.NPC)["create_rows"])
        ordinary, cls.timed = q.access._classic()
        cls.ordinary = ordinary + q.access._extension()
        cls.services = q.funding._services(q._load(q.access.WARP, q.access.WARP_PIN))

    def test_thresholds_are_separate(self):
        gate = self.report["gate"]
        self.assertEqual(gate["source"], [100, 443, 127])
        self.assertEqual(gate["target"], [11101, 33, 29])
        self.assertIsNone(gate["money"])
        self.assertIsNone(gate["del_item"])
        self.assertEqual(len(gate["comparisons"]), 10)
        for sample in gate["comparisons"]:
            self.assertIs(sample["free"], sample["level"] >= 1)
            self.assertIs(sample["request9"], sample["level"] >= 30 and sample["end4"])
        self.assertFalse(any(self.report["limits"].values()))

    def test_extra_predicate_or_retained_write(self):
        for change in (dict(money=0), dict(level_gt=False), dict(end_event=4), dict(free_sha256="0"*64),
                       dict(del_item=2419), dict(target=[11101, 33, 28])):
            with self.assertRaises(ValueError):
                q._gate(dict(self.gate, **change), self.quest, self.observed)
        for key in ("cleared", "requested", "inserted", "changes"):
            observed = deepcopy(self.observed)
            observed["controls"]["retained_4"][key].append(1)
            with self.assertRaises(ValueError):
                q._gate(self.gate, self.quest, observed)

    def test_only_existing_directions(self):
        graph = self.report["graph"]
        self.assertEqual([graph[k + "_ingress"] for k in ("ordinary", "timed", "service")], [0, 0, 1])
        self.assertEqual(graph["event12_site"], [11107, 24, 6])
        self.assertEqual([row[0] for row in graph["exits"]], [1003, 1016])
        self.assertEqual([i for row in graph["internal_pairs"] for i in row[2:]], list(range(1004, 1016)))
        for ref in (1003, 1004, 1016):
            edges = [e if e.ref != ref else e._replace(source=e.destination, destination=e.source)
                     for e in self.ordinary]
            with self.assertRaises(ValueError):
                q._graph(edges, self.timed, self.services, self.gate, self.rows)

    def test_extra_service_or_timed_link(self):
        for index in range(3):
            groups = [list(g) for g in (self.ordinary, self.timed, self.services)]
            groups[index][0] = groups[index][0]._replace(destination=(11107, 24, 6))
            with self.assertRaises(ValueError):
                q._graph(*groups, self.gate, self.rows)

    def test_same_script_separate_grants(self):
        items = self.report["items"]
        self.assertEqual(items["issue"], [2419, 2420])
        self.assertEqual([r for r in items["direct"] if r[1] == 12], [[2419, 12, 0], [2420, 12, 0]])
        self.assertEqual(items["separate"], [[2736, 2, -1], [2736, 3, 41]])
        self.assertEqual([row[0] for row in items["random_candidates"]], [1052] + [1357] * 6)
        self.assertEqual(items["unresolved"], [["quiz/equiz_03", 0, "GetRandItem"]])
        self.assertEqual([row[0] for row in items["definition_rows"]], list(q.ITEMS))

    def test_alternative_or_malformed_grants(self):
        blocks = q.frozen_catalogue()["source_event_blocks"]
        for value in (2419, 2420, 2736, 2419.0):
            first = deepcopy(blocks[0])
            first["item_numeric_refs"]["GetItem"] = [value]
            with self.assertRaises(ValueError):
                q._items([first, *blocks[1:]], self.quest)
        quest = deepcopy(self.quest)
        quest["source_items"][2]["source_two_rows"][0]["source_row_sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            q._items(blocks, quest)

    def test_stock_range_and_owners(self):
        self.assertEqual(self.report["stock"]["candidates"],
                         [[1052, 10007, 39, 35], [1357, 1302, 18, 13], [1357, 3309, 20, 12]])
        for invalid in ([2419, 2420], 2421, 2736):
            doc = deepcopy(q._load(q.stock.REPORT.name, q.STOCK))
            doc["ordered_argument_tokens"]["genout/ss_1302_18_13"]["tokens"].append(invalid)
            with self.assertRaises(ValueError):
                q._stock(doc, self.rows)


if __name__ == "__main__":
    unittest.main()
