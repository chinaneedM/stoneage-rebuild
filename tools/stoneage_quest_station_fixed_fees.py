"""Two isolated fee controls. Bind the original offer before varying synthetic funds."""
import argparse
from pathlib import Path

from tools import stoneage_quest_currency_coverage as currency
from tools import stoneage_quest_request_unnumbered_issues as anonymous
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_garuna import GarunaProbe
from tools.stoneage_quest_request_probe import Start, compact, digest, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize

SITES = {
    111: ("giiru/event/giruev2_1", "REQUEST", 18, 1000, 2527, [0,12,234], Start(end=(27,))),
    321: ("poru/mary11", "ACCEPT", 13, 50, 18560, [0,12,235], Start()),
}


def targets():
    base = currency.current.report()
    fees = currency._source(_load(currency.NAME, currency.PIN), frozen_catalogue()["source_event_blocks"],
                            base["entries"])
    request, = [r for r in anonymous.report()["entries"] if r["opening"]["position"] == ["observations",111]]
    preview, = [r for r in currency.current.ordinary.report()["entries"] if r["index"] == 321]
    by_site = {}
    for i, (path, role, line, price, item, header, state) in SITES.items():
        src, = [r for r in fees if r["script"] == path and r["ordinal"] == 0]
        old = request if i == 111 else preview
        require(src["directive"] == "DelStone" and src["line"] == line and src["fixed"] == price
                and src["role"] == role and src["number"] == -1 and src["section"] == old["section"]
                and old["script"] == path and old["group"] == 1 and old["ordinal"] == 0
                and old["header"] == header and old["before"] == [[],[],list(state.end),1,20]
                and frozen_catalogue()["source_event_blocks"][src["catalogue_index"]]["item_numeric_refs"]["GetItem"]
                == [item], "wrong fixed fee")
        by_site[i] = dict(script=path, role=role, section=src["section"], trace=src["trace"], line=line,
                          price=price, item=item, header=header, before=old["before"], earlier=digest(old))
    return by_site


def cases(price):
    for tag, gold in (("baseline", 99), ("short", price-1), ("exact", price), ("extra", price+1)):
        yield tag, gold, 4, None
    yield "decline", price, 8, None
    for fault in ("factory", "insert"):
        yield fault, price, 4, fault


class FeeCheck(GarunaProbe):
    allowed_flags = frozenset({27})

    def stage(self, script, bag, work, header=None, reply=None, fault=None):
        before, funds = self.state(bag), self.gold
        row, post, work = self.step(script, bag, work, header, reply, fault)
        require(row["stop"] == "return", "callback stopped")
        if (header, reply) != self.decision:
            require(not any((row["writes"], row["prices"], self.ops)) and before == self.state(post)
                    and funds == self.gold, "unconfirmed debit")
        require((not row["writes"] and not row["prices"] and funds == self.gold) or
                (row["writes"] == [self.gold] and row["prices"] == [self.price]
                 and funds-self.gold == self.price), "wrong debit")
        row.update(ops=self.ops, state=self.state(post), balance=self.gold)
        return row, post, work


def measure(probe, script, index, ref, spec):
    tag, funds, option, fault = spec
    probe.fixture_gold = funds
    probe.price = ref["price"]
    probe.display_numbers = (probe.price,)
    probe.decision = ([0,12,234], 4) if ref["role"] == "REQUEST" else ([0,1,430], 1)
    trace, _, _ = talk(probe, script, *probe.start(SITES[index][-1]), option=option, fault=fault)
    row = compact(trace)
    phases = trace["phases"]
    require(phases[0]["header"] == ref["header"] and row["selected"][0] == [0,1]
            and phases[0]["state"] == ref["before"] and row["replies"][0] == option
            and row["requested"] in ([], [ref["item"]]) and not row["cleared"], "different opening or item")
    row["balances"] = [[p["prices"], p["writes"], p["balance"]] for p in phases]
    return row


def verify(root):
    sites = targets()
    raw, scripts = sources(root, (r["script"] for r in sites.values()))
    names = symbols(raw)
    records, failed = [], []
    for i, ref in sites.items():
        for spec in cases(ref["price"]):
            def trial():
                return measure(FeeCheck(raw, names), scripts[ref["script"]], i, ref, spec)
            try:
                row = trial()
                require(serialize(trial()) == serialize(row), "different repeat")
            except ValueError as exc:
                safe = {"callback stopped", "unconfirmed debit", "wrong debit", "different opening or item",
                        "different repeat", "unreviewed task flag", "unused fault", "unknown task window",
                        "unrecognized display number"}
                failed.append([i,spec[0]])
                print("FEE_UNRESOLVED", i, spec[0], str(exc) if str(exc) in safe else "unverified", flush=True)
                continue
            record = [i, digest(ref), *spec, row]
            records.append(record)
            print("FEE_REPLY " + serialize(record), flush=True)
    require(not failed, f"unverified fee inputs {failed}")
    return dict(schema="stoneage.quest.fixed-fees.r1", rows=len(records), repeat=2, sha256=digest(records),
                player_write=False, live_wallet=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    print("FEE_SUMMARY " + serialize(verify(parser.parse_args().root)))
