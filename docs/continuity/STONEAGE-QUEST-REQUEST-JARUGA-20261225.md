# 任务剧情 · 18、19 号同档交接、往返和复访（2026-12-25）

接续[分段存档](STONEAGE-QUEST-REQUEST-GARUNA-LAB-20261225.md)。[#1357](https://github.com/chinaneedM/stoneage-rebuild/pull/1357) 合入 `171f28446614de34fb17fa3bb44dfbd8d5abb5f5`，树 `baf83cf094ad2a84d1ca92fe12ca00e8ef162d8c`，[主线检查](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/51810565977) 通过。PET、锁和 CURRENT 保持原状。

## 从首站出发再回到首站

已用同版 PC 输入核对[五次交接](../../research/recovered/STONEAGE-QUEST-REQUEST-JARUGA-20261225.json)和[四段静态步行](../../research/recovered/STONEAGE-QUEST-REQUEST-JARUGA-WALK-20261225.json)。第一份档从 3300 (59,75) 朝 2 开始。初始等级 15、余额 99、字段 17 为 20，空包且没有任务标记。另测等级 14、16。下表的站点取参数文件末位，表中的物品按槽位列出。

| 站点与步骤 | 本段步数 | 确认后物品 | 活动标记 | 完成标记 |
| --- | ---: | --- | --- | --- |
| 3 接取 18 | 0 | 2466 | 18 | 无 |
| 1 接取 19 | 2262 | 2466、2463 | 18、19 | 无 |
| 2 中间交接 | 1063 | 2466、2463、2464 | 18、19 | 无 |
| 1 交付 19 | 1063 | 2465 | 18 | 19 |
| 3 交付 18 | 170 | 2465、2467、2484 | 无 | 18、19 |

合计 4558 步，31 次定向传送。仅走正交格的对照为 4876 步。20501 至 20506 的部分出入口分属不同区域，方向不能倒置。首次经过 20507 只走路，在到达 20508 接取后再回到 20507 办理交接。经 20507 的触发格属于同一片 1291 格净空区。核对生成块时，两份证据的边界恰差最后一个换行，分别按各自边界验摘要。

## 发奖失败和背包容量

- 中间段未扣 2463，交付 19 时按槽 7、5、6 清掉三件并把 2465 放入槽 5。交付 18 后仍保留 2465。带显式数量的删除项不能视为已实际扣除。创建或插入出错时，观察到清槽或完成标记可以先于完整发奖。
- 从首站连续携带 0、11、12 个占位物品的三份档均走完。已占 13、14、15 格分别在第三、第二、第一处停止。六份临时档共 33 次成功重开，42 次失败草稿均未保存。另对九个保存点逐一模拟文件替换失败，均能从原档重试。
- 单独固定交付 18 前的背包时，空位为零则不完成。只有一格时，旧回调给出 2467 并写入完成标记，却没有插入 2484。两格时两件均到。临时档比对整个交付结果，仅两件均到时写入。该一格情形来自独立对照，未混入连续往返档。
- 37 个对照覆盖等级、次序、缺件、重入、逐件故障和各窗口容量。所有探针只在隔离条件下观察数字，原生背包、原生标记存储、原生回滚均未签收。

## 同一存档追加一次复访

[复访窗口](../../research/recovered/STONEAGE-QUEST-REQUEST-JARUGA-FOLLOW-20261225.json)另测 10 组共 24 次调用。带着实际终点物品回到站点 1，完成 19 且留有 2465 的提示先命中。只有改变输入的独立试件才进入 2485 分支，未列入正常所得。

从站点 3 经 20301 层普通定向传送抵达站点 5，再沿独立反向记录返回。每向 963 步，四次传送。保留 200 层的占位及两个短中心，未使用其他服务。3000 层采用同载体服务端地图，旧客户端地图的缺口仍保留。

**前三种完成档均可在同一临时档内接续，总计 6484 步、39 次定向传送。** 三种档均另从第一窗口起不中断地保留回调工作状态，复算至第六窗口。起始占 0 或 11 格时收到 2478，2465、2467、2484 均在，余额 99。起始占 12 格时已满，未新增物品。独立重复回调可以只清掉 2478 后再次发放，临时路线没有添加循环。未证明 2468 自然来源或任何收入。

## 复测与续接

```sh
for part in jaruga jaruga_walk jaruga_lab jaruga_follow jaruga_return jaruga_trip
do
    python -m "tools.stoneage_quest_request_$part"
done
for part in jaruga jaruga_walk jaruga_follow jaruga_return jaruga_trip
do
    python -m "tools.stoneage_quest_request_$part" --root "$PRIVATE_ROOT" > "$PRIVATE_TMP/$part.private"
    case "$part" in
        jaruga_return|jaruga_trip)
            python -m "tools.stoneage_quest_request_$part" > "$PRIVATE_TMP/$part.public"
            cmp "$PRIVATE_TMP/$part.public" "$PRIVATE_TMP/$part.private" ;;
        *)
            label=$(printf '%s' "$part" | tr '[:lower:]_' '[:upper:]-')
            cmp "$PRIVATE_TMP/$part.private" "research/recovered/STONEAGE-QUEST-REQUEST-$label-20261225.json" ;;
    esac
done
```

仅原件模式使用本地同版运行载体、配置、物品表、对应 NPC 创建和参数、碰撞表及 200、3000、3300、20301、20501 至 20508 层等地图。未启动游戏，未使用玩家档。继续分开核查 2468 的来源与数量结算条件。不能从受控补给推断自然收入。前两页的守点和服务缺口继续保留。回退到开头基线，恢复共用临时档工具、工作流和入口，无正式存档迁移。
