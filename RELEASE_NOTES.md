# Antigravity-ohos-orbit v2.43.1

对齐 **Google Antigravity** 桌面稳定版 `2.43.1`（发布日期 `2026-12-24`），基于原鸿蒙移植基线（CHSY，https://sydxky.cn/detail.php?id=1840）构建。

## 本版更新内容

- **稳定通道切换与无损迁移**：`dist/paths.js` 切换至官方稳定通道目录 `antigravity`，`harmony.cjs` 启动时原子完成 `antigravity-dev → antigravity` 一次性迁移。
- **版本号对齐 Google 稳定版**：`module.json` 更新为 `versionName: "2.43.1"`、`versionCode: 2043001`（可平滑覆盖旧版 `0.1.16`）。
- **直接跟随谷歌上游工具链**：新增 `sync_google_upstream.sh`，支持通过 `patchelf` 直接重定位 Google 官方 Linux ARM64 `language_server` 与 `hub.zip`。
- **完整保留已验证增强**：4 幕 WebGL2 开屏动画 + 彩色→主题色一镜到底交接、Claude Studio UI、隐藏顶部冗余菜单栏、`ohos.ability.window.isMaximize: true` 全屏冷启动、`tool-env.cjs` 自动注入 `--jitless`、应用内 Releases 更新检查（指向 `geoqypm-bit/antigravity-ohos-orbit`）。

## 校验信息

- 文件名：`Antigravity_2.43.1_ohos_orbit.hap`（未签名，需自签名安装）
- 大小：`739,981,761` 字节（`705.70 MB`）
- 条目数：`5283`（全部 `ZIP_STORED`，`71` 个 `.so` 均已 4096 字节对齐）
- SHA-256：`df1f306bf27ff3173e06b870695c45d1d208b2b6d5d47e37d72a9e3b5b61ee45`
