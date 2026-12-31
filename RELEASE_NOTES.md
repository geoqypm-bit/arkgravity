# ArkGravity v2.43.1

对齐 **Google Antigravity** 桌面稳定版 `2.43.1`（发布日期 `2026-12-24`），基于原鸿蒙移植基线（CHSY，https://sydxky.cn/detail.php?id=1840）构建。

## 本版更新内容

- **真正可调用的鸿蒙 PC 本机能力桥（不再是权限空壳）**：
  - 新增 `dist/ark-ohos-bridge.cjs`（已注入 `dist/main.js` 与 `dist/preload.js` `window.arkHarmony`），所有 IPC 通道严格校验本地 Hub 主帧来源（拒绝 webview/子帧/外部源/SSH 远端窗口）。
  - 接通 `session.defaultSession` 的 `setPermissionRequestHandler`（仅本地 Hub 源放行音视频/剪贴板/通知/屏幕捕获/全屏）与 `setDisplayMediaRequestHandler`（通过 `desktopCapturer` 真正提供 `getDisplayMedia()` 屏幕捕获），刻意不设置 `setPermissionCheckHandler` 以完整保留 File System Access 默认行为。
  - **应用内「鸿蒙能力」中心**（左下角「设置」旁）：
    1. **实时权限与目录探针**：真实探测全盘公共目录 / 桌面 / 文档 / 下载可读写状态、麦克风/摄像头/屏幕捕获状态、剪贴板可用格式；提供「打开系统权限设置」「重新授权项目文件夹」（弥补隐藏顶部菜单栏后的入口缺失）「申请麦克风/摄像头」。
    2. **桌面效率与后台保活**：一键主屏截屏（保存至 `~/.gemini/antigravity/captures/` 并自动写入剪贴板，可直接 `Ctrl+V` 贴入对话）+ 长任务防休眠开关（`powerSaveBlocker('prevent-app-suspension')`，退出时自动释放）。
    3. **本机服务直连（MCP）**：实时探测 **DevBox MCP**（`127.0.0.1:18765/mcp`）与 **海泰浏览器 CDP**（`127.0.0.1:9222/json/version`），支持原子写入/移除 `~/.gemini/config/mcp_config.json`（保留用户已有配置）与一键重启生效；海泰浏览器自动复用包内自带的 `chrome-devtools-mcp` + `node.bin --jitless`。
    4. **快捷目录与工具链检查**：一键打开文档/桌面/下载/截屏/`~/.gemini`，并实时校验 `node` / `npm` / `python3` / `git` / `rg` / `curl` / `bash` / `chrome-devtools-mcp` 可用性。
- **关键底层修复（`resources.index` 零 NUL 结尾对齐）**：
  - 修复 RestoolV2 字符串池打包时多写入尾随 `\0` 的严重缺陷，确保全部 140 个字符串池条目与原版格式 100% 一致（0 尾随 NUL，空覆盖往返逐字节一致）。
- **全链路品牌统一为 ArkGravity**：
  - 系统级 `resources.index`（`app_name`、`EntryAbility_label` base/en_US/zh_CN）、窗口标题锁定、托盘、`dist/ipcHandlers.js` 权限提示弹窗、`dist/pc-main.cjs`（「关于 ArkGravity」）、`dist/pc-projects.cjs`、`harmony.cjs`、`index.html` 与 splash `aria-label`、`hub.zip/main.js` 展示字段、Studio 多语言译文及 `TreeWalker` 动态替换器全面统一为 **ArkGravity**。
  - 保留 `package.json` `name: "antigravity"`、OAuth `antigravity://` 回调、IPC 通道与 protobuf schema（`AntigravityProjectSchema`、`onAntigravityReady`），零回归。
- **鸿蒙 PC 全量 18 项权限默认开启**：
  - 文件与工作区：`READ_WRITE_USER_FILE`、`READ_WRITE_DESKTOP_DIRECTORY`、`READ_WRITE_DOCUMENTS_DIRECTORY`、`READ_WRITE_DOWNLOAD_DIRECTORY`、`FILE_ACCESS_PERSIST`。
  - 桌面交互与辅助操作：`READ_PASTEBOARD`、`CUSTOM_SCREEN_CAPTURE`、`CONTROL_DEVICE`。
  - 外设与多模态：`MICROPHONE`、`CAMERA`、`ACCESS_BLUETOOTH`。
  - 网络与后台保活：`INTERNET`、`GET_NETWORK_INFO`、`GET_WIFI_INFO`、`KEEP_BACKGROUND_RUNNING`、`RUNNING_LOCK`、`SET_WINDOW_TRANSPARENT`、`PREPARE_APP_TERMINATE`。
  - 全部 `user_grant` 权限均配置完整中英文申请说明（精简模式可传 `--minimal-perms`）。
- **独立 `bundleName` 与平滑升级**：
  - 包名统一为 `com.geohaprr.arkgravityohos`（`ets/modules.abc` 全部 277 处引用已同步并重算 Panda Adler32 `0x97a103e9`）。
  - `versionName: "2.43.1"`、`versionCode: 2043005`，**可平滑覆盖升级已安装的 ArkGravity `2043003` / `2043004`（保留登录态与对话记录）**；与早期旧包名 `com.example.antigravityhmpc` 为不同沙箱，可并存安装。
- **完整保留既有增强**：官方稳定通道 `antigravity`（启动原子迁移 `antigravity-dev → antigravity`）、彻底隐藏顶部菜单栏（禁用 `Alt` 呼出）、`ohos.ability.window.isMaximize: true` 全屏冷启动、4 幕 WebGL2 开屏动画与一镜到底、Claude Studio UI、`tool-env.cjs` 自动注入 `--jitless`、`sync_google_upstream.sh` 直连谷歌上游与 Releases 更新检查。

## 能力边界说明（透明披露）

- `READ_WRITE_USER_FILE`（全盘文件）、`CONTROL_DEVICE`（键鼠注入）等属于鸿蒙受限 ACL 权限：自签安装能否在系统设置出现并生效取决于本机签名/系统策略；应用内已完整接通 **「重新授权项目文件夹」**（`ohos.fileShare` 持久化）与 **DevBox MCP** 作为可靠路径。
- `git-remote-https` 在当前沙箱内因系统安全策略限制无法直接由 `git` 拉起；建议在 HiShell 或配置好 SSH 的环境中执行 `git push`。

## 校验信息

- 文件名：`ArkGravity_2.43.1_ohos.hap`（未签名，需自签名安装）
- 版本：`2.43.1`（`versionCode: 2043005`）
- 大小：`740,028,204` 字节（`705.75 MB`）
- 条目数：`5284`（全部 `ZIP_STORED`，`71` 个 `.so` 均已 4096 字节对齐）
- SHA-256：`676ca3142c4f862d663243cd2d97763708b0552bf45348b8d2b97533d1c37f9a`
