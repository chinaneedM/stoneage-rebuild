# 任务剧情 · 23 个非站点待回复输入的原始源码复核（2026-12-27）

本报告承接[57 项非站点覆盖清点](STONEAGE-QUEST-NONSTATION-OPENING-COVERAGE-20261227.md)和[23 项来源分支索引](../../research/recovered/STONEAGE-QUEST-NONSTATION-PENDING-SOURCE-TARGETS-20261227.json)。本轮取得此前保存在个人 Library 的 NPC 私人派生 ZIP，在本地只读复核原始 CP950 文件；私人 ZIP 未上传、未写入 Git。

## 一、原始包与脚本复核

- 私人 NPC ZIP SHA-256：`c35ed12638f5ff1eb7e076d8989010b083fe529db5543d50bfc52a179f3eab2f`
- ZIP 大小：995,176 字节；2,205 个成员；解压成员合计 1,930,332 字节。
- ZIP 完整性测试通过，成员 CRC 无错误。
- 20 个目标 NPC 脚本逐文件复核：字节数及 SHA-256 均与固定 NPC 来源索引一致。
- 23 个目标 ACCEPT 段逐段复核：块序号、EventNo、TYPE、EVENT 条件摘要均与固定脚本目录一致。
- 23 个目标的受控输入均通过对应条件组的静态条件求值；这是输入与源码条件相容，不代表原生调度器已经派发或 NPC 已经回复。

## 二、解析器序号缺陷与修复

首次复核发现 `giiru/event/garunaev6` 存在一个没有 `EventNo` 字段的独立 MESSAGE 块。旧解析器仅以 `EventNo` 作为块起点，会漏掉该块，使后续块序号整体错位；这也是首次复核时某个目标序号落到 MESSAGE 而不是 ACCEPT 的原因。

原始目录的序号按 TYPE 块计数，因此解析器已改为以 `TYPE` 行作为块起点、以 `EventEnd` 作为边界。缺少 `EventNo` 的 MESSAGE 块仍占据独立序号，但其 event_number 保持 null，不伪造编号。单元测试已增加缺失 EventNo 的中间块用例。

## 三、NPC 创建配置与模板复核

- 21 个唯一 NPC 创建块，分布在 12 个原始创建文件中。
- 12 个创建文件逐文件 SHA-256 与 NPC 来源索引一致。
- 21 个创建块的原始偏移切片 SHA-256 全部一致。
- 每个创建块的 floorid、borncorner、createnum、dir、graphicname、enemy 均与派生索引相符；enemy 仍指向对应脚本路径。
- 交互模板 `jaruga/event/event.template` 文件摘要一致，模板标识为 `changeevent`，functionset 为 `ExChangeMan`。

## 四、证据边界

1. 本次复核的是私人派生 ZIP 和社区混合 2.5 保存包中的 PC 端素材。原始 361 MB 社区 RAR 本体未在本轮重新计算摘要；不能把该来源提升为已认证官方零售构建或真实运行服务器。
2. 所有相关来源的历史归属仍为 UNRESOLVED；创建配置和模板引用不等于历史人物身份认证。
3. 条件求值只检验受控开窗状态与脚本条件相容，不证明原生 NPC 事件调度、实际对白、奖励发放、服务返回或连续玩家会话。
4. 地图坐标只验证来源网格边界；不代表地形、碰撞、可达性或交互已通过实机验证。
5. 本轮没有读取或写入玩家存档，没有启用任务玩法，也没有把 23 个 opening-only 输入标记为完成。

## 五、复算入口

公开派生工具：

```sh
python -m tools.stoneage_quest_nonstation_source_branch_inventory
python -m unittest tests.test_stoneage_quest_nonstation_source_branch_inventory
python -m unittest tests.test_stoneage_quest_nonstation_raw_source_replay
```

若本地保留同一私人 ZIP，可运行：

```sh
python -m tools.stoneage_quest_nonstation_raw_source_replay \
  --npc-archive "$STONEAGE_NPC_PRIVATE_ZIP"
```

私有 ZIP 不得提交到 Git。公开报告只保留摘要、偏移、条件摘要和数值派生信息。

## 六、结论与下一工作包

23 个非站点待回复输入现已完成来源目录、原始 CP950 ACCEPT 块、NPC 创建块和 ExChangeMan 模板的静态复核。原始解析器已修正 TYPE/EventEnd 分块规则；非站点精确回复身份审查也已独立接入，仍须保持直接见证、比较、预期和其他选段四类证据分离。

下一阶段转向 45 个站点 opening-only 输入的精确回复身份审查。不得把站点服务停点或跨试验相似状态拼成任务完成；先查清来源位置、选段与完整六字段输入身份，再决定是否需要补充原始分支证据。

## 2026-12-28 接续

[两组待核开窗复核](STONEAGE-QUEST-PENDING-INPUT-AUDIT-20261228.md)已覆盖上述下一步，补入整段摘要、地图分组、独立 DAT 恢复与操作数修正。旧候选工具中的推断标记和计数以新记录为准，保留本页的复核历史。
