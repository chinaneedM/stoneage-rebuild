"""Public receipt-gate controls; not a private source acceptance claim."""
import unittest
from collections import Counter
from tools import stoneage_quest_exchange_joint_smoke as joint


def fixture():
    plans=joint.plans()
    held={p.site.key for p in plans if p.keyword}
    cases=[]
    for i,p in enumerate(plans):
        status="held_private_binding" if p.site.key in held else "settled_and_reloaded"
        row=dict(case=i,script=p.script,ordinal=p.ordinal,section=p.section,site=list(p.site.key),
                 keyword_required=bool(p.keyword),input_ids=list(p.ids),result=status)
        if status=="settled_and_reloaded":
            row.update(cancelled=2,keyword_refusals=2 if p.keyword else 0,removed_npc_refused=True)
        cases.append(row)
    count=Counter(r["result"] for r in cases)
    binding=dict(bound_sites=len({p.site.key for p in plans}-held),held_sites=len(held),
                 bound_cases=55-count["held_private_binding"],keyword_cases_bound=0,keyword_cases_held=6)
    return dict(schema="stoneage.quest.exchange.private-joint.r1",binding=binding,
                cases=cases,results=dict(count),**joint.LIMITS)


class JointReceiptGate(unittest.TestCase):
    def test_preserves_held_cases(self):
        report=fixture()
        summary=joint.validate_receipt(report)
        self.assertEqual(summary["cases"],55)
        self.assertEqual(summary["settled_sections"],11)
        self.assertEqual(summary["settled_keyword_cases"],0)
        self.assertEqual(summary["settled_sites"],summary["binding"]["bound_sites"])
        self.assertEqual(summary["results"],{"settled_and_reloaded":49,"held_private_binding":6})
        self.assertEqual(summary["binding"]["keyword_cases_held"],6)

    def test_rejects_private_or_native_fields(self):
        for target in ("root","row","binding"):
            r=fixture()
            box=r if target=="root" else r["cases"][0] if target=="row" else r["binding"]
            box["private_word"]="synthetic"
            with self.assertRaises(ValueError):
                joint.validate_receipt(r)
        r=fixture();r["native_callback"]=True
        with self.assertRaises(ValueError):
            joint.validate_receipt(r)

    def test_rejects_wrong_or_reordered_cases(self):
        r=fixture()
        r["cases"][0],r["cases"][1]=r["cases"][1],r["cases"][0]
        with self.assertRaises(ValueError):
            joint.validate_receipt(r)
        r=fixture();r["cases"][0]["input_ids"].append(1)
        with self.assertRaises(ValueError):
            joint.validate_receipt(r)

    def test_rejects_fake_success_and_changed_totals(self):
        r=fixture();r["results"]["settled_and_reloaded"]+=1
        with self.assertRaises(ValueError):
            joint.validate_receipt(r)
        r=fixture();r["binding"]["bound_cases"]+=1
        with self.assertRaises(ValueError):
            joint.validate_receipt(r)
        r=fixture()
        row=next(x for x in r["cases"] if x["result"]=="settled_and_reloaded")
        row["removed_npc_refused"]=False
        with self.assertRaises(ValueError):
            joint.validate_receipt(r)
