import unittest
from tools.stoneage_quest_courier_native_predicate import extract_free,MARKERS

class CourierNativePredicate(unittest.TestCase):
    def test_private_control_extraction(self):
        raw="\n".join(f"{m}|FREE:LV>29|FreeMsg:private text|OVER" for m in MARKERS).encode()
        self.assertEqual(extract_free(raw),{m:b"LV>29" for m in MARKERS})
        with self.assertRaises(ValueError):extract_free(raw.replace(b"OVER",b"",1))
        with self.assertRaises(ValueError):extract_free(raw.replace(b"FREE:LV>29",b"FREE:LV>29|FREE:LV>29",1))
    def test_private_dialogue_not_exposed(self):
        raw="\n".join(f"{m}|FREE:LV=1|FreeMsg:private payload|OVER" for m in MARKERS).encode()
        self.assertNotIn(b"private",repr(extract_free(raw)).encode())

if __name__=="__main__":unittest.main()
