# QUEST_STORY｜241个服务停点的原脚本操作数交叉索引

日期：2027-01-01  
状态：待当前分支 CI 验收  
范围：PC 后期社区 mixed25 保存来源的原任务脚本静态证据；不是官方历史部署认证。

## 目的

把 `STONEAGE-QUEST-DELIVERY-SERVICES-20270101.md` 中的241个确认后服务停点，逐组回连到 QUEST01 冻结目录中的原始 ACCEPT 段。唯一键为：

`(script, ordinal, group)`

必须同时匹配脚本路径、源文件 SHA-256、段序、EventNo、ACCEPT 类型、条件摘要和原服务命令；不得按任务名称、最近邻段或数值相同进行猜测连接。

## 服务类型与原脚本命令

| 已观察服务类别 | 原脚本触发字段 | 组数 | 此字段能证明什么 |
|---|---|---:|---|
| roster_check | `DelPet` | 78 | 原段含宠物检查/交付条件入口，不证明宠物删除成功 |
| random_item | `GetRandItem` | 76 | 原段请求随机物品服务，不证明抽中结果或入包 |
| transfer | `NpcWarp` | 70 | 原段含 NPC Warp 指令，不证明玩家传送或地图变化 |
| add_pet | `GetPet` | 17 | 原段请求发宠服务，不证明宠物实例生成或入队 |

`DelPet` 是队伍检查入口的原脚本触发字段；实际服务内部是否通过、是否随后删除宠物，仍取决于运行时检查和服务返回。四类字段不可互相替代。

## 输出与隐私边界

工具 `tools/stoneage_quest_service_operand_crosswalk.py` 为每个停点生成：
- 精确脚本路径、段序、条件组和源 SHA；
- 原始 ACCEPT 类型、EventNo、条件 SHA-256；
- 服务类别与唯一原命令名称；
- 操作数 SHA-256、UTF-8 字节长度、数值字面量；
- 对应历史观察来源位置与次数。

不输出原任务对白、完整原条件字符串或完整操作数文本。重复出现的原命令按原顺序保留，不压缩为单值。数值字面量不被解释成物品模板、宠物模板、目的地或概率，除非另有独立来源完成绑定。

## 严格限制

索引中的241组全部仍为服务调用前停点：
- 已验证服务返回：0
- 已验证目的地：0
- 玩家状态写入：0
- 已证明任务完成：0
- 原生 mixed25 服务运行时闭环：0

本索引只完成来源和参数交叉绑定，不构成服务模拟器，不允许用固定成功返回填充服务接口，也不解除 PET、NPC、地图、装备或战斗冻结。

## 验收

测试入口：`tests/test_stoneage_quest_service_operand_crosswalk.py`。  
R3 工作流新增独立步骤，对241组唯一键、服务类别计数、原段身份、命令名称及未闭合限制进行验证。当前 PR 的 CI 结果为最终验收依据；未通过前保持待验状态。


## 与既有原编译服务停点试验的交叉复核

另将原编译探针回执 `STONEAGE-QUEST-REQUEST-SERVICE-DECISIONS-20261226.json` 逐组回连，使用相同 `(script, ordinal, group)` 键，并要求段 SHA 完全一致。既有探针固定 mixed25 GMSV SHA-256 `d5b08dbcbf9e8736ba8598e38e5901f123d2bff544a9cae53a9ff88ce1971e00`，以隔离 x86 执行到服务调用边界即停；本次不是重新执行服务。

| 既有原编译停点 | 与241组索引重合 | 说明 |
|---|---:|---|
| `_NPC_PetLvCheckType2` | 12 | 属于78组队伍检查入口中的子集 |
| `_NPC_RandItemGet` | 34 | 属于76组随机物品入口中的子集 |
| `_NPC_EventAddPet` | 17 | 覆盖全部17组发宠入口 |
| WarpNpc | 0 | 70组尚无同类原编译停点回执 |
| 合计 | 63 | 63个唯一组、261个阶段观察 |

这63组在服务入口前的扣物观察为：32组未进入扣物、26组在服务入口前已观察到清格、5组返回但未清格。该数字描述的是**服务调用前的条件/扣物路径**，不是服务成功率。63组均没有保存服务返回或调用后状态；不能据此声称随机物品已入包、宠物已入队、任务已完成。尤其17组发宠调用均在 `_NPC_EventAddPet` 入口停止。

交叉索引工具新增对该63组的逐段 SHA 绑定、阶段数和扫描摘要绑定；不把63组与241组相加计数，也不把它们解释为63条完整任务链。


### 原编译宠物服务调用点

既有原 GMSV 试验固定程序 SHA-256 `d5b08dbcbf9e8736ba8598e38e5901f123d2bff544a9cae53a9ff88ce1971e00`。独立消息开窗探针记录到未建模调用：`_NPC_EventAddPet` 入口 `0x4abba0`，调用者 `0x4b0d95`。服务决策探针在原编译 `_NPC_AcceptDel` 路径上到达该调用后立即停机，验证返回栈仍等待 `_NPC_AcceptDel`、服务窗口没有返回、未发生奖励写入。17个 `GetPet` 停点的组键与本交叉索引17组一一对应。

这属于**原编译调用边界已到达**，不是 `NPC_EventAddPet` 函数体已执行。不得把后续源码 `NPC_EventAddPet` 的 `ENEMY_ID` 查找、宠物创建或入栏流程移植成原混合25已验证结果。原服务的候选选择、失败返回、宠物槽变化和后续事件标记仍为 OPEN。


## 操作数字面形状（不升级语义）

交叉索引另按原字面形状做无损分类：
- `GetPet`、`GetRandItem`：仅当每个逗号项都是十进制整数时，记录候选 ID 列表；不解释为宠物模板、ENEMY_ID 或最终奖励。
- `NpcWarp`：仅当每个逗号项符合 `floor.x.y` 三整数形式时，记录候选点；不解释为玩家目的地、NPC 实际落点或地图可达性。
- 不符合形状的值保留 `UNPARSED`，不猜测分隔符、参数顺序或隐式默认值。

`warp_candidate_points` 只是原脚本参数候选点数量；`player_destination_verified` 和 `npc_position_effect_verified` 在所有行中固定为 false。后续源码的 `NPC_EventWarpNpc` 只作为候选解释，必须与原编译函数或原运行后态独立对照。


## 下一阶段准入条件

1. 优先恢复并核验原 mixed25 GMSV 可执行文件（历史固定 SHA-256：`d5b08dbcbf9e8736ba8598e38e5901f123d2bff544a9cae53a9ff88ce1971e00`）的可用只读副本；仅有符号地址或后续 C 源码，不足以证明当前编译版本的函数体。
2. 先从原编译 `_NPC_EventAddPet`（已观察入口 `0x4abba0`）和调用者 `0x4b0d95` 复核函数边界、参数解析、候选选择、敌人表查找、宠物槽写入及返回路径；同样方法再分别处理 `_NPC_RandItemGet`、`_NPC_PetLvCheckType2`、`_NPC_EventWarpNpc`。
3. 只有在原编译函数体可复算、调用参数可与本索引逐组绑定、返回值和调用后状态均可读回时，才可把某个服务组从 OPEN 提升为已验证返回。任何缺失都继续保持只读停点，不执行生产玩家档写入。


