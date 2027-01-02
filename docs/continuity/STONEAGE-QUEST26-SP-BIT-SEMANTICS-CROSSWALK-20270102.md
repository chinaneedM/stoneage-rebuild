# QUEST26｜SP条件位索引与双站受控输入交叉核验（2027-01-02）

## 目的与来源分层

本补充只回答一个有限问题：QUEST26两份原脚本中的 `SP=0/1/2/3` 是按普通数值比较，还是可与保存点位索引作一致性对照。

必须分开三层来源：

1. **当前任务脚本层**：`STONEAGE-QUEST26-SHELL-FLOWER-FLAG2-SOURCE-R1.json` Git blob `c106547ab9228c9505d84f69d8198743a6c2c17c`，保存载体为后期 mixed25。原脚本只提供条件字面，不单独证明解释器执行语义。
2. **固定后期 ExChangeMan 条件核层**：`STONEAGE-EXCHANGEMAN-CONDITION-CORE-R1.md` Git blob `01f52554813b8c702e31b5b53c97266c5ab2e0af`，其依据为三个固定后期源码提交；配套模型 `tools/stoneage_exchangeman_condition_model.py` blob `4479740184627fd31c7d474c58b73b3269f91ab7` 与测试 blob `274cbafae1f92bf67efd3583a63c1a83fdc77a6d`。该层说明这些固定后期实现中 `SP=N` 检查保存点位 N 是否存在，`SP!=N` 检查其不存在。它不是当前 mixed25 原部署身份认证。
3. **双站受控输入层**：`tools/stoneage_quest_two_station_evidence.py` blob `c5fa8c8f4ed365b0f817653f9b51a12a553ca8a4` 与测试 blob `e796250420851a05c0ce549c4748f5445cab45cd`。其回执将受控角色字段30的整数拆成四个低位，并验证两个空物品栏输入样例；测试明确 `flag_reads_verified=False`、`gameplay_verified=False`、`empty_readback=False`。它是受控夹具，不是真实玩家出生或原生实机事务。

## 原脚本条件与固定后期位索引语义

QUEST26两侧原条件如下：

| 脚本 | REQUEST 原条件 | CLEAN 原条件 |
|---|---|---|
| `event02_1` | `LV>0&SP=1,LV>0&SP=2` | `ENDEV=2&ITEM!=2414&SP=0,ENDEV=2&ITEM!=2414&SP=3` |
| `event02_2` | `LV>0&SP=0,LV>0&SP=3` | `ENDEV=2&ITEM!=2415&SP=1,ENDEV=2&ITEM!=2415&SP=2` |

在固定后期条件核的解释下，SP操作数是**位索引**，不是要与整个字段作普通整数相等比较。因此：

- `event02_1` REQUEST检查位1或位2；其 CLEAN 检查互补的位0或位3。
- `event02_2` REQUEST检查位0或位3；其 CLEAN 检查互补的位1或位2。
- 两组REQUEST位索引在低四位上构成互补分组；两组CLEAN恰好分别使用对侧REQUEST的位索引。

这说明脚本分组在固定后期解释器语义下具有明确的位索引结构，但不能直接证明 mixed25 原部署采用同一条件处理器。

## 双站受控输入的交叉一致性

既有受控输入回执给出两条空物品栏夹具：

| 夹具 | 起始记录 | field30 原始夹具值 | 对应测试位索引 | 来源站点→目标站点 | 发出→返回物品 |
|---|---|---:|---:|---|---|
| 1 | `[1006,15,22]` | 1 | SP=0（掩码1） | 22→21（1000→2000） | 2415→2414 |
| 2 | `[2006,20,16]` | 2 | SP=1（掩码2） | 21→22（2000→1000） | 2414→2415 |

两条夹具均与对应REQUEST首个SP分支在位索引层面一致：field30=1含位0，field30=2含位1。它们也与原脚本两侧物品发放/回收方向一致。

但此交叉一致性只表示**来源脚本、固定后期位索引语义和受控夹具相互吻合**。它不证明 field30 在当前原部署中必然就是保存点位掩码，也不证明这些起始状态由真实玩家获得，更不证明原服务端实际读取了该字段。

## 新增可复算工具与验收

