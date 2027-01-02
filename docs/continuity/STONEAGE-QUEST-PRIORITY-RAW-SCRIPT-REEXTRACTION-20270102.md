# QUEST_STORY｜10 组优先 REQUEST/ACCEPT 原始脚本再提取与命令顺序核验（2027-01-02）

## 原件与范围

从已重新验明 SHA-256 的完整混合 2.5 父 RAR 中，重新提取 10 组优先 REQUEST/ACCEPT 关联所涉及的 **14 份唯一 NPC 脚本**。全部 14 次成员读取正常结束，原始文件 SHA-256 全部与既有原始条件收据逐一相符。原脚本字节不公开；仅保存脚本路径、大小、摘要和核验状态。

- 父档：`stoneage-preserved-mixed25-original.rar`
- 父档 SHA-256：`d71e2e6766e8eac9f3fd1a8d3ab910b4b903daaf5f26f4077f07660d0102faa5`
- 原始条件收据 blob：`87c69ca409e2415e0cdb092c6b2bd915dce338c5`
- 覆盖：10 条关联边、9 个目标索引、20 条 REQUEST/ACCEPT 关联记录、19 个唯一事件段（同一 ACCEPT 段被两个 REQUEST 边复用）。

## 原始脚本声明顺序

### REQUEST

10/10 个 REQUEST 段均以一个 `GetItem` 声明结束；10/10 均没有 `EndSetFlg` 声明。

### ACCEPT

10/10 个 ACCEPT 段均有 `EndSetFlg`，且它在每个 ACCEPT 段的源文件命令顺序中都是最后一项。7/10 个关联记录包含 `GetItem`，8/10 包含 `DelItem`。命令顺序并不统一：

| ACCEPT 段声明顺序 | 关联记录数 |
|---|---:|
| `GetItem → DelItem → EndSetFlg` | 4 |
| `DelItem → GetItem → EndSetFlg` | 3 |
| `DelItem → EndSetFlg` | 1 |
| `EndSetFlg` | 2 |

例如，ruri01 的 ACCEPT 先删除 2698、2699，再声明发放 2701；与若干先 GetItem 再 DelItem 的事件段不同。不能把所有 ACCEPT 统一抽象成固定的“先扣物”或“先发物”。

## 对 GetItem 的准确结论

原始 NPC 脚本只声明 `GetItem` 命令，没有在该事件段内显式写出“根据 GetItem 返回值走成功/失败分支”的条件或跳转。因此本轮能确认的是**脚本声明及其先后顺序**，不能确认：

- 背包满、物品表限制或物品工厂失败时，原生 `GetItem` 返回什么；
- 失败时是否中止当前事件段、跳过后续命令或回滚此前操作；
- REQUEST 中 `GetItem` 成功后，NOWEVENT 是由 REQUEST 主流程自动设置，还是由其他原生入口写入；
- ACCEPT 最后一个 `EndSetFlg` 的 mixed25 原生 helper 实际怎样改写 NOWEVENT/ENDEVENT。

这些问题必须由完整且 SHA/CRC 通过的同版 GMSV 原生代码或可复验的只读探针回答。不能拿后期固定源码模型代替 mixed25 实际部署。

## 研究意义与限制

本轮新证据把 14 份 NPC 源脚本重新绑定到已验证的父 RAR，并恢复了 20 条优先 REQUEST/ACCEPT 记录的原始命令顺序。它补强的是**原始脚本来源资格与声明顺序**，不是服务执行回执、玩家状态变化或任务完成证据。

机器收据：[`STONEAGE-QUEST-PRIORITY-RAW-SCRIPT-REEXTRACTION-20270102.json`](../../research/recovered/STONEAGE-QUEST-PRIORITY-RAW-SCRIPT-REEXTRACTION-20270102.json)。

## NEXT

取得完整 GMSV（1,897,867 B；RAR CRC32 `6e31b63a`；历史完整 SHA-256 `d5b08dbcbf9e8736ba8598e38e5901f123d2bff544a9cae53a9ff88ce1971e00`），再重跑既有只读 REQUEST/ACCEPT 探针，重点观测 `GetItem` 成功/失败边界、REQUEST 是否自动写 NOWEVENT、ACCEPT 的 `EndSetFlg` 调用顺序及 CLEAN 清除语义。不得把脚本声明顺序等同于已经观察到的原生返回行为。
