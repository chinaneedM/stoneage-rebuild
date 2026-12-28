# 任务剧情生命周期验收入口（来源与运行分层）

基于 #1480 合入 main `dc3a781e97eeb96aa97da4151a6cfe3c4a8fb5b1`，tree `07e5d36aa934ae4c5fb2f1a8c394fab7009e07a7`；其精确候选五项工作流、10 个任务 job、7 项新增测试通过，主线 52346876080 通过。环岛四起点、48 个交接阶段与144个分支原址保持原报告，不再次执行。冻结模块及历史档案不变。

将现有 PC 社区参考载体的 ExChangeMan 295 个来源脚本中，294 个含1349个事件段，另有 `genout/msg_1006_18_22`（34字节、所有事件控制计数为0）按原摘要和CREATE归属单独保留，不造事件段。首次候选运行 52347874958 在总范围断言失败，精确复查固定catalogue发现该口径差异，修正总源脚本/有事件脚本双分母与零段查询。全量索引检查拆为独立job，与既有flag-evidence并行，避免累计时限与无效等待；原有检查不减。解析条件组分别为 REQUEST 92、ACCEPT 654、MESSAGE 1979、CLEAN 7，合计2732；另保留 ACCEPT 15、MESSAGE 5 个未解析例外段。每条观察保留来源报告位置与摘要，依角色解释其结果：接取同输入回复、交付确认返回、消息首窗或早期效果、清理受控返回不能相互替代。独立回复对照单列；联合接取11组没有完整同输入回复，保留单组的原始结论。

## 运行边界

既有23组分段测试、22个明确数量夹具仍限于独立测试。复用此前51段原观察决策后，22个夹具中18段为实际扣物冲突、3段仅应答、1段未接受；与14个有可重放背包回执的段完全不相交。全部51段按14背包重放、21扣物冲突、3仅应答、1未接受、3中心位置、4货币、5 DR未解分列。只让14个原观察重放段进入下一轮准入核验，不将其直接启用为正式功能。四村 WarpMan 送信参考另列四个发物点、四个交付点、12个阶段，实际启用仍需既有私人原件和实时绑定门禁；不宣称真实出生到交付、原生经验、全部地图或玩家实机已通过。该入口不启用任何 ExChangeMan 新交互，不把源回执转换为玩家存档。

## 使用与后续

```sh
python -m tools.stoneage_quest_lifecycle_frontier
python -m tools.stoneage_quest_lifecycle_frontier --script sainasu/event/event02_1
python -m tools.stoneage_quest_lifecycle_frontier --frontier archive_replay_to_runtime_gate
python -m tools.stoneage_quest_lifecycle_frontier --frontier service_boundary
python -m tools.stoneage_quest_lifecycle_frontier --runtime
python -m unittest tests.test_stoneage_quest_lifecycle_frontier
```

下一工作包优先从14个原观察背包重放段寻找足够证据、可共享的安全运行准入；对确缺原址或服务返回的条目保留阻碍，不能以重复对照无限延长任务。该索引不是全游戏完成率，也不覆盖其他函数族（WarpMan、Quiz、TimeMan 等）的全部事件。按现有报告精确引用，不再复制大量源数据。
