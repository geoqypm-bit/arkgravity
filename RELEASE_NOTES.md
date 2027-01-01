# ArkGravity v2.43.1

对齐 **Google Antigravity** 桌面稳定版 `2.43.1`（发布日期 `2026-12-24`），基于原鸿蒙移植基线（CHSY，https://sydxky.cn/detail.php?id=1840）构建。

## 本版更新内容

- **2043019 彻底解决开屏视频抽帧/卡顿（硬解 Level 4.2 + 零拷贝 `texSubImage2D` + 120Hz 精确帧步进）与首页后延迟申请权限**：
  - 根因定位：此前 `VID_042_120fps_4K.mp4` 为 `3036×2160` H.264 **Level 6.0**，超出鸿蒙硬件 VDEC 解码上限并触发 CPU 软解掉帧。切换为完整未剪辑的 `1518×1080` H.264 **Level 4.2** 母带（`2.6 MB`、`59.86 fps`，`2.0x` 精确映射 `119.72 fps` 满帧 120Hz），并在 `harmony.cjs` 开启第 7 项 GPU 开关 `enable-accelerated-video-decode`。
  - **开屏 120fps 零卡顿管线**：`loadedmetadata` 阶段预热硬件 VDEC 与 GPU 纹理；改用 `requestVideoFrameCallback` 严格按新帧触发零拷贝 `gl.texSubImage2D`（消除每帧重分配显存）；开屏期间自动暂停 `#ag-ambient-stage` 82 颗粒子循环（`childList` 监听移除后立即唤醒）；Studio UI 提前至 `350ms` 初始化完成，给第三幕让出全部主线程与 GPU 预算。
  - **未授权权限改为进入首页后 `900ms` 申请**：`preload.js` 暴露 `window.arkHarmony.notifySplashComplete()`，开屏结束（正常着陆/淡出/`ESC 跳过`）立即通知 `ark-ohos-bridge.cjs` 的 `ark:splash-complete`；取消此前 `2500ms` 抢跑弹窗，改为进入首页稳定缓冲 **`900ms`** 后一次性巡检申请未授权权限（保留 `15s` 兜底定时器与单次执行防重）。
- **2043018 直接内嵌官方 120fps H.264 变形母带视频 + WebGL2 白底反混色抠像 + 官方透明 PNG Logo**：
  - 将官方 `VID_042_120fps_4K.mp4`（`3036×2160`、`4.142s`、`4.1 MB`）与透明 `ark-agy-logo.png`、`ark-gemini-star.png` 直接以 `ZIP_STORED` 无压缩写入 `hub.zip`。
  - 开屏第三幕改由隐藏 `<video>` 通过 `fetch` → `Blob URL` 硬件解码真实 120fps 视频（裁剪精确 `1:1` 像素正方形 `u∈[0.23, 0.77], v∈[0.24, 0.999]` 去除顶部黑边），经 WebGL2 白底反混色抠像着色器实时合成为深空透明图层（零灰影、零白边、完全 1:1 复刻原视频），并保留 `sdArchCanopy` 自动回退。
  - 首页欢迎图标与开屏飞行 Hero 统一改为真实 `<img src="./ark-agy-logo.png">`（隐藏原生被遮罩的 `.home-greeting-mark`），彻底修复首页 AGY 图标消失问题。
