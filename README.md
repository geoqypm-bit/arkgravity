# ArkGravity

面向 HarmonyOS PC（2in1 / API 26）的桌面增强发行版与上游同步工具链，版本直接对齐 Google Antigravity 桌面稳定版（当前：`2.43.1`）。

## 核心特性

- **正式稳定通道（Stable）**：将 `dist/paths.js` 切换为官方稳定通道目录 `antigravity`，并在 `harmony.cjs` 启动时原子完成 `antigravity-dev → antigravity` 一次性无损迁移（完整保留对话历史、登录态与插件）。
- **直接同步 Google 上游**：内置 `sync_google_upstream.sh`，基于 `patchelf` 重定位 Google 官方 Linux ARM64 包中的 `language_server` 至鸿蒙 glibc 兼容加载器（`agloader.bin` + 7 个 `libag*.so`），无需长期依赖第三方移植包更新节奏。
- **4 幕 WebGL2 开屏动画与一镜到底**：周期表 → Gemini 星标 → 官方彩色 A 标，`clearLogo → logoCleared` 零双影握手，飞行过渡期间彩色平滑过渡至主页主题色。
- **Claude Studio UI 与窗口体验**：深色中性主题、彻底隐藏顶部冗余菜单栏（禁用 `Alt` 呼出，保留全部快捷键）、`ohos.ability.window.isMaximize: true` 首帧全屏冷启动与原生窗口记忆修复。
- **运行环境增强**：`tool-env.cjs` 自动注入 `--jitless` 至 `NODE_OPTIONS`。
- **应用内更新检查**：非阻塞后台检查 `geoqypm-bit/arkgravity` 最新 Releases（建议每月 1~2 次跟进稳定版）。
- **品牌避嫌重命名**：窗口标题、页面标题、侧栏品牌文案、发行包名与独立 `bundleName` 统一为 **ArkGravity**（`com.geohaprr.arkgravityohos`，通过等长替换 `module.json`、`pack.info` 及 `ets/modules.abc` 全部 277 处引用并重算 Panda Adler32 校验和，可与旧版 `com.example.antigravityhmpc` 共存安装）。

## DevBox MCP 接入指南

受限于鸿蒙 PC 沙箱与签名策略，推荐通过 **DevBox MCP** 安全调用 DevBox 管理的 Python / Java / Rust / Go / Clang / HarmonyBrew：

1. 打开 DevBox 客户端，开启右上角 **MCP** 服务（默认 `http://127.0.0.1:18765/mcp`）。
2. 在 `~/.gemini/config/mcp_config.json` 中写入：

```json
{
  "mcpServers": {
    "devbox": {
      "url": "http://127.0.0.1:18765/mcp"
    }
  }
}
```

## 使用方式

### 1. 直接安装 Releases 成品包

从 [Releases](https://github.com/geoqypm-bit/arkgravity/releases) 下载对应版本的未签名 `.hap`，重新签名后安装（`versionCode: 2043003`，可平滑覆盖旧版 `0.1.16` / `2043001` / `2043002`）。

### 2. 对现有鸿蒙 `.hap` 一键重打补丁

```bash
chmod +x apply_patch.sh sync_google_upstream.sh
./apply_patch.sh /path/to/Antigravity_0.1.16.hap

# 可选：测试桌面目录与剪贴板扩展权限
./apply_patch.sh /path/to/Antigravity_0.1.16.hap --extra-perms
```

### 3. 直接同步 Google 官方 Linux ARM64 新稳定版（在 HiShell 执行）

```bash
./sync_google_upstream.sh \
  /path/to/base_ohos.hap \
  /path/to/antigravity-linux-arm64.tar.gz \
  2.44.0 2044000
```

依赖：`patchelf`、`node`、`python3`、`tar`（`.deb` 另需 `dpkg-deb` 或 `ar`）。

## 致谢与免责声明

- 感谢原鸿蒙移植作者 **CHSY** 的早期 glibc 加载器与打包方案灵感，原发布页：https://sydxky.cn/detail.php?id=1840 （基线 `0.1.16`）。
- 感谢 **Google Antigravity** 团队。
- 本项目仅用于个人学习与技术交流，所有重打包 `.hap` 均不含原始签名，请勿用于商业用途。
