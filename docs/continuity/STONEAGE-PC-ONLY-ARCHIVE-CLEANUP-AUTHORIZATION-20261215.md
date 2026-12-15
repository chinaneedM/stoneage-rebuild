# PC-only historical archive cleanup authorization · 2026-12-15

User explicitly requires all mobile game material removed; PC evidence retained. PR #846's content cleanup tests passed, but the existing archive freeze correctly rejected the 10 PET historical report/data edits. This governance-only PR authorizes exactly the 10 before/after Git blob transitions in the separate manifest, read from the accepted BASE only. No authority transfer, no new PET research in archive, no wildcard, no permission for unrelated edits. All ten frozen edits must match exactly; once applied, the old before blobs no longer match and the permission is inert. A separate cleanup PR must replay and pass the ordinary gate. This is current-tree cleanup, not erasure of Git objects or prior history; additional material needs separate review. NPC locked.
## 第二批精确授权（待独立验收）

候选 `b03911c1f4d376ab1121fdba48305a87160d5573`：PET121/122 两份资料 JSON 和两份报告精确前后 blob 见现行授权清单；另两份既有测试按保留记录数及来源排除条件修订。删除 6 条非PC实质记录，保留 17 条其它来源记录（不提升证据资格）。前批授权及合并结果保留于 Git 历史 `211c635530cb74251d440964f06dce67f53a7267`；此批不改业务写入归属，不清除 Git 历史，不声称全库清理完成。剩余已实读 PET117/118/120 共 5 条同类记录待后续处理，PC论坛移动版镜像不按手游误删。

## 第三批精确授权（待独立验收）

第二批 #850 已五项 CI 通过，主线 `1517e98fe8e8f91f77f3f05b170aca721dfadb5d`，累计删除21条非PC来源记录。候选 `bda6bbb932937aa61e2e09f7a6144454c06ae763` 删除 PET117/118/120 五条非PC来源及报告相应实质内容，保留22条其它记录（含同一PC论坛移动网页版镜像，仍非独立证据）；六个归档前后blob见现行授权清单，三个既有测试修订。旧批授权保留于 Git 历史；不改写历史、不提升来源等级、不变更业务写者，不声称全库清理完毕。

## 第四批精确授权（待独立验收）

第三批 #852 已六项 CI 通过，主线 `1cca5b7191444a8c0eee679b9c60ccf8e21bcf95`，累计删除26条非PC来源。候选 `abee6482596b7bdfeb1f3b2e5cb119a58f16e58c` 删除 PET110/115 四条手游来源及报告相关实质信息，保留21条其它来源，原PC停服与地区运营证据保留原等级；四个冻结归档的精确前后blob见现行授权清单，另两份测试调整。其它旧产品线引用待审；不改写 Git 历史、不转移业务写入权、不宣称全库清除。

## 第五批精确授权（待独立验收）

第四批 #854 七项 CI 通过，主线 `17ca90918b9f77d113aadad989da6b806d154498`，累计删除30条非PC来源记录。候选 `4ea50dbd07b8d4a7d6d0f88e2c01a774894d63e1` 清理 PET27 年度汇总层31处实质手游信息及范围残留；逐年核对年度状态、重开条件、物种数、收据编号、总收据及现行游标均不变。旧文件名、历史产品线边界枚举及排除说明不等于继续收录手游素材。此次仅授权一个冻结文件的精确转换，非业务写权转移或全库清除声明。

## 第六批精确授权（待独立验收）

第五批 #856 18项检查通过，主线 `c1990e4f2c7e1fdce56f33714932c3f058b6a94e`，PET27 年度汇总31处调整已生效。第六批候选 `4e970511786bc9630e1f176d1396c109a8a1de75` 删除 PET94/95/100 三条非PC来源和对应报告实质内容，保留14条其它来源，原PC停运证据保留。六个冻结归档精确前后blob见现行授权清单，另三份测试调整。历史收据编号不改、业务写权不转移，不宣称全库清除。

## 第七批精确授权（待独立验收）

第六批 #858 已合并，主线 `3243c08e59b15a3f7dfa27abf0836f8b8429fbe1` 两项主线 Actions success。第七批候选 `5a58d7dd51fb02b54d47e0b2db8b6c258478b8d7`：PET105/107/113 六个归档精确转换及 PET107 一份测试修订。删除两条非PC衍生来源及重复手游/衍生实质表述；保留 PET107 四条PC来源、PET113 九条其他来源（资格不提升）、PET105原PC停服及全部年度重开条件。不得转移PET写权、不改写Git历史、不宣称全库清除。实际清理须独立PR与CI。

