"""Bind the recovered25 compiled capture requirements to inventory slots."""

from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

from tools.stoneage_singleplayer_domain import InventoryItem, InventorySlot
from tools.stoneage_world37_capture_required_table import (
    EXE_EXPECTED_SHA, pe_reader, read_compiled_rows, sha,
)


@dataclass(frozen=True)
class Recovered25CaptureItems:
    required_by_template_id: Mapping[int, tuple[int, ...]]

    def slots_for_capture(
        self, template_id: int, inventory: Mapping[InventorySlot, InventoryItem]
    ) -> tuple[InventorySlot, ...] | None:
        """Return all matching slots in source order, or None for a missing item."""
        inventory_slots = sorted(inventory.items())
        required_slots = []
        for item_id in self.required_by_template_id.get(template_id, ()):
            copies = [slot for slot, item in inventory_slots if item.template_id.value == item_id]
            if not copies:
                return None
            required_slots.extend(copies)
        return tuple(required_slots)


def load_recovered25_capture_items(exe_path: Path) -> Recovered25CaptureItems:
    exe = Path(exe_path).read_bytes()
    if sha(exe) != EXE_EXPECTED_SHA:
        raise ValueError("recovered25 capture item executable fingerprint mismatch")
    rows, _ = read_compiled_rows(pe_reader(exe))
    requirements = {row["char_int_key_53_value"]: tuple(row["required_item_id_candidates"])
                    for row in rows}
    if len(requirements) != len(rows) or any(len(set(ids)) != len(ids) for ids in requirements.values()):
        raise ValueError("recovered25 capture item table has duplicate entries")
    return Recovered25CaptureItems(MappingProxyType(requirements))