已扩展 `tools/stoneage_quest_reciprocal_request_accept_source_structure.py`，新增 `sp_bit_crosswalk`，固定引用条件核文档/模型/测试 Git blob、双站受控输入工具/测试 Git blob，并逐项核对两条夹具、四组SP原条件及负证边界。对应回归新增于 `tests/test_stoneage_quest_reciprocal_request_accept_source_structure.py`。

报告不更改 QUEST26 原脚本、物品行、来源身份或任务状态。不得把后期解释器对照升级为初代 JSS1999、台湾1.0、大陆1.82 或当前 mixed25 原服务器的同构建证明。

## 明确保留的未证事项

- field30 在当前原部署中是否为保存点位位掩码：未证。
- 当前 mixed25 服务端是否使用与三个固定后期源码相同的 ExChangeMan 条件处理器：未证。
- 两个NPC是否对应真实互相交接的两名玩家、同一角色可否访问两侧、原服务端如何选中分支：未证。
- 原生事件标志读写、物品转移、清旗标、存档持久化及任务完成：未证。
- 台湾1.0/JSS1999/大陆1.82是否存在同一任务与同一规则：未证。

本补充只增加**版本隔离的位索引解释与受控输入交叉一致性**，不提升任务完成度或整体复原百分比。


## 旗标变更层的后续源码对照

同一组三个固定后期源码提交另有独立的 ExChangeMan Mutation Core（文档 Git blob `8e8d8603dec903cc81ad256dfbdbb7495e1fdd88`，模型 blob `205924bd24db6e642cc74abb1f68dfcb62e5f6e9`，测试 blob `99011d38d12a07093e269a33110e79666af2c6ea`）。该层将两种指令分开：

- `EndSetFlg`：当当前事件编号不是 -1 时，先通过 `NPC_NowEventSetFlgCls` 切换当前 NOWEVENT 位；随后对每个参数调用 `NPC_EventSetFlg` 设置 ENDEVENT 位。
- `CleanFlg`：通过 `NPC_NowEndEventSetFlgCls`，对每个参数有条件地清除 NOWEVENT 与 ENDEVENT 中对应位。它与 blind XOR toggle 不同。

这使原脚本存在一条可检验的静态对应：

- QUEST26 两侧 ACCEPT 的条件分别要求 `NOWEV=2`，事件编号都是2，且都写 `EndSetFlg:2`。在固定后期实现中，若NOWEVENT2在调用前确实存在，EndSetFlg2会将其切换掉并设置ENDEVENT2。
- 两侧 CLEAN 的条件均要求 `ENDEV=2`，事件编号为-1，且写 `CleanFlg:2`。在固定后期实现中，CleanFlg2会清除两个标志域中的位2（若存在）。
- QUEST13 event7 ACCEPT 条件要求 `NOWEV=7`，事件编号7且写 `EndSetFlg:7`；event8 REQUEST 随后读取 `ENDEV=7`。固定后期模型中的EndSetFlg7会切换NOWEVENT7并设置ENDEVENT7，因而与event8读取ENDEV7形成一致的静态规则解释。event8 ACCEPT同理写EndSetFlg8。

工具现在调用固定后期变更模型进行**合成状态转换**，并将其与两份任务报告的原始事件编号、条件和命令逐项核对。合成转换只是模型回归，不是原游戏运行记录。

仍然不能据此断言当前 mixed25 原部署一定使用相同实现；也没有真实观察到接受前NOWEVENT状态、接受后ENDEVENT持久化、清理是否被触发或任务是否完成。尤其 `EndSetFlg` 与 `ENDEV` 是不同命令/字段，只有在固定后期实现中可由两个独立 helper 的共同操作关系解释，不能把二者概念合并。


## 同一保存GMSV载体的原生位检查补证

又发现并复核了一个更直接的载体级证据：双站受控输入并非只靠后期源码模型推算。既有 `tools/stoneage_quest_request_two_birth.py` 在**同一份已固定SHA的PC GMSV二进制**中，隔离执行原生 `_CHAR_createNewChar` 到角色数组插入边界前，随后直接调用该二进制的 `_NPC_SavePointCheck`，对位索引0–3逐一读取结果。

