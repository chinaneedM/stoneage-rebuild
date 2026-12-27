# 2026-12-27 当前生效｜任务剧情与完整工作包

QUEST_STORY 唯一活跃，主仓唯一写者；PET、地图、装备、NPC阶段冻结，战斗锁定。按[工作包规范](PROJECT-WORK-PACKAGE-EXECUTION-R1.md)，普通「继续」在 WORK 中持续到验收、合入并自主接续下一阶段，不等重复提示。固定时长及数量配额已取消。仅在真实阻碍、用户决定或叫停、平台边界处留断点。

从[2414格位来源](continuity/STONEAGE-QUEST-REQUEST-SLOT-ORIGINS-20261227.md)续接。178例93返12停1拒72待核。48区间10同输入。117对重访45结束19未齐。6、21、27、31有5个接取段未连通。12个结束段缺连续记录。1349段1344可拆。ticket_groups --gaps 选中2378/2762组（含7零级对照），1309段选中，1263全选。5段异常，81段缺384组（338改选、23遮蔽、8服务停点、15 DR未定）。request_status 查52正编号。1→6 往返16档停发宠。17 缺料停20807门前。四出生126整数读回，缺30不开2号。六件入5–10格，读回59变可少件。临时档1/2交付，3/4完1号停2422柜台或10202，旧99档独立。2422对照单件扣200，次件失败可留首件未扣。10202读回可漏占位，状态变不续。缺图仍返1。46入口31原格、4261偏一格、14野外邻门。1086两端阻步。回程另给事件。A类客户端比NPC多528秒，未证放行。同格按登记先后。快递动作先加钱再删件，单机防重发。二段见原料未证制作。两店无普通报价。4000草稿查4停连接前。3/4仅达32侧。1100独立对照2号用格13。未见另给票。3–5格432次目标回调未读、394次没调到目标。实机未证。服务未返不续。跨 31204 步行分档。DR、异文、姓名及角色存储缺证保留。不猜补原文，选中或提示不算完成。保留 7 无窗置位、47 缺 2759、53 未扣仍完成、2593/2603 开窗扣物、时间交付两件未扣、队伍与姓名停点、29/30/37/54/69 冲突、65 非标准结束、守点和原件缺口。正式入口关闭，战斗锁定。仅PC原版参考，私人素材与存档门禁不变。专项仅日常观察，未证原生行为、全地图及用户实机暂缓至对应验收。精确核对双仓HEAD/tree/适用CI，冻结CURRENT验身份，按需读历史，留回退。

本轮源码分支审计已由 PR #1452 合入 main：提交 bbb033007c82689963ed6a8f0a698def01bcdec0，树 4fd272806e058268ede9759655335d0ed13042d4。四个 opening-only 输入（任务 27、21、10、11）已逐段核对原始 CP950 ACCEPT、完整 EndSetFlg 参数、Charm 指令、NPC 创建记录、ExChangeMan 模板、两套 itemset 行摘要及地图清单；另核出三个替代 ACCEPT 分支。425 个固定回复来源位置仍无四目标的直接输入/接受回复。结构化目录漏掉 Charm 和多值结束标记；1300 DAT 有 CRC 读取异常；2744/2745 仅不在两套已核 itemset 中。社区来源、原生派发、真实会话、服务返回及任务完成仍未认证，战斗和冻结模块不变。详见[四个未连通结束段源码审计](continuity/STONEAGE-QUEST-TERMINAL-SOURCE-BRANCH-AUDIT-20261227.md)。

下一工作包：对 178 项 ACCEPT 开窗中不属于 121 个站点输入的其余 57 个索引（0、1、7–61）做覆盖汇总。复用 opening_outcomes、station_outcomes、reply_gaps 和 reply_sources 的既有回执，先按来源位置去重，明确区分直接见证、仅作对照、开窗未回复及服务停点；不把已有对照重新包装为新证据，也不重复扫描已完成的 121 个站点。

<!-- STONEAGE-WORK-MODE: RESTORATION_ALLOWED -->
# 2026-12-27 当前生效｜任务剧情

QUEST_STORY 为唯一活跃模块和主仓写者；PET、地图、装备、NPC 阶段冻结，战斗锁定。普通「继续」按[完整工作包规范](PROJECT-WORK-PACKAGE-EXECUTION-R1.md)持续推进至验收、合入并接续下一阶段；仅真实阻碍、用户决定或平台边界留断点。

证据基线：178 个 ACCEPT 开窗，93 个返回、12 个服务停点、1 个拒绝、72 个待核；其中 121 个站点输入、57 个非站点输入。2414 格位及来源见[格位来源台账](continuity/STONEAGE-QUEST-REQUEST-SLOT-ORIGINS-20261227.md)，四村任务事务边界见[任务工作包](continuity/STONEAGE-QUEST-COURIER-WORK-PACKAGE-20261225.md)。

已完成：PR #1452 的四个终态原始源码审计，覆盖任务 27、21、10、11；完整操作、替代分支、NPC 创建引用、地图网格和物品表边界见[终态源码审计](continuity/STONEAGE-QUEST-TERMINAL-SOURCE-BRANCH-AUDIT-20261227.md)。

当前工作包：非站点 57 项覆盖已完成。23 项有直接返回见证、7 项服务停点、27 项仍无直接回复；27 项均有对照审查，但对照/预期不是回复。275 次来源引用去重为 252 个位置。逐项记录见[非站点覆盖清点](continuity/STONEAGE-QUEST-NONSTATION-OPENING-COVERAGE-20261227.md)。

