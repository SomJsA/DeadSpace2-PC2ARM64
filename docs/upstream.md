# Upstream projects and acknowledgements

DeadSpace2-PC2ARM64 uses Plastiquewind’s shared recompilation stack. Its lifting tools and compatibility host build on phys-winner’s The Void and Heroes V ports through the Unreal Tournament 3 port. The Batman: Arkham City Android port factored this work into reusable components. [Compatibility host history](https://github.com/Plastiquewind/android-win32-d3d9-host) · [Unreal Tournament 3 port](https://github.com/phys-winner/pc_decomp_ut3) · [Arkham City Android port](https://github.com/Plastiquewind/BatmanArkhamCityRecomp)

## Shared port components

| Component | Role | Upstream |
| --- | --- | --- |
| `x86-recomp-lifter` | Static x86-to-C recompilation and build-time analysis | [Plastiquewind/x86-recomp-lifter](https://github.com/Plastiquewind/x86-recomp-lifter) |
| `android-win32-d3d9-host` | Win32 and Direct3D 9 compatibility code adapted for the mobile hosts | [Plastiquewind/android-win32-d3d9-host](https://github.com/Plastiquewind/android-win32-d3d9-host) |
| `android-port-build` | Android build, packaging and test tooling | [Plastiquewind/android-port-build](https://github.com/Plastiquewind/android-port-build) |
| `android-port-launcher` | Shared Android launcher components | [Plastiquewind/android-port-launcher](https://github.com/Plastiquewind/android-port-launcher) |
| `android-port-app` | Shared Android game activity utilities | [Plastiquewind/android-port-app](https://github.com/Plastiquewind/android-port-app) |
| `android-port-native-libs` | Source and build recipes for the shared Android native library stack | [Plastiquewind/android-port-native-libs](https://github.com/Plastiquewind/android-port-native-libs) |

The `ext/` index records the pinned commits. Each upstream tree carries its own license, and the native-library manifest records the revisions used by its build recipes. [Pinned repositories](../ext/README.md) · [Native library source manifest](../ext/android-port-native-libs/dependencies-sources.json) · [Native library notices](../ext/android-port-native-libs/THIRD_PARTY_NOTICES.md)

## Other upstream projects

| Project | Use in DS2 | Source and notices |
| --- | --- | --- |
| pcrecomp | The lifting tools use a snapshot with Android port fixes | [Original upstream](https://github.com/sp00nznet/pcrecomp) · [Android port fixes](https://github.com/Plastiquewind/pcrecomp/tree/android-port-fixes) · [Lifter attribution](../ext/x86-recomp-lifter/THIRD_PARTY_NOTICES.md) |
| MojoShader | The graphics host translates Direct3D shader bytecode using an adapted snapshot | [icculus/mojoshader](https://github.com/icculus/mojoshader) · [Graphics host notices](../ext/android-win32-d3d9-host/THIRD_PARTY_NOTICES.md) |
| Marker Patch by Wemino | Reference and adapted features for selected PC fixes, including anti-aliasing and subtitle scaling | [Wemino/MarkerPatch](https://github.com/Wemino/MarkerPatch) · [License text](../work/r41/assets/MarkerPatch-LICENSE.txt) |
| SMAA | Android’s SMAA 1x anti-aliasing option | [iryoku/smaa](https://github.com/iryoku/smaa) · [License text](../work/r41/SMAA-license.txt) |
| LiveContainer | Separately installed app used to run the iOS LC build | [LiveContainer upstream](https://github.com/LiveContainer/LiveContainer) |
