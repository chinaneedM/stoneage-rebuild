"""No movement or live status follows from a reused seed or an argument time."""
from copy import deepcopy
import json
import unittest

from tools import stoneage_quest_request_garuna_barrier as barrier


class GarunaBarrierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = barrier.source_scope()
        cls.inputs = dict(routes=barrier.walk.source_scope(), identity=cls.doc["identity"],
                          source=barrier.birth._receipt("SOURCE"), default=barrier.birth._receipt("DEFAULT"),
                          visual=barrier._receipt("VISUAL"), interactions=barrier._receipt("INTERACTIONS"))

    def test_shared_template_single_argument_and_no_live_route(self):
        doc = self.doc
        self.assertEqual(json.loads(json.dumps(doc)), doc)
        self.assertEqual((doc["identity"]["template_owners"], doc["identity"]["argument_owners"]), (13, 1))
        self.assertEqual((doc["stand"], doc["source"]), ([31204, 43, 27], [31204, 44, 27]))
        self.assertEqual(doc["visual_status"], "REUSED_EXISTING_SEED")
        self.assertEqual((doc["live_presence"], doc["noncombat_passage"]), ("UNVERIFIED", "UNVERIFIED"))
        self.assertIsNone(doc["destination"])
        self.assertFalse(any(doc["limits"].values()))

    def test_create_and_argument_have_distinct_time_fields(self):
        self.assertEqual(self.doc["create_time"], "MISSING")
        self.assertIsNone(self.doc["delay_ms"])
        self.assertEqual(self.doc["parameters"], dict(colon_time=180, field_count=9,
                                                       plain_coordinates=0, hash_prefixed_coordinates=0))

    def test_field_layout_without_interpreting_other_values(self):
        raw = b"".join(k + b":opaque\n" for k in barrier.ARG_FIELDS[:-1]) + b"time:12\n\n"
        self.assertEqual(barrier._parameters(raw)["colon_time"], 12)
        for changed in (raw.replace(b"time:", b"time="), raw.replace(b"time:", b"warpx:1\ntime:"),
                        raw.replace(b"start msg", b"#warpfl"), raw.replace(b"end msg", b"time")):
            with self.assertRaises(ValueError):
                barrier._parameters(changed)

    def test_reject_changed_binding_or_source(self):
        for group, changes in (("visual", dict(status="QUALIFIED_TEMPORARY_ADDITION")),
                               ("visual", dict(point=[43, 27])), ("source", dict(time_value=180)),
                               ("source", dict(time_field_occurrences=[0])),
                               ("interactions", dict(argument_ref="100/sb_mimi.arg")),
                               ("interactions", dict(block_sha256="different")),
                               ("interactions", dict(callback_execution_verified=True))):
            inputs = deepcopy(self.inputs)
            rows = inputs[group]["source_rows" if group == "source" else "rows"]
            barrier.birth._row(rows, barrier.walk.GUARD).update(changes)
            with self.subTest(group=group, changes=changes), self.assertRaises(ValueError):
                barrier._collect(**inputs)

    def test_no_implicit_default_or_live_admission(self):
        for group, field in (("default", "native_default_proven"), ("visual", "production_admissions"),
                             ("visual", "native_generation_verified"), ("interactions", "new_live_interactions")):
            inputs = deepcopy(self.inputs)
            inputs[group][field] = True
            with self.subTest(field=field), self.assertRaises(ValueError):
                barrier._collect(**inputs)

    def test_no_transfer_to_the_far_side(self):
        tail = [2055, 2059, 2061, 2063]
        for changes in (dict(stand=[31204, 45, 27]), dict(complete=True),
                        dict(placements=[2070, *tail]), dict(placements=[2065, *tail])):
            inputs = deepcopy(self.inputs)
            inputs["routes"]["routes"][0].update(changes)
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, "stopped"):
                barrier._collect(**inputs)


if __name__ == "__main__":
    unittest.main()
