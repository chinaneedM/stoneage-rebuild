# QUEST_STORY｜14个剩余非驻点 REQUEST/ACCEPT 候选目标与 NPC CREATE 来源绑定（2027-01-03）

## 范围

承接全量条件/动作语法盘点，将此前23个待接续目标中尚未进入十组高优先级原条件核验的14个目标单独切片，复核 REQUEST/ACCEPT 候选关系、脚本/事件段身份与 NPC CREATE 来源绑定。

来源固定：

- 候选关系报告 Git Blob：`2ec952cc1a3d34b31b485340a4499d086bb94508`
- NPC CREATE 绑定报告 Git Blob：`8b9056f2890d32eed887282e66cb6305b1983f9a`
- 任务目录 Git Blob：`52db8b4b6cd43cd2afa4a8d2e8460f214933f5e2`
- 私有 NPC ZIP：995,176 B，SHA-256 `c35ed12638f5ff1eb7e076d8989010b083fe529db5543d50bfc52a179f3eab2f`，2,205/2,205 CRC 已验证。

该批目标索引：7、9、12、15、31、36、37、38、39、40、51、52、55、58。

## 关系矩阵

14个目标对应30条候选边、16份不同 REQUEST 脚本、12份不同 ACCEPT 脚本。保留每条边，不把同号或同脚本关系提升为唯一任务链。

| 候选关系类别 | 边数 |
|---|---:|
| 同脚本且同 EventNo | 10 |
| 跨脚本但同 EventNo | 12 |
| REQUEST 的 EventNo = -1 | 7 |
| 其他候选关系 | 1 |
| 合计 | **30** |

其中8条边存在物品数字引用交集。数字交集仅是来源关联线索，不证明玩家持有、物品转移、满足条件或实际交付。

## 14个目标的原脚本与 CREATE 绑定

| 目标 | ACCEPT脚本／段 | EventNo | 条件语法 | 目标动作字段 | 候选REQUEST脚本 | 来源CREATE配置（段、楼层、坐标） |
|---:|---|---:|---|---|---|---|
| 7 | `giiru/event/garunaev1` #6 | 25 | supported_and | DelItem、EndSetFlg、GetItem | `garunaev1`、`garunaev4`、`garunaev7` | `garunaev1.create` #0；31103；(18,10) |
| 9 | `giiru/event/garunaev4` #6 | 26 | supported_and | DelItem、EndSetFlg、GetItem | `garunaev1`、`garunaev4`、`garunaev8` | `garunaev1.create` #3；31003；(13,5) |
| 12 | `giiru/event/giruev2_2` #3 | 27 | supported_and | DelItem、GetItem | `giruev2_1`、`giruev2_2` | `giruev2.create` #1；31805；(33,23) |
| 15 | `jaruga/event/20501ev3` #2 | 18 | supported_and | DelItem、EndSetFlg、GetItem | `20501ev1`、`20501ev3`、`20501ev5` | `20501ev.create` #2；3300；(60,75) |
| 31 | `jaruga/event/event20_1` #3 | 21 | supported_atom | DelItem | `event20_2`、`event20_6` | `event20.create` #0；3400；(59,66) |
| 36 | `jaruga/event/event20_6` #0 | 21 | supported_and | GetItem | `event20_6` | `event20.create` #5；20608；(9,3) |
| 37 | `jaruga/event/event20_6` #1 | 21 | supported_and | 无目录动作字段 | `event20_6` | `event20.create` #5；20608；(9,3) |
| 38 | `jaruga/event/hekisei01` #0 | 46 | supported_and | DelItem、EndSetFlg、GetItem | `hekisei` | `hekisei.create` #0；21215；(25,30) |
| 39 | `jaruga/event/hekisei03` #1 | 46 | supported_or | DelItem、GetItem | `hekisei` | `hekisei.create` #3；21308；(20,3) |
| 40 | `jaruga/event/hekisei03` #1 | 46 | supported_or | DelItem、GetItem | `hekisei` | `hekisei.create` #3；21308；(20,3) |
| 51 | `sainasu/event/event09` #0 | 9 | supported_and | EndSetFlg、GetItem | `event09` | `event09-12.create` #0；1200；(97,75) |
| 52 | `sainasu/event/event10` #0 | 10 | supported_and | DelItem、EndSetFlg、GetItem | `event10` | `event09-12.create` #1；1300；(65,65) |
| 55 | `sainasu/event/event11` #1 | 11 | supported_and | DelItem、EndSetFlg、GetItem | `event11` | `event09-12.create` #2；1400；(71,76) |
| 58 | `sainasu/event/genou_1` #0 | 42 | missing_detail | DelItem、EndSetFlg、GetItem | `genou_3` | `genou/genou.create` #0；11215；(10,10) |