- **2043017 视觉实测 1:1 `sdArchCanopy` 开屏、彻底清零 Claude 橙与 `--primary` 覆盖、官方彩色首页 Logo、苹果风无框圆角侧栏**：
  - **开屏 1:1 逆序 3D 曲面拱形 (`sdArchCanopy`)**：采用与官方 `agPath` 一致的 4 条三次贝塞尔 S 曲线圆润拱脚 + 宽圆顶部穹顶与柔和哑光着色，通过 6 帧 PNG 接触表（`m = 0.00 → 0.90`）肉眼逐帧核验后再打包，彻底告别尖角/倒置/重影/粗管子。
  - **彻底清零 Claude 橙 & `--primary` 强覆盖**：清除 `style.css`、`styles/*.css`、`runtime/dock.js` 中全部 `#d97757` / `#e08261` / `#e08668` / `#c6613f` / `#c9866e` / `#e89578` / `#f2b097` / `rgba(217, 119, 87, ...)`，并移除 `claude-dark` / `claude` / `obsidian-dark` / `obsidian` 四套主题对 `--primary` 的强制覆写（真实 HAP 解包校验：0 处 Claude 橙、0 处 `--primary: #... !important`），设置页开关、聊天框描边、链接、底栏胶囊与动态极光/粒子全部真正跟随系统设置强调色。
  - **首页官方彩色 A 标**：`logoInk` 设为 `"original"`，新增 `upgradeHomeGreetingLogo()` 将首页欢迎图标替换为与 App 图标及开屏完全一致的官方蓝/绿/黄/红渐变 `agPath` SVG。
  - **苹果风无框圆角侧栏**：移除 `+ 新建对话` 按钮及外层容器的错位描边/阴影，侧栏导航与会话行统一为 `10px` 柔和圆角与浅层悬停高亮。
- **2043016 1:1 比例 3D 曲面膜开屏、动态极光+粒子跟随主题强调色、首页居中与彻底透明放通**：
  - 开屏 `sdMembrane` 放大至与官方 `uArchTex` 1:1 匹配（`peakH = 1.76`、`radius: 0.96 → 1.26`、`pExp: 0.56 → 0.72`、`thick = 0.135`、边缘圆角 `0.036`、`72` 步安全步进），变形时长延长至 `1.45s`（`t: 3.00 → 4.45`）更丝滑清晰。
  - **彻底遵循系统设置强调色 (`--primary`)**：解除 `html` 上对 `--primary` 与 `--background` 的硬编码覆盖，`--ag-cs-accent`、热力图、`编排 •` 激活态、光束热力条、动态极光球与 120fps 粒子色盘全部实时读取并跟随 `--primary`（`MutationObserver` 监听主题切换自动刷新）。
  - 在 `.agy-shell` / `.agy-sheet` 作用域下将 `--background: transparent !important` 彻底放通，同时保护设置弹窗/对话框/菜单/下拉列表保持不透明 `#121722`；中间层 `#ag-ambient-stage` 同时承载 **双轨动态极光渐变 + 120fps 交互粒子连线尾迹**。
  - 首页欢迎标题与用量统计卡片改为水平居中对齐。
- **2043015 修复 `sdMembrane` 倒置与中段消失帧、透出中间层 120fps 粒子画布**：
  - 修复开屏 `morphProg` 中 `rotX(-pitch)` 导致的倒置（改为 `rotX(+pitch)` 并对穹顶 `z` 坐标垂直居中），同时将 `yScale` 下限抬高至 `0.22`、改用 **64 步 Lipschitz 安全步进**（`0.45 * min(xScale, yScale)`），并通过 CPU 逐帧射线校验确认红顶黄肩蓝脚朝上且无消失帧。
  - 放通 `.bg-background` / `main.bg-background` / `[data-testid="sidebar-split"]` / `[data-testid="aux-pane-split"]` / `.agy-inset-shell` 等中间层宿主容器为透明（保留侧栏、输入框、气泡、统计卡片与弹窗不透明），使 `#ag-ambient-stage` 中间层 120fps 粒子画布在首页与对话页完整透出；同步提升粒子亮度与连线清晰度（82 颗粒子、连线 alpha `0.34`、尾迹 alpha `0.78`）。
