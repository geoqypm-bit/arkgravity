# ArkGravity

面向 HarmonyOS PC（2in1 / API 26）的桌面增强发行版与上游同步工具链，版本直接对齐 Google Antigravity 桌面稳定版（当前：`2.43.1` / `versionCode: 2043008`）。

## 核心特性

- **鸿蒙 PC 本机电脑控制（CUA）完整栈**：内置零依赖 `ark-cua-mcp.cjs`（9 个 `computer_*` 工具，支持 `logical` / `physical` / `normalized_1000` 坐标、内联截屏图像返回以及自签包 `code: 201` 时自动回退到 Electron `desktopCapturer` 本地回环桥）及零头文件 `native/ark-cua.c`（动态加载 `libohinput.so`、`libnative_display_manager.so`、`libimage_packer.so`、`libpixelmap.so`，已改用 `nanosleep` 零警告并用 `_exit(rc)` 规避 NDK `.fini_array` 退出段错误）。在 HiShell 运行 `bash build_cua.sh` 编译出 `native/ark-cua.bin` 后重打包即可自动打入并注册 `executableBinaryPaths`。
- **鸿蒙 PC 本机能力桥与可视化中心（不再是空壳）**：
  - 内置 `dist/ark-ohos-bridge.cjs` 并通过 `window.arkHarmony` 严格限权暴露给本地 Hub 主帧；接通 `setPermissionRequestHandler` 与 `setDisplayMediaRequestHandler`（保留 File System Access 默认检查）。
  - 点击左下角 **「鸿蒙能力」** 即可实时探测全盘/桌面/文档/下载目录、麦克风/摄像头/屏幕捕获与剪贴板状态，一键打开系统权限设置、重新授权项目文件夹、主屏截屏并复制剪贴板、开启长任务防休眠，以及一键接入 **DevBox MCP（`127.0.0.1:18765`）** 和 **海泰浏览器 CDP（`127.0.0.1:9222`，复用包内 `chrome-devtools-mcp` + `node.bin --jitless`）**。
- **全链路 ArkGravity 品牌统一**：系统资源表 `resources.index`（严格对齐 RestoolV2 无尾随 NUL 格式，`app_name` 与 `EntryAbility_label` 多语言）、窗口标题、托盘、`ipcHandlers.js` 提示弹窗、`hub.zip/main.js` 展示文案、Studio UI 译文以及 `TreeWalker` 动态替换器均统一为 **ArkGravity**；同时严格保留 `package.json` `name`、OAuth `antigravity://` 协议、IPC 通道与 protobuf schema 不变，确保零回归。
- **鸿蒙 PC 全量 18 项权限（默认开启）**：
  - 文件与目录：`READ_WRITE_USER_FILE`、`READ_WRITE_DESKTOP_DIRECTORY`、`READ_WRITE_DOCUMENTS_DIRECTORY`、`READ_WRITE_DOWNLOAD_DIRECTORY`、`FILE_ACCESS_PERSIST`。
  - 交互与辅助：`READ_PASTEBOARD`、`CUSTOM_SCREEN_CAPTURE`、`CONTROL_DEVICE`。
  - 媒体与外设：`MICROPHONE`、`CAMERA`、`ACCESS_BLUETOOTH`。
  - 网络与后台保活：`INTERNET`、`GET_NETWORK_INFO`、`GET_WIFI_INFO`、`KEEP_BACKGROUND_RUNNING`、`RUNNING_LOCK`、`SET_WINDOW_TRANSPARENT`、`PREPARE_APP_TERMINATE`。
  - 如需精简权限集，可在打包脚本中传入 `--minimal-perms`。
- **独立 `bundleName` 与平滑升级**：通过等长（27 字节）替换 `module.json`、`pack.info` 及 `ets/modules.abc` 全部 277 处引用并重算 Panda Adler32 校验和，包名统一为 `com.geohaprr.arkgravityohos`；`2043008` 可直接覆盖升级 `2043003` / `2043004` / `2043005` / `2043006` / `2043007`，并与早期 `com.example.antigravityhmpc` 沙箱隔离并存。
- **正式稳定通道（Stable）**：将 `dist/paths.js` 切换为官方稳定通道目录 `antigravity`，并在 `harmony.cjs` 启动时原子完成 `antigravity-dev → antigravity` 一次性无损迁移。
- **直接同步 Google 上游**：内置 `sync_google_upstream.sh`，基于 `patchelf` 重定位 Google 官方 Linux ARM64 包中的 `language_server` 至鸿蒙 glibc 兼容加载器（`agloader.bin` + 7 个 `libag*.so`）。
- **4 幕 WebGL2 开屏动画与一镜到底**：周期表 → Gemini 星标 → 官方彩色 A 标，`clearLogo → logoCleared` 零双影握手，飞行过渡期间彩色平滑过渡至主页主题色。
- **Claude Studio UI 与窗口体验**：深色中性主题、彻底隐藏顶部冗余菜单栏（禁用 `Alt` 呼出，保留全部快捷键）、`ohos.ability.window.isMaximize: true` 首帧全屏冷启动与原生窗口记忆修复。
- **运行环境增强**：`tool-env.cjs` 自动注入 `--jitless` 至 `NODE_OPTIONS`。
- **应用内更新检查**：非阻塞后台检查 `geoqypm-bit/arkgravity` 最新 Releases。

## 使用方式

### 1. 直接安装 Releases 成品包

从 [Releases](https://github.com/geoqypm-bit/arkgravity/releases) 下载对应版本的未签名 `.hap`，重新签名后安装（`versionCode: 2043008`，可平滑覆盖升级同包名旧版 `2043003` / `2043004` / `2043005` / `2043006` / `2043007`；若从早期 `com.example.antigravityhmpc` 迁移，请手动导出旧沙箱 `~/.gemini`）。

安装后点击左下角 **「鸿蒙能力」** 即可完成权限设置、文件夹重授权、截屏、防休眠以及 DevBox MCP / 海泰浏览器 CDP 一键接入。

### 2. 对现有鸿蒙 `.hap` 一键重打补丁

```bash
bash apply_patch.sh /path/to/Antigravity_0.1.16.hap HAP/ArkGravity_2.43.1_ohos.hap

# 可选：仅保留基础权限（默认开启全量 18 项 PC 权限）
# 默认会在覆盖输出包前自动备份至 HAP/Backup/，如需跳过可传入 --no-backup
bash apply_patch.sh /path/to/Antigravity_0.1.16.hap HAP/ArkGravity_2.43.1_ohos.hap --minimal-perms
```

### 3. 直接同步 Google 官方 Linux ARM64 新稳定版（在 HiShell 执行）

```bash
bash sync_google_upstream.sh \
  /path/to/base_ohos.hap \
  /path/to/antigravity-linux-arm64.tar.gz \
  2.44.0 2044000
```

依赖：`patchelf`、`node`、`python3`、`tar`（`.deb` 另需 `dpkg-deb` 或 `ar`）。

## 致谢与免责声明

- 感谢原鸿蒙移植作者 **CHSY** 的早期 glibc 加载器与打包方案灵感，原发布页：https://sydxky.cn/detail.php?id=1840 （基线 `0.1.16`）。
- 感谢 **Google Antigravity** 团队。
- 本项目仅用于个人学习与技术交流，所有重打包 `.hap` 均不含原始签名，请勿用于商业用途。
