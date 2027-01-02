# StoneAge ExChangeMan Mutation / Accept Core R1

Status: deterministic fixed-descendant reconstruction of the common mutation ordering and secondary-argument side effects.

This R1 continues directly from `STONEAGE-EXCHANGEMAN-CONDITION-CORE-R1.md`. It does not reopen the generic NPC inventory. It models what happens after a one-based EVENT branch has already been selected.

## Fixed source set

The control flow was checked against the same three pinned descendants:

- `gavinlinasd/StoneAge@1f90cb6cb57c1df70f39cde77a5a8ccd98b66c56`
- `iriselia/StoneAge@9e6c8ce2cd8ed532a7157773acd1c61582c178b5`
- `BismarckDD/stoneage@999ffdf1d220ec6666eb65339180689c9caf1876`

The main order converges across `NPC_EventAdd`, `NPC_AcceptDel`, `NPC_ItemFullCheck`, `NPC_EventDelItem`, `NPC_EventAddItem`, `NPC_EventAddPet`, and `NPC_EventAddEgg`. Bismarck primarily refactors formatting and buffer-size plumbing.

The gavin fixed build has both `_ITEM_PILENUMS` and `_EXCHANGEMAN_REQUEST_DELPET` enabled in `version.h`, so the active branches are recorded rather than treated as hypothetical extensions.

## NPC_ItemFullCheck

The preflight is not a transaction simulator. It computes a slot projection using the carried-inventory domain and several shortcuts.

For ordinary `DelItem`, a starred token subtracts its requested count from projected required slots without verifying inventory or actual stack-slot release.

For a non-star ordinary `DelItem`, the source reuses `i` as both CSV token index and inventory loop index. After the first non-star deletion token scans inventory, `i` exits at `CHAR_MAXITEMHAVE`; the outer CSV loop therefore normally stops and later `DelItem` tokens are not included in capacity projection.

For `DelItem:EVDEL`, the selected EVENT branch is the one-based branch number returned by `NPC_ExChangeManEventCheck`. Starred ITEM terms subtract the requested count. Non-star ITEM terms subtract the number of matching carried slots. `NotDel` excludes matching IDs from this forecast.

`GetRandItem` adds one projected slot only when mode is zero. `GetItem` similarly contributes its item/count total only in mode zero.

## Item deletion domain mismatches

Actual deletion does not use one uniform slot domain.

- Starred ordinary `DelItem` with active pile support and no `Break` calls `NPC_ActionDoPileDelItem`, which scans carried slots.
- Starred ordinary `DelItem` with `Break` scans all item slots.
- Non-star ordinary `DelItem` scans all item slots, including equipment.
- Under active `_ITEM_PILENUMS`, non-star `EVDEL` assigns `itemno=-1` and calls `NPC_ActionDoPileDelItem(talker,-1,-1)`. Real positive item IDs therefore are not deleted by that branch even though capacity preflight may have predicted their removal.

These mismatches are archaeology facts, not recommendations for a future redesign.

## NPC_EventAdd order

The stable path is:

1. select event block / one-based EVENT branch;
2. item-capacity preflight;
3. `DelStone` affordability precheck;
4. mode-zero pet-skill UI early return, if configured;
5. rewrite mode 2 to mode 0 **after** preflight;
6. grant `GetPet` / `GetEgg` for effective mode zero;
7. execute `DelItem`;
8. deduct `DelStone`;
9. prepare `GetRandItem`;
10. for `GetItem` mode zero, run a second post-deletion free-slot check, optionally grant the random item, then call `NPC_EventAddItem`;
11. for mode one, `GetItem` is instead passed to the delete routine;
12. standalone random-item grant if not already attempted;
13. enabled request-side `DelPet`;
14. return.

The path is non-transactional. A pet/egg may already have been granted, items may already have been deleted, and stone may already have been deducted before a later capacity or deletion failure returns false.

