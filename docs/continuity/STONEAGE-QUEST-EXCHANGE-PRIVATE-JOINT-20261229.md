# 私人交换联合验收工作包（待执行）

依赖 #1482 基线 `0323f35591ad96120682cdf1979ccf41360b1de7`，候选树 `32eaae9fb5d8c6f347feaec0a58fe2890cf558d1`。保留已有公开合成控制，另用真实私人资料、统一1067运行栈、原始NPC实体、真实Tk标签/桌面处理器、LocalApplicationFacade 与临时文件存档执行逐输入验收。不改正式玩家存档。当前仅保存待执行代码；不能将其称为实际私人联合验收。

入口：`python -m tools.stoneage_quest_exchange_joint_smoke --bundle <原RAR> --client <client DAT目录> --npc <gmsv/data/npc> --server <server map目录> --setup <setup.cf> --mapset <mapset> --adrn <adrn> --pack <已验NPC私人原图包> --activity <既有活动目录> --itemset <data/itemset.txt> --data <gmsv/data>`。参数沿用现有 courier joint smoke，Windows 或带 Tk 显示的私人环境运行。私人原始词仅在内存读取；输出无原词、无原图、无真实玩家资料。

55个输入全部有结果；未绑定、活体不唯一、无法构造邻格夹具单列，不冒充交易成功。每个有效输入验证取消（两阶段）、关键词错误/取消（适用时）、末次确认NPC移除、成功物品格位、石币和标志不变、真实临时保存及重载、占位一致性。输入物品、角色等级1/99石币、邻格均为明确测试夹具；自然获取、全路径、原生回调仍未证。至少一项真实绑定交易成功才可输出联合报告；报告必须逐项审查，不能只看命令退出码。

先验收并集成 #1482；此检查点不提前合并，不改活动入口。当前私人原件字节无法从可用资料定位取回，待确切资源恢复后运行，不凭合成控制替代。