载体身份由 `tools/stoneage_world37_capture_required_table.py` 固定：GMSV **1,897,867字节**，SHA256 `d5b08dbcbf9e8736ba8598e38e5901f123d2bff544a9cae53a9ff88ce1971e00`，并固定.text/.data/.rdata/.idata四节SHA。该GMSV也是已有 `stoneage_quest_exchange_probe.py` 所使用的精确PC载体；该探针同时绑定QUEST01目录中的原脚本SHA。出生探针不启动GMSV进程、不连接服务器、不写正式存档、不登录账号。

四个受控出生草稿的直接本机代码回读如下：

| 受控草稿 | field30整数 | `_NPC_SavePointCheck(0..3)` |
|---|---:|---|
| 1 | 1 | `[1,0,0,0]` |
| 2 | 2 | `[0,1,0,0]` |
| 3 | 4 | `[0,0,1,0]` |
| 4 | 8 | `[0,0,0,1]` |

因此，**在这个固定GMSV载体中**，field30的低四位与保存点检查索引0–3一一对应；不是仅凭变量名猜测。双站夹具实际使用前两条（field30=1/2），恰好分别与QUEST26两侧REQUEST的SP=0/1首分支对上。

证据边界仍须保持：这直接认证的是固定GMSV二进制中的 `_NPC_SavePointCheck` 对field30的行为，以及两个受控夹具的数值一致性；它没有直接证明该二进制的 `SP=N` 条件分支一定调用了这个函数，也没有证明该保存GMSV属于JSS1999、台湾1.0或大陆1.82官方同部署。SP条件解析器的位索引语义仍由固定后期ExChangeMan条件核独立支持；两层在数值上相互吻合，但不能合并成原始官方部署的实机证明。

> **阶段性结论更新：** 上一节的 `_NPC_SavePointCheck` 回读最初只证明 field30 位掩码与保存点索引的对应，尚未单独证明 SP 条件分支的实现。紧接本节的 `NPC_ExChangeManEventCheck` 16掩码原函数回放已补上这一缺口；因此前一节“未直接证明 SP 条件分支”的限制仅适用于该阶段性证据，不再适用于本文件后续新增的直接回放结果。官方部署身份与真实玩家执行仍未证。

## 同一保存GMSV中直接回放SP条件分支（关键升级）

再向前一步，现有 `tools/stoneage_quest_request_branching.py` 不只模拟位掩码：它将**同一固定SHA的GMSV PE**装入隔离x86模拟器，执行原生 `NPC_ExChangeManEventCheck`，并对两份原QUEST26脚本分别注入16种受控field30整数（0–15）。回执 `research/recovered/STONEAGE-QUEST-REQUEST-BRANCHING-20261226.json` Git blob `121965f3fd5809768e6d864d2a801220d6ecf303`，专项来源工具 blob `fb6cb44455b633ffbb0cd5fd6677335010944393`、测试 blob `59849bc63ddd8b9c27903d5c4fc092a5de81d798`。双站工具调用 `_matrix` 对16×2共32个开窗结果作逐项校验，摘要 `field30_openings=32`。

因此在**这份被固定SHA的保存PC GMSV载体**中，SP条件位索引不是仅靠后期代码类比：原生事件选择函数对全部16种低四位掩码的分支选择，与 `SP=N ⇔ field30 & (1<<N) != 0` 完全一致。与同一载体的 `_NPC_SavePointCheck` 四位一热回读相互独立、相互吻合。

这将本轮结论从“固定后期源码的版本对照”提升为“保存GMSV二进制中的直接受控条件分支观察”。但它仍然是隔离模拟器中的**受控输入**，不是真实玩家字段、服务器进程、在线会话、原生存档或官方版别认证；不得外推到JSS1999、台湾1.0或大陆1.82，也不证明现实玩家确实按这两组站点规则交换过物品。

## 同一保存 GMSV 载体的原生函数隔离回放：证据等级更新

后续新增的直接 GMSV 回放使证据比前述固定后期源码对照更进一步，但仍有明确边界：

