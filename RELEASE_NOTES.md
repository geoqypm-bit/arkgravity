# Antigravity-ohos-orbit v2.43.1

对齐 **Google Antigravity** 桌面稳定版 `2.43.1`（发布日期 `2026-12-24`），基于原鸿蒙移植基线（CHSY，https://sydxky.cn/detail.php?id=1840）构建。

## 本版更新内容

- **稳定通道切换与无损迁移**：`dist/paths.js` 切换至官方稳定通道目录 `antigravity`，`harmony.cjs` 启动时原子完成 `antigravity-dev → antigravity` 一次性迁移。
- **版本号对齐 Google 稳定版（已修复 `pack.info` 同步）**：`module.json` 与 `pack.info` 均同步更新为 `versionName: "2.43.1"`、`versionCode: 2043002`（可平滑覆盖旧版 `0.1.16` 与 `2043001`）。
- **彻底隐藏顶部冗余菜单栏（禁用 `Alt` 呼出）**：将 `autoHideMenuBar` 设为 `false` 并在启动与 `show` 时保持 `setMenuBarVisibility(false)`，按 `Alt` 键不再弹出顶部菜单栏，同时完整保留 `Ctrl+C/V/X/Z/A` 等应用菜单快捷键与粘贴桥接。
- **直接跟随谷歌上游工具链**：新增 `sync_google_upstream.sh`，支持通过 `patchelf` 直接重定位 Google 官方 Linux ARM64 `language_server` 与 `hub.zip`。
- **完整保留已验证增强**：4 幕 WebGL2 开屏动画 + 彩色→主题色一镜到底交接、Claude Studio UI、`ohos.ability.window.isMaximize: true` 全屏冷启动、`tool-env.cjs` 自动注入 `--jitless`、应用内 Releases 更新检查（指向 `geoqypm-bit/antigravity-ohos-orbit`）。

## 校验信息

- 文件名：`Antigravity_2.43.1_ohos_orbit.hap`（未签名，需自签名安装）
- 大小：`739,981,939` 字节（`705.70 MB`）
- 条目数：`5283`（全部 `ZIP_STORED`，`71` 个 `.so` 均已 4096 字节对齐）
- SHA-256：`e5df9022c1f44997123cf9aca774f9d8274e3ee9eb81175d3b1d990aa2d8b234`
