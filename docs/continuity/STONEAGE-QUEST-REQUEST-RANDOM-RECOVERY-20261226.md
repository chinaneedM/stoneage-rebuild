# 任务剧情 · 随机发物前的扣物与中断恢复

接续[71 与 72](STONEAGE-QUEST-REQUEST-FLAG-71-20261226.md)。[#1395](https://github.com/chinaneedM/stoneage-rebuild/pull/1395) 合入 `7d54e5ae08466407e501a07577dbd5cfb6252178`，树 `2300563389876d67ec00dc3b52e0911a0eee2d8b`，[主线复验](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/51924749320) 通过。CURRENT、依赖锁和冻结模块不变。

## 原件中有重复和空位

在既有 PC 原件中按摘要重读 33 份脚本、50 段声明。按段核对文件、段号、位置、段摘要和参数摘要。[数值记录](../../research/recovered/STONEAGE-QUEST-REQUEST-RANDOM-OPERANDS-20261226.json)保留 960 个逗号分隔字段，其中 959 个数值，逐段计有 241 个重复位置。`quiz/equiz_03` 第 0 段的第 2 个字段为空，保留为 null。按段排序去重后得到 718 项，逐段与 WORLD09 一致。旧索引可查编号集合，不能恢复原始顺序和重复次数。重复位置的意义、空值处理、抽取范围、概率和具体发物结果均未证。

39 段有进入随机服务的证据，共 847 个字段，其中 228 次重复和 1 个空位。其余 11 段共 113 个数值字段。5 段停在队伍检查，4 段先到宠物服务，1 段停在姓名读取，1 段条件异常。声明不能补足调用证据。

## 按所在段与实际输入核账

| 已到随机服务的扣物声明 | 段 | 组 | 不同输入 | 观察 | 已观察到的效果 |
|---|---:|---:|---:|---:|---|
| 未写数量 | 31 | 68 | 188 | 188 | 共清 214 个物理格 |
| 显式写 1 | 5 | 5 | 32 | 37 | 扣物调用返回，未清格 |
| 无扣物声明 | 3 | 3 | 6 | 7 | 未进入扣物 |
| 合计 | 39 | 76 | 226 | 232 | 无随机服务返回证据 |

[输入核验](../../tools/stoneage_quest_request_random_inputs.py)绑定脚本、段、组、段摘要和五项输入，物品按实际格位保留。34 条基线、111 条变体、84 条关键词分支和 3 条 71 连续记录分别保留。5 个排列对照与基线重合。创建失败和插入失败到达的观察输入相同，历史各异。去重只影响计数。关键词另有 60 条纯扣物返回，未列入随机服务。清格均可回指同段扣物编号，未发现同段候选编号与扣物编号重合。这些相关性仅限本批观察，不能推出通用扣物算法。

## 中断时磁盘保留哪一步

[临时存档核验](../../tools/stoneage_quest_request_random_recovery.py)使用隔离目录和项目已有编解码器。每次从磁盘重新核对完整快照，只在副本依次清格。230 条可重放到服务入口，每条拒绝两次，前后字节相同。该拒绝是测试保护措施。没有调用服务、补造返回、发布草稿或读取用户存档。

71 正常记录沿用已验收的 6 次接触和 1292 的来源标识。另两条仅承认前 2 次接触的快照，第三步失败后原档仍有 19645 和第 9 至 12 格的四件材料。后续观察没有已提交前态，拒绝开始重放。

[进程中断测试](../../tests/test_stoneage_quest_request_random_crash.py)在同编号双份材料扣完第一个和第二个、带完成标记的关键词分支清格后、71 正常路线未扣物时分别退出。在独立解释器中只传目录与记录键重读，并逐字节复核目录。测试也拒绝同背包异来源、类型替换、残缺文件与伪造成功。结论限于项目临时档，原生事务、原生回滚与 Windows 实机表现待核。

## 复核与续接

在仓库根目录执行以下检查。原件可用时另运行 random_operands 的 `--root` 选项，指定含 data 的私有目录，输出须与公开数值记录逐字节一致。

```sh
python -m tools.stoneage_quest_request_random_operands
python -m tools.stoneage_quest_request_random_audit
python -m tools.stoneage_quest_request_random_recovery
python -m unittest tests.test_stoneage_quest_request_random_operands tests.test_stoneage_quest_request_random_audit tests.test_stoneage_quest_request_random_recovery tests.test_stoneage_quest_request_random_crash
```

接续追查 71 的八件材料及 1292 的原件引用。服务回执仍缺，禁止据此前进到发奖、完成或正式存档。回退时单独撤销本次合入，保留既有观察。
