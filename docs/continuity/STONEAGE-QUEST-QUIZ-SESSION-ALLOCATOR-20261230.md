# Original quiz session allocation — candidate 2026-12-30

Exact main 913ed103812dee2659c7a32cd7101181f6796583, accepted #1522 original confirmation and #1523 loader/pools. Execute original NPC_PlayerCheck body with synthetic cleanup return, explicit eight-slot NPC roster and scratch calloc. Eleven controls: first free slot0–7, full roster, two allocation failures. Compare complete 420-byte initialized session record and 100 history entries, exact ordered work field changes and selected slot. Numeric field-role identities will be measured, not copied from descendant. Original cleanup function is not executed; all actor association and memory allocation are synthetic. No actual quiz admission, ticket, question, network, warp, battle or save mutation. If allocator extent/ABI differs, report unknown and correct according to actual private receipt. CI pending.

## Original roster controls and reconciliation

The [independent job](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52612174153/job/162804962255) tested `8fcf89474b233f70e7ec91dba85ff23f02ac87ad` against #1523, tree `c1276d30b89bda511988b05d9c7c1741a6f5fbed`, all seven workflows passed. Original allocator instruction SHA256 `3e6d3a6d698aa5f383cbebb2101289c13a404ef79d5ee2f45c988fde0bd8c6fd`. The results below come from numeric job output, outside the exchange-only artifact.

* For each occupied prefix of length 0 through 7, the first free slot was selected. All eight records matched 420 bytes including 100 history entries set to −1. The original function requested player fields 88, 87, 89 cleared in order, followed by the chosen slot in 87 and the scratch session in NPC field 83 + slot. The separate answer callback read the same slot, history and NPC base. The role of 89 beyond this write remains open.
* A full roster caused no allocation request. Two injected calloc failures in the first and last slot requested one allocation each. All three returned zero with no association writes or record change. Each of the 11 controls reproduced twice. Cleanup, work fields and allocation were stubs.
* The integrated check now pins the instruction digest, roster, record length, full write order, base on failures and agreement with the independent answer callback. No natural session lifecycle or real memory management has been established.

## Verified main integration

[#1526](https://github.com/chinaneedM/stoneage-rebuild/pull/1526) passed seven workflows at `2772e1732ae0da28f56a19cfb2249f74f961c4e9`. [Joint job](https://github.com/chinaneedM/stoneage-rebuild/actions/runs/52676365766/job/163019524999) checked out `9d0887da43bda536f5e565ac42f5d1e296a23bf5`. Main `4ddce4b9d7a5be636c276a87fa72b0dddc660394` matches tree `4a63e78064dbcc0eac1fce8d308f159592893792`. Rechecked the numeric log rows independently against both validators. SHA256 for each ordered array uses the repository's sorted, compact JSON digest.

| Numeric observations | SHA256 |
| --- | --- |
| 11 allocator rows | `3cf018f3f425f52247dd3fd3b99202d48fa7f45fb26be70df509b631296ce67b` |
| 57 callback rows | `9a6992b6ce65931ca6a1de0e60761676322bbb603aa2a29f9309dc5a9369e493` |
| 22 pool records | `bb94dd5fa2d60474dfbee0d2d8e872f66a07991d396e7d5ef8ffdd401c839e42` |
| 548 shuffle observations | `487e7a8a7936f80d53e2f3dfe87ccfdc0e57184537e9030222391cf762ace121` |

All four are isolated tests. The results do not show real allocation, release or an uninterrupted quiz. See [the next score cross-check](STONEAGE-QUEST-QUIZ-SCORE-COVERAGE-20261230.md) for the separate link between shuffle and answer records.