- **2043014 视觉层级、无缝顶栏、120fps 交互粒子、连续 3D 曲面膜开屏、去 Claude 残留配色与全盘权限补充**：
  - **开屏动画重写为连续 3D 曲面膜 (`sdMembrane`)**：移除此前 4 根粗胶囊 `sdTent` 与 `wStar` 双重曝光交叉淡化，改为单表面超椭圆星形曲面膜在 3D 空间内连续抬升、旋转 45°、俯仰立起、前后双脚自然闭合，并采用柔和哑光光照与顶部彩虹冠渐层（零重影、零畸变，收尾无缝切换至官方 `Path2D(agPath)` A 标）。
  - **全盘权限 (`manual_settings` ACL)**：在 `repack_hap.js` 中新增 `ohos.permission.ACCESS_USER_FULL_DISK`（API 22+ `manual_settings`，对应鸿蒙 PC 系统设置中的「允许访问全盘文件」开关）与 `ohos.permission.FILE_ACCESS_PERSIST`（去重后总计 **19 项权限**），同步更新 `ark-ohos-bridge.cjs` 的设置引导文案。
  - **无缝顶栏与中间层 120fps 交互粒子**：将 `#ag-ambient-stage` 移至 `document.body` 首子节点（`z-index: 0`，移除 `mix-blend-mode: screen`），`#root` 提升为 `z-index: 1`，使前景正文、卡片与对话框严格浮于粒子层之上；顶栏改为透明融合（首页浮动、对话页柔和渐变过渡）；原鼠标光晕升级为轻量零 `shadowBlur` 的 2D Canvas 120fps 交互粒子与连线尾迹（自动在隐藏标签页或内嵌浏览器孔洞时暂停 `requestAnimationFrame`）。
  - **清理 Claude 橙色残留 & 精调压缩图标与上下文阈值**：将 `编排 •` 按钮、`Gemini Neon` 轨道图标、压缩按钮默认强调色及热力条高亮从 `#d97757` / `#e08261` 统一改为 AGY 蓝（`#60A5FA` / `#4285F4`）；拉大压缩按钮上下箭头与中间横线的间距并收敛悬停位移，避免与 Claude 图标混淆；上下文预警阈值统一调整为 **80–90% 黄橙色（`#fbbf24` / `#f59e0b`）、90–100% 红色（`#f87171` / `#ef4444`）**。
- **2043013 终极打磨：1:1 逆序 3D 光线步进开屏、像素级官方 A 标、120fps 动态极光鼠标追光、OOP 光栅化与启动自动鉴权**：
  - 开屏 `morphProg` 重写为 **3D 光线步进（Raymarched SDF）变形着色器**（1:1 逆序还原参考视频：Gemini 四角星 → 4 脚圆润山峰 → 4 脚熔合为 2 脚 → 像素级精确 `archAtlas` 官方 A 标贴图交叉溶解），彻底消除左下/右下角畸变与交接跳色。
  - 新增 **120fps GPU 合成动态背景层 `#ag-ambient-stage`**（`mix-blend-mode: screen` + 双轨道慢速极光 + `28px` 微点阵 + `requestAnimationFrame` + `translate3d` 零重绘鼠标追光），穿透内层 `#0B0E14` 容器覆盖首页与所有对话页，并自动避开内嵌浏览器孔洞。
  - `harmony.cjs` 新增 `enable-oop-rasterization`（共 6 项安全 GPU 加速开关，保留原生 120Hz VSync）。
  - `ark-ohos-bridge.cjs` 启动 `2.5s` 后自动巡检并申请所有未授权的运行时权限（麦克风、摄像头、`ark_cua_napi.node` 输入注入授权）。
- **CUA 极速低延迟重构 + 批处理工具 `computer_batch`（`2043012`）**：
  - 缩短原生 `ark-cua-napi.c` 按键/点击/滚轮间隔（点击 `24ms`、组合键 `30ms`），`ark-ohos-bridge.cjs` 启动后后台预热 `dlopen` 并缓存 `cuaAuthorized` 跳过重复鉴权 IPC，长文本（`≥4` 字符或中文）直接走剪贴板粘贴。
  - `/capture` 新增 `inline: true` + `saveToDisk: false` 内存直出 base64（默认 `1440×960` / `q=78`），消除冗余落盘；`ark-cua-mcp.cjs` 启用 HTTP Keep-Alive 长连接池与元数据/屏幕尺寸缓存，截屏优先直连主进程回环桥。
  - 所有操作工具新增 `screenshotAfter` + `waitMs` 自动附带回传图，并新增第 10 个工具 `computer_batch`（单次调用最多串联 20 步动作 + 结尾截屏，大幅减少交互轮次）。
