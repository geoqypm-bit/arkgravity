# ArkGravity v2.43.1

对齐 **Google Antigravity** 桌面稳定版 `2.43.1`（发布日期 `2026-12-24`），基于原鸿蒙移植基线（CHSY，https://sydxky.cn/detail.php?id=1840）构建。

## 本版更新内容

- **修复启动阶段 `hubContents` TDZ 崩溃（`2043007`）**：修复 `patch_full.py` 在 `dist/utils.js` 第 `1188` 行过早引用尚未声明的 `const hubContents` 导致的 `MAIN ReferenceError utils.js:1188:5`，改为通过顶层函数 `getHubWebContents(win)` 安全绑定 `did-finish-load` 标题重写，并在 `apply_patch.sh` 校验阶段新增 TDZ 防回归检查。
- **鸿蒙 PC 本机电脑控制（CUA）完整栈就绪**：
  - 新增 `native/ark-cua.c`（零第三方头文件依赖，`dlopen` 动态调用 `/system/lib64/ndk/` 下的 `libohinput.so`、`libnative_display_manager.so`、`libimage_packer.so`、`libpixelmap.so`）与一键编译脚本 `build_cua.sh`。
  - 新增零依赖 stdio MCP Server `dist/ark-cua-mcp.cjs`（已打包进 HAP），提供 9 个标准工具：`computer_screen_info`、`computer_request_auth`、`computer_screenshot`（同时返回内联 base64 图片）、`computer_click`、`computer_move`、`computer_drag`、`computer_scroll`、`computer_key`、`computer_type`（支持 `logical` / `physical` / `normalized_1000` 坐标换算）。
  - 在应用内 **「鸿蒙能力」** 中心新增 **「本机电脑控制 (CUA)」** 卡片，支持实时状态探测、申请鸿蒙输入注入授权（`OH_Input_RequestInjection`）与一键开关 `ark-cua` MCP。
- **彻底清零左上角与 `ets/modules.abc` 残留品牌名**：
  - `dist/utils.js` 新增 `forceArkTitle()`，在窗口 `show` / `ready-to-show` / `did-finish-load` 及 350ms 后强制重写原生标题栏为 `ArkGravity`，解决鸿蒙 `AppWindow.SetTitle` 吃掉初始标题的问题。
  - `ets/modules.abc` 等长替换最后 2 处 UI `Antigravity` 字样（托盘 `hoverTips` 与文件夹授权提示）并重算 Panda Adler32（`0xa317030d`），校验结果：**`0` 处残留 `Antigravity`**。
- **真正可调用的鸿蒙 PC 本机能力桥**：
  - `dist/ark-ohos-bridge.cjs`（10 个限权 `ark:*` IPC 通道）+ `session.defaultSession` 音视频/剪贴板/屏幕捕获放行（保留 File System Access 默认检查）。
  - 应用内 **「鸿蒙能力」** 中心整合：全盘/桌面/文档/下载/麦克风/摄像头/屏幕捕获/剪贴板实时探针、打开系统设置、重新授权项目文件夹、一键截屏并复制剪贴板（支持 `desktopCapturer` → `ark-cua` 自动降级）、长任务防休眠开关、DevBox MCP 与海泰浏览器 CDP 一键接入。
- **鸿蒙 PC 全量 18 项权限默认开启**：覆盖全盘文件、桌面/文档/下载、持久化授权、剪贴板、截屏、辅助操作（`CONTROL_DEVICE`）、麦克风、摄像头、蓝牙、Wi-Fi 与后台保活；`resources.index` 严格对齐 RestoolV2 无尾随 NUL 格式。
- **版本与平滑升级**：`bundleName` 为 `com.geohaprr.arkgravityohos`，`versionName: "2.43.1"`、`versionCode: 2043007`（可平滑覆盖 `2043003` / `2043004` / `2043005` / `2043006`）。

## 启用本机电脑控制（CUA）

本包已内置编译好的原生执行器 `libs/arm64-v8a/ark-cua.bin`（`39,296` 字节，ELF64 AArch64，动态链接 `/lib/ld-musl-aarch64.so.1` 与系统 `/system/lib64/ndk/` 4 个官方库）并登记进 `module.json` `executableBinaryPaths`。签名覆盖安装 `2043007` 后，在「鸿蒙能力」里点 **「申请辅助操作授权」** 与 **「一键开启」** 并重启即可生效。

## 校验信息

- 文件名：`ArkGravity_2.43.1_ohos.hap`（未签名，需自签名安装；已内置 `ark-cua.bin`）
- 版本：`2.43.1`（`versionCode: 2043007`）
- 大小：`740,086,817` 字节（`705.80 MB`）
- 条目数：`5286`（全部 `ZIP_STORED`，`71` 个 `.so` 均已 4096 字节对齐）
- SHA-256：`b7a20ff9e5361c937e3a65e00ab7c830ab27a306ca8612e111e6c415b4ea4031`
