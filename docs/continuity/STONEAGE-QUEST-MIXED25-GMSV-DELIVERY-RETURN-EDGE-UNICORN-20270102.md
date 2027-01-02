# QUEST_STORY｜完整混合25 GMSV交付返回边界的隔离调用点复验（2027-01-02）

## 本轮目标

在上一阶段已验证完整混合25 GMSV、符号表、NPC原始脚本及旗标 helper 的基础上，继续检查任务交付路径的失败返回传播。不是执行完整服务端或完整任务脚本，而是在 Unicorn x86-32 中执行真实 GMSV 的五段调用者指令窗口，仅将被调用 helper 的返回值受控注入为 EAX=0。

原载体身份固定为父 RAR SHA-256 `d71e2e6766e8eac9f3fd1a8d3ab910b4b903daaf5f26f4077f07660d0102faa5`；GMSV 1,897,867 B，RAR/提取 CRC32 `6e31b63a`，完整 SHA-256 `d5b08dbcbf9e8736ba8598e38e5901f123d2bff544a9cae53a9ff88ce1971e00`。

## 五个受控调用点

| 调用路径 | 注入的返回 | 实际调用者指令到达位置 | 结论 |
|---|---:|---|---|
| ThanksMsg → EventAdd | 0 | `0x4ae701` | TEST/JZ 失败分支阻止后续旗标处理 |
| ThanksMsg → AcceptDel | 0 | `0x4ae701` | TEST/JZ 失败分支阻止后续 EndSetFlg |
| AcceptMsg → EventAdd | 0 | `0x4af0e6` | 返回后没有 EAX 检查，进入未检查的后续路径 |
| AcceptDel → EventAddItem | 0 | `0x4b1132` | 直接跳转继续，不检查 EAX |
| AcceptDel → EventDelItem | 0 | `0x4b0f82` | 直接跳转继续，不检查 EAX |

五组均通过。每段调用者指令窗口固定16字节原机器码、原文件偏移与 SHA-256，机器收据可独立复验。

## 关键解释

1. **不能把所有 EventAdd 路径视为相同。** ThanksMsg 的 REQUEST 风格路径检查 EventAdd 返回；另一个 AcceptMsg 路径在调用后没有检查 EAX，直接继续到后续 NOWEVENT XOR helper。后者即使 EventAdd 返回0，也不会在该调用点因返回值而停止。
2. **AcceptDel 的内部物品 helper 失败不向上传播。** 在两个精确调用点，EventAddItem 与 EventDelItem 返回0后，真实调用者指令均直接跳至后续处理位置，没有测试 EAX。
3. 这与前轮静态控制流结论一致，但本轮新增了原始调用者指令在受控零返回条件下的实际指令级复验。

## 严格限制

本轮没有执行完整 NPC_MsgDisp、NPC_EventAdd、NPC_AcceptDel、NPC_EventAddItem 或 NPC_EventDelItem 函数；没有真实背包或角色数据，没有加载玩家存档，没有启动服务端/客户端，也没有真实触发 GetItem/DelItem 失败。因此本轮证明的是**调用者对零返回值的控制流处理**，不是实际物品损失案例、原子事务结果、持久化或任务完成。

完整混合25社区保存载体也不能直接认证为大陆1.82官方部署。当前 Library 检索尚未找到可认证的大陆1.82同版 GMSV 原件；版本差异仍是下一阶段的首要来源缺口。

机器收据：`research/recovered/STONEAGE-QUEST-MIXED25-GMSV-DELIVERY-RETURN-EDGE-UNICORN-20270102.json`。
复算工具：`tools/stoneage_quest_mixed25_delivery_return_edges.py`。
回归测试：`tests/test_stoneage_quest_mixed25_delivery_return_edges.py`。

## NEXT

优先取得并认证大陆1.82同版服务端 GMSV（或其可验证的原始部署包），对照相同函数的符号、代码窗口、调用点与返回传播；如果无法取得，继续寻找可追溯的版本差异证据，并将混合25结论保持为独立版本事实。随后再构造完整隔离函数级物品失败注入，特别是 EventAddItem 多次发放的中途失败与 AcceptDel 内部 GetItem/DelItem 失败；不把调用点受控返回测试冒充真实库存交易。
