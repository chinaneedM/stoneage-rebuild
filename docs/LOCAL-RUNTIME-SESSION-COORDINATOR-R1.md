# Local Runtime Session Coordinator R1

## Status

This DESIGN layer is the minimal application-service boundary above the closed recovered25 local runtime stack.

Artifacts:

- `tools/stoneage_local_runtime_session_coordinator.py`
- `tests/test_stoneage_local_runtime_session_coordinator.py`

It does **not** select a rendering engine, recreate legacy MMO transport, add an account service, or invent unresolved historical collision semantics.

## 1. Session lifecycle

`LocalRuntimeSessionCoordinator` owns the ordering of:

1. new-game creation from one of the four versioned fresh-start seeds;
2. validation of contract/profile/topology identity;
3. current-region materialization;
4. ordinary movement commands;
5. classic overlap-Warp resolution;
6. dialogue/state-gated transition execution;
7. local save and continue through the `LocalPersistenceStore` port.

The authoritative application state remains `LocalRuntimeSessionState`.

## 2. Ordinary movement boundary

`walk_one_cell` accepts only a same-floor, non-zero, one-cell destination.

It deliberately requires an explicit `entry_allowed` verdict. The coordinator does not infer collision from raw DAT/LS2MAP tile or object identifiers.

This preserves the evidence boundary already established by the collision models: a selected validated collision adapter must supply the verdict.

After that verdict is supplied, classic overlap-Warp behavior is delegated to the existing `resolve_player_walk` historical world implementation. The coordinator does not create a second Warp implementation.



## 2A. Unified recovered25 collision and live occupancy

The canonical recovered25 movement entry point is `walk_one_cell_with_runtime_collision()`.

It preserves two independent gates and their provenance:

1. **static routed collision** — selected per floor by the recovered25 collision router:
   - recovered server LS2MAP + recovered mapset where that evidence is closed;
   - recovered client DAT + ADRN under the explicitly labelled descendant-stable reconstruction profile for server gaps;
2. **dynamic live-object occupancy** — evaluated only after static entry succeeds using the stable-descendant target-cell overability rule.

The live occupancy gate accepts explicit `DynamicOccupant` values for the destination cell:

- non-overable character -> blocked;
- non-overable item -> blocked;
- gold -> does not block in the inspected switch;
- overable character/item -> does not block.

A dynamic occupant can never override a static collision denial. Conversely, static walkability does not imply that the destination is free of live blockers.

The returned `LocalRuntimeWalkResult` retains both evidence surfaces separately:

- static collision provider kind / evidence class / semantic profile / exact-binary-proof flag;
- static collision decision;
- dynamic collision decision;
- dynamic occupancy profile and evidence class.

This keeps recovered client hit-map semantics distinct from descendant live-object overlap semantics rather than merging them into a synthetic collision model.


## 2B. Recovered25 initial NPC occupancy

A verified recovered25 stack now supplies a deterministic initial NPC occupancy manifest to the coordinator instead of leaving the live registry empty.

The manifest composes two separately versioned evidence surfaces:

- recovered25 / LATER_RECOVERED stable-world NPC placement and template projection;
- pinned stable-descendant CHAR_ISOVERED behavior classification.

The audited initial overability profile covers all **3,856** recovered placements:

- **2,264** Warp placements are STATIC_OVERABLE;
- **1,592** remaining placements inherit the stable descendant default CHAR_ISOVERED = 1;
- no current placement is STATIC_BLOCKING, DYNAMIC, UNRESOLVED, or LINEAGE_DIVERGENT.

The existing spawn-integrity boundary is retained. **3,852 / 3,856** placements are eligible to seed the live registry; the existing four quarantined placement rows remain excluded from runtime instantiation rather than being repaired or silently admitted.

Recovered25LocalRuntimeStack carries this manifest, and LocalRuntimeSessionCoordinator seeds it into RuntimeDynamicOccupancyRegistry during coordinator construction. Each seeded object has the stable identity npc-placement:<placement_id>, CHARACTER kind, recovered birth position, explicit overable state, and provenance identifying the overability classification.

This does not merge NPC occupancy into static collision. The movement result continues to expose static routing provenance separately from dynamic occupancy provenance.

The live occupancy lifecycle is now persisted by the separate `stoneage.local-runtime-save.r1` wrapper. Deterministic initial NPC seeds are reconstructed from the versioned runtime stack and only explicit differences from that baseline are serialized. Static collision remains outside mutable save state.

