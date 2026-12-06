"""Version-bound EXP configuration for the recovered25 offline runtime.

Row order follows the existing LoadEXP -> CHAR_GetLevelExp(level+1)
evidence. Do not use this later per-level table for the legacy cumulative
profile, or infer a level cap/rebirth rule from its row count.
"""
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

from tools.stoneage_exp_probe import file_sha256, parse_exp, parse_setup
from tools.stoneage_player_growth_model import PER_LEVEL_EXP

SOURCE_SHA256 = "567569dce769ef6a2ae282297890bb5619cbb418acf2987a8b00062e0e137240"
SOURCE_BYTES = 2368
SOURCE_ROWS = 199


@dataclass(frozen=True)
class Recovered25ExpRuntime:
    """In-memory thresholds only; no original table payload is exported."""
    values: tuple[int, ...]
    source_sha256: str
    source_version: str = "recovered25"
    profile: str = PER_LEVEL_EXP

    def __post_init__(self):
        if self.source_version != "recovered25" or self.profile != PER_LEVEL_EXP:
            raise ValueError("recovered25 EXP source/profile mismatch")
        if len(self.values) < 2 or self.values[0] != 0 or any(
            type(v) is not int or v <= 0 for v in self.values[1:]
        ):
            raise ValueError("invalid recovered25 EXP row sequence")

    def threshold(self, level: int) -> int:
        """Current level L -> row L+1, with 1-based source indexing."""
        if type(level) is not int or not 1 <= level < len(self.values):
            raise ValueError("EXP threshold outside available source rows")
        return self.values[level]

    def thresholds(self) -> Mapping[int, int]:
        """Current-level keys consumed by existing progression settlement."""
        return MappingProxyType({level: self.threshold(level)
                                 for level in range(1, len(self.values))})


def load_recovered25_exp_runtime(*, data_dir: Path, setup: Path) -> Recovered25ExpRuntime:
    data_dir, setup = Path(data_dir), Path(setup)
    if not data_dir.is_dir() or not setup.is_file():
        raise ValueError("recovered25 EXP requires configured source directory and setup")
    configured = parse_setup(setup).get("USEREXP")
    if not configured:
        raise ValueError("USEREXP is missing; no fallback EXP file")
    path = data_dir / Path(configured.replace("\\", "/")).name
    if not path.is_file():
        raise ValueError("configured USEREXP file is missing")
    digest = file_sha256(path)
    if path.stat().st_size != SOURCE_BYTES or digest != SOURCE_SHA256:
        raise ValueError("recovered25 EXP source fingerprint mismatch")
    rows, malformed = parse_exp(path)
    if malformed or len(rows) != SOURCE_ROWS:
        raise ValueError("recovered25 EXP source row count/format mismatch")
    return Recovered25ExpRuntime(tuple(value for _, value in rows), digest)
