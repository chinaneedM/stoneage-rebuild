# Remaining 67 original PC map asset gaps — 2026-12-19

Based on main 469de77c230f359b8fa29d6d008fa1ce4933348f and actual #1042 source job 155830576825. 50 remaining client DATs, 17 server-only maps with 463 distinct missing image aliases; 147 held independently. The 17-map derived subrecord is pinned (a86e80e8540ef7ba8f6bc6f375933ce60d087021); #1043 may archive the complete receipt separately. Source-side replay of all 50 original client hashes and alias sets; strict original pixel decode and prior equivalent duplicate qualification; separate visual and collision gap sets. Scan complete retained effective TW10/CN50 catalogs and TW85 repair-to-native index; native-only aliases not scanned. Match is metadata candidate only, not pixel or collision equivalence. No raw assets, no production changes. CI pending. Independent of #1043 stack result.

Next: prioritize floors with full catalog coverage, actual physical ADRN and REAL pixel decoding, then explicit per-floor collision reconstruction as applicable. Do not claim original 2.5 native behavior or invent missing event layers.

## Actual catalog acceptance

#1044 merged e10f6df2b1ce2c4bd05cfbef377aad39b4941432, 5/5 checks, job155833227419. 2518 requested, 1584 CN50 effective, 2518 TW85 repair join, zero TW10 and zero absent from all saved catalogs. Full derived receipt `research/recovered/STONEAGE-MAP-WORLD-RESIDUAL-67-CATALOG-CI-20261219.json` blob fa45a0de6a1aa96ac20335feaf2e385f2e308621. 44 client + 7 server floor gap sets also covered by CN50. Physical original ADRN/REAL qualification now submitted separately: actual 557 TW85 and 413 CN50 file rehash; all physical matches for requested aliases; held ambiguous patch references, strict pixel checks, separate per-floor candidate coverage. No pixel equivalence to recovered25 or new arrivals claimed. Both jobs pending.

## CN50 workflow correction

Original PR #1045 head 447e85d144cc8d928565a06a40eee6ab3258cf5b run50504360739/job155834449928 was still invoking the old 155-alias command; it cannot count as 2518 validation, regardless of its outcome. Replace test and module command with residual_2518_pixels --version cn50. Actual TW85 job155834449601 independently passed all 2518; source code unchanged. Recheck required after correction.