路径表中的脚本简称均继承所在目录前缀。每一目标和 REQUEST 关系均有完整原脚本文件 SHA 与事件段 SHA 逐项核对；完整摘要保存在机器报告，不公开原脚本文字。

### REQUEST 候选侧的条件/动作状态

30条边的REQUEST侧条件/动作状态也已逐边连接：

- 目标7：同脚本同EventNo 25候选为supported_or/GetItem；另两条EventNo=-1候选分别为supported_and/DelItem+GetItem、supported_or/GetItem。
- 目标9：同脚本同EventNo 26候选为supported_or/GetItem；另两条EventNo=-1候选分别为supported_and/DelItem+GetItem、supported_or/GetItem。
- 目标12：跨脚本同EventNo 27候选为supported_and、无目录动作字段；另有EventNo=-1候选为supported_atom/GetItem。
- 目标15：同脚本同EventNo 18候选为supported_atom/GetItem；另两条EventNo=-1候选为supported_atom/DelItem+GetItem。
- 目标31：EventNo 21跨脚本候选为supported_and/DelItem；EventNo 20另一候选为supported_atom/DelItem。
- 目标36/37：同脚本同EventNo 21候选均为supported_and/DelItem。
- 目标38/39/40：各自均有3条跨脚本同EventNo 46候选，REQUEST侧均为supported_and、无目录动作字段。
- 目标51/52/55：同脚本同EventNo 9/10/11候选均为supported_and、无目录动作字段。
- 目标58：跨脚本同EventNo 42候选的REQUEST侧也缺少条件细节，且无目录动作字段。

“无目录动作字段”仅表示当前来源目录未记录对应动作命令，不等于实际执行路径没有副作用。上述状态只反映语法和目录字段，不证明条件兼容、事件派发或玩家状态结果。

## NPC CREATE 绑定的边界

30/30条关系边均能绑定到 CREATE 源文件、CREATE 段、段 SHA、楼层字段与坐标字段；绑定状态均为 `PARTIAL_BINDING`，`origin_class` 仍为 `UNRESOLVED`。

- 12个不同目标 CREATE 身份、16个不同 REQUEST CREATE 身份。
- 11条关系边的 REQUEST/ACCEPT 指向同一 CREATE 身份。
- 12条同楼层，18条不同楼层；11条同出生坐标。
- 这些是静态 CREATE 配置字段，不是实际NPC已生成、地图可达、可交谈或已派发任务的证明。
- 目标39与40指向同一 ACCEPT 源脚本/段和同一 CREATE 绑定；仍保留为两个独立目标索引，不合并为一个任务。

## 条件与动作来源连接

每条候选边已关联全量语法盘点中的条件状态与动作命令名称。只记录状态/命令集合，不复制原条件文本或动作原操作数字面值。后续必须回到原来源核对条件字节和操作顺序，不能仅凭同 EventNo、同脚本或数字物品交集选定候选边。

## 下一步

1. 对14个目标逐项取得可公开复核的原条件与动作操作数摘要；4个未支持条件token和缺失细节段继续OPEN。
2. 将 REQUEST/ACCEPT 候选边与源 CREATE 身份、物品检查、DelItem/GetItem、石币、旗标更新顺序逐项对照。
3. 对 EventNo=-1 的7条边单独处理；不得用目标 EventNo 或最近脚本段推断它们的派发顺序。
4. 对同号跨脚本的12条边，检查来源中的显式连接证据；无显式连接就保持候选关系，不建立唯一链。
5. 在所有来源链核实后，才进入隔离运行时状态测试；不读取真实玩家存档，不证明实际任务完成。

## 机器回归与限制

- 工具：`tools/stoneage_quest_nonstation_14_target_followup.py`
- 测试：`tests/test_stoneage_quest_nonstation_14_target_followup.py`
- CI：`.github/workflows/quest-nonstation-14-followup.yml`

本轮只建立来源关系与静态CREATE绑定；未执行NPC派发、未验证玩家交互、服务返回、物品转移、玩家状态写入、存档读写或任务完成。官方大陆1.82同版部署身份仍未认证；NPC/PET/地图/装备冻结、战斗锁定保持不变。
