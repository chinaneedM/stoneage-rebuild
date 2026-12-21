# MAP_WORLD：重叠传送对象与费用分支的来源复核（2026-12-21）

## 范围与恢复

主仓基线 `ab9cac06a8218837ce7c75ed6a098cb05fffda0c`，tree `c865d618877668bb97be543a9f29773d6647cebe`。PR #1131 的四项候选检查通过，合并树等于候选树，主线 push run 50713038881 成功。此次续接实际复算上一轮四种 ASCII FREE 值的 SHA256（五个脚本对应四个不同值），均与收据一致。MAP_WORLD 独占；不改任务、NPC、宠物或存档。未取得私人 R3 运行包，本轮仅静态来源交叉核证。

## 同载体 CREATE → template → 传送目标

从既有 [完整 NPC 来源索引](../../research/recovered/STONEAGE-CHARACTER-NPC-MODULE-01-FULL-SOURCE-ROWS-R1.json)（blob a088b61a3212f7049e7793f587123ffb29bebad7，保存版 RAR SHA256 d71e2e6766e8eac9f3fd1a8d3ab910b4b903daaf5f26f4077f07660d0102faa5）读取全部 4985 个 CREATE 块、119 个 template 块；以 floor、borncorner 矩形包含、准确路径与零基序号关联，检查同层 borncenter 候选。不是直接复读原 RAR，也不把块数当 NPC 数量。

| 楼层及格 | 命中的 borncorner CREATE（genout/ 相对路径:零基序号） | template 功能 |
|---|---|---|
| 300 (118,171) | sikkoku.create:85 | WarpMan |
| 300 (182,162) | dungeon01.create:256；warp_g2.create:61 | WarpMan + Warp |
| 300 (247,222) | dungeon01.create:255；warp_g2.create:42 | WarpMan + Warp |
| 31705 (25,3) | dungeon02.create:96 | Warp |
| 31705 (25,8) | ev28.create:28 | WarpMan |
| 117 (6,5) | manmoshall.create:18 | WarpMan |
| 817 (146,19) | 无 | 无静态 CREATE 命中 |

五个条件传送的 template 均唯一同目录绑定 genout/npcgen.template:11（原块 SHA256 914b5c947e95b86ef6303becb8408b6856502792e494cf937f85af528dbe9ef0，npcgen_warpman，WarpMan）；普通传送绑定同文件 :21（fe5806afbbd1b89387c3e8067c3bafc5c7b4dab2533caa793782907450e221be，npcgen_warp，Warp）。五个条件传送的 borncorner 均单格，create_num 均为 1。300 层另有一个 borncenter 块 giiru/event/sink/sink.create:0，记录 (394,340,1,1)，bus；31705、117、817 无 borncenter 块。817 在完整索引中无任何 CREATE 块。此结论不排除其他生成机制。

通过 [全可物化普通传送几何](../../research/recovered/STONEAGE-25-MATERIALIZABLE-WORLD-WARP-GEOMETRY-R1.txt)（blob 41d900714e2b302e4563ed7399fa7b20d7ad9a7b）复核三个普通传送入口及相反方向：300(247,222)↔30301(23,37)，300(182,162)↔30307(10,6)，31705(25,3)↔31706(44,74)，六条均 conditional_time=0。前两个普通传送目标与同格 WarpMan 的条件传送目标相同；这证明重叠来自保存版配置而非本次复原误合并，但不证明运行时哪一个对象先被处理。第三对普通传送仍受已知地图碰撞阻塞，条件传送 31705(25,8)→31706(37,75) 另有脚本目标，不得合并为同一入口。

## 过格与费用证据边界

[既有过格谱系](../../research/recovered/STONEAGE-25-NPC-OVERABILITY-LINEAGE-R1.txt)（blob 2ccd5cd77b3cc94797596d241e26aaca13183ba8）记载三条后期源码谱系 Warp 为 STATIC_OVERABLE，WarpMan 为 INHERITED_DEFAULT_OVERABLE（CHAR_ISOVERED=1 默认链、无直接初始化覆盖）。这是谱系派生的默认过格判断，不是保存版这几格的实测 NPC 占位或事件优先级。稳定世界几何索引仅覆盖 stable 子集，300 和117无该表 NPC 行，不能因此判定无 NPC。31705(25,8) 另由稳定几何 placement 1734、template binding 同号唯一 WarpMan 独立关联；不是新对象或额外地图。

上一轮已定位 gavinlinasd/StoneAge 固定提交 1f90cb6cb57c1df70f39cde77a5a8ccd98b66c56 的 npc_warpman.c 117 特殊收费。此次复查另外两条固定源码：
- [BismarckDD/Stoneage](https://github.com/BismarckDD/Stoneage/blob/2f736808ff4361f5429ee919b718c88fabb60346/server/gmsv/npc/npc_warpman.c#L329-L339)，blob f0e6d737cbc5ec7039e5ca32dd717159dcb93e28；
- [iriselia/StoneAge](https://github.com/iriselia/StoneAge/blob/9e6c8ce2cd8ed532a7157773acd1c61582c178b5/Source/gmsv/npc/npc_warpman.c#L320-L329)，blob 22b97a8804820ead0622499453f4cb2b18506551。

两个均有相同 floor==117 条件：余额≥10 时费用变量乘 0.9，1–9 时全额，0 时至 117(225,13) 后直接返回。三条后期谱系的代码相符，不作为三个独立历史版本计数，不证明原始保存版可执行文件采用同分支，也不把 117 的 MONEY=1 直接当固定收费。既有 money-screen 工具的保存版反汇编 pin 和分支片段可用于后续精确复验，但本轮没有原 EXE，未声称重跑。

## NEXT

- 300：必须以同载体实际对象生成/移动事件分派或原始反汇编证据解决重叠入口顺序及 118,171 占位。继续保留 10 张相关地图待验。
- 31706：分开核普通入口碰撞及条件 WarpMan 的交互链。
- 117：保存版原 EXE 分支数据流、空 FREE 进入哪一支、确认/扣款与零余额返回路径待实证。
- 817：同载体静态 CREATE 缺行，优先核原始地图事件、普通传送表和其他生成机制；未证明同版返回路，保持隔离。

本轮无新可达地图、无新正式边、无运行包更改、无私人素材发布。项目/Library 的定向名称检索只返回相关收据、脚本或其他派生资料，没有取得实际 R3 ZIP；不能宣称运行或原生验收。仅文档候选，独立门禁后合入。
