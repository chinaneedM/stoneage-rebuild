# StoneAge durable multi-repository architecture R1

**2026-11-29 — User approved architecture; implementation and data migration NOT COMPLETE.** This infrastructure supersedes the repeated full-atlas Library snapshot practice. It does not change historical scope, evidence levels, module closure or copyright controls.

## 1. Repository topology
- `chinaneedM/stoneage-rebuild` (existing public): project constitution, continuity, historical chronology, common ID schemas, source registry, cross-module references, immutable dependency lock and integration validation. Existing history remains intact.
- `chinaneedM/stoneage-pet` (proposed public): PET module schema, qualified redistributable metadata, code, tests, atlas generator and source-qualified field indices. First pilot only. No historical proprietary images or source clients.
- `chinaneedM/stoneage-assets` (proposed **private**): resource manifest, access policy, immutable content-addressed objects only where lawful custody/hosting is established, package recipes and validation receipts. Restricted originals must not be public or copied to Git without rights review. Secrets/keys are managed outside Git; encrypted bytes do not become public-safe merely by encryption. If a resource cannot lawfully or technically reside in GitHub, retain it in an authorized private local/off-Git object store with a verified manifest and independent backup.
- Future repositories stoneage-npc, stoneage-equipment, stoneage-world, stoneage-quest, stoneage-gameplay and application repositories are deferred until needed and explicitly allowed under the existing module gate. No premature creation of all modules.
- Cross-repository dependency keys: repository full name, immutable commit SHA, manifest version, stable research ID, source version key, object SHA-256 and size. No branch-tip-only production dependency. Distinguish source identities and official entities.

## 2. Storage constraints and policy
GitHub ordinary Git rejects files >100 MiB; push limit 2 GiB. GitHub recommends small repositories (ideally <1 GB, strongly recommends <5 GB); Git LFS Free account has 10 GiB storage and 10 GiB monthly bandwidth, shared across repositories. Splitting repositories is modularity, not quota evasion; no paid plan or bulk LFS adoption assumed. Official documentation:
- https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github
- https://docs.github.com/en/repositories/creating-and-managing-repositories/repository-limits
- https://docs.github.com/en/billing/concepts/product-billing/git-lfs

Use exact SHA-256 content identity for deduplication, retain original container digest and member metadata. Do not confuse same member content with exact same ZIP container: reassembled ZIP bytes may differ from original; preserve original containers if required for provenance/custody. For additive derived archives, retain independently reconstructable recipes and prior version manifests; do not store each full snapshot again. No bulk copying 18 GB of duplicate data. Preserve original acquisition receipts, encryption/decoder dependencies and license/permission. Never commit keys, access tokens, credentials, private keys or personal saved-state data. Do not use public Actions artifacts as private object storage. Private hosting does not itself confer rights. No user data deletion or billing changes.

## 3. Initial inventory and validated pilot
See machine-readable aggregate `research/recovered/STONEAGE-STORAGE-INVENTORY-R1.json`. Full recursive Library listing /石器时代: 1,769 files across 9 pages, 18,636,711,341 bytes. 602 ZIPs / 18,275,836,475 bytes; 76 files >=100,000,000 bytes. PET-labelled names/paths 417 files /15,288,502,084 bytes. Filename categories are provisional, not content/rights classification. Two PEM files flagged for special custody, contents not accessed. No deletion, upload of private assets to Git, or full exact deduplication yet.

Actually retrieved R121/R123/R124 overlay. SHA-256 and ZIP CRC passed for all three. All 49,411 R121 members SHA-256 equal to R123 same-name members (497,707,065 uncompressed bytes; 186,564,194 compressed member bytes in R121). R123 adds three members, R124 overlay four with zero path conflicts. This supports baseline + additive overlays at member-content level only; original containers' hashes are separate; savings across all Library unmeasured. No new pet data. 

## 4. Migration gates
1. Owner creates first two repositories and grants connector access. Verify actual visibility, permissions, default HEAD and absence of conflicting contents. Current tool can edit existing repos but exposes no create-repository operation or verified large binary transport; do not pretend creation/transport succeeded.
2. Build private inventory by exact content hash and source provenance, classify every object as ORIGINAL_RETAIN, DERIVED_REBUILDABLE, REDUNDANT_CONFIRMED, RESTRICTED_SECRET_EXTERNAL, or UNCLASSIFIED_HOLD. Unknown -> hold. Private manifest includes all filenames/locators; public only safe aggregate/derived receipts. Keep object ids stable.
3. Test harmless synthetic data end to end, including retrieval from destination using independent method, digest/size check, access denial from public context, no secret exposure, no billing. If transfer not supported, owner-assisted local workflow (official Git/Git LFS within checked quotas or authorized external store).
4. Pilot migrate PET safe code/data into new public module; retain main source paths and commit history; compare exact source blob and run same tests from pinned refs. Separate authorized restricted originals from rebuildable atlas; create baseline and overlay chain. No source deletion yet.
5. Migrate batch by batch. Validate each object by independent download SHA256, size, dependency graph and replay of relevant derived views. Mark verified only for actual retrieved bytes. Reconcile unique/duplicate counts, maintain independent backup. Any source unavailable or rights unclear stays HOLD. 
6. Cleanup only after verified migration and restoration, retention review and separate explicit approval for destructive operation. Keep at least independent backup of irreplaceable original bytes. No automatic deletion.
7. Finish storage infrastructure, then return to PET R124 residual field/asset/browser gates; NPC locked. 

