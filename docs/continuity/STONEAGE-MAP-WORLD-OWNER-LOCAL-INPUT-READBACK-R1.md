# MAP_WORLD — owner-local runtime source and eight server-view Tk readback

Main f2b0287e, tree 45442f79, #890 all 8 CI passed. Actual R5 replay run 49530839025 job 152494408202: 4 warps, 4 destination moves/reopens, 12 independent server rectangles, 20 blocked moves. Public replay no private pixels and no actual Tk.

## Private source transfer now complete

Temporary branch 0717f4df, run 49532506485 job 152500188623 success, artifact 16876905389. The transfer used verified recovered25 whole carrier SHA d71e2e6766e8eac9f3fd1a8d3ab910b4b903daaf5f26f4077f07660d0102faa5. Ciphertext 15054709 B SHA b1e5cbad09dec43697ae77414db94643d592d80f3a3f62ad17abb37b859f67f4. Successfully decrypted owner-local; plaintext 15054129 B SHA 887403e939b555a13c1d5633de6730126b6b98574fa517691d155f36e82a1b90, 4972 unique ZIP files, CRC all passed. Private Library libfile_3454d0f5982c8191b38e77af2b78857a backing file file_000000007f808206acabfcd4f0e2db3c, StoneAge-Map-World-R1-Verified-Runtime-Inputs-Private.zip. Runtime directories match fixed-bundle layout. Four original DAT hashes match R4. 3000 DAT 135008 B SHA 3337fb536f3e0938527ac3f6a650427424c20e3a824aae0eb17192fdd177013e, 150x150. No raw asset bytes in Git.

## Actual eight private pixel + original server layout Tk readbacks

Exact reader Git blob 110eaa8e5b9ab0adfa4ba240e85b722901275a9a, local SHA 1ee51ba62a6f022b2f2ec6e68f806636a9d711181158408a7e293a177324bab3. Read exact independent LS2MAP files, full pinned SHA, dimensions, both planes. Compare each actual 17x17 rectangle to client DAT planes, zero differences. Use same projection/compositing algorithm and reader, draw actual 960x640 Tk canvas on Xvfb, capture screen RGB and compare byte-for-byte. All eight pass; no actual coordinator invocation locally or original renderer claim.

| floor | center | distinct image keys | placements | Tk RGB SHA256 |
|---|---|---:|---:|---|
|1000|98,45|150|299|edfb1fb2a60fc6c19f54468f19e2d23c559d2eb0b6a146c960864c2a52a8faba|
|1000|98,46|150|298|e8f327eea77cec112732037e92e75945fab43425346421d4fc4b41547145c246|
|2000|57,48|109|306|174df203a193c673c6193d5180de65fecb7b1cca8d871be49aa0ccbc46af399d|
|2000|57,49|110|306|d00af401c8bcd5300720205d2fa9e3f0f5112e5dcc6c92c7aae9079191e370a6|
|3000|90,60|219|306|65dd57fc4d6a71290966cdfe561475a41f60ce068e901cfac08670704971619d|
|3000|91,60|224|309|01acdd241b47eed835f687b6b2351b7abd545317ed1cf45393f71c4c29a732d6|
|4000|80,91|169|313|f7f3808d7dcd6249b7a09e0b9d7a454f74682feb1f37293cfa45b95d496a3514|
|4000|80,92|162|313|3867fe7b37e8919247825790b7d1f12a0e96446c04c65b142fe6a7774a35009b|

Local direct Git DNS fails. Separate temporary source pack branch uses actual R5 runtime replay with audit-hook read tracing plus visual metadata initialization, then git archive of tracked code and accessed tracked public metadata. No proprietary input bytes, no private images, no unrelated huge research metadata selected by default. Next source archive must be independently verified and owner-local full application facade + actual desktop + private source run. #891 bundle launcher pending final CI. Do not declare full-map or native renderer acceptance.
