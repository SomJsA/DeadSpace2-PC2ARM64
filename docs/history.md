# 早期源码历史

这里保留了补录起点之前的 31 次本地提交顺序和原始时间。下表简写来自本地原提交，远端提交经过源码筛选，哈希另计。本地的原始提交和工作区证据单独留存。仅涉及本地交付物的提交在此保留说明。

| 序号 | 日期 | 本地原提交 | 说明 |
| --- | --- | --- | --- |
| 1 | 2026-12-14 | 3aa02cd88c59 | chore: private local repository for the DS2 Android arm64 candidate |
| 2 | 2026-12-14 | f401c3fc298f | feat(android): arm64-v8a signed internal APK reading the real BIGH packs and VP6 containers through SAF + JNI |
| 3 | 2026-12-14 | 463de795533d | feat(aot): lift the real PC asset-key hash and run it on ARM64 inside the APK, track function tables |
| 4 | 2026-12-14 | 74477a047000 | feat(device): prove SAF->JNI->core and the lifted PC code on a real arm64 device, final APK |
| 5 | 2026-12-14 | 8a366111d2bb | fix(docs): keep the delivered APK hash in sync and document why arbitrary-directory import is not used |
| 6 | 2026-12-14 | 5cda9dc96264 | feat(android): add import-to-local, Wi-Fi upload import and local external read |
| 7 | 2026-12-15 | f3097777366f | test(device): validate the real 9.9 GB data on the OnePlus test device, add first-chapter roadmap |
| 8 | 2026-12-15 | a9e26ac16c57 | probe(aot): measure the PC startup chain and its host dependencies (M1 groundwork) |
| 9 | 2026-12-15 | 38d9a94c7fbc | exec(aot): run the lifted PC entry point in a host harness (M1 step) |
| 10 | 2026-12-15 | 6516f656990e | fix(aot): map the PE at its image base and pop stdcall arguments (M1 round 3) |
| 11 | 2026-12-15 | d6bd5eed59e0 | fix(host): return success from critical-section init, trace CRT entries (M1 round 4) |
| 12 | 2026-12-15 | 3be0822d42c9 | fix(aot): guest heap bounds and MEMSET32, lift 576 startup functions (M1 round 5) |
| 13 | 2026-12-15 | 8c67ec407d9d | feat(port): adopt the upstream Win32/D3D9 host stack and start the full lift |
| 14 | 2026-12-15 | e26ec2756b80 | lift(port): complete the full deadspace2 image lift (80,323 functions) |
| 15 | 2026-12-15 | 9d4dd257a18a | build(port): first arm64 libds2.so from the full lift (GLES configuration) |
| 16 | 2026-12-15 | a7e301d83592 | feat(port): first on-device boot reaches D3D9, trap on an unlifted interior entry |
| 17 | 2026-12-15 | 04b1eb4e766a | feat(port): game runs on device at 30 fps - window, D3D9, DInput, intro movie |
| 18 | 2026-12-15 | 4bc5802f5b61 | docs(deliverables): add DS2Game APK hash and round 9 runtime facts to README |
| 19 | 2026-12-15 | 08a17427eb0a | feat(port): virtual keyboard forwarding, overlapped Winsock shims, GL trace tooling |
| 20 | 2026-12-15 | d53e228beec5 | docs(round10): summary json, README/SHA256SUMS for APK c9c782c4 |
| 21 | 2026-12-15 | 40b927949413 | fix(render): disable host EXT_buffer_storage ring vertex path for DS2, real UI on screen |
| 22 | 2026-12-15 | e4128b455f60 | docs(round12): deterministic UI entry, blind menu navigation to save-scan screen, frame-1000 trace |
| 23 | 2026-12-15 | 9984749c7251 | debug(text): trace PS 1D385A1B atlas draws, dump 8 MojoShader-failing vertex shaders (corrupt CTAB) |
| 24 | 2026-12-15 | dc2061963db4 | fix(shader): translate 8 corrupt-CTAB vertex shaders via CTAB strip + synthetic table, trace shows glyphs are drawn then dimmed |
| 25 | 2026-12-15 | 6f746b6601c1 | docs(round14): fix finalize script, update SHA256SUMS and README for APK 64ce8248 |
| 26 | 2026-12-15 | e11a306cd36e | debug(render): skip-dim experiments show menu labels are never drawn (UI skin only), add VOID_SKIP_PS / VOID_SKIP_DARK_68 |
| 27 | 2026-12-15 | dd770537b2e9 | docs(round16): blind-navigate and map all five main-list items on device |
| 28 | 2026-12-15 | dc0058466636 | docs(round17): real 181MB user VP6 playback completes from menu, readable in-engine diagnostic text, item3 settings, item5 EXIT |
| 29 | 2026-12-15 | 564d321ca964 | feat(game): NEW GAME loading works, implement volume LockBox, lower movnti, reach real opening in-engine rendered frames |
| 30 | 2026-12-15 | 45261a3ff0c9 | docs(round19): stage handoff, reproduce intro then deterministic SIGSEGV on poisoned VM context 0xDEAD0000 |
| 31 | 2026-12-15 | 71ce7565fb45 | docs(round19): correct current APK size in deliverables README to 45,802,075 B |