- **CUA `CLOCK_MONOTONIC` 时间戳修复、`EntryAbility` 注入前置鉴权与中文粘贴输入（`2043011`）**：
  - 修复 `native/ark-cua-napi.c` 与 `native/ark-cua.c` 中 `OH_Input_SetMouseEventActionTime` / `OH_Input_SetKeyEventActionTime` 传入 `-1` 导致鸿蒙 MMI 返回 `0` 却静默丢弃事件的问题，改为 `clock_gettime(CLOCK_MONOTONIC)` 微秒时间戳。
  - `ark-ohos-bridge.cjs` 的 `runCuaInProcess()` 在所有注入动作前校验 `injectionStatus === 'AUTHORIZED'`（未授权则在 `EntryAbility` 内自动发起 `request-auth` 并在失败时明确报错，不再静默假成功）。
  - `POST /cua` 的 `type` 动作遇到中文/非 ASCII 文本时自动走 `clipboard.writeText()` + `ctrl+v`，支持直接输入中文消息。
- **进程内 N-API 原生 CUA 插件彻底打通 `CONTROL_DEVICE`（`2043010`）**：
  - 根因定位：独立子进程 `ark-cua.bin` 不持有主应用 `EntryAbility` UI 访问令牌，导致即便系统设置已开启「截屏」与「辅助操作」，仍返回 `code: 201` 且 `request-auth` 停在 `AUTHORIZING`。
  - 新增零头文件 Node N-API 插件 `native/ark-cua-napi.c` → `libs/arm64-v8a/ark_cua_napi.node`（4096 字节对齐，直接加载进 Electron 主进程继承 `EntryAbility` 令牌，非阻塞 `requestAuthStart()` + 异步轮询避免阻塞 UI / 避免 MMI 回调线程崩溃）。
  - `ark-ohos-bridge.cjs` 新增 Bearer Token 鉴权的 `POST /cua` 回环接口；`ark-cua-mcp.cjs` 全量优先走进程内 `POST /cua`（遇到 `code: 201` 自动触发一次授权并重试）。
- **2043009 精细打磨：零扭曲 3D 液态枕面开屏、双页深空轨道背景直显与 CUA 自动鉴权**：
  - 开屏 `morphProg` 改用 **零扭曲 3D 液态枕面塑形**（去掉 `-45°` 旋转交叉，消除蛛腿/左脚凹口），解析法线打光 + 柔和 `+Z` 浮雕与 `pitch`/`yaw`/`roll` 微倾，起止帧严格对齐原版 Gemini 四角星与 Antigravity A 标。
  - 修复 `.agy-sheet` 覆盖层遮住 `.agy-shell` 的问题，将 **AGY 深空轨道背景**（钴蓝极光 + 青色反重力微光 + `26px` 精密微点阵）直接施加到 `.agy-shell` 与 `.agy-sheet`，首页叠加双层同心轨道环与毛玻璃统计卡片，严格保留 `[data-has-browser-hole="true"]` 透空。
  - `dist/ark-cua-mcp.cjs` 新增 `ensureInputAuthorized()` 自动鉴权缓存：执行点击/移动/拖拽/滚动/按键/输入前自动检测并按需唤起 `OH_Input_RequestInjection`。
- **GPU 硬件加速、原生 120Hz 高刷适配与 AGY 深空轨道背景（`2043008`）**：
  - 在 `harmony.cjs` 启动早期（`main.js` 之前）注入 5 项安全 GPU 加速开关（`enable-gpu-rasterization`、`enable-zero-copy`、`enable-accelerated-2d-canvas`、`ignore-gpu-blocklist`、`enable-smooth-scrolling`），保留鸿蒙原生 120Hz VSync 与 EGL/GLES 后端。
  - 开屏 WebGL2 渲染器升级至原生高刷 `dt` 锁帧（`smoothDt = 1 / 120` + 首帧自适应 `60/90/120/144Hz`）并提升分辨率上限至 `2400px` / `dprCap = 2.0`，匹配 2880×1920（`1.75x`）锐利显示。
  - 主界面与新建对话页升级为 **Antigravity 深空轨道背景**（顶部钴蓝/靛紫极光光晕 + 右下青色反重力微光 + `28px` 精密微点阵；首页附加双层同心轨道环与毛玻璃统计卡片，严格保留 `[data-has-browser-hole="true"]` 透空）。