## GetPet 参数的原表候选映射（只读交叉核对）

从 Library 中受控读取的 `StoneAge-CHAR01-mixed25-all-npc-original-private.zip` 已做完整 ZIP CRC 测试：995,176 bytes、2,205 members，SHA-256 `c35ed12638f5ff1eb7e076d8989010b083fe529db5543d50bfc52a179f3eab2f`。其中 `jaruga/event/event06_1` 原始成员为 1,297 bytes，SHA-256 `3ac3d3388f7914e497eb884de310633e5386f9aaaa784c66cc54b9ad1bbf4aae`，与主仓 NPC 源索引同路径记录一致。该文件的两个 ACCEPT 段分别在物理行14含 `GetPet:44`、物理行25含 `GetPet:47`，两段均标记为 ACCEPT/EventNo 6。

另以同一原始 RAR 的 PET10 只读目录记录核对服务端表：
- 原始 RAR SHA-256：`d71e2e6766e8eac9f3fd1a8d3ab910b4b903daaf5f26f4077f07660d0102faa5`；
- `enemy.txt` SHA-256：`cc7418d3b6726f1c458fef9e44a24696d05f076b67c62a56ed2293e26ae63bb6`；
- `enemybase.txt` SHA-256：`1be7d5226798f7abaabe1f1e74aa1533fcd10e3eaf43f6497d63afa91df3e8b7`。

PET 表静态读取工具 `stoneage_pet_high_first_51_accept.py` 以 `enemy.txt` 字段3作为 instance ID、字段4作为 template ID，再以 `enemybase.txt` 字段6定位模板记录。按这一**表结构映射**：
- 数值44 → `enemy.txt` 第32行 → 模板63 → `enemybase.txt` 第63行“特洛昆”；
- 数值47 → `enemy.txt` 第35行 → 模板72 → `enemybase.txt` 第72行“呼拔拔”。

对 NPC ZIP 中所有可解析的 `GetPet` 数值字面量做只读扫描，43/43 均能匹配 `enemy.txt` 字段3，并经字段4映射到模板 ID；36/36 个模板 ID 均能在 `enemybase.txt` 字段6找到对应记录。涉及36个不同数值及36个不同模板。该全档扫描包含 ACCEPT 以外的 MESSAGE/REQUEST 及非当前任务来源，不能等同于241索引中的17个发宠组。

**解释边界：**后续公开源码的 `NPC_EventAddPet` 使用 `ENEMY_ID` 搜索敌人表；与上述原始表结构及43/43匹配结果相互支持“GetPet 参数可能是 enemy instance ID，而非 enemybase 模板 ID”的竞争假说。因此 `GetPet:44` 的候选解释是模板63“特洛昆”，而不是模板44；但当前 mixed25 原编译 `NPC_EventAddPet` 函数体尚未执行/反汇编闭合，不能把该映射升级为原服务已证返回或已发宠。保持 OPEN，待17个实际服务组逐一绑定后再作最终结论。