## 第八批精确授权（待独立验收）

第七批 #860 六项候选检查通过，合并主线 `daa5550b91c5156378ab0c6eb96b0e199d3d4b82`，两项主线检查通过。第八批候选 `f2eb49b2a1853600ea7a6c7193f8419d419e0827`：PET90–93 五个冻结归档精确转换及 PET90 测试修订。删除 PET90 一条非PC实质来源及有关产品描述，保留九条其它来源与其资格；PET91/92/93 仅去除残留衍生产品描述，不改源记录、年度状态、重开条件及业务写权。实际清理仍须独立PR及CI。未宣称全库清除或历史对象删除。

## 第九批精确授权（待独立验收）

第八批 #862 七项候选检查通过，合并主线 `47bfce8b5cd882ea4bfd872e59fd211ab74c540c`。第九批候选 `f10942d31eccc766842fd90bd8f4b54af1bade8d`：PET75/86/87 五个冻结归档精确转换及两份测试调整。删除 PET75、PET86 各一条非PC来源及关联描述，保留其余8、11条来源（原资格不提升）、原30条具名来源提及及年度重开条件。PET86报告两处来源数量同步修正。实际清理须独立PR及CI；不转移业务写权、不改写历史、不宣称全库清除。

## 第十批精确授权（待独立验收）

第九批 #864 六项候选检查通过，合并主线 `7bc05b83549faf59d596723d12d6601872c20350`。第十批候选 `1d9a750cf0dbf83bb27511c06240d10c2b2758e8`：PET68 两个冻结归档精确转换及一份测试调整。删除一条非PC来源及关联描述，保留其余九条来源、四份波比报道、原证据等级与年度重开条件。实际清理须独立PR及CI；不转移业务写权、不改写历史、不宣称全库清除。

## 第十一批精确授权（待独立验收）

第十批 #866 六项候选检查通过，主线 `60594f453dba2e8cb8b5dd9fbda8fb94af1d7380`。#867 清理候选 `778758d8009917e5ddfd994558ec47f50c24c491` 两类依赖回归已通过：原PC奖励桥接来源哈希与R102固定集合重放；写权检查拒绝未独立授权的归档桥接单字段更新。本授权仅允许该文件一个精确前后blob，奖励对象与其余字段不变，不转移写权。R102其余876原输入路径与blob不变；不恢复非PC材料，不修改历史，实际清理须独立CI通过。

## 第十二批精确授权（待独立验收）

第十一批 #867 七项候选检查及合并主线 `1222961b2ea6b46fe0b61ca577e2c94039c33c32` 十三项检查均通过。#870 候选 `112551f2af0865ad2dc257826c5dae25b4bfafa2`：PET25机器名录早已仅含5条PC发行文档（2具名、3家族或卡组）；本轮删除旧文字报告尚留的19条非PC发行描述及两个非PC负例，PET26合计与共享路线改为5+4=9条PC发行文档事件，不是物种数。两冻结报告精确前后blob见现行授权清单；共享路线仅去除非PC描述和错误旧统计，不改PC证据、年度状态与业务写权。实际清理须独立CI通过，不宣称全库清除。

## 第十三批年度记录和引用修正

主仓 cc68d1b5 清理后，模块仓 11a65477 的查询与维护仍使用早期快照。实查旧查询的 2020 年韩国地区详情会返回已排除产品信息。主仓的年度队列也有未同步的重复字段。此批仅允许清单列出的 14 个精确变化，包括 7 份年度资料、4 份说明、PET27 和两份只变更引用哈希的索引。索引保留原有顺序、字段路径及选择条件。旧批次见 cc68d1b5。权限来自协议 R2 的 PC 范围要求，仍须分开验收授权及数据提交。授权本身不改变历史数据或模块查询。PET 仍是唯一活动模块和新资料写入方。

数据验收后，模块仓需将实际查询、维护和两个工作流固定到同一个经验证的主仓提交，分别重跑地区查询、名称引用及矩阵重建。保留端游论坛的移动网页镜像和历史引用路径。未对全部存档、独立产品分支或私有画面作出清理结论。
