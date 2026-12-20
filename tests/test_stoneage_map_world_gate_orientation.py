"""Join preserved placements and tested cells without dispatching an interaction."""
from hashlib import sha1, sha256
import json
from pathlib import Path
from unittest import TestCase

from tools.stoneage_map_world_chatroom_approach import front_cell

ROOT = Path(__file__).resolve().parents[1] / "research/recovered"


def pinned(name, git_id):
    raw = (ROOT / name).read_bytes()
    if sha1(b"blob %d\0" % len(raw) + raw).hexdigest() != git_id:
        raise ValueError("unexpected source snapshot: " + name)
    return json.loads(raw)


class GateOrientationTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.placements = pinned("STONEAGE-CHARACTER-NPC-MODULE-01-FULL-SOURCE-ROWS-R1.json",
                                "a088b61a3212f7049e7793f587123ffb29bebad7")["create_rows"]
        cls.events = pinned("STONEAGE-QUEST-STORY-MODULE-01-ORIGINAL-EXCHANGEMAN-QUEST-SOURCE-BLOCK-CATALOG-R1.json",
                            "52db8b4b6cd43cd2afa4a8d2e8460f214933f5e2")["source_event_blocks"]
        cls.walk = json.loads((ROOT / "STONEAGE-MAP-WORLD-ACCESS-EVIDENCE-CI-20261220.json").read_bytes())["gate_walk"]

    def test_reference_rays_separate_one_way_and_mutual_alignment(self):
        # Direction codes are the existing descendant reference. The player
        # facing is a hypothetical direction, not a saved or observed state.
        observed = []
        for gate in self.walk["gates"]:
            f, x, y = gate["point"]
            placement, = (r for r in self.placements if (r[0], r[1]) == (gate["create"], gate["create_ordinal"]))
            self.assertEqual((placement[5], placement[7]), (f, [x, y, x, y]))
            self.assertIn([gate["script"], "EXACT_SAME_NPC_SUBTREE_PATH", gate["script_sha256"]], placement[15])
            source = dict(xy=(x, y), direction=placement[10])
            ray = {front_cell(source, d) for d in (1, 2)}
            for row in self.walk["rows"]:
                if row["origin"][0] != f:
                    continue
                cell = row["closest"]["standing_cell"] if f != 20301 else row["approach"]["adjacent"]
                point = tuple(cell[1:])
                directions = [d for d in range(8) if front_cell(dict(xy=point, direction=d), 1) == (x, y)]
                self.assertEqual(len(directions), 1)
                observed.append((f, placement[10], directions[0], point in ray))
        self.assertCountEqual(observed, [(811, 4, 7, False)] * 2 + [(851, 4, 1, False)] * 2
                              + [(20301, 0, 4, True)] * 3)
        self.assertFalse(self.walk["predicates_evaluated"] or self.walk["conditional_transfers"])

    def test_outer_ticket_source_is_not_an_internal_entry_item(self):
        items = {term[2] for g in self.walk["gates"] for term in g["simple_terms"] or [] if term[0] == "ITEM"}
        self.assertEqual(items, {2755, 2757})
        # The third item is the distinct 820 branch. Preserve source order
        # without choosing the first, last or most restrictive match.
        for ticket, floor, script, ordinal, level in (
            (2755, 2020, "quiz/uketuke", 2, 29),
            (2756, 2020, "quiz/uketuke", 1, 49),
            (2757, 4020, "quiz/uketuke2", 0, 69),
        ):
            row, = (r for r in self.events if ticket in r["item_numeric_refs"].get("GetItem", []))
            self.assertEqual((row["script_path"], row["script_block_ordinal"], row["raw_type"]),
                             (script, ordinal, "ACCEPT"))
            self.assertEqual(row["condition_expression_decoded_cp950_UTF8_sha256"],
                             sha256(f"LV>{level}".encode("ascii")).hexdigest())
            linked = [p for p in self.placements if [script, "EXACT_SAME_NPC_SUBTREE_PATH", row["source_file_sha"]] in p[15]]
            self.assertCountEqual([(p[5], p[7]) for p in linked],
                                  [(floor, [18, 11, 18, 11]), (floor, [18, 13, 18, 13])])
        inside = pinned("STONEAGE-MAP-WORLD-QUIZ-JANKEN-AND-20301-COLLISION-20261218.json",
                        "e24d1447cbe7f0d299339f216e763cecba7ad459")
        self.assertEqual({r["entry_item"] for r in inside["rows"]}, {2751, 2752})
        self.assertFalse(items.intersection(r["entry_item"] for r in inside["rows"]))

    def test_preserve_overlapping_issuer_conditions_in_order(self):
        # More than one condition can be true. The archive alone does not
        # identify the selection rule used by the original server.
        rows = [r for r in self.events if r["script_path"] == "quiz/uketuke"]
        expected = [(0, "MESSAGE", 69, []), (1, "ACCEPT", 49, [2756]),
                    (2, "ACCEPT", 29, [2755]), (3, "MESSAGE", 0, [])]
        self.assertEqual([(r["script_block_ordinal"], r["raw_type"],
                           r["condition_expression_decoded_cp950_UTF8_sha256"],
                           r["item_numeric_refs"].get("GetItem", [])) for r in rows],
                         [(ordinal, kind, sha256(f"LV>{limit}".encode("ascii")).hexdigest(), items)
                          for ordinal, kind, limit, items in expected])