下一工作包：核验剩余 23 个非站点 opening-only 输入（索引 7、8、9、10、12、14、15、24、31、36、37、38、39、40、41、47、51、52、55、57、58、59、60），按原脚本、段序、选择组、消息头、字段 30、条件物品、NPC 创建和地图证据分组；先复用既有目录与索引，再按来源需要补做原始分支核验。不重扫已审计四终态或 121 个站点输入。

门禁：仅 PC 原版参考；私人素材与玩家存档保护不变；不把静态条件、相似输入或服务停点当作原生完成。专项仅日常观察，原生行为、全地图及用户实机验收仍暂缓至对应证据齐备。精确核对 HEAD/tree/CI，保留历史事实、未决事项与回退检查点。

<!-- STONEAGE-WORK-MODE: RESTORATION_ALLOWED -->
<!-- STONEAGE-ACTIVE-GOVERNANCE-END -->

> 以下旧阶段入口保留历史事实；模块、写者和本轮执行方式以顶部活动入口、依赖锁解析结果及工作包规范为准，旧 NEXT 和旧暂停状态不自动重新生效。


## 前一NPC阶段冻结入口（历史）

# 2026-12-25 历史入口｜NPC阶段冻结、任务待授权

用户要求后续步骤一起解决，直接到NPC板块冻结。#1316精确候选27/27、Windows真实原资料联合运行及同构建私人安装/代码交付通过，NPC阶段冻结于480c7dca3c55/tree9a4e75189168。默认2017外观、完整2031外观/4318实体、1906交互及原文预览、1313实际功能窗口、312动画帧、四出生及存读档。代码包artifact17834716576；完整回执见[冻结收据](../research/recovered/STONEAGE-CHARACTER-NPC-STAGE-FREEZE-RECEIPT-20261225.json)。PET ccbd19b6、地图 caad1a60（1067资源）、装备 e66dbcac 均保持冻结。仅阶段参考，原生行为、地图147双布局/全路径、跨版及用户本机最终验收暂缓；未证资料见残余台账，不虚构、不重做。NPC锁定，QUEST_STORY锁定，下一模块需明确接续授权，本轮仅治理专项监控；不启动任务或战斗。原版PC、原UI、私人版权/存档门禁不变。精确核对双仓HEAD/tree/CI，冻结CURRENT验身份，保留历史及回退检查点，WORK按R3、CHAT核远端。

<!-- STONEAGE-WORK-MODE: GOVERNANCE_ONLY -->
<!-- STONEAGE-HISTORICAL-GOVERNANCE-END -->

## 前一NPC全量还原活动入口（历史）

# 2026-12-22 历史入口｜NPC全量还原

用户2026-12-21明确：全地图还原→NPC全量还原→任务；NPC验收前QUEST_STORY锁定。地图1067/1067私人联合资源及画面验收通过、#1182八项CI合入，地图阶段冻结caad1a60，PET冻结ccbd19b6，装备商店冻结e66dbcac。用户在明确接续NPC后回复继续，本门禁合入后CHARACTER_NPC唯一活动，主仓唯一写者。历史NPC首版6a7fa87c重启，优先按地图/原服务端NPC位置、模板、图号、方向、原对白及功能批量盘点并接入同一运行栈；先真实可见、可接近、可交谈，后细节。不虚构人物/对白/任务，不启动任务或战斗。原版PC唯一，原UI优先。见[阶段切换](continuity/STONEAGE-CHARACTER-NPC-FULL-REACTIVATION-20261222.md)。

地图147双布局、未证入口/通行、跨版本及原生行为、用户本机与冻结Windows完整私人联合验收留待最终整体验收；不宣称地图或游戏最终完成，不重复已验资源。PET及装备冻结，任务保持锁定。专项暂缓已解除，A/B日常观察；精确核对双仓HEAD/tree/CI，冻结CURRENT验身份，WORK按R3，CHAT核远端；版权及存档门禁不变。保留历史与回退检查点。

<!-- STONEAGE-HISTORICAL-WORK-MODE: RESTORATION_ALLOWED -->


## 前一地图全量扩展活动入口（历史）

# 2026-12-17 历史入口｜全地图扩展

用户2026-12-21明确纠正：全地图还原→NPC全量还原→任务；NPC是任务领取、提交的前置门禁。MAP_WORLD唯一活动，主仓唯一写者；PET冻结ccbd19b6，NPC冻结6a7fa87c，装备商店首版冻结e66dbcac；四村历史检查点15cd0d70保留。当前不切换模块；地图验收后仅可激活CHARACTER_NPC，NPC验收前QUEST_STORY锁定。装备商店既有首版冻结不变。见[阶段切换](continuity/STONEAGE-MAP-WORLD-EXPANSION-REACTIVATION-20261217.md)。

同一游戏入口/R2存档，盘点实际拓扑，批量接入全部有据地图及传送，补缺图、碰撞及通行；观察资料不等于可运行。原版PC唯一、原UI优先、版权及版本门禁不变；不造地图连线，旧R1只读。专项暂缓已解除，A/B日常观察；精确核对双仓HEAD/tree/CI，冻结CURRENT验身份，WORK按R3，CHAT核远端；保留历史及回退，不宣称完整或实机验收。

<!-- HISTORICAL-WORK-MODE: RESTORATION_ALLOWED -->
<!-- HISTORICAL-ENTRY-END -->

## 前一装备商店活动入口（历史）

# 2026-12-15 历史入口｜装备、道具及商店首版

依据用户既有弹性推进授权及上轮明确下一阶段后的“继续”，本治理候选通过并合入后激活 ITEM_EQUIPMENT_SHOP。主仓唯一活动写者；PET冻结 ccbd19b6，地图冻结 15cd0d70，NPC首版冻结 6a7fa87c（两NPC真实Linux Tk点击/对白传递、四村路线、20视口已验；非全量或Windows最终验收）。保留原始材料、历史差异、缺口与回退；任务、玩法及最终整体验收仍锁定。见[阶段切换](continuity/STONEAGE-ITEM-EQUIPMENT-SHOP-STAGE-TRANSITION-20261215.md).