## 2C. Interaction discovery and dispatch

Presentation code does not need recovered NPC argument strings or raw source rectangles to discover interactions. `discover_state_gated_interactions()` returns only interactions whose recovered source area contains the current player coordinate.

Each returned `LocalRuntimeInteraction` contains:

- stable semantic `transition_id`;
- interaction kind;
- current live eligibility and reason;
- version/evidence provenance already carried by the recovered binding;
- `execution_supported`, which is false if a future gate reports a state mutation the coordinator does not yet implement.

The discovery call is non-mutating. It may evaluate current recovered predicates, but it does not move the player or modify inventory/Stone/flags. It deliberately does not expose source rectangles, destinations or legacy NPC argument data as part of its presentation-facing contract.

`dispatch_state_gated_interaction()` accepts the semantic transition id and delegates to the canonical `execute_state_gated_transition()` path. That path independently repeats spatial and live-gate validation, so discovery cannot be used as a stale authorization token.

Classic overlap-Warp remains part of ordinary movement and is not duplicated in the interaction-discovery surface.


## 2D. Movement-side encounter frequency / CEP

The coordinator carries `EncounterFrequencyState` as **transient runtime state**.
This follows the stable-descendant evidence in which CEP is stored on the
connection/runtime object and a new connection initializes it to zero.

CEP is therefore intentionally **not** added to
`stoneage.local-runtime-session.r1` or `stoneage.local-runtime-save.r1`.
`new_game()` and `continue_game()` establish a fresh runtime CEP state at
zero. This is a reconstruction boundary, not a claim about an original retail
save-file field.

`walk_one_cell_with_runtime_collision_and_encounter_frequency()` composes only
already reconstructed layers:

1. unified static + live-occupancy movement;
2. successful-walk check;
3. departure-coordinate encounter-zone lookup;
4. CEP min/max refresh and clamp;
5. caller-supplied explicit roll in the reconstructed modulo-120 domain;
6. Classic-Warp encounter suppression using the canonical walk result;
7. on a real hit, caller-supplied group/enemy/level rolls through the
   versioned encounter runtime.

Blocked movement does not advance CEP. A Classic Warp still performs the CEP
roll: a miss increments toward max; a hit is suppressed without encounter
dispatch and without the normal miss increment. This preserves the
stable-descendant ordering already documented in
`research/mechanics/STONEAGE-ENCOUNTER-FREQUENCY-CEP-R1.md`.

The coordinator does not create RNG and does not infer battle/encounter rolls.
The exact CEP mechanism remains strong descendant evidence; its presence in
JSS 1999 / Taiwan v1.0 is still open and must not be promoted.

## 2E. Transactional local group battle context

The coordinator now owns a transient battle transaction boundary without making
battle state part of the local save contract.

`start_group_battle()` requires an authoritative
`LocalRuntimeSessionState`, a resolved `GroupEncounterRequest`, and explicit
enemy-count/selection/birth rolls. It serializes the current
`PersistentPlayerState` through the existing versioned persistence codec and
immediately decodes that payload into a working clone. The battle domain is
therefore isolated from the caller-owned session state.

Enemy materialization is delegated to the recovered25 stack's
`spawn_group_enemies()` bridge. The coordinator then calls the existing
`begin_group_battle()` shell. It does not choose AI, commands, initiative
randomness, attack rolls, escape/capture rolls, drops, EXP thresholds, or a
battle result.

The returned `LocalRuntimeBattleContext` is transient. It keeps:

- bootstrap/world profile identity;
- hometown ordinal and origin position;
- world flags;
- the versioned persistent-state snapshot;
- the immutable battle shell;
- the concrete spawned-enemy provenance records.

`settle_group_battle()` takes only that context plus an explicit
`BattleOutcome`. It reconstructs a fresh working persistent state from the
snapshot, applies the already validated battle-outcome adapter, and returns a
**new** `LocalRuntimeSessionState` at the same world position. The input
session is never mutated in place.

This boundary is deliberate: active battle state is transient simulation state,
while only the resulting player-owned state becomes eligible for the existing
local save contract after settlement.

Enemy display names may remain unresolved while the recovered25 enemybase
CP950/Big5 two-row ambiguity is open. That affects presentation only; player
and owned-pet names remain mandatory, and no synthetic enemy name is created.

