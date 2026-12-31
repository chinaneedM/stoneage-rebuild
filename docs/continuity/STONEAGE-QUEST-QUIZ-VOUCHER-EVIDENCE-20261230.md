# 末题奖励候选与任务交付的凭证核对

本次只比较 PC 2.5 保存资料的数值记录与项目临时存档。答题、持有道具后确认、取消以及中断恢复分别使用独立测试条件。没有从答题后的背包直接接续交付，不能将下列观察拼成玩家通关记录。

## 同图标的两件物品

[两份物品表核对](../../research/recovered/STONEAGE-STAGE-A-OFFLINE-WORLD-CONTENT-25-QUIZ-ITEM-ROLE-R1.json)与[六件任务物品记录](../../research/recovered/STONEAGE-INTEGRATION36-QUIZ-THREE-BROTHERS-ORIGINAL-SOURCE-R1.json)中，2753、2754、2759 的两表完整行摘要按编号逐一相等。2753 和 2754 都使用图号 24222，但两者的完整行摘要不同。判定交付物时必须看物品编号。

| 物品 | 已验证的输入或请求 | 持有时的独立观察 |
| --- | --- | --- |
| 2753 | 44 号模拟接取时放入背包，812 (28,14) 也用它作准入凭证 | 810 或 850 (28,16) 的 44 号交付脚本确认后先到发宠入口，未进入扣物 |
| 2754 | 800、820、840 各 1 分时，物品服务入口处匹配这一候选值 | 810 或 850 (27,16) 的兑换脚本会先清掉匹配券所在的格，再到随机发物入口 |
| 2759 | 812 (28,14) 百题满分时，物品服务入口处匹配这一候选值 | 812 (32,24) 的 47 号交付脚本确认后先到发宠入口，未进入扣物 |

位置来自创建点资料。相同脚本有多个创建点时，观察按脚本计数。没有把重复配置算作多次独立到访。[末题的四组观测](STONEAGE-QUEST-QUIZ-RESULT-OBSERVATION-20261230.md)都停在物品服务入口，不能由后续独立输入反推实际发放。

## 2754 的双券对照

[既有随机发物记录](STONEAGE-QUEST-REQUEST-RANDOM-RECOVERY-20261226.md)中有三段对应兑换券，事件号均为 -1。70、50、30 级各有四种测试输入。扣物声明没有写数量，与[入场扣票](STONEAGE-QUEST-QUIZ-ENTRY-DELETION-20261229.md)显式写一张的记录须分别处理。以下为到达随机服务前的临时背包变化。

| 槽 5 | 槽 6 | 清空位置 | 仍保留 |
| --- | --- | --- | --- |
| 2754 | 空 | 5 | 无 |
| 2416 | 2754 | 6 | 槽 5 的 2416 |
| 2754 | 2416 | 5 | 槽 6 的 2416 |
| 2754 | 2754 | 5、6 | 无 |

12 组共清 15 格。三组双券观察均清两格，未观察到随机服务返回。三段分别有 12、20、17 个非空物品号，第一段的第二个字段为空。49 个非空编号互不重复，均不含 2753、2754、2759。不能据此把兑换记成补领会员证或取得 47 号交付物的途径。空位如何处理、概率和实际发放未知。

## 44 与 47 的确认和取消

[确认记录](../../research/recovered/STONEAGE-QUEST-REQUEST-SERVICE-DECISIONS-20261226.json)按从零开始的序号 47 至 51 依次对应 44 号交付、三段兑换、47 号交付。各段按脚本、段号、段摘要和输入核对。44 号确认的输入为进行中且槽 5 有 2753。47 号确认为已完成 44、正在进行 47 且槽 5 有 2759。确认到达发宠入口前都没有扣物，也没有证明发宠、置完成标记或交付成功。

[另一组 47 号测试](../../research/recovered/STONEAGE-QUEST-REQUEST-OTHER-ACCEPT-20261226.json)在满足三项条件时选中交付分支，随后取消。逐项反转条件的三次对照均未选中该分支。[44 号两份脚本](../../research/recovered/STONEAGE-QUEST-REQUEST-QUIZ-20261226.json)对同一组持有 2759 的 47 号状态均只选中消息，背包与任务标记不变。这两项消息测试也不能替代 812 的交付。

## 中断验证与复核

[回归测试](../../tests/test_stoneage_quest_quiz_voucher_evidence.py)在独立临时目录重放 12 份已核输入。每份从原快照重读两次，拒绝发布没有服务结果的副本。双券输入另在清第一格和第二格后分别抛出测试异常，共 6 次。24 次拒绝和 6 次异常后重读的临时存档都与原快照逐字节相同。异常由测试回调触发。

另对三组双券的两个清格位置各建一个独立目录。写入测试快照后，子进程在指定位置直接退出，不运行正常收尾代码。六次退出后均核对目录文件清单和快照字节。再启动一个新的解释器，只传目录与记录键，逐一重试六组，原快照仍相同。这里验证项目在 Linux 临时目录中的保护措施，不能证明原版服务器回滚、断电安全或 Windows 实机表现。

可在仓库根目录执行 `python -m unittest tests.test_stoneage_quest_quiz_voucher_evidence`，使用仓库内的既有数值记录和临时目录，不需要玩家存档。后续应单独核对答题物品处理是否成功及失败时的后续请求，继续保留真实出题、自然获票与实机交付缺口。


## 四处奖励后的原选择器分流

