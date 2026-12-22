# 2026-12-22｜R6 NPC增量安装及Windows代码包候选

#1202 25/25通过，合并353c1288d617361c699a58774a943ef43ddfa82f/tree a68d28895dff69f175bbfad0c9c98e03dc3d1fce。实际1742实体、1681标签、1170窗口、511原文载荷、3362反例、四村实际步行及存档，回执research/recovered/STONEAGE-CHARACTER-NPC-UNIFIED-REFERENCE-CI-20261222.json；仅参考交互，不是NPC真实服务或全图实走。
基于用户已有R5完整地图运行资源，新增InstallNPC.cmd和StartNPC.cmd，代码包包含七份精确公共NPC元数据与三份已验派生报告（不含原图或原表）。新鲜Windows代码目录先复用原有ImportResources.cmd，从R5复制既有runtime/assets/expansion，不下载全地图；本地需已安装7-Zip（明确依赖，不自动下载）。从已有精确recovered25.rar只流式提取REAL、调色板、itemset和四敌表；复用现有ADRN，SHA与PNG完整验证、在独立npc-extension临时目录生成后原子安装、重新打开，清理临时REAL。不覆盖原地图、旧存档或已有不合格目录，合格已有扩展复用。StartNPC固定使用1067独立NPC存档模式和全部参考输入。冻结Windows候选执行真实原RAR的安装/重开/复用，地图路径夹具明确不代表真实地图渲染，另有既有Windows回归。仅代码/派生报告产物可上传；私人原始资源和图像不上传。当前本地完整私有R5资源不在挂载中，不能直接验用户PC或提前交付新版；需待确切CI验证产物。实际服务、原版UI、全部地图场景仍未完成，任务锁定。旧CURRENT/PET冻结不变。派生报告过期按精确源SHA重建。

## Windows首轮构建反例修正

run51035180017/job157569046064在NPC元数据合同测试阶段缺少rarfile（SPR原始解析模块顶层导入），4/5检查通过、Windows失败，尚未到安装阶段。Windows构建依赖与已通过NPC专项统一固定rarfile==4.2、libarchive-c==5.3；后者仅按需用于源研究，不要求用户额外安装原始文件。仍由本机7-Zip负责离线选定成员提取。修正后重新执行Windows冻结安装及所有适用检查；未经通过不交付。

## Windows第二轮反例修正

run51035866064/job157571378038已完成依赖、构建及原有冻结自检，进入实际离线安装前置NPC元数据自检；独立工作目录触发区域前沿档案相对ROOT，导致QUEST02源档案FileNotFoundError。统一ROOT锚定模块自身位置（源码或冻结_internal），不依赖启动目录，原有档案路径和SHA不变。增加跨临时工作目录的七份元数据与202传送创建引用回归。原件安装/私有像素仍未执行通过，不发布失败产物。
