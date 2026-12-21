# MAP_WORLD｜300 区条件入口与 117 费用的跨载体静态复核

2026-12-21，承接 [#1130 四出生点连续往返](STONEAGE-MAP-WORLD-REGION300-BIRTH-WALK-20261221.md)。本轮只作来源限定的静态证据核对，不修改运行、任务条件或拓扑。

## 恢复身份

- 主仓 main `5a3154fb950a91bcc54779f4cba8cc8b88dfb60c`，tree `4243f49008bbfe0f3d99215531f98f103e84947c`，精确 push 50711836827 success。冻结 CURRENT blob `c89e0e33537990aa2132b47c40fef49a985a935c`（2709173 bytes）与现行依赖锁一致。
- PET main `ccbd19b689853c7dbc06610f518d127c1ce936cc`，tree `e09bf4cd136b5ff5fc29cf4d5906debd25905025`。该 SHA 无 push run；#936 候选 `fec2f6108ca35d5255dafc590ac0a5b809c465f2` 同树，49512187991 success。
- CHAT 核远端；当前本地无私人 R3 包、无原始载体和可访问 Git checkout，未运行 R3 或实走。首次读取 R1 输出发生截断，随后改按 R2 活动段、精确树与目标收据过滤。MAP_WORLD 唯一活动，不解锁任务或其他模块。

## 五个脚本的 FREE 字段实际摘要复核

保存版依据 [原始脚本派生收据](../../research/recovered/STONEAGE-QUEST-STORY-MODULE-02-ORIGINAL-WARPMAN-CONDITION-SOURCE-R1.json)（blob `006f47a7aed7a565a643d6bf0d1f477a584d63db`）及 [区域回放](../../research/recovered/STONEAGE-MAP-WORLD-REGIONAL-REPLAY-20261218.json)（blob `12f83ce09e60ab4efcdae544638f969462661edc`）。对另一公开后期 PC 载体 [gavinlinasd/StoneAge 固定提交](https://github.com/gavinlinasd/StoneAge/tree/1f90cb6cb57c1df70f39cde77a5a8ccd98b66c56/gmsv/data/npc/genout) 的五个同名参数文件，独立提取 FREE、MONEY、WARP，使用 Python hashlib.sha256 对 FREE 冒号后的 ASCII 字段（无行终止符）复算。五个均与保存版收据的 original_FREE_decoded_cp950_utf8_sha256 一致；数值及目标也一致。

| 参数文件后缀 | FREE | MONEY | WARP | 后期 Git blob |
|---|---|---:|---|---|
| 300_118_171 | LV>79&ENDEV=4 | -1 | 300,120,171 | a36baac425aca009c08f4ae19712c770fe6c5501 |
| 300_182_162 | LV>64&ENDEV=4 | -1 | 30307,10,6 | 7a99f6ae35bc8be8db6d96cf1bee3fb0e0b36fb1 |
| 300_247_222 | LV>64&ENDEV=4 | -1 | 30301,23,37 | 902a7f7b82f3f88af054449758f0eb8f2196a3a2 |
| 31705_25_8 | ENDEV=28&NOWEV=31,ENDEV=28&ENDEV=31 | -1 | 31706,37,75 | 9f43d18b7f8246dc206aa627d36eb30becd1b6c3 |
| 117_6_5 | 空字符串 | 1 | 110,23,27 | 07f4be41c8584bc19adf399f32e63d83a1c301c8 |

四个不同 FREE 字符串的 SHA256（表顺序去重）：
```
0a9d026972bb2db31989743edfa52e954bdfa04b3d052b980b7109f34997a78e
53e41172d47d298a898cb876895c647db9b6acd5a4000899cdf260d8f065b65d
6bfc8aadd3444379072ce19afd443f8b06df0e9b7199d0b681cffd35b47d374a
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

上述是字段级一致，不是文件字节同一性。后期树记录的文件大小与保存版一致，但连接器对非 UTF-8 原始 Git blob 读取拒绝，文本接口存在解码转换，不能以其 base64 代替原始字节。不把后期代码或配置视作保存版同服证明，也不把重复载体视为独立史证。

## 后期代码线索及严格边界

- [npc_eventaction.c L1362–1394](https://github.com/gavinlinasd/StoneAge/blob/1f90cb6cb57c1df70f39cde77a5a8ccd98b66c56/gmsv/src/npc/npc_eventaction.c#L1362-L1394) 的 NPC_ActionPassCheck 按逗号分组尝试、组内 & 全部通过后返回 TRUE。仅在这一代码分支可说明 31705 条件为两组选一；保存版原生判断未证。
- [npc_warpman.c L143–210](https://github.com/gavinlinasd/StoneAge/blob/1f90cb6cb57c1df70f39cde77a5a8ccd98b66c56/gmsv/src/npc/npc_warpman.c#L143-L210) 对玩家交谈、朝向和队伍等作判断；[char_walk.c L270–380](https://github.com/gavinlinasd/StoneAge/blob/1f90cb6cb57c1df70f39cde77a5a8ccd98b66c56/gmsv/src/char/char_walk.c#L270-L380) 在移动时处理对象阻挡及前后回调。这不足以确定同格普通传送与 WarpMan 的注册和事件分派先后，也不确定 300(118,171) 保存版实际占位。
- [npc_warpman.c L259–348](https://github.com/gavinlinasd/StoneAge/blob/1f90cb6cb57c1df70f39cde77a5a8ccd98b66c56/gmsv/src/npc/npc_warpman.c#L259-L348) 在特定付费对话分支先读 MONEY，再检查玩家当前 floor==117；进入该分支时以当前金币覆盖费用，>=10 时整数费用变量执行 *=0.9，1–9 时仍为全部当前金币；0 时立即传送至 117(225,13) 并返回。不是一石币固定费。其后的 [确认与扣款段 L395–495](https://github.com/gavinlinasd/StoneAge/blob/1f90cb6cb57c1df70f39cde77a5a8ccd98b66c56/gmsv/src/npc/npc_warpman.c#L395-L495) 另有确认、余额及扣款处理。这里只描述后期代码的条件路径，不声称空 FREE 的实际运行结果、编译宏、原生交互或保存版费用已验证。

## 接续及停止条件

普通覆盖仍 193/223，四出生点区域连续往返 68/79，保留 11 张，正式新增边 0。817 仍未证同版出口。本轮完成五字段摘要关联与后期代码比较，不增加任何可达地图，不执行事件、不触碰玩家存档。下一步需要私人 R3/保存版同载体 NPC 生成参数、服务器事件分派及编译证据；先确认 300 三处对象占位/触发优先，独立复核 117 的空 FREE、费用及零余额分支；只有原始证据满足才接入同一游戏。817 不借用后期出口。公开文本记录不能替代运行验收。候选仅文档，可不合入或以独立前向提交回退。
