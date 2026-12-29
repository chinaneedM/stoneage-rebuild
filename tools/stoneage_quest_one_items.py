"""Display-only event 1 items. No item function, inventory mutation or save."""
from hashlib import sha256
import json
from types import MappingProxyType

from tools import stoneage_quest_exchange_runtime as exchange
from tools.stoneage_quest_exchange_audit import REPORTS, require
from tools.stoneage_quest_exchange_initialization import SHARD, read
from tools.stoneage_quest_exchange_sites import _load
from tools.stoneage_quest_two_items import _BACKUP, _file


REPORT = "STONEAGE-QUEST28-HERB-MEDICINE-FOUR-SCENES-SOURCE-R1.json"
ITEM = MappingProxyType({1: 2427, 2: 2401})
# Physical lines in the configured and alternate tables, image, type, level.
_ROWS = MappingProxyType({2401: (1984, 2379, 23030, 16, 0), 2427: (2010, 2405, 22002, 15, 10)})


def _digest(value):
    return type(value) is str and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def _sources():
    """Match exactly two of QUEST28's nine items to both indexed table rows."""
    report = _load(REPORT, REPORTS["28"])
    shard = json.loads(read(SHARD))
    require(shard["source_itemset_rows_sha256_provenance"] == exchange.EXPECTED["data/itemset.txt"][1]
            and shard["source_itemset0710_rows_sha256_provenance"] == _BACKUP
            and shard["column_labels"][:8] == ["item_id", "source_a_complete_row_sha256_if_present",
                "source_b_complete_row_sha256", "source_a_image_no_if_present", "source_b_image_no",
                "source_b_cost_raw", "source_b_type_raw", "source_b_level_raw"],
            "different event 1 table index")
    items = [r for r in report["source_items"] if r["item_ID"] in _ROWS]
    pairs = [r for r in shard["rows"] if r[0] in _ROWS]
    result = {}
    for n, item, pair in zip(_ROWS, items, pairs, strict=True):
        line, backup, image, kind, level = _ROWS[n]
        digest = pair[1]
        require(type(item["item_ID"]) is int and type(pair[0]) is int and item["item_ID"] == pair[0] == n
                and _digest(digest) and pair[2] == digest and pair[10] == []
                and all(type(v) is int and v == image for v in pair[3:5])
                and pair[6:8] == [str(kind), str(level)], "conflicting event 1 item rows")
        for ref, (table, expected) in zip(item["source_rows"],
                                         (("itemset.txt", line), ("itemset0710.txt", backup)), strict=True):
            require(ref["table"] == table and type(ref["row"]) is int and ref["row"] == expected
                    and ref["sha256"] == digest and type(ref["image_alias"]) is int
                    and ref["image_alias"] == image, "different event 1 item source")
        result[n] = line, digest, image
    return result


def _view(n, source, record):
    line, digest, image = source
    actual, _, body, cells = record
    ix = exchange.INDEX
    require(type(n) is int and n in _ROWS and type(actual) is int and actual == line == _ROWS[n][0]
            and image == _ROWS[n][2] and sha256(body).hexdigest() == digest and len(cells) == 94
            and not any(cells[ix[k]] for k in ("initfunc", "upinums", "campile")),
            "different event 1 item or unsupported unit")
    # Use configured cells. Neither the alternate table nor any callback
    # supplies a display value, and the reward's level is not a player gate.
    name = cells[ix["name"]].decode("cp950", "strict").strip()
    numbers = {k: int(cells[ix[k]]) for k in ("id", "imagenumber", "type", "level")
               if cells[ix[k]].isdigit()}
    require(name and name.isprintable() and numbers == dict(id=n, imagenumber=image, type=_ROWS[n][3],
                                                            level=_ROWS[n][4]), "different event 1 descriptors")
    return dict(name=name, image_alias=numbers["imagenumber"], raw_type=numbers["type"],
                raw_level=numbers["level"], source_row_sha256=digest)


def views(setup, itemset):
    """Bind both configured names together without returning any control fields."""
    try:
        sources = _sources()
        exchange.check_setup(_file(setup, "setup.cf"))
        items, count = exchange.parse_items(_file(itemset, "data/itemset.txt"))
        require(len(items) == count == 13252, "different configured item count")
        return {n: _view(n, sources[n], items[n]) for n in _ROWS}
    except (AttributeError, IndexError, KeyError, OSError, TypeError, ValueError):
        raise ValueError("1 号任务的物品资料未通过核对。") from None


def marked(items, home, number):
    """Copy one bound view and identify its issuing station and birth."""
    require(type(home) is int and home in (3, 4) and type(number) is int and number in ITEM,
            "invalid event 1 origin")
    n = ITEM[number]
    require(len(items) == 2 and all(type(k) is int and k in _ROWS for k in items), "wrong event 1 item set")
    view = items[n]
    keys = ("image_alias", "raw_type", "raw_level")
    require(set(view) == {"name", "source_row_sha256", *keys}
            and type(view["name"]) is str and view["name"].strip() and view["name"].isprintable()
            and _digest(view["source_row_sha256"])
            and all(type(view[k]) is int and view[k] == v for k, v in zip(keys, _ROWS[n][2:], strict=True)),
            "wrong event 1 item view")
    return dict(view, quest_one_station=number, quest_one_birth=home)
