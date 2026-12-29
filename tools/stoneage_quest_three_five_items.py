"""Exact configured item views for the 3/5 chain, evidence only.

2416 and 2448 share a graphic but have different original rows. Do not use
image identity as item identity, or the item's level as a quest requirement.
No item creation, equipment effect, quest admission or save mutation.
"""
from hashlib import sha256
import json
from types import MappingProxyType

from tools import stoneage_quest_exchange_runtime as exchange
from tools.stoneage_quest_exchange_audit import REPORTS, require
from tools.stoneage_quest_exchange_initialization import SHARD, read
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_two_items import _BACKUP, _file

REPORT = "STONEAGE-QUEST27-AXE-LETTER-EVENT3-5-SOURCE-R1.json"
# Configured row, alternate row, graphic, type, level.
ROWS = MappingProxyType({
    2416: (1999, 2394, 20041, 1, 20),
    2423: (2006, 2401, 24222, 16, 0),
    2448: (2031, 2426, 20041, 1, 25),
})


def _sources():
    report = _load(REPORT, REPORTS["27"])
    shard = json.loads(read(SHARD))
    require(shard["source_itemset_rows_sha256_provenance"] == exchange.EXPECTED["data/itemset.txt"][1]
            and shard["source_itemset0710_rows_sha256_provenance"] == _BACKUP
            and shard["column_labels"][:8] == ["item_id", "source_a_complete_row_sha256_if_present",
                "source_b_complete_row_sha256", "source_a_image_no_if_present", "source_b_image_no",
                "source_b_cost_raw", "source_b_type_raw", "source_b_level_raw"],
            "different 3/5 item table identity")
    result = {}
    for n, (line, alternate, graphic, kind, level) in ROWS.items():
        item, = [row for row in report["source_items"] if row["item_ID"] == n]
        pair, = [row for row in shard["rows"] if row[0] == n]
        digest = pair[1]
        require(type(item["item_ID"]) is type(pair[0]) is int
                and type(digest) is str and len(digest) == 64
                and all(c in "0123456789abcdef" for c in digest)
                and pair[2] == digest and pair[10] == []
                and all(type(v) is int and v == graphic for v in pair[3:5])
                and pair[6:8] == [str(kind), str(level)], "conflicting 3/5 original rows")
        for ref, (table, expected) in zip(item["source_rows"],
                                         (("itemset.txt", line), ("itemset0710.txt", alternate)),
                                         strict=True):
            require(ref["table"] == table and type(ref["row"]) is int and ref["row"] == expected
                    and ref["sha256"] == digest and type(ref["image_alias"]) is int
                    and ref["image_alias"] == graphic, "different 3/5 row reference")
        result[n] = line, digest, graphic
    require(len({v[1] for v in result.values()}) == 3, "ambiguous item identity")
    return result


def _view(n, source, record):
    line, digest, image = source
    actual, _, body, cells = record
    ix = exchange.INDEX
    require(type(n) is int and n in ROWS and type(actual) is int and actual == line == ROWS[n][0]
            and image == ROWS[n][2] and sha256(body).hexdigest() == digest and len(cells) == 94
            and not any(cells[ix[k]] for k in ("initfunc", "upinums", "campile")),
            "different 3/5 item or unsupported initialization")
    name = cells[ix["name"]].decode("cp950", "strict").strip()
    numbers = {k: int(cells[ix[k]]) for k in ("id", "imagenumber", "type", "level")
               if cells[ix[k]].isdigit()}
    require(name and name.isprintable() and numbers == dict(id=n, imagenumber=image,
                type=ROWS[n][3], level=ROWS[n][4]), "different 3/5 item descriptors")
    return dict(name=name, image_alias=image, raw_type=numbers["type"],
                raw_level=numbers["level"], source_row_sha256=digest)


def views(setup, itemset):
    """Bind all three original configured rows, or admit none."""
    try:
        sources = _sources()
        exchange.check_setup(_file(setup, "setup.cf"))
        items, count = exchange.parse_items(_file(itemset, "data/itemset.txt"))
        require(len(items) == count == 13252, "different configured item count")
        return {n: _view(n, sources[n], items[n]) for n in ROWS}
    except (AttributeError, IndexError, KeyError, OSError, TypeError, ValueError):
        raise ValueError("3、5 号任务物品资料未通过核对。") from None


def private_check(setup, itemset):
    """Export numeric-only receipts, not original strings or item instances."""
    result = views(setup, itemset)
    return dict(rows=[dict(id=n, **{k: v for k, v in result[n].items() if k != "name"})
                      for n in ROWS],
                distinct_original_items=3, distinct_graphics=2,
                initfunc_upinums_campile_blank=True,
                item_created=False, equipment_effect_verified=False,
                quest_enabled=False, save_modified=False)