`NPC_EventAddItem` failure is propagated in the combined `GetItem` path. `NPC_RandItemGet` return values are ignored.

## NPC_AcceptDel order

The stable accept path is:

1. item-capacity preflight;
2. `DelStone` affordability precheck;
3. `GetStone` cap precheck;
4. mode-zero pet-skill UI early return;
5. `DelPet`;
6. add `GetStone`;
7. grant `GetPet`;
8. grant `GetEgg`;
9. execute `DelItem`;
10. deduct `DelStone`;
11. grant `GetRandItem`;
12. grant `GetItem`;
13. recompute player parameters.

`DelStone` and `GetStone` are prechecked independently against the starting gold. They are not netted. A transaction can therefore be rejected even if the later net result would be affordable or under the cap.

The `GetStone` cap test rejects `current + reward >= max`, so exactly reaching the cap is rejected.

The path has no rollback. If `GetStone` is applied and a later pet grant fails, the added stone remains. Random-item and normal item grant return values are ignored by `NPC_AcceptDel`, so the function can still return success after a failed item reward.

## Pet / egg candidate-list quirk

`NPC_EventAddPet` and `NPC_EventAddEgg` first scan for the first empty pet slot and then reuse that slot index as the starting token index when counting a comma-separated random candidate list.

This creates source-visible edge behavior:

- the legacy delimiter helper treats index 0 as a successful empty result, so first-empty slot 0 still advances through and counts the complete candidate list;
- first-empty indices inside the candidate range also converge on the configured candidate count;
- first-empty index exactly one past the candidate count still decrements back to the true count;
- starting further beyond the candidate list can leave a modulus wider than the configured candidate count, so selection may point beyond configured candidates.

The reconstruction exposes this quirk instead of replacing it with a clean uniform random choice.

## Event-flag mutation semantics

`NPC_EventSetFlg` sets an ENDEVENT bit.

`NPC_NowEventSetFlg` sets a NOWEVENT bit.

`NPC_NowEventSetFlgCls` is not a safe clear: it blindly XOR-toggles the NOWEVENT bit.

`NPC_NowEndEventSetFlgCls` conditionally clears the bit from both NOWEVENT and ENDEVENT if present.

This matters for `EndSetFlg`. Flows that first set the current event and then invoke the toggle clear it as expected; flows that reach `EndSetFlg` without a preexisting current-event bit can toggle that bit on instead.

## Deterministic artifacts

- `tools/stoneage_exchangeman_mutation_model.py`
- `tests/test_stoneage_exchangeman_mutation_model.py`
- `.github/workflows/validate-stoneage-exchangeman-mutation.yml`

Local validation: **26 deterministic tests passed**.

## Recovered 2.5 mutation usage closure

The payload-free recovered-data probe confirms that several mutation quirks are live in the preserved 2.5 configuration:

- `DelItem` appears in 477 event blocks;
- **72 blocks** have the ordinary multi-token/non-star shape capable of triggering the reused-loop-index capacity-projection truncation;
- **6 blocks** use `DelItem:EVDEL`, and all **6** have a non-star ITEM term capable of reaching the active pile-mode `itemno=-1` deletion defect;
- `GetItem` appears in 445 blocks and `GetRandItem` in 65;
- `GetStone` appears in 100 blocks and `DelStone` in 17, but **zero blocks** contain both, so the independent non-net gold precheck is dormant in this specimen;
- `GetPet` appears in 26 blocks, including **4 random-candidate blocks**; random-candidate `GetEgg` blocks are zero;
- `DelPet` appears in 59 blocks;
- `EndSetFlg` appears in **76 event blocks**: 75 ACCEPT and 1 REQUEST. Those blocks contain **79 numeric flag operands**; three ACCEPT blocks carry two comma-separated flags each (`king/event69_11` `[122,123]`, `sainasu/event/event10` `[10,12]`, `sainasu/event/event11` `[11,12]`). The earlier 80-block/79-ACCEPT count conflated operands with blocks.
- `NpcWarp` appears in 56 blocks.

