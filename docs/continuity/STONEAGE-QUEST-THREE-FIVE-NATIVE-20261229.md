# QUEST_STORY — sb_ganzo 守点原版可执行文件只读边界（2026-12-29）

基线 main b5d2044e6bdb51fe9f84f599161acac89d3bec66，tree cc70ba499195df249bfb0834cdaa589546966b95。此候选核验原件二进制，不执行游戏、NPC 初始化、移动、战斗、死亡或复活。

## 后继来源对照（不能代替保全的 PC 样本）
三套已固定来源：
- [gavinlinasd CHAR_walk_move](https://github.com/gavinlinasd/StoneAge/blob/1f90cb6cb57c1df70f39cde77a5a8ccd98b66c56/gmsv/src/char/char_walk.c#L504-L535) blob 325b437f63212462df4d9cb33ccb192bbbc95b31；NPCEnemy 7f6418dc48e6f5575ed0470c1e5e15b089682cf9；数字工具 818df20378060bbc9fa63a48453b03a97679e97a。
- [iriselia CHAR_walk_move](https://github.com/iriselia/StoneAge/blob/9e6c8ce2cd8ed532a7157773acd1c61582c178b5/Source/gmsv/char/char_walk.c#L504-L535) blob 3fc241a6c80822832bc4d8007ff9327fd0783193；NPCEnemy 21ad721bad0cc4b8e63a280bacb9c723d8260c6f；数字工具 c0bb9c392819db0ac0bb055a4aafb89549fe195f。
- [BismarckDD CHAR_walk](https://github.com/BismarckDD/stoneage/blob/999ffdf1d220ec6666eb65339180689c9caf1876/server/gmsv/char/char_walk.c#L500-L555) blob 70bcebcc92b9eae368b5448fa92568b49dbdfdb4；NPCEnemy 04179afdc3d9761a64df1246aadc9c00c59e1989；数字工具 9ec0baf37cbd21938bddea9c51019ea8fa3dac1e。
三者都有敌类事件下坐标回退分支，但外层存在遇敌开关等条件，不能推断所有移动都无条件阻断。既有 NPCEnemy R1 说明 entype=2、询问战斗、dieact=0 隐藏复现。三者数字工具搜索含键的竖线分段，再从整段取数；井号前缀和等号未必意味着解析器忽略该字段。前两套 textToInt 位于 util.c（c1e0530194839585281288750fd37a566997f812 / 92359deb0cd6e5627830ec0072ee9278fd77712c），第三套 legacy_util.c（05f8cfb695ea2fbee3f53df14fcb236103598ef4）。不据这些后继源码直接宣布原始 time=60 生效或传送字段有/无效。

## 新验收
- 精确核对原件 sb_ganzo 及同一 PC gmsv.exe；只读符号、函数摘要、目标调用和字符串引用计数。不公开原指令或文本。
- 若原始数字帮助函数可安全隔离，使用白名单原生纯解析函数及受控字符串桩，对等号、冒号、缺失键、井号前缀/普通键和真实原参数分别复测；重复返回一致才记数值。若出白名单，明确未测边界，不推断。
- 只读结果不证明 NPC 初始化、实际战斗胜负、清障、计时与复现或传送。当前生产战斗及冻结地图/NPC 模块不修改。

下一包：三物品实际绑定已验收，接交事务可在任务侧明确隔离位置进行；自然获得仍须独立原生遭遇与安全通行证据，不能借用替身。原件联合、公开回归、治理通过后接受此候选。

## Active entry compaction

Candidate startup with explicit PET checkout failed its bounded receipt; PET remote still exactly matches frozen lock. Compact active entry without changing caps or archived history. Previous entry remains at `b5d2044e6bdb51fe9f84f599161acac89d3bec66`, proposed expanded entry at `d0a1b734b717c75dd069c2ce0d72ad9ff5d3f412`. Re-run all applicable checks.

## First candidate original parser observation

Exact candidate `d0a1b734b717c75dd069c2ce0d72ad9ff5d3f412`, joint run 52471702432 passed: native numeric helper returned colon=60, equals=60, missing=-1, plain=100, prefixed=100. Original argument fields: dieact=0, entype=2, gym=-1, onebattle=-1, time=60, warpfl=100, warpx=472, warpy=293. Original pure parser instructions with bounded standard string stubs; no NPC init, movement, battle or clearance verified. The initial compaction omitted the required literal 暂缓; restore it without loosening recovery validation. Reverify corrected candidate.
