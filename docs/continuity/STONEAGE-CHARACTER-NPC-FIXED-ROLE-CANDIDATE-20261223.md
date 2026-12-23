# 2026-12-23｜四类25个固定人物可见层候选

基线 96a363636e16f072400650e1ce6b977ae79a6fef/tree 61157aab7b6813d9087a02753ebe0e871e812c27，主仓R2仍NPC唯一活动；PET冻结ccbd19b689853c7dbc06610f518d127c1ce936cc/tree e09bf4cd136b5ff5fc29cf4d5906debd25905025，CURRENT blob c89e0e33537990aa2132b47c40fef49a985a935c，PET push workflow无返回。#1226五项通过，精确47缺口回执 research/recovered/STONEAGE-CHARACTER-NPC-FIXED-GAP-CI-20261223.json blob 858984adefb2f066a4adb958f1c6dfd89cb89df5。#1225对白候选另行验收，不改其文件。

原25源角色的三后裔核验（均读取全文件，无CHAR_ISOVERED直接出现，Init内设置对应角色类型）：

|角色|数量|gavin blob|iris blob|bismarck blob|类型|
|---|---:|---|---|---|---|
|Duelranking|8|16dfae433cc0e1829e23695bbdcf08085c6464d9|53f65ab8fea84917f2292d8f0cdb2fc056269895|91b1094b095efe1c07f698fae771ad4ad1b6c87a|CHAR_TYPEDUELRANKING|
|Janken|9|f0a7b0e18acc118e006076e47894f64a692d4e05|31840df409e73b17244b7ffe6da69191ac94e878|4203eb0774c55830f2f4338a92ddfa50824b7bf2|CHAR_TYPEJANKEN|
|ManorSman|4|19bbbe6da7a8b8d8b6f3ad85455a5fbadc4422fc|ce6b2070e1a3a6877194a70320479f11d6d28e40|293216f52c734fc4d09ee6d5c7f4b5fb72df18a5|CHAR_TYPEMANORSCHEDULEMAN|
|Riderman|4|5865967e1a354fa6666702611dc32b8c77b54a2f|0d53e44b27f12eeca4f6cafe2347ce160a98f4e9|54f1accc7e0dcaf5649808c81269de8211e509dd|CHAR_TYPEWINDOWMAN|

固定仓/版本：gavinlinasd/StoneAge@1f90cb6cb57c1df70f39cde77a5a8ccd98b66c56（gmsv/src/npc）；iriselia/StoneAge@9e6c8ce2cd8ed532a7157773acd1c61582c178b5（Source/gmsv/npc）；BismarckDD/Stoneage@2f736808ff4361f5429ee919b718c88fabb60346（server/gmsv/npc）。结合旧初始碰撞审计的default=1，仅为有限单机参考初始状态候选，不等于原始2.5二进制执行。VipShop仅Bismarck blob 943bbc42b0ab8826a0389747124fedbbeddb87e3 对应，另两固定树无同名源，7条不准入；余15图形或位置缺口不变。

新代码按原create、模板、原图及缺口回执逐条校验，直接回调覆写继续隔离；临时应用复用既有qualification，不修改3856基线规则；以现有4228占位验证新对象唯一、可接近条件、原始Tk显示、失效拒绝、四出生与临时存读回归，最终恢复基线。候选请求25，实际通过数量待CI；生产零新增，不启用功能或任务、战斗、骑乘。下一批依真实通过结果接入生产可见层及原始只读功能入口。

## 已验25人统一加载候选

#1227原候选 8cc0d6222517cd2d4f399123827f47905f6bb466 五项通过，实源run51283952690/job158418167506：25/25原图显示，25/25失效拒绝，4/4出生存读档，0持久准入；完整派生回执 research/recovered/STONEAGE-CHARACTER-NPC-FIXED-ROLE-CANDIDATE-CI-20261223.json blob a5488108993c13a2ab3a804248b2d490e603230e。合并#1225已验主线 c32451cc02c32c4583ac072167814f58b94c0507/tree 7dd2ffe11b210a71eb458136451c5ab8660b3bdf（545文本、1715交互）。保留独立固定模式1742以及原3856基线规则；仅统一功能加载层在已有374增量后核验并加入25个精确原件/位置/初始碰撞参考与只读功能参数，完整重放准入回执，验证原子发布。预计1767可见、1740交互（545文本/1195功能）、27无交互，4253占位，17图形已验但未准入，另5缺图。旧独立测试和新统一测试同时保留；新统一真实Tk功能窗口、失效/同格、四出生/存档等门禁待CI。未证原版具体玩法、原生回调或用户全图实走，VipShop七条仍不准入，不激活任务/战斗/猜拳/骑乘。