优先同一游戏内从1000真实逐格往返1001，接近(17,13)武器店，复用已核17项原库存、原图与原文本的来源限定材料；只读库存/物品栏先行，购买复用RULES01正常单件模型，资金和可用格数必须有据，不虚发初始石币。不得将后期保存档称初代官服；不另建游戏或交易引擎，旧档只读/R2另存，原版UI优先。原版PC唯一，手游与未证平台不得入库展示，版权边界不变。

专项暂缓已解除，A/B日常观察；精确核对双仓HEAD/tree/适用CI，冻结CURRENT仅验身份，WORK按R3启动，CHAT核远端。区分私人真实素材、源码、Windows冻结、用户实机和原生历史证明；收据不代替验收。全世界地图与传送批量扩展仍为必做目标，四村仅验证起点；先基础模块互通，再补全内容。阶段冻结不宣称模块完成。

<!-- HISTORICAL-WORK-MODE: RESTORATION_ALLOWED -->
<!-- HISTORICAL-ENTRY-END -->

## 前一NPC活动入口（历史，已被上文取代）

# 2026-12-15 历史入口｜人物/NPC 可运行首版

依据用户先整体运行、后细节及阶段冻结提议后的两次“继续”，激活 CHARACTER_NPC（仅本治理候选通过并合入后）。主仓唯一活动写者。PET冻结 ccbd19b6；地图阶段冻结 15cd0d70/tree 7550e1ed，仍供同一游戏运行。原始资料、后续整体联测缺口和回退路径保留；不宣称PET/地图完整。装备、任务、玩法等锁定。详见 [阶段切换](continuity/STONEAGE-CHARACTER-NPC-STAGE-TRANSITION-20261215.md)。

优先在四个可达村庄之一，以来源合格的PC原配置、位置、原文本及图像，接入可见、可接近、可只读交谈的NPC；不造人物或对白，不启用任务奖励/交易。后期社区载体不得冒称早期官方同服。共享世界与存档不另建，旧地图R1只读/R2另存，PET试养档不导入。原版UI优先，未来新作分离。历史各版本由最早年份重新索引，优先复用已有原证据。PC唯一，手游和未证平台不入库、不展示；版权、版本、存档门禁不变。

专项暂缓已解除，A/B日常观察；精确核对双仓HEAD/tree/适用CI，冻结CURRENT仅验身份；WORK按R3启动，CHAT核远端。区分真实素材、源码、Windows冻结与用户实机验收；回执不代替业务验收。统一入口方向见[整合记录](continuity/STONEAGE-UNIFIED-GAME-INTEGRATION-DIRECTION-R1.md)。

用户确认四村仅为功能验证起点，授权弹性调整：基础模块互通后优先批量扩展全部有据地图与传送，再批量填充NPC、宠物、商店、任务；全世界地图复原不可省略，细节后补。

首批NPC已通过真实数据及私人素材Linux Tk联合回放（2/2点击与原对白传递、20视口、四村路线）。参见[验收与装备商店接续准备](continuity/STONEAGE-CHARACTER-NPC-STAGE-REVIEW-ITEM-ENTRY-20261215.md)。建议有界冻结并接续ITEM_EQUIPMENT_SHOP；当前仍CHARACTER_NPC唯一活跃，正式切换需独立门禁。最终全量/Windows/原生行为缺口保留。

<!-- HISTORICAL-WORK-MODE: RESTORATION_ALLOWED -->
<!-- HISTORICAL-ENTRY-END -->

## 2026-12-15 前一地图活动入口（历史，已被上文取代）

# 2026-12-15 历史入口｜地图可运行首版

用户授权按最优思路推进；明确采用阶段验收与最终整体验收分离。MAP_WORLD唯一活跃，stoneage-rebuild唯一地图写者；PET冻结在ccbd19b6，stoneage-pet保留历史所有权而非活跃写者；NPC及其余锁定。PET已通过公开冻结程序及试养等检查，私人原图联合验收未通过实测，登记至整体验收，不阻塞地图。不得宣称PET完整恢复。详见docs/continuity/STONEAGE-MAP-WORLD-STAGE-TRANSITION-20261215.md。

先复用现有本地运行栈、地图图层/碰撞/传送证据，做可进入、可行走、可传送、可存读档的PC原版参考世界；NPC等后续逐模块切换。原版参考与未来新作分离。PC唯一，手游和未证平台不入库、不展示；版权、版本、证据、存档门禁不变。A/B治理日常观察，专项暂缓已解除；精确核对双仓HEAD/tree/适用CI，历史pin非游标，冻结CURRENT仅验身份，保留历史及回退路径。WORK按R3启动，CHAT核远端；回执不代替业务验收。

统一入口按[一体化方向与最新实测](continuity/STONEAGE-UNIFIED-GAME-INTEGRATION-DIRECTION-R1.md)续接。MAP_WORLD 共用一个会话和现有存档格式，旧地图 R1 只读，R2 另存。独立 PET 试养档不导入。区分源码、Windows 打包和用户电脑实测。后续可见功能在同一入口追加，沿用阶段切换门禁。

原版端游可见界面与操作优先还原，现代美术/UI/玩法改造留待新作设计；单机启动及存档仅必要适配。按统一入口方向记录中的 2026-12-15 用户补充执行，保留版本归属和原生像素/行为未证边界。


