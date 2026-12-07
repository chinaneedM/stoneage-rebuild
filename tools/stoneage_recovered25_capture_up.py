"""Recovered25 battle-use capture boosters from the selected item master."""

from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

from tools.stoneage_attack_magic_crosslink_probe import _active_itemset_path
from tools.stoneage_cooking_source import source_rows
from tools.stoneage_item_effect_model import parse_capture_up_option
from tools.stoneage_world37_capture_required_table import MASTER_SHA, sha


@dataclass(frozen=True)
class Recovered25SelfCaptureUpItems:
    base_power_by_item_id: Mapping[int, int]

    def validate_roll(self, item_id: int, power: int | None) -> int:
        base = self.base_power_by_item_id[item_id]
        minimum = base * 9 // 10
        # The source roll uses the fractional width before truncating the result.
        # All WORLD35 endpoint traces agree, including base 6 reaching power 7.
        maximum = minimum + (base + 4) // 5
        if type(power) is not int or not minimum <= power <= maximum:
            raise ValueError("capture-up power roll outside the source range")
        return power


def load_recovered25_self_capture_up_items(
    data_dir: Path, setup: Path,
) -> Recovered25SelfCaptureUpItems:
    master = _active_itemset_path(data_dir, setup)
    raw = master.read_bytes()
    if sha(raw) != MASTER_SHA["itemset.txt"]:
        raise ValueError("recovered25 capture-up item master fingerprint mismatch")
    items = {}
    for _, _, row in source_rows(raw, 94):
        # WORLD35 verified battle-only SELF rows separately from the teammate item.
        if row[10] != b"ITEM_useCaptureUp" or tuple(int(field) for field in row[19:22]) != (20, 1, 0):
            continue
        item_id = int(row[16])
        power = parse_capture_up_option(row[3].decode("ascii"))
        if item_id in items or power <= 0:
            raise ValueError("recovered25 capture-up item row drift")
        items[item_id] = power
    if len(items) != 25:
        raise ValueError("recovered25 self capture-up item count drift")
    return Recovered25SelfCaptureUpItems(MappingProxyType(items))
