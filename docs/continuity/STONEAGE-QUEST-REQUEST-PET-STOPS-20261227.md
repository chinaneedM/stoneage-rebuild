# 任务剧情 · 6、31 号的交谈记录和临时档读回

接续[服务边界](STONEAGE-QUEST-REQUEST-SERVICE-BOUNDARY-20261227.md)。[#1434](https://github.com/chinaneedM/stoneage-rebuild/pull/1434) 合入 `4d9ad6f75befe9fdb1e95ad2da49f9ecbb394b28`，树 `c09abc8692b95351ba6b53dc6d8bb81314db2f4b`。[任务检查](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52079041986)和[主线复验](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52080249201)通过。下标从零起算。仅使用已固定的 PC 数值回执和一次性测试目录。

## 能从存档读回什么

| 样本 | 回执里能看到的变化 | 重新读档的结果 |
| --- | --- | --- |
| 1 号后接 6 号，出生点 3、4 各 8 条往返路线 | 完成 1，进行 6，第 5 格保留 2427，第 6、7 格各一件 2414。答复 4、1 到达发宠调用 | 16 档均读回第 12 步。物品和任务标志保持不变，未写入发宠结果 |
| 28 号站点连续样本 | 第 6 行发 2517 到第 10 格并结束 28，第 7 行接取 31 | [站点临时档](../../tools/stoneage_quest_request_station_followups.py)只保存到第 5 行。读回仍为 31 级、进行 28、无完成位、第 5–9 格五件 |
| 28 号四组重访 | 正常组首次入格，创建或插入故障组第二次补入，满包组两次未入格 | 正常组原有五件未扣，首次被标为 retained。其他三组首次为 incomplete。四组第二次均无已保存的上一步，未提交 2517 |
| 6 号两处与 31 号五处独立确认 | 发宠调用前均未进入扣物。取消与确认各用独立档 | 能读回各自的预置初态。没有服务返回、扣物、发宠或任务完成的新证据 |

站点档采用已有的严格提交条件。交谈中看见完成位与获得可续接的存档是两项检查。以上不改变原始试验结果，也不推断原客户端如何恢复。

## 哪些记录容易误接

[发宠核对](../../tools/stoneage_quest_request_pet_stops.py)逐段核对 25 个声明。17 个 ACCEPT 段在确认时到达服务，4 个 MESSAGE 段在首轮调用时到达服务，另 4 个 ACCEPT 段的 5 个条件组停在队伍检查。17 个确认段中，11 段有扣物声明、6 段有发物声明、17 段有写结束标志的声明。没有把这些声明计作已经执行的操作。

- [独立确认表](../../research/recovered/STONEAGE-QUEST-REQUEST-SERVICE-DECISIONS-20261226.json)的 17 份扫描只有 7 种。相同的三组下标为 13–17 加 26、42，27 加 51，43–45 加 47。附上读取摘要和完整五项初态仍只有 13 种。31 号的 13–17 必须核对各自的脚本、原段摘要和试验位置。
- 6 号持一件 2414 的拒绝记录与试验 27 同初态，两件与试验 26 同初态。三件虽也选第 0 段，背包不同。从 1 号返回的记录还保留 2427 和完成 1。第一个物品创建或插入失败后重试写第 6、7 格，第二个失败后只补第 7 格。临时档拒绝只发一件的草稿。
- [其他连续记录](../../research/recovered/STONEAGE-QUEST-REQUEST-CARRIED-STOPS-20261226.json)中，44-0 和 63 的五项输入与各自的独立试验相同。44-14 使 2753 位于第 19 格，64 多了完成 63。均未跨样本续接。
- 31 号五处拒绝均沿用 31 级六件输入，独立确认只预置 1 级第 5 格单件 2517。[消息表](../../research/recovered/STONEAGE-QUEST-REQUEST-MESSAGE-SPECIAL-20261226.json)第 0–8 行起步已给定完成 28 和 31，四行还预置一件物品。只观察到开窗，空队伍对照均停在 `_rand`。队伍代码和发宠声明分别保留，未由开窗推算取得的宠物。

## 漏检与恢复试验

[往返测试工具](../../tools/stoneage_quest_request_six_roundtrip_lab.py)以前在读档抛错时可能保留原确认页。现在先清除待答页再读盘，更换存储适配器前也清除。页面标题不可就地改写。原服务记录、故障重试、来源与限制一起核验。另修复服务汇总、配对决策和特殊消息的内部核验，防止用重排的记录、虚构的后态或被改写的摘要生成结论。

[读档核验](../../tools/stoneage_quest_request_pet_recovery.py)覆盖 17 份取消档、17 份确认档及 16 份往返档。向 34 份独立档逐一传入其余 33 份答复，1,122 次均拒绝。50 份序列化档案交叉替换，2,450 次错放均被拒绝。两项分母不同。

[进程中断试验](../../tests/test_stoneage_quest_request_pet_recovery.py)保留上述 34 份独立档和一份等待最后确认的 6 号往返档，直接退出测试子进程。新解释器只接收目录与档名，复核 35 份文件。重建早期验证资料使用独立临时目录。被测目录在重建和读回期间均禁止写入，前后比较文件摘要、修改时间和目录清单。

## 复验与接续

```sh
python -m tools.stoneage_quest_request_pet_stops --details
python -m tools.stoneage_quest_request_station_followups --details
python -m tools.stoneage_quest_request_pet_recovery
python -m unittest tests.test_stoneage_quest_request_pet_stops tests.test_stoneage_quest_request_pet_recovery tests.test_stoneage_quest_request_station_followups tests.test_stoneage_quest_request_six_roundtrip_lab tests.test_stoneage_quest_request_message_special tests.test_stoneage_quest_request_service_review tests.test_stoneage_quest_request_pair_stops
```

原开窗表仍有 72 个输入待核，另有 5 个接取段和 12 个结束段缺连续记录。下一步对站点外 27 个待核输入扩大现有回执的检索范围，先查未连通的结束段 11、32、53、54，分清同段、同组、同初态和实际返回。未修改原回执、冻结模块或玩家档，正式入口关闭，战斗锁定。回退可整体撤回本次工具、测试、工作流和接续记录，无存档迁移。