地图阶段审查已准备 NPC 接续，详见 [阶段验收与接入准备](continuity/STONEAGE-MAP-WORLD-STAGE-REVIEW-NPC-ENTRY-20261215.md)。现有真实场景首版通过，最新整包/原版完全复原仍未认证；在明确阶段切换获准且独立治理变更验收之前 MAP_WORLD 保持唯一活跃，NPC 未解锁。优先统一入口 NPC 真实可见与只读对白，不再扩张临时 UI；未启动其他模块。

<!-- STONEAGE-WORK-MODE: RESTORATION_ALLOWED -->
<!-- HISTORICAL-ENTRY-END -->


## 2026-12-15 前一活动入口（历史，已由上文取代）

# 2026-12-15 历史入口｜先跑通原版参考，再逐步精修

用户已解除专项暂缓。PET仍唯一活跃，stoneage-pet唯一写者，地图、NPC等未解锁。A/B治理日常观察，三次可比样本未验收。精确核对双仓HEAD/tree/适用CI；冻结CURRENT仅验身份。历史pin、旧NEXT不是现行游标；保留历史及回退路径。

先实现PET桌面可运行首版（图鉴、合格PC模型/动作、持有栏、存读档、基础逻辑），真实展示验收后登记缺口并明确切换地图；地图接入人物/宠物、移动、碰撞、传送，随后NPC、装备道具、任务、玩法。阶段验收不等历史全覆盖。原版参考与未来新作分离，后者可优化或重建。细节后补，运行阻塞及平台准入优先。详见紧接本入口的2026-12-15完整指令，优先于旧顺序。

PC唯一：手游、移动改编、衍生资料全部排除并删除实质内容，不留对照、不回填、不配图；平台未证不入库或展示；网页移动镜像按正文判定，PC同名不得误删。历史混合记录剔除非PC并复查引用、测试、统计；不宣称未经核验的Git历史清除。版权、证据、版本、存档门禁不变。

WORK按原R3 --startup --work-scope restoration 双仓精确身份恢复；CHAT核远端。回执不代替业务验收。暂停须明确更新模式，缺失、重复、未知拒绝。

<!-- STONEAGE-WORK-MODE: RESTORATION_ALLOWED -->
<!-- HISTORICAL-ENTRY-END -->

## 2026-12-15｜完整现行指令与前一活动入口（上述简明入口优先）

# 2026-12-14 历史入口｜用户明确恢复宠物模块正常工作

用户明确指令：“恢复正常工作研究 推进宠物模块还原”。原两项专项暂缓实质复原的指令已解除；PET仍为唯一活跃复原模块，stoneage-pet为唯一PET写者，NPC及后续模块锁定。A上下文治理与B长期持续优化转为日常质量管理及真实使用观察，不再阻塞实质复原；三次可比新对话样本尚未验收，不宣称平台容量修复。历史、版权、版本、证据和发布门禁不变。

精确解析主仓与活跃PET仓HEAD/tree/适用CI；历史pin不是活跃游标。冻结CURRENT仅验身份，按需读取原档。保留回退路径和旧专项记录（暂停入口原文见主仓 9af207a383c46306bda926e4c02fa24b526f68bf）。PET从#850之后真实断点推进：原动作语义/计时、完整私有应用启动等未决项；旧README #815游标不得覆盖最新证据，先核后续实质提交。只做原版还原及可运行参考，不提前新作设计。

WORK用 `python3 tools/stoneage_context_recovery_r3.py --head <主仓SHA> --pet-root <模块仓> --pet-head <模块SHA> --startup --work-scope restoration`；CHAT按精确远端身份核验本段与适用CI。回执只验证工作模式和已声明绑定，不代替远端/业务验收。治理工作仍允许；再次暂停须明确更新模式，缺失、重复或未知模式拒绝。

**2026-12-15 PC唯一资料门禁（用户明确指令）：** 只收录有来源限定的官方PC端游。手游、移动端改编、衍生产品的名称、图鉴、属性、技能、获取方式、新闻、发行与版本资料全部排除并删除已保存的实质内容；不得作为对照资料单独保留，不得用于报告配图或回填PC。网页移动版镜像不等于手游，须核其正文产品；平台未证资料不得入库或展示。端游原名不得仅因同名手游而误删。历史混合文件按记录剔除非PC资料，保留PC原证据并复查引用、测试与统计；历史Git对象不等于当前有效资料，未经专项核验不得宣称全部清除。后续恢复工作优先完成全库清理与平台来源门禁，仍仅PET活动。

**2026-12-15 用户调整整体开发顺序（当前优先）：** 原版参考底层先跑通，不等单模块历史细节穷尽。先完成PET真实桌面运行首版（目录、来源合格的模型/动作、持有栏、存读档及可用基础逻辑），实际展示并验收后记录缺口、明确切换地图模块；地图接入人物/宠物呈现、移动、碰撞、传送，形成可进入的游戏世界。随后NPC、装备道具、任务、玩法，整合运行中逐步补全各模块。装备道具先于任务为实施建议。PET仍唯一活跃且单写者；地图/NPC等尚未切换，不并行解锁。此前“模块完成”在阶段切换处指可运行里程碑而非历史全覆盖；切换时须明确验收、保存缺口及更新写者门禁。原版参考和未来新作设计分离，后者可优化或重建底层。先解决阻塞运行的缺陷及PC准入问题，非阻塞的考据、计时、缺图等登记后补；严守PC唯一、版权、证据、存档边界，未证资源不入展示。此条优先于旧顺序及深度考据排期，不宣布任何模块已完成。


# StoneAge compact project continuation R2

## Compact continuation entry (2026-12-01)