## 2F. Persistent ATTACK/WAIT multi-round battle state

The local battle transaction now exposes a deliberately narrow persistent-round
seam before capture/escape/skill/AI integration.

`begin_persistent_group_battle()` promotes a transient
`LocalRuntimeBattleContext` into the existing
`PersistentBattleState` using an explicit participant-to-slot mapping.

`resolve_persistent_attack_wait_round()` accepts only explicit
`BattleCommand` values whose command code is ATTACK or WAIT. The caller must
also provide:

- initiative random subtracts for every living actor;
- combat profiles;
- attack rolls for attacking actors;
- defense profile;
- optional field attribute/power and tie-break order.

The coordinator delegates the round to the already recovered
`resolve_persistent_ordinary_round()` model. HP, pending EXP, turn number,
status runtime, enemy removal and terminal victory/defeat determination persist
inside the returned immutable battle state. The method returns a new battle
context plus the concrete `PersistentRoundResult`.

No enemy command is synthesized. An enemy WAIT is a caller decision just like a
player ATTACK. Capture, escape, item, skill, guard/combo and automatic AI
commands are rejected at this R1 coordinator seam rather than guessed.

`settle_persistent_group_battle_without_level_crossing()` reconstructs the
original player-owned persistent-state snapshot, runs the existing terminal
battle settlement, and returns a new `LocalRuntimeSessionState`. Below-threshold
EXP and already-buffered battle profit may settle; an unresolved level-up
threshold remains fail-closed and must use the separate progression seam.

The original pre-battle session remains unchanged throughout the transaction.

## 2G. Explicit player escape round and settlement

The coordinator now exposes the already reconstructed stable-descendant escape
mechanics without choosing escape automatically.

`resolve_persistent_escape_round()` requires:

- an existing `PersistentBattleState`;
- an explicit player `BATTLE_COM_ESCAPE` command;
- explicit ATTACK/WAIT commands for all other living actors;
- the caller's `OrdinaryEscapeContext`;
- the caller's `OrdinaryEscapeRolls`;
- the normal explicit initiative/combat-profile/attack-roll inputs.

R1 forbids an enemy ESCAPE command through this local coordinator boundary.
Enemy escape, if later needed, belongs to a separately audited AI/behavior
seam rather than being synthesized here.

The persistent battle model preserves the source counter ordering: the stored
player escape counter increments before the check, and a successful first
attempt therefore leaves stored count 1 even though the probability formula
uses the source's effective count 2.

On success the persistent state terminates with result `escape`.
`settle_persistent_escape()` reconstructs the pre-battle player-owned snapshot
and calls the existing dedicated escape finisher. It preserves battle-exit HP
recovery semantics while deliberately discarding normal victory/defeat EXP and
item profit, matching the recovered BATTLE_Exit/BATTLE_Finish ordering.

The input pre-battle session remains unchanged.

## 2H. Transactional player capture round

The coordinator connects the already reconstructed capture command/formula to
the local battle transaction without creating incomplete pets.

`resolve_persistent_capture_round()` requires:

- an existing persistent battle context;
- an explicit player `BATTLE_COM_CAPTURE` command;
- explicit ATTACK/WAIT commands for every other living actor;
- caller-supplied capture context and capture roll;
- a caller-supplied mapping of successful target ids to complete
  provenance-bearing `PetActor` objects.

The method reconstructs the current battle working copy from the versioned
persistent-state payload and delegates to
`SinglePlayerHistoricalRuntime.resolve_persistent_battle_round()`. The
existing runtime remains authoritative for target adjustment, capture gates,
first-empty five-pet-slot ordering, source probability math, enemy exit and the
rule that capture is not a kill.

Successful capture may mutate the working pet roster. Therefore
`LocalRuntimeBattleContext` now carries an optional
`working_persistent_state_payload`. Failed capture validation leaves the
original context and pre-battle session untouched; successful capture stores a
new encoded working copy.

All settlement paths read the working payload when present. This ensures a
captured pet survives terminal battle settlement instead of being lost when the
original pre-battle snapshot is restored.

The coordinator does **not** construct the captured `PetActor`. MP, max MP,
skills, copied status values, EXP threshold, display name and other fields that
are not fully derivable from the current recovered25 runtime must be supplied by
a provenance-bearing adapter. Missing or mismatched successful-capture payloads
fail atomically.

