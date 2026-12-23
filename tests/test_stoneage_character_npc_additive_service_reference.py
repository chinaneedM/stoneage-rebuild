import unittest
from collections import Counter
from tools.stoneage_character_npc_additive_service_reference import prepare,held_numeric_fields,NUMERIC_KEYS
from tools.stoneage_character_npc_transport_parameter_shapes import fields
class AdditiveServiceTests(unittest.TestCase):
    def test_old_pack_and_partial_numeric_only(self):
        self.assertEqual(prepare(None,{})[0],{})
        raw=b"needstone:12\nwaittime:3x\nmsg:\x81\n"
        p=fields(raw)
        proof=dict(field_encoding_counts=dict(Counter(x["encoding_status"] for x in p)),
                   encoding_held_fields=[x for x in p if x["encoding_status"]=="ENCODING_HELD"],
                   transport_numeric_candidates=[x for x in p if x["key"].lower() in NUMERIC_KEYS])
        self.assertEqual(held_numeric_fields(raw,proof),[("needstone","12")])