- 载体 `gmsv.exe` 精确 SHA256：`d5b08dbcbf9e8736ba8598e38e5901f123d2bff544a9cae53a9ff88ce1971e00`，1,897,867 字节；原保存归档 SHA256：`d71e2e6766e8eac9f3fd1a8d3ab910b4b903daaf5f26f4077f07660d0102faa5`。工具逐节核验 PE 的 .text/.data/.rdata/.idata 哈希，不启动 GMSV 服务进程。
- `NPC_ExChangeManEventCheck`：在 Unicorn 隔离环境中，对 field30 的0–15全部16种整数输入进行原函数回放，逐条记录 QUEST26 两组REQUEST条件的选择分支、窗口/随机停点。报告将原函数结果和位索引模型比较。
- `_NPC_SavePointCheck`：对四个隔离新角色草稿分别执行位索引0–3检查，field30分别为1、2、4、8；结果各自只命中对应的单个位。执行范围止于数组插入边界，不保存玩家档、不启动服务端，也不连接客户端。
- 双站原受控回执再与原 CREATE、原 NPC 配置、原脚本和物品记录核对。它们给出两条互补方向的受控条件样例，但不是实际玩家出生或实机交付。

因此，当前可提升为：**该精确保存 GMSV 二进制的隔离原函数回放，支持 field30 在此载体中按保存点位索引处理；且 QUEST26 两组 REQUEST 的位分组与此载体的原函数选择结果一致。** 这不再只是借用三个后期源码仓库解释 SP。

仍不可提升为：该 GMSV 就是官方早期版本部署、就是原任务归档所用服务实例、真实服务器已启动、真实玩家存档已产生、两名玩家完成互送、或该流程在台湾1.0/JSS1999/大陆1.82中存在。载体身份与部署身份仍分开记录。

配套锁定已加入交叉表：GMSV 文件及 PE 节哈希、两个原生函数、16种field30矩阵、四个隔离草稿、原任务来源段和受控回执的 Git blob。专项CI须对当前 HEAD 重新执行这些断言后，才将新交叉表标记为验收通过。

## 同一GMSV的旗标helper调用边界（不等于helper实际变更）

现有原生请求回放还保存了接受路径的helper调用回调顺序：两侧REQUEST/ACCEPT受控路线在接受阶段均记录 `remove → create → insert → clear(2) → finish(2)`；探针将原始回调标签 `clear(2)` 绑定到 `_NPC_NowEventSetFlgCls`，将 `finish(2)` 绑定到 `_NPC_EventSetFlg`。这里的 `clear` 只是探针回调标签，**不是已观察到的清除语义**；命名上明确记录为 NOWEVENT toggle helper 与 ENDEVENT set helper。该回放只证明到达并记录helper调用及参数，helper函数体在该探针中由回调截获，没有执行。

另有独立CLEAN停点报告 `STONEAGE-QUEST-REQUEST-CLEANUP-20261226.json`（Git blob `c9bc6d5c2319f23aae750312a2abf44daec1d600`）：对 `event02_1` / `event02_2` 两个CLEAN段，分别在受控field30=1/2条件下确认流程到达 `_NPC_NowEndEventSetFlgCls`，操作数均为2，且调用前没有任何状态变化。探针明确停止在callee入口，**没有执行清理函数体**。

这让证据分成三层：原脚本的 EndSetFlg/CleanFlg 字面；同一保存GMSV中的helper调用名、参数及调用顺序；固定后期源码中helper函数体的位操作语义。前两层来自保存GMSV受控回放，第三层来自固定后期源码。第三层比较显示 `NPC_NowEventSetFlgCls` 是 NOWEVENT 位的盲切换（XOR），`NPC_EventSetFlg` 设置 ENDEVENT 位，`NPC_NowEndEventSetFlgCls` 才是对 NOWEVENT/ENDEVENT 的条件清理。**这些函数体语义仍仅属于固定后期源码比较，不是保存GMSV helper函数体的直接执行结果。**不能把第三层的函数体语义直接套成第一层/第二层的实测结果。

专项测试现已同时核对接受helper回调顺序、两侧CLEAN入口停点、flag=2操作数和无前置变更，并防止将探针的原始 `clear` 标签误读为清除语义；报告边界仍明确 `accept_helper_bodies_executed=False`、`clean_helper_body_executed=False`、`flag_mutations_observed=False`。