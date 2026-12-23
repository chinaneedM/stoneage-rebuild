import struct,unittest
from tools.stoneage_character_npc_template_registration import read_row

class TemplateRegistrationTests(unittest.TestCase):
    def test_exact_pointer_vector(self):
        base=0x400000
        strings=[b"Quiz",b"QuizInit",b"QuizTalked",b"QuizWindowTalked",b""]
        raw=bytearray(512);offset=128;refs=[]
        for s in strings:
            refs.append(base+offset);raw[offset:offset+len(s)+1]=s+b"\0";offset+=len(s)+1
        v=[refs[0],refs[1]]+[refs[4]]*7+[refs[2]]+[refs[4]]*6+[refs[3]]
        struct.pack_into("<17I",raw,0,*v)
        pieces=[(".data",0,len(raw),0,0)]
        r=read_row(raw,base,pieces,base,"Quiz")
        self.assertTrue(r["expected_shape_matches"])
        self.assertIsNone(read_row(raw,base,pieces,base,"Bus"))
        struct.pack_into("<I",raw,12,base+999)
        self.assertIsNone(read_row(raw,base,pieces,base,"Quiz"))
