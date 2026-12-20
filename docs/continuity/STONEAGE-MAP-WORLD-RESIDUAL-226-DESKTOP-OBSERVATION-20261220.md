# 2026-12-20 | 226层原资源地图观察入口候选

基线 4004e0f24c07e1d9cafe071080ae32d5cc6d0713 / tree 39e6ec8f634fa1cae2954cc89486218b43b43991。#1103 5/5 CI、49项区域测试通过。复用既有ExpansionAssetBridge的原DAT/LS2MAP与两套固定私人资源包，索引blob 52228a3b37e0c17ab024f741c168315862c0801c。新增独立只读选择器、方向键镜头移动和640×480原资源图像。地图切换不是传送，不创建玩家、NPC、存档、条件或活动边。

已有完整owner运行包及已安装扩展资源时，在仓库源码环境使用 `python -m tools.stoneage_map_world_residual_observation --bundle "<owner bundle>"`。暂不修改冻结Windows exe或原游戏UI入口，后续在真实验收后接入统一启动器。CI复用实际原载体安装并重新打开固定私人资源包的流程，每层独立渲染中心帧，记录源SHA、布局、坐标、帧摘要和绘制数；Xvfb中真实Tk选择客户端及服务器各一层、验证镜头边界。仅派生JSON日志，不发布任何原资源或截图。CI待验收，不声称226层实际渲染完成或Windows GUI通过。正式826、隔离1067、193/223实走及任务冻结保持。
