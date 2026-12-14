# Vendored port stack (GPL-3.0-or-later)

These trees are copies of the public repositories the Android port is assembled
from. They are not modified here except where a file says so. Each keeps its own
`LICENSE`; the combined native library is distributed under GPL-3.0-or-later.

| Tree | Upstream | Pinned commit |
| --- | --- | --- |
| `x86-recomp-lifter` | https://github.com/Plastiquewind/x86-recomp-lifter | `2d446ef3bcef53a799fbb4d4b5843444f611732e` |
| `android-win32-d3d9-host` | https://github.com/Plastiquewind/android-win32-d3d9-host | `ca32e334c7785b64448dfe3fcc9d186c35c7a1d7` |
| `android-port-build` | https://github.com/Plastiquewind/android-port-build | `3bf981450552aa0139bb540f01c2dbf5437c7a71` |
| `android-port-native-libs` | https://github.com/Plastiquewind/android-port-native-libs | `de0f4572d29b22d63dbe9f2daa0b4e728677295b` |
| `android-port-launcher` | https://github.com/Plastiquewind/android-port-launcher | `8ac7e5bda5b2c4fad1925e7939ad17da5b00ede4` |
| `android-port-app` | https://github.com/Plastiquewind/android-port-app | `60444cbf488c0d7f8d3a8c07d5d378bfe1678687` |

The host also vendors MojoShader, dlmalloc and FSR 1 under
`android-win32-d3d9-host/reference/`; see its `THIRD_PARTY_NOTICES.md`.

The lifted C under `generated/` is produced at build time from the player's own
`deadspace2.exe` and is not committed.
