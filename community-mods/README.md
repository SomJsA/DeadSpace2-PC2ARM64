# 社区 MOD · Community mods

[投稿 MOD · Submit a mod](https://github.com/SomJsA/DeadSpace2-PC2ARM64/issues/new?template=mod.yml)

投稿会创建公开 Issue。请写明原作者、项目页、授权方式、效果、冲突和测试情况。请勿上传原版游戏文件、付费资源、私人日志或可执行程序。审核通过后，维护者将获授权的数据包加入本目录。清单初始为空。

在支持此功能的启动器中打开「扩展管理 → 投稿 MOD」，刷新列表，点选作品后核对作者和大小，确认后再下载。导入后请到「社区 MOD」手动启用。已有本地文件仍可直接通过「社区 MOD」导入。

Submissions open a public GitHub issue. Include the original author, project page, permission to redistribute, what changes, any conflicts and what you tested. Do not upload game files, paid assets, private logs or executable code. A maintainer reviews submissions before adding authorized packages to this directory. The catalog starts empty.

In a compatible launcher, open **Extensions → Submit a mod** and refresh the list. Check the author and size before confirming the download. Enable imported entries in **Community mods**. Local imports remain available offline.

## 维护清单 · Maintaining the catalog

Each reviewed entry in [index.json](index.json) uses a unique lowercase `id` matching `[a-z0-9][a-z0-9_-]{0,47}`, a `title` and `author` of up to 80 characters each, a positive integer `bytes`, a lowercase `sha256` digest of the exact file, a positive integer `issue` linking to the submission in this repository, and an `ext` of `zip`, `tpf` or `str`. Store the package in `packages/<id>.<ext>`. No third-party download URLs are accepted in the catalog.

Use schema 1 and a maximum of 100 entries. Keep the UTF-8 index under 128 KiB and each package below 90 MiB. Update the file and index together. Credit the author and retain license documents. A submission alone never authorizes automatic installation.