1. Resolve fresh HEAD/tree, recent commits, relevant open PRs and exact-HEAD Actions for `stoneage-rebuild` and the active `stoneage-pet` repository. Read and validate the main governance [dependency lock](../research/recovered/STONEAGE-REPOSITORY-DEPENDENCY-LOCK-R1.json). The historical PET pin there records activation and dependency provenance. Active PET work follows the live module branch and its latest substantive receipt. Resolve `stoneage-assets` only when the task depends on a specific index object or custody receipt.
2. Read this entry first, then the applicable governing sections, especially §§26–29 and 40–47. Confirm the Git blob of the preserved [CURRENT archive](CURRENT-STATE.md) against the lock. Read archive sections only when particular evidence is needed. A latest active PET receipt is selected from recent module commits and changed evidence paths, with README pointers, its scope, unresolved fields and NEXT cross-checked. Record repo and commit for each result. Inspect later substantive changes before accepting a pointer.
3. Keep tool-layer outputs to current source, version/scope, unresolved blockers, next task and evidence pointers. Reuse earlier text only if the needed content is still present and the exact Git blob matches. On a missing object, truncated/empty response or uncertain cursor, retrieve the exact blob or reopen the pinned checkout. Distinguish a proposal, verified receipt, merged result and a run on another commit. Original PC evidence, PET closure gates and the one-writer lock remain the governing requirements.
4. At the next material boundary, record actual evidence and NEXT at its authoritative location. PET owns new PET evidence and code under the lock. The main repository owns governance and shared tools. Retain the acquisition and original-runtime gaps. Private or restricted assets stay in authorized custody. When the task imports or produces assets, follow the [shared asset storage policy](STONEAGE-STORAGE-ARCHITECTURE-R1.md#10-shared-asset-storage-for-subsequent-modules--2026-12-02).

5. **R2.2 bounded retrieval and receipt reuse (2026-12-06).** Keep a compact per-repository recovery record in the tool layer only: repository, exact HEAD/tree, policy/dependency lock/archive blob identities, active module and writer, substantive receipt path/blob, current source scope, unresolved blockers, NEXT, and applicable exact-head CI/PR receipts. When a branch changes, compare paths/blob identities and reopen changed evidence or dependencies; when it does not, reuse only still-available verified content. Resolve current evidence against the active PET tree, not its historical activation pin. Never treat a missing main-merge workflow run as a pass: where applicable, separately verify the accepted PR head's actual checks, merge commit/parents and content identity; report exact-main CI as unavailable if absent. Do not infer main acceptance from branch-only runs.
6. **Bound outputs before returning them.** Filter large tool responses inside the tool layer before returning; default per-call target 3000 characters, including bounded tree/path/commit lists rather than full diffs, directory listings or historical archives. Full actual evidence and mandatory validation remain available on demand. For a long NEXT (over 800 Unicode codepoints), a display-only preview may show first 320 and last 480 codepoints, explicit PREVIEW ONLY, original repository/commit/path/field, full codepoint/UTF-8 byte count and SHA-256. Before deciding the next task, reread and verify the original complete text. Never use preview text as an authoritative task or drop unresolved items. If the connector cannot return the complete object, use bounded exact-blob reads or existing validated checkout/CI receipts; otherwise mark the affected scope blocked. Do not create a competing state file or copy large proprietary assets into public Git to solve context pressure.
7. **Preserve the operational boundary.** For accepted historical archives use the already verified immutable blob identity under R1 §28; do not reread the entire archive unless an affected historical dependency requires it. Validate unchanged historical pins without duplicating module evidence. Governance updates follow the existing candidate PR and integration checks. Resolve the current active module, frozen checkpoints and writer from the marked entry and dependency lock; old PET-only clauses are historical phase descriptions. New restoration evidence, completeness, official species counts, Windows acceptance and custody status are unaffected by this protocol-only update. Resume from the latest substantive checkpoint of the currently active module, not this document edit. Reuse the existing source/evidence inventories and test gates; only introduce additional recovery tooling or lossless sharding if measured need warrants it. No change to the original restart wording.

8. **Owner directive: mechanism-first restoration and playable original baseline (2026-12-06).** This is a project-wide work-priority clarification, including the active PET module and every later content module.
   - Recover shared engine rules once per materially distinct version or rule family, extract source-backed configuration in batches, and test representative cases plus genuine exceptions. Do not reverse-engineer each entity independently when it is generated by a common mechanism. Distinguish a shared algorithm from per-template, per-map, per-group and per-instance parameters; do not assume equal values across entities or versions.
   - PET growth: prioritize original initialization, species parameters, persistent individual variation, level-up and exceptional transformation rules. Use dated player observations only to discriminate mechanisms, resolve a material conflict or validate a representative case. Stop repetitive individual growth searches once they add no rule-level evidence. PET encounters: prioritize common trigger, region/priority, group/weight, level selection and capture rules; bulk extract actual configured rectangles, level ranges and gates. Do not repeat individual geometry or route checks already covered by a validated batch unless a new source, defect or material exception changes playable behavior.
   - Before each unit ask whether its output supplies a missing original rule, source-backed configuration, resource dependency, material defect correction or runnable integration/acceptance. If not, stop or defer it. Reuse completed evidence and tests. Do not pad work with redundant per-entity receipts, repeated bounded searches or theoretical refinements that do not change restoration or runtime. Unknowns and version conflicts remain explicitly recorded; do not invent historical data to meet a deadline.
   - The original-restoration objective is a faithful, actually runnable and playable offline reference of original StoneAge, not an indefinitely expanding catalogue or a research-only report. Use authenticated original PC evidence, preserve historical version boundaries, and progressively integrate recovered mechanisms, data and resources into the reference; demonstrate real play loops and state transitions, not only static viewers or synthetic unit tests. Distinguish a reconstructed offline reference from execution of an original historical binary or official server. No claim of either until demonstrated. The current module order and authority, rights/custody boundaries, and acceptance gates remain; implementation needed for faithful restoration is not modernization.
   - Only after original-reference acceptance and an explicit owner transition may the separate New StoneAge design phase choose which mechanisms to retain, improve, replace or remove. Discuss those design decisions jointly with the owner before adopting them; historical rules are reference material, not mandatory future design constraints. Keep original evidence and reference behavior independently reproducible; do not silently overwrite original rules with new design choices.

9. **Owner directive: integrated module results and delegated technical execution (2026-12-08).** The owner clarified that pet data and underlying mechanisms must validate each other and constitute one runnable module, and delegated ordinary technical decisions, investigative methods, corrections and improvements to the assistant. Apply this principle to later modules as well.
   - Treat source-backed catalogue/configuration, shared mechanisms, resource bindings and actual game behavior as one deliverable, not independently completed workstreams. Separate extracted configuration, calculated values and observed individual outcomes. Use source-qualified data to test mechanisms; use verified mechanisms to derive explicitly labeled theoretical values and identify data conflicts. Never relabel derived values as original extracted facts or assume equal per-entity parameters.
   - Reuse batch extraction and shared rule tests, then demonstrate representative end-to-end flows and genuine exceptions; verify all admitted data/resource bindings by batch where feasible. For PET, integrate starter grant, encounter, acquisition, roster, battle/skill use, growth, loyalty, transformation and persistence as applicable to the source version. Record exact missing dependencies rather than fabricate them. A static catalogue, isolated code replay or passing unit tests alone cannot establish module acceptance.
   - Autonomously investigate material gaps, correct defects and choose simpler reliable approaches within the established restoration scope and existing publication authorization. Escalate changes to overall project direction, major future gameplay decisions, payments or irreversible operations. Do not require routine technical approval; keep historical restoration and future redesign separate.
   - Report results primarily as recovered content, demonstrated runnable behavior, remaining material blockers and actual acceptance status. Do not invent overall percentages or use commit/test counts as completion. Preserve the current active writer, frozen module checkpoints, rights/custody boundaries, version provenance and existing acceptance gates. This is a governance clarification, not evidence of a new completed historical feature.

10. **完整工作包是默认执行单位（2026-12-25，替换旧 R2.3 数量规则）。** 用户授权将石器时代持续工作方式推广至四个长期项目。读取 [完整工作包执行规范](PROJECT-WORK-PACKAGE-EXECUTION-R1.md)：普通「继续」自动续接既有目标，先明确交付物、验收、依赖和真实停止条件，再同轮完成研究、实现、验证、修复、保存及获准集成。一个小项、报告、提交、CI 或 PR 完成不构成提前终点。当前包内仍有必要且可执行的工作就继续。

11. **检查点服务于成果。** 旧 15 / 20–25 / 5–10 单元目标和固定最低分钟数退役。约 15 分钟可以提示检查进展与保存，不能触发自动收尾，也不要求凑满时间。必要验证充分后停止可选检查；以成果质量、实际返工和恢复完整性观察效果，不设跨项目统一数量、强制多节点计时或先凑样本才能工作的新门槛。

12. **实际阻碍与自主纠正。** 优先修复有证据的缺陷、重复读取、遗漏依赖和无效等待。独立工作可并行，依赖和发布顺序保持；外部检查期间推进包内独立必要工作，遇暂时故障先诊断。非阻塞缺口记录后继续。只有工作包验收完成、用户改变指令、关键外部条件确实缺失或真实执行限制才结束或暂停；保存准确断点和恢复条件，不要求用户逐小项补发继续。

13. **质量与权限保持。** 来源资格、版本差异、代表性及真实边界/负例验证、原生执行与现代参考的区别、私人素材和存档边界、单写者及阶段冻结、精确候选与集成验收继续执行。不以时长或数量推断质量，不以政策改动计作历史复原进展。新规范在各仓库独立接入，本仓仍按当前活动入口和依赖锁确定模块权限；不将旧 PET-only 描述当作今天的活动游标。

<!-- STONEAGE-RESUME-ENTRY-END -->

14. **Owner-approved ongoing retrospective review and iteration R1 (持续复审与迭代, 2026-12-09).** Applies at the next accepted batch boundary, using the common four-project principle independently in StoneAge.
   - Screen for new evidence, known defects or material changes in available model/tool/method capabilities at restart. Perform scoped reviews at meaningful module, integration and release milestones; periodically select prior high-risk, disputed, limited or repeatedly reworked results during ordinary quality audits. A model upgrade is a reason to consider review, not evidence that a new interpretation is correct; no promise of automatic upgrade detection or out-of-chat execution. Prioritize actual material improvement; avoid blanket rework, repeated low-value review and disruption of the active module.
   - Review original-source provenance, data/mechanism consistency, algorithms, implementation, playable behavior, text/visual design, UI and process. Record previous version/evidence, trigger, actual reviewed scope, material differences, counterevidence and validation, and separate retained, corrected, supplemented, candidate/blocked and unchanged results. Reuse existing receipts/issues, preserve original data/assets, history and failed checks, and verify affected dependencies with representative and exceptional cases and existing acceptance gates. No silent replacement, no claim of progress from aesthetic changes alone, no competing authority or inflated unit count.
   - The assistant leads coherent visual/UI/documentation design and reproducible graphics when needed, with clear labels and source/rights/accuracy checks; retain source assets separately from redraws, and keep native historical presentation distinct from reconstructed or future redesign. Academic manuscript/paper rules are not adopted for this game project. Restore a playable original reference first; future design choices remain subject to the existing owner transition and discussion. Preserve the currently authorized module and writer, frozen modules, original evidence/custody, governance PR gates, module acceptance, dependency pins, frozen archive and current substantive NEXT. This is policy only, not PET progress or a change of scope.


## 2026-12-11｜长轮次实验的历史观察及现行处理

历史观察保留：用户观察《大六壬》上一轮超过30分钟；远端相邻提交066dab3→8d0c615间隔39分25秒，后段工具墙钟记录847139ms（14分07秒）。前段未完整采时；提交间隔和用户观察不能证明纯思考时长、平台预算或唯一原因。

2026-12-25 已由工作包规范替换该实验的执行要求：删除强制 t0/恢复/检查点/封存/读回全套计时、至少三个样本后才扩量及等待下一批次才采用的门槛。可靠耗时和样本比较仅在实际诊断需要时使用；未知不补数。继续保留依赖规划、独立并行、阶段保存、复用证据和限幅输出；不保证每轮达到30分钟，不承诺离线后台工作。历史全文保存在修订前提交，无需复制另一份执行账本。

## 2026-12-12｜日常推进和深度复审的配合

[本次复审、验收实例与两种工作方式](https://github.com/chinaneedM/stoneage-pet/blob/main/docs/continuity/STONEAGE-PET-INTEGRATION-REVIEW-20261212.md)。日常继续时按当前活动模块最新已验收的实质收据和工作包断点推进；该 PET 复审实例仅作历史方法参考。用户提出复审时，优先检查跨步骤状态丢失、反例、来源误归、实际可操作范围与重复开销。先复现，再按影响修复并对照原结果。复审文本供参考，不另建进度账本。模型由用户选择，沿用同一套证据和验收要求。当前活动模块的最新实质收据、现有授权与模块顺序保持优先。

## 2026-12-13｜用户启动语模式标记及宠物身份统计口径

保留原启动语不变。用户在启动语末尾附加「高模型」时，进入本项目深度复审工作模式：以现有真实成果为对象，检查架构、证据、跨步骤漏洞、实际运行验收和可简化方法；按既有授权修正有实质影响的问题，重大方向或新作设计另与用户讨论。无该标记的启动语默认正常复原；同一对话中的「继续」延续当前工作模式，直至用户明确切换。此标记只表达工作意图，不检测或切换实际模型，也不降低日常质量门禁。

宠物统一身份库以可核验外观资源为主要去重线索，同时核对名称、源内编号、版本继承与同模型异身份；不同配色、共享图形的独立宠物、换图或改名保留待判定关系，不以 SPR 组数、图号数或版本记录数直接作为官方种类总数。跨版本同一身份尽量复用资源与共同机制，保留版本属性、成长、AI、技能和获取原始证据；未来新石器每一身份的统一设定须待原版验收及用户明确转段后共同确定。本次不合并具体身份、不改历史属性、不增加官方种类或复原完成数。现有 PET sole writer、NPC 锁、最新实质 NEXT 和验收边界不变。

## R3 多仓恢复第一阶段（2026-12-14）

`python3 tools/stoneage_context_recovery_r3.py --head <完整SHA>` 从精确 Git 对象生成≤4096字节的治理主仓回执，检查CURRENT原档blob及大小、锁与协议绑定、PET单写者及NPC锁、历史PET/ASSETS pin格式。可选 `--pet-root <本地仓> --pet-head <完整SHA>` 检查明确本地PET提交、origin、历史pin及祖先关系，不获取远端或证明当前ref/CI。真实CHAT必须另外现场解析活跃PET HEAD/tree、近期提交、开放PR及适用CI；无精确提交回执不得借用源提交CI。该回执不替代权威业务收据、版权/私有托管验证、历史证据或正式模块验收。新增独立CI及合成正反例，旧门禁不变；本阶段尚无真实CHAT稳定证明及完整多仓验收。

### 2026-12-14　启动和复审的实测决定

既有主仓 7fa0226d4bb07a9558cf4e5ac892fcaaf3b699c0 的 6 项推送检查通过，包括 49257252078、49257252080。此前失败 49254562332 的 3 个变化文件按 #841 保留前后关系，复核 54 个来源和 8 段历史前缀。只说明治理身份。主仓 R1 的旧前缀受保护，不能按其他项目方式整体替换。治理原档仍是 2709173 字节，常规启动不展开。

同一树旧回执只有 R2 的 blob，另读整份 R2 要取 30850 字节。A/B 对照使用同一 PET 本地提交 5a7d3f3de09b36f36d65800223d6cafa73a652b3，历史锁为其祖先。试验回执 2716 字节（含换行），原核验对象逐字段相同，另含当时全部 1289 字节活动段。采纳独立边界和嵌套原回执，拒绝截取固定行数。新指引已插入边界内，后续以实际重测为准。受益是显式返回量，不能推算平台剩余容量。

主仓与 PET 必须分别核分支、提交、树和适用检查。该次 PET 合并树与 #847 源树一致，源 PR 49252646172 成功，合并 SHA 无对应 push 回执，仍未证实。不得替代或转移单写者。反例覆盖错仓、标记缺失或重复、过长、错误编码、未提交的工作区变化。缺少模块提交或来源证明时维持未验收。回退可停用 --startup，复用原回执和逐段核验，旧协议、历史锁和实质 NEXT 保留。

复审沿本仓已有记录进行。发现异常、新能力或跨仓方法，先以同一主仓和依赖提交复现，核对历史与当前身份、漏项和返工，再比较负载。记录证据、反例、采纳或拒绝或待证、复验触发和前向回退。模型变化只触发复审。上述新对话采样是历史实验方法；现在只在实际诊断需要时区分仓库、任务与模式，记录有证据的完整性、超限、保存及返工，未知不补数。不要求每次新对话采样，也不以三个样本作为继续、扩展工作包或验收成果的门槛；长期稳定性仍按实际观察审慎评价。仅共享限幅和对照方法，不向术数项目移植 PET 锁。无新事实无需重复立项。


### 2026-12-14｜专项优先级漏检与显式工作模式门禁

实际反例：本对话按旧PET游标继续时，先前已生效的专项暂缓入口未被及时读取；#848—#850合并记录保留，不追认其执行时点符合专项优先级。当前主仓220caab72ceaab496eccd56c4554b101e356f442，PET主线8accc389751f931fe5e55769d4b6a0c73d8b814f/tree 41d1f14e8076c854199034860c7321d43b69fa8b，#850源头3f1ab0609ab6de420dfd56dc529287b699a9a6b4同树，49270389940成功；无该合并SHA push回执。实质NEXT仍为原动作语义/计时、完整私有应用启动等未决项，专项结束前不推进。旧入口1530字节量级、旧回执仅检查关键词而无明确工作许可；最小改进为独立模式标记、启动回执显式许可及工作域拒绝，旧证据/历史锁不改。错/缺/重复模式标记及恢复域拒绝由新增控制测试验证。此门禁为本地脚本与CHAT工作契约，不能强制拦截所有外部工具或并发对话；不以CI成功代替真实CHAT稳定观察。本轮属于既有长对话纠错，不充作三次新对话样本。跨项目只复用“优先级先验、显式工作域、缺失拒绝”的原则，不复制多仓结构。复验触发：用户明确恢复或模式变更；通过独立治理提交更新标记与门禁，保留旧记录。前向回退仅撤销新增工具行为，仍按原专项入口暂停，绝不自动恢复。候选未通过前旧主线有效。


## 2026-12-14｜CHAT启动观察与R3门禁实际使用（单次观察，稳定性未验收）

本次新对话于北京时间约19:13由项目启动语进入。按R2治理模式执行，只做专项A/B，不恢复实质复原。

- **精确身份**：主仓 `main=537aa5c10f691e6f371569b1a8188d568a83cce1`，tree `bfc4cbb62c6fe349b4e4411ba63e39bae6639571`；R2依赖锁blob `501f5abe2a7a4ac38989fa5e19c78f085e9cd942`；冻结CURRENT仍为2709173字节、blob `c89e0e33537990aa2132b47c40fef49a985a935c`，与锁一致，只作历史档案身份核验。R1/R2和当前工作模式均从远端读取。
- **PET实时身份**：`stoneage-pet/main=8accc389751f931fe5e55769d4b6a0c73d8b814f`，tree `41d1f14e8076c854199034860c7321d43b69fa8b`，无开放PR。#850源提交 `3f1ab0609ab6de420dfd56dc529287b699a9a6b4` 与合并提交树相同；源PR精确检查49270389940成功（18项应用/GUI回归）。合并SHA没有对应push workflow run，combined status为空，故不宣称PET合并提交有独立精确HEAD CI。历史锁中的PET提交 `121f5cfa...` 是历史激活pin，不是当前HEAD。
- **游标冲突保留**：PET README仍指向 `evidence/asset-comparison/atlas-cross-carrier-candidates-r1-acceptance.json`（blob `de343a4275fac15f1c8d00d44cc5defc81de425d`，记录日期2026-12-13，NEXT仍写#815）。但本协议本节之前的2026-12-14专项记录已说明#848—#850之后的真实未决方向为原动作语义/计时及完整私有应用启动。旧README/收据NEXT不得覆盖较新的治理记录；PET单写者与暂停规则未解除，本轮不改PET仓文件。
- **门禁实际验证**：主仓R3精确HEAD push run `49271706816` completed/success；synthetic positive/negative controls、exact-head receipt、governance startup receipt及restoration拒绝步骤全部成功。脚本对缺失/重复/改写/冲突模式标记、未知scope及restoration scope fail-closed。此门禁是仓库脚本和CHAT工作契约，不能强制拦截所有外部工具或并发对话；不代表平台上下文容量已修复。主仓冻结候选PR #767/#768及过时PR #777保持原状，不合并、不改写。
- **本次工作流观察**：首次宽范围工具发现/多文件读取产生过被截断的工具响应；随后改为按精确HEAD、blob身份、单文件分段和字段筛选，重新取得所需内容。原始证据未丢失，未用旧聊天替代远端。用户端是否出现上下文告警、可连续完成的小轮数及本对话最终返工量尚未知；本条仅是一条新对话启动观察，不构成三次可比样本或平台修复结论。
- **B项复审**：#842形成一次可追溯改进闭环：旧基线只有关键词入口、缺少明确工作许可；实际漏检为反例；最小修正是独立`GOVERNANCE_ONLY`标记与工作域拒绝；反例测试和精确主线CI通过；回退仅撤销新增门禁行为，旧暂停仍有效。跨项目可复用“优先级先验、显式工作域、缺失拒绝”；PET单写者、多仓依赖锁和NPC锁不向术数项目照搬。
- **结论/NEXT**：本次仅完成治理模式下的远端身份、依赖、门禁和游标复核；没有新增宠物功能、没有恢复NPC、没有增加历史完成项。继续专项A/B：积累更多同条件真实新对话样本，持续检查输出限幅与恢复完整性；实质复原须等用户明确决定并另行复审门禁。


## 2026-12-14｜明确恢复正常PET复原

用户明确指令：“恢复正常工作研究 推进宠物模块还原”。本次仅解除专项临时暂停，保留此前#842/#843的反例、观察和稳定性未验收结论；旧R1末段通过R2活动入口解析现行模式。旧活动入口完整保留于 `9af207a383c46306bda926e4c02fa24b526f68bf`。主仓与PET原有写入边界不变，不解锁NPC。采用两种严格独立模式标记，原暂停拒绝负例继续测试。后续按最新PET证据而非旧NEXT继续实质复原；本次模式切换本身不是宠物成果。

