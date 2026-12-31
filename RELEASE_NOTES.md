# ArkGravity v2.43.1

对齐 **Google Antigravity** 桌面稳定版 `2.43.1`（发布日期 `2026-12-24`），基于原鸿蒙移植基线（CHSY，https://sydxky.cn/detail.php?id=1840）构建。

## 本版更新内容

- **全链路品牌统一为 ArkGravity**：
  - 系统级 `resources.index`（`app_name`、`EntryAbility_label` base/en_US/zh_CN）全部重写为 `ArkGravity`，轻启商店、系统设置、桌面图标与任务栏均统一显示 **ArkGravity**。
  - Electron 与渲染端全面统一：窗口标题锁定、错误/授权弹窗、`dist/tray.js`、`dist/main.js`、`dist/pc-main.cjs`、`dist/pc-projects.cjs`、`harmony.cjs`、`index.html` 与 splash `aria-label`、`hub.zip/main.js`（`app.name` / `app.description` / `productNameShort` / `appName`）以及 Studio 多语言译文全部改为 **ArkGravity**。
  - 升级前端动态替换器（`TreeWalker` 遍历，跳过代码块/输入框/消息正文与协议 URL），安全覆盖侧栏左上角及设置面板中的残余品牌字样。
  - 保留 `package.json` `name: "antigravity"`、OAuth `antigravity://` 回调、IPC 通道与 protobuf schema（`AntigravityProjectSchema`、`onAntigravityReady`），确保登录、数据目录与远端通讯零回归。
- **鸿蒙 PC 全量 18 项权限默认开启（对标并超越 ChatGPT / DSHM 移植）**：
  - **文件与工作区**：`READ_WRITE_USER_FILE`（全盘公共文件）、`READ_WRITE_DESKTOP_DIRECTORY`（桌面）、`READ_WRITE_DOCUMENTS_DIRECTORY`（文档）、`READ_WRITE_DOWNLOAD_DIRECTORY`（下载）、`FILE_ACCESS_PERSIST`（持久化授权）。
  - **桌面交互与辅助操作**：`READ_PASTEBOARD`（剪贴板）、`CUSTOM_SCREEN_CAPTURE`（截屏）、`CONTROL_DEVICE`（辅助操作/鼠标键盘注入）。
  - **外设与多模态**：`MICROPHONE`（麦克风）、`CAMERA`（摄像头）、`ACCESS_BLUETOOTH`（蓝牙音频）。
  - **网络与长时运行**：`INTERNET`、`GET_NETWORK_INFO`、`GET_WIFI_INFO`、`KEEP_BACKGROUND_RUNNING`、`RUNNING_LOCK`、`SET_WINDOW_TRANSPARENT`、`PREPARE_APP_TERMINATE`。
  - 全部 `user_grant` 权限均在 `resources.index` 中配置了完整清晰的中英文申请说明（如需精简模式可传 `--minimal-perms`）。
- **独立 `bundleName` 与版本升级说明**：
  - 通过等长（27 字节）替换 `module.json`、`pack.info` 及 `ets/modules.abc` 全部 277 处引用并重算 Panda Adler32 校验和（`0x97a103e9`），包名统一为 `com.geohaprr.arkgravityohos`。
  - `module.json` 与 `pack.info` 同步更新为 `versionName: "2.43.1"`、`versionCode: 2043004`，**可平滑覆盖升级已安装的 ArkGravity `2043003`（保留登录态与对话记录）**；与早期旧包名 `com.example.antigravityhmpc` 为不同沙箱，可并存安装。
- **稳定通道切换与无损迁移**：`dist/paths.js` 切换至官方稳定通道目录 `antigravity`，`harmony.cjs` 启动时原子完成 `antigravity-dev → antigravity` 一次性迁移。
- **彻底隐藏顶部冗余菜单栏（禁用 `Alt` 呼出）**：将 `autoHideMenuBar` 设为 `false` 并在启动与 `show` 时保持 `setMenuBarVisibility(false)`，完整保留 `Ctrl+C/V/X/Z/A` 等快捷键与粘贴桥接。
- **直接跟随谷歌上游工具链**：内置 `sync_google_upstream.sh`，支持通过 `patchelf` 直接重定位 Google 官方 Linux ARM64 `language_server` 与 `hub.zip`。
- **完整保留已验证增强**：4 幕 WebGL2 开屏动画 + 彩色→主题色一镜到底交接、Claude Studio UI、`ohos.ability.window.isMaximize: true` 全屏冷启动、`tool-env.cjs` 自动注入 `--jitless`、应用内 Releases 更新检查。

## 安装后本地能力启用建议

1. 打开 **系统设置 → 应用 → ArkGravity**，按需开启：**全盘文件访问**（含桌面/文档/下载）、**剪贴板**、**截屏**、**辅助操作**、**麦克风**、**相机**。
2. 如需本地编译/脚本工具链，推荐启用 **DevBox MCP**（默认 `http://127.0.0.1:18765/mcp`）。
3. 如需浏览器自动化直连，可启动海泰浏览器调试端口 `127.0.0.1:9222`。

## 校验信息

- 文件名：`ArkGravity_2.43.1_ohos.hap`（未签名，需自签名安装）
- 版本：`2.43.1`（`versionCode: 2043004`）
- 大小：`740,002,781` 字节（`705.72 MB`）
- 条目数：`5283`（全部 `ZIP_STORED`，`71` 个 `.so` 均已 4096 字节对齐）
- SHA-256：`d46a49671da3f4574a739bc8209fb6ec33e9003aadd35a00dab3c9f079cc976d`
