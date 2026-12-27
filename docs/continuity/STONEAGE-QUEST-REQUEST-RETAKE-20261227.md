# 任务剧情 · 撤销、重接与补发后的同档复验

接续[交付故障去重](STONEAGE-QUEST-REQUEST-FAULT-OVERLAP-20261227.md)。[#1425](https://github.com/chinaneedM/stoneage-rebuild/pull/1425) 合入 `35054459821a8483fa9558f74ad503a4291d9441`，树 `c6135f45db3405c80e7b0bd6134b3e4149c432b9`，[主线检查](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52061292521) 通过。只用库内 PC 数值回执与可销毁的临时档。

## 能重复提交的条件

先前的临时窗口检查能认出某份档属于本路线，却允许把同一路线较早的有效内容换回并重新提交。另一种误判是直接放入一份从未尝试写入的后态。两者在单次会话内都可检测。另有 23、24 号窗口打开后内部站点被换成对侧的情况，现在回调须同时符合窗口、原站点和选中记录。

[单写者校验](../../tools/stoneage_quest_request_checkpoint.py)只保留当前已确认内容。实际开始写入、结果尚未确认时，允许重新读到原内容或本次完整草稿。读回前禁止重试，读回任一合法内容后即排除另一份。无变化的答复不产生新进度。对旧内容、跨步、读回错误、写入后回执丢失和实际未写入分别测试。没有新增存档字段。完全独立的冷启动仍只能识别所给内容，无法判断其是否曾被换回。

## 同一临时档的连续窗口

[窗口回放](../../tools/stoneage_quest_request_handoff_windows.py)在每条记录开头只建一次档。随后的站点从当前内容中查找，逐次接收已有回复，逐页比对角色和磁盘，逐站重新解码。44 份记录含 174 次接触、371 次回复、157 处变化。在 232 窗口有 4 次保留、6 次撤销。234、235 窗口的 154 处普通拒绝另计。这里复用既有观测，未增加任务完成数。

| 来源 | 确认撤销后 | 后续证据 |
| --- | --- | --- |
| [23](../../research/recovered/STONEAGE-QUEST-REQUEST-SEQUENCE-20261225.json) | 第 5 格保留首次取得的 2414，第 6 格保留 1206 | 重接时第 7 格新增 2414 |
| 同表 24 | 只清第 5 格，第 6 格保留 1206 | 第 5 格的 2414 来自第 10 次接触。物品分布虽恢复，字段 17 仍为 19 |
| [10 的两种接取顺序](../../research/recovered/STONEAGE-QUEST-REQUEST-QUARTET-20261226.json) | 只清 10 的进行标志，9、11 仍在。第 5、6 格的 2419、2420 均保留 | 撤销分支到此为止，另两条答复 8 的记录才继续交付 |
| [25、26](../../research/recovered/STONEAGE-QUEST-REQUEST-GARUNA-20261225.json) | 两份独立输入，原两件保留 | 未接到交换路线，也未证明重新接取 |

23、24 的同一份内容对应位置 6、7、8，不能仅凭存档认定看过哪一页。两条都保留已经完成的 7、8。重接前拒绝一次仍在原位置。物品来源步号只供本地试验核对。上述重接不代表完成 23、24。

## 补发与交付的停点

[13 号补发](../../tools/stoneage_quest_request_collection_replacement_lab.py)此前会在首次失败、第二次补回后再给出 232 窗口。回执在这两次开窗只见 231，故成功补回的 2431 保存在第 2 步，后续开窗停止。112 种输入各有创建失败和插入失败两类，再按确认或丢失回执分开，共 448 条。首次就补发成功的 224 条仍有持物复访。满包 14 条未发放。

[13、45 号接取与重接](../../tools/stoneage_quest_request_collection_session.py)有 30 个双空格输入各发两份，30 个单空格输入撤销后留物、再接时已满，另 2 个满包。与[独立材料交付](../../tools/stoneage_quest_request_collection_retry_lab.py)分开。后者 13 号 120 个完整结果，240 个故障草稿未写入。45 号的 315 次传送均无返回，不能写入事后状态。

## 复算与接续

运行 `python -m tools.stoneage_quest_request_handoff_windows` 查连续窗口。再按需运行同目录下的 `collection_session`、`collection_replacement_lab`、`collection_revisit_lab`、`collection_confirmation` 和 `collection_retry_lab`，模块名前缀均为 `tools.stoneage_quest_request_`。相关回归已由任务工作流调用。整包可随本次提交回退，无玩家档迁移。

下一步核对公开回执中其余 232 窗口，按实际格位区分未持有、清除、保留及仅有摘要的记录，避免把独立输入串成重接。新同角色取得与服务返回记录优先。6、21、27、28、31、45 的前置缺口见上篇。未触及玩家存档、私人素材、冻结模块、正式入口或战斗。
