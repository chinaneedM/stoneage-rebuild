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

## 9. 异常存档与重试复验（2026-12-13）

在 [6ba50b7](https://github.com/chinaneedM/stoneage-rebuild/commit/6ba50b70c45cc329eba85378cb45ffa9a466cc16) 上，给临时测试宠物写入非有限生命值，可以覆盖正常存档。重读时仍能拿到宠物，下一场出战却在转换生命值时失败。人为重复写入死亡计数 3 和 0，原解析器会静默取 0。没有使用个人存档。

- 写入前拒绝非有限数字。直接导入的玩家、物品、宠物和技能数据按同一规则检查。文本读取拒绝同一对象内的重复字段、非有限常量和转成无穷大的指数值。不同记录可以各自使用同名字段，正常有限小数不变。
- 版本分派和实际恢复使用同一份解析结果。读取失败不重置现场对象与遇敌状态。失败写入保留原文件，重启后可带原宠参战。对已损坏内容不擅自选值或清零。
- 在原 R4 和 R5 编码器上生成 420 组有效输入。组合包含 0 至 5 只宠物、每种有效默认选择和无选择、5 档背包占用、4 种死亡计数。新编码及读回重写均与原字节相同。对照摘要保存在[持久化回归](../tests/test_stoneage_singleplayer_persistence.py)中。
- [战斗结算与失败重试](LOCAL-RUNTIME-SESSION-COORDINATOR-R1.md)和[磁盘回归](../tests/test_stoneage_capture_state_lifecycle.py)分别覆盖运行状态和文件。文件替换仍使用原来的本地存储接口。未新增自动存档、备份或账号体系。

## 2026-12-13 嵌套数据隔离与可选字段

在 [d10d33f](https://github.com/chinaneedM/stoneage-rebuild/commit/d10d33f6a1a2ec376bcd5286f9e16ea710be02fe) 上复现了两个读写问题。导入后改动原始字典、导出后改动快照，都会改变当前角色的嵌套数据。直接导入的数字键也可能在写成 JSON 时被转为字符串，重读后无法按原键取值。

- 角色、背包物品、宠物和技能在导入及导出时分别复制嵌套容器。直接传入的对象键必须是字符串。数字字段值仍然可以是数字。无效输入在替换当前角色之前被拒绝。
- [存档回归测试](../tests/test_stoneage_singleplayer_persistence.py)用相同临时存档位轮换写入 96 组输入，覆盖 R4、R5 两种格式，默认无选择及五个已拥有的栏位，以及扩展字段缺失、空值、-1 和 0 至 4。每次重新打开文件并检查重写字节，原 420 组兼容性摘要保持不变。
- 这里的扩展字段仅用于测试。没有把[宠物模块记录中的第 87 项](https://github.com/chinaneedM/stoneage-pet/blob/df538158c6fe5037f4d359698937e8d69786234f/evidence/source-screen/recovered25-payout-provenance-r3-receipt.json)映射到默认宠物栏，也没有修改原有存档格式。若后续确认历史字段含义，仍需单独验证历史数据与当前存档之间的转换。

## 2026-12-13 同一只宠物的结算与覆盖写入复验

[捕获到重新参战的测试](../tests/test_stoneage_capture_state_lifecycle.py)使用合成角色、经验表、物品和固定输入。捕获后先存盘并重新读取。宠物此时为 4 级、生命 10、魔力 17，携带一个技能，本级经验为 0，升级门槛为 100。让它出战，用同一场已结束的测试战斗分别核对两种经验口径。

| 待结经验 | 结算后等级 | 累计规则的经验 | 逐级规则的经验 | 逐级规则的下一门槛 |
| ---: | ---: | ---: | ---: | ---: |
| 99 | 4 | 99 | 99 | 100 |
| 100 | 5 | 100 | 0 | 900 |
| 101 | 5 | 101 | 1 | 900 |

每组均先让经验表与存档门槛冲突，再用匹配值重试。在临时文件写完后模拟替换原档失败，验证旧文件字节、重新读取的角色和临时目录均未改变。重新结算并保存，另一个进程直接从磁盘读回三个存档，核对完整玩家数据。

- 玩家经验保持 0，金币保持 101。这组输入没有金币增量，无法验证金币发放。
- 原背包的 5、7 号栏保留，唯一一件测试掉落物进入 6 号栏。重试没有增加第二件。
- 模板、变体、技能、当前生命和魔力均保留。两种经验规则得到相同的成长结果。重新出战使用读回的宠物。
- 在 [f8b1b93](https://github.com/chinaneedM/stoneage-rebuild/commit/f8b1b93af09a504c90a49a0e7033a9b5763fe0be) 上，存档中的 100.9 会在校验之前被截为 100。现在按版本经验表结算时，领取经验的角色或宠物必须有整数等级、当前经验和升级门槛。小数、布尔值和数字字符串不能代替整数。拒绝时不改写原文件。

上述结果限定为单机工程回归。合成表不能证明历史门槛数值，模拟文件替换失败也没有覆盖断电后的硬件行为。

### 两套经验规则的跨档检查

在 [6e1b684](https://github.com/chinaneedM/stoneage-rebuild/commit/6e1b68477e6f779830611a3a017380ba804a65c4) 上，同一只测试宠物分别按累计和逐级规则升到 5 级，下一门槛均为 900。除经验值分别为 100 和 0 外，两份完整存档内容相同。重新读取后，两份存档都能按逐级规则再加 1 点，结果分别为 101 和 1。仅核对门槛无法判断上次使用的规则。

- 按明确指定的规则结算经验时，玩家与每只实际获得经验的宠物在各自可扩展数据中保留 `_local_exp_profile`。该标记是本地工程信息，取值为 `legacy_cumulative` 或 `per_level`，不代表原版字段、服务器、具体经验表或发布日期。
- 再次按指定规则结算时，已知规则冲突会拒绝整次提交。原玩家状态和旧文件保持不变。用原规则重试，两份档分别得到 101 和 1，含义与各自规则一致。没有经验更新的对象不加标、不改标。
- 没有标记的旧档仍可读取。单纯读取和重写不增加标记。以后显式选用某套规则结算，标记只能说明这次操作的口径，无法还原旧档更早的来源。此处不做跨规则经验换算，未升级的旧程序也不会主动检查新标记。
- 已确认的是本项目的显式结算接口。没有选择规则的低层数值操作不能证明经验来源。独立快照仍可从同一个未标记起点做两种对照，不互相覆盖。
