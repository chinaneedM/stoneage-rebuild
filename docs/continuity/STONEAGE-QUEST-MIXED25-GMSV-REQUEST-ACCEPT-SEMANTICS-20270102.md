# QUEST_STORY｜混合 2.5 完整 GMSV 原生任务旗标与交付语义复核（2027-01-02）

## 结论摘要

本轮解决了上一轮无法完整提取 GMSV 的阻塞。使用独立 7-Zip 26.07 从已保存的完整父 RAR 中重新提取原成员，RAR 头 CRC32、提取文件 CRC32、完整文件 SHA-256 和文件长度全部一致。PE 的 COFF 符号表与字符串表也完整可读。此前只有 `.text/.data/.rdata/.idata` 四个 PE 节能复验的限制已经解除。

最重要的新发现不是单纯“文件完整”，而是原生任务交付路径存在两种不同的失败处理：

1. `ThanksMsg → NPC_EventAdd` 路径会检查 `NPC_EventAdd` 返回值；失败时不会继续执行后面的 NOWEVENT/ENDEVENT 写入。但 `NPC_EventAddItem` 在多物品循环中途失败时，函数内没有看到回滚先前成功插入物品的路径，存在“部分发物但未写任务旗标”的静态风险。
2. `ThanksMsg → NPC_AcceptDel` 路径会检查 `NPC_AcceptDel` 的总体返回值，但 `NPC_AcceptDel` 内部调用 `NPC_EventAddItem` 和 `NPC_EventDelItem` 后没有检查这两个 helper 的返回值。若前置容量检查通过、后续单项发放或扣除失败，外层仍可能继续走到旗标处理。这是源代码控制流可证的失败传播缺口，尚未在真实玩家存档或完整游戏进程中动态触发。

因此，不能把 REQUEST/ACCEPT 当作一个统一、原子、自动回滚的事务。

## 原始载体身份

- 父档：`stoneage-preserved-mixed25-original.rar`
- 父档长度：361,255,180 B
- 父档 SHA-256：`d71e2e6766e8eac9f3fd1a8d3ab910b4b903daaf5f26f4077f07660d0102faa5`
- 原成员：`石器2.5客戶端+服務端+登入器/SA2.5服務端/gmsv/gmsv.exe`
- 原成员长度：1,897,867 B
- RAR 头 CRC32：`6e31b63a`
- 独立提取后 CRC32：`6e31b63a`
- 完整 GMSV SHA-256：`d5b08dbcbf9e8736ba8598e38e5901f123d2bff544a9cae53a9ff88ce1971e00`
- 提取器：7-Zip 26.07；精确成员测试返回 `Everything is Ok`

PE 为 I386 / PE32。COFF 符号表从文件偏移 1,742,336 开始，共 5,210 个符号，结束偏移 1,836,116；其后的字符串表长度字段为 61,751 B，完整覆盖到文件末尾。现已能从完整符号表读取 `_NPC_MsgDisp`、`_NPC_TypeCheck`、`_NPC_EventAdd`、`_NPC_AcceptDel`、物品 helper 和旗标 helper 的精确符号身份。

四个文件内容节再次与此前独立完整 GMSV 收据一致：`.text`、`.data`、`.rdata`、`.idata`。原始二进制不提交公开仓库；仓库仅保存来源长度、CRC、SHA、PE 结构和函数窗口摘要。

## 14 份优先 NPC 原始脚本重新验证

从同一父 RAR 重新提取 14 份唯一 NPC 脚本。每份文件的长度、RAR 头 CRC32、提取后 CRC32、SHA-256 全部逐项核对，并与此前优先 REQUEST/ACCEPT 原始条件收据中的 SHA 一致。原始脚本字节不公开。

覆盖 10 组优先关联、9 个目标索引、20 条 REQUEST/ACCEPT 关联记录及 19 个唯一事件段。完整机器收据包含 14 份文件的逐项值。

## 原生调用链

### REQUEST 风格：`ThanksMsg → NPC_EventAdd`

`NPC_MsgDisp` 中对应的交付路径：

- `0x4aea04` 调用 `_NPC_EventAdd`
- `0x4aea09` 检查返回值
- `0x4aea0b` 在失败时跳离后续旗标处理
- 成功后 `0x4aea26` 调用 `_NPC_NowEventSetFlg`
- 若存在 `EndSetFlg`，`0x4aea62` 对当前 EventNo 调用 `_NPC_NowEventSetFlgCls`，随后 `0x4aea82` 对 EndSetFlg 目标调用 `_NPC_EventSetFlg`
- 若存在 `CleanFlg`，共用清理循环调用 `_NPC_NowEndEventSetFlgCls`

`_NPC_EventAdd` 自身先执行 `_NPC_ItemFullCheck`，并检查 `_NPC_EventAddItem` 返回值。发放失败会让 `_NPC_EventAdd` 返回 0，外层 `ThanksMsg` 分支因此不会写后续 NOWEVENT/ENDEVENT。

但 `_NPC_EventAddItem` 在逐项/逐数量插入时，若前面已成功插入，后续 `_ITEM_makeItemAndRegist` 失败会直接返回 0；插入位置失败的路径会清理当前新建物品后返回 0。该函数窗口中没有对先前成功迭代做回滚的循环。因此“部分物品已入包、任务旗标未推进”是应保留的静态失败风险。

### ACCEPT 风格：`ThanksMsg → NPC_AcceptDel`

