# 2026-12-15｜首店真实入店/库存候选

#912 六项精确检查通过，合入 6a21bd567fe8cd6c48d54058f7768adbae4a12d0 / tree 4e891d4dfa8fd1d84c0598369de8b53ce76ed85e，ITEM_EQUIPMENT_SHOP 唯一活动。用户此前授权的弹性阶段切换已落实；历史CURRENT和PET冻结不改。

接续第一店1001(17,13)，复用既有SCENE14五原成员和17个原库存ID。新增可选真实数据回放：从四村既有第一条真实到达会话，通过规范逐格命令有限寻找1000→1001已证Warp、走到店员邻格、保存/独立协调器读档、返回村庄，并复放选中路径。失败不传送作弊、不绕过碰撞。公开CI从原已验保存载体实际读取五原成员，只输出路线、数值ID和布尔结果；不发布原名称、文本、图像、存档或地图平面。库存读取复用原解析器与全成员SHA，原ID0保留；读取不是购买、装备生效或原版商店UI。私人视口另行验证，不宣称Windows实测。

当前候选未运行。若实际路径或地图图像来源失败，保留错误并修正有据依赖，不静默替换地图。原版初始石币未证，禁止虚发。通过后下一步在统一桌面内接入库存查看、物品栏与有据单件购买；不新增独立游戏或新引擎。历史阶段边界不变。

## #913 首次真实回放反例及交互规则修正候选

初始 head b47390267715ddef15bc35fddaa583e162ebefe6，run 49572873619/job 152642873357：四项其他检查成功，real-start 失败。原载体整包复核/解包成功；两套真实运行栈、四村出发/移动/重开均走完，日志显示 shop_entry_round_trip 已进入。错误位于 verify_shop_entry 的近店搜索（不是库存读取或入口传送）：原SCENE14五文件SHA、17原库存均在此前通过，1001到达及原DAT画面来源检查也通过；旧规则只承认邻格，实际穷尽41个位置。未验证店内重开/返回，不将此失败说成完整路线通过。

实际重新读三个固定后代原文件：BismarckDD/stoneage 999ffdf1d220ec6666eb65339180689c9caf1876 npc_itemshop.c blob f130f0b33cf256b3c1200e858b862eba85b425ec、npcutil.c blob 9ec0baf37cbd21938bddea9c51019ea8fa3dac1e；gavinlinasd/StoneAge 1f90cb6cb57c1df70f39cde77a5a8ccd98b66c56 对应 261686c5f7731b0f68b2e430ab23417fb3af97ef / 818df20378060bbc9fa63a48453b03a97679e97a；iriselia/StoneAge 9e6c8ce2cd8ed532a7157773acd1c61582c178b5 对应 ab376ea9082b55b54c8294a5abc79b200f47e5c8 / c0bb9c392819db0ac0bb055a4aafb89549fe195f。三者Talked均为两格面对面或不超过一格，WindowTalked三格是已开窗口后续门禁而非初次交互许可；普通距离为max(|dx|,|dy|)。Gavin/iriselia严格双方朝向互对，Bismarck有编译条件单向放宽，当前只取三者兼容的严格方向规则。Gavin char.c blob fcc14db98511e5e0f62e05dec74ce55c6838acfb 的CHAR_getDXDY/CHAR_getCoordinationDir确认dir6=(-1,0)、相反dir2=(1,0)。SCENE14原配置dir6，故1001(15,13)为两格面对面位置候选，而非任意两格开放。实际走格仍通过原统一碰撞；新增方向/距离/异楼/三格拒绝单测。烟测仅认证位置、列出所需玩家朝向，尚未设置玩家朝向或执行商店窗口，不声称完整交谈门禁已实现。修正后真实路线及CI待验。

另查已存 FRESH-START-STONE-R1 receipt blob c2bd65af8cf61c7c1a91d0d4e0c9efa4bbce3d5e，原保存版 setup.cf 9715B SHA256 b4936c103efb7b3cad359e5c85c7965187306883a68c0be712ece6c374e3b12d 的 GOLD 字段有固定后代建角对应且先前审计为正；具体值此前留私人，不据此补所有版本的初始资金。现运行建角未读取该字段；后续可严格读同一经认证原件，将值仅用于该参考profile新档，保留旧档未知，不补发；此候选不改经济状态及背包容量。