[#1533](https://github.com/chinaneedM/stoneage-rebuild/pull/1533) 的 [联合运行 52782270585 / 163373907048](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52782270585/job/163373907048) 在候选 `78c703cea88b161f14081667802ebaf925cdc4fe`、合并预览 `3abac72814775047d6f31b0ec5e4f6c3517f7398` 七项检查通过，合入 `7fc69fc629369bdc1747eb97a6c836cb63f29cee`，树 `be990ff77d38330bcd05ccbc8929e055938ee2fe` 完全一致。原奖励函数指令摘要 `67c39cab8c66069523221c60b8ab260c644866f3c6c37d64209c94cff6fb224a`。四处进入原奖励函数后均在首个词段读取函数入口停止。另从相同末题条件独立向选择器注入 0 和 1，各重复两次。

| 场次 | 替身返回 0 | 替身返回 1 |
| --- | --- | --- |
| 800、820、840 | 提前返回，未清槽或请求释放 | 读评语、传送配置，清槽、请求释放，随后请求本层 (29,15) |
| 812 | 提前返回，未清槽或请求释放 | 读评语，无传送字段，清槽、请求释放后返回 |

这证明选择器对两个测试返回值的分流，不证明原物品服务必然以 0/1 表示失败/成功。实际物品服务、背包、释放和传送均未执行。原 44 组数字记录的摘要未变。新[数字记录](../../research/recovered/STONEAGE-QUEST-QUIZ-REWARD-FOLLOWUP-20261230.json)保存 12 组完整观测，排序紧凑 JSON 的 SHA256 `ace9caf71d3b2324d81c269d2a82fb03a6c858b072203ab5d090e02785270859`，后续联合运行逐项比较。四处只有两种单候选物品，优先按 2754、2759 共用的原奖励函数测生成请求、显式合成句柄及插入返回值，再核真实出题。原服务自身、自然获票和完整玩家通关仍未证。

## 奖励生成与槽位检查：候选失败记录

[候选 84edde7 的原始联合运行](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52784098416/job/163380227504) 未通过，不是验收。两种单候选物品在生成替身返回 -1 后均直接返回；返回测试句柄 2001 后，插入替身分别返回 5、20，两种输入均先到原 `__CHAR_CHECKITEMINDEX` 入口。原函数的清理调用尚未执行，未观测原槽位检查真实返回值。因此修正探针：核验固定原函数指令中的槽位检查调用点和角色/槽号参数；对插入槽 5 分别提供检查返回 1、0，另对槽 20 提供 0，分别观测后续边界。所有检查返回值均为测试替身，不据此定义原背包范围；记录原函数返回寄存器值，未执行真实物品、背包或清理服务。

同一候选的[续接检查](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52784098406/job/163380227643) 在双仓启动检查处报 `RECOVERY_UNVERIFIED ValueError`。候选活动入口增长至 1365 字符（1807 UTF-8 字节，不含末标记）；结合既有双仓总回执上限，优先压缩活动入口至 440 字符（768 字节），保留当前治理标记、旧入口历史、完整文档和全部门禁，不改上限。具体异常原因不从通用错误字样推断为已证。

## 第二次诊断：槽位检查后的真实分流

[候选 85bedb2 的联合运行](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52785407220/job/163384721505) 仍未通过；双仓续接与其余五项检查通过。两种候选物品的生成替身 -1 均观察到原函数返回 0；同一插入槽 5 在检查替身返回 1 时先到 `__ITEM_getInt` 入口，返回 0 时先到 `___getreent` 入口；插入槽 20 且检查替身为 0 时也先到 `___getreent`。八组完整数值记录按原失败状态保存于[诊断收据](../../research/recovered/STONEAGE-QUEST-QUIZ-REWARD-DELIVERY-GUARD-20261230.json)，固定 Git blob `0b1a2609d59e87d889c01fdf8a4c13b4897a17e1`，不改写失败历史。后续探针对拒绝分支只复用现有惰性日志替身，核对原调用点，清理请求绑定合成句柄 2001 并注入独立清理返回 1，要求原函数返回 0；允许分支停在原物品字段读取入口，另核对实际句柄与字段号。所有真实物品服务均未执行。用旧失败记录逐行比对修订后的对应前缀，不用日志替身证明原始背包或日志写入。

第三次候选 `79c1de4` 的[前置测试](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52787092092/job/163390485729) 失败于 `matches_guard_receipt`，尚未进入私有源联合执行。定位到 JSON 数组与 Python 元组的类型差异：固定收据的 sites 为列表的列表，SITE_ITEMS 为列表的元组。仅统一比较用的序列表示，不改地点、物品、顺序、原失败记录或原函数验收条件。

## 清理后的玩家提示边界

修正序列比较后，[候选 8cfadcdf 的联合运行](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52787457555/job/163391734065) 确实执行了原奖励函数。两种候选物品的允许槽位分支均请求读取合成句柄 2001 的字段 0；四组拒绝槽位分支依次调用 `___getreent`、`_fprintf`（惰性替身），发出清理请求（合成返回 1），随后停在 `_CHAR_talkToCli` 入口，未取得原函数最后返回值，故仍为未通过。将此八组原始失败记录追加到同一诊断收据（新 blob `1d954bb4555d2f6a849c0861c2faa10b56b78d74`，旧版本保留），进一步仅使用已验收交换探针的惰性玩家提示替身，约束原直接调用点与合成玩家接收者，要求原函数返回 0。允许槽位分支仍止于已实测字段 0 的读取请求。后续精确回放两个失败前缀；没有实际执行物品服务、日志、网络或用户存档。

## 奖励拒绝分支验收及非末题接续

[#1534](https://github.com/chinaneedM/stoneage-rebuild/pull/1534) 的[联合运行](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52789066137/job/163397258553) 七项适用检查全部通过，候选 `1600843f95e0358048d8a19653b3fb3da6c4f4ca`、合并预览 `181a41b85966fe578a49ae722ac10c1c187fb600`，合入 `8280d2574c42d88b6fc2e092cc8a833e0d6a97dc`，树 `d338dce43f024fdbcabe734afc7bf71267e947ca` 完全一致。两种候选物品各四组，均重复对照：生成替身 -1 的两组和槽位检查替身 0 的四组返回 0，后者依次发出诊断、清理、提示请求；允许槽位的两组仍停于物品字段 0。完整八组验收观测附在既有诊断收据中，新 blob `d88a203b6ead9e8ac9e7fafb70f51a2ac7206d61`，重放必须等于验收记录且保留之前两份失败观察。未执行真实服务或到账。续查允许槽位的原函数完成路径，与已测结算选择器返回分流分开。

[#1535](https://github.com/chinaneedM/stoneage-rebuild/pull/1535) 独立候选 `fb77ddb` 的[第一次联合运行](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52789102264/job/163397380057) 在构造预期答题后会话时失败：原先的输入夹具检查分数不得超过已有历史数，首题答对后的 1 分不满足该答题前条件。未产生完整 70 组记录。现保留原输入验证，通过仅修改得分字段构造预期答题后字节，并新增首题正误回归；不放宽原选择器、历史或题池门禁。候选以 #1534 新 main 为基线重新组合验收，仍只测下一服务边界，不代表实际随机出题或连贯游玩。

## 非末题接续验收

[#1535](https://github.com/chinaneedM/stoneage-rebuild/pull/1535) 修订候选 `4f41e46ca5d5a206749c3ea75855dfa0cc35642b`、合并预览 `7bbd7fa7732c5e7b20e6c7ce1cd8fd913375a905` 的[原始联合运行](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52790430749/job/163401935495) 七项检查全通过，合入 `5a54bb322e73a56bb622e70e082f915418ec2d1d`，树 `cfcd9e2ca96361f8b7c9be8f1c68100a0deeb6c4` 一致。19 处多题配置的 70 组原回调均按分数更新并进入 `_NPC_GetQuestion`，参数为合成 NPC，选择器入口快照完全匹配。未执行该调用，不是实际出题、自然游戏或真实会话。完整[数值收据](../../research/recovered/STONEAGE-QUEST-QUIZ-NEXT-QUESTION-20261230.json) 固定 blob `9834275c082b4a1013c536877573afc02082c1c0`，70 组紧凑排序 JSON SHA256 `fbe5720cbc3ff987b3cb6631014e2fc0bb509f2f38c2b466408a5c19002ac6ac`。后续必须原样复现。

接续候选分别继续两个真实入口：允许槽位奖励使用物品字段 0 的合成编号，并沿既有原调用点提供受限字段读取、日志及通知替身，核验返回寄存器；非末题选择器直接执行已经独立验收的原题池函数，立即核对真实返回的数组、计数、掩码字段和下一个调用边界，不修复原指针，不提供随机值，不生成真实问题。两项均保留独立前缀及保护门禁。

## 题池返回与允许槽位奖励验收

[#1536](https://github.com/chinaneedM/stoneage-rebuild/pull/1536) 候选 `660cc24d76924724770a7362cc1f35b1e0fa9a9b`、合并预览 `f5378c3d62c3f1232a9d7f1800d6195d5e935df8` 的[联合运行](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52792258989/job/163408255743) 七项检查通过，合入 `fc27ffcd6629e1e7586364f681ab9e977eb90db8`，树 `194781845a07da8fba4c9c2574d98be3f8d11149` 一致。2754、2759 两组允许槽位均从字段0读取合成物品号，再依次读取物品字段0、9，角色整数6、5、4，角色文本2、0，请求日志，读取物品文本0、格式化、玩家提示与槽5背包通知，原函数返回1。服务均隔离替身；不存在真实物品到账。70组非末题原题池实际返回数组与独立验收逐项一致，均到达 `_rand` 边界。保存[完整数值收据](../../research/recovered/STONEAGE-QUEST-QUIZ-POOL-REWARD-SUCCESS-20261230.json) blob `2f5ab0d97fe2717e55ae0779a0617a8c54f10169`，逐项复现。

下一工作包将固定后继源的抽题索引、零位跳过和历史去重作为待证假说（iriselia/StoneAge 固定提交 9e6c8ce2cd8ed532a7157773acd1c61582c178b5，Source/gmsv/npc/npc_quiz.c 354–525 行），以原程序独立测量。对上述70组分别提供直接未用题、先0后已用题再未用题、越过题池头计数的三种合成随机序列，共210组；严格核对原抽题调用点、抽中索引和本地会话历史字段，停在人物历史计数写入入口。候选未验收；不调用真实随机源，不执行历史提交、窗口发送和用户存档，若不符即记录原观测并修正假说。

## 抽题与历史更新验收

[#1537](https://github.com/chinaneedM/stoneage-rebuild/pull/1537) 候选 `70822ce222c3af853f3f471b43cf6081bafdb488`、合并预览 `a0662535580830193bdc71a88a651c95fe3f8824` 的[原始联合运行](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52794832551/job/163417147356) 七项检查通过，合入 `293b8dd0251b4b6f12e90ef463c9de7153bee377`，树 `f8ea8566ea499649924a9e94ece49004a5dc86b1` 一致。210组受控随机输入全部与预期一致：跳过零、排除已用题、取模、更新局部题数与历史索引，并在人物字段88写入请求处停止。完整[数值收据](../../research/recovered/STONEAGE-QUEST-QUIZ-DRAW-HISTORY-20261230.json) blob `80a1907283f9047a9d9447c631f69cb943139493`，原210组必须原样复现。没有真实随机、提交或网络。

接续70组 fresh 控制，原选择器继续执行人物计数写入替身、题目复制、原选项重排及格式化服务、局部会话回写到隔离内存；要求在原答题窗口发送入口核对数字参数、文本匹配和完整会话。格式化仅在内存，题目及答案原文不公开，独立548组重排收据复用。若未覆盖某答题类型或源行为与候选假说不符，则保留差异另补，不据候选断言已实测。无真实网络、原玩家存档或实际通关。

## 答题窗口与会话回写验收

[#1538](https://github.com/chinaneedM/stoneage-rebuild/pull/1538) 候选 `6d4700e55e19f4a678337da8ff910a742c9757a5`、合并预览 `a4daee68dc81c179337125e86abe07150bffaf9f` 的[联合运行](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52895142224/job/163756391294) 七项检查通过，合入 `8c58ad886a4762243b50b8a6f7ff7a049e368b25`，树 `76b32c4551e1777d24cd33b9645e8beea39ed336` 一致。70组原选择器接续至发送入口：二选一6组、三选一34组均为窗口参数 (1,2,2,285,0)，文字输入30组为 (1,1,1,285,0)。原重排执行、受限格式化和420字节隔离会话回写均通过。保存[完整数值收据](../../research/recovered/STONEAGE-QUEST-QUIZ-QUESTION-WINDOW-20261231.json) blob `bc3a595afb00ec48d139dffdd3d9635a5b4a0a58`；原210组抽题记录及70组窗口记录必须精确复现。

下一步以每份实际生成的隔离会话为输入，原样保留会话字节、人物历史计数与NPC关联，再调用原公开答题回调。每个窗口分别正确及错误两组，共140组；按真实第二次得分区分再次获取题池、末题退出、奖励或传送请求。不得手工重建第二会话，不实际发送窗口、发放物品、传送、释放或修改玩家存档。最初历史仍是合成夹具，故不是从接票开始的完整原版游戏通关。

## 连续答题验收

[#1539](https://github.com/chinaneedM/stoneage-rebuild/pull/1539) 候选 `1b7830a0e64e33ee2789719fae1d65e83884c3ab`、合并预览 `4b968f57cad8572b96c90bdca6c054be2caee7e7` 的[联合运行](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52900129553/job/163772622846) 七项通过，合入 `6a4fcd1b00c886e443f540a722fb23514806f914`，树 `07af10c622f534f679c32ecaded915c99092f20b` 一致。140组全部复用原选择器留下的420字节隔离会话与关联：64组继续题池，63组传送请求，13组结算返回。完整[数值收据](../../research/recovered/STONEAGE-QUEST-QUIZ-CONTINUOUS-ANSWER-20261231.json) blob `d4912520e1668b2ef8b718905510ca1aaacccd7a`；后续必须精确重放。原始第一段历史仍为合成夹具，不是从真实玩家入场起的完整通关。

## 首题入场接续候选

在连续答题候选基础上，下一工作包将原确认回调、原 NPC 初始化、原 EntryItemCheck、原 PlayerCheck 与原 EntryItemDel 接续至原首题窗口。复用已验证槽7的七占用合成 roster，420字节记录必须由原分配器复制产生并留在同一隔离内存，后续不构造替代记录。对22处配置的实际可选答题类型各择一题，记录来源范围与分母；槽0等其他条件未纳入这一接续对照。清理、分配、扣票、日志、随机和发送为明确替身；不修改真实玩家存档或库存。候选尚待联合验收，不是已经完成的游戏功能。

## 首题入场首次联合运行：字段重复读取差异

[候选 dd316db 的联合运行](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52901169395/job/163776038996) 未通过，不能标为验收。实际66组均到达首题窗口，22处均覆盖二选一、三选一、文字输入；63组使用2752、3组使用2753。两次依次读取 EntryItem 存在、EntryStone 不存在，原断言仅允许一次，因而全部不匹配。另逐项比较入场分支、分配扫描及五次工作字段写入、初始记录、扣除请求、题池、抽题、会话、窗口及保护标记，未发现其他不匹配。完整[失败收据](../../research/recovered/STONEAGE-QUEST-QUIZ-FIRST-ADMISSION-DIAGNOSTIC-20261231.json) blob `250dcc7ad4602bb5f614fbf7289db29b33677593` 保留原 verified=false 以及同次独立22题池数组。修订断言要求恰好两次相同字段序列，不能只凭最后读取值放行；全66组按原配置和答题类型顺序逐项核对，并要求原样复现失败观测后才将新运行标记为 verified。未增加真实外部服务调用。

## 首题入场复验通过

[#1540](https://github.com/chinaneedM/stoneage-rebuild/pull/1540) 修订候选 `d87c02ad82cdf42c31436f8f5ab27895788e825d`、合并预览 `4efcd91cc4f43b4b57491a3cf18eadd544f9c732` 的[联合运行](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52902582536/job/163780651276) 七项通过，合入 `ccbedcfe5208d00514838c0e4792ef3ab7bd18ce`，树 `d179ff67d788c7f0f92a12829dc3e35f8a0b2a67` 一致。66组完整观测除验收标记外与首次失败记录完全一致，两次原字段读取、原分配和扣票请求、首题回写均验收。完整[成功收据](../../research/recovered/STONEAGE-QUEST-QUIZ-FIRST-ADMISSION-20261231.json) blob `f40dec56ed0bf4ca223d28a7d3013351ab08a537`，与失败收据独立保留。下一轮必须复现成功收据，不视为玩家实机入场。

## 完整答题回合候选

下一包从同一原确认及原分配器产生的空历史开始，22处各按原 Border 首阈值及少一分两条路径逐题作答，共44回合398次回调。每次必须复用上一次原选择器留下的420字节隔离会话及关联，禁止重建答题历史或手工补分；同一题池原次序和抽题去重沿用已验收规则，最终比较原函数结算返回、物品请求或传送请求。首题分别选择文字输入和三选一，后续从真实合格题池按受控随机值选取未用题；文字题连续时允许原初始 displayed=0 延续，但不允许已有数字答案位置无依据归零。完整路径仍在隔离 CPU 内，真实随机、发奖、扣票、传送、释放、存档与网络均不执行，候选未验收。达到本包边界后转入现代单机答题事务接入，不将独立探针无限追加作为完成率。

## 完整回合验收通过

[#1541](https://github.com/chinaneedM/stoneage-rebuild/pull/1541) 候选 `fa036619b4e849684807817ca1ca400bda336e1d`、合并预览 `dbc50dae9703e9b76ef9287dda9ed33d1b75343b` 的[联合运行](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52903427514/job/163783422966) 七项通过，合入 `62adf2df74e8ffcb901809ff3c3b98d723df06d5`，树 `a45cdc44bc29deeb04d66564173823c5f63cfbc3` 一致。44回合398次答题，22处各含阈值和少一分，4组奖励请求、33组传送请求、7组结算返回；百题关卡两次完整回合。完整[成功收据](../../research/recovered/STONEAGE-QUEST-QUIZ-FULL-ROUND-20261231.json) blob `5483eb4c2f02596e8e68e982cbe3bf59ba441fde`，现代内核必须精确复现原记录再逐步比较。不执行真实网络、奖励、传送、扣票、存档等效果。

## 现代单机答题内核接续候选

本阶段先实现私有原题库、原配置与已验收题池的精确绑定，以及不可变单机答题状态、题目展示、受控抽题、重排、得分与结算意图。候选必须逐步对比原44完整回合及398次回调；保留三选一原额外随机调用与重排重复序列。现代4096次抽题上限是新增保护决策，耗尽即拒绝整个转换，不伪造题目。现代UI仅允许合法选项整数或CP950可表示文字，不把原 atoi 诊断中的异常选择开放给玩家。奖励依赖成功后才可继续结算的关系保留为意图，不触碰真实背包、存档或地图；尚未绑定正式NPC交互，不能算玩法上线。

## 现代单机答题内核验收通过

[#1542](https://github.com/chinaneedM/stoneage-rebuild/pull/1542) 候选 `c620ab9b52de5396472c2ddb243eaec88b15151d`、合并预览 `45bbce93b5c3c2130748db663817e351744070af` 的[联合运行](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52904472199/job/163786848440) 七项通过，合入 `0d0243bd7b280c6165ee4e2d59bb143d0f903bd8`，树 `59853f15062d7ef26f46cb05c004eacad4869471` 一致。现代内核44回合398次判分、选项、历史与结算请求逐步匹配原记录。[完整成功收据](../../research/recovered/STONEAGE-QUEST-QUIZ-LOCAL-MODEL-20261231.json) blob `e4359e6ba83daaecf85e760b2675a78570591bde`，后续必须精确复现。

## 隔离单机事务候选

绑定原配置、题库及四种物品的完整原表行，明确现代背包0–14格与原携带槽5–19的差异。候选使用既有单机Session和存档编码，确认入场只扣首个匹配且来源单件视图合格的票券；先成功生成首题再构造扣票事务。用对象身份及完整会话revision拒绝过期确认、重复答题、重复结算。取消进行中答题保留已扣票券；已完成待结算不能用取消绕过。原奖励请求和传送请求分开生成，尚无正式地图目的地准入时整笔结算保持待处理，不先发奖；无传送的结果可在隔离会话中结算。现代保护暂不支持装备、携宠或其他世界进度角色，非原版限制。活动会话与待结算不得保存，尚待桌面真实接线；候选不直接写玩家存档。原44回合分别使用合成背包票券，实测现代Session与临时R2文件读回，不开放真实NPC、地图传送、自然获票或战斗。待验收。

## 隔离事务验收通过

[#1543](https://github.com/chinaneedM/stoneage-rebuild/pull/1543) 候选 `1535719969fe0f74574c50b0fb338729ac81dfe2`、合并预览 `a3fa4d8e230908b3e71b5fb10c3bd34083e99071` 的[联合运行](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52905611019/job/163790562328) 七项通过，合入 `c27bf3a583c3cf93f20b0fc16d62441f936237c2`，树 `39e722cb93cb7f95d4dc0a72284b9cddbd499139` 一致。44组隔离入场、398次答题，36组传送结果保持待处理，8组无传送结算及临时R2存档读回（含一组奖励入包），原临时保存键不变。[成功收据](../../research/recovered/STONEAGE-QUEST-QUIZ-LOCAL-TRANSACTION-20261231.json) blob `effe20238b72538d4d43a0e25777020128fa9316`，后续必须精确复验。未绑定正式NPC、实际玩家、自然获票或执行传送。

## 现有地图与答题NPC准入候选

不新增NPC、不修改冻结地图。基于22个精确CREATE区间、配置原件及图像行，核验现有统一占用注册表的唯一活体对象，排除共享/缺失/不一致的绑定。对源点四邻格及配置中每个原传送目标，使用现有地图拓扑和动态碰撞路由验证：不接纳活动传送触发格、占用格、越界或无双向局部碰撞边的目标。记录全部受阻原因，局部合格不等于自然可达；此次只读准入候选不会执行传送、实际扣票、地图写入或正式NPC启用。

## 地图准入首次联合运行：事务收据内存类型差异

候选 `b1a9875036b974e8ed2bf8c634d1453d02be30cd`、树 `68286ad55af980d18e6dffce8781e48ff6795733`、[联合运行](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52906504986/job/163793487850) 在准入函数入口 `transactions==accepted_transactions()` 失败，尚未测得地图与NPC结果。精确比较同次日志中的 `quiz_local_transactions` JSON与既有成功收据 blob `effe20238b72538d4d43a0e25777020128fa9316` 的44组及全部标记，逐字段相同。此前事务模块 blob `14482a2d4ab8d1404657933cccb1854e1275057f` 在内存收据中使用 `warp_intent=token.warp`（tuple），JSON归档读回为list。修订只在生成收据时显式输出JSON原生数组，不改变模型及结算行为；新单测覆盖44组数组/空值输出并比较JSON往返。失败运行和完整原成功收据独立保留，准入检查仍要求完整内存结构相等。

## 地图准入第二次联合运行：冻结视觉模板与功能名分层

候选 `0b83070240a4971deb69e1294aecba8a5371ee4d`、树 `cb08cb0e50d33090b07f60e115efd1845a2bc72a`、[联合运行](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52907619455/job/163797126880) 已通过44组事务收据内存精确复验，继续至 `live_owner` 的视觉身份断言后失败（原 `row["role"]=="Quiz"`）。尚未输出地图准入结果。核对冻结模块 `stoneage_character_npc_template_unified_visual.py`、`stoneage_character_npc_additive_unified_visual.py`：模板视觉保留原模板标识 `npcgen_quiz`，`stoneage_character_npc_template_service_reference.py`、`stoneage_character_npc_additive_service_reference.py` 从固定原参数及源角色收据构造功能名 `Quiz` 的只读服务；22处功能/图号连接见 NPC MODULE-04 blob `1c564b07e829bce8360f57e63d32866c03e225e3`。修订只在任务模块绑定处区分两层，要求视觉模板、功能服务、两份来源键、两份完整坐标和图号、精确参数与CP950只读服务标记全部一致；不改冻结NPC或用宽松别名。单测拒绝互换模板/功能、图号短别名、错误坐标、错误来源及失格服务。原失败运行保留，重新联合验证。

## 现有世界答题NPC与目标联合验收通过

[#1544](https://github.com/chinaneedM/stoneage-rebuild/pull/1544) 第三候选 `388dacdbd37a0b77d30200691cb0ea06cbcc9d65`、合并预览 `0f2e73ea788d3fc9b359f51d7d06b712ad58ecee` 的[联合运行](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52924658396/job/163852755830) 七项成功，合入 `fa2474db7b706d1761264af021aff4366e1cf5dc`，树 `2a897dfd93ce600ffd5d0660515edd71d2a8f632` 一致。全部22处唯一现有NPC身份、25个四邻站立格（812四格、其余各一格）、36个原传送目标均通过现有拓扑和局部双向碰撞检查，无注册表、地图、实际角色位置或存档修改。完整[成功收据](../../research/recovered/STONEAGE-QUEST-QUIZ-LIVE-BINDINGS-20261231.json) blob `3dfc1ae02d3cf003e74432aa914db3074e595770`；后续必须精确复现。两个失败候选记录保留。所有22处都满足现有局部准入范围，因此世界事务候选要求44回合398次回调、4次合成奖励入包、36次位置变化和44次临时真实R2保存读回，不以较小覆盖放行。仍不等于自然获票、自然路线或正式玩家交互。

## 现有世界中的现代答题结算候选

使用已经核对的现有唯一NPC、可见键、四邻站立格和原配置的全部可能结算目标作为入场前置条件；任一目标未通过局部准入则在扣票前保持该站点。每次确认、答题、结算重新检查当前场景，结算目标新占用或视野构建失败时保持原待结算状态，不先发奖。合格候选将奖励、位置变化构造为同一不可变现代Session，校验现有视野及存档编码后才返回；原活体注册表不变。取消活动题目保留已扣票，不凭空退票。联合临时存档中按已验收原44回合仅执行合格站点，其他明确记录为未入场；由位置/票券夹具开始，不宣称自然可达、真实获票或正式桌面入口启用。候选须在准入记录验收后再组合测试。

## 便携版原题库及精简私有来源绑定候选

新增22,108字节的[数值来源索引](../../research/recovered/STONEAGE-QUEST-QUIZ-OWNER-INPUTS-R1.json) blob `11aa313cdc88cbe8b85bbeb40eaafd5ffde94fc7`，由已固定的原CREATE、配置、独立题池及四物品来源合成，不包含题目、答案或对话原文。按已有便携版独立路径（runtime/setup.cf、runtime/npc、npc-extension/itemset.txt、quiz-extension/question.txt）加载，核验完整文件、CREATE区间、题池及单位物品，并与既有完整研究加载器逐项比较。题库安装仅对用户提供的合格保存载体提取原 `gmsv/data/question.txt`，固定10,821字节和原SHA，单文件新目录、无覆盖、无下载；先以合成文件测试重复安装、篡改拒绝及失败清理，不声称已在用户机器运行。精简索引尚未加入正式发布包，亦未启用桌面交互。

## 世界结算候选静态复核

同步 #1544 修订候选 `388dacdbd37a0b77d30200691cb0ea06cbcc9d65` 的JSON原生收据及冻结视觉/功能双身份门禁。世界适配器的合成夹具改用 `npcgen_quiz` 视觉和 `Quiz` 已核只读服务的独立记录；不把旧错误的视觉角色放行。题库安装测试多上下文管理器改为括号形式，避免续行转义引起语法错误。候选仍须基于最终已验收的主线对齐后提交联合验收。

## 全量世界结算与精简私有输入验收通过

[#1545](https://github.com/chinaneedM/stoneage-rebuild/pull/1545) 候选 `3898de08609c50a624f1fcf45c667c7a16b7863b`、合并预览 `7c04a649bdcc755f6361194cae71bde54df92f0f` 的[联合运行](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52925925834/job/163856897458) 七项成功，合入 `05dcf44ff50f81bc111f751d161ef04f74839258`，树 `421b43eeeec47a9a8030de0a120d62324394b6e4` 一致。22处全部通过44回合398次答题、4次隔离奖励入包、36次会话位置变化、44次临时真实R2保存读回。精简22,108字节数值来源索引与完整研究加载器逐项一致（149题、22配置、4物品）。[完整成功收据](../../research/recovered/STONEAGE-QUEST-QUIZ-WORLD-TRANSACTIONS-20261231.json) blob `14a7fa644001a073a59e48f24871d5e0980761eb`，后续必须精确复现。使用合成位置/票券角色夹具，未修改地图、NPC注册表、真实玩家存档，未开启正式入口或验证自然获票路线，未实际安装用户本机题库。

## 桌面答题窗口接入候选（仅联合测试显式绑定）

复用原有NPC服务点击入口，增加单一Tk grab窗口、私有原StartMsg/题文/选项/结算文本、现代确认与退出按钮，阻止活动会话中的保存、切换、移动和冲突事务。成功扣票与结算均保留同一现代Session，结算后沿现有render恢复机制处理画面错误，不能重复发奖。已完成结果暂缓时允许重试或显式确认放弃全部未保存进度退出游戏，不发明退票。联合验收候选实际操作Tk按钮覆盖三种题型、拒绝确认、退出不退票、正误结算及连续答题，共6次答题、5次临时R2读回；真实地图栈但最后像素渲染为视野核验替身，未正式发布。先通过 #1545 全量世界事务和紧凑题库验证。

## 桌面候选首次全适用回归：默认入口依赖隔离

候选 `f9908352d37ebdf670c82f52d1bdadccc9d9377a`，树 `96d01c52e6790505639eabce2dec1896ef02bb1d`，实际地图原四出生/移动/武器店[回归](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52927192632/job/163861025455) 的Tk武器店点击失败：普通模式执行新增guard前导入答题研究模块，间接要求本模式未安装的rarfile；日志明确 `ModuleNotFoundError: No module named 'rarfile'`。不安装不必要依赖、不改冻结武器店或放宽原测试。修订为桌面轻量 `_quiz_guard` / `_visit_quiz`，未显式绑定时直接返回，不加载任何答题模块；19个冲突操作沿用该门禁。新增阻断答题导入的回归单测；全部适用检查须重新通过。

## 桌面答题窗口与旧入口兼容验收通过

[#1546](https://github.com/chinaneedM/stoneage-rebuild/pull/1546) 修订候选 `9853b190308580335c3c81cd2745bd0ee70aac98`、预览 `95591c8484323a9ee9002960bcfb616b10aaf780` 的[联合运行](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52927915833/job/163863368263) 全17项成功，合入 `e2c3e8eed9804341f7b4cabdcb409f3cdd5951bb`，树 `8670ec33ff7b00ee0117d2768b5f529bfb4849ea` 一致。6组真实Tk窗口、6次答题及5次临时R2读回，精确复现首版答题通过记录；四出生、武器店及冻结NPC全部回归通过。[数值成功收据](../../research/recovered/STONEAGE-QUEST-QUIZ-DESKTOP-DIALOGS-20261231.json) blob `cff9872b0e1cf822e62c357fea230072ae339da6`。最终像素渲染仍是实际视野替身，未绑定正式启动或用户自然获票。

## 显式便携答题启动候选

仅额外携带两份已固定数值索引（共115399字节），无需打包原题文或全部研究收据。候选支持独立 `--install-quiz-questions` 和 `--start-quest-quiz-candidate` 参数，必须使用完整联合NPC及已有私有来源，启动选择独立 `quest-quiz-reference-1067-r1` 存档目录；既有默认、地图、NPC、送信及组合任务入口均保持。正式运行用现代随机源，不声称复现原随机概率。联合测试通过真实紧凑加载器绑定原22处并重放先前Tk结果；另用合格RAR与真实7z在临时布局提取题库、重复安装及拒绝篡改。冻结Windows本轮仅测试数值元数据和隔离路径，未执行Windows私人游戏或用户机器安装；不增加正式快捷启动脚本、不触发既有交付分支、不发布软件。待真实私人Windows及像素验收后另行交付。

## 便携候选首次安装失败及索引 R2 修正

候选 `1a8d3774c67a7150883a1bc666480c8f5e038166`、树 `7083b078bee0418e36b1d800a6059e7efa268379`，24/25 检查通过。冻结Windows代码元数据/隔离路径 run 52930030546/job 163870301484 通过；[Linux联合运行](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52930030538/job/163870301127) 的完整世界事务、紧凑绑定与6组Tk答题、5次R2读回全部复现，但实际题库安装步骤在 `qualify_carrier(carrier)==m["carrier"]` 处拒绝。权威载体校验先成功，原 `STONEAGE-O89-ORIGINAL-150-QUESTION-SOURCE-R1.json` 的 `rar_sha256` 误含末尾额外 f，65字符。旧 R1 索引 blob `11aa313cdc88cbe8b85bbeb40eaafd5ffde94fc7` 继承该笔误。保留原档及失败运行；新[紧凑索引 R2](../../research/recovered/STONEAGE-QUEST-QUIZ-OWNER-INPUTS-R2.json) blob `da9e11904dc9521e2e37126f0b21f7c36d35d5a8`，仅改 schema 与载体摘要为既有权威 `stoneage_private_scene_source_r2.BUNDLE_SHA` 的64字符精确值，361255180字节保持。原题库/CREATE/配置/物品、所有数值站点与题池不变。运行时必须核对整个 RAR 及严格64位摘要，不接受任意截断或别名。研究回放须比较R1与R2的唯一修正后才投影旧成功收据；冻结程序只携带新索引与原准入收据共115398字节。重新运行所有适用验收，尚未实际提取成功或发布。

## 便携答题启动与实际题库安装验收通过

[#1547](https://github.com/chinaneedM/stoneage-rebuild/pull/1547) 修订候选 `846058d7ed68f7986a41907da8e84de8dcf08977`、预览 `90b84ed51e83f339eb304d1759034252b107c45d`，全25项检查成功，合入 `f212e9fda131e13cca01992fd07ca2552ad5061e`，树 `a675f41fe1d5f83ae959044335d39823c104b512` 一致。[Linux联合运行](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52931575841/job/163875485063) 精确复现6组Tk/5次R2读回，并使用真实7z提取10821字节原题库、复用安装及拒绝篡改、重新绑定149题22处4物品。冻结Windows[代码元数据/存档隔离](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52931575962/job/163875485284) 通过，新两份索引115398字节。[成功收据](../../research/recovered/STONEAGE-QUEST-QUIZ-PORTABLE-START-20261231.json) blob `91febbd97dccbbef82318583c00d6cff0d8b197c`。尚非私人Windows实际玩法验收，无原资料发布或用户存档修改。

## 下一包：冻结Windows私人资料与真实画面入口候选

冻结程序独立私有验收入口只使用紧凑索引及现有联合世界/真实原NPC数据，不在发布包携带全部历史研究收据。Windows CI 静态提取原RAR、生成经既有证据固定的临时NPC图包，执行真实题库安装与44回合398次Tk按钮输入、4次奖励、36次位置变化、44次临时R2读回。主机端按已合入的完整原回合及世界事务逐行比较得分、历史、题型序列及位置，不在冻结程序构造替代成功记录。实际像素视野需完整私人MAP09、基础补充与扩展资源：所涉27张图中812为MAP09完整收录，其余26不在241张扩展图成员中，不能按缺完整MAP09记录就认作扩展。单独 `--quiz-private-joint-selftest --owner-bundle ... --receipt ...` 使用现有 SourceMapViewport 实际验证25个站立格和36个落点（61个视野）并渲染答题及结算，始终使用临时存档；缺实际资源时不替换画面、不标记通过。Windows CI 不宣称像素通过，不启用正式交付分支，不上传私人文件。自然2752票来源与战斗依赖待解，当前仅用显式夹具，不改冻结战斗及地图/NPC。

## 冻结Windows全量私人答题验收通过

[#1548](https://github.com/chinaneedM/stoneage-rebuild/pull/1548) 候选 `61d0baee7658d1d4d41f2f61412c9a70c24f609b`、预览 `653f3fd4e24630ba6eb8e6ec26bee812f6c69b2d`，6/6检查成功，合入 `b5840f5d9ba82f173a227d9c5c9f68f7460e51d5`，树 `c8a950a5c553e4a28b60ac88231b0481ada69ea0` 一致。[Windows联合运行](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52933220765/job/163880896215) 实际冻结程序完成私人题库7z安装、44回合398次Tk输入（40二选一、238三选一、120文字）、4次奖励、36次位置、44次临时R2读回；[Linux联合](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52933220627/job/163880895776) 同样成功。完整[成功数值收据](../../research/recovered/STONEAGE-QUEST-QUIZ-FROZEN-PRIVATE-20261231.json) blob `dd577707ba1361ba94da16172ad4c5a0b7da69e3`。未验证画面或自然获票路线，不上传私人原件。

## 真实答题视野最小原件复验候选

实际私人库取回MAP09 46844444字节 SHA d84d0800dd600798769dfb7251a1d7816588ac061ccc27812ac64a37922d4a8a（4195成员）、原运行输入15054129字节 SHA 887403e939b555a13c1d5633de6730126b6b98574fa517691d155f36e82a1b90（4972成员）、四村图包7596102字节 SHA b0082942b61e49c9daba7f0f992c420c3670b8b50342d0e495f98ad4e280a047（600成员），均完整SHA/CRC通过。根据精确准入收据 blob 3dfc1ae02d3cf003e74432aa914db3074e595770 与补充源审计 blob b24546451905add4c4dcfdd42d25ca3aa9c980f5，实际为28张图（27张补充LS2MAP及812 DAT，不是上一粗略报告27张），25站立格和36落点，共61个独立位置。所有28张原字节/几何匹配；按冻结viewport radius8/960×640独立Pillow合成和逐字节NumPy遮罩比较，812四帧一致；其余57点缺9410范围中的9420–9423及10940五别名（精确缺口仅此5个），不渲染残缺图。实际所需50别名，45均在MAP09，逐PNG/RGBA/几何及现有完整ADRN原件指定索引校验通过，数值行 [alias,index,record_sha,RD_sha,indices_sha,RGBA_sha,w,h,xoff,yoff] 紧凑JSON SHA d4ed52660cbc43d03f1369d651fd90dfcddadefb20d161f26d0426b5a24009f5；另五原ADRN记录与R8 strict来源收据匹配，未取得REAL原块，不声称已补齐。61行 [role,owner,position,rect,两平面little-endian SHA,prior_missing] 紧凑JSON SHA 8f768d9f021de3d3b7d68041a7ae3659ef92214a7ba27ce8133e1eefbe732cba；四个812帧摘要固定在验收模块。无原图/题文发布。新候选沿用已验收的Windows私人联合运行，读取全体固定原ADRN/REAL/调色板，按上述45份原记录及5份严格补图收据实际复解，只在验收内存构造受限来源适配器，调用未修改的 SourceMapViewport.frame 并与独立二值alpha合成逐像素对照，真实Tk画面重放所有44回合。只限61个已核位置，现代玩家白菱形标记（不冒称原角色皮肤）、真实NPC图包，非完整私人地图包验证、非原客户端渲染；其余冻结模块不变，待CI，不发布。

## 原图答题视野与全量Windows重放验收通过

[#1549](https://github.com/chinaneedM/stoneage-rebuild/pull/1549) 候选 `da2a913f3b79f8886b13bda3933abd887dd0e03c`、预览 `f0e1cc0b3e8f129d6e0e988a1de1119878daceaa` 六项成功，合入 `96b6d803dc0ae387d822489010873a6d6d2d4e1e`，树 `b71a2e573e85e147261ffc955d8a5449ae2d91fe`。[Windows联合运行](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52937380306/job/163894783924) 实际复解50原图（45已有MAP09图、5严格缺图），28张原地图、61视野逐像素一致（含812四个本地独立见证）。带实际Tk地图/NPC渲染重复44回合398次答题、4次奖励、36次隔离角色位置变化、44次临时R2读回。完整[数值成功收据](../../research/recovered/STONEAGE-QUEST-QUIZ-FROZEN-PIXEL-20261231.json) blob `c98f0d8990242c168babc6754dbdcbcfce48c925`。受限验收来源，现代玩家标记，不是完整私人地图包、原客户端渲染器或自然路线、获票证明。答题独立功能工作包到此闭合；自然走廊另核[猜拳、入口出口及票券](STONEAGE-QUEST-JANKEN-ORIGINAL-20261231.md)，不无止境追加独立答题探针。