The same report identifies no ambiguous ExChangeMan create reference: the one ambiguous ExChangeMan template-name value is not used by the 315 measured ExChangeMan refs.

The general secondary-argument queue probe also confirms that ExChangeMan's 315 refs are all file-backed and that the next high-volume, state-changing unresolved class is NPCEnemy at 279 file-backed refs. Queue run `35378662585` completed successfully.

## 2027-01-02｜全量原脚本观察包精确字节复核

重新读取个人Library中的 `StoneAge-QUEST01-private-original-source-observer.zip`（100,574B，SHA-256 `920e431fd972c58b2f94aba2997ce9415f77d71baf14d6e07fd26914b9729818`），ZIP CRC测试通过；其HTML成员577,177B，SHA-256 `b69d1275ca1596fe4c0e7aab7af61d222996afeb754b2f2246894a996847b15d`。将295条嵌入脚本文本重新编码为CP950，295/295文件大小与原SHA-256完全匹配；再按原EventNo/TYPE/EventEnd边界核对，1,349/1,349事件段SHA、条件SHA、TYPE与EventNo均匹配，0差异。唯一无独立EventEnd终止行的来源异常按原目录的EOF边界保留，未强行修复。

精确复核后，1,349个事件段类型为REQUEST81、ACCEPT494、MESSAGE769、CLEAN5。EndSetFlg写入共76段（REQUEST1、ACCEPT75），实际数字操作数79个。三段双旗标CSV均为有效数字，不是非数字参数；现有目录的标量解析器将它们放入has_noninteger_operation_arguments，已在独立复核表中纠正，不改写原目录历史证据。唯一REQUEST侧写入仍为extra/event/marju01的EventNo38、EndSetFlg37，相关跨NPC源链已由QUEST19报告保存。

10组高优先级REQUEST/ACCEPT配对中，REQUEST均无EndSetFlg，ACCEPT均写入与自身EventNo相同的EndSetFlg；其中8组条件显式要求NOWEV=EventNo，另2组读取ENDEV标志。该模式只是原脚本结构。不得据此推断混合25运行时自动设置NOWEVENT/ENDEVENT的时机。

新增精确复核报告：`research/recovered/STONEAGE-QUEST-SOURCE-OBSERVER-EXACT-BYTE-AND-FLAG-WRITE-CENSUS-20270102.json`；对应工具/测试已纳入来源专项CI。该次读取的是社区观察包而非重新提取父RAR，也未重新取得/验证完整GMSV原二进制；仍不构成官方部署认证或真实服务运行证据。

## Evidence status

FACT: the mutation order above converges across the three pinned descendant lineages.

FACT: the fixed gavin build enables both pile-item handling and request-side ExChangeMan pet deletion.

SOURCE QUIRK: ordinary non-star `DelItem` can terminate the capacity-forecast CSV loop early because one index variable is reused.

SOURCE QUIRK: capacity forecast can count starred deletion units as freed slots without verifying actual slot release.

SOURCE QUIRK: active pile-mode non-star `EVDEL` targets item ID `-1`.

SOURCE QUIRK: mode 2 is converted to mode 0 only after capacity preflight.

SOURCE QUIRK: `NPC_AcceptDel` ignores random and normal item-grant return values.

SOURCE QUIRK: `NPC_NowEventSetFlgCls` toggles instead of conditionally clearing.

FACT (recovered 2.5): the ordinary DelItem projection truncation shape and active pile-mode non-star EVDEL defect are both present in the preserved corpus; GetStone+DelStone non-net precheck is not.

## Next seam

ExChangeMan R1 is closed for the fixed descendant core plus recovered 2.5 usage. Advance to NPCEnemy: first measure its active secondary keys and guarded branches in the same payload-free 2.5 specimen, then reconstruct only the common event-battle behavior actually required by that data.
