# QUEST_STORY｜mixed25 原始 GMSV 四个 PE 文件节再验（2027-01-02）

## 本轮实际重新取得的原件

从个人 Library 取回完整父档 `stoneage-preserved-mixed25-original.rar`，大小 **361,255,180 B**，本轮重新计算 SHA-256 为 `d71e2e6766e8eac9f3fd1a8d3ab910b4b903daaf5f26f4077f07660d0102faa5`，与历史来源收据一致。父档为 RAR4、非 solid。

父档目录中确有原成员 `SA2.5服務端/gmsv/gmsv.exe`，预期 **1,897,867 B**，RAR 头记录 CRC32 `6e31b63a`，压缩体量 **605,893 B**。既有完整成员 SHA-256 `d5b08dbcbf9e8736ba8598e38e5901f123d2bff544a9cae53a9ff88ce1971e00` 仅作为历史预期值；本轮没有取得可验证的完整成员。

## 本轮提取结果：失败边界明确

本轮使用 libarchive 3.7.4 的 RAR reader，从该父档实际提取 GMSV。解压输出 **1,835,008 B** 后返回 `File CRC error`（返回码 -30），比成员预期长度少 **62,859 B**。该前缀 SHA-256 为 `363201c00f57bd1b12e777d0c30e47d4151cebab78239970b2ed8d25a615f72d`，**不是完整 GMSV**，不得作为完整二进制、不得传给要求完整 SHA 的原生探针。

## 四个文件节逐字节复验

虽然成员尾部未能完整解出，但 PE 头及四个有文件内容的节均落在已成功读取的前缀范围内。本轮按 PE 节表的原始文件偏移与原始大小重新切片，计算得到：

| 节 | RVA | 原始偏移 | 原始大小 | SHA-256 | 与先前完整 GMSV 收据 |
|---|---:|---:|---:|---|---|
| `.text` | `0x1000` | `0x400` | 1,418,752 | `2a42c0ce1951b0963898e2a5c95be920b8eb3b42bf329b012ba03a6d4ebcd11d` | 一致 |
| `.data` | `0x15c000` | `0x15aa00` | 213,504 | `f30026ba6ed6212b59cdf580fed718610c70af47f03c6d41ac65f35fc5a5ae95` | 一致 |
| `.rdata` | `0x191000` | `0x18ec00` | 105,984 | `c2740af5992a885b4d4ba14c988525ff7fa3b3329e973d87d628a28d6b5c0611` | 一致 |
| `.idata` | `0x1c32000` | `0x1a8a00` | 3,072 | `4838a3158456bd0a8eee76a8a666fa67222d5e3b432a87f50906f0b2c64ae0d4` | 一致 |

四节 SHA 与既有 WORLD37-R2A 对先前独立完整 GMSV 的四节 SHA **全部一致**。这次是从当前已重新验过父 RAR 中重新提取、重新计算，不是复制历史结果。原始字节不进入公开仓库，只公开尺寸、偏移和摘要。

## 仍未闭合的部分

PE COFF 头指向符号表偏移 **1,742,336**，符号数 **5,210**，符号表理论结束偏移 **1,836,116**；当前提取前缀在 **1,835,008** 结束，因此还缺符号表末尾 **1,108 B**，后续字符串表也完全不可用。故本轮 `objdump -t` 无法读取符号表。四个 PE 文件节复验成功，不等于完整 GMSV SHA/CRC 通过，也不等于可以重新定位全部符号或执行动态探针。

## 对任务旗标研究的实际意义

- 已重新确认混合 2.5 父档本身及其 GMSV 成员身份；四个文件节（包括完整 `.text`）与先前已验完整 GMSV 的节摘要一致。
- 可将既有固定地址/代码窗口的来源资格继续限定在这四个精确节内；不把本轮失败的成员尾部补猜成原始字节。
- 本轮没有执行 GMSV，没有重跑 `REQUEST/ACCEPT` 或 `CLEAN` 原生探针，没有观察玩家存档、持久化或真实任务完成。
- `NOWEVENT/ENDEVENT` 的自动写入与清除顺序、`GetItem` 成功/失败返回路径，仍需完整成员或可验证的独立解档结果，不能仅凭固定后期源码模型推定为 mixed25 的实际部署行为。

## NEXT

使用独立 RAR4 解档器（7-Zip/UnRAR）从同一父档提取完整 `gmsv.exe`，或取得单独保管的完整文件；必须同时通过 **1,897,867 B、RAR CRC32 `6e31b63a`、完整 SHA-256 `d5b08dbcbf9e8736ba8598e38e5901f123d2bff544a9cae53a9ff88ce1971e00`**。通过后，重跑既有只读 `REQUEST/ACCEPT` 与 `CLEAN` helper 探针，明确区分调用者传入、引擎自动写入、helper 实际写入和持久化。不得使用当前截断前缀执行完整程序探针。

机器收据：[`STONEAGE-QUEST-GMSV-PE-SECTIONS-REVERIFICATION-20270102.json`](../../research/recovered/STONEAGE-QUEST-GMSV-PE-SECTIONS-REVERIFICATION-20270102.json)。既有四节基准：[`STONEAGE-STAGE-A-WORLD37-R2A-ORIGINAL-COMPILED-CAPTURE-TAIL-STATIC-R1.json`](../../research/recovered/STONEAGE-STAGE-A-WORLD37-R2A-ORIGINAL-COMPILED-CAPTURE-TAIL-STATIC-R1.json)。