`NPC_MsgDisp` 中对应的交付路径：

- `0x4ae4b1` 调用 `_NPC_AcceptDel`
- `0x4ae4b6` 检查 `_NPC_AcceptDel` 的总体返回值
- `0x4ae4b8` 在总体失败时跳离旗标处理
- 成功后若有 `EndSetFlg`，`0x4ae500` 对当前 EventNo 调用 `_NPC_NowEventSetFlgCls`，随后 `0x4ae520` 对 EndSetFlg 目标调用 `_NPC_EventSetFlg`
- `CleanFlg` 通过共用循环调用 `_NPC_NowEndEventSetFlgCls`

`_NPC_AcceptDel` 开头执行 `_NPC_ItemFullCheck` 并检查其结果。但后续：

- `0x4b187a` 调用 `_NPC_EventAddItem`，下一条控制流直接跳往后续处理，没有检查 EAX。
- `0x4b18be` 调用 `_NPC_EventDelItem`，下一条控制流同样直接跳往后续处理，没有检查 EAX。

所以外层检查的是 `_NPC_AcceptDel` 总体结果，而不是每个 GetItem/DelItem helper 的实际结果。不能将“AcceptDel 返回成功”直接解释为每一笔物品增加、删除都成功。若前置检查通过但后续单项操作失败，旗标仍可能继续推进。这是原生控制流层面的风险，不是本轮已经动态复现的玩家损失案例。

### 旗标 helper 的真实语义

通过完整 GMSV 的隔离 Unicorn 2.1.4 执行，对受控角色整数域进行读写 hook，并测试多个旗标位（0、2、13、18、19、31、32、34、63）：

| helper | 实测语义 |
|---|---|
| `_NPC_NowEventSetFlg` | 对 NOWEVENT 做 OR，重复设置幂等 |
| `_NPC_NowEventSetFlgCls` | 对 NOWEVENT 做 XOR，无条件翻转目标位；不是“如果存在才清除” |
| `_NPC_EventSetFlg` | 对 ENDEVENT 做 OR，重复设置幂等；目标位原先不存在时调用 `AddFMAdv` |
| `_NPC_NowEndEventSetFlgCls` | 分别检查 NOWEVENT 与 ENDEVENT，存在时清除指定位；不会翻转不存在的位 |
| `_NPC_NowEventCheckFlg` / `_NPC_EventCheckFlg` | 分别读取 NOWEVENT / ENDEVENT 目标位 |

`-1` 在这些 helper 中作为 no-op 哨兵进行了测试。

另对 `_NPC_RequestMain` 做了隔离执行：读取 EventNo 和 NOWEVENT；NOWEVENT 不存在时向 `_NPC_MsgDisp` 发送模式 5，存在时发送模式 0；没有执行任何旗标写入。它是提示/状态门控，不应被误认为任务完成或旗标写入函数。

## 对复原工作的影响

1. 任务引擎必须分开建模 `NPC_EventAdd` 与 `NPC_AcceptDel`，不能共用一个“原子交付”抽象。
2. 对 REQUEST 风格发放，需保留“helper 失败时阻止旗标推进”以及“多项操作可能部分成功、未见整体回滚”的双重行为。
3. 对 ACCEPT 风格交换，需保留“总体前置检查通过”与“单项物品 helper 返回值被忽略”之间的区别。
4. `EndSetFlg` 不等于单纯设置一个 ENDEVENT 位：在对应路径中，它还可能对当前 NOWEVENT 位执行 XOR 翻转，然后再 OR 设置 EndSetFlg 目标。
5. `CleanFlg` 会清理指定的 NOWEVENT 与 ENDEVENT 位；必须按真实调用顺序建模，不能将其当成装饰性元数据。
6. 以上载体为保存的混合 2.5 社区服务端，不是已认证的大陆官方 1.82 部署。对 1.82 的复原应用前必须做版本差异比对，不能直接将 2.5 的每条行为移植为 1.82 事实。

## 证据边界

本轮已经验证完整父 RAR、完整 GMSV、COFF 符号表、字符串表、14 份 NPC 脚本和若干原生旗标 helper。没有启动完整服务端或原版客户端，没有加载真实玩家存档，没有执行完整 REQUEST/ACCEPT 事件脚本，没有动态触发 GetItem 失败/DelItem 失败，也没有验证持久化或真实任务完成。官方早期部署身份仍未认证。

机器收据：

- `research/recovered/STONEAGE-QUEST-MIXED25-GMSV-STATIC-SEMANTICS-20270102.json`
- `research/recovered/STONEAGE-QUEST-MIXED25-GMSV-FLAG-HELPER-UNICORN-20270102.json`

可复核工具：

- `tools/stoneage_quest_mixed25_gmsv_recheck.py`（需要用户保留的父 RAR、完整 GMSV、7-Zip 与 objdump/pefile）
- `tools/stoneage_quest_mixed25_gmsv_flag_helper_probe.py`（需要完整 GMSV、pefile 与 Unicorn 2.1.4；只执行受控 helper，不启动游戏）

## NEXT

优先在隔离 Unicorn 环境中分别构造 `NPC_EventAddItem` 的后续迭代失败、`NPC_AcceptDel` 中单项 GetItem 失败和 DelItem 失败三种边界，验证上面的静态控制流风险；然后以同样的函数窗口和脚本条件，对 1.82 可取得的同版本 GMSV 做对照。不得把混合 2.5 结论直接写成大陆 1.82 的最终事实。
