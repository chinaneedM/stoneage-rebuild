# 任务剧情 · 交谈回执与临时档位置的核对

接续[连续交付对照](STONEAGE-QUEST-REQUEST-CONTINUOUS-INPUTS-20261227.md)。[#1429](https://github.com/chinaneedM/stoneage-rebuild/pull/1429) 合入 `a93ac902cfc6cb2d7605ea93bfa44573b49c6e2a`，树 `211b532a3f4465550032eacfb88ce8b9e272e32c`，[主线复验](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52068949750)通过。仅使用已有的 PC 数值记录及可销毁的本地试验档。

## 相同一次写入曾经可以推进两次

在[分段临时档](../../tools/stoneage_quest_request_section_saves.py)的 initial、exchange、from39 中，令一次保存尚未完成时再次提交首条交谈，原试验会写两次并把位置从 0 推进至 2。exchange 会跳过 27 号材料保留检查，from39 会跳过 46 号空包换物停点。另一种故障是替换已经完成，返回确认前抛出异常。此时原试验仍在第 0 步，重新打开也不再承认已写入的内容。

[临时交谈](../../tools/stoneage_quest_request_other_lab.py)与[23–26 号分段试验](../../tools/stoneage_quest_request_garuna_lab.py)现共用[单次写入校验](../../tools/stoneage_quest_request_checkpoint.py)。读取、替换和核实写入期间拒绝嵌套操作。写入异常后读回原件可重试，读回本次实际尝试过的完整内容只推进一步。读回本身失效时，在重新读到这两者之一前不能再次提交。未尝试过的下一步、跨档内容、较早内容均不能替代当前记录。

无变化的交谈可共用相同档案内容。保留当前试验内的独立行号，不从背包或档案反推看过哪些窗口。公开行号与计划不可改写。此处没有改动玩家档格式，也没有证明跨进程冷启动可检测历史文件替换。

- 交谈基类及其子类共 18 个模块，1,700 份试验计划含 2,031 次调用，53 处写入，其余 1,978 次无写入。逐个写入点另测重入提交、重入打开、重入读取、替换后丢确认、首次读回失败、未尝试的后态与倒退，共 318 个试验通过。
- 23–26 号的两份近侧、四份远侧档案合计 40 步，逐步验证嵌套读写与丢失确认。仍未连通 31204 两侧。故障发生在临时档的存储调用中，未证明原生客户端有同类故障。

## 补核 28 份独立对照与 47 次交谈

[23–26 号对照](../../tools/stoneage_quest_request_garuna.py)和[交接核验](../../tools/stoneage_quest_request_garuna_handoffs.py)以前只检查部分字段，外层原文件摘要仍会阻止原始文件被替换。逐份改空 28 条对照的 10 个字段后，两个内部入口现在都拒绝全部 280 个改动。完整核对脚本位置、角色初态、选段、回复、故障阶段和实际物品格位。

- 25、26 号各有一份缺少 2414 的空包对照及一份满包对照。两者选段、窗口与回复相同。空包各在第 5 格取得 2499、2500 并置进行位，满包没有入包或置位。前置完成标志均为给定。
- 完成后的独立重访与去另一处的对照有相同的前后状态、231 窗口和答复 4，分别选第 9 和第 5 段。两条均不增加原来的五步连续记录。

[20、21、27、46 号等分支记录](../../tools/stoneage_quest_request_divergent.py)有 28 份样本。逐行核对其中 43 次有窗返回、1 次无窗返回、2 次未选段停点以及 1 次没有事后状态的随机服务调用。字段类型、翻页顺序、选择组、发物请求和末次选段任一改变均拒绝。对 46 号，via_aux 第二步与预置 2768 的换物行完全相同，前者的取得过程属于前一步，后者没有这一步。不得拼接。

## 复验与下一步

```sh
python -m unittest tests.test_stoneage_quest_request_section_saves tests.test_stoneage_quest_request_other_lab tests.test_stoneage_quest_request_checkpoint
python -m unittest tests.test_stoneage_quest_request_garuna tests.test_stoneage_quest_request_garuna_handoffs tests.test_stoneage_quest_request_garuna_lab tests.test_stoneage_quest_request_divergent
```

下一步按同一记录的实际位置追踪材料取得、扣除与再次交谈，对照 46 号守点的原始条件，优先分清 21、27、46 号和 23–26 号的独立输入与连续记录。服务未返、材料未证、入场未证保持断点。正式入口、玩家档、其他模块冻结和战斗锁定不变。回退时一并撤回此次工具、测试和接续记录，无数据迁移。
