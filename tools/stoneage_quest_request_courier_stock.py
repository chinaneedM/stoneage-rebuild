"""Read-only check of the eight second-stage courier materials in 15 lists.

The public receipt uses the retained order and prices. With --root, replay
only the PC list builder and its parsers. Use active table rows for numeric
lookups and anonymous markers for text. Count a position only at append.
No NPC session, selection, purchase, service or player state is involved.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct

from tools.stoneage_character_npc_world_census import CARRIER, ROOT, read, require
from tools.stoneage_quest_exchange_audit import NPC as CATALOGUE
from tools.stoneage_quest_exchange_inputs import EXPECTED, INDEX, check_setup, checked, parse_items
from tools.stoneage_quest_exchange_probe import EXE_EXPECTED_SHA, RAM, Probe, digest, symbols
from tools.stoneage_quest_request_relay import serialize
from tools.stoneage_quest_request_ticket_service import ARG, OUT, _Counter
from tools.stoneage_transport_usage_probe import merge_file

SOURCE = ROOT / "STONEAGE-ITEM-EQUIPMENT-SHOP-MODULE-01-224-SOURCE-ITEMLISTS-191-CREATE-REFERENCES-R1.json"
SOURCE_SHA = "6afe397caba0be88361ae562e9f724ecf8c749a0a517486dfdcc54351cc2d3d4"
PRICES = {11810: 22, 11800: 26, 12020: 1, 12040: 1, 2346: 30, 12212: 20, 12156: 15, 12172: 15}
# The full private trace records [item, level, display price, graphic] at
# every append. The public source also permits checking the whole ID order.
TRACE = "0a39175f6efa5d1f673c3d97e2aa41301b9b808c9a29ef68a50030d1d6ecaca9"
ORDER = "586b596649e706de0ac7c216f9e6cf8f5022eaca10b84903dced756407fd16b4"
OBS = "e318be19c43ee814971397bb2f2d1713ae9c98725d79579256fb938c1dca6944"
FIELDS = {"_ITEM_getcostFromITEMtabl": "cost", "_ITEM_getlevelFromITEMtabl": "level",
          "_ITEM_getgraNoFromITEMtabl": "imagenumber"}


def _sources():
    raw = SOURCE.read_bytes()
    require(sha256(raw).hexdigest() == SOURCE_SHA, "different shop index")
    source = json.loads(raw)
    arguments = source["shop_argument_rows"]
    require(source["source_original_mixed25_community_RAR_SHA256"] == CARRIER
            and source["ranges_parsed_only_as_candidate_inclusive_intervals"]
            and len(arguments) == 224, "shop index scope")
    files = {path: (size, pin) for path, size, pin, *_ in read(CATALOGUE)["source_files"]}
    bindings = {}
    for index, row in enumerate(arguments):
        candidates = row["expanded_candidate_IDs_not_proven_runtime"]
        if not PRICES.keys() & set(candidates):
            continue
        path = row["path"]
        require(files[path][1] == row["source_sha256"] and row["source_buy_rate_text"] == "1.0"
                and not row["explicit_numeric_item_ID_count"] and row["range_expressions_literal"],
                "different range source")
        bindings[index] = ("data/npc/" + path, files[path], candidates)
    require(len(bindings) == len({p for p, _, _ in bindings.values()}) == 15, "range selection")
    return bindings


class _Stock(Probe):
    native_functions = frozenset({"_NPC_GetItemList", "_NPC_ItemStrStr",
                                  "_NPC_Util_GetStrFromStrWithDelim",
                                  "_getStringFromIndexWithDelim_body", "_strcpysafe"})

    def visit(self, cpu, pc, size, user):
        name = self.names.get(pc)
        if pc in self.allowed and name is None:
            return
        sp = cpu.reg_read(self.sp)
        ret, a, b, c, level, price, graphic = struct.unpack("<7I", cpu.mem_read(sp, 28))
        if pc in self.allowed:
            if name == "_NPC_ItemStrStr":
                require(a == self.current and struct.unpack("<d", cpu.mem_read(sp+8, 8)) == (1.0,),
                        "different listing or rate")
            elif name == "_NPC_Util_GetStrFromStrWithDelim":
                require(self.string(a) == self.script, "wrong argument")
                self.keys.append(self.string(b))
            return super().visit(cpu, pc, size, user)

        require(ret in self.allowed, "unexpected list caller")
        value = 0
        if name == "_atof":
            require(self.string(a) == b"1.0", "different rate")
            _Counter._rate(cpu, self.string(a))
        elif name == "__ITEM_getNameFromNumber":
            require(self.current is None and c in self.table and self.table[c][-1][INDEX["name"]],
                    "unresolved active item")
            self.current = c
            value = RAM + 64
        elif name in FIELDS:
            require(a == self.current, "different numeric lookup")
            value = int(self.table[a][-1][INDEX[FIELDS[name]]])
        elif name == "_ITEM_getItemInfoFromNumber":
            require(a == self.current, "different description lookup")
            value = RAM + 64
        elif name == "_makeEscapeString":
            require(not self.string(a), "nonempty text fixture")
            self.write(b, b"\0")
            value = b
        elif name == "_sprintf":
            require(self.current is not None and self.formatted is None, "unpaired list format")
            self.formatted = [self.current, level, price, graphic]
            self.write(a, b"x\0")
            value = 1
        elif name == "_strncat":
            require(a == OUT and self.string(b) == b"x" and c == 32768 and self.formatted is not None,
                    "unpaired list append")
            self.write(a, self.string(a) + b"x\0")
            self.listing.append(self.formatted)
            self.formatted = self.current = None
            value = a
        else:
            require(name in {"___chkstk", "_memset", "_strlen", "_strstr", "_strcpy", "_strchr",
                             "_atoi", "_strcmp"}, "unexpected list dependency")
            return super().visit(cpu, pc, size, user)
        cpu.reg_write(self.ax, value)
        cpu.reg_write(self.sp, sp + 4)
        cpu.reg_write(self.ip, ret)

    def observe(self, script):
        require(0 < len(script) < OUT - ARG and b"\0" not in script, "argument length")
        self.reset(script, {})
        self.current = self.formatted = None
        self.keys, self.listing = [], []
        self.write(ARG, script + b"\0")
        self.invoke("_NPC_GetItemList", ARG, OUT)
        require(self.boundary == "return" and self.cpu.reg_read(self.ax) == 0
                and self.keys == [b"buy_rate", b"ItemList"] and self.current is None
                and self.calls["_NPC_ItemStrStr"] == len(self.listing)
                and self.string(OUT) == b"x"*len(self.listing), "incomplete stock trace")
        return self.listing


def _measure(root, bindings):
    raw = checked(root, "gmsv.exe", (1897867, EXE_EXPECTED_SHA))
    check_setup(checked(root, "setup.cf", EXPECTED["setup.cf"]))
    table, _ = parse_items(checked(root, "data/itemset.txt", EXPECTED["data/itemset.txt"]))
    probe = _Stock(raw, symbols(raw))
    probe.table = table
    trace = []
    for index, (path, pin, _) in bindings.items():
        checked(root, path, pin)
        trace.append([index, probe.observe(merge_file(root / path))])
    return trace


def _summary(bindings, trace):
    if trace is None:
        # The retained private ID sequence matched each candidate list.
        order = [[i, ids] for i, (_, _, ids) in bindings.items()]
        prices = {(i, p): PRICES[n] for i, ids in order for p, n in enumerate(ids, 1) if n in PRICES}
    else:
        require(digest(trace) == TRACE, "different stock trace")
        order = [[i, [v[0] for v in listing]] for i, listing in trace]
        prices = {(i, p): v[2] for i, listing in trace for p, v in enumerate(listing, 1)}
    require(digest(order) == ORDER, "different stock order")
    lists, rows = [], []
    for i, ids in order:
        expected = bindings[i][2]
        lists.append(dict(argument_index=i, candidate_count=len(expected), listed_count=len(ids),
                          same_order=expected == ids))
        for p, item in enumerate(ids, 1):
            if item in PRICES:
                rows.append(dict(argument_index=i, item=item, position=p, display_price=prices[i, p]))
    return dict(lists=lists, rows=rows, positions=sum(len(ids) for _, ids in order),
                distinct_items=len({n for _, ids in order for n in ids}),
                material_count=len({row["item"] for row in rows}), material_positions=len(rows))


def report(root=None):
    bindings = _sources()
    trace = None if root is None else _measure(Path(root).resolve(), bindings)
    result = _summary(bindings, trace)
    require(digest(result) == OBS, "different stock receipt")
    return dict(schema="stoneage.quest.request-courier-stock.r1", source_sha256=SOURCE_SHA,
                carrier_sha256=EXE_EXPECTED_SHA, itemset_sha256=EXPECTED["data/itemset.txt"][1],
                trace_sha256=TRACE, order_sha256=ORDER, observations_sha256=OBS,
                argument_index_base=0, position_base=1, buy_list_rate=1.0, **result,
                limits=dict(original_text_rendered=False, live_stock=False, client_display=False,
                            selection=False, purchase=False, debit=False, inventory_mutation=False,
                            courier_delivery=False, player_write=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path)
    print(serialize(report(cli.parse_args().root)))