## 5. Continuity
Main remains authority. PR767 R124 and PR768 retained unmerged, main R23. Architecture PR is separate; no pet acceptance implied. Pin a new dependency lock only after new repos actually exist. Current archive blob c89e0e33537990aa2132b47c40fef49a985a935c (2709173 bytes) immutable. Stage A 7 PARTIAL+2 OPEN, Stage B/wiki GATED, R79 paused, overall UNKNOWN. NEXT owner repository creation and access check; no migration completed.


## 6. Public repository supersession and access gate (owner confirmation)

Both new repositories actually exist and are public. The earlier proposed private visibility of stoneage-assets is superseded. It holds only public-safe manifests, independently authored tools and redistribution-authorized objects. Restricted originals must be held outside public Git, with lawful custody, exact hash references and independent backup; owner-assisted local storage is an option but not yet verified. No public repository receives prohibited assets or secrets. Do not silently publish encrypted proprietary archives. No paid service assumed.

PET main initial HEAD 719945d17fa523ea1094a66dffed0b9b9bab35d7; assets main initial HEAD e57d88e5bbd0cb94776884c4dcfc06fffdc8fe58. Both contain README.md only. Account metadata says push/admin; actual PET tree write failed 403 from integration, so new repo installation access is not confirmed. Owner needs to add both repos to existing GitHub App authorization. No successful new-repo commit, no transfer, no deletion. First migration is previously public safe PET metadata and audit code mirrored at pinned R124 candidate SHA, followed by exact readback and tests. Preserve source branch until verified cutover, then designate a single write authority, not parallel divergent copies. For resource dedup and work dedup follow STONEAGE-MODULE-RESTORATION-WORKFLOW-R1.md. 


## 7. Actual bootstrapped repositories

Owner granted access. PET c512f2509d785937ec4a3597beb8b2e439026514 (12 safe public historical files verified by Git blob equality) and ASSETS ccda7ebbaf7a643729fde7fdf96581d71f0b1382 (one synthetic 256-byte object verified by exact base64 readback). See immutable dependency lock and protocol §32. Do not confuse the successful small object test with large-file transport, original asset migration, or private resource custody. The assets manifest references three external package hashes only. General binary fetch rejects non-UTF8; base64 file read works for fixture. Current public-only topology remains; no source data deletion. The prior sections record historical plans and blockers, not current access state. 


### Verified selected public import extension

PET main 955437c898b74d61ea6dc528507fd0a6266e0983 contains all 61 selected R94–R124 report/receipt paths plus R122 audit program, total 62 source files / 382020 bytes, independently verified exact Git blobs against pinned R124 candidate. This supersedes the initial twelve-file mirror count, not its authority boundary. Remaining public dependencies and older research history are not yet migrated as a complete standalone module. No actual commercial resource bytes migrated. See dependency lock. Do not repeat these 62 imports absent a changed pinned source or integrity issue.


## 8. Verified R1 storage rollout — 2026-11-29

PR769 merged at def74cf76f612c430378b9372c2a51c868e8e809; targeted work-reuse CI passed. Current immutable archive remains blob c89e0e33537990aa2132b47c40fef49a985a935c (2709173 bytes).

PET main 46643c158c699b7bf7bdc4bb6c39b42d4342d053 has 81 source payload files (562501 bytes) and six support README/manifests. These comprise the verified R94–R124 batch (62), R24 report/tool/receipts (6) and R25 recipes/fixtures/receipts (13). All R24/R25 Library source items were re-read and compared exactly with destination. No full ZIP or proprietary game asset bytes were published. Governance main remains the canonical PET write authority; PET is a verified mirror only.

ASSETS main cbb188d30df2d02563f24d37d50376be21d9954e indexes 14 off-Git objects totaling 347912162 bytes: R24 index + ten asset packages, plus R25-V1/V2/V3 full index snapshots. Exact SHA/size and dependency chain are recorded; R24 historical SHA/CRC readback passed. The binaries themselves were not moved. Small synthetic 256-byte Git transport works; large binary transport and independent owner-controlled custody remain unverified. No paid storage or cleanup.

