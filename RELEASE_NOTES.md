# ArkGravity v2.43.1

对齐 **Google Antigravity** 桌面稳定版 `2.43.1`（发布日期 `2026-12-24`），基于原鸿蒙移植基线（CHSY，https://sydxky.cn/detail.php?id=1840）构建。

## 本版更新内容

- **品牌重命名为 ArkGravity**：窗口标题栏、HTML `<title>`、侧栏品牌文案、发行包名与仓库更新检查器统一为 **ArkGravity**（`geoqypm-bit/arkgravity`）。
- **独立 `bundleName`**：通过等长（27 字节）替换 `module.json`、`pack.info` 及 `ets/modules.abc` 全部 277 处引用并重算 Panda Adler32 校验和（`0x97a103e9`），包名已统一为 `com.geohaprr.arkgravityohos`，可与旧版 `com.example.antigravityhmpc` 并存安装。
- **稳定通道切换与无损迁移**：`dist/paths.js` 切换至官方稳定通道目录 `antigravity`，`harmony.cjs` 启动时原子完成 `antigravity-dev → antigravity` 一次性迁移。
- **版本号对齐 Google 稳定版（已同步 `pack.info`）**：`module.json` 与 `pack.info` 均同步更新为 `versionName: "2.43.1"`、`versionCode: 2043003`（可平滑覆盖旧版 `0.1.16` / `2043001` / `2043002`）。
- **彻底隐藏顶部冗余菜单栏（禁用 `Alt` 呼出）**：将 `autoHideMenuBar` 设为 `false` 并在启动与 `show` 时保持 `setMenuBarVisibility(false)`，按 `Alt` 键不再弹出顶部菜单栏，同时完整保留 `Ctrl+C/V/X/Z/A` 等应用菜单快捷键与粘贴桥接。
- **直接跟随谷歌上游工具链**：新增 `sync_google_upstream.sh`，支持通过 `patchelf` 直接重定位 Google 官方 Linux ARM64 `language_server` 与 `hub.zip`。
- **完整保留已验证增强**：4 幕 WebGL2 开屏动画 + 彩色→主题色一镜到底交接、Claude Studio UI、`ohos.ability.window.isMaximize: true` 全屏冷启动、`tool-env.cjs` 自动注入 `--jitless`、应用内 Releases 更新检查。

## 校验信息

- 文件名：`ArkGravity_2.43.1_ohos.hap`（未签名，需自签名安装）
- 大小：`739,982,486` 字节（`705.70 MB`）
- 条目数：`5283`（全部 `ZIP_STORED`，`71` 个 `.so` 均已 4096 字节对齐）
- SHA-256：`75fb6bf3d548bd7fb84b30131dcd5b8d7deeb4bd64ef7b4b9950a840cef3a86a`
