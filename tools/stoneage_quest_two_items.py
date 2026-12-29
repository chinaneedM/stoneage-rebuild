"""Event 2 display descriptors, independent of the ordinary exchange catalogue.

The two reports are already in the portable metadata set. Only the supplied
configured itemset can provide the local names. No inventory or quest action.
"""
from hashlib import sha256
import json
from pathlib import Path

from tools import stoneage_quest_exchange_runtime as exchange
from tools.stoneage_map_world_owner_migrate import ordinary
from tools.stoneage_quest_exchange_audit import REPORTS, require
from tools.stoneage_quest_exchange_initialization import SHARD, read
from tools.stoneage_quest_exchange_sites import _load


REPORT = "STONEAGE-QUEST26-SHELL-FLOWER-FLAG2-SOURCE-R1.json"
_BACKUP = "6d6d63fda59c6bda2f239fe18c9361b5c9da18c84f678b7cc95bde24544292fb"
_ROWS = ((2414, 1997, 2392, 24130), (2415, 1998, 2393, 24173))


def _sources():
    """Join physical lines and complete row digests in both tables."""
    items = _load(REPORT, REPORTS["26"])["source_items"]
    shard = json.loads(read(SHARD))
    require(shard["source_itemset_rows_sha256_provenance"] == exchange.EXPECTED["data/itemset.txt"][1]
            and shard["source_itemset0710_rows_sha256_provenance"] == _BACKUP
            and shard["column_labels"][:5] == ["item_id", "source_a_complete_row_sha256_if_present",
                "source_b_complete_row_sha256", "source_a_image_no_if_present", "source_b_image_no"],
            "different event 2 table index")
    pairs = [r for r in shard["rows"] if r[0] in (2414, 2415)]
    require(len(items) == len(pairs) == len(_ROWS), "missing or duplicate event 2 item")
    result = {}
    for (n, line, backup, image), item, pair in zip(_ROWS, items, pairs, strict=True):
        digest = pair[1]
        require(type(item["item_ID"]) is int and type(pair[0]) is int and item["item_ID"] == pair[0] == n
                and type(digest) is str and len(digest) == 64 and digest == pair[2]
                and all(type(i) is int and i == image for i in (pair[3], pair[4]))
                and pair[10] == [], "conflicting event 2 item rows")
        for ref, (table, expected) in zip(item["source_rows"],
                                         (("itemset.txt", line), ("itemset0710.txt", backup)), strict=True):
            require(ref["table"] == table and type(ref["row"]) is int and ref["row"] == expected
                    and ref["sha256"] == digest and type(ref["image_alias"]) is int
                    and ref["image_alias"] == image, "different event 2 item source")
        result[n] = line, digest, image
    return result


def _file(path, key):
    path = Path(path).absolute()
    for parent in reversed(path.parents):
        ordinary(parent)
    ordinary(path)
    return exchange._exact_file(path, exchange.EXPECTED[key])


def _view(n, source, record):
    line, digest, image = source
    actual, _, body, cells = record
    ix = exchange.INDEX
    require(actual == line and sha256(body).hexdigest() == digest
            and not any(cells[ix[k]] for k in ("initfunc", "upinums", "campile")),
            "different event 2 item or unsupported unit")
    # The index's cost/type/level columns describe the backup. Read the
    # configured row itself, without substituting alternate table fields.
    name = cells[ix["name"]].decode("cp950", "strict").strip()
    numbers = {k: int(cells[ix[k]]) for k in ("id", "imagenumber", "type", "level")
               if cells[ix[k]].isdigit()}
    require(name and numbers == dict(id=n, imagenumber=image, type=16, level=0),
            "different event 2 item descriptors")
    return dict(name=name, image_alias=numbers["imagenumber"], raw_type=numbers["type"],
                raw_level=numbers["level"], source_row_sha256=digest)


def views(setup, itemset):
    """Return both five-field views or fail without disclosing paths or text."""
    try:
        sources = _sources()
        exchange.check_setup(_file(setup, "setup.cf"))
        items, count = exchange.parse_items(_file(itemset, "data/itemset.txt"))
        require(len(items) == count == 13252, "different configured item count")
        return {n: _view(n, source, items[n]) for n, source in sources.items()}
    except (AttributeError, IndexError, KeyError, OSError, TypeError, ValueError):
        raise ValueError("2 号任务的物品资料未通过核对。") from None