可公开复核的字段映射方法见[PET 原表字段解析器](https://github.com/chinaneedM/stoneage-rebuild/blob/main/tools/stoneage_pet_high_first_51_accept.py)；后续源码中的候选服务语义见[NPC_EventAddPet 固定版本函数体](https://github.com/gavinlinasd/StoneAge/blob/1f90cb6cb57c1df70f39cde77a5a8ccd98b66c56/gmsv/src/npc/npc_exchangeman.c#L3390)。两者分别证明原始表字段读取方法和后续源码实现，不替代当前原编译函数体证据。


### 全 NPC ZIP 的 GetPet 参数命名空间复核

我对私人 NPC ZIP 的2,205个成员执行了完整 CRC 检验，并逐个读取 NPC 配置中可解析的 `GetPet` 数值参数：共43次出现、36个不同 instance ID。43/43 均命中 PET10 `enemy.txt` 字段3，且每条实例记录引用的 template ID 均命中 `enemybase.txt`，未解析数0。排序后的36个唯一实例 ID 集合摘要为 `32dd11974a972fa65fdaa4ca99c90fe9f13a5fee5395902f0cdb1055e1addeb7`。

本轮交叉索引中的17组 GetPet 停点将各自参数列表逐项回连到这两张原表，并保存实例行号/行 SHA、模板行号/行 SHA。示例 `GetPet:44` 对应实例44（enemy.txt第32行）→模板63（enemybase.txt第63行）；`GetPet:47` 对应实例47（第35行）→模板72（第72行）。这说明参数数值首先属于实例命名空间，而不是可直接当作模板 ID 使用。

固定摘要收据：`research/recovered/STONEAGE-QUEST-GETPET-INSTANCE-TABLE-JOIN-20270101.json`。CI 对其 Git blob、43/43覆盖及未验证边界做固定检查。该发现解释原脚本参数与 PET 数据表之间的静态引用，不证明 GetPet 服务实际选择、创建、发放或加入队伍；也不证明所有早期版本的同名服务采用相同语义。


## 原 GMSV 的 NPC_EventAddPet 函数静态路径

这轮重新取回 Library 中完整混合25父 RAR（361,255,180 B，SHA-256 d71e2e...）和 GMSV 成员。当前环境的 libarchive 解压在成员尾部报告 CRC 错误，**完整 exe 本轮不合格**；但截取结果中四个 PE 文件内容段的完整 SHA-256 均与此前通过独立 UnRAR 取得的原程序段摘要完全相同：

| PE 段 | 字节 | SHA-256 |
|---|---:|---|
| .text | 1,418,752 | 2a42c0ce1951b0963898e2a5c95be920b8eb3b42bf329b012ba03a6d4ebcd11d |
| .data | 213,504 | f30026ba6ed6212b59cdf580fed718610c70af47f03c6d41ac65f35fc5a5ae95 |
| .rdata | 105,984 | c2740af5992a885b4d4ba14c988525ff7fa3b3329e973d87d628a28d6b5c0611 |
| .idata | 3,072 | 4838a3158456bd0a8eee76a8a666fa67222d5e3b432a87f50906f0b2c64ae0d4 |

因此本次只对上述完整、逐段 SHA 匹配的文件内容段作静态分析，不将部分解压 exe 当作完整原件。已有 PET54 接受收据固定 _NPC_EventAddEgg 起点 0x4ab580，下一 COFF 符号为 _NPC_EventAddPet、地址 0x4abba0；据此复核该函数窗口至下一函数起点 0x4abff0，长度1,104字节，SHA-256 faa7c7d003cd455bb76512e429a77726a25ae8530f67cfa72954426fd24de60d。GNU objdump 对该窗口解出307条指令、33个直接调用、19个分支。两个原编译调用点分别在 0x4adb56 与 0x4b0d90，两处均直接调用 0x4abba0；各自窗口 SHA 记录在静态收据中。

### 可由原指令直接确认的控制流

1. **宠物栏预检**：从索引0到4逐槽检查；满栏分支返回0。
2. **参数分支**：第三参数按逗号检测。含逗号时进入候选列表扫描，调用随机数与整数转换路径；单值时走直接数值转换。
3. **候选实例查找**：随后扫描敌人表，比较候选值；无匹配分支返回0。匹配后进入独立的创建调用路径。
4. **创建后处理**：后续路径包含宠物索引回读、状态/合规处理、状态字符串和领取消息/日志常量引用。
5. **模式分支**：第四参数控制额外的事件标志处理路径，然后返回成功值。

这里有一个值得保留的细节：**宠物栏预检所用的索引寄存器被继续用作逗号候选扫描的起始索引**。后代 C 源码也呈现同一变量复用，但在完全确认原 helper 的分隔符索引规则前，不推导随机候选数量、概率或“有几只宠物时会从哪项开始”的具体结果。该点列为下一轮反例测试重点。

后续公开源码 NPC_EventAddPet 的结构包含：宠物栏空位检查、逗号列表随机选择、atoi、按 ENEMY_ID 查找、ENEMY_createPetFromEnemyIndex、宠物索引回读、K%d/W%d 状态通知、EventGet(任务得到)日志及 mode==0 的事件标志。原编译机器码的调用/分支轮廓与这些结构相容，但这是**跨版本源码比较**，不把后代源码函数名直接标成原编译 helper 的已证符号。

静态收据：research/recovered/STONEAGE-QUEST-GETPET-NATIVE-FUNCTION-STATIC-20270101.json。当前证据提升为“原编译 GetPet 函数体的文件段限定静态控制流已复核”，仍不是函数执行、服务返回、玩家宠物写入或任务完成证据。接下来应先解决 helper 符号/参数绑定和候选列表索引反例，再决定能否安全构造隔离回放。


### 17个任务发宠停点不走逗号随机分支

对完整 NPC ZIP 的全部28处 GetPet 字面指令做 CP950 行扫描并按 EventEnd 分段复核 TYPE：
- 17个当前服务交叉索引中的 ACCEPT 发宠组，操作数全部是单一数值；
- 原 ZIP 中发现的4处逗号列表 GetPet 均属于 MESSAGE 段，不属于这17个 ACCEPT 服务停点；
- 因而本轮17组候选 ID 到 PET10 实例表的映射是一对一，不需要把随机候选算法应用到任务奖励上。

原编译函数静态窗口确实含逗号列表的随机选择分支；该分支是 NPC 服务的一般能力，但不适用于当前17组单值 ACCEPT。其候选索引寄存器复用仍需单独审计，不能借此改写17组单值任务证据。


### 逗号候选 helper 的零基索引反例

继续静态核对 GetPet 函数调用的 helper 地址 0x407090–0x407350（704 B，SHA-256 f54335e65300d7a1325d43902a0e8db54cc33813e77c48eef84f1f44a4e43ba4）。该 helper 的指令先将计数器置0，再与请求索引比较：索引0直接从源串首字段复制；索引1先越过一个分隔符再复制第二字段。因此其索引语义为**零基**。

GetPet 的逗号列表路径则在候选扫描后对计数减1，再以随机数取模并加1。当首个空位索引 p 小于候选数 N 时，索引范围为 1..N-1；结合 helper 的零基语义，**首个候选在该逗号分支中不会被选中**。若 p>N，首次扫描就没有字段返回，计数仍保留为 p，后续索引范围变成 1..p-1，其中可能包含超出实际列表的索引；p=N 时随机索引上界仍是 N-1，不属于这一越界条件。具体失败路径仍需独立隔离回放。

这是一项原编译指令级的静态边界发现，不是概率测量或真实发宠结果。它不影响当前17个任务 ACCEPT 停点：这17组全部是单一 GetPet 数值参数，不进入逗号随机分支。全档发现的4个逗号列表 GetPet 都属于 MESSAGE 段，另行保留，不混入17组任务发宠统计。


## 四个 MESSAGE 类型的逗号列表发宠停点（独立于241个 ACCEPT）

另外发现4个 MESSAGE 段也声明了 DelItem、GetRandItem、GetPet，并在既有 MESSAGE 扣物开窗试验中分别到达 _NPC_EventAddPet。它们不是前述241个 ACCEPT 服务组，不能混入78/76/70/17的计数：

| 原脚本段 | 条件 | DelItem | GetPet 原始候选实例 ID | 对应模板 ID |
|---|---|---:|---|---|
| jaruga/event/oev_ed1#0 | LV>0 & ITEM=2564 | 2564 | 358, 96, 328, 309, 365 | 321, 174, 243, 193, 333 |
| jaruga/event/oev_edb#0 | LV>0 & ITEM=2564 & ENDEV=2 | 2564 | 338, 360, 366, 482, 482, 78 | 271, 323, 334, 175, 175, 144 |
| sainasu/event/oev_edc#0 | LV>0 & ITEM=2587 & ENDEV=17 | 2587 | 48, 94, 350, 482 | 73, 172, 301, 175 |
| sainasu/event/oev_edd#1 | LV>0 & ITEM=2587 | 2587 | 76, 309, 361, 96 | 142, 193, 324, 174 |

四个主输入观察位置是 MESSAGE-DEBITS 回执的 33、34、71、72；同一 oev_edd 段另有一个 with17 对照（位置73）返回普通路径，而非发宠服务停点。更广的 MESSAGE-OPENINGS 样本另在位置489独立选中 oev_ed1#0，输入含物品2564、等级2。四个 MESSAGE 段的条件、原文件 SHA、段 SHA、GetPet 列表和 PET10 模板映射均固定于 research/recovered/STONEAGE-QUEST-MESSAGE-GETPET-SERVICE-STOPS-20270101.json。

这些 MESSAGE-DEBITS 服务停点在最后一次受控扫描前未观察到物品扣除、随机物品申请或其他玩家写入；没有任何一个服务返回或调用后宠物状态。虽然脚本同时声明 DelItem 与 GetRandItem，不得根据字段顺序推断它们已执行，也不得将其视为完成奖励。

原编译 GetPet 逗号候选算法的静态分析显示首候选排除问题；因此上表仅是原始候选表，不是最终可发宠列表。oev_edb 的实例482重复两次，对应模板175也重复两次，必须保留重复位置，不能按唯一 ID 去重。实际抽取结果仍 OPEN。


### 对逗号随机分支的进一步精确化：起始索引不是固定零

进一步逐条检查 0x4abba0 原函数的入口循环和两个分支，修正此前过于简化的解释：

- 入口先以索引 s=0 调用宠物槽读取函数；若该槽非空则递增，直到第一个空槽或检查完5槽。满栏时直接返回0。
- 然后以 strchr 检查第三参数是否含逗号。**无逗号**走直接 atoi 路径；不会进入候选随机选择，也不会调用分隔符 helper。
- **有逗号**才进入列表扫描。扫描 helper 的初始索引是刚才得到的第一个空宠物槽索引 s，随后逐次递增，直到 helper 返回无字段。若 s<=N（N为逗号字段数），计数最终到 N；再减1、调用 rand 取模并加1，最终 helper 请求索引为 1..N-1。所以首项仍被排除。
- 若 s>N，首次 helper 查询已经超出列表，但循环计数仍保留 s；后续随机索引可能超出合法字段范围 0..N-1。这属于源码静态可达的边界缺陷，尚未动态执行确认其具体失败表现。

由此可见，候选选择不是“从全部候选均匀抽取”：至少首候选被排除；并且候选列表短于当前空槽索引时还存在越界风险。17个 ACCEPT 任务发宠组均为单值，不受这一逗号分支缺陷影响。4个 MESSAGE 组使用多候选列表，必须保留此缺陷标记，不把候选集合等同于实际会发放的宠物集合。

对应的 helper 0x407090、atoi 0x55afe0、rand 0x55b030、ENEMY_getEnemyNum 0x46a210、ENEMY_getInt 0x46a100、ENEMY_createPetFromEnemyIndex 0x46d470，均以 PET54 同一原 GMSV 的既有 COFF 符号表/函数调用点作为地址身份锚点；这只是静态符号归属，不是 helper 运行结果。


### 两个原编译调用点的 mode 与返回续接

两个已固定的直接调用点不只是“调用了同一函数”，其第四参数和调用者续接也不同：

- 0x4adb56（调用者符号归属 _NPC_EventAdd）：传入 mode=0。返回非零时跳到 0x4ad3d9 的成功续接；返回0时经过 0x4adb63 转入 0x4ad259 的失败续接。
- 0x4b0d90（调用者符号归属 _NPC_AcceptDel）：传入 mode=1。返回非零时继续 0x4b0d9d；返回0时跳到 0x4b1587 的失败续接。

这与函数体中第四参数控制的额外事件标志分支相互对应。两条路径分别属于不同的原编译调用上下文，不能把一个调用点的后续状态外推给另一个调用点。当前仍没有原程序动态执行或真实 service return 观察；以上仅为调用参数和机器码控制流的静态事实。


### mode=0 调用路径：GetPet 成功续接后才进入 DelItem 字段

原编译 _NPC_EventAdd 调用点 0x4adb56 的非零返回目标为 0x4ad3d9。该位置后续解析调用位于 0x4ad3fe，传入的原只读字符串地址 0x59e041 经同一 .rdata 段解码为字面量 DelItem；再往后 0x4ad6a6 设置下一字段查找，传入 0x59e056，对应字面量 GetRandItem。因此 mode=0 路径的静态字段顺序是：

1. 调用 NPC_EventAddPet；
2. 检查返回值；
3. 只有非零返回进入成功续接；
4. 后续读取 DelItem 字段；再后续读取 GetRandItem 字段。

这与后代源码 NPC_EventAdd 的顺序一致，但原编译路径本身已经给出该字段顺序证据。它仍不证明 DelItem 或 GetRandItem 的实际服务调用、条件、数量、执行成功、背包写入或事务原子性；也不能自动套用到 mode=1 的 _NPC_AcceptDel 调用点。尤其对四个 MESSAGE 多候选发宠段，当前尚未把每个段与两个调用点中的哪一个做唯一绑定。


### 两个原编译调用点的 mode 参数不同

原 GMSV 的两个直接调用点并非相同调用契约：
- 0x4adb56 设置第四参数 mode=0；函数成功路径进入 0x42dcf0 的额外事件标志写入分支。
- 0x4b0d90 设置第四参数 mode=1；函数成功路径跳过该事件标志写入分支，直接返回成功值。

这解释了为什么不能把“GetPet服务返回成功”直接等同于“任务完成”：是否由该函数本身写事件完成标志，受调用者 mode 参数控制。后续源码的 mode==0 / CHAR_ENDEVENT 分支与原指令结构相容，但仍不等于服务返回或任务完成已经实测。

独立 MESSAGE-OPENINGS 样本 index489 保存的错误边界明确为“unsupported call _NPC_EventAddPet at 4abba0, caller 4b0d95”，对应调用点 0x4b0d90、mode=1，因此该样本的 GetPet 函数成功路径会跳过自身事件标志写入。四个 MESSAGE-DEBITS 主停点仅保存服务名称和停点，没有逐条保存 caller 地址；不能把该 mode 结论外推给全部四组。17个 ACCEPT 组也继续保持无服务返回、无后态、无任务完成证据。


### 四个 MESSAGE 列表的有效索引边界

把原编译逗号分支的首项排除规则应用到这四组原始候选列表，得到以下**可被算法索引到的候选位置**（不代表随机结果）：

| 原脚本段 | 原始候选数 | 首项排除后的可索引实例 ID |
|---|---:|---|
| jaruga/event/oev_ed1#0 | 5 | 96, 328, 309, 365 |
| jaruga/event/oev_edb#0 | 6 | 360, 366, 482, 482, 78 |
| sainasu/event/oev_edc#0 | 4 | 94, 350, 482 |
| sainasu/event/oev_edd#1 | 4 | 309, 361, 96 |

四组候选列表最短长度为4；角色最多有5个宠物槽，因此第一个空槽索引 s 最大为4。按原编译扫描规则，s>N 才会出现随机索引越界；本组 N 均大于等于4，故**这四个 MESSAGE 列表不会触发该越界边界**。首项排除仍然存在，重复项也继续保留（oev_edb 的实例482出现两次）。实际随机数、选中项、创建结果及发放均未观察。


本轮四个 PE 段 SHA 的独立资格来源是既有 [WORLD37 R2A 静态收据](../../research/recovered/STONEAGE-STAGE-A-WORLD37-R2A-ORIGINAL-COMPILED-CAPTURE-TAIL-STATIC-R1.json)，Git blob 1c375275ad814472de2b93182cd7bb56ffc7483d。新增 GetPet 收据和 CI 测试逐段比较 .text/.data/.rdata/.idata 四个 SHA 与该收据一致；这只资格化这些完整文件内容段，不资格化本轮部分解压得到的完整 EXE 成员。


## 本阶段验收边界与续接工作包

### 已完成的静态证据

- 241个 ACCEPT 服务停点已与原脚本段、操作数和既有63组原编译停点试验交叉绑定；分项为 DelPet 78、GetRandItem 76、NpcWarp 70、GetPet 17。既有63组试验中，GetPet 17、GetRandItem 34、PetLvCheck 12；服务返回仍为0。
- 全 NPC ZIP 的43个 GetPet 数值字面量全部映射到 PET10 enemy 实例表及 enemybase 模板表；当前17个 ACCEPT GetPet 停点都是单值。
- 另有4个 MESSAGE GetPet 多候选服务停点，独立于241个 ACCEPT 统计；候选表、PET10逐行SHA映射、MESSAGE-DEBITS观察位置及 MESSAGE-OPENINGS 独立样本均已固定。四组候选列表的首项会被原编译逗号分支排除；四组长度为5/6/4/4，均不会触发 s>N 越界边界。
- 原 GMSV GetPet 函数体在四个完整 PE 文件内容段上静态复核：1,104字节、307条指令、33个直接调用、19个分支；helper、两个调用点、mode参数和返回续接均有固定摘要。
- 原编译 mode=0 调用路径确认 GetPet 成功续接后才读取 DelItem，随后读取 GetRandItem；字段解析顺序不等于操作成功或实际写入。

### 尚未通过的门禁

- 完整 GMSV 成员本轮仍未取得 CRC/SHA 合格副本；仅四个 PE 文件内容段与此前独立合格原件逐段 SHA 一致。因此当前是**文件段限定静态证据**，不宣称完整 EXE 合格或原函数已运行。
- 四个 MESSAGE 服务停点尚未唯一绑定 mode=0 的 _NPC_EventAdd 或 mode=1 的 _NPC_AcceptDel；不能把 mode=0 的 DelItem/GetRandItem 后续顺序外推到全部 MESSAGE 组。
- 没有服务返回、实际宠物创建/入栏、道具扣除/增加、任务完成或事务回滚的原程序观察。
- PR #1599 的 GitHub Actions 当前持续处于 queued；在所有必需检查成功前不合并、不将其报告为主线已验收。

### 下一工作包

1. 先将4个 MESSAGE 停点逐一与原编译调用者上下文绑定；若无法从现有文件段与事件分派链唯一绑定，明确保持 OPEN，不猜测。
2. 继续对照同一 GMSV 的 _NPC_RandItemGet 与 _NPC_EventWarpNpc 原编译函数，先恢复符号/函数边界，再按同样标准做参数、调用点、返回路径静态审计；不以后代源码代替原编译证据。
3. 只有重新取得完整 CRC/SHA 合格 GMSV 和隔离 x86 回放环境后，才设计受控测试；任何动态实验只使用一次性合成状态，不接触真实玩家存档。


## 后续公开源码对 RandItem 与 NpcWarp 的语义对照（非原编译证明）

固定对照源码：gavinlinasd/StoneAge，commit 1f90cb6cb57c1df70f39cde77a5a8ccd98b66c56，gmsv/src/npc/npc_exchangeman.c。对应函数为 NPC_EventWarpNpc（L228–279）与 NPC_RandItemGet（L2890–2949）。本节仅描述该后续源码快照，不声称它与本项目保存的 mixed25 GMSV 是同一构建。

### NPC_RandItemGet

后续源码以 GetRandItem 候选数 rand_j 为参数：N=0 返回失败；否则计算 rand()%N，结果为0时改为N，再按一基索引读取候选 ID。随后创建道具、尝试加入玩家背包；加入失败时销毁刚创建的道具并返回失败，成功后记录日志、通知客户端并返回成功。

这与 GetPet 的逗号候选分支不同：GetPet 的一基随机索引实际排除了首项；RandItem 的后续源码分支把0映射为N，候选索引覆盖1..N。不能把 GetPet 的首项排除错误泛化到 GetRandItem。rand()%N 仍可能存在取模偏差，源码本身没有证明严格概率均匀。后续源码的“加入失败后销毁临时道具”也不能当作原 mixed25 已验证回滚。

### NPC_EventWarpNpc

后续源码先读取 NPC 自身的 CHAR_WORK_EVENTWARP 计数器，再按 floor.x.y 解析候选点。它从计数器指定的候选项开始，遇到第一个可解析点后，把递增后的计数器写回 **meindex**，并调用 CHAR_warpToSpecificPoint(meindex,floor,x,y)。

因此在这份源码中，NpcWarp 的移动对象是 **NPC（meindex）**，不是玩家 talker；候选点按计数器顺序轮转，不是随机抽取。此前将70组归类为泛称“传送服务”过于宽泛，现将其研究解释收敛为“NPC位置变更候选”，但仍保留版本限定：必须由原 mixed25 编译函数或原运行后态确认后，才能把此语义应用到70组任务。

### 当前下一步

1. 为70组 NpcWarp 参数建立 floor、x、y 的字面值清单和地图 DAT 来源核对；只证明坐标对应地图格，不推断 NPC 实际移动。
2. 继续寻找原 GMSV 的 RandItem 与 EventWarpNpc 函数边界/COFF 符号锚点；没有完整原程序或可用符号表时不伪造地址。
3. 将四个 MESSAGE GetPet 停点的 mode/caller 绑定继续保留为 OPEN，不以这份后续源码补齐原编译调用关系。


### 与既有 QUEST21 / EVENT40 NpcWarp 研究的去重与交叉约束

本轮检索发现仓库已有两个相关先例，故不重复建立“NpcWarp 等于玩家传送门”的解释：

- tools/stoneage_quest_request_ruri_gate.py 已将 QUEST21 的9个 NpcWarp 坐标按原 NPC 脚本、CREATE、参数文件逐字节绑定；其中 floor=200，9次出现、8个不同点，[200,115,1011] 重复两次，目标 [200,158,1005] 位于列表末尾。报告明确 destination=None、transfer_executed=False、actor_moved=False、weighting_verified=False。
- tools/stoneage_map_world_event40_access.py 的 controls() 明确把 NpcWarp 坐标作为“未选择的候选”，不视为玩家传送门；它只做地图可达性和任务路径分析，不调用服务、不模拟 NPC/玩家搬动。

这两项旧工作支持本轮的保守边界：NpcWarp 字面坐标可用于候选地图位置研究，但不能直接转换成玩家 Portal/传送边。后续公开 NPC_EventWarpNpc 源码把移动对象写为 meindex，进一步支持“NPC 自身位置变更”的候选解释；但其与 mixed25 原编译版本是否同构仍未证明。70组 ACCEPT NpcWarp 的原编译函数返回和 NPC 实际位置变化仍保持 OPEN。


### 70组 NpcWarp 坐标库存的机器验收

交叉索引的 CI 回执现额外输出70组 NpcWarp 中可按 floor.x.y 解析的候选点出现次数及唯一 floor ID 集合。回归测试逐项检查三元坐标为非负整数，并强制所有行的 player_destination_verified、npc_position_effect_verified、task_completion 维持 false。此步骤只建立可供后续地图 DAT 核对的候选清单，不创建玩家传送图、不证明 NPC 已移动，也不证明候选地图点可达。


### 70组 NpcWarp 与既有69组 transfer-prefix 试验的精确联接

仓库既有 QUEST transfer 工作包已对69组 NpcWarp ACCEPT 执行过“到服务调用前”为止的隔离输入试验，包含普通、工厂失败、背包插入失败三类前缀观察；其回执明确没有服务返回、目的地观察或玩家写入。本轮交叉索引新增按 (script, ordinal, group) 与段 SHA 的唯一联接：将这69组回连到当前70组 NpcWarp 服务停点，剩余组单独列为未匹配，不强行并入既有试验。CI 输出重合数与未匹配组键，并要求既有69组全部是70组的子集。

该联接只证明服务调用前的相同输入/扣物前缀证据可以归属于对应脚本段；三类失败控制不是原服务真实失败返回，普通前缀也不包含 NPC 位置变化。未匹配组保留 OPEN，不能借用邻近组的试验结果。


按既有交付服务分层表，70个 WarpNpc 停点由69个无编号普通条件组和1个正编号条件组构成；既有 transfer-prefix 工作包的69组恰对应普通条件子集。当前交叉工具已将这一结构写入验收：69组必须逐段SHA重合，唯一剩余组必须具有非负 EventNo，不能把该正编号组强塞入旧普通条件实验。


### 原始 NPC ZIP 的76段完整清点与唯一正编号组定位

重新从私人 NPC ZIP（995,176 B，SHA-256 c35ed126…ab2f，2,205/2,205 CRC通过）逐文件扫描所有 NpcWarp 字段，并按 EventEnd 切分原事件段，得到76段，全部 TYPE=ACCEPT；其中75段 EventNo=-1，唯一正编号段为 EventNo=45。76段共477个坐标出现位置、109个不同三元坐标，涉及25个 floor ID。完整派生行集合摘要 SHA-256 为 58c5fbb2284af209448495ff7ba52721a993a32185542732a515b6654fc660e2。

唯一正编号段已定位为 npc/extra/event/hougyoku#0，条件摘要、原文件 SHA、原始段 SHA、NpcWarp 参数 SHA 和4个坐标均写入机器收据。当前70个服务停点与既有69个普通传送前缀试验的交叉测试进一步要求：69个旧组全部重合，唯一未匹配组必须是此 EventNo=45 段。按分母关系，76个原始声明中剩余6个 EventNo=-1 段没有进入70个已确认服务停点；它们仍保留在原始声明清点中，不冒充实际服务调用。

机器收据：research/recovered/STONEAGE-QUEST-NPCWARP-ORIGINAL-DECLARATION-CENSUS-20270101.json。该收据只发布数值坐标及摘要，不发布原始对白/完整脚本。所有坐标仍是 NPC Warp 候选，不是玩家传送点，也不证明 NPC 已经移动。


### NpcWarp 候选楼层与原客户端 DAT 源目录的交叉核对

将25个候选 floor ID 与原始混合25客户端 DAT/MAP 来源清单（manifest Git blob 03675ee98d391f9ef0246315b2426f2a8b721fd3）逐 ID 对照，21个 floor ID 找到精确 DAT 原件记录及 SHA/尺寸/几何，4个未找到同号 DAT。未匹配项为200、500、6000、7777；其中6000仅找到同号 MAP 文件（21,536 B，SHA-256 37361c4b…b6530f），没有同号 DAT。其余三个在该 manifest 中既无同号 DAT 也无同号 MAP。

这只是“候选 floor ID → 同号客户端 DAT/MAP 文件”来源核对。尚未逐点检查 x/y 是否落在 DAT 几何范围内，也没有对地形、碰撞、可走性、服务端 mapset 或地图运行时身份作结论。尤其同号 MAP 存在不等于同号 DAT 地图格可解析。四个未闭合楼层不得补造地图或按相邻编号推断。


在21个有同号 DAT 的 floor 上，对全部候选坐标做了纯几何范围检查：451个坐标出现位置中451个满足 0≤x<width、0≤y<height，越界0。另26个坐标属于4个未闭合 floor（200:20、500:0、6000:1、7777:5），不能进行 DAT 几何检查。这个结果只证明坐标数值没有超出已匹配 DAT 的矩形边界；不证明格子可走、无碰撞、无动态占用或 NPC Warp 服务会成功。


## GetRandItem 候选 ID 与配置选中原 itemset 表的静态交叉核对

本轮从原 NPC ZIP 中逐段扫描 GetRandItem 字段：55个源事件段（51 ACCEPT、4 MESSAGE），共1040个数值候选位置、369个不同 item ID。按原 setup.cf 的四个 itemset selector 均指向 data/itemset.txt，逐一联接同一混合25保存包的原 itemset.txt 94列目录：1040/1040 个数值候选均找到对应原表记录，未匹配0。对应原 itemset.txt 为3,392,473 B、SHA-256 a415e78f…6688；候选ID集合和逐行源摘要分别固定在机器收据。

其中 npc/quiz/equiz_03#0 有一个空逗号字段，保留为 malformed/unresolved，不伪造 item ID；除此之外没有非数字候选。这个结果把 GetRandItem 的原始数值候选与配置选中的物品主表接起来，但不证明任何一次随机选中、ITEM_makeItemAndRegist 成功、背包加入或玩家获得物品。55个源事件段与76个服务停点组也尚未逐组完成精确连接；不把1040个候选出现位置当作76次奖励。

机器收据：research/recovered/STONEAGE-QUEST-GETRANDITEM-ITEMSET-JOIN-20270101.json。该收据只公开候选数量、哈希和异常位置，不公开原物品名称、完整94列或图像。


物品表映射的证据层级也已明确：本轮重新 CRC 核验了私人 ITEM01 ZIP（838/838 成员），并读取其中32,057,594 B 的 private-full-catalog.json（SHA-256 0438c4fc…2e60）；原 itemset.txt 完整成员 SHA 与 setup.cf 选择关系沿用先前 ITEM05 已接受的原 RAR 成员收据，本轮没有重新从361MB父 RAR 提取 itemset.txt 原始字节。因此这轮是“新读 NPC ZIP + 新读已验私有目录 + 既有原 itemset 成员身份 pin”的交叉核对，不冒称本轮重新抽取原 itemset 成员。


### 76个 GetRandItem 服务停点与原始声明的部分绑定及缺口（2027-01-02复验）

GetRandItem 的完整原始声明普查仍为55段（51 ACCEPT、4 MESSAGE），合计1,040个数值候选位置；与原始 itemset.txt 的1040/1040静态表项关联保持不变。但把241服务停点中的76个 GetRandItem 组逐组回连到原始段后，实际只覆盖**39个唯一 ACCEPT 段、859个候选位置**。另有**12个 ACCEPT 源段、141个候选位置**未出现在当前241服务停点集合中；4个 MESSAGE 段、40个候选位置也不属于这241个ACCEPT服务组。此前“76组全部覆盖51个ACCEPT源段、1,000个候选位置”的强制假设不成立，现已改为明确记录这12段未链接缺口和4段MESSAGE范围外材料，不再强行匹配。

每个已链接服务组仍严格匹配原脚本路径、段序、TYPE、EventNo、条件SHA与原始参数SHA；其候选ID均已连接到setup.cf选中的itemset.txt。**39段已链接不代表12段未链接被删除或没有服务调用**，而是现有241停点证据尚未覆盖这些源段；它们保留为OPEN，后续需补充停点或证明其不属于该服务集合。

这一联接不会把1,000个候选位置解释为1,000次奖励，也不会把同一段内的多个条件组当成不同候选列表。唯一空字段异常仍固定在 npc/quiz/equiz_03#0，保持 UNPARSED，不被数字化。


另对同一451个已匹配 DAT 的坐标采用一基范围 1≤x≤width、1≤y≤height 复核，结果同样是451/451在界内、越界0。因此该结论不依赖将客户端坐标误读为零基或一基；但仍只限矩形边界，不包含地形可走性或碰撞判断。


路径联接统一使用任务目录的规范化相对路径（去掉 NPC ZIP 根目录前缀 npc/）；机器收据同时保留 source_zip_path_prefix，异常示例的 ZIP 原路径 npc/quiz/equiz_03 对应目录键 quiz/equiz_03。NpcWarp 正编号段同理：ZIP 原路径 npc/extra/event/hougyoku，目录键 extra/event/hougyoku。所有逐段联接仍以脚本文件 SHA、段序、条件摘要和参数摘要为准，不按文件名近似匹配。


### 四个 MESSAGE 发宠段的原字段行边界（本轮重新读取原件）

本轮从私人 NPC ZIP 重新读取四份原脚本，整包 995,176 B / SHA-256 `c35ed12638f5ff1eb7e076d8989010b083fe529db5543d50bfc52a179f3eab2f`，2,205/2,205 成员 CRC 全通过。四份脚本的完整 SHA 与现有收据一致；未将原对白写入公开文件。

前三段（`oev_ed1#0`、`oev_edb#0`、`oev_edc#0`）各自有独立的 `NomalWindowMsg → ItemFullMsg → PetFullMsg → DelItem → GetRandItem → GetPet` 字段行。第四段 `sainasu/event/oev_edd#1` 不同：独立字段顺序为 `NomalWindowMsg → ItemFullMsg → DelItem → GetRandItem → GetPet`；字面 `PetFullMsg:` 出现在第24物理行的 `ItemFullMsg` 同一行内，不是独立字段行。该行仅公开 159 字节长度及 SHA-256 `f5e662d1b7247bbbd7111b17c730f3cbe98d279773158319d66e24b2c6a13e54`，不公开原文。

因此不能把第四段的宠物满提示当作独立的 `PetFullMsg` 字段或独立失败分支；也不能据字段字面断言运行时会解析该内嵌文本。四段仍各自止于 `_NPC_EventAddPet`，没有服务返回、玩家写入或任务完成证据。字段行身份和内嵌异常已加入机器收据及回归测试。


### O70 四村委托的 23 个 DelPet 字段补充

241 组停点交叉时，发现旧 QUEST08–31 详细事件报告没有覆盖 `extra/event/M_1000#0`；冻结原目录仍有该段的准确脚本 SHA、段序、条件摘要和 `DelPet` 操作声明。不能因此把它当作缺失或删除的任务段。

本轮接入既有 O70 原始来源报告 `STONEAGE-STAGE-A-OFFLINE-WORLD-CONTENT-27-PET-HANDOVER-QUEST-BRANCHES-R1.json`（Git blob `0a058e859d08c2a3ee72933193e2983cdf7fec4e`），按原脚本 SHA、TYPE 物理行、条件字面及 DelPet 物理行 SHA，回连四村 `M_1000/M_2000/M_3000/M_4000` 的 23 个 DelPet 分支。只有在原详细报告未覆盖时才补入；若已有报告覆盖，则逐字比较条件与 DelPet 操作数字面，不覆盖旧证据。

其中 `M_1000#0` 的原条件摘要为 `3ac0df01b7e4227546ac087dcc9b51a76b3dcd0f2829afde21091f87320ca10c`，原 DelPet 字段行 SHA 为 `c9331f9bf7b869513913bc576e85464e534a8af81d5e19986777f46c910a8c1b`。它的条件与扣宠字段均保留两个 PET 选择项及原数量，不推断宠物是否实际删除、服务是否返回或玩家存档是否变化。

该补充只解决原来源详细字段缺口，不提升后续源码语义或运行结果；O70 原报告的版本、部署与执行限制继续有效。


### Hougyoku EventNo 45 的独立原始 WarpNpc 参数补充

交叉索引下一次失败定位到唯一正编号 WarpNpc 段：`extra/event/hougyoku#0`。旧 QUEST08–31 详细报告未覆盖该段，但它已有独立原件研究，不能用邻近普通 EventNo=-1 段替代。

本轮接入 `STONEAGE-INTEGRATION64-HOUGYOKU-SIX-ITEMS-ORIGINAL-SOURCE-R1.json`（Git blob `e30d42ef610f76b427777318bdc41261e663f7a7`），按原 NPC ZIP SHA、脚本 SHA、TYPE 物理行、EventNo、EVENT 条件摘要和每条操作字段物理行 SHA 回连原段。该段为 ACCEPT / EventNo 45；NpcWarp 原字段在第14行，行 SHA `36deac718930bbdd9d1a82ada81999ff4ea5317906e134838af46d0cf400446f`。其四个数值三元组仅保留为原始 NPC Warp 参数候选，不解释为玩家传送点或已执行目的地。

补充与原始声明清点的正编号段一致：脚本 `extra/event/hougyoku`，段序0，原文件 SHA `fbc23c845a63a4fd126f5f0b8aefd85802210950db5818d2f56ab4588aa22888`，条件 SHA `a49ef21363f1bc8d22bd3dfdf63120c20fca59f87cc1ae44d1be8ea0eabb240c`。本补充只解决来源参数索引，不证明服务返回、NPC移动、玩家移动、地图到达或任务标记变化；Hougyoku 原研究中部署与实际执行限制继续有效。


### 2027-01-02｜全量 CI 暴露的剩余原始段缺口

本轮在修正 Hougyoku 收据顶层字段名后，QUEST 专项 CI 实际运行 62 秒并失败。失败不是 241 组总数变化，而是来源索引尚未覆盖的详细段：诊断列出 **77 个原始 TYPE 段，分布在 32 个脚本文件**，对应 100 个服务目标组（同一段可能有多个条件组）。不得将此前 O70 的 23 个 DelPet 分支或 Hougyoku Event45 的单段补充误认为已覆盖全部缺口。

缺口按原始脚本家族归类：
- Marju：11 段，主要为 GetRandItem；
- Giiru：50 段，包含 ev28 发宠、nev1_5 随机发物及 sink01/sink044 系列/sink055 系列/sink06；
- Jaruga：2 段；
- Poru：5 段；
- Quiz：5 段；
- Sainasu：4 段。

本轮重新读取私人 NPC ZIP（995,176 B，SHA-256 `c35ed12638f5ff1eb7e076d8989010b083fe529db5543d50bfc52a179f3eab2f`），2,205 个成员 CRC 全通过；对上述 32 个脚本已在隔离环境解析出 77 段的 TYPE/EventNo/EVENT、对应服务操作字段和物理行位置。仅提取数字操作字段，不输出对白或私有文本。原件解析结果尚未发布为机器收据，尚未接入交叉索引；当前 CI 因此仍为失败状态，不能宣称 241 组已通过。

下一步必须将该 77 段派生结果做成可复核的数值收据，按原脚本 SHA、段序、TYPE/EventNo 行、条件 SHA、规范化段 SHA 和目标操作字段逐一对照冻结目录，再补入 100 个服务组；任何字段或哈希不一致都保留 OPEN，不放宽覆盖门禁。当前失败运行：`53167823598`；失败 job：`164642795491`。


### 2027-01-02｜77 段私人原件的独立复算结果（本地验证，尚未并入 CI）

对已授权的私人 NPC ZIP 重新逐字节读取，归档身份为 995,176 B、SHA-256 `c35ed12638f5ff1eb7e076d8989010b083fe529db5543d50bfc52a179f3eab2f`，2,205 个成员全部 CRC 通过。针对前述 32 个脚本的 77 个缺口段，独立重新计算：
- 每个脚本的完整原始字节数、SHA-256、CRC32；
- 每段 EventNo/TYPE 起点、EVENT 条件、精确 EventEnd 边界；
- 每段规范化 CP950 解码后 UTF-8 SHA-256；
- 每条操作数值及其物理行 SHA-256。

复算结果 **77/77 段全部一致，0 项身份/条件/段摘要/操作数/行摘要差异**。这次复算是针对原始 ZIP 的本地证据核验，不等于已与冻结目录逐段合并，也不等于 CI 已通过。操作出现次数（按原始 77 段汇总）：DelItem 73、GetItem 47、GetRandItem 25、NpcWarp 52、GetPet 10、DelPet 4、EndSetFlg 12；这些是命令出现次数，不是服务目标组数量。

本地派生数值收据 SHA-256：`188c317ba2d671731862d06545ca77e1c1a6abbba1300081f3f5c950cd10c234`。收据仅包含脚本路径、来源摘要、行号、数值操作数和哈希，不含对白、任务文本或私有原页。当前仓库尚未保存这份完整收据，故不能将本地复算冒称为远端可重现验收。下一步仍是将这 77 段作为可复核机器收据安全写入研究目录，再逐段与冻结目录交叉匹配，最后运行 241 组门禁。


### 2027-01-02｜77 段数值收据已提交并接入交叉索引（等待 CI）

本地复算的 77 段详细数值证据现已保存至 `research/recovered/STONEAGE-QUEST-SERVICE-OPERAND-ORIGINAL-SOURCE-REPLAY-20270102-R1.lzma.b64`，Git blob `7bae275df3aaadd800e56f27e3abc755b007a220`。它是 LZMA 压缩、Base64 编码的紧凑 JSON；解压后 SHA-256 为 `6953fcf072a944bfe622de2ca1b604d5d38116cc36e013d64cc3db0b90646c83`。不含私有对白或题目文字，只保留 32 个脚本的原始文件摘要、77 个段的条件/段摘要、服务操作数值、物理行号和行摘要。

`stoneage_quest_service_operand_crosswalk.py` 已新增严格加载器：固定压缩文件 Git blob 与解压摘要；核验原 NPC ZIP 身份、32 个脚本 SHA；逐段按脚本路径/段序与冻结目录核对 TYPE=ACCEPT、EventEnd、条件 SHA、规范化段 SHA；逐操作核验服务命令种类、数量、顺序和行摘要格式。77 段覆盖只作为补充来源，不放宽原始 241 组的任何缺口或来源身份门禁。测试新增 77 段完整覆盖断言。

本轮还新增 2753 首次发放的独立数值收据和测试，明确魁司 Event44 REQUEST 的 `GetItem:2753` 首次发放路径，与伊那多 Event44 接取和 Event47 补领分支分开。该静态发现不等于实际运行发放。

**验收状态仍为待定。** GitHub Actions 目前仍有排队运行，尚未启动本轮 241 组专项 job；没有把本地复算或源码静态一致性写成 CI 通过。当前 PR #1599 head 为 `175f49b260ca7ca0dfe7946e3ebb6700f25b5c4a`，保持 OPEN，不合并。



### 2027-01-03｜241组停点原操作数交叉索引最终验收（PR #1610）

PR基线 e2469ee34629e0bbe3e1d37c8082c2299510e1c0，最终head cd7ead4a341f68cf187eb393aa05412238fe9d8。精确HEAD的来源交叉索引CI、观察多重性CI、治理、PET写权限及O11/O12检查全部success。

- 241组全部唯一并精确回连：78 DelPet队伍检查、76 GetRandItem、70 NpcWarp、17 GetPet。
- 来源目录覆盖295份脚本、1,349段；detail索引新增O70 23段、Hougyoku 1段、原始源回放77段，分别逐字段/哈希验证。
- 76个随机物品停点连接39个ACCEPT段、859个候选操作数。另12个ACCEPT段和4个MESSAGE段不属于241组已观察停点。原55段行计数1,053与既有汇总1,040差13，保留为OPEN数据质量差异，不推定原因。选中itemset原表SHA a415e78f9aab2e5ea5ca92ecb7430253f7be1ba7c876d6b0bb6d067b1b466688。
- 观察多重性：241组/246条引用，236组单观察、5组双观察；重复source组0、重复trace组0。观察引用不等于独立实验。
- 机器回执artifact quest-service-crosswalk-36381ff22d602544b56d201c40e3d0677d32cc07（55,669B）：operand rows SHA b7ff8900d936334bd694da10ddf68b9feaab44e66422fb7b44100a570f0e73c0；observation receipt SHA 6329f353b86004d530c543ab21d38e05140da81920f761ac240b746f79a9e3de。

严格边界：本阶段只接受来源与观察索引；service_returns、destinations、player_writes、completed_tasks均为0。没有完整游戏运行、没有玩家存档读写，不证明任务完成；也不把混合25社区保存载体提升为大陆1.82官方部署。
