"""Replay the eight displayed offers with the original empty bag and 99 units."""
import argparse
from pathlib import Path

from tools import stoneage_quest_currency_coverage as currency
from tools import stoneage_quest_request_minus_openings as openings
from tools import stoneage_quest_station_ordinary_inputs as ordinary
from tools.stoneage_quest_exchange_audit import frozen_catalogue, require
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_request_probe import RequestProbe, compact, digest, sources, symbols, talk
from tools.stoneage_quest_request_relay import serialize

PIN = "1111358876814fe07bd19b003191587d0ff31dbb3357ebbe58547bb7e6fea0d7"


def targets():
    manifest = openings.collect()
    approved = openings._targets()
    trials = list(openings._cases(openings._keys(approved), manifest["inputs"]))
    blocks = frozen_catalogue()["source_event_blocks"]
    base = currency.current.report()
    charges = currency._source(_load(currency.NAME, currency.PIN), blocks, base["entries"])
    fees = {(r["script"],r["ordinal"]):r for r in charges if r["multiplier"] is not None}
    refs, pins = {}, []
    for s in currency.tickets.report()["entries"]:
        if not s["display"]:
            continue
        i = s["index"]
        key, tag, actor, word = trials[i]
        scan = manifest["scans"][i]
        declaration = fees.pop(key[:2])
        original = manifest["inputs"][s["input_index"]]
        require(key == (s["script"],s["ordinal"],1) and tag == "standard" and not word
                and s["before"] == openings._post(actor) == [[],[],[],actor.level,20]
                and s["fixture_gold"] == 99 and original == [[],[],[],actor.level]
                and s["section"] == declaration["section"] and s["physical_selected"] == list(key[1:])
                and s["display"] == [declaration["multiplier"]*actor.level]
                and scan == [scan[0],1,[0,12,235],s["display"]] and digest(scan) == s["trace"],
                "different initial quote or condition")
        refs[i] = s, actor, scan, declaration
        pins.append([i,key,original,scan])
    require(not fees and tuple(refs) == ordinary.EXCLUDED and digest(pins) == PIN, "different displayed inputs")
    return refs, approved, manifest


class QuoteCheck(RequestProbe):
    def stage(self, script, bag, work, header=None, reply=None, fault=None):
        old = self.state(bag)
        balance = self.gold
        phase, post, work = self.step(script, bag, work, header, reply, fault)
        require(phase["stop"] == "return" and not phase["cleared"]
                and all(n == self.price for n in phase["prices"]), "unexpected quote or stop")
        if header != [0,1,430] or reply != 1:
            require(not self.ops and old == self.state(post) and not phase["writes"]
                    and balance == self.gold, "early payment")
        else:
            require((phase["writes"] == [self.gold] and balance-self.gold == self.price)
                    or (not phase["writes"] and self.gold == balance), "different balance")
        phase.update(ops=self.ops, state=self.state(post), balance=self.gold)
        return phase, post, work


def _observe(probe, script, target, option):
    r, actor, scan, _ = target
    probe.price, = r["display"]
    probe.display_numbers = (probe.price,)
    trace, _, _ = talk(probe, script, *probe.start(actor), option=option)
    row = compact(trace)
    first = trace["phases"][0]
    require(first["header"] == scan[2] and first["checks"] == scan[0]*2
            and first["returns"]["ExChangeManEventCheck"] == ([-1]*(len(scan[0])-1)+[1])*2
            and first["prices"] == scan[3] and first["state"] == r["before"]
            and row["selected"][0] == r["physical_selected"] and row["replies"][0] == option
            and row["requested"] in ([],r["item_refs"]), "unmatched quote")
    row["balances"] = [[p["prices"],p["writes"],p["balance"]] for p in trace["phases"]]
    return row


def verify(root):
    refs, approved, manifest = targets()
    raw, scripts = sources(root, (p for p,_ in approved))
    inputs, _ = openings._read(scripts, approved)
    require(serialize(inputs) == serialize(manifest["inputs"]), "different source inputs")
    names = symbols(raw)
    records, failed = [], []
    for i, target in refs.items():
        ref, _, scan, src = target

        def trial():
            return [_observe(QuoteCheck(raw,names), scripts[ref["script"]], target, option) for option in (4,8)]

        try:
            responses = trial()
            require(serialize(responses) == serialize(trial()), "different repeat")
        except ValueError as exc:
            safe = {"different repeat", "different balance", "unmatched quote", "early payment",
                    "unexpected quote or stop", "unrecognized display number", "unknown display format"}
            print("QUOTE_UNRESOLVED",i,str(exc) if str(exc) in safe else "unverified",flush=True)
            failed.append(i)
            continue
        record = [i,digest([src["trace"],ref["before"],scan,ref["fixture_gold"]]),*responses]
        records.append(record)
        print("QUOTE_REPLY "+serialize(record),flush=True)
    require(not failed, f"unverified quote inputs {failed}")
    return dict(schema="stoneage.quest.quoted-fees.r1", inputs=PIN, rows=len(records), repeat=2,
                sha256=digest(records), player_write=False, live_wallet=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    print("QUOTE_SUMMARY " + serialize(verify(parser.parse_args().root)))
