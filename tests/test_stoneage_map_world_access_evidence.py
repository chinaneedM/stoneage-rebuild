"""Cross-check the archived observations. This does not replay a client or CI jobs."""
from hashlib import sha1
import json
from pathlib import Path
import re
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1] / "research/recovered"
RECEIPT = ROOT / "STONEAGE-MAP-WORLD-ACCESS-EVIDENCE-CI-20261220.json"
GEOMETRY = ROOT / "STONEAGE-25-MATERIALIZABLE-WORLD-WARP-GEOMETRY-R1.txt"
FRONTIER = ROOT / "STONEAGE-MAP-WORLD-BLOCKED-ORDINARY-FRONTIER-CI-20261220.json"
CHILDREN = {400, 6004, 6005, 6006, 6009}


def blob(path):
    raw = path.read_bytes()
    return sha1(b"blob %d\0" % len(raw) + raw).hexdigest()


def geometry():
    pattern = r"^MATERIALIZABLE_WARP\|source=([0-9,]+)\|placement=\d+\|destination=([0-9,]+)\|conditional_time=0$"
    for a, b in re.findall(pattern, GEOMETRY.read_text(encoding="utf-8"), re.M):
        yield tuple(map(int, a.split(","))), tuple(map(int, b.split(",")))


class AccessEvidenceTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads(RECEIPT.read_bytes())

    def verified(self, row):
        self.assertIs(row["independent_replay_verified"], True)
        self.assertIs(row["independent_disk_reopen_verified"], True)

    def test_versioned_scope(self):
        r = self.report
        self.assertEqual(r["schema"], "stoneage.map-world.access-evidence.r1")
        self.assertEqual([s["pr"] for s in r["sources"]], list(range(1086, 1092)))
        for source in r["sources"]:
            self.assertGreater(source["checks_passed"], 0)
            for key in ("source_head", "source_tree", "merged"):
                self.assertRegex(source[key], r"^[a-f0-9]{40}$")
            self.assertRegex(source["report_sha256"], r"^[a-f0-9]{64}$")
        self.assertEqual(blob(FRONTIER), r["ordinary"]["frontier_blob"])
        prior = json.loads(FRONTIER.read_bytes())
        self.assertEqual(len(prior["verified_floor_ids"]), r["ordinary"]["verified_count"])
        self.assertEqual(prior["ordinary_graph_count"], r["ordinary"]["graph_count"])
        self.assertEqual(prior["unverified_ordinary_floor_ids"], r["ordinary"]["remaining"])
        self.assertEqual(r["new_floor_count"], 0)
        self.assertFalse(r["native_execution_verified"] or r["original_executable_executed"])

    def test_new_path_is_not_a_new_floor(self):
        samples = self.report["by_floor"]
        self.assertCountEqual([r["target"] for r in samples], CHILDREN)
        changed = set()
        for row in samples:
            for leg in (row["free"], row["air_reference"]):
                self.verified(leg)
                self.assertEqual(leg["status"], "REACHED")
                self.assertEqual(leg["destination"][0], row["target"])
            if row["free"]["destination"] != row["air_reference"]["destination"]:
                changed.add(row["target"])
        self.assertEqual(changed, {400, 6006, 6009})

    def test_ordinary_sources_and_reopened_save_chains(self):
        self.assertEqual(blob(GEOMETRY), "41d900714e2b302e4563ed7399fa7b20d7ad9a7b")
        outgoing = {(a, b) for a, b in geometry() if a[0] == 6000 and b[0] in CHILDREN}
        incoming = {(a, b) for a, b in geometry() if b[0] == 6000 and a[0] in CHILDREN}
        self.assertEqual((len(outgoing), len(incoming)), (14, 15))
        hub = self.report["hub"]
        self.assertFalse(hub["synthetic_relocation"] or hub["new_active_edges"] or hub["native_retrigger_verified"])
        saves = {hub["origin_save"]: [6000, 32, 68]}
        def verify_legs(legs, expected):
            pairs = []
            for leg in legs:
                self.verified(leg)
                self.assertEqual(leg["status"], "REACHED")
                self.assertEqual(leg["origin"], saves[leg["origin_save"]])
                self.assertEqual(leg["destination"], leg["expected"])
                self.assertEqual(leg["explicit_reentry"], leg["origin"] == leg["source"])
                self.assertGreaterEqual(leg["commands"], 2 if leg["explicit_reentry"] else 1)
                self.assertNotIn(leg["destination_save"], saves)
                saves[leg["destination_save"]] = leg["destination"]
                pairs.append((tuple(leg["source"]), tuple(leg["destination"])))
            self.assertCountEqual(pairs, expected)
        verify_legs(hub["outward"], outgoing)
        returns = []
        for group in hub["returns"]:
            self.assertEqual(group["status"], "REACHED")
            last = group["attempts"][-1]
            self.assertEqual(last["source"], group["source"])
            returns.append(last)
        verify_legs(returns, incoming)
        self.assertEqual(sum(r["explicit_reentry"] for r in returns), 7)
        self.assertEqual(sum(r["commands"] for r in hub["outward"] + returns + hub["exits_to_40"]), 973)
        self.assertCountEqual([r["origin_save"] for r in hub["exits_to_40"]],
                              [r["destination_save"] for r in returns])
        verify_legs(hub["exits_to_40"], [((6000, 32, 68), (40, 6, 3))] * len(incoming))
        self.assertEqual([hub[k] for k in ("outward_verified", "returns_verified", "onward_verified")],
                         [14, 15, 15])

    def test_gate_observations_are_not_admissions(self):
        gate = self.report["gate_walk"]
        self.assertFalse(gate["predicates_evaluated"] or gate["conditional_transfers"]
                         or gate["native_execution_verified"] or gate["synthetic_relocation"] or gate["new_floors"])
        prior = json.loads(FRONTIER.read_bytes())["attempts"]
        origins = {tuple(x["origin"]) for x in prior} | {(20301, 18, 6)}
        self.assertCountEqual([tuple(row["origin"]) for row in gate["rows"]], origins)
        for row in gate["rows"]:
            approach = row["approach"]
            if row["origin"][0] == 20301:
                self.verified(approach)
                self.assertEqual(approach["adjacent"], [20301, 200, 38])
                back = row["ordinary_return"]
                self.verified(back)
                self.assertEqual(back["source"], [20301, 200, 40])
                self.assertEqual(back["destination"], [20301, 200, 37])
            else:
                self.assertEqual(approach["status"], "NO_VERIFIED_APPROACH")
                near = row["closest"]
                self.verified(near)
                self.assertFalse(near["native_talk_range_verified"])
                f, x, y = near["standing_cell"]
                g, a, b = approach["source"]
                self.assertEqual(f, g)
                self.assertEqual(max(abs(a - x), abs(b - y)), near["chebyshev_distance"])
                self.assertNotIn([x, y], near["excluded_control_cells"])
                self.assertEqual((abs(x - a), abs(y - b)), (1, 1))
                self.assertEqual((x, y), {811: (31, 21), 851: (28, 21)}[f])
                self.assertEqual(near["actual_commands"], 8)

    def test_static_results_stay_separate(self):
        first = self.report["static_screen"]
        second = first["held_components"]
        for data in (first, second):
            self.assertTrue(data["static_only"])
            self.assertFalse(data["actual_arrivals"] or data["new_active_edges"])
        self.assertFalse(second["predicates_evaluated"] or second["dynamic_occupancy_checked"])
        self.assertEqual(first["blocked_floor_ids"], self.report["ordinary"]["remaining"])
        self.assertEqual(second["script_digests_verified"], 23)
        self.assertEqual(second["prior_index_mismatches_preserved"], 12)
        self.assertEqual([(r["active_target_count"], r["ignoring_only_reset_target_count"])
                          for r in second["reset_screen"]], [(0, 4)] * 3)
        self.assertEqual(second["cave"]["anchor"], [20301, 200, 41])
        self.assertEqual([r["floor"] for r in second["cave"]["witnesses"]], list(range(20302, 20310)))
        self.assertEqual([b["gate"] for b in second["branches"]], [811, 851])
        for branch in second["branches"]:
            self.assertTrue(branch["all_links_present"])
            self.assertEqual(len(branch["rows"]), 10)
            approaches = [a for row in branch["rows"] for a in row["approaches"]]
            self.assertEqual(len(approaches), 19)
            self.assertTrue(all(a["adjacent_steps"] and not a["direct_next"] for a in approaches))
            self.assertTrue(all(row["steps"] == [2, 2] for row in branch["rows"]))

    def test_preserve_distinct_event_fragments(self):
        gates = {r["point"][0]: r for r in self.report["gate_walk"]["gates"]}
        self.assertEqual(gates[811]["simple_terms"], [["LV", ">", 29], ["LV", "<", 50], ["ITEM", "=", 2755]])
        self.assertEqual(gates[851]["simple_terms"], [["LV", ">", 69], ["ITEM", "=", 2757]])
        self.assertIsNone(gates[20301]["simple_terms"])
        self.assertEqual(gates[20301]["comma_segments"], [
            [["LV", ">", 0], ["ENDEV", "=", 4], ["ENDEV", "=", 40]],
            [["LV", ">", 0], ["ENDEV", "=", 4], ["NOWEV", "=", 40]],
        ])
        prior = json.loads((ROOT / "STONEAGE-INTEGRATION96-DUNGEON01-SEVEN-WARPMAN-ORIGINAL-SOURCE-R1.json").read_bytes())
        door, = (r for r in prior["seven_guardians"] if r["handler_relpath"] == gates[20301]["script"])
        self.assertEqual(door["handler_sha256"], gates[20301]["script_sha256"])
        self.assertEqual(door["handler_free_literal"], ",".join(
            "&".join(f"{key}{op}{value}" for key, op, value in group) for group in gates[20301]["comma_segments"]))


