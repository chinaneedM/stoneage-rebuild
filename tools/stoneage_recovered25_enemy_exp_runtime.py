"""Same-bundle enemy base EXP for the recovered25 reference runtime."""

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from struct import pack, unpack

from tools.stoneage_enemy_spawn_model import SpawnedEnemy

EXE_SHA256 = "d5b08dbcbf9e8736ba8598e38e5901f123d2bff544a9cae53a9ff88ce1971e00"
TABLE_SHA256 = "5628cf2f28d4349fde3b59e85f71945b536457a0e604c8dc4098066884e19b0c"
TABLE_OFFSET = 1520992
TABLE_ROWS = 200
RANK_BONUSES = (2.5, 2.0, 1.5, 1.0, 0.5, 0.0)


@dataclass(frozen=True)
class Recovered25EnemyExpRuntime:
    values: tuple[int, ...]

    def calculate(self, level: int, rank: int, modifier_sum: int, rare: int) -> int:
        if not 1 <= level <= len(self.values):
            return 0
        bonus = RANK_BONUSES[rank if 0 <= rank < len(RANK_BONUSES) else 0]
        # The compiled routine stores alpha in a 32-bit float before using it.
        alpha, = unpack("<f", pack("<f", modifier_sum / 100.0 + rare))
        return max(1, int(self.values[level - 1] + (bonus + alpha) * level))

    def spawn_reward(self, spawn: SpawnedEnemy) -> int:
        template = spawn.template
        if template.exp_modifier_sum is None or template.rare is None:
            raise ValueError("implicit enemy EXP requires the recovered template modifiers")
        return self.calculate(
            spawn.birth.level, spawn.birth.pet_rank, template.exp_modifier_sum, template.rare
        )


def load_recovered25_enemy_exp_runtime(exe_path: Path) -> Recovered25EnemyExpRuntime:
    raw = Path(exe_path).read_bytes()
    if sha256(raw).hexdigest() != EXE_SHA256:
        raise ValueError("recovered25 enemy EXP executable fingerprint mismatch")
    table = raw[TABLE_OFFSET:TABLE_OFFSET + TABLE_ROWS * 4]
    if sha256(table).hexdigest() != TABLE_SHA256:
        raise ValueError("recovered25 enemy EXP table fingerprint mismatch")
    return Recovered25EnemyExpRuntime(unpack(f"<{TABLE_ROWS}i", table))
