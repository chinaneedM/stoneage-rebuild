import hashlib
import json
import unittest
from unittest.mock import patch

from tools.stoneage_map_world_original_117_fee_probe import screen, IMM117


class FeeCandidateTests(unittest.TestCase):
    def test_exact_immediate_not_prefix_or_register_offset(self):
        self.assertTrue(IMM117.search("cmp eax,0x75"))
        self.assertTrue(IMM117.search("push 0x075"))
        self.assertFalse(IMM117.search("cmp eax,0x750"))
        self.assertFalse(IMM117.search("mov eax,0x175"))

    def test_bounded_candidate_and_drift(self):
        ins=[(100,"mov eax,0x0"),(101,"cmp eax,0x75"),(102,"ret")]
        pin=(100,len(ins),hashlib.sha256(json.dumps(ins,separators=(",",":")).encode()).hexdigest())
        f=dict(va=100,symbol="test",instructions=ins)
        with patch("tools.stoneage_map_world_original_117_fee_probe.PINS",{"test":pin}):
            got=screen([f])["test"]
            self.assertEqual([x["hit_va"] for x in got["candidates"]],[101])
            with self.assertRaises(ValueError):
                screen([dict(f,va=101)])
            with self.assertRaises(ValueError):
                screen([f,f])

class Wallet117ReferenceTests(unittest.TestCase):
    def test_terms_and_local_domain(self):
        from tools.stoneage_character_npc_wallet117_reference import CAPS,wallet_terms,PAID_TARGET,ZERO_TARGET
        from tools.stoneage_map_world_original_117_fee_execution import wallet_domain_balances
        self.assertEqual(wallet_terms(0,CAPS[0]),(0,ZERO_TARGET))
        for n in range(1,10):
            self.assertEqual(wallet_terms(n,CAPS[0]),(n,PAID_TARGET))
        self.assertEqual(wallet_terms(10,CAPS[0]),(9,PAID_TARGET))
        self.assertEqual(wallet_terms(11,CAPS[0]),(9,PAID_TARGET))
        for cap in CAPS:
            self.assertEqual(wallet_terms(cap,cap),(cap*9//10,PAID_TARGET))
            self.assertIsNone(wallet_terms(cap+1,cap))
            self.assertIn(cap,wallet_domain_balances())
        for bad in (-1,True,None,1.0):
            self.assertIsNone(wallet_terms(bad,CAPS[0]))
        self.assertIsNone(wallet_terms(1,100))
        self.assertEqual(wallet_domain_balances()[0],0)
        self.assertEqual(wallet_domain_balances()[-1],CAPS[-1])

    def test_reference_transaction(self):
        from types import SimpleNamespace
        from tools.stoneage_character_npc_wallet117_reference import wallet117_quote,dispatch_wallet117
        from tools.stoneage_singleplayer_domain import MapPosition,PlayerState,PersistentPlayerState
        from tools.stoneage_local_runtime_core import LocalRuntimeSessionState
        row=dict(floor=117,x=6,y=5,wallet117_reference=True)
        def session(gold,trans=0,pos=MapPosition(117,6,6)):
            return LocalRuntimeSessionState("fixture","recovered25",1,pos,
                PersistentPlayerState(character=PlayerState(dict(level=1,gold=gold,transmigrations=trans))),
                frozenset({"existing"}))
        reads=[];facade=SimpleNamespace(read_viewport=lambda state,**kw:reads.append(state.player_position))
        for gold,fee,target in ((0,0,(117,225,13)),(1,1,(110,23,27)),(9,9,(110,23,27)),
                                (10,9,(110,23,27)),(100,90,(110,23,27)),(1000000,900000,(110,23,27))):
            s=session(gold);terms=(fee,target)
            self.assertEqual(wallet117_quote(s,row),("AVAILABLE",terms))
            self.assertEqual(dispatch_wallet117(facade,s,row,confirmed=False,expected_terms=terms),(s,"CANCELLED",0))
            self.assertEqual(dispatch_wallet117(facade,s,row,confirmed=True,expected_terms=(fee+1,target)),(s,"QUOTE_CHANGED",0))
            self.assertEqual(reads,[])
            got,status,charged=dispatch_wallet117(facade,s,row,confirmed=True,expected_terms=terms)
            self.assertEqual((status,charged),("REFERENCE_COMPLETE",fee))
            self.assertEqual(got.player_position,MapPosition(*target))
            self.assertEqual(got.player_state.character.fields["gold"],gold-fee)
            self.assertEqual(s.player_state.character.fields["gold"],gold)
            self.assertEqual(got.world_flags,s.world_flags)
            self.assertEqual(reads,[s.player_position,MapPosition(*target)])
            reads.clear()
        for gold,trans in ((True,0),(-1,0),(1000001,0),(1,None),(1,6)):
            s=session(gold,trans)
            self.assertEqual(wallet117_quote(s,row),("UNKNOWN_WALLET",None))
        self.assertEqual(wallet117_quote(session(1,pos=MapPosition(117,6,5)),row),("NOT_ADJACENT",None))
        self.assertEqual(wallet117_quote(session(1),dict(row,wallet117_reference=False)),("UNQUALIFIED",None))
