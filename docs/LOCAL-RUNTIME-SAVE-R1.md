# Local Runtime Save R1

## Status

**DESIGN / IMPLEMENTED.** This document defines the versioned single-player save envelope used above the engine-neutral local runtime session coordinator.

Canonical implementation:

- `tools/stoneage_local_runtime_save.py`
- `tools/stoneage_local_runtime_session_coordinator.py`
- `tests/test_stoneage_local_runtime_save.py`
- `tests/test_stoneage_local_runtime_session_coordinator.py`

Schema id: `stoneage.local-runtime-save.r1`.

## 1. Boundary

The save contract preserves two different state classes without flattening provenance:

1. **session state** — the existing `stoneage.local-runtime-session.r1` payload containing contract/profile identity, hometown ordinal, player position, persistent player state and world flags;
2. **live dynamic occupancy delta** — explicit runtime object differences relative to the deterministic initial occupancy profile supplied by the current versioned runtime stack.

Static map collision is not mutable session state and is never serialized by this contract.

## 2. Occupancy baseline and delta

The recovered25 runtime stack supplies `RECOVERED25_INITIAL_NPC_OCCUPANCY_R1` as its deterministic baseline. On save, a fresh registry is reconstructed from that baseline and compared by stable object identity with the live registry.

The occupancy sub-envelope records:

- `base_profile_id` — exact deterministic initial-occupancy profile expected during restore;
- `registry_profile_id` — exact live registry semantic profile;
- `removed_base_object_ids` — baseline objects explicitly absent in the live state;
- `upserts` — new or changed live objects.

Each upsert stores only explicit live-object state: object id, object kind, floor/x/y position, overability and provenance.

Unchanged baseline objects are omitted. For the real recovered25 initial population, all **3,852** seedable NPC rows therefore produce an empty delta.

## 3. Restore semantics

Restore is deterministic:

1. validate the outer save schema;
2. validate and load the embedded session payload against expected contract/world-profile identity;
3. reconstruct the deterministic initial occupancy baseline from the current runtime stack;
4. require the saved `base_profile_id` to match that baseline exactly;
5. remove explicitly removed baseline objects;
6. apply explicit upserts by stable object id;
7. revalidate all restored live-object positions against the runtime topology before the coordinator accepts the registry.

The decoder rejects malformed shape, profile drift, duplicate removal identities, duplicate upsert identities, remove/upsert identity overlap and attempts to remove objects that do not exist in the deterministic base.

## 4. Lifecycle

- `new_game()` resets live occupancy to the deterministic initial baseline.
- `save_game()` stores current session state plus the baseline-relative occupancy delta.
- `continue_game()` rebuilds the baseline and reapplies the saved delta.

Behavior-driven NPC motion, despawn schedules, item-drop generation and other future simulation rules are not inferred by the save layer. The save layer only persists explicit state already present in the live registry.

## 5. Backward compatibility

The coordinator still accepts legacy standalone `stoneage.local-runtime-session.r1` saves.

A legacy save contains no occupancy delta, so loading it restores the session and reconstructs the current deterministic initial occupancy baseline. No historical live-object mutation is fabricated.

## 6. Provenance boundary

The wrapper does not promote evidence classes:

- recovered25 deterministic initial NPC placement remains `LATER_RECOVERED`;
- descendant overability semantics retain their separately audited provenance;
- client-DAT fallback collision retains `RECOVERED25_DESCENDANT_STABLE_CLIENT_HITMAP_R1` reconstruction status;
- server LS2MAP collision retains its recovered server provenance.

The save contract serializes mutable runtime state, not historical claims.

## 7. Storage boundary

This schema is independent of the persistence transport. `LocalPersistenceStore` stores opaque UTF-8 payload text; schema dispatch remains the coordinator's responsibility.

R1 closes the save-state contract. Durable filesystem storage is a separate engine-neutral seam.

## 8. 宠物数据读写兼容性复审（2026-12-12）

[主仓 #826](https://github.com/chinaneedM/stoneage-rebuild/pull/826) 修正本地持久化丢失已结算宠物死亡次数的问题。外层存档与会话仍为 R1。以下版本号只属于内层 `stoneage.singleplayer.persistence`，属于离线参考程序的存储设计。

- 读取 R1 至 R4 延续原有行为，旧文件中没有 `dead_pet_count`，从 0 继续。无法凭此找回此前遗漏的次数。
- 计数为 0 时写出原 R4 格式，保持既有金样字节。非零时写 R5，保留 R4 的所有字段，另需一个非负整数 `dead_pet_count`。R5 需要新版读取器。R5 中如果显式写了 0，下次保存会使用 R4。旧读取器不能打开 R5。
- 物品和宠物栏位、模板与变体编号、技能编号、成长整数、死亡次数的类型检查覆盖写入路径。无效候选在调用文件存储前失败。旧文件中的未知成长状态仍可保持为空。
- 年代、地区、原服务器存储方式或自动保存频率均不由这一修复确定。回归见 [持久化](../tests/test_stoneage_singleplayer_persistence.py)、[战斗结算](../tests/test_stoneage_group_battle_runtime.py) 和 [捕获后磁盘往返](../tests/test_stoneage_capture_state_lifecycle.py)。