## 2I. Explicit defeat settlement boundary

The coordinator now has an explicit semantic defeat finisher on top of the
already recovered persistent battle state.

`settle_persistent_defeat()` accepts only a terminal battle state whose result
is `defeat`. It delegates to the same below-threshold persistent battle
settlement used by the lower runtime, so battle-exit HP recovery and already
reconstructed ordinary-death penalties remain authoritative there.

A deterministic coordinator regression drives a real ordinary round:

- player submits WAIT;
- enemy submits ATTACK targeting player slot 0;
- initiative and attack RNG are explicit;
- the attack reduces player HP to zero;
- the persistent battle state terminates as defeat;
- the stable ordinary-death charm delta is already present in the state;
- settlement returns player HP 1, no EXP reward, and the charm penalty;
- the original pre-battle session remains unchanged.

This is the **battle defeat/BATTLE_Exit** boundary only. It must not be
collapsed into the separate field/player `core_Dying` lifecycle. The latter
contains party discharge, equipment/gold-drop requests, death counter/status
flags and an independently reconstructed resurrection helper. The exact client
death-screen / return-to-record-point choreography remains OPEN and is not
invented here.

## 2J. Explicit core_Dying plan and in-place resurrection

The stable player death callback is exposed separately from battle defeat.

`plan_player_core_dying()` requires:

- an authoritative local session;
- explicit attacker classification: enemy / non_enemy / unknown;
- explicit equipped-slot identities, because the current local persistent model
  does not yet contain an authoritative equipment container;
- explicit prior player death count, because that hidden server field is not
  currently part of `PersistentPlayerState`.

The method delegates the already-validated `death_transition()` model. It
returns a `LocalRuntimePlayerDeathPlan` containing:

- party-discharge requirement;
- equipment-drop mode and requested/candidate slots;
- requested half-gold world drop;
- next hidden death count;
- the six cleared-status identities;
- dead/attacked flag results.

Only one mutation is currently representable in the authoritative local
player state without inventing a new schema: Taiwan-v1's directly observed
`gold` field. A cloned session is returned with carried gold set to zero.
Equipment placement/removal, party discharge and hidden server flags remain
explicit external actions until their authoritative local containers exist.

`resurrect_player_in_place()` independently applies the reconstructed
`CHAR_playerresurrect` HP clamp to a cloned session. It keeps world position
and MP unchanged and returns the other recovered semantic flags
(base-image-restored, dead cleared, attacked set, overed cleared) as an
explicit result rather than inventing hidden persistence fields.

No method automatically chains:

`battle defeat -> core_Dying -> resurrection -> return-to-record-point`.

That client/world choreography is still historically OPEN.

## 3. State-gated dialogue transitions

The three current recovered25 conditional transitions remain outside the unconditional classic-Warp graph.

Before consulting the live gate evaluator, the coordinator requires:

- binding kind = recovered dialogue WarpMan;
- a normalized recovered source rectangle;
- current floor = binding source floor;
- current coordinate inside the recovered source rectangle.

Only then is the existing state-gate evaluator invoked against the current player state.

If the gate is denied, position is unchanged. If allowed, the binding destination must still be inside the loaded topology before the position is changed.

Current R1 recovered gates report no consumed-state mutation. The current set has exactly three recovered dialogue WarpMan transitions; all are `FREE`-predicate eligibility gates, and the two hometown bridges additionally carry `event_action_side_effect_fields = 0`. Regression tests assert that both allowed and denied evaluator decisions keep `consumed_state` empty. The coordinator rejects any future non-empty `consumed_state` result instead of silently ignoring it; action-stage mutation must be implemented explicitly only if a later recovered binding actually requires it.

## 4. Persistence boundary

`save_game` and `continue_game` now use the versioned `stoneage.local-runtime-save.r1` envelope documented in `docs/LOCAL-RUNTIME-SAVE-R1.md`. It embeds the existing `stoneage.local-runtime-session.r1` payload and adds only baseline-relative live-occupancy deltas.

`continue_game` remains backward compatible with legacy standalone `stoneage.local-runtime-session.r1` payloads; those rehydrate the current deterministic initial occupancy baseline and contain no invented live mutations.