R24 extraction/integration is complete as a candidate; Node VM 11/11, real browser false. R25 overlay scripts/fixtures/receipts are mirrored without the redundant full ZIPs; two R25-V2 arithmetic conflicts and fourteen R25-V3 source gaps remain. No official closures. PR767/768 remain unmerged; PET acceptance and write-authority cutover remain locked. No deletion.

## 9. Byte-exact PET atlas recovery — 2026-12-01

The R94–R121 derived atlas snapshots comprise 28 original ZIP containers totaling 5,211,695,532 bytes. The two verified recovery bundles below total 10,404,316 bytes. Each ZIP was restored from the owner-controlled archive and matched the original byte count and SHA-256; all ZIP members passed CRC. Every recovered original SHA-256 also matches a tracked receipt in the pinned PET project tree at `cd4979dd8594f99838e97d1c7c201abdc64eeb38`. Historical reports retain their original ZIP names and provenance.

| Bundle | Versions | Bytes | SHA-256 |
|---|---|---:|---|
| `StoneAge-PET-R94-R114-Exact-Recovery-20261201.zip` | R94–R114 | 8,860,894 | `13d3ce445d9ca434a46d4bc03052f6cdc55faee5a072db8f58ed1064b67e0b39` |
| `StoneAge-PET-R115-R121-Exact-Recovery-20261201.zip` | R115–R121 | 1,543,422 | `ae6dc7b9c78e8af052b0b83a12f8f428f852bfd48d5e98cbc6ba699f090bf89b` |

Recovery uses the full `StoneAge-PET-R123-WAYI-Events.zip` as a common base. Its 194,908,192 bytes have SHA-256 `0ef83c9b85ca009aa7624492060c26ef33c948d1858cb8dd839a2929e84ea7d5`. The base is available in the working collection and as two validated segments in the owner's private StoneAge archive. Each small bundle is available in both locations under the exact name above. The existing `R123-Recovery.txt` covers joining the segments. Each bundle includes `INDEX.json` with every original filename, size and SHA-256, and `RESTORE.txt` with the Zstandard `--patch-from` command. The R124 overlay remains a separate dependency for the R124 candidate.

Read back both the base and the required bundle before reusing a historical snapshot. Use its original filename and verify the resulting ZIP against `INDEX.json` and the existing PET receipt. Protect the base and both recovery bundles during cleanup. For new derived atlas deliveries, record the exact base and delta rather than retaining a new long-lived full snapshot for every revision. Unique acquisition originals remain under the custody rules above. This entry records storage and replay only.

## 10. Shared asset storage for subsequent modules — 2026-12-02

Every authorized module uses the same shared asset inventory and authorized private custody. Module repositories or module directories version code, qualified structured data, source and asset references, extraction recipes, and tests. Git may carry independently authored or explicitly redistribution-authorized assets of appropriate size. Public `stoneage-assets` records shareable hashes, sizes and recipes. Custody locators, source clients, original commercial pixels, animations, map resources and audio belong in the owner-controlled archive when custody is authorized.

| Module information | How it relates to stored assets |
|---|---|
| Pets, NPCs and player characters | Keep their own identities, version and source bindings. Reuse verified sprite, action, palette or sound assets through the shared inventory. |
| Maps | Keep versioned area and placement records and reference shared tiles, objects and audio. Preserve unique source map or carrier bytes where required for evidence. |
| Quests, skills and equipment | Version release-qualified rules, prerequisites, effects and rewards. Reference existing NPC, map, item, icon, animation and sound records where the source supports the association. |

For each asset batch, inventory the source carrier and member, preserve source identity, and compare exact SHA-256 and size with the shared inventory before exporting or archiving another copy. Reuse the unique bytes across modules. Keep distinct regional, version, rights and entity records even when bytes agree. Retain genuinely distinct originals and the dependencies needed to re-read them. The private inventory can organize paths by module or source archive while retaining shared objects by content identity.

Run large extraction jobs and inspection builds in temporary storage. Keep the original carrier or a verified base and versioned deltas, together with the tool revision, input hashes, manifest and reconstruction instructions. Full derived viewers, test builds and release exports can be rebuilt when needed. The ChatGPT file collection is for handoff or selected backup, with durable project state and asset recovery available independently of a conversation.

On the first asset batch of an authorized module, establish the expected unique-byte growth and confirm the proposed custody and recovery of a representative asset before scaling up. On later batches, verify changed inputs and actual new assets rather than repeating unchanged checks. Record unique bytes added, bytes reused by references, and remaining archive or access gaps. A verified backup must be read back against the expected hash and opened or replayed as appropriate. If recovery or custody is unresolved, retain the affected source and record the gap. The PET archive experiment in §9 demonstrates savings on repeated builds. Capacity for distinct future modules depends on their actual source bytes.

At offline runtime, load the assets required for the current area, entity or scene. Bound decoded-image, map and audio caches as the relevant systems are implemented. Runtime memory and archive storage are measured independently.

This policy applies within the existing module order and acceptance gates. The common storage method is available before each authorized module starts.