- **开屏 Gemini → Antigravity 3D 拱起帐篷变形动画（`2043008`）**：参考逆序 3D 折纸过渡重建 `morphProg` WebGL2/GLSL 着色器与 `64×32` 网格：四角星旋转 `-45°` 并在中心拱起为 3D 山峰穹顶、四脚前倾下垂带轻微 `yaw` 分离与深度遮挡（`DEPTH_TEST` 仅在变形区间开启并立即关闭，不影响粒子/2D 图层），再柔和熔合为官方 Antigravity A 标；起止帧（`uMorph = 0 / 1`）严格对齐原轮廓与平涂颜色，保留 `clearLogo → logoCleared` 零双影握手。
- **CUA 原生稳定性与自签包截屏回退修复 + 打包自动备份（`2043008`）**：
  - 修复 `native/ark-cua.c` 退出时因 HarmonyOS C++ IPC NDK `.fini_array` 析构触发的 `SIGSEGV (EXIT=139)`，改为 `fflush(stdout); fflush(stderr); _exit(rc);`；同时用 POSIX `nanosleep` 替换 `usleep` 实现零编译警告。
  - 在 `dist/ark-ohos-bridge.cjs` 中新增仅绑定 `127.0.0.1:0` 且带随机 32 字节 Bearer Token 校验（`crypto.timingSafeEqual`）的 `/capture` 回环端点（写入 `~/.gemini/antigravity/.ark-bridge.json`，`will-quit` 自动清理）。
  - `dist/ark-cua-mcp.cjs` 的 `computer_screenshot` 在原生 `CaptureScreenPixelmap` 失败（如自签 HAP 触发 `CUSTOM_SCREEN_CAPTURE` ACL `code: 201`）时自动回退到 Electron `desktopCapturer` 本地回环桥，并补全屏幕逻辑/物理尺寸元数据与内联 base64 图片；同时兼容旧版二进制 `ok: true` 后退出 `SIGSEGV` 的 JSON 解析。
  - `apply_patch.sh` 新增覆盖输出 `.hap` 前自动备份到 `<output_dir>/Backup/<name>_backup_YYYYMMDD_HHMMSS.hap`（可通过 `--no-backup` 关闭）。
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
- **版本与平滑升级**：`bundleName` 为 `com.geohaprr.arkgravityohos`，`versionName: "2.43.1"`、`versionCode: 2043013`（可平滑覆盖 `2043003`–`2043012`）。

## 启用本机电脑控制（CUA）

本包已内置编译好的原生执行器 `libs/arm64-v8a/ark-cua.bin`（动态链接 `/lib/ld-musl-aarch64.so.1` 与系统 `/system/lib64/ndk/` 4 个官方库）并登记进 `module.json` `executableBinaryPaths`。在 HiShell 执行 `bash build_cua.sh && bash apply_patch.sh HAP/Antigravity_0.1.16.hap HAP/ArkGravity_2.43.1_ohos.hap` 重编打包后签名覆盖安装 `2043008`，在「鸿蒙能力」里点 **「申请辅助操作授权」** 与 **「一键开启」** 并重启即可生效。

## 校验信息

- 上一版 `2043007`（已备份至 `HAP/Backup/`）SHA-256：`b7a20ff9e5361c937e3a65e00ab7c830ab27a306ca8612e111e6c415b4ea4031`
- 目标 `2043008` 需在 HiShell 重新编译 `ark-cua.bin` 并执行 `apply_patch.sh` 后填入最终文件大小与 SHA-256。