Persistence transport remains a caller-supplied `LocalPersistenceStore`. The existing in-memory store remains a deterministic composition/test implementation. Durable single-player storage is now provided by `LocalFilesystemPersistenceStore` (`tools/stoneage_local_filesystem_persistence.py`): logical keys are SHA-256-mapped inside one configured root, payloads are stored as exact UTF-8 bytes, writes use same-directory temporary files plus `os.replace`, and the storage layer never parses or rewrites the versioned save schema. Regression coverage reconstructs a second coordinator against the same filesystem root and verifies that both session state and live occupancy deltas survive the process-object boundary.

## 5. Engine boundary

A future Godot/Unity/other presentation layer should send commands to this coordinator rather than mutate world/player state directly.

The renderer may display the materialized region and session state, but it does not become authoritative for:

- player position;
- classic Warp;
- recovered conditional transitions;
- persistent player/world flags;
- bootstrap/profile identity.

## 6. Provenance

The coordinator does not change provenance classification.

- historical foundation: Taiwan/Waei v1.0;
- runtime world: recovered25;
- recovered25 evidence role: `LATER_RECOVERED`.

No recovered25 content is relabelled as Taiwan-v1 historical membership.

## 7. 同一场战斗的结算和重试（2026-12-13，单机程序设计）

复审基线 [6ba50b7](https://github.com/chinaneedM/stoneage-rebuild/commit/6ba50b70c45cc329eba85378cb45ffa9a466cc16)。下列结论来自本地受控样本，仅说明共用程序的写入行为。历史服务器结算调用的取证仍由 [PET 当前记录](https://github.com/chinaneedM/stoneage-pet/blob/main/README.md) 跟踪。

- 直接操作同一份玩家数据时，原程序重复提交一次胜利，经验从 100 变成 200，模板 501 的物品由一件变成两件。重复提交战败会再次扣除魅力、调整宠物数值并重复累计死亡次数。修正后，同一场战斗的多回合结算入口共用一次提交标记。普通回合、捕获或替换会话字段保留标记。另一场战斗即使奖励和投骰完全相同，也能独立结算。
- 把背包起始位置设为越界值 20 时，原来的拒绝发生在发放经验或扣罚之后。现在先暂存背包变化、校验默认宠物与玩家和宠物更新，再一次写入。失败保留原玩家数据和重试机会。逃跑和特殊退场仍跳过掉落。
- 会话协调器从战前快照及战中变化构建独立副本。相同输入可用于不同成长配置的对照。重复计算不会自行写盘或叠加到读档后的玩家身上。调用方仍须选择有效的返回会话，不能拿过期快照覆盖后来的游戏进度。
- 标记只随当前进程内的一场战斗存在。存档不保留战中对象、逐场领取记录或新字段。此处覆盖同步调用，不提供跨进程交易、断电续战或并发写档保证，也不改变通用字段更新函数和保存频率。

复验见 [结算与重试](../tests/test_stoneage_group_battle_runtime.py) 和 [捕获、成长、磁盘重读和独立重算](../tests/test_stoneage_capture_state_lifecycle.py)。后续接入操作界面时，验收过期回调不会替换新进度，另测异常中断和恢复。原始战后结算、实测角色初值、可操作产品与版本认证仍需分开验收。

## 2026-12-13 宠物栏位与结算对象

[栏位校验](https://github.com/chinaneedM/stoneage-rebuild/pull/832)沿用已有整数栏位类型。数字 0 是有效栏位，未选择用空值表达。带小数的栏号、布尔值或数字字符串会被拒绝，以免把更新写到另一栏。历史资料中的第 87 项仍未映射为单机存档字段。

在 64043c2 上复现了另一种错误。开战后更换同栏宠物，原宠的战斗结果仍能改动替补宠物。换成相同模板甚至完全相同属性的另一只也会触发。

- 正常的单场和组队入口记住开战时的宠物对象。结算前核对参战、骑乘及需要更新的原有宠物。清栏或者换宠时拒绝本次写入。恢复原宠后可以重试。此前成功写回的同一个体允许分阶段更新。
- 原来空置的栏位可以接收本场新捕获的宠物。独立复算从快照创建副本，按完整宠物数据核对，不依赖跨进程的对象地址。
- 校验只用于当前进程内的同步结算。没有增加永久编号或存档字段。手工组装且不带开战名册的底层计算样本不能证明个体归属。

[单场和副本对照](../tests/test_stoneage_singleplayer_battle.py)与[组队骑宠和失败重试](../tests/test_stoneage_group_battle_runtime.py)同时覆盖这一边界。