def check_live_result(actual):
    """Compare one freshly generated runtime result with both accepted branches."""
    expected = json.loads(RECEIPT.read_bytes())
    retained = actual["directed_retained_origins"]
    if actual["actual_recovered25_input"] is not True or actual["original_executable_executed"] is not False:
        raise ValueError("incorrect runtime or provenance")
    if retained["blocked_gate_walk"] != expected["gate_walk"]:
        raise ValueError("blocked approach or event control drift")
    ordinary = retained["floor40_actual_ingress"]["ordinary_continuations"]
    if ordinary["source_roundtrips"] != expected["hub"]:
        raise ValueError("a 6000 transfer, movement count or save chain changed")
    if ordinary["synthetic_relocation"] or ordinary["new_active_edges"] or ordinary["paid_transport_required"]:
        raise ValueError("ordinary origin scope changed")
    for key, sample in (("free", ordinary["rows"]),
                        ("air_reference", retained["airplane_6000_expansion"]["attempts"])):
        by_floor = {r["target_floor"]: r for r in sample}
        if len(sample) != len(CHILDREN) or set(by_floor) != CHILDREN:
            raise ValueError("representative sample scope changed")
        for row in expected["by_floor"]:
            if any(by_floor[row["target"]][k] != v for k, v in row[key].items()):
                raise ValueError(f"sample drift in {key} / {row['target']}")
    print("Verified all 44 travel legs, seven blocked origins and both five-floor samples")


if __name__ == "__main__":
    import sys
    check_live_result(json.load(sys.stdin))
