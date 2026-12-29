"""The two dialogs must identify every debit and credit without collapsing IDs."""
from dataclasses import replace
import unittest
from tools import stoneage_quest_exchange_runtime as exchange


class Confirmation(unittest.TestCase):
    def test_all_55_inputs_and_four_issues_keep_their_totals(self):
        rows=list(exchange.catalogue().values()) + [plan for _,plan in exchange.ticket_issues().values()]
        self.assertEqual(len(rows),59)
        for p in rows:
            labels=tuple(f"item{n}" for n in (*p.ids,*p.requested))
            quote=exchange.Quote(p,"revision",labels,())
            first=exchange.describe(exchange.Prompt(quote,1))
            self.assertEqual(first,exchange.describe(exchange.Prompt(quote,2)))
            for n in (*p.ids,*p.requested):
                self.assertIn(f"item{n}（{n}）",first)
            self.assertIn(f"全部 {len(p.ids)} 件" if p.ids else "无需交出",first)
            self.assertNotIn(p.script,first)

    def test_equal_names_keep_distinct_ids_and_separated_runs_in_order(self):
        p=replace(next(iter(exchange.catalogue().values())),ids=(111,111,222,111),requested=(333,))
        q=exchange.Quote(p,"r",("a",)*5,())
        detail=exchange.describe(exchange.Prompt(q,1))
        self.assertIn("a（111）×2、a（222）×1、a（111）×1",detail)
        self.assertIn("获得  a（333）×1",detail)
        with self.assertRaises(ValueError):
            exchange.describe(exchange.Prompt(replace(q,names=q.names[:-1]),1))
