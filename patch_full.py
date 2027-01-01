#!/usr/bin/env python3
"""Unified patcher for Antigravity .hap: static agy-claude-studio UI + 4-act periodic splash.

Usage:
    python3 patch_full.py <input.hap>
"""

import os
import re
import sys


def _to_json(val) -> str:
    """Pure-Python JSON serializer (avoids C-extension imports in restricted runtimes)."""
    if val is None:
        return "null"
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, (int, float)):
        return str(val)
    if isinstance(val, str):
        escaped = (
            val.replace("\\", "\\\\")
            .replace('"', '\\"')
            .replace("\b", "\\b")
            .replace("\f", "\\f")
            .replace("\n", "\\n")
            .replace("\r", "\\r")
            .replace("\t", "\\t")
        )
        return f'"{escaped}"'
    if isinstance(val, (list, tuple)):
        return "[" + ",".join(_to_json(x) for x in val) + "]"
    if isinstance(val, dict):
        return "{" + ",".join(f"{_to_json(str(k))}:{_to_json(v)}" for k, v in val.items()) + "}"
    raise TypeError(f"Unsupported type for JSON serialization: {type(val).__name__}")

PREFERRED_HUB_PATH = "resources/resfile/resources/app/hub.zip"
PLUS_REPO = os.environ.get("AG_PLUS_REPO", "geoqypm-bit/arkgravity")
PLUS_VERSION = os.environ.get("AG_PLUS_VERSION", "2.43.1")
COPY_CHUNK_SIZE = 4 * 1024 * 1024
STUDIO_CSS_NAME = "ag-claude-studio.css"
STUDIO_JS_NAME = "ag-claude-studio.js"
SETTING_BINDING = "__agClaudeStudioSetting"
RENDERER_DEFAULTS_MARKER = "/*__AG_CS_RENDERER_DEFAULTS__*/ null"

STYLE_PARTS = (
    "style.css",
    "styles/shell-and-home.css",
    "styles/composer.css",
    "styles/mascot-and-conversation.css",
    "styles/left-sidebar.css",
    "styles/settings.css",
    "styles/token-hud.css",
    "styles/effort-and-caret.css",
    "styles/periodic-selector.css",
    "styles/glass.css",
    "styles/chat-tools.css",
    "styles/dock.css",
    "styles/thought-translation.css",
    "styles/quota.css",
    "styles/stream-steps-and-fork.css",
)

RUNTIME_PARTS = (
    "i18n-locales.js",
    "i18n-core.js",
    "sidecar-core.js",
    "usage-core.js",
    "mascot-core.js",
    "corner-dots-core.js",
    "effort-core.js",
    "periodic-core.js",
    "quota-retry-core.js",
    "stream-steps-core.js",
    "fork-core.js",
    "runtime/theme.js",
    "runtime/host-and-home.js",
    "runtime/composer-hud.js",
    "runtime/context-inspector.js",
    "runtime/mascot-and-badges.js",
    "runtime/effort.js",
    "runtime/periodic-selector.js",
    "runtime/caret-and-footer.js",
    "runtime/dock.js",
    "runtime/left-sidebar.js",
    "runtime/composer-layout.js",
    "runtime/page-translation.js",
    "runtime/thought-translation.js",
    "runtime/quota-retry.js",
    "runtime/stream-steps.js",
    "runtime/chat-actions.js",
    "runtime/script-output.js",
    "ui-runtime.js",
)

STATIC_BASE_CONFIG = {
    "language": "zh-CN",
    "hostUiTranslation": True,
    "translationDepth": "full",
    "palette": "claude-dark",
    "paletteFollowSystem": False,
    "glassEffect": True,
    "sidebarGlassOpacity": 0,
    "chatFontFamily": "",
    "codeFontFamily": "",
    "homeLayout": "studio",
    "homeRipple": False,
    "composerRestyle": True,
    "stepTimelineStyle": "card",
    "workedForSummary": True,
    "mascot": "off",
    "workingDots": True,
    "logoInk": "original",
    "pinRightPane": "off",
    "usageStatsEnabled": True,
    "inlineStats": True,
    "footerLayout": "compact",
    "cacheTtlHint": False,
    "ringMode": "quota",
    "quotaCycleMode": "auto",
    "quotaRingStyle": "claude",
    "nativeContextRing": "auto",
    "ringOrder": "native-left",
    "turnBadges": True,
    "turnBadgeHeatBar": False,
    "turnBadgeHeatMode": "default",
    "hudTopBar": True,
    "hudTopBarMode": "used",
    "hudTopBarQuota": True,
    "hudTopBarQuotaLabel": "window",
    "hudBottomBar": False,
    "hudRimProgress": False,
    "hudPolish": True,
    "effortSliderStyle": "chatgpt",
    "effortDockPill": True,
    "effortAccent": True,
    "smoothCaret": True,
    "sidebarRestyle": True,
    "sidebarCompact": True,
    "sidebarPolish": True,
    "sidebarEmptyCollapse": True,
    "sidebarExtensionsSection": False,
    "placeholderStyle": "studio",
    "compactEnhance": True,
    "compactPill": True,
    "compactPreset": "clean",
    "compactCustomText": "",
    "periodicSelector": True,
    "orchestratorSwitch": True,
    "orchestratorCompactIcon": True,
    "pluginPageTranslate": False,
    "fileLinkContextMenu": False,
    "imageContextMenu": False,
    "pluginCardContextMenu": False,
    "fileTreeContextMenu": False,
    "smartRenameMenu": False,
    "compactChatLayout": True,
    "windowUnreadBadge": True,
    "conversationFork": False,
    "thoughtTranslate": False,
    "thoughtAutoTranslate": False,
    "thoughtAutoExpand": False,
    "toolbarPluginPin": False,
    "quotaAutoRetry": False,
    "geminiLoader": True,
    "i18nIgnoreSelectors": [],
    "pinnedToolbarPlugins": [],
    "pollIntervalMs": 2500,
    "binding": SETTING_BINDING,
    "codeHash": "static-hap-v1",
    "i18nOptOutSelectors": [],
    "periodicOverride": None,
    "pinnedPluginIcons": {},
    "i18nPackOverride": None,
    "i18nPackHash": "",
}


def default_studio_src_dir() -> str:
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "agy-claude-studio-src", "src")


def build_static_shim_js() -> str:
    return """(function () {
  var CACHE_KEY = 'agClaudeStudio.usageCache.v1';
  var SETTINGS_KEY = 'agClaudeStyle.settings.v1';

  // Force AGY defaults on fresh install (empty cache) and strip legacy ripple/mascot on upgrade.
  try {
    var rawCfg = localStorage.getItem(SETTINGS_KEY);
    var parsedCfg = rawCfg ? JSON.parse(rawCfg) : {};
    if (!parsedCfg || typeof parsedCfg !== 'object' || Array.isArray(parsedCfg)) {
      parsedCfg = {};
    }
    parsedCfg.homeRipple = false;
    parsedCfg.mascot = 'off';
    parsedCfg.palette = 'claude-dark';
    parsedCfg.paletteFollowSystem = false;
    localStorage.setItem(SETTINGS_KEY, JSON.stringify(parsedCfg));
  } catch (e) {}

  function readUsageCache() {
    try {
      var raw = localStorage.getItem(CACHE_KEY);
      if (!raw) return { version: 1, records: {}, deletedFlags: {} };
      var parsed = JSON.parse(raw);
      if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
        return { version: 1, records: {}, deletedFlags: {} };
      }
      return {
        version: 1,
        records: parsed.records && typeof parsed.records === 'object' ? parsed.records : {},
        deletedFlags: parsed.deletedFlags && typeof parsed.deletedFlags === 'object' ? parsed.deletedFlags : {},
      };
    } catch (e) {
      return { version: 1, records: {}, deletedFlags: {} };
    }
  }

  function writeUsageCache(cache) {
    try {
      localStorage.setItem(CACHE_KEY, JSON.stringify(cache));
      return true;
    } catch (e) {
      return false;
    }
  }

  function asyncCall(fn) {
    Promise.resolve().then(function () {
      try {
        fn();
      } catch (e) {}
    });
  }

  if (typeof window !== 'undefined' && typeof window.__agClaudeStudioSetting !== 'function') {
    window.__agClaudeStudioSetting = function (raw) {
      var msg = null;
      try {
        msg = typeof raw === 'string' ? JSON.parse(raw) : raw;
      } catch (e) {
        return;
      }
      if (!msg || typeof msg !== 'object') return;
      var action = msg.action;
      var requestId = msg.requestId;

      if (action === 'usageCacheLoad') {
        asyncCall(function () {
          var cache = readUsageCache();
          window.__agClaudeStudio?.onUsageCacheResult?.({
            requestId: requestId,
            ok: true,
            cache: cache,
          });
        });
        return;
      }

      if (action === 'usageCacheSave') {
        asyncCall(function () {
          var cache = readUsageCache();
          if (msg.upsert && typeof msg.upsert === 'object') {
            var uk = Object.keys(msg.upsert);
            for (var i = 0; i < uk.length; i += 1) {
              cache.records[uk[i]] = msg.upsert[uk[i]];
            }
          }
          if (msg.deletedFlags && typeof msg.deletedFlags === 'object') {
            var dk = Object.keys(msg.deletedFlags);
            for (var j = 0; j < dk.length; j += 1) {
              cache.deletedFlags[dk[j]] = msg.deletedFlags[dk[j]];
            }
          }
          if (Array.isArray(msg.removed)) {
            for (var k = 0; k < msg.removed.length; k += 1) {
              var item = msg.removed[k];
              if (item && typeof item.id === 'string') {
                delete cache.records[item.id];
                delete cache.deletedFlags[item.id];
              }
            }
          }
          var ok = writeUsageCache(cache);
          window.__agClaudeStudio?.onUsageCacheResult?.({
            requestId: requestId,
            ok: ok,
          });
        });
        return;
      }

      if (action === 'listLocalConversations') {
        asyncCall(function () {
          window.__agClaudeStudio?.onUsageCacheResult?.({
            requestId: requestId,
            ok: false,
            files: [],
            complete: false,
          });
        });
        return;
      }

      if (action === 'syncPeriodicElements') {
        asyncCall(function () {
          window.__agCsOnPeriodicSyncResult?.({
            requestId: requestId,
            ok: false,
            error: 'static_mode',
          });
        });
        return;
      }

      if (action === 'translateText' || action === 'cancelTranslateText') {
        asyncCall(function () {
          window.__agClaudeStudio?.onAiTranslateResult?.({
            requestId: requestId,
            ok: false,
            error: 'static_mode',
            errorCategory: 'cancelled',
          });
        });
        return;
      }
      // fileLinkAction and plain setting updates are safely ignored (persisted in localStorage).
    };
  }
})();
"""


def build_studio_assets(studio_src_dir: str | None = None) -> tuple[str, str]:
    """Assemble ag-claude-studio.css and ag-claude-studio.js from agy-claude-studio-src."""
    src_dir = studio_src_dir or default_studio_src_dir()
    if not os.path.isdir(src_dir):
        raise FileNotFoundError(f"agy-claude-studio src directory not found: {src_dir}")

    css_chunks = []
    for rel in STYLE_PARTS:
        path = os.path.join(src_dir, rel)
        with open(path, "r", encoding="utf-8") as f:
            css_chunks.append(f"/* === {rel} === */\n" + f.read())
    css_chunks.append(build_agy_palette_override_css())
    css_chunks.append(build_harmony_hub_css())
    css_bundle = "\n".join(css_chunks)

    renderer_defaults = {
        k: v
        for k, v in STATIC_BASE_CONFIG.items()
        if k not in ("binding", "codeHash", "i18nOptOutSelectors", "periodicOverride", "pinnedPluginIcons", "i18nPackOverride", "i18nPackHash")
    }
    defaults_json = _to_json(renderer_defaults)
    base_cfg_json = _to_json(STATIC_BASE_CONFIG)

    js_chunks = [
        "(() => {\n",
        "if (typeof window === 'undefined' || typeof document === 'undefined') return;\n",
        "if (globalThis.__agCsStaticBooted) return;\n",
        "globalThis.__agCsStaticBooted = true;\n",
        build_static_shim_js(),
    ]

    for rel in RUNTIME_PARTS:
        path = os.path.join(src_dir, rel)
        with open(path, "r", encoding="utf-8") as f:
            code = f.read()
        if rel == "ui-runtime.js":
            first = code.find(RENDERER_DEFAULTS_MARKER)
            if first < 0 or code.find(RENDERER_DEFAULTS_MARKER, first + len(RENDERER_DEFAULTS_MARKER)) >= 0:
                raise ValueError("Invalid renderer defaults marker in ui-runtime.js")
            code = code.replace(RENDERER_DEFAULTS_MARKER, defaults_json, 1)
        elif rel == "runtime/host-and-home.js":
            ripple_target = (
                "const home = runtime.cfg.homeRipple !== false && runtime.cfg.homeLayout !== 'off'\n"
                "      ? (root === undefined ? findHomeRoot() : root) : null;"
            )
            if code.count(ripple_target) != 1:
                raise ValueError("Expected syncRipple target not found uniquely in runtime/host-and-home.js")
            code = code.replace(ripple_target, "const home = null;", 1)
        elif rel == "runtime/theme.js":
            theme_target = "setHtmlAttr('data-ag-cs-home-ripple', runtime.cfg.homeRipple !== false && runtime.cfg.homeLayout !== 'off' ? 'on' : 'off');"
            if code.count(theme_target) != 1:
                raise ValueError("Expected data-ag-cs-home-ripple target not found uniquely in runtime/theme.js")
            code = code.replace(theme_target, "setHtmlAttr('data-ag-cs-home-ripple', 'off');", 1)
        elif rel == "i18n-locales.js":
            # Replace Studio's own UI brand labels (all 5 locales) with ArkGravity
            for _key_marker in ("quotaRefreshEnableIndicator:", "setLanguageDesc:", "setLogoInkTitle:", "setLogoInkDesc:"):
                _m = re.search(rf"({_key_marker}\s*\[[^\]]*\])", code)
                if _m:
                    code = code[:_m.start()] + _m.group(1).replace("Antigravity", "ArkGravity") + code[_m.end():]
            # Replace Antigravity -> ArkGravity ONLY in target translation slots (indices 1..4),
            # preserving index 0 (English DOM source key) and excluding IDE / Starter Quota / regex rows.
            _dom_row_repls = [
                (
                    "'开启后，智能体完成回复时 Antigravity 会播放提示音。', '啟用後，當代理完成產生回覆時，Antigravity 會播放提示音。', '開咗之後，代理答完嘢 Antigravity 就會播一聲。', '有効にすると、エージェントが応答を完了した際に効果音を再生します。'",
                    "'开启后，智能体完成回复时 ArkGravity 会播放提示音。', '啟用後，當代理完成產生回覆時，ArkGravity 會播放提示音。', '開咗之後，代理答完嘢 ArkGravity 就會播一聲。', '有効にすると、エージェントが応答を完了した際に効果音を再生します。'",
                ),
                (
                    "'Antigravity 想要使用浏览器。', 'Antigravity 想要使用瀏覽器。', 'Antigravity 想用瀏覽器。', 'Antigravity がブラウザの使用を求めています。'",
                    "'ArkGravity 想要使用浏览器。', 'ArkGravity 想要使用瀏覽器。', 'ArkGravity 想用瀏覽器。', 'ArkGravity がブラウザの使用を求めています。'",
                ),
                (
                    "'在运行 Antigravity 的电脑上打开 Google Chrome。', '請在執行 Antigravity 的電腦上開啟 Google Chrome。', '喺行緊 Antigravity 嗰部機度開 Google Chrome。', 'Antigravity 実行中の PC で Google Chrome を開きます。'",
                    "'在运行 ArkGravity 的电脑上打开 Google Chrome。', '請在執行 ArkGravity 的電腦上開啟 Google Chrome。', '喺行緊 ArkGravity 嗰部機度開 Google Chrome。', 'ArkGravity 実行中の PC で Google Chrome を開きます。'",
                ),
                (
                    "'下面是 Antigravity 浏览器中当前打开的页面。', '下方顯示目前於 Antigravity 瀏覽器開啟的頁面。', '下面列出 Antigravity 瀏覽器而家開緊嘅網頁。', 'Antigravity のブラウザで現在開いているページ一覧です。'",
                    "'下面是 ArkGravity 浏览器中当前打开的页面。', '下方顯示目前於 ArkGravity 瀏覽器開啟的頁面。', '下面列出 ArkGravity 瀏覽器而家開緊嘅網頁。', 'ArkGravity のブラウザで現在開いているページ一覧です。'",
                ),
                (
                    "'Google Antigravity 入門'.replace('門', '门'), 'Google Antigravity 入門', 'Google Antigravity 入門', 'Google Antigravity ガイド'",
                    "'ArkGravity 入門'.replace('門', '门'), 'ArkGravity 入門', 'ArkGravity 入門', 'ArkGravity ガイド'",
                ),
                (
                    "'附加 Antigravity 服务器日志', '附加 Antigravity 伺服器記錄', '附上 Antigravity 伺服器紀錄', 'Antigravity サーバーログを添付'",
                    "'附加 ArkGravity 服务器日志', '附加 ArkGravity 伺服器記錄', '附上 ArkGravity 伺服器紀錄', 'ArkGravity サーバーログを添付'",
                ),
                (
                    "'管理 Antigravity 应用设置。', '管理 Antigravity 應用程式設定。', '管理 Antigravity 應用程式設定。', 'Antigravity アプリ設定を管理します。'",
                    "'管理 ArkGravity 应用设置。', '管理 ArkGravity 應用程式設定。', '管理 ArkGravity 應用程式設定。', 'ArkGravity アプリ設定を管理します。'",
                ),
                (
                    "'开启后，模型配额用完时 Antigravity 会使用你的 AI 额度继续处理请求。Antigravity 总是优先使用模型配额。', '開啟後，當模型配額用盡時，Antigravity 會自動使用您的 AI 點數處理要求，並一律優先扣除模型配額。', '開咗之後，用晒模型配額嗰陣 Antigravity 會動用你嘅 AI 額度頂住，亦都會優先用模型配額先。', 'オンにすると、モデルクォータ上限到達後に AI クレジットでリクエストを処理します（常にモデルクォータが優先されます）。'",
                    "'开启后，模型配额用完时 ArkGravity 会使用你的 AI 额度继续处理请求。ArkGravity 总是优先使用模型配额。', '開啟後，當模型配額用盡時，ArkGravity 會自動使用您的 AI 點數處理要求，並一律優先扣除模型配額。', '開咗之後，用晒模型配額嗰陣 ArkGravity 會動用你嘅 AI 額度頂住，亦都會優先用模型配額先。', 'オンにすると、モデルクォータ上限到達後に AI クレジットでリクエストを処理します（常にモデルクォータが優先されます）。'",
                ),
                (
                    "'Antigravity 语音的音量大小。', 'Antigravity 語音的音量大小。', 'Antigravity 把聲幾大聲。', 'Antigravity の音声ボリューム。'",
                    "'ArkGravity 语音的音量大小。', 'ArkGravity 語音的音量大小。', 'ArkGravity 把聲幾大聲。', 'ArkGravity の音声ボリューム。'",
                ),
                (
                    "'通过邮件接收 Google Antigravity 的产品更新、技巧和推广信息。', '透過電子郵件接收 Google Antigravity 產品更新、技巧與優惠資訊。', '透過電郵收 Google Antigravity 嘅產品更新、實用貼士同優惠。', 'Google Antigravity のアップデートやヒント・案内をメールで受け取ります。'",
                    "'通过邮件接收 ArkGravity 的产品更新、技巧和推广信息。', '透過電子郵件接收 ArkGravity 產品更新、技巧與優惠資訊。', '透過電郵收 ArkGravity 嘅產品更新、實用貼士同優惠。', 'ArkGravity のアップデートやヒント・案内をメールで受け取ります。'",
                ),
                (
                    "['Google Antigravity', 'Google Antigravity', 'Google Antigravity', 'Google Antigravity', 'Google Antigravity']",
                    "['Google Antigravity', 'ArkGravity', 'ArkGravity', 'ArkGravity', 'ArkGravity']",
                ),
            ]
            for _src, _dst in _dom_row_repls:
                if _src in code:
                    code = code.replace(_src, _dst)
            for _line_old, _line_new in (
                (
                    "      '所有生效的 Antigravity 快捷键及用户自定义键位均直接由 VS Code 管理。',\n"
                    "      '所有生效的 Antigravity 快速鍵與使用者自訂按鍵綁定均直接由 VS Code 管理。',\n"
                    "      '全部生效緊嘅 Antigravity 快捷鍵同自訂鍵位都直接由 VS Code 管理。',\n"
                    "      '有効な Antigravity のショートカットとユーザー設定のキーバインドはすべて VS Code で直接管理されます。',",
                    "      '所有生效的 ArkGravity 快捷键及用户自定义键位均直接由 VS Code 管理。',\n"
                    "      '所有生效的 ArkGravity 快速鍵與使用者自訂按鍵綁定均直接由 VS Code 管理。',\n"
                    "      '全部生效緊嘅 ArkGravity 快捷鍵同自訂鍵位都直接由 VS Code 管理。',\n"
                    "      '有効な ArkGravity のショートカットとユーザー設定のキーバインドはすべて VS Code で直接管理されます。',",
                ),
                (
                    "      '在无冲突的 VS Code 默认键位或独立的 Antigravity 组合键之间选择。',\n"
                    "      '在不衝突的 VS Code 預設按鍵與獨立的 Antigravity 組合鍵之間選擇。',\n"
                    "      '喺唔撞掣嘅 VS Code 預設鍵位或者獨立 Antigravity 組合鍵之間揀。',\n"
                    "      '競合しない VS Code 既定ショートカットか、独立した Antigravity キー配列を選択します。',",
                    "      '在无冲突的 VS Code 默认键位或独立的 ArkGravity 组合键之间选择。',\n"
                    "      '在不衝突的 VS Code 預設按鍵與獨立的 ArkGravity 組合鍵之間選擇。',\n"
                    "      '喺唔撞掣嘅 VS Code 預設鍵位或者獨立 ArkGravity 組合鍵之間揀。',\n"
                    "      '競合しない VS Code 既定ショートカットか、独立した ArkGravity キー配列を選択します。',",
                ),
                (
                    "      '未找到此账号的套餐。你的组织可能尚未配置或启用 Antigravity。',\n"
                    "      '找不到此帳戶的方案。您的組織可能尚未設定或開放使用 Antigravity。',\n"
                    "      '搵唔到呢個帳戶嘅方案。你嘅組織可能仲未設定或者開放 Antigravity。',\n"
                    "      'このアカウントのプランが見つかりません。所属組織で Antigravity がまだ設定または有効化されていない可能性があります。',",
                    "      '未找到此账号的套餐。你的组织可能尚未配置或启用 ArkGravity。',\n"
                    "      '找不到此帳戶的方案。您的組織可能尚未設定或開放使用 ArkGravity。',\n"
                    "      '搵唔到呢個帳戶嘅方案。你嘅組織可能仲未設定或者開放 ArkGravity。',\n"
                    "      'このアカウントのプランが見つかりません。所属組織で ArkGravity がまだ設定または有効化されていない可能性があります。',",
                ),
                (
                    "      '使用 Antigravity 需要关联 Google Cloud 项目。',\n"
                    "      '使用 Antigravity 需要 Google Cloud 專案。',\n"
                    "      '用 Antigravity 要連一個 Google Cloud 專案。',\n"
                    "      'Antigravity を使用するには Google Cloud プロジェクトが必要です。',",
                    "      '使用 ArkGravity 需要关联 Google Cloud 项目。',\n"
                    "      '使用 ArkGravity 需要 Google Cloud 專案。',\n"
                    "      '用 ArkGravity 要連一個 Google Cloud 專案。',\n"
                    "      'ArkGravity を使用するには Google Cloud プロジェクトが必要です。',",
                ),
                (
                    "      '使用 Antigravity 需要选择许可证或项目。',\n"
                    "      '使用 Antigravity 需要選取授權或專案。',\n"
                    "      '用 Antigravity 要揀授權或者專案。',\n"
                    "      'Antigravity を使用するにはライセンスまたはプロジェクトの選択が必要です。',",
                    "      '使用 ArkGravity 需要选择许可证或项目。',\n"
                    "      '使用 ArkGravity 需要選取授權或專案。',\n"
                    "      '用 ArkGravity 要揀授權或者專案。',\n"
                    "      'ArkGravity を使用するにはライセンスまたはプロジェクトの選択が必要です。',",
                ),
            ):
                if _line_old in code:
                    code = code.replace(_line_old, _line_new)
        elif rel == "runtime/mascot-and-badges.js":
            mascot_target = (
                "function isMascotEnabled() {\n"
                "    return runtime.cfg.mascot === 'crab' || runtime.cfg.mascot === 'gemini';\n"
                "  }"
            )
            if code.count(mascot_target) != 1:
                raise ValueError("Expected isMascotEnabled target not found uniquely in runtime/mascot-and-badges.js")
            code = code.replace(mascot_target, "function isMascotEnabled() {\n    return false;\n  }", 1)
        js_chunks.append(f"\n/* === {rel} === */\n")
        js_chunks.append(code)

    js_chunks.append(f"""
/* === static bootstrap (normal 250ms init on main thread while Worker renders splash) === */
const __agApplyEarlyAgyAttrs = () => {{
  const rootEl = document.documentElement;
  if (!rootEl) return;
  if (!rootEl.hasAttribute('data-ag-cs-style')) rootEl.setAttribute('data-ag-cs-style', '1');
  rootEl.setAttribute('data-ag-cs-palette', 'claude-dark');
  rootEl.setAttribute('data-ag-cs-home-ripple', 'off');
}};
__agApplyEarlyAgyAttrs();

const __agMountAmbientStage = () => {{
  if (document.getElementById('ag-ambient-stage') || !document.body) return;
  const stage = document.createElement('div');
  stage.id = 'ag-ambient-stage';
  stage.setAttribute('aria-hidden', 'true');
  const orbA = document.createElement('div');
  orbA.className = 'ag-amb-orb ag-amb-orb-a';
  const orbB = document.createElement('div');
  orbB.className = 'ag-amb-orb ag-amb-orb-b';
  stage.appendChild(orbA);
  stage.appendChild(orbB);
  const canvas = document.createElement('canvas');
  canvas.id = 'ag-particle-canvas';
  stage.appendChild(canvas);
  if (document.body.firstChild) {{
    document.body.insertBefore(stage, document.body.firstChild);
  }} else {{
    document.body.appendChild(stage);
  }}

  const ctx = canvas.getContext('2d', {{ alpha: true, desynchronized: true }});
  if (!ctx) return;

  const parseAccentRgb = () => {{
    try {{
      const raw = (getComputedStyle(document.documentElement).getPropertyValue('--primary') || '').trim();
      if (raw.startsWith('#')) {{
        const h = raw.slice(1);
        if (h.length === 3) {{
          return [parseInt(h[0]+h[0],16), parseInt(h[1]+h[1],16), parseInt(h[2]+h[2],16)];
        }}
        if (h.length >= 6) {{
          return [parseInt(h.slice(0,2),16), parseInt(h.slice(2,4),16), parseInt(h.slice(4,6),16)];
        }}
      }}
      const m = raw.match(/rgba?\\((\\d+)[,\\s]+(\\d+)[,\\s]+(\\d+)/i);
      if (m) return [parseInt(m[1],10), parseInt(m[2],10), parseInt(m[3],10)];
    }} catch {{}}
    return [66, 133, 244];
  }};
  const makePalette = () => {{
    const [r, g, b] = parseAccentRgb();
    const mixW = (t) => [Math.round(r+(255-r)*t), Math.round(g+(255-g)*t), Math.round(b+(255-b)*t)];
    return [
      [r, g, b],
      mixW(0.28),
      [Math.min(255, Math.round(r*0.78+129*0.22)), Math.min(255, Math.round(g*0.78+140*0.22)), Math.min(255, Math.round(b*0.78+248*0.22))],
      [Math.min(255, Math.round(r*0.60+34*0.40)), Math.min(255, Math.round(g*0.60+211*0.40)), Math.min(255, Math.round(b*0.60+238*0.40))],
      mixW(0.45),
    ];
  }};
  let COLORS = makePalette();
  const AMBIENT_COUNT = 82;
  const TRAIL_POOL_SIZE = 28;
  const CONNECT_DIST = 145;
  const CONNECT_DIST_SQ = CONNECT_DIST * CONNECT_DIST;
  const ATTRACT_RADIUS = 170;
  const ATTRACT_RADIUS_SQ = ATTRACT_RADIUS * ATTRACT_RADIUS;

  let width = 1;
  let height = 1;
  let dpr = 1;
  let rafId = 0;
  let paused = false;
  let lastTs = 0;
  let resizeTimer = 0;
  let mouseX = -9999;
  let mouseY = -9999;
  let mouseActive = false;
  let lastSpawnX = -9999;
  let lastSpawnY = -9999;
  let trailCursor = 0;

  const ambient = [];
  for (let i = 0; i < AMBIENT_COUNT; i += 1) {{
    const c = COLORS[i % COLORS.length];
    ambient.push({{
      x: Math.random(),
      y: Math.random(),
      vx: (Math.random() - 0.5) * 0.018,
      vy: (Math.random() - 0.5) * 0.018,
      r: 1.15 + Math.random() * 1.65,
      baseAlpha: 0.34 + Math.random() * 0.34,
      phase: Math.random() * Math.PI * 2,
      phaseSpeed: 0.8 + Math.random() * 1.3,
      rgb: c[0] + ',' + c[1] + ',' + c[2],
    }});
  }}

  const trails = [];
  for (let i = 0; i < TRAIL_POOL_SIZE; i += 1) {{
    const c = COLORS[i % COLORS.length];
    trails.push({{
      x: 0,
      y: 0,
      vx: 0,
      vy: 0,
      r: 1.2,
      life: 0,
      maxLife: 0.65,
      rgb: c[0] + ',' + c[1] + ',' + c[2],
    }});
  }}

  const applySize = () => {{
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = Math.max(1, Math.floor(window.innerWidth || document.documentElement.clientWidth || 1));
    const h = Math.max(1, Math.floor(window.innerHeight || document.documentElement.clientHeight || 1));
    const scaleX = width > 1 ? w / width : 1;
    const scaleY = height > 1 ? h / height : 1;
    width = w;
    height = h;
    canvas.width = Math.max(1, Math.floor(width * dpr));
    canvas.height = Math.max(1, Math.floor(height * dpr));
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    for (let i = 0; i < AMBIENT_COUNT; i += 1) {{
      const p = ambient[i];
      if (p.x <= 1.05 && p.y <= 1.05 && scaleX === 1 && scaleY === 1 && p._px !== 1) {{
        p.x *= width;
        p.y *= height;
        p._px = 1;
      }} else {{
        p.x *= scaleX;
        p.y *= scaleY;
      }}
    }}
  }};

  const spawnTrail = (x, y) => {{
    const t = trails[trailCursor];
    trailCursor = (trailCursor + 1) % TRAIL_POOL_SIZE;
    const angle = Math.random() * Math.PI * 2;
    const speed = 10 + Math.random() * 26;
    const c = COLORS[trailCursor % COLORS.length];
    t.x = x + (Math.random() - 0.5) * 6;
    t.y = y + (Math.random() - 0.5) * 6;
    t.vx = Math.cos(angle) * speed;
    t.vy = Math.sin(angle) * speed - 6;
    t.r = 1.0 + Math.random() * 1.4;
    t.maxLife = 0.52 + Math.random() * 0.24;
    t.life = t.maxLife;
    t.rgb = c[0] + ',' + c[1] + ',' + c[2];
  }};

  const shouldPause = () =>
    Boolean(
      document.hidden ||
      document.body?.getAttribute('data-has-browser-hole') === 'true' ||
      document.getElementById('ag-splash-overlay')
    );

  const tick = (ts) => {{
    rafId = 0;
    if (shouldPause()) {{
      paused = true;
      return;
    }}
    const dt = lastTs ? Math.min(0.033, Math.max(0.001, (ts - lastTs) / 1000)) : 1 / 120;
    lastTs = ts;
    const nowSec = ts * 0.001;

    ctx.clearRect(0, 0, width, height);

    // Update & draw ambient floating particles + cursor constellation lines (no shadowBlur)
    ctx.lineWidth = 0.7;
    for (let i = 0; i < AMBIENT_COUNT; i += 1) {{
      const p = ambient[i];
      p.x += p.vx * width * dt;
      p.y += p.vy * height * dt;

      if (mouseActive) {{
        const dx = mouseX - p.x;
        const dy = mouseY - p.y;
        const dSq = dx * dx + dy * dy;
        if (dSq > 1 && dSq < ATTRACT_RADIUS_SQ) {{
          const d = Math.sqrt(dSq);
          const pull = (1 - d / ATTRACT_RADIUS) * 26 * dt;
          // Gentle orbital attraction toward pointer
          const nx = dx / d;
          const ny = dy / d;
          p.x += (nx * 0.65 - ny * 0.35) * pull;
          p.y += (ny * 0.65 + nx * 0.35) * pull;
        }}
        if (dSq < CONNECT_DIST_SQ) {{
          const d = Math.sqrt(dSq);
          const lineAlpha = (1 - d / CONNECT_DIST) * 0.34;
          ctx.strokeStyle = 'rgba(' + p.rgb + ',' + lineAlpha.toFixed(3) + ')';
          ctx.beginPath();
          ctx.moveTo(p.x, p.y);
          ctx.lineTo(mouseX, mouseY);
          ctx.stroke();
        }}
      }}

      if (p.x < -12) p.x = width + 12;
      else if (p.x > width + 12) p.x = -12;
      if (p.y < -12) p.y = height + 12;
      else if (p.y > height + 12) p.y = -12;

      const pulse = 0.72 + 0.28 * Math.sin(nowSec * p.phaseSpeed + p.phase);
      const alpha = p.baseAlpha * pulse;
      ctx.fillStyle = 'rgba(' + p.rgb + ',' + alpha.toFixed(3) + ')';
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
      ctx.fill();
    }}

    // Update & draw fixed-pool pointer micro-trail particles
    for (let i = 0; i < TRAIL_POOL_SIZE; i += 1) {{
      const t = trails[i];
      if (t.life <= 0) continue;
      t.life -= dt;
      if (t.life <= 0) {{
        t.life = 0;
        continue;
      }}
      t.x += t.vx * dt;
      t.y += t.vy * dt;
      t.vx *= 0.96;
      t.vy *= 0.96;
      const k = t.life / t.maxLife;
      const a = k * k * 0.78;
      ctx.fillStyle = 'rgba(' + t.rgb + ',' + a.toFixed(3) + ')';
      ctx.beginPath();
      ctx.arc(t.x, t.y, t.r * (0.45 + 0.55 * k), 0, Math.PI * 2);
      ctx.fill();
    }}

    rafId = requestAnimationFrame(tick);
  }};

  const ensureRunning = () => {{
    if (shouldPause()) {{
      paused = true;
      if (rafId) {{
        cancelAnimationFrame(rafId);
        rafId = 0;
      }}
      return;
    }}
    if (paused || !rafId) {{
      paused = false;
      lastTs = 0;
      rafId = requestAnimationFrame(tick);
    }}
  }};

  applySize();
  ensureRunning();

  const scheduleResize = () => {{
    if (resizeTimer) clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {{
      resizeTimer = 0;
      applySize();
    }}, 80);
  }};
  if (typeof ResizeObserver === 'function') {{
    const ro = new ResizeObserver(scheduleResize);
    ro.observe(stage);
  }}
  window.addEventListener('resize', scheduleResize, {{ passive: true }});

  window.addEventListener('pointermove', (ev) => {{
    mouseX = ev.clientX;
    mouseY = ev.clientY;
    mouseActive = true;
    const dx = mouseX - lastSpawnX;
    const dy = mouseY - lastSpawnY;
    if (dx * dx + dy * dy >= 144) {{
      spawnTrail(mouseX, mouseY);
      lastSpawnX = mouseX;
      lastSpawnY = mouseY;
    }}
  }}, {{ passive: true }});

  document.addEventListener('pointerleave', () => {{
    mouseActive = false;
    mouseX = -9999;
    mouseY = -9999;
  }}, {{ passive: true }});

  document.addEventListener('visibilitychange', ensureRunning, {{ passive: true }});
  const refreshPalette = () => {{
    COLORS = makePalette();
    for (let i = 0; i < AMBIENT_COUNT; i += 1) {{
      const c = COLORS[i % COLORS.length];
      ambient[i].rgb = c[0] + ',' + c[1] + ',' + c[2];
    }}
  }};
  if (typeof MutationObserver === 'function') {{
    if (document.body) {{
      const mo = new MutationObserver(ensureRunning);
      mo.observe(document.body, {{ attributes: true, attributeFilter: ['data-has-browser-hole'], childList: true }});
    }}
    if (document.documentElement) {{
      const moTheme = new MutationObserver(refreshPalette);
      moTheme.observe(document.documentElement, {{ attributes: true, attributeFilter: ['style', 'class'] }});
    }}
  }}
}};
if (document.body) __agMountAmbientStage();
else document.addEventListener('DOMContentLoaded', __agMountAmbientStage, {{ once: true }});

let __agUiBootStarted = false;
let __agUiBootTimer = 0;
const __agRunStudioUi = () => {{
  if (__agUiBootStarted) return;
  __agUiBootStarted = true;
  if (__agUiBootTimer) {{
    clearTimeout(__agUiBootTimer);
    __agUiBootTimer = 0;
  }}
  try {{
    __agApplyEarlyAgyAttrs();
    const baseCfg = {base_cfg_json};
    if (typeof globalThis.__agCsUiMain === 'function') {{
      globalThis.__agCsUiMain(baseCfg);
    }}
    globalThis.__agCsStaticUiStarted = true;
  }} catch (err) {{
    if (typeof console !== 'undefined' && console.error) {{
      console.error('[agy-claude-studio static] init error:', err);
    }}
  }}
}};

globalThis.__agTriggerStudioBoot = () => {{
  if (__agUiBootStarted) return;
  if (document.readyState === 'loading') {{
    document.addEventListener('DOMContentLoaded', __agRunStudioUi, {{ once: true }});
  }} else {{
    __agRunStudioUi();
  }}
}};

const __agScheduleStudioBoot = () => {{
  if (__agUiBootStarted || __agUiBootTimer) return;
  const delayMs = window.__agSplashMounted ? 350 : 250;
  __agUiBootTimer = setTimeout(() => globalThis.__agTriggerStudioBoot(), delayMs);
}};
if (document.readyState === 'loading') {{
  document.addEventListener('DOMContentLoaded', __agScheduleStudioBoot, {{ once: true }});
}} else {{
  __agScheduleStudioBoot();
}}
}})();
""")

    js_chunks.append(build_update_checker_js(PLUS_REPO, PLUS_VERSION))
    js_chunks.append(build_brand_relabel_js())
    js_chunks.append(build_harmony_hub_js())

    return css_bundle, "".join(js_chunks)


def build_harmony_hub_css() -> str:
    """CSS for the in-app ArkGravity HarmonyOS PC Capabilities Hub modal and trigger pill."""
    return """
/* === ArkGravity HarmonyOS PC Capabilities Hub === */
#ark-hub-trigger {
  position: fixed;
  left: 96px;
  bottom: 10px;
  z-index: 9990;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 28px;
  padding: 0 11px;
  border-radius: 999px;
  border: 1px solid rgba(138, 180, 248, 0.24);
  background: rgba(20, 24, 33, 0.90);
  color: #dbe4f3;
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  transition: background 140ms ease, border-color 140ms ease, transform 140ms ease;
  user-select: none;
}
#ark-hub-trigger:hover {
  background: rgba(34, 42, 58, 0.96);
  border-color: rgba(138, 180, 248, 0.55);
  color: #ffffff;
}
#ark-hub-trigger .ark-hub-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #34d399;
  box-shadow: 0 0 8px rgba(52, 211, 153, 0.65);
}
#ark-hub-backdrop {
  position: fixed;
  inset: 0;
  z-index: 100020;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(5, 7, 12, 0.68);
  backdrop-filter: blur(8px);
  -webkit-backdrop-filter: blur(8px);
  padding: 20px;
}
#ark-hub-backdrop[hidden] {
  display: none !important;
}
#ark-hub-modal {
  width: min(760px, 94vw);
  max-height: 86vh;
  display: flex;
  flex-direction: column;
  border-radius: 16px;
  border: 1px solid rgba(255, 255, 255, 0.12);
  background: #141821;
  color: #e6ecf5;
  box-shadow: 0 24px 64px rgba(0, 0, 0, 0.58);
  overflow: hidden;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", sans-serif;
}
.ark-hub-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 20px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
  background: #11151d;
}
.ark-hub-title {
  font-size: 15px;
  font-weight: 600;
  color: #f3f6fb;
}
.ark-hub-subtitle {
  font-size: 12px;
  color: #8c9ab5;
  margin-top: 2px;
}
.ark-hub-header-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}
.ark-hub-body {
  padding: 16px 20px 20px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.ark-hub-section {
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.025);
  padding: 14px 16px;
}
.ark-hub-section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 10px;
  flex-wrap: wrap;
}
.ark-hub-section-title {
  font-size: 13px;
  font-weight: 600;
  color: #dbe4f3;
}
.ark-hub-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(168px, 1fr));
  gap: 8px;
}
.ark-hub-card {
  padding: 9px 11px;
  border-radius: 10px;
  border: 1px solid rgba(255, 255, 255, 0.07);
  background: rgba(11, 14, 20, 0.65);
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.ark-hub-card-label {
  font-size: 12px;
  color: #c7d2e6;
  font-weight: 500;
}
.ark-hub-badge {
  display: inline-flex;
  align-items: center;
  width: fit-content;
  font-size: 11px;
  padding: 2px 7px;
  border-radius: 999px;
  font-weight: 500;
}
.ark-hub-badge.ok {
  background: rgba(16, 185, 129, 0.16);
  color: #6ee7b7;
  border: 1px solid rgba(16, 185, 129, 0.35);
}
.ark-hub-badge.warn {
  background: rgba(245, 158, 11, 0.15);
  color: #fcd34d;
  border: 1px solid rgba(245, 158, 11, 0.35);
}
.ark-hub-badge.off {
  background: rgba(148, 163, 184, 0.14);
  color: #94a3b8;
  border: 1px solid rgba(148, 163, 184, 0.28);
}
.ark-hub-btn-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 10px;
}
.ark-hub-btn {
  appearance: none;
  border: 1px solid rgba(255, 255, 255, 0.14);
  background: rgba(255, 255, 255, 0.06);
  color: #e6ecf5;
  font-size: 12px;
  font-weight: 500;
  padding: 6px 12px;
  border-radius: 8px;
  cursor: pointer;
  transition: background 120ms ease, border-color 120ms ease;
}
.ark-hub-btn:hover:not(:disabled) {
  background: rgba(255, 255, 255, 0.12);
  border-color: rgba(138, 180, 248, 0.45);
}
.ark-hub-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}
.ark-hub-btn.primary {
  background: #2563eb;
  border-color: #3b82f6;
  color: #ffffff;
}
.ark-hub-btn.primary:hover:not(:disabled) {
  background: #1d4ed8;
}
.ark-hub-btn.danger {
  background: rgba(239, 68, 68, 0.14);
  border-color: rgba(239, 68, 68, 0.35);
  color: #fca5a5;
}
.ark-hub-service {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 12px;
  border-radius: 10px;
  border: 1px solid rgba(255, 255, 255, 0.07);
  background: rgba(11, 14, 20, 0.65);
  margin-top: 8px;
  flex-wrap: wrap;
}
.ark-hub-service-meta {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 220px;
}
.ark-hub-service-desc {
  font-size: 11px;
  color: #8c9ab5;
  word-break: break-all;
}
.ark-hub-status-bar {
  font-size: 12px;
  color: #9fb3d4;
  min-height: 18px;
  padding: 2px 4px;
  word-break: break-word;
}
.ark-hub-status-bar.error {
  color: #fca5a5;
}
.ark-hub-status-bar.ok {
  color: #6ee7b7;
}
.ark-hub-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 8px;
}
.ark-hub-chip {
  font-size: 11px;
  padding: 3px 8px;
  border-radius: 6px;
  border: 1px solid rgba(255, 255, 255, 0.1);
  background: rgba(11, 14, 20, 0.65);
  color: #cbd5e1;
}
.ark-hub-chip.ok {
  border-color: rgba(16, 185, 129, 0.35);
  color: #6ee7b7;
}
.ark-hub-chip.off {
  border-color: rgba(239, 68, 68, 0.3);
  color: #fca5a5;
}
"""


def build_harmony_hub_js() -> str:
    """In-app ArkGravity HarmonyOS PC Local Capabilities Hub (safe DOM, zero innerHTML)."""
    return """
/*__agHarmonyCapabilitiesHubV1*/
(() => {
  const api = window.arkHarmony;
  if (!api || typeof api.probeCapabilities !== 'function') return;
  if (document.getElementById('ark-hub-trigger')) return;

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function clear(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function makeBadge(kind, text) {
    return el('span', `ark-hub-badge ${kind}`, text);
  }

  function makeButton(text, variant, onClick) {
    const btn = el('button', `ark-hub-btn${variant ? ' ' + variant : ''}`, text);
    btn.type = 'button';
    btn.addEventListener('click', onClick);
    return btn;
  }

  let backdrop = null;
  let bodyEl = null;
  let statusBar = null;
  let isOpen = false;
  let lastState = null;

  function setStatus(msg, kind) {
    if (!statusBar) return;
    statusBar.textContent = msg || '';
    statusBar.className = `ark-hub-status-bar${kind ? ' ' + kind : ''}`;
  }

  function mediaBadge(status) {
    if (status === 'granted') return makeBadge('ok', '已允许');
    if (status === 'denied' || status === 'restricted') return makeBadge('warn', '未授权 / 已拒绝');
    if (status === 'not-determined') return makeBadge('warn', '待授权');
    return makeBadge('off', status || '未知');
  }

  function dirBadge(info) {
    if (!info) return makeBadge('off', '未知');
    if (info.ok) return makeBadge('ok', `可读 (${info.count} 项)`);
    if (info.code === 'EACCES' || info.code === 'EPERM') return makeBadge('warn', '需要授权');
    if (info.code === 'ENOENT') return makeBadge('off', '目录不存在');
    return makeBadge('off', info.code || '不可用');
  }

  function renderState(state) {
    lastState = state;
    if (!bodyEl) return;
    clear(bodyEl);

    // 1. Permissions & Directories
    const secPerm = el('div', 'ark-hub-section');
    const secPermHead = el('div', 'ark-hub-section-head');
    secPermHead.appendChild(el('div', 'ark-hub-section-title', '1. 系统权限与公共目录状态'));
    secPerm.appendChild(secPermHead);

    const grid = el('div', 'ark-hub-grid');
    const items = [
      ['全盘公共目录', dirBadge(state.dirs?.userRoot)],
      ['桌面 (Desktop)', dirBadge(state.dirs?.desktop)],
      ['文档 (Documents)', dirBadge(state.dirs?.documents)],
      ['下载 (Download)', dirBadge(state.dirs?.downloads)],
      ['麦克风', mediaBadge(state.media?.microphone)],
      ['摄像头', mediaBadge(state.media?.camera)],
      ['屏幕捕获', mediaBadge(state.media?.screen)],
      [
        '剪贴板',
        state.clipboard?.ok
          ? makeBadge('ok', `可用 (${(state.clipboard.formats || []).length} 种格式)`)
          : makeBadge('off', '不可用'),
      ],
    ];
    for (const [label, badge] of items) {
      const card = el('div', 'ark-hub-card');
      card.appendChild(el('div', 'ark-hub-card-label', label));
      card.appendChild(badge);
      grid.appendChild(card);
    }
    secPerm.appendChild(grid);

    const permBtns = el('div', 'ark-hub-btn-row');
    permBtns.appendChild(makeButton('打开系统权限设置', 'primary', async () => {
      try {
        await api.openSystemSettings();
        setStatus('已尝试打开系统设置 → ArkGravity 权限页。', 'ok');
      } catch (e) {
        setStatus(`打开设置失败: ${e?.message || e}`, 'error');
      }
    }));
    permBtns.appendChild(makeButton('重新授权项目文件夹', '', async () => {
      try {
        await api.reauthorizeFolders();
        await refresh();
      } catch (e) {
        setStatus(`重新授权失败: ${e?.message || e}`, 'error');
      }
    }));
    permBtns.appendChild(makeButton('申请麦克风', '', async () => {
      const res = await api.requestMediaAccess('microphone');
      setStatus(`麦克风状态: ${res?.status || 'unknown'}`, res?.ok ? 'ok' : '');
      await refresh(true);
    }));
    permBtns.appendChild(makeButton('申请摄像头', '', async () => {
      const res = await api.requestMediaAccess('camera');
      setStatus(`摄像头状态: ${res?.status || 'unknown'}`, res?.ok ? 'ok' : '');
      await refresh(true);
    }));
    permBtns.appendChild(makeButton('刷新状态', '', () => refresh()));
    secPerm.appendChild(permBtns);
    bodyEl.appendChild(secPerm);

    // 2. Desktop Productivity & Keep-Awake
    const secDesk = el('div', 'ark-hub-section');
    const secDeskHead = el('div', 'ark-hub-section-head');
    secDeskHead.appendChild(el('div', 'ark-hub-section-title', '2. 桌面效率与后台保活'));
    const awakeActive = Boolean(state.keepAwake?.active);
    secDeskHead.appendChild(makeBadge(awakeActive ? 'ok' : 'off', awakeActive ? '防休眠已开启' : '防休眠未开启'));
    secDesk.appendChild(secDeskHead);

    const deskBtns = el('div', 'ark-hub-btn-row');
    deskBtns.appendChild(makeButton('一键截屏并复制到剪贴板', 'primary', async () => {
      setStatus('正在截取主屏幕…', '');
      try {
        const res = await api.captureScreen({ copy: true });
        if (res?.ok) {
          setStatus(
            `已截屏 (${res.width}×${res.height}, ${(res.bytes / 1024).toFixed(1)} KB)` +
              `${res.copiedToClipboard ? '，已复制到剪贴板，可直接 Ctrl+V 粘贴到对话' : ''}：${res.path}`,
            'ok'
          );
        } else {
          setStatus(`截屏失败: ${res?.error || '未知错误'}`, 'error');
        }
      } catch (e) {
        setStatus(`截屏失败: ${e?.message || e}`, 'error');
      }
    }));
    deskBtns.appendChild(makeButton(awakeActive ? '关闭长任务防休眠' : '开启长任务防休眠', awakeActive ? 'danger' : '', async () => {
      try {
        const res = await api.setKeepAwake(!awakeActive);
        setStatus(res?.keepAwake ? '已开启长任务防休眠（prevent-app-suspension）。' : '已关闭长任务防休眠。', 'ok');
        await refresh(true);
      } catch (e) {
        setStatus(`切换防休眠失败: ${e?.message || e}`, 'error');
      }
    }));
    secDesk.appendChild(deskBtns);
    bodyEl.appendChild(secDesk);

    // 3. Local Service Integrations (MCP)
    const secMcp = el('div', 'ark-hub-section');
    const secMcpHead = el('div', 'ark-hub-section-head');
    secMcpHead.appendChild(el('div', 'ark-hub-section-title', '3. 本机服务直连（MCP）'));
    secMcpHead.appendChild(makeButton('重启应用使 MCP 生效', '', async () => {
      await api.relaunchApp();
    }));
    secMcp.appendChild(secMcpHead);

    const services = [
      {
        preset: 'ark-cua',
        title: '本机电脑控制 (CUA)',
        info: {
          online: Boolean(state.cua?.available),
          configured: Boolean(state.cua?.configured),
        },
        desc: state.cua?.available
          ? `原生执行器已就绪 · 授权: ${state.cua.injectionStatus || 'UNKNOWN'}` +
            (state.cua.logicalWidth ? ` · 逻辑 ${state.cua.logicalWidth}×${state.cua.logicalHeight} / 物理 ${state.cua.physicalWidth}×${state.cua.physicalHeight}` : '')
          : '未打包 ark-cua.bin（请在 HiShell 执行 bash build_cua.sh 编译后重打包）',
        isCua: true,
      },
      {
        preset: 'devbox',
        title: 'DevBox MCP 工具链',
        info: state.services?.devbox,
        desc: state.services?.devbox?.url || 'http://127.0.0.1:18765/mcp',
      },
      {
        preset: 'haitai-cdp',
        title: '海泰浏览器 CDP 直连',
        info: state.services?.haitaiCdp,
        desc: state.services?.haitaiCdp?.browser
          ? `${state.services.haitaiCdp.url} · ${state.services.haitaiCdp.browser}`
          : `${state.services?.haitaiCdp?.url || 'http://127.0.0.1:9222'}（需开启调试端口 9222）`,
      },
    ];
    for (const svc of services) {
      const row = el('div', 'ark-hub-service');
      const meta = el('div', 'ark-hub-service-meta');
      const titleRow = el('div', '');
      titleRow.style.display = 'flex';
      titleRow.style.alignItems = 'center';
      titleRow.style.gap = '8px';
      titleRow.appendChild(el('span', 'ark-hub-card-label', svc.title));
      titleRow.appendChild(makeBadge(svc.info?.online ? 'ok' : 'off', svc.info?.online ? (svc.isCua ? '已就绪' : '在线') : (svc.isCua ? '未编译' : '未检测到')));
      titleRow.appendChild(makeBadge(svc.info?.configured ? 'ok' : 'off', svc.info?.configured ? '已接入配置' : '未配置'));
      meta.appendChild(titleRow);
      meta.appendChild(el('div', 'ark-hub-service-desc', svc.desc));
      row.appendChild(meta);

      const actionWrap = el('div', '');
      actionWrap.style.display = 'flex';
      actionWrap.style.gap = '6px';
      actionWrap.style.flexWrap = 'wrap';
      if (svc.isCua && typeof api.requestCuaAuth === 'function') {
        actionWrap.appendChild(makeButton('申请辅助操作授权', '', async () => {
          setStatus('正在申请鸿蒙输入注入授权（请留意系统弹窗）…', '');
          try {
            const res = await api.requestCuaAuth();
            setStatus(res?.ok ? `辅助操作已授权 (${res.status})。` : `授权未完成: ${res?.error || res?.status || '未知'}`, res?.ok ? 'ok' : 'error');
            await refresh(true);
          } catch (e) {
            setStatus(`授权请求失败: ${e?.message || e}`, 'error');
          }
        }));
      }
      const configured = Boolean(svc.info?.configured);
      actionWrap.appendChild(makeButton(configured ? '移除配置' : (svc.isCua ? '一键开启' : '一键接入'), configured ? 'danger' : 'primary', async () => {
        try {
          const res = await api.toggleMcpPreset(svc.preset, !configured);
          if (res?.ok) {
            setStatus(`已${configured ? '移除' : '写入'} ${svc.title} 至 ${res.configPath}，重启应用后生效。`, 'ok');
            await refresh(true);
          } else {
            setStatus(`更新配置失败: ${res?.error || '未知错误'}`, 'error');
          }
        } catch (e) {
          setStatus(`更新配置失败: ${e?.message || e}`, 'error');
        }
      }));
      row.appendChild(actionWrap);
      secMcp.appendChild(row);
    }
    bodyEl.appendChild(secMcp);

    // 4. Quick Folders & Built-in Toolchain
    const secTools = el('div', 'ark-hub-section');
    secTools.appendChild(el('div', 'ark-hub-section-title', '4. 快捷目录与内置工具链'));
    const dirBtns = el('div', 'ark-hub-btn-row');
    for (const [target, label] of [
      ['documents', '打开文档'],
      ['desktop', '打开桌面'],
      ['downloads', '打开下载'],
      ['captures', '打开截屏目录'],
      ['gemini', '打开 ~/.gemini'],
    ]) {
      dirBtns.appendChild(makeButton(label, '', async () => {
        const res = await api.openLocalPath(target);
        if (!res?.ok) {
          setStatus(`打开目录失败: ${res?.error || '未知错误'}`, 'error');
        } else {
          setStatus(`已打开: ${res.path}`, 'ok');
        }
      }));
    }
    secTools.appendChild(dirBtns);

    const chips = el('div', 'ark-hub-chips');
    for (const t of state.tools || []) {
      chips.appendChild(el('span', `ark-hub-chip ${t.ok ? 'ok' : 'off'}`, `${t.ok ? '✓' : '×'} ${t.name}`));
    }
    secTools.appendChild(chips);
    bodyEl.appendChild(secTools);

    bodyEl.appendChild(statusBar);
  }

  async function refresh(keepStatus) {
    if (!keepStatus) setStatus('正在探测本机权限与服务状态…', '');
    try {
      const state = await api.probeCapabilities();
      if (state?.ok) {
        renderState(state);
        if (!keepStatus) setStatus('状态已刷新。', 'ok');
      } else {
        setStatus('探测返回异常状态。', 'error');
      }
    } catch (e) {
      setStatus(`探测失败: ${e?.message || e}`, 'error');
    }
  }

  function ensureModal() {
    if (backdrop) return;
    backdrop = el('div', '');
    backdrop.id = 'ark-hub-backdrop';
    backdrop.hidden = true;
    backdrop.addEventListener('click', (e) => {
      if (e.target === backdrop) closeModal();
    });

    const modal = el('div', '');
    modal.id = 'ark-hub-modal';
    modal.setAttribute('role', 'dialog');
    modal.setAttribute('aria-modal', 'true');
    modal.setAttribute('aria-label', 'ArkGravity 鸿蒙 PC 本机能力中心');

    const header = el('div', 'ark-hub-header');
    const titleBox = el('div', '');
    titleBox.appendChild(el('div', 'ark-hub-title', 'ArkGravity · 鸿蒙 PC 本机能力中心'));
    titleBox.appendChild(el('div', 'ark-hub-subtitle', '统一管理本机权限、文件夹授权、截屏、防休眠与 DevBox / 海泰浏览器直连'));
    header.appendChild(titleBox);

    const actions = el('div', 'ark-hub-header-actions');
    actions.appendChild(makeButton('关闭', '', closeModal));
    header.appendChild(actions);

    bodyEl = el('div', 'ark-hub-body');
    statusBar = el('div', 'ark-hub-status-bar', '就绪。');

    modal.appendChild(header);
    modal.appendChild(bodyEl);
    backdrop.appendChild(modal);
    document.body.appendChild(backdrop);
  }

  function openModal() {
    ensureModal();
    isOpen = true;
    backdrop.hidden = false;
    if (lastState) renderState(lastState);
    void refresh(false);
  }

  function closeModal() {
    isOpen = false;
    if (backdrop) backdrop.hidden = true;
  }

  function mountTrigger() {
    if (document.getElementById('ark-hub-trigger') || !document.body) return;
    const btn = el('button', '');
    btn.id = 'ark-hub-trigger';
    btn.type = 'button';
    btn.title = '打开 ArkGravity 鸿蒙 PC 本机能力中心';
    btn.appendChild(el('span', 'ark-hub-dot'));
    btn.appendChild(el('span', '', '鸿蒙能力'));
    btn.addEventListener('click', () => {
      if (isOpen) closeModal();
      else openModal();
    });
    document.body.appendChild(btn);
  }

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && isOpen) {
      e.preventDefault();
      closeModal();
    }
  });

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', mountTrigger, { once: true });
  } else {
    mountTrigger();
  }
})();
"""


def build_brand_relabel_js() -> str:
    """Safely relabel UI chrome brand strings ('Antigravity'/'Antigravity Dev') to 'ArkGravity'."""
    return """
/*__agArkGravityBrandV2*/
(() => {
  const TARGET_BRAND = 'ArkGravity';
  const SKIP_TAGS = new Set(['PRE', 'CODE', 'TEXTAREA', 'INPUT', 'SCRIPT', 'STYLE', 'SVG', 'PATH', 'NOSCRIPT']);
  const SKIP_SELECTOR = 'pre, code, textarea, input, [contenteditable="true"], [data-message-id], .markdown, .prose, script, style, svg';
  const EXACT_RE = /^(\\s*)Antigravity(?:\\s+Dev)?(\\s*)$/;
  const WORD_RE = /\\bAntigravity(?:\\s+Dev)?\\b/g;
  const PRESERVE_RE = /Terms of Service|Google Antigravity Terms|Antigravity IDE|Antigravity Starter Quota|:\\/\\//i;
  let scheduled = false;

  function relabelTitle() {
    if (document.title && /Antigravity/i.test(document.title)) {
      document.title = document.title.replace(/Antigravity(?:\\s+Dev)?/gi, TARGET_BRAND);
    }
  }

  function relabelNode(root) {
    if (!root || typeof document.createTreeWalker !== 'function') return;
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    let node;
    while ((node = walker.nextNode())) {
      const val = node.nodeValue;
      if (!val || val.length > 120 || val.indexOf('Antigravity') === -1) continue;
      if (PRESERVE_RE.test(val)) continue;
      const parent = node.parentElement;
      if (!parent || SKIP_TAGS.has(parent.tagName)) continue;
      if (parent.closest && parent.closest(SKIP_SELECTOR)) continue;
      if (EXACT_RE.test(val)) {
        node.nodeValue = val.replace(EXACT_RE, `$1${TARGET_BRAND}$2`);
      } else if (val.indexOf('/') === -1 && val.indexOf('\\\\') === -1) {
        node.nodeValue = val.replace(WORD_RE, TARGET_BRAND);
      }
    }
  }

  function upgradeHomeGreetingLogo() {
    try {
      const greetings = document.querySelectorAll('[data-testid="home-greeting"]');
      for (const greeting of greetings) {
        const nativeMarks = greeting.querySelectorAll('.home-greeting-mark');
        for (const mark of nativeMarks) {
          mark.style.setProperty('display', 'none', 'important');
        }
        if (!greeting.querySelector('img.ag-official-home-logo')) {
          const img = document.createElement('img');
          img.className = 'ag-official-home-logo';
          img.src = './ark-agy-logo.png';
          img.alt = 'ArkGravity';
          img.width = 26;
          img.height = 26;
          img.decoding = 'async';
          img.draggable = false;
          greeting.insertBefore(img, greeting.firstChild);
        }
      }
    } catch {}
  }

  function run() {
    scheduled = false;
    try {
      relabelTitle();
      upgradeHomeGreetingLogo();
      if (document.body) relabelNode(document.body);
    } catch {}
  }

  function schedule() {
    if (scheduled) return;
    scheduled = true;
    if (typeof requestAnimationFrame === 'function') {
      requestAnimationFrame(run);
    } else {
      setTimeout(run, 16);
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', run, { once: true });
  } else {
    run();
  }

  try {
    const target = document.documentElement || document.body;
    if (target && typeof MutationObserver === 'function') {
      const mo = new MutationObserver(schedule);
      mo.observe(target, { childList: true, subtree: true, characterData: true });
    }
  } catch {}
})();
"""


def build_update_checker_js(repo: str, current_version: str) -> str:
    """Build non-blocking GitHub Releases update checker widget for ArkGravity."""
    repo_json = _to_json(repo)
    ver_json = _to_json(current_version)
    return f"""
/*__agPlusUpdateCheckerV1*/
(() => {{
  const REPO = {repo_json};
  const CURRENT_VERSION = {ver_json};
  const CACHE_KEY = 'ag_plus_update_cache_v1';
  const DISMISS_KEY = 'ag_plus_update_dismissed_v1';
  const CACHE_TTL_MS = 43200000;
  const FETCH_TIMEOUT_MS = 6000;
  const AUTO_DELAY_MS = 8000;

  globalThis.__agPlusVersion = CURRENT_VERSION;
  globalThis.__agPlusRepo = REPO;

  function parsePlusVersion(raw) {{
    const cleaned = String(raw || '').trim().replace(/^v/i, '');
    if (!cleaned) return null;
    const match = cleaned.match(/^(\\d+(?:\\.\\d+)*)(?:-(?:patch\\.?|plus\\.)(\\d+))?/i);
    if (!match) return null;
    const nums = match[1].split('.').map((n) => parseInt(n, 10) || 0);
    const plus = match[2] !== undefined ? parseInt(match[2], 10) : 0;
    return {{ nums, plus }};
  }}

  function comparePlusVersions(latestTag, currentVersion) {{
    const a = parsePlusVersion(latestTag);
    const b = parsePlusVersion(currentVersion);
    if (!a || !b) return 0;
    const maxLen = Math.max(a.nums.length, b.nums.length);
    for (let i = 0; i < maxLen; i += 1) {{
      const av = a.nums[i] || 0;
      const bv = b.nums[i] || 0;
      if (av !== bv) return av > bv ? 1 : -1;
    }}
    if (a.plus !== b.plus) return a.plus > b.plus ? 1 : -1;
    return 0;
  }}

  function readStorage(key) {{
    try {{
      return localStorage.getItem(key);
    }} catch {{
      return null;
    }}
  }}

  function writeStorage(key, value) {{
    try {{
      localStorage.setItem(key, value);
    }} catch {{}}
  }}

  function ensureStyle() {{
    if (document.getElementById('ag-update-pill-style')) return;
    const style = document.createElement('style');
    style.id = 'ag-update-pill-style';
    style.textContent = `
      #ag-update-pill {{
        position: fixed;
        right: 16px;
        bottom: 16px;
        z-index: 9999;
        display: flex;
        align-items: center;
        gap: 8px;
        padding: 7px 10px 7px 12px;
        border-radius: 10px;
        background: #161B22;
        border: 1px solid rgba(66, 133, 244, 0.45);
        color: #E6EDF3;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
        font-size: 12px;
        line-height: 1;
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.42);
        opacity: 0;
        transform: translateY(8px);
        transition: transform 200ms cubic-bezier(0.22, 1, 0.36, 1), opacity 200ms cubic-bezier(0.22, 1, 0.36, 1);
      }}
      #ag-update-pill.ag-visible {{
        opacity: 1;
        transform: translateY(0);
      }}
      #ag-update-pill-icon {{
        width: 14px;
        height: 14px;
        flex: 0 0 14px;
        color: #4285F4;
      }}
      #ag-update-pill-action {{
        border: 0;
        border-radius: 6px;
        background: #4285F4;
        color: #FFFFFF;
        font-size: 11px;
        font-weight: 600;
        padding: 5px 9px;
        min-height: 24px;
        cursor: pointer;
        transition: transform 140ms ease, opacity 140ms ease;
      }}
      #ag-update-pill-action:hover {{
        opacity: 0.92;
      }}
      #ag-update-pill-action:active {{
        transform: scale(0.96);
      }}
      #ag-update-pill-close {{
        border: 0;
        background: transparent;
        color: #8B949E;
        font-size: 16px;
        line-height: 1;
        width: 24px;
        height: 24px;
        border-radius: 6px;
        cursor: pointer;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        transition: transform 140ms ease, opacity 140ms ease;
      }}
      #ag-update-pill-close:hover {{
        color: #E6EDF3;
        opacity: 0.9;
      }}
      #ag-update-pill-close:active {{
        transform: scale(0.92);
      }}
      @media (prefers-reduced-motion: reduce) {{
        #ag-update-pill,
        #ag-update-pill-action,
        #ag-update-pill-close {{
          transition: none;
        }}
      }}
    `;
    (document.head || document.documentElement).appendChild(style);
  }}

  function showUpdatePill(tagName, releaseUrl) {{
    if (!document.body) return;
    const existing = document.getElementById('ag-update-pill');
    if (existing) existing.remove();
    ensureStyle();

    const pill = document.createElement('div');
    pill.id = 'ag-update-pill';
    pill.setAttribute('role', 'status');

    const iconWrap = document.createElement('span');
    iconWrap.id = 'ag-update-pill-icon';
    iconWrap.innerHTML = '<svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M8 2.5v7.5"/><path d="M5 7.5 8 10.5l3-3"/><path d="M3 13h10"/></svg>';

    const label = document.createElement('span');
    label.textContent = `发现新版本 ${{tagName}}`;

    const action = document.createElement('button');
    action.id = 'ag-update-pill-action';
    action.type = 'button';
    action.textContent = '查看更新';
    action.addEventListener('click', () => {{
      const safeUrl = String(releaseUrl || `https://github.com/${{REPO}}/releases/latest`);
      window.open(safeUrl, '_blank', 'noopener,noreferrer');
    }});

    const closeBtn = document.createElement('button');
    closeBtn.id = 'ag-update-pill-close';
    closeBtn.type = 'button';
    closeBtn.setAttribute('aria-label', '关闭更新提示');
    closeBtn.textContent = '×';
    closeBtn.addEventListener('click', () => {{
      writeStorage(DISMISS_KEY, tagName);
      pill.classList.remove('ag-visible');
      setTimeout(() => pill.remove(), 220);
    }});

    pill.append(iconWrap, label, action, closeBtn);
    document.body.appendChild(pill);
    requestAnimationFrame(() => pill.classList.add('ag-visible'));
  }}

  async function checkUpdate(force = false) {{
    if (!REPO || typeof fetch !== 'function') return null;
    try {{
      let release = null;
      if (!force) {{
        const rawCache = readStorage(CACHE_KEY);
        if (rawCache) {{
          const cached = JSON.parse(rawCache);
          if (cached && typeof cached.ts === 'number' && (Date.now() - cached.ts) < CACHE_TTL_MS && cached.release) {{
            release = cached.release;
          }}
        }}
      }}
      if (!release) {{
        const controller = typeof AbortController === 'function' ? new AbortController() : null;
        const timer = controller ? setTimeout(() => controller.abort(), FETCH_TIMEOUT_MS) : 0;
        try {{
          const resp = await fetch(`https://api.github.com/repos/${{REPO}}/releases/latest`, {{
            headers: {{ Accept: 'application/vnd.github+json' }},
            signal: controller ? controller.signal : undefined,
          }});
          if (!resp || !resp.ok) return null;
          const data = await resp.json();
          release = {{
            tag_name: typeof data?.tag_name === 'string' ? data.tag_name : '',
            html_url: typeof data?.html_url === 'string' ? data.html_url : '',
          }};
          writeStorage(CACHE_KEY, JSON.stringify({{ ts: Date.now(), release }}));
        }} finally {{
          if (timer) clearTimeout(timer);
        }}
      }}
      const latestTag = release?.tag_name;
      if (!latestTag) return null;
      const isNewer = comparePlusVersions(latestTag, CURRENT_VERSION) > 0;
      if (isNewer && (force || readStorage(DISMISS_KEY) !== latestTag)) {{
        showUpdatePill(latestTag, release.html_url);
      }}
      return {{ current: CURRENT_VERSION, latest: latestTag, hasUpdate: isNewer, url: release.html_url }};
    }} catch {{
      return null;
    }}
  }}

  globalThis.__agCheckUpdate = checkUpdate;

  const scheduleCheck = () => {{
    setTimeout(() => {{ void checkUpdate(false); }}, AUTO_DELAY_MS);
  }};
  if (document.readyState === 'complete') {{
    scheduleCheck();
  }} else {{
    window.addEventListener('load', scheduleCheck, {{ once: true }});
  }}
}})();
"""


def build_agy_palette_override_css() -> str:
    """High-specificity Antigravity tech palette override without altering layout or interactions."""
    return """
/* === Antigravity (AGY) Tech Palette Override === */
html[data-ag-cs-style][data-ag-cs-palette="claude-dark"],
html[data-ag-cs-style][data-ag-cs-palette="claude-dark"][data-ag-cs-host-theme],
html[data-ag-cs-style][data-ag-cs-palette="claude-dark"] > body,
html[data-ag-cs-style][data-ag-cs-palette="claude-dark"] > body.theme-light,
html[data-ag-cs-style][data-ag-cs-palette="claude-dark"] > body.light-theme,
html[data-ag-cs-style][data-ag-cs-palette="claude-dark"] > body.light {
  color-scheme: dark !important;

  /* --background intentionally follows Settings theme */
  --content: #0B0E14 !important;
  --shell: #0B0E14 !important;
  --shell-canvas: #121722 !important;
  --body-background: #0B0E14 !important;
  --foreground: #E8EEF8 !important;

  --sidebar: #121722 !important;
  --sidebar-secondary: #1B2335 !important;
  --sidebar-muted: #161C2A !important;

  --card: #161C2A !important;
  --card-border: rgba(96, 165, 250, 0.14) !important;
  --border: rgba(96, 165, 250, 0.14) !important;
  --popover: #161C2A !important;
  --popover-foreground: #E8EEF8 !important;
  --glass: #161C2A !important;
  --glass-border: rgba(96, 165, 250, 0.18) !important;
  --glass-shadow: 0 20px 44px -12px rgb(0 0 0 / 0.56), 0 3px 10px -2px rgb(0 0 0 / 0.34) !important;

  --secondary: #161C2A !important;
  --secondary-foreground: #B6C2D9 !important;
  --muted: #121722 !important;
  --muted-foreground: #8C9AB5 !important;
  --placeholder: #62718E !important;

  --primary-foreground: #FFFFFF !important;
  --link: color-mix(in srgb, var(--primary, #4285F4) 78%, #ffffff) !important;
  --error: #F87171 !important;
  --warning: #FBBF24 !important;
  --success: #34D399 !important;
  --code-foreground: #E2E8F0 !important;
  --home-glow: radial-gradient(ellipse 68% 48% at 50% 6%, rgba(66, 133, 244, 0.14) 0%, rgba(99, 102, 241, 0.06) 38%, transparent 72%) !important;
  --scrim: rgba(4, 7, 13, 0.72) !important;
  --glass-highlight: transparent !important;

  --onyx-frame: #121722 !important;
  --onyx-well: #121722 !important;
  --onyx-raised: #161C2A !important;
  --onyx-selected: #1B2335 !important;
  --onyx-key: #222C42 !important;

  --fg-cursor: var(--primary, #4285F4) !important;
  --ag-user-bubble: #1B2335 !important;
  --ag-composer-border: color-mix(in srgb, var(--primary, #4285F4) 18%, transparent) !important;
  --ag-composer-border-focus: color-mix(in srgb, var(--primary, #4285F4) 50%, transparent) !important;
  --ag-accent-fill: var(--primary, #4285F4) !important;
  --ag-accent-fill-hover: color-mix(in srgb, var(--primary, #4285F4) 82%, #ffffff) !important;
  --ag-focus: color-mix(in srgb, var(--primary, #4285F4) 55%, transparent) !important;
  --ag-selection: color-mix(in srgb, var(--primary, #4285F4) 28%, transparent) !important;
  --ag-scroll-thumb: rgba(96, 165, 250, 0.22) !important;
  --ag-scroll-thumb-active: rgba(96, 165, 250, 0.42) !important;
  --ag-sidebar-text: #B6C2D9 !important;
  --ag-sidebar-text-strong: #E8EEF8 !important;
  --ag-sidebar-label: #8C9AB5 !important;

  --focus-ring-color: rgba(66, 133, 244, 0.45) !important;
  --focus-ring-offset-color: #0B0E14 !important;
  --bg-selection: rgba(66, 133, 244, 0.28) !important;
  --bg-selection-overlay: rgba(66, 133, 244, 0.20) !important;
  --bg-cursor-line: rgba(96, 165, 250, 0.06) !important;

  --ag-cs-canvas: #0B0E14 !important;
  --ag-cs-sidebar: #121722 !important;
  --ag-cs-composer-bg: #161C2A !important;
  --ag-cs-popover-bg: #161C2A !important;
  --ag-cs-panel-bg: rgba(18, 23, 34, 0.94) !important;
  --ag-cs-tile-bg: rgba(27, 35, 53, 0.88) !important;
  --ag-cs-tile-border: rgba(96, 165, 250, 0.14) !important;
  --ag-cs-pill-bg: rgba(22, 28, 42, 0.86) !important;
  --ag-cs-pill-border: rgba(96, 165, 250, 0.14) !important;
  --ag-cs-tab-active: #222C42 !important;
  --ag-cs-bubble: rgba(96, 165, 250, 0.08) !important;
  --ag-cs-border-1: rgba(96, 165, 250, 0.14) !important;
  --ag-cs-border-2: rgba(96, 165, 250, 0.22) !important;
  --ag-cs-hover-wash: rgba(96, 165, 250, 0.10) !important;
  --ag-cs-focus-ring: rgba(96, 165, 250, 0.45) !important;
  --ag-cs-focus-halo: rgba(66, 133, 244, 0.16) !important;
  --ag-cs-composer-shadow: 0 6px 20px rgba(0, 0, 0, 0.42), 0 0 0 1px rgba(96, 165, 250, 0.08) !important;
  --ag-cs-accent: var(--primary, #4285F4) !important;
  --ag-cs-data-ink: var(--primary, #4285F4) !important;
  --ag-cs-heat-empty: #1A2234 !important;
  --ag-cs-effort-low: #38BDF8 !important;
  --ag-cs-effort-med: #4285F4 !important;
  --ag-cs-effort-high: #60A5FA !important;
  --ag-cs-effort-xhigh: #22D3EE !important;
  --ag-cs-tip-bg: #161C2A !important;
  --ag-cs-tip-fg: #E8EEF8 !important;
  --ag-cs-scroll: rgba(96, 165, 250, 0.22) !important;
  --ag-cs-scroll-hover: rgba(96, 165, 250, 0.42) !important;

  --vscode-editor-background: #0B0E14 !important;
  --vscode-editorGutter-background: #0B0E14 !important;
  --vscode-sideBar-background: #121722 !important;
  --vscode-panel-background: #0B0E14 !important;
  --vscode-titleBar-activeBackground: #121722 !important;
  --vscode-button-background: var(--primary, #4285F4) !important;
  --vscode-button-hoverBackground: color-mix(in srgb, var(--primary, #4285F4) 82%, #ffffff) !important;
  --vscode-textLink-foreground: color-mix(in srgb, var(--primary, #4285F4) 78%, #ffffff) !important;
}

/* Heatmap blue -> cyan ramp */
html[data-ag-cs-style] .ag-cs-home-heat-cell {
  background: #1A2234 !important;
}
html[data-ag-cs-style] .ag-cs-home-heat-cell[data-level="1"] {
  background: color-mix(in srgb, var(--primary, #4285F4) 24%, #1A2234) !important;
}
html[data-ag-cs-style] .ag-cs-home-heat-cell[data-level="2"] {
  background: color-mix(in srgb, var(--primary, #4285F4) 44%, #1A2234) !important;
}
html[data-ag-cs-style] .ag-cs-home-heat-cell[data-level="3"] {
  background: color-mix(in srgb, var(--primary, #4285F4) 66%, #1A2234) !important;
}
html[data-ag-cs-style] .ag-cs-home-heat-cell[data-level="4"] {
  background: color-mix(in srgb, var(--primary, #4285F4) 84%, #1A2234) !important;
}
html[data-ag-cs-style] .ag-cs-home-heat-cell[data-level="5"] {
  background: var(--primary, #4285F4) !important;
}

/* Hard-disable removed ripple & mascot visuals */
html[data-ag-cs-style] .ag-cs-ripple-host,
html[data-ag-cs-style] .ag-cs-ripple-canvas,
html[data-ag-cs-style] .ag-cs-crab,
html[data-ag-cs-style] .ag-cs-crab-hat,
html[data-ag-cs-style] .ag-cs-crab-hat-burst {
  display: none !important;
}

/* === Antigravity (AGY) Deep Space Transparent Foreground over Middle-Layer Particle Stage === */
html[data-ag-cs-style][data-ag-cs-palette="claude-dark"],
html[data-ag-cs-style][data-ag-cs-palette="claude-dark"] body {
  background-color: #090C12 !important;
}
html[data-ag-cs-style][data-ag-cs-palette="claude-dark"] #root {
  position: relative;
  z-index: 1;
  background: transparent !important;
  background-color: transparent !important;
}
html[data-ag-cs-style][data-ag-cs-palette="claude-dark"] .agy-shell:not([data-has-browser-hole="true"]),
html[data-ag-cs-style][data-ag-cs-palette="claude-dark"] .agy-sheet:not([data-has-browser-hole="true"]),
html[data-ag-cs-style][data-ag-cs-palette="claude-dark"] .agy-sheet:is([data-ag-cs-in-home="1"], [data-ag-cs-home-sheet="1"]):not([data-has-browser-hole="true"]) {
  --background: transparent !important;
  --ag-cs-canvas: transparent !important;
  background: transparent !important;
  background-color: transparent !important;
  background-image: none !important;
}
/* Protect dialogs, settings modal, menus & popovers with opaque surface */
html[data-ag-cs-style][data-ag-cs-palette="claude-dark"] :is([role="dialog"], .settings-modal-container, [data-radix-popper-content-wrapper], [role="menu"], [role="listbox"]) {
  --background: #121722 !important;
  background-color: #121722 !important;
}
/* Center Home greeting & usage stats dashboard card */
html[data-ag-cs-style][data-ag-cs-home="studio"] :is(.agy-home, .agy-sheet[data-ag-cs-in-home="1"]) [data-testid="home-greeting"] {
  justify-content: center !important;
}
html[data-ag-cs-style][data-ag-cs-home="studio"] .ag-cs-home-panel-seat {
  align-items: center !important;
}
html[data-ag-cs-style][data-ag-cs-home="studio"] .ag-cs-home-panel {
  margin-left: auto !important;
  margin-right: auto !important;
}
/* Apple-style borderless rounded sidebar (removes misaligned outer ring on + 新建对话) */
html[data-ag-cs-style] [data-testid="new-conversation-button"],
html[data-ag-cs-style] div:has(> [data-testid="new-conversation-button"]) {
  border: none !important;
  outline: none !important;
  box-shadow: none !important;
}
html[data-ag-cs-style] [data-testid="new-conversation-button"],
html[data-ag-cs-style] [data-testid="automations-button"],
html[data-ag-cs-style] [data-testid="conversation-row-sidebar"],
html[data-ag-cs-style] button[data-testid="project-header"] {
  border-radius: 10px !important;
}
html[data-ag-cs-style] [data-testid="new-conversation-button"]:hover,
html[data-ag-cs-style] [data-testid="automations-button"]:hover,
html[data-ag-cs-style] [data-testid="conversation-row-sidebar"]:hover,
html[data-ag-cs-style] button[data-testid="project-header"]:hover {
  background: color-mix(in srgb, var(--foreground, #ffffff) 7%, transparent) !important;
}
/* Official multi-color Home AGY PNG logo */
html[data-ag-cs-style] [data-testid="home-greeting"] img.ag-official-home-logo {
  display: block !important;
  width: 26px !important;
  height: 26px !important;
  min-width: 26px !important;
  min-height: 26px !important;
  object-fit: contain !important;
  flex-shrink: 0 !important;
  pointer-events: none !important;
  user-select: none !important;
}
html[data-ag-cs-style] [data-testid="home-greeting"]:has(img.ag-official-home-logo) .home-greeting-mark {
  display: none !important;
}

/* Keep inner home & conversation wrappers transparent so middle-layer #ag-ambient-stage shines through */
html[data-ag-cs-style][data-ag-cs-palette="claude-dark"] .agy-home,
html[data-ag-cs-style][data-ag-cs-palette="claude-dark"] [data-testid="conversation-view"],
html[data-ag-cs-style][data-ag-cs-palette="claude-dark"] [data-testid="sidebar-split"],
html[data-ag-cs-style][data-ag-cs-palette="claude-dark"] [data-testid="aux-pane-split"],
html[data-ag-cs-style][data-ag-cs-palette="claude-dark"] .agy-inset-shell,
html[data-ag-cs-style][data-ag-cs-palette="claude-dark"] main.bg-background,
html[data-ag-cs-style][data-ag-cs-palette="claude-dark"] .agy-sheet:not([data-has-browser-hole="true"]) > div:not([role="dialog"]):not([role="menu"]),
html[data-ag-cs-style][data-ag-cs-palette="claude-dark"] .agy-sheet:not([data-has-browser-hole="true"]) .bg-background:not(.surface-composer-card):not([role="dialog"]):not([role="menu"]):not([role="listbox"]):not(.ag-cs-home-panel) {
  background: transparent !important;
  background-color: transparent !important;
  background-image: none !important;
}

/* === Seamless Top Navigation Bar === */
html[data-ag-cs-style][data-ag-cs-palette="claude-dark"] .agy-sheet > div:has([data-testid="pane-titlebar-toolbar"]),
html[data-ag-cs-style][data-ag-cs-palette="claude-dark"] .agy-sheet [data-testid="pane-titlebar-toolbar"],
html[data-ag-cs-style][data-ag-cs-palette="claude-dark"] .agy-sheet > header,
html[data-ag-cs-style][data-ag-cs-palette="claude-dark"] .agy-sheet > div.border-b:has([data-testid="pane-titlebar-toolbar"]) {
  background: transparent !important;
  background-color: transparent !important;
  border-bottom: none !important;
  border-bottom-color: transparent !important;
  box-shadow: none !important;
}
/* Home sheet: float topbar seamlessly with no empty header band */
html[data-ag-cs-style][data-ag-cs-palette="claude-dark"] .agy-sheet:is([data-ag-cs-in-home="1"], [data-ag-cs-home-sheet="1"]) > div:has([data-testid="pane-titlebar-toolbar"]) {
  position: absolute !important;
  top: 0 !important;
  left: 0 !important;
  right: 0 !important;
  z-index: 4 !important;
  pointer-events: none !important;
  background: transparent !important;
}
html[data-ag-cs-style][data-ag-cs-palette="claude-dark"] .agy-sheet:is([data-ag-cs-in-home="1"], [data-ag-cs-home-sheet="1"]) > div:has([data-testid="pane-titlebar-toolbar"]) button,
html[data-ag-cs-style][data-ag-cs-palette="claude-dark"] .agy-sheet:is([data-ag-cs-in-home="1"], [data-ag-cs-home-sheet="1"]) > div:has([data-testid="pane-titlebar-toolbar"]) a,
html[data-ag-cs-style][data-ag-cs-palette="claude-dark"] .agy-sheet:is([data-ag-cs-in-home="1"], [data-ag-cs-home-sheet="1"]) > div:has([data-testid="pane-titlebar-toolbar"]) [role="button"] {
  pointer-events: auto !important;
}
/* Conversation sheet: smooth top-to-transparent gradient so scrolled text blends softly */
html[data-ag-cs-style][data-ag-cs-palette="claude-dark"] .agy-sheet:not([data-ag-cs-in-home="1"]):not([data-ag-cs-home-sheet="1"]) > div:has([data-testid="pane-titlebar-toolbar"]) {
  background: linear-gradient(180deg, rgba(9, 12, 18, 0.72) 0%, rgba(9, 12, 18, 0.28) 65%, transparent 100%) !important;
  border-bottom: none !important;
  box-shadow: none !important;
}

/* Elevated frosted glass card for Home usage stats & 120Hz smooth micro-transitions */
html[data-ag-cs-style][data-ag-cs-palette="claude-dark"] .ag-cs-home-panel {
  background: rgba(18, 24, 38, 0.72) !important;
  backdrop-filter: blur(18px) saturate(140%) !important;
  -webkit-backdrop-filter: blur(18px) saturate(140%) !important;
  border: 1px solid rgba(147, 197, 253, 0.16) !important;
  box-shadow:
    inset 0 1px 0 rgba(191, 219, 254, 0.12),
    0 18px 42px -14px rgba(0, 0, 0, 0.58) !important;
  transition: transform 180ms cubic-bezier(0.2, 0.8, 0.2, 1),
    border-color 180ms cubic-bezier(0.2, 0.8, 0.2, 1),
    box-shadow 180ms cubic-bezier(0.2, 0.8, 0.2, 1) !important;
}

html[data-ag-cs-style][data-ag-cs-palette="claude-dark"] .ag-cs-home-panel:hover {
  border-color: rgba(96, 165, 250, 0.24) !important;
}

/* === 120Hz Middle-Layer Interactive Particle Stage === */
#ag-ambient-stage {
  position: fixed;
  inset: 0;
  z-index: 0;
  pointer-events: none;
  overflow: hidden;
  contain: strict;
  background:
    radial-gradient(ellipse 74% 50% at 54% -6%, rgba(66, 133, 244, 0.18) 0%, rgba(99, 102, 241, 0.06) 42%, transparent 74%),
    radial-gradient(circle 540px at 92% 94%, rgba(34, 211, 238, 0.11) 0%, transparent 66%),
    radial-gradient(circle 520px at 6% 88%, rgba(139, 92, 246, 0.08) 0%, transparent 64%);
}
body[data-has-browser-hole="true"] #ag-ambient-stage {
  display: none !important;
}
#ag-ambient-stage .ag-amb-orb {
  position: absolute;
  border-radius: 9999px;
  will-change: transform;
  transform: translate3d(0, 0, 0);
  pointer-events: none;
}
#ag-ambient-stage .ag-amb-orb-a {
  width: 720px;
  height: 540px;
  top: -190px;
  left: 18%;
  background: radial-gradient(circle, color-mix(in srgb, var(--primary, #4285F4) 26%, transparent) 0%, color-mix(in srgb, var(--primary, #6366F1) 10%, transparent) 46%, transparent 74%);
  animation: ag-aurora-a 18s ease-in-out infinite alternate;
}
#ag-ambient-stage .ag-amb-orb-b {
  width: 620px;
  height: 620px;
  bottom: -220px;
  right: -90px;
  background: radial-gradient(circle, rgba(34, 211, 238, 0.16) 0%, color-mix(in srgb, var(--primary, #38BDF8) 8%, transparent) 48%, transparent 74%);
  animation: ag-aurora-b 22s ease-in-out infinite alternate;
}
@keyframes ag-aurora-a {
  0%   { transform: translate3d(-4%, 0%, 0) scale(1); }
  100% { transform: translate3d(10%, 6%, 0) scale(1.10); }
}
@keyframes ag-aurora-b {
  0%   { transform: translate3d(0%, 0%, 0) scale(1); }
  100% { transform: translate3d(-8%, -6%, 0) scale(1.12); }
}
#ag-particle-canvas {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  display: block;
}
"""


def build_splash_snippet(is_preview: bool = False) -> str:
    """Build the cross-device Worker WebGL2 + WAAPI single-anchor splash."""
    _ = is_preview
    return r"""    <style id="ag-splash-css">
      html,
      body,
      #root {
        background-color: #0B0E14;
      }
      #hm-start {
        display: none !important;
      }
      #ag-splash-overlay {
        position: fixed;
        inset: 0;
        z-index: 2147483646;
        background: transparent;
        overflow: hidden;
        opacity: 1;
        transform: translate3d(0, 0, 0) scale(1);
        will-change: opacity, transform;
        transform-origin: center center;
        transition: opacity 400ms cubic-bezier(0.22, 1, 0.36, 1),
          transform 400ms cubic-bezier(0.22, 1, 0.36, 1);
        font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
        color: #f8fafc;
        user-select: none;
      }
      #ag-splash-overlay.ag-sp-fade {
        opacity: 0;
        transform: scale(0.92);
        pointer-events: none;
      }
      .ag-sp-defs {
        position: absolute;
        width: 0;
        height: 0;
        pointer-events: none;
      }
      .ag-sp-canvas {
        position: absolute;
        inset: 0;
        width: 100%;
        height: 100%;
        display: block;
        transform: translate3d(0, 0, 0);
        will-change: opacity, transform;
        pointer-events: none;
      }
      .ag-sp-morph-canvas {
        position: fixed;
        inset: 0;
        width: 100%;
        height: 100%;
        display: block;
        z-index: 1;
        transform: translate3d(0, 0, 0);
        will-change: opacity, transform;
        pointer-events: none;
      }
      #ag-shared-hero {
        position: fixed;
        left: 0;
        top: 0;
        z-index: 2147483647;
        pointer-events: none;
        transform-origin: center center;
        will-change: transform;
        contain: layout style paint;
      }
      .ag-sp-skip {
        position: fixed;
        top: 16px;
        right: 20px;
        z-index: 2;
        appearance: none;
        background: rgba(255, 255, 255, 0.06);
        color: rgba(226, 232, 240, 0.85);
        border: 1px solid rgba(255, 255, 255, 0.18);
        border-radius: 999px;
        padding: 6px 14px;
        font: 500 11px/1 ui-monospace, SFMono-Regular, Menlo, monospace;
        letter-spacing: 0.06em;
        cursor: pointer;
        transition: color 180ms ease, border-color 180ms ease, background-color 180ms ease, transform 140ms ease;
      }
      .ag-sp-skip:hover {
        color: #ffffff;
        background: rgba(255, 255, 255, 0.12);
        border-color: rgba(96, 165, 250, 0.65);
      }
      .ag-sp-skip:active {
        transform: scale(0.95);
      }
    </style>
    <script id="ag-splash-script" data-ag-full-patch="1">
      (() => {
        if (window.__agSplashMounted) return;
        window.__agSplashMounted = true;

        const FLIGHT_DUR_MS = 520;
        const FADE_OUT_MS = 400;
        const POLL_INTERVAL_MS = 50;
        const LAUNCH_DELAY_MS = 40;
        const RESIZE_DEBOUNCE_MS = 80;
        const HARD_TIMEOUT_MS = 16500;
        const ARCH_RATIO = 0.195;
        const SVG_RATIO = 180 / 75;

        // Real Antigravity A-logo anchor priority list
        const LANDING_SELECTORS = [
          '[data-testid="home-greeting"] img.ag-official-home-logo',
          '[data-testid="home-greeting"] .home-greeting-mark svg',
          '[data-testid="home-greeting"] .home-greeting-mark',
          '[data-testid="app-icon-new-conversation-button"] svg',
          '[data-testid="sidebar-header-logo"] svg',
        ];

        const ELEMENTS = [
          [1, 'H', 1, 1], [2, 'He', 1, 18],
          [3, 'Li', 2, 1], [4, 'Be', 2, 2],
          [5, 'B', 2, 13], [6, 'C', 2, 14], [7, 'N', 2, 15], [8, 'O', 2, 16], [9, 'F', 2, 17], [10, 'Ne', 2, 18],
          [11, 'Na', 3, 1], [12, 'Mg', 3, 2],
          [13, 'Al', 3, 13], [14, 'Si', 3, 14], [15, 'P', 3, 15], [16, 'S', 3, 16], [17, 'Cl', 3, 17], [18, 'Ar', 3, 18],
          [19, 'K', 4, 1], [20, 'Ca', 4, 2], [21, 'Sc', 4, 3], [22, 'Ti', 4, 4], [23, 'V', 4, 5], [24, 'Cr', 4, 6],
          [25, 'Mn', 4, 7], [26, 'Fe', 4, 8], [27, 'Co', 4, 9], [28, 'Ni', 4, 10], [29, 'Cu', 4, 11], [30, 'Zn', 4, 12],
          [31, 'Ga', 4, 13], [32, 'Ge', 4, 14], [33, 'As', 4, 15], [34, 'Se', 4, 16], [35, 'Br', 4, 17], [36, 'Kr', 4, 18],
          [37, 'Rb', 5, 1], [38, 'Sr', 5, 2], [39, 'Y', 5, 3], [40, 'Zr', 5, 4], [41, 'Nb', 5, 5], [42, 'Mo', 5, 6],
          [43, 'Tc', 5, 7], [44, 'Ru', 5, 8], [45, 'Rh', 5, 9], [46, 'Pd', 5, 10], [47, 'Ag', 5, 11], [48, 'Cd', 5, 12],
          [49, 'In', 5, 13], [50, 'Sn', 5, 14], [51, 'Sb', 5, 15], [52, 'Te', 5, 16], [53, 'I', 5, 17], [54, 'Xe', 5, 18],
          [55, 'Cs', 6, 1], [56, 'Ba', 6, 2], [57, 'La', 6, 3], [72, 'Hf', 6, 4], [73, 'Ta', 6, 5], [74, 'W', 6, 6],
          [75, 'Re', 6, 7], [76, 'Os', 6, 8], [77, 'Ir', 6, 9], [78, 'Pt', 6, 10], [79, 'Au', 6, 11], [80, 'Hg', 6, 12],
          [81, 'Tl', 6, 13], [82, 'Pb', 6, 14], [83, 'Bi', 6, 15], [84, 'Po', 6, 16], [85, 'At', 6, 17], [86, 'Rn', 6, 18],
          [87, 'Fr', 7, 1], [88, 'Ra', 7, 2], [89, 'Ac', 7, 3], [104, 'Rf', 7, 4], [105, 'Db', 7, 5], [106, 'Sg', 7, 6],
          [107, 'Bh', 7, 7], [108, 'Hs', 7, 8], [109, 'Mt', 7, 9], [110, 'Ds', 7, 10], [111, 'Rg', 7, 11], [112, 'Cn', 7, 12],
          [113, 'Nh', 7, 13], [114, 'Fl', 7, 14], [115, 'Mc', 7, 15], [116, 'Lv', 7, 16], [117, 'Ts', 7, 17], [118, 'Og', 7, 18],
          [58, 'Ce', 8, 4], [59, 'Pr', 8, 5], [60, 'Nd', 8, 6], [61, 'Pm', 8, 7], [62, 'Sm', 8, 8], [63, 'Eu', 8, 9],
          [64, 'Gd', 8, 10], [65, 'Tb', 8, 11], [66, 'Dy', 8, 12], [67, 'Ho', 8, 13], [68, 'Er', 8, 14], [69, 'Tm', 8, 15],
          [70, 'Yb', 8, 16], [71, 'Lu', 8, 17],
          [90, 'Th', 9, 4], [91, 'Pa', 9, 5], [92, 'U', 9, 6], [93, 'Np', 9, 7], [94, 'Pu', 9, 8], [95, 'Am', 9, 9],
          [96, 'Cm', 9, 10], [97, 'Bk', 9, 11], [98, 'Cf', 9, 12], [99, 'Es', 9, 13], [100, 'Fm', 9, 14], [101, 'Md', 9, 15],
          [102, 'No', 9, 16], [103, 'Lr', 9, 17],
        ];

        function bakeAtlases() {
          const ATLAS_COLS = 16, ATLAS_ROWS = 8, SLOT = 96;
          const ac = document.createElement('canvas');
          ac.width = ATLAS_COLS * SLOT;
          ac.height = ATLAS_ROWS * SLOT;
          const actx = ac.getContext('2d');
          actx.clearRect(0, 0, ac.width, ac.height);
          ELEMENTS.forEach(([num, sym], i) => {
            const ox = (i % ATLAS_COLS) * SLOT;
            const oy = Math.floor(i / ATLAS_COLS) * SLOT;
            actx.fillStyle = 'rgba(226, 232, 240, 0.9)';
            actx.font = '500 18px ui-monospace, SFMono-Regular, Menlo, monospace';
            actx.textAlign = 'left';
            actx.textBaseline = 'top';
            actx.fillText(String(num), ox + 12, oy + 11);
            actx.fillStyle = '#ffffff';
            actx.font = '600 36px system-ui, -apple-system, sans-serif';
            actx.textAlign = 'center';
            actx.textBaseline = 'middle';
            actx.fillText(sym, ox + SLOT / 2, oy + SLOT * 0.56);
          });
          const elImg = actx.getImageData(0, 0, ac.width, ac.height);

          const CALLOUT_LABELS = [
            { text: 'Gemini Hydrogen', align: 'left',   x: 8   },
            { text: 'Gemini Carbon',   align: 'center', x: 256 },
            { text: 'Gemini Helium',   align: 'right',  x: 504 },
            { text: 'Gemini Neon',     align: 'right',  x: 504 },
            { text: 'Gemini Argon',    align: 'right',  x: 504 },
          ];
          const lc = document.createElement('canvas');
          lc.width = 512;
          lc.height = 320;
          const lctx = lc.getContext('2d');
          lctx.clearRect(0, 0, lc.width, lc.height);
          CALLOUT_LABELS.forEach((item, i) => {
            lctx.font = '600 22px system-ui, -apple-system, sans-serif';
            lctx.textAlign = item.align;
            lctx.textBaseline = 'middle';
            lctx.fillStyle = '#f8fafc';
            lctx.fillText(item.text, item.x, i * 64 + 32);
          });
          const lblImg = lctx.getImageData(0, 0, lc.width, lc.height);

          const agPath = 'M144.248 149.062C151.748 154.688 162.998 150.938 152.685 140.625C121.748 110.625 128.31 28.125 89.8727 28.125C51.4352 28.125 57.9977 110.625 27.0602 140.625C15.8102 151.875 27.9977 154.688 35.4977 149.062C64.5602 129.375 62.6852 94.6875 89.8727 94.6875C117.06 94.6875 115.185 129.375 144.248 149.062Z';
          const arcS = 512;
          const arcC = document.createElement('canvas');
          arcC.width = arcS;
          arcC.height = arcS;
          const arcCtx = arcC.getContext('2d');
          arcCtx.clearRect(0, 0, arcS, arcS);
          arcCtx.save();
          // Match exact normAG mapping: x -> (x - 89.8727)/75, y -> (90 - y)/75 over [-1.2, 1.2]
          const svgScale = arcS / (2.4 * 75.0);
          arcCtx.translate(arcS * 0.5, arcS * 0.5);
          arcCtx.scale(svgScale, svgScale);
          arcCtx.translate(-89.8727, -90.0);
          if (typeof Path2D === 'function') {
            arcCtx.clip(new Path2D(agPath));
          }
          const baseGrad = arcCtx.createLinearGradient(180 * 0.18, 180 * 0.90, 180 * 0.82, 180 * 0.12);
          baseGrad.addColorStop(0.0, '#3b82f6');
          baseGrad.addColorStop(0.5, '#2563eb');
          baseGrad.addColorStop(1.0, '#3b82f6');
          arcCtx.fillStyle = baseGrad;
          arcCtx.fillRect(0, 0, 180, 180);
          const grnGrad = arcCtx.createRadialGradient(180 * 0.35, 180 * 0.42, 0, 180 * 0.35, 180 * 0.42, 180 * 0.34);
          grnGrad.addColorStop(0.0, 'rgba(52,168,83,0.92)');
          grnGrad.addColorStop(1.0, 'rgba(52,168,83,0)');
          arcCtx.fillStyle = grnGrad;
          arcCtx.fillRect(0, 0, 180, 180);
          const yelGrad = arcCtx.createRadialGradient(180 * 0.44, 180 * 0.16, 0, 180 * 0.44, 180 * 0.16, 180 * 0.36);
          yelGrad.addColorStop(0.0, 'rgba(251,188,5,1)');
          yelGrad.addColorStop(1.0, 'rgba(251,188,5,0)');
          arcCtx.fillStyle = yelGrad;
          arcCtx.fillRect(0, 0, 180, 180);
          const redGrad = arcCtx.createRadialGradient(180 * 0.62, 180 * 0.16, 0, 180 * 0.62, 180 * 0.16, 180 * 0.42);
          redGrad.addColorStop(0.0, 'rgba(234,67,53,1)');
          redGrad.addColorStop(1.0, 'rgba(234,67,53,0)');
          arcCtx.fillStyle = redGrad;
          arcCtx.fillRect(0, 0, 180, 180);
          arcCtx.restore();
          const archImg = arcCtx.getImageData(0, 0, arcS, arcS);

          return {
            elAtlas: { width: ac.width, height: ac.height, data: new Uint8Array(elImg.data.buffer) },
            lblAtlas: { width: lc.width, height: lc.height, data: new Uint8Array(lblImg.data.buffer) },
            archAtlas: { width: arcS, height: arcS, data: new Uint8Array(archImg.data.buffer) },
          };
        }

        // Self-contained WebGL2 renderer (runs identically in Blob Worker or main-thread fallback)
        function createSplashRenderer(canvas, initW, initH, initDpr, elAtlas, lblAtlas, archAtlas, elements, hooks) {
          const MIN_LAUNCH_AT = 4.35;
          const HOLD_TIMEOUT_AT = 15.0;
          const LAUNCH_FADE_DUR = 0.40;
          const MAX_LONG_EDGE = 2400;

          const glOpts = {
            powerPreference: 'high-performance',
            antialias: true,
            alpha: true,
            depth: true,
          };
          let gl = canvas.getContext('webgl2', glOpts);
          const isWebGL2 = Boolean(gl);
          let extInst = null;
          if (!gl) {
            gl = canvas.getContext('webgl', glOpts) || canvas.getContext('experimental-webgl', glOpts);
            if (gl) extInst = gl.getExtension('ANGLE_instanced_arrays');
          }
          if (!gl) {
            hooks.onError('no-webgl');
            return null;
          }

          function drawArraysInstanced(mode, first, count, primcount) {
            if (isWebGL2) gl.drawArraysInstanced(mode, first, count, primcount);
            else if (extInst) extInst.drawArraysInstancedANGLE(mode, first, count, primcount);
          }
          function vertexAttribDivisor(loc, divisor) {
            if (isWebGL2) gl.vertexAttribDivisor(loc, divisor);
            else if (extInst) extInst.vertexAttribDivisorANGLE(loc, divisor);
          }

          function compileShader(type, src) {
            const s = gl.createShader(type);
            gl.shaderSource(s, src);
            gl.compileShader(s);
            if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) {
              throw new Error(gl.getShaderInfoLog(s) || 'Shader compile error');
            }
            return s;
          }
          function makeProgram(vsSrc, fsSrc) {
            const p = gl.createProgram();
            gl.attachShader(p, compileShader(gl.VERTEX_SHADER, vsSrc));
            gl.attachShader(p, compileShader(gl.FRAGMENT_SHADER, fsSrc));
            gl.linkProgram(p);
            if (!gl.getProgramParameter(p, gl.LINK_STATUS)) {
              throw new Error(gl.getProgramInfoLog(p) || 'Program link error');
            }
            return p;
          }

          function uploadAtlas(atlas) {
            const tex = gl.createTexture();
            gl.bindTexture(gl.TEXTURE_2D, tex);
            gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
            gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, atlas.width, atlas.height, 0, gl.RGBA, gl.UNSIGNED_BYTE, atlas.data);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
            return tex;
          }

          const HIGHLIGHT_SPECS = {
            1:  { idx: 0, igniteAt: 0.95, col: [0.39, 0.45, 0.99], glow: [0.56, 0.68, 1.00], trail: [0.984, 0.737, 0.020], side: 'right' },
            6:  { idx: 1, igniteAt: 1.14, col: [0.24, 0.52, 0.96], glow: [0.58, 0.48, 0.99], trail: [0.918, 0.263, 0.208], side: 'top'   },
            2:  { idx: 2, igniteAt: 1.33, col: [0.50, 0.25, 0.95], glow: [0.76, 0.58, 1.00], trail: [0.259, 0.522, 0.957], side: 'left'  },
            10: { idx: 3, igniteAt: 1.52, col: [0.31, 0.30, 0.94], glow: [0.30, 0.78, 0.98], trail: [0.918, 0.263, 0.208], side: 'left'  },
            18: { idx: 4, igniteAt: 1.71, col: [0.64, 0.24, 0.88], glow: [0.95, 0.52, 0.86], trail: [0.204, 0.659, 0.325], side: 'left'  },
          };

          const clamp01 = (v) => (v < 0 ? 0 : v > 1 ? 1 : v);
          const lerp = (a, b, t) => a + (b - a) * t;
          const easeOutCubic = (t) => 1 - Math.pow(1 - clamp01(t), 3);
          const easeInCubic = (t) => { const x = clamp01(t); return x * x * x; };
          const easeInOutCubic = (t) => { const x = clamp01(t); return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2; };
          const easeInOutSine = (t) => 0.5 - 0.5 * Math.cos(Math.PI * clamp01(t));
          const easeOutBack = (t) => { const x = clamp01(t); const c1 = 1.55; const c3 = c1 + 1; return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2); };
          function cubicPt(p0, p1, p2, p3, t) {
            const u = 1 - t;
            return {
              x: u*u*u*p0.x + 3*u*u*t*p1.x + 3*u*t*t*p2.x + t*t*t*p3.x,
              y: u*u*u*p0.y + 3*u*u*t*p1.y + 3*u*t*t*p2.y + t*t*t*p3.y,
            };
          }

          const AG_SEG2 = [{ x: 152.685, y: 140.625 }, { x: 121.748, y: 110.625 }, { x: 128.31, y: 28.125 }, { x: 89.8727, y: 28.125 }];
          const AG_SEG3 = [{ x: 89.8727, y: 28.125 }, { x: 51.4352, y: 28.125 }, { x: 57.9977, y: 110.625 }, { x: 27.0602, y: 140.625 }];
          const AG_SEG5 = [{ x: 35.4977, y: 149.062 }, { x: 64.5602, y: 129.375 }, { x: 62.6852, y: 94.6875 }, { x: 89.8727, y: 94.6875 }];
          const AG_SEG6 = [{ x: 89.8727, y: 94.6875 }, { x: 117.06, y: 94.6875 }, { x: 115.185, y: 129.375 }, { x: 144.248, y: 149.062 }];
          const AG_CAP_L = [{ x: 27.0602, y: 140.625 }, { x: 15.8102, y: 151.875 }, { x: 27.9977, y: 154.688 }, { x: 35.4977, y: 149.062 }];
          const AG_CAP_R = [{ x: 144.248, y: 149.062 }, { x: 151.748, y: 154.688 }, { x: 162.998, y: 150.938 }, { x: 152.685, y: 140.625 }];
          const normAG = (pt) => [(pt.x - 89.8727) / 75.0, (90.0 - pt.y) / 75.0];
          function sampleOfficialArchUV(u, v) {
            let pOuter, pInner;
            if (u < -0.82) {
              const t = (u + 1.0) / 0.18;
              pOuter = normAG(cubicPt(AG_CAP_L[0], AG_CAP_L[1], AG_CAP_L[2], AG_CAP_L[3], 0.5 * (1 - t)));
              pInner = normAG(cubicPt(AG_CAP_L[0], AG_CAP_L[1], AG_CAP_L[2], AG_CAP_L[3], 0.5 + 0.5 * t));
            } else if (u <= 0.0) {
              const t = (u + 0.82) / 0.82;
              pOuter = normAG(cubicPt(AG_SEG3[0], AG_SEG3[1], AG_SEG3[2], AG_SEG3[3], 1.0 - t));
              pInner = normAG(cubicPt(AG_SEG5[0], AG_SEG5[1], AG_SEG5[2], AG_SEG5[3], t));
            } else if (u <= 0.82) {
              const t = u / 0.82;
              pOuter = normAG(cubicPt(AG_SEG2[0], AG_SEG2[1], AG_SEG2[2], AG_SEG2[3], 1.0 - t));
              pInner = normAG(cubicPt(AG_SEG6[0], AG_SEG6[1], AG_SEG6[2], AG_SEG6[3], t));
            } else {
              const t = (u - 0.82) / 0.18;
              pOuter = normAG(cubicPt(AG_CAP_R[3], AG_CAP_R[2], AG_CAP_R[1], AG_CAP_R[0], 0.5 * t));
              pInner = normAG(cubicPt(AG_CAP_R[0], AG_CAP_R[1], AG_CAP_R[2], AG_CAP_R[3], 0.5 * t));
            }
            const k = v * 0.5 + 0.5;
            return [lerp(pInner[0], pOuter[0], k), lerp(pInner[1], pOuter[1], k)];
          }

          let bgProg, tileProg, labelProg, lineProg, cometProg, dotProg, morphProg;
          try {
            bgProg = makeProgram(
              'attribute vec2 aPos; varying vec2 vUv; void main() { vUv = aPos * 0.5 + 0.5; gl_Position = vec4(aPos, 0.0, 1.0); }',
              'precision highp float; varying vec2 vUv; uniform vec2 uRes; uniform float uDotRingAlpha; uniform float uWarmMix; uniform float uBgAlpha; uniform float uRot;' +
              'void main() {' +
              '  vec2 aspect = vec2(uRes.x / max(uRes.y, 1.0), 1.0); vec2 p = (vUv - 0.5) * aspect; float d = length(p);' +
              '  vec3 cCenter = vec3(0.043, 0.063, 0.125); vec3 cMid = vec3(0.024, 0.035, 0.075); vec3 cEdge = vec3(0.012, 0.020, 0.039);' +
              '  vec3 col = mix(cCenter, cMid, smoothstep(0.0, 0.55, d)); col = mix(col, cEdge, smoothstep(0.55, 1.1, d));' +
              '  vec3 wsBg = vec3(0.0431, 0.0549, 0.0784); col = mix(col, wsBg, uWarmMix);' +
              '  float rings = 0.0;' +
              '  if (uDotRingAlpha > 0.001) {' +
              '    float baseAng = atan(p.y, p.x);' +
              '    for (int i = 1; i <= 7; i++) { float r = float(i) * 0.105; float band = smoothstep(0.0045, 0.0, abs(d - r)); float dir = mod(float(i), 2.0) == 0.0 ? 1.0 : -1.0; float ang = baseAng + uRot * dir * 0.18; rings += band * smoothstep(0.35, 0.92, sin(ang * float(i * 10 + 12))); }' +
              '  }' +
              '  vec3 dotCol = mix(vec3(0.58, 0.68, 0.86), vec3(0.376, 0.647, 0.980), uWarmMix);' +
              '  col += dotCol * rings * 0.16 * uDotRingAlpha;' +
              '  gl_FragColor = vec4(col * uBgAlpha, uBgAlpha);' +
              '}'
            );

            tileProg = makeProgram(
              'attribute vec2 aCorner; attribute vec3 aInstPos; attribute vec3 aInstRot; attribute vec4 aInstMeta; attribute vec4 aInstCol;' +
              'uniform vec2 uRes; uniform float uTileSize;' +
              'varying vec2 vLocal; varying vec2 vAtlasUv; varying float vAlpha; varying float vHi; varying vec3 vCol; varying float vSheen;' +
              'void main() {' +
              '  vLocal = aCorner * 2.0; float pad = 1.48; vec3 p = vec3(aCorner * uTileSize * pad * aInstMeta.y, 0.0);' +
              '  float cx = cos(aInstRot.x), sx = sin(aInstRot.x); float cy = cos(aInstRot.y), sy = sin(aInstRot.y); float cz = cos(aInstRot.z), sz = sin(aInstRot.z);' +
              '  p = vec3(p.x, p.y * cx - p.z * sx, p.y * sx + p.z * cx);' +
              '  p = vec3(p.x * cy + p.z * sy, p.y, -p.x * sy + p.z * cy);' +
              '  p = vec3(p.x * cz - p.y * sz, p.x * sz + p.y * cz, p.z);' +
              '  p += aInstPos; float focal = 920.0; float persp = focal / max(120.0, focal - p.z);' +
              '  vec2 clip = (p.xy * persp) / (uRes * 0.5); gl_Position = vec4(clip.x, -clip.y, clamp(-p.z / 2000.0, -1.0, 1.0), 1.0);' +
              '  float idx = aInstMeta.x; float colI = mod(idx, 16.0); float rowI = floor(idx / 16.0);' +
              '  vAtlasUv = (vec2(colI, rowI) + (aCorner * pad + 0.5)) / vec2(16.0, 8.0);' +
              '  vAlpha = aInstMeta.z; vHi = aInstMeta.w; vCol = aInstCol.rgb; vSheen = aInstCol.a;' +
              '}',
              'precision highp float; varying vec2 vLocal; varying vec2 vAtlasUv; varying float vAlpha; varying float vHi; varying vec3 vCol; varying float vSheen; uniform sampler2D uAtlas;' +
              'float sdRoundBox(vec2 p, vec2 b, float r) { vec2 q = abs(p) - b + r; return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r; }' +
              'void main() {' +
              '  if (vAlpha <= 0.004) discard; float boxHalf = 1.0 / 1.48; float d = sdRoundBox(vLocal, vec2(boxHalf), 0.14 * boxHalf);' +
              '  float outerGlow = exp(-max(d, 0.0) * 6.5) * vHi * 0.58; float inside = smoothstep(0.025, -0.025, d);' +
              '  vec3 dimBg = vec3(0.055, 0.086, 0.149); vec3 hiBg = mix(vec3(0.07, 0.08, 0.18), vCol * 0.72, 0.58); vec3 bg = mix(dimBg, hiBg, vHi);' +
              '  float diag = (vLocal.x * 0.8 + vLocal.y * 0.6); bg += vec3(0.9, 0.94, 1.0) * exp(-pow(diag - vSheen, 2.0) * 14.0) * vHi * 0.42;' +
              '  float stroke = smoothstep(0.032, 0.004, abs(d + 0.018)); vec3 edgeCol = mix(vec3(0.58, 0.64, 0.72) * 0.28, mix(vCol, vec3(1.0), 0.48) * 1.15, vHi);' +
              '  vec2 localBox = vLocal * 1.48 * 0.5 + 0.5;' +
              '  float inText = step(0.02, localBox.x) * step(localBox.x, 0.98) * step(0.02, localBox.y) * step(localBox.y, 0.98);' +
              '  float textA = texture2D(uAtlas, vAtlasUv).a * inText * mix(0.86, 1.0, vHi);' +
              '  vec3 col = mix(bg * inside + edgeCol * stroke, vec3(1.0), textA * inside) + vCol * outerGlow * (1.0 - inside * 0.4);' +
              '  float outA = max(inside * mix(0.76, 0.94, vHi), outerGlow * 0.85) * vAlpha;' +
              '  gl_FragColor = vec4(col * outA, outA);' +
              '}'
            );

            labelProg = makeProgram(
              'attribute vec2 aPos; attribute vec2 aUv; uniform vec2 uRes; varying vec2 vUv; void main() { vUv = aUv; vec2 clip = aPos / (uRes * 0.5); gl_Position = vec4(clip.x, -clip.y, 0.0, 1.0); }',
              'precision highp float; varying vec2 vUv; uniform sampler2D uTex; uniform float uAlpha; void main() { vec4 c = texture2D(uTex, vUv); if (c.a * uAlpha < 0.01) discard; gl_FragColor = vec4(c.rgb * uAlpha, c.a * uAlpha); }'
            );

            lineProg = makeProgram(
              'attribute vec2 aPos; uniform vec2 uRes; void main() { vec2 clip = aPos / (uRes * 0.5); gl_Position = vec4(clip.x, -clip.y, 0.0, 1.0); gl_PointSize = 5.0; }',
              'precision highp float; uniform vec4 uCol; uniform float uIsPoint; void main() { float a = uCol.a; if (uIsPoint > 0.5) { vec2 q = gl_PointCoord - 0.5; a *= exp(-dot(q, q) * 14.0); } gl_FragColor = vec4(uCol.rgb * a, a); }'
            );

            cometProg = makeProgram(
              'attribute vec2 aPos; attribute vec2 aUv; attribute vec3 aCol; uniform vec2 uRes; varying vec2 vUv; varying vec3 vCol; void main() { vUv = aUv; vCol = aCol; vec2 clip = aPos / (uRes * 0.5); gl_Position = vec4(clip.x, -clip.y, 0.0, 1.0); }',
              'precision highp float; varying vec2 vUv; varying vec3 vCol; uniform float uHead; uniform float uTail;' +
              'void main() {' +
              '  if (vUv.x < uTail || vUv.x > uHead) discard; float along = clamp((vUv.x - uTail) / max(0.001, uHead - uTail), 0.0, 1.0);' +
              '  float across = abs(vUv.y); float core = exp(-across * across * 24.0); float halo = exp(-across * across * 4.5);' +
              '  float fade = pow(along, 1.8) * smoothstep(1.0, 0.92, along);' +
              '  gl_FragColor = vec4(mix(vCol, vec3(1.0), core * 0.82) * (halo * 0.72 + core * 1.15) * fade, fade);' +
              '}'
            );

            dotProg = makeProgram(
              'attribute vec2 aPos; attribute float aSize; attribute vec3 aCol; uniform vec2 uRes; uniform float uDpr; varying vec3 vCol; void main() { vCol = aCol; vec2 clip = aPos / (uRes * 0.5); gl_Position = vec4(clip.x, -clip.y, 0.0, 1.0); gl_PointSize = aSize * uDpr; }',
              'precision highp float; varying vec3 vCol; uniform float uAlpha;' +
              'void main() { vec2 q = (gl_PointCoord - 0.5) * 2.0; float r2 = dot(q, q); if (r2 > 1.0) discard; float core = exp(-r2 * 10.5); float v = (core + exp(-r2 * 2.8) * 0.62) * uAlpha; gl_FragColor = vec4(mix(vCol, vec3(1.0), core * 0.55) * v, v); }'
            );

            morphProg = makeProgram(
              'attribute vec2 aPos; uniform vec2 uRes; uniform float uScale; uniform vec2 uOffsetPx; varying vec2 vP;' +
              'void main() {' +
              '  vP = aPos * 1.26;' +
              '  vec2 clip = (vP * uScale + uOffsetPx) / (uRes * 0.5);' +
              '  gl_Position = vec4(clip.x, clip.y, 0.0, 1.0);' +
              '}',
              'precision highp float;' +
              'varying vec2 vP;' +
              'uniform float uMorph; uniform float uAlpha; uniform float uBloomFill; uniform float uGlint; uniform float uSheenPhase; uniform sampler2D uArchTex;' +
              'float smin(float a, float b, float k) {' +
              '  float h = clamp(0.5 + 0.5 * (b - a) / k, 0.0, 1.0);' +
              '  return mix(b, a, h) - k * h * (1.0 - h);' +
              '}' +
              'float sdCap(vec3 p, vec3 a, vec3 b, float r1, float r2) {' +
              '  vec3 pa = p - a, ba = b - a;' +
              '  float h = clamp(dot(pa, ba) / max(dot(ba, ba), 0.00001), 0.0, 1.0);' +
              '  return length(pa - ba * h) - mix(r1, r2, h);' +
              '}' +
              'vec3 rotX(vec3 p, float a) { float c = cos(a), s = sin(a); return vec3(p.x, p.y * c - p.z * s, p.y * s + p.z * c); }' +
              'vec3 rotY(vec3 p, float a) { float c = cos(a), s = sin(a); return vec3(p.x * c + p.z * s, p.y, -p.x * s + p.z * c); }' +
              'vec3 legPt(float sx, float sz, float t, float apexY, vec3 c1, vec3 c2, vec3 ft) {' +
              '  float mt = 1.0 - t;' +
              '  float b0 = mt * mt * mt, b1 = 3.0 * mt * mt * t, b2 = 3.0 * mt * t * t, b3 = t * t * t;' +
              '  return vec3(b1 * sx * c1.x + b2 * sx * c2.x + b3 * sx * ft.x, b0 * apexY + b1 * c1.y + b2 * c2.y + b3 * ft.y, b1 * sz * c1.z + b2 * sz * c2.z + b3 * sz * ft.z);' +
              '}' +
              'float sdArchLeg(vec3 p, float sx, float sz, float apexY, vec3 c1, vec3 c2, vec3 ft, float rA, float rF) {' +
              '  vec3 p0 = vec3(0.0, apexY, 0.0);' +
              '  vec3 p1 = legPt(sx, sz, 0.35, apexY, c1, c2, ft);' +
              '  vec3 p2 = legPt(sx, sz, 0.70, apexY, c1, c2, ft);' +
              '  vec3 p3 = vec3(sx * ft.x, ft.y, sz * ft.z);' +
              '  float r1 = mix(rA, rF, 0.30), r2 = mix(rA, rF, 0.68);' +
              '  return min(sdCap(p, p0, p1, rA, r1), min(sdCap(p, p1, p2, r1, r2), sdCap(p, p2, p3, r2, rF)));' +
              '}' +
              'float sdArchCanopy(vec3 pIn, float apexY, vec3 c1, vec3 c2, vec3 ft, float pitch, float yaw, float spinZ, float rA, float rF, float smK) {' +
              '  vec3 p = rotY(rotX(pIn, -pitch), yaw);' +
              '  if (spinZ > 0.001) p = rotY(p, spinZ);' +
              '  float d0 = sdArchLeg(p, -1.0,  1.0, apexY, c1, c2, ft, rA, rF);' +
              '  float d1 = sdArchLeg(p,  1.0,  1.0, apexY, c1, c2, ft, rA, rF);' +
              '  float d2 = sdArchLeg(p, -1.0, -1.0, apexY, c1, c2, ft, rA, rF);' +
              '  float d3 = sdArchLeg(p,  1.0, -1.0, apexY, c1, c2, ft, rA, rF);' +
              '  float d = smin(smin(d0, d1, smK), smin(d2, d3, smK), smK * 0.92);' +
              '  float dCrown = length(vec3(p.x, (p.y - apexY) * 1.04, p.z)) - rA * 1.02;' +
              '  return smin(d, dCrown, 0.16);' +
              '}' +
              'vec3 canopyGrad(vec3 p, float apexY, vec3 c1, vec3 c2, vec3 ft, float pitch, float yaw, float spinZ, float rA, float rF, float smK) {' +
              '  vec2 e = vec2(0.008, 0.0);' +
              '  return normalize(vec3(' +
              '    sdArchCanopy(p + e.xyy, apexY, c1, c2, ft, pitch, yaw, spinZ, rA, rF, smK) - sdArchCanopy(p - e.xyy, apexY, c1, c2, ft, pitch, yaw, spinZ, rA, rF, smK),' +
              '    sdArchCanopy(p + e.yxy, apexY, c1, c2, ft, pitch, yaw, spinZ, rA, rF, smK) - sdArchCanopy(p - e.yxy, apexY, c1, c2, ft, pitch, yaw, spinZ, rA, rF, smK),' +
              '    sdArchCanopy(p + e.yyx, apexY, c1, c2, ft, pitch, yaw, spinZ, rA, rF, smK) - sdArchCanopy(p - e.yyx, apexY, c1, c2, ft, pitch, yaw, spinZ, rA, rF, smK)' +
              '  ));' +
              '}' +
              'vec3 starColor(vec2 q) {' +
              '  vec3 gBlue = vec3(0.259, 0.522, 0.957); vec3 gRed = vec3(0.918, 0.263, 0.208);' +
              '  vec3 gYel = vec3(0.984, 0.737, 0.020); vec3 gGrn = vec3(0.204, 0.659, 0.325);' +
              '  vec3 c = gBlue;' +
              '  c = mix(c, gYel, smoothstep(0.92, 0.0, length(q - vec2(-0.62, 0.04))));' +
              '  c = mix(c, gRed, smoothstep(0.80, 0.0, length(q - vec2(-0.04, 0.64))));' +
              '  c = mix(c, gGrn, smoothstep(0.82, 0.0, length(q - vec2(-0.10, -0.62))));' +
              '  c = mix(c, gBlue, smoothstep(0.82, 0.0, length(q - vec2(0.58, 0.02))) * 0.78);' +
              '  return c;' +
              '}' +
              'vec3 archColor(vec3 hp) {' +
              '  float bx = (hp.x + 1.0) * 0.5;' +
              '  float by = (1.0 - hp.y) * 0.5;' +
              '  vec3 c = mix(vec3(0.11, 0.45, 0.97), vec3(0.23, 0.52, 0.97), smoothstep(0.0, 1.0, bx));' +
              '  c = mix(c, vec3(0.204, 0.659, 0.325), (1.0 - smoothstep(0.0, 0.27, length(vec2(bx - 0.36, by - 0.30)))) * 0.85);' +
              '  c = mix(c, vec3(0.984, 0.737, 0.020), 1.0 - smoothstep(0.0, 0.32, length(vec2(bx - 0.45, by - 0.16))));' +
              '  c = mix(c, vec3(0.918, 0.263, 0.208), 1.0 - smoothstep(0.0, 0.36, length(vec2(bx - 0.58, by - 0.16))));' +
              '  return c;' +
              '}' +
              'void main() {' +
              '  if (uAlpha <= 0.005) discard;' +
              '  float distC = length(vP);' +
              '  float bloomMask = uBloomFill >= 0.999 ? 1.0 : smoothstep(uBloomFill * 1.32, uBloomFill * 1.32 - 0.36, distC);' +
              '  if (bloomMask <= 0.004) discard;' +
              '  float m = clamp(uMorph, 0.0, 1.0);' +
              '  vec2 archUv = vec2(vP.x / 2.4 + 0.5, 0.5 - vP.y / 2.4);' +
              '  vec4 archTex = (archUv.x >= 0.0 && archUv.x <= 1.0 && archUv.y >= 0.0 && archUv.y <= 1.0) ? texture2D(uArchTex, archUv) : vec4(0.0);' +
              '  if (m >= 0.999) {' +
              '    if (archTex.a <= 0.004) discard;' +
              '    float diag = vP.x * 0.7 + vP.y * 0.7;' +
              '    vec3 c = archTex.rgb + vec3(1.0, 0.98, 0.94) * exp(-pow(diag - uSheenPhase, 2.0) * 16.0) * 0.075;' +
              '    float a = archTex.a * uAlpha * bloomMask;' +
              '    gl_FragColor = vec4(c * a, a);' +
              '    return;' +
              '  }' +
              '  float starD = pow(pow(abs(vP.x) + 0.0001, 0.56) + pow(abs(vP.y) + 0.0001, 0.56), 1.0 / 0.56) - 0.96;' +
              '  float starA = 1.0 - smoothstep(-0.015, 0.015, starD);' +
              '  vec3 starC = starColor(vP) + vec3(1.0) * exp(-distC * distC * 7.5) * uGlint * 0.65;' +
              '  if (m <= 0.001) {' +
              '    float a = starA * uAlpha * bloomMask;' +
              '    if (a <= 0.004) discard;' +
              '    gl_FragColor = vec4(starC * a, a);' +
              '    return;' +
              '  }' +
              '  float rise = smoothstep(0.0, 0.44, m);' +
              '  float fuse = smoothstep(0.48, 0.88, m);' +
              '  float apexY = mix(0.14, 0.585, rise);' +
              '  float footY = mix(-0.04, -0.715, rise);' +
              '  float footX = mix(0.76, 0.75, rise) + 0.06 * fuse;' +
              '  float legSpread = sin(clamp(m / 0.88, 0.0, 1.0) * 3.14159265);' +
              '  float zF = legSpread * (1.0 - fuse * 0.99);' +
              '  vec3 c1 = vec3(mix(0.26, 0.24, rise) + 0.02 * fuse, mix(0.10, 0.46, rise), 0.18 * zF);' +
              '  vec3 c2 = vec3(mix(0.50, 0.36, rise) + 0.04 * fuse, mix(0.02, -0.34, rise), 0.36 * zF);' +
              '  vec3 ft = vec3(footX, footY, 0.58 * zF);' +
              '  float pitch = mix(1.50, 0.0, smoothstep(0.05, 0.48, m));' +
              '  float yaw = 0.22 * sin(clamp((m - 0.08) / 0.78, 0.0, 1.0) * 3.14159265) * (1.0 - fuse * 0.96);' +
              '  float spinZ = 0.78539816 * (1.0 - smoothstep(0.0, 0.36, m));' +
              '  float rA = mix(0.22, 0.235, rise);' +
              '  float rF = mix(0.068, 0.094, smoothstep(0.0, 0.52, m));' +
              '  float smK = mix(0.28, 0.24, rise) * (1.0 - fuse * 0.45);' +
              '  vec3 ro = vec3(vP.x, vP.y, 3.2);' +
              '  vec3 rd = vec3(0.0, 0.0, -1.0);' +
              '  float tHit = 0.0; float hit = 0.0;' +
              '  for (int i = 0; i < 44; i++) {' +
              '    vec3 rp = ro + rd * tHit;' +
              '    float d = sdArchCanopy(rp, apexY, c1, c2, ft, pitch, yaw, spinZ, rA, rF, smK);' +
              '    if (d < 0.005) { hit = 1.0; break; }' +
              '    tHit += max(d * 0.82, 0.012);' +
              '    if (tHit > 6.4) break;' +
              '  }' +
              '  vec4 canopyOut = vec4(0.0);' +
              '  if (hit > 0.5) {' +
              '    vec3 hp = ro + rd * tHit;' +
              '    vec3 N = canopyGrad(hp, apexY, c1, c2, ft, pitch, yaw, spinZ, rA, rF, smK);' +
              '    vec3 L = normalize(vec3(-0.32, 0.54, 0.78));' +
              '    float diff = 0.82 + 0.18 * clamp(dot(N, L), 0.0, 1.0);' +
              '    float colMix = smoothstep(0.06, 0.44, m);' +
              '    vec3 baseCol = mix(starColor(hp.xy), archColor(hp), colMix);' +
              '    canopyOut = vec4(baseCol * diff, 1.0);' +
              '  }' +
              '  float wStar = 1.0 - smoothstep(0.0, 0.12, m);' +
              '  float wArch = smoothstep(0.84, 0.96, m);' +
              '  vec4 outCol = mix(canopyOut, vec4(starC, starA), wStar);' +
              '  outCol = mix(outCol, archTex, wArch);' +
              '  float diag = vP.x * 0.7 + vP.y * 0.7;' +
              '  outCol.rgb += vec3(1.0, 0.98, 0.94) * exp(-pow(diag - uSheenPhase, 2.0) * 16.0) * 0.09;' +
              '  outCol.rgb += vec3(1.0) * exp(-distC * distC * 7.5) * uGlint * 0.40;' +
              '  float finalA = outCol.a * uAlpha * bloomMask;' +
              '  if (finalA <= 0.004) discard;' +
              '  gl_FragColor = vec4(outCol.rgb * finalA, finalA);' +
              '}'
            );
          } catch (err) {
            hooks.onError(String(err));
            return null;
          }

          const loc = {
            bg: {
              aPos: gl.getAttribLocation(bgProg, 'aPos'),
              uRes: gl.getUniformLocation(bgProg, 'uRes'),
              uDotRingAlpha: gl.getUniformLocation(bgProg, 'uDotRingAlpha'),
              uWarmMix: gl.getUniformLocation(bgProg, 'uWarmMix'),
              uBgAlpha: gl.getUniformLocation(bgProg, 'uBgAlpha'),
              uRot: gl.getUniformLocation(bgProg, 'uRot'),
            },
            tile: {
              aCorner: gl.getAttribLocation(tileProg, 'aCorner'),
              aInstPos: gl.getAttribLocation(tileProg, 'aInstPos'),
              aInstRot: gl.getAttribLocation(tileProg, 'aInstRot'),
              aInstMeta: gl.getAttribLocation(tileProg, 'aInstMeta'),
              aInstCol: gl.getAttribLocation(tileProg, 'aInstCol'),
              uRes: gl.getUniformLocation(tileProg, 'uRes'),
              uTileSize: gl.getUniformLocation(tileProg, 'uTileSize'),
              uAtlas: gl.getUniformLocation(tileProg, 'uAtlas'),
            },
            label: {
              aPos: gl.getAttribLocation(labelProg, 'aPos'),
              aUv: gl.getAttribLocation(labelProg, 'aUv'),
              uRes: gl.getUniformLocation(labelProg, 'uRes'),
              uAlpha: gl.getUniformLocation(labelProg, 'uAlpha'),
              uTex: gl.getUniformLocation(labelProg, 'uTex'),
            },
            line: {
              aPos: gl.getAttribLocation(lineProg, 'aPos'),
              uRes: gl.getUniformLocation(lineProg, 'uRes'),
              uCol: gl.getUniformLocation(lineProg, 'uCol'),
              uIsPoint: gl.getUniformLocation(lineProg, 'uIsPoint'),
            },
            comet: {
              aPos: gl.getAttribLocation(cometProg, 'aPos'),
              aUv: gl.getAttribLocation(cometProg, 'aUv'),
              aCol: gl.getAttribLocation(cometProg, 'aCol'),
              uRes: gl.getUniformLocation(cometProg, 'uRes'),
              uHead: gl.getUniformLocation(cometProg, 'uHead'),
              uTail: gl.getUniformLocation(cometProg, 'uTail'),
            },
            dot: {
              aPos: gl.getAttribLocation(dotProg, 'aPos'),
              aSize: gl.getAttribLocation(dotProg, 'aSize'),
              aCol: gl.getAttribLocation(dotProg, 'aCol'),
              uRes: gl.getUniformLocation(dotProg, 'uRes'),
              uDpr: gl.getUniformLocation(dotProg, 'uDpr'),
              uAlpha: gl.getUniformLocation(dotProg, 'uAlpha'),
            },
            morph: {
              aPos: gl.getAttribLocation(morphProg, 'aPos'),
              uRes: gl.getUniformLocation(morphProg, 'uRes'),
              uScale: gl.getUniformLocation(morphProg, 'uScale'),
              uMorph: gl.getUniformLocation(morphProg, 'uMorph'),
              uOffsetPx: gl.getUniformLocation(morphProg, 'uOffsetPx'),
              uAlpha: gl.getUniformLocation(morphProg, 'uAlpha'),
              uBloomFill: gl.getUniformLocation(morphProg, 'uBloomFill'),
              uGlint: gl.getUniformLocation(morphProg, 'uGlint'),
              uSheenPhase: gl.getUniformLocation(morphProg, 'uSheenPhase'),
              uArchTex: gl.getUniformLocation(morphProg, 'uArchTex'),
            },
          };

          const quadBuf = gl.createBuffer();
          gl.bindBuffer(gl.ARRAY_BUFFER, quadBuf);
          gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-0.5, -0.5, 0.5, -0.5, -0.5, 0.5, 0.5, -0.5, 0.5, 0.5, -0.5, 0.5]), gl.STATIC_DRAW);

          const bgBuf = gl.createBuffer();
          gl.bindBuffer(gl.ARRAY_BUFFER, bgBuf);
          gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);

          const morphQuadBuf = gl.createBuffer();
          gl.bindBuffer(gl.ARRAY_BUFFER, morphQuadBuf);
          gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, -1, 1, 1, -1, 1]), gl.STATIC_DRAW);
          const morphVertCount = 6;

          const allocDynBuf = (byteLen) => {
            const b = gl.createBuffer();
            gl.bindBuffer(gl.ARRAY_BUFFER, b);
            gl.bufferData(gl.ARRAY_BUFFER, byteLen, gl.DYNAMIC_DRAW);
            return b;
          };

          const instPosData = new Float32Array(118 * 3);
          const instRotData = new Float32Array(118 * 3);
          const instMetaData = new Float32Array(118 * 4);
          const instColData = new Float32Array(118 * 4);
          const instPosBuf = allocDynBuf(instPosData.byteLength);
          const instRotBuf = allocDynBuf(instRotData.byteLength);
          const instMetaBuf = allocDynBuf(instMetaData.byteLength);
          const instColBuf = allocDynBuf(instColData.byteLength);

          const lineVerts = new Float32Array(4);
          const labelVerts = new Float32Array(24);
          const dotPosArr = new Float32Array(120 * 2);
          const dotSizeArr = new Float32Array(120);
          const dotColArr = new Float32Array(120 * 3);
          const dotPosBuf = allocDynBuf(dotPosArr.byteLength);
          const dotSizeBuf = allocDynBuf(dotSizeArr.byteLength);
          const dotColBuf = allocDynBuf(dotColArr.byteLength);
          const labelBuf = allocDynBuf(labelVerts.byteLength);
          const lineBuf = allocDynBuf(lineVerts.byteLength);

          const elementsTex = uploadAtlas(elAtlas);
          const labelsTex = uploadAtlas(lblAtlas);
          const archTex = uploadAtlas(archAtlas);

          let W = initW, H = initH, effDpr = 1;
          let tileSize = 44, archBaseScale = 148;
          let tiles = [], cometRibbons = [], starDots = [];

          function layout(w, h, rawDpr) {
            W = Math.max(1, w);
            H = Math.max(1, h);
            const dprCap = Math.min(rawDpr || 1, 2.0);
            const longEdge = Math.max(W, H) * dprCap;
            effDpr = longEdge > MAX_LONG_EDGE ? (dprCap * MAX_LONG_EDGE / longEdge) : dprCap;
            canvas.width = Math.max(1, Math.round(W * effDpr));
            canvas.height = Math.max(1, Math.round(H * effDpr));
            gl.viewport(0, 0, canvas.width, canvas.height);

            archBaseScale = Math.min(W, H) * 0.195;

            const maxGridW = Math.min(W * 0.80, 920);
            const maxGridH = Math.min(H * 0.72, 500);
            const gapRatio = 0.16;
            tileSize = Math.min(maxGridW / (18 + 17 * gapRatio), maxGridH / (9.45 + 8 * gapRatio));
            const gap = tileSize * gapRatio;
            const fGap = tileSize * 0.44;
            const totalW = 18 * tileSize + 17 * gap;
            const totalH = 9 * tileSize + 8 * gap + fGap;
            const startX = -totalW / 2;
            const startY = -totalH / 2;

            let maxDist = 0;
            tiles = elements.map(([num, sym, row, col], idx) => {
              const extraY = row >= 8 ? fGap : 0;
              const cx = startX + (col - 1) * (tileSize + gap) + tileSize / 2;
              const cy = startY + (row - 1) * (tileSize + gap) + extraY + tileSize / 2;
              const dist = Math.hypot(cx, cy - totalH * 0.04);
              if (dist > maxDist) maxDist = dist;
              return {
                idx, num, sym, row, col, cx, cy, dist,
                spec: HIGHLIGHT_SPECS[num] || null,
                spinX: ((num * 31) % 100) / 50 - 1,
                spinY: ((num * 47) % 100) / 50 - 1,
                spinZ: (num % 2 === 0 ? 1 : -1) * (0.55 + ((num * 23) % 100) / 160),
                seed: ((num * 59) % 100) / 100,
              };
            });
            for (let i = 0; i < tiles.length; i += 1) tiles[i].waveDelay = (tiles[i].dist / (maxDist || 1)) * 0.58;

            for (let i = 0; i < cometRibbons.length; i += 1) {
              if (cometRibbons[i].buf) gl.deleteBuffer(cometRibbons[i].buf);
            }
            cometRibbons = tiles.filter((tile) => tile.spec).map((tile, i) => {
              const sgn = tile.cx < 0 ? -1 : 1;
              const p0 = { x: tile.cx, y: tile.cy };
              const p1 = { x: tile.cx - sgn * 48, y: tile.cy - 92 - i * 16 };
              const p2 = { x: sgn * (120 + i * 20), y: -42 + (i % 2 === 0 ? -52 : 58) };
              const p3 = { x: (i - 2) * 7, y: (i % 2 === 0 ? -5 : 5) };
              const segs = 48, verts = [], width = Math.max(9, tileSize * 0.34);
              for (let s = 0; s < segs; s += 1) {
                const u0 = s / segs, u1 = (s + 1) / segs;
                const a = cubicPt(p0, p1, p2, p3, u0), b = cubicPt(p0, p1, p2, p3, u1);
                const dx = b.x - a.x, dy = b.y - a.y, l = Math.hypot(dx, dy) || 1;
                const nx = -dy / l, ny = dx / l;
                const w0 = width * lerp(1.0, 0.38, u0), w1 = width * lerp(1.0, 0.38, u1);
                const c = tile.spec.trail;
                verts.push(
                  a.x - nx * w0, a.y - ny * w0, u0, -1, c[0], c[1], c[2],
                  a.x + nx * w0, a.y + ny * w0, u0,  1, c[0], c[1], c[2],
                  b.x - nx * w1, b.y - ny * w1, u1, -1, c[0], c[1], c[2],
                  a.x + nx * w0, a.y + ny * w0, u0,  1, c[0], c[1], c[2],
                  b.x + nx * w1, b.y + ny * w1, u1,  1, c[0], c[1], c[2],
                  b.x - nx * w1, b.y - ny * w1, u1, -1, c[0], c[1], c[2]
                );
              }
              const buf = gl.createBuffer();
              gl.bindBuffer(gl.ARRAY_BUFFER, buf);
              gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(verts), gl.STATIC_DRAW);
              return { buf, count: segs * 6, delay: i * 0.025 };
            });

            const starR = Math.min(W, H) * 0.195;
            const k = starR * 0.16;
            const starSegs = [
              [{ x: 0, y: -starR }, { x: k * 0.35, y: -k * 2.05 }, { x: k * 2.05, y: -k * 0.35 }, { x: starR, y: 0 }],
              [{ x: starR, y: 0 }, { x: k * 2.05, y: k * 0.35 }, { x: k * 0.35, y: k * 2.05 }, { x: 0, y: starR }],
              [{ x: 0, y: starR }, { x: -k * 0.35, y: k * 2.05 }, { x: -k * 2.05, y: k * 0.35 }, { x: -starR, y: 0 }],
              [{ x: -starR, y: 0 }, { x: -k * 2.05, y: -k * 0.35 }, { x: -k * 0.35, y: -k * 2.05 }, { x: 0, y: -starR }],
            ];
            const gColorAt = (px, py) => {
              const a = Math.atan2(py, px);
              if (a > -Math.PI * 0.78 && a < -Math.PI * 0.22) return [0.918, 0.263, 0.208];
              if (a >= -Math.PI * 0.22 && a <= Math.PI * 0.28) return [0.259, 0.522, 0.957];
              if (a > Math.PI * 0.28 && a < Math.PI * 0.76) return [0.204, 0.659, 0.325];
              return [0.984, 0.737, 0.020];
            };
            starDots = [];
            for (let sIdx = 0; sIdx < 4; sIdx += 1) {
              const sg = starSegs[sIdx];
              for (let i = 0; i < 30; i += 1) {
                const pt = cubicPt(sg[0], sg[1], sg[2], sg[3], i / 30);
                const endRad = Math.hypot(pt.x, pt.y);
                starDots.push({
                  endRad,
                  startRad: endRad * (1.8 + Math.random() * 1.45) + 80,
                  endAng: Math.atan2(pt.y, pt.x),
                  swirlDir: (sIdx % 2 === 0 ? 1 : -1) * (1.8 + Math.random() * 1.1),
                  col: gColorAt(pt.x, pt.y),
                  size: 6.0 + Math.random() * 4.0,
                  phase: Math.random() * Math.PI * 2,
                  delay: sIdx * 0.02 + Math.random() * 0.12,
                });
              }
            }
          }

          layout(initW, initH, initDpr);

          // Pre-compile all 7 hardware shader pipelines at t=0 to eliminate first-draw stalls during transitions.
          function warmupShaders() {
            gl.clearColor(0.0, 0.0, 0.0, 0.0);
            gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
            gl.enable(gl.BLEND);
            gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);

            gl.useProgram(bgProg);
            gl.bindBuffer(gl.ARRAY_BUFFER, bgBuf);
            gl.enableVertexAttribArray(loc.bg.aPos);
            gl.vertexAttribPointer(loc.bg.aPos, 2, gl.FLOAT, false, 0, 0);
            gl.uniform2f(loc.bg.uRes, W, H);
            gl.uniform1f(loc.bg.uDotRingAlpha, 0.5);
            gl.uniform1f(loc.bg.uWarmMix, 0.0);
            gl.uniform1f(loc.bg.uBgAlpha, 0.0);
            gl.uniform1f(loc.bg.uRot, 0.0);
            gl.drawArrays(gl.TRIANGLES, 0, 3);

            gl.useProgram(tileProg);
            gl.uniform2f(loc.tile.uRes, W, H);
            gl.uniform1f(loc.tile.uTileSize, tileSize);
            gl.activeTexture(gl.TEXTURE0);
            gl.bindTexture(gl.TEXTURE_2D, elementsTex);
            gl.uniform1i(loc.tile.uAtlas, 0);
            gl.bindBuffer(gl.ARRAY_BUFFER, quadBuf);
            gl.enableVertexAttribArray(loc.tile.aCorner);
            gl.vertexAttribPointer(loc.tile.aCorner, 2, gl.FLOAT, false, 0, 0);
            vertexAttribDivisor(loc.tile.aCorner, 0);
            gl.bindBuffer(gl.ARRAY_BUFFER, instPosBuf); gl.enableVertexAttribArray(loc.tile.aInstPos); gl.vertexAttribPointer(loc.tile.aInstPos, 3, gl.FLOAT, false, 0, 0); vertexAttribDivisor(loc.tile.aInstPos, 1);
            gl.bindBuffer(gl.ARRAY_BUFFER, instRotBuf); gl.enableVertexAttribArray(loc.tile.aInstRot); gl.vertexAttribPointer(loc.tile.aInstRot, 3, gl.FLOAT, false, 0, 0); vertexAttribDivisor(loc.tile.aInstRot, 1);
            gl.bindBuffer(gl.ARRAY_BUFFER, instMetaBuf); gl.enableVertexAttribArray(loc.tile.aInstMeta); gl.vertexAttribPointer(loc.tile.aInstMeta, 4, gl.FLOAT, false, 0, 0); vertexAttribDivisor(loc.tile.aInstMeta, 1);
            gl.bindBuffer(gl.ARRAY_BUFFER, instColBuf); gl.enableVertexAttribArray(loc.tile.aInstCol); gl.vertexAttribPointer(loc.tile.aInstCol, 4, gl.FLOAT, false, 0, 0); vertexAttribDivisor(loc.tile.aInstCol, 1);
            drawArraysInstanced(gl.TRIANGLES, 0, 6, 1);
            vertexAttribDivisor(loc.tile.aInstPos, 0);
            vertexAttribDivisor(loc.tile.aInstRot, 0);
            vertexAttribDivisor(loc.tile.aInstMeta, 0);
            vertexAttribDivisor(loc.tile.aInstCol, 0);

            gl.useProgram(lineProg);
            gl.uniform2f(loc.line.uRes, W, H);
            gl.uniform4f(loc.line.uCol, 1.0, 1.0, 1.0, 0.0);
            gl.bindBuffer(gl.ARRAY_BUFFER, lineBuf);
            gl.enableVertexAttribArray(loc.line.aPos);
            gl.vertexAttribPointer(loc.line.aPos, 2, gl.FLOAT, false, 0, 0);
            gl.uniform1f(loc.line.uIsPoint, 0.0);
            gl.drawArrays(gl.LINES, 0, 2);

            gl.useProgram(labelProg);
            gl.uniform2f(loc.label.uRes, W, H);
            gl.uniform1f(loc.label.uAlpha, 0.0);
            gl.activeTexture(gl.TEXTURE0);
            gl.bindTexture(gl.TEXTURE_2D, labelsTex);
            gl.uniform1i(loc.label.uTex, 0);
            gl.bindBuffer(gl.ARRAY_BUFFER, labelBuf);
            gl.enableVertexAttribArray(loc.label.aPos); gl.vertexAttribPointer(loc.label.aPos, 2, gl.FLOAT, false, 16, 0);
            gl.enableVertexAttribArray(loc.label.aUv); gl.vertexAttribPointer(loc.label.aUv, 2, gl.FLOAT, false, 16, 8);
            gl.drawArrays(gl.TRIANGLES, 0, 6);

            if (cometRibbons.length > 0) {
              gl.useProgram(cometProg);
              gl.uniform2f(loc.comet.uRes, W, H);
              gl.bindBuffer(gl.ARRAY_BUFFER, cometRibbons[0].buf);
              gl.enableVertexAttribArray(loc.comet.aPos); gl.vertexAttribPointer(loc.comet.aPos, 2, gl.FLOAT, false, 28, 0);
              gl.enableVertexAttribArray(loc.comet.aUv); gl.vertexAttribPointer(loc.comet.aUv, 2, gl.FLOAT, false, 28, 8);
              gl.enableVertexAttribArray(loc.comet.aCol); gl.vertexAttribPointer(loc.comet.aCol, 3, gl.FLOAT, false, 28, 16);
              gl.uniform1f(loc.comet.uHead, 0.0);
              gl.uniform1f(loc.comet.uTail, 1.0);
              gl.drawArrays(gl.TRIANGLES, 0, 3);
            }

            gl.useProgram(dotProg);
            gl.uniform2f(loc.dot.uRes, W, H);
            gl.uniform1f(loc.dot.uDpr, effDpr);
            gl.uniform1f(loc.dot.uAlpha, 0.0);
            gl.bindBuffer(gl.ARRAY_BUFFER, dotPosBuf); gl.enableVertexAttribArray(loc.dot.aPos); gl.vertexAttribPointer(loc.dot.aPos, 2, gl.FLOAT, false, 0, 0);
            gl.bindBuffer(gl.ARRAY_BUFFER, dotSizeBuf); gl.enableVertexAttribArray(loc.dot.aSize); gl.vertexAttribPointer(loc.dot.aSize, 1, gl.FLOAT, false, 0, 0);
            gl.bindBuffer(gl.ARRAY_BUFFER, dotColBuf); gl.enableVertexAttribArray(loc.dot.aCol); gl.vertexAttribPointer(loc.dot.aCol, 3, gl.FLOAT, false, 0, 0);
            gl.drawArrays(gl.POINTS, 0, 1);

            gl.useProgram(morphProg);
            gl.bindBuffer(gl.ARRAY_BUFFER, morphQuadBuf); gl.enableVertexAttribArray(loc.morph.aPos); gl.vertexAttribPointer(loc.morph.aPos, 2, gl.FLOAT, false, 0, 0);
            gl.activeTexture(gl.TEXTURE0);
            gl.bindTexture(gl.TEXTURE_2D, archTex);
            gl.uniform1i(loc.morph.uArchTex, 0);
            gl.uniform2f(loc.morph.uRes, W, H);
            gl.uniform1f(loc.morph.uScale, archBaseScale);
            gl.uniform1f(loc.morph.uMorph, 0.5);
            gl.uniform2f(loc.morph.uOffsetPx, 0.0, 0.0);
            gl.uniform1f(loc.morph.uAlpha, 0.0);
            gl.uniform1f(loc.morph.uBloomFill, 1.0);
            gl.uniform1f(loc.morph.uGlint, 0.0);
            gl.uniform1f(loc.morph.uSheenPhase, 0.0);
            gl.drawArrays(gl.TRIANGLES, 0, 6);

            gl.flush();
            gl.clearColor(0.0, 0.0, 0.0, 0.0);
            gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
          }
          try { warmupShaders(); } catch {}

          let disposed = false;
          let converging = false;
          let convergeStartTime = 0;
          let convergedNotified = false;
          let launchStarted = false;
          let launchTime = 0;
          let hideLogo = false;
          let videoMorphActive = false;
          let logoClearedNotified = false;
          let readyNotified = false;
          let timeoutNotified = false;
          let morphFadeSent = false;
          let morphPlaySent = false;
          let lastNow = performance.now();
          let smoothDt = 1 / 120;
          let dtBootstrapped = false;
          let t = 0;
          let rafId = 0;

          function render(now) {
            if (disposed) return;
            const rawDt = Math.max(0, (now - lastNow) / 1000);
            lastNow = now;
            // Lock immediately to native refresh rate (60Hz/90Hz/120Hz/144Hz) while clamping cold-start stalls
            const clampedDt = Math.min(rawDt, 0.020);
            if (!dtBootstrapped && rawDt > 0.002 && rawDt < 0.020) {
              smoothDt = rawDt;
              dtBootstrapped = true;
            } else {
              smoothDt = smoothDt * 0.25 + clampedDt * 0.75;
            }
            t += smoothDt;

            if (!morphFadeSent && t >= 2.80) {
              morphFadeSent = true;
              if (hooks.onMorphPhase) hooks.onMorphPhase('fadeIn');
            }
            if (!morphPlaySent && t >= 2.98) {
              morphPlaySent = true;
              if (hooks.onMorphPhase) hooks.onMorphPhase('play');
            }

            if (!launchStarted) {
              if (!readyNotified && t >= MIN_LAUNCH_AT) {
                readyNotified = true;
                hooks.onReadyToLaunch();
              }
              if (!timeoutNotified && t >= HOLD_TIMEOUT_AT) {
                timeoutNotified = true;
                hooks.onHoldTimeout();
              }
            }

            gl.clearColor(0.0, 0.0, 0.0, 0.0);
            gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
            gl.enable(gl.BLEND);
            gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);

            const dotRingAlpha = t < 2.10 ? 0.0 : (t < 3.05 ? easeOutCubic((t - 2.10) / 0.95) : 1.0);
            const launchElapsed = launchStarted ? t - launchTime : 0.0;
            const warmMix = launchStarted ? easeInOutCubic(launchElapsed / LAUNCH_FADE_DUR) : 0.0;
            const bgAlpha = launchStarted ? 1.0 - easeInOutCubic(launchElapsed / LAUNCH_FADE_DUR) : 1.0;
            const bgRot = t >= 2.10 ? (t - 2.10) * 0.45 : 0.0;

            if (bgAlpha > 0.004) {
              gl.useProgram(bgProg);
              gl.bindBuffer(gl.ARRAY_BUFFER, bgBuf);
              gl.enableVertexAttribArray(loc.bg.aPos);
              gl.vertexAttribPointer(loc.bg.aPos, 2, gl.FLOAT, false, 0, 0);
              gl.uniform2f(loc.bg.uRes, W, H);
              gl.uniform1f(loc.bg.uDotRingAlpha, dotRingAlpha * (1.0 - warmMix * 0.55));
              gl.uniform1f(loc.bg.uWarmMix, warmMix);
              gl.uniform1f(loc.bg.uBgAlpha, bgAlpha);
              gl.uniform1f(loc.bg.uRot, bgRot);
              gl.drawArrays(gl.TRIANGLES, 0, 3);
            }

            if (t < 3.15) {
              const dimAll = t > 0.86 ? easeInOutCubic((t - 0.86) / 0.36) : 0;
              const implodeP = t > 2.10 ? clamp01((t - 2.10) / 0.95) : 0;
              const floatLift = t > 1.82 ? easeOutCubic((t - 1.82) / 0.32) : 0;
              for (let i = 0; i < 118; i += 1) {
                const tile = tiles[i];
                const isLit = Boolean(tile.spec && t >= tile.spec.igniteAt);
                let x = tile.cx, y = tile.cy, z = 0, rx = 0, ry = 0, rz = 0;
                let scale = Math.max(0, easeOutBack((t - tile.waveDelay) / 0.34));
                let alpha = clamp01((t - tile.waveDelay) / 0.22) * (isLit ? 1.0 : lerp(0.95, 0.24, dimAll));
                let hi = 0, r = 0.5, g = 0.6, b = 0.9, sheen = 2.5;
                if (isLit) {
                  const lp = clamp01((t - tile.spec.igniteAt) / 0.28);
                  hi = lp;
                  scale = lerp(1.0, 1.10, easeOutBack(lp)) + floatLift * 0.02;
                  y -= floatLift * 4.0;
                  z = 36 * lp + floatLift * 18;
                  r = tile.spec.col[0]; g = tile.spec.col[1]; b = tile.spec.col[2];
                  sheen = lerp(-1.4, 1.5, ((t - tile.spec.igniteAt) * 0.85) % 1.0);
                  if (t > 2.10) {
                    const sp = easeInCubic((t - 2.10) / 0.45);
                    x = lerp(x, 0, sp * 0.28); y = lerp(y, 0, sp * 0.28); z += sp * 120;
                    scale *= 1.0 - sp * 0.68; alpha *= 1.0 - sp;
                  }
                } else if (implodeP > 0) {
                  const ip = easeInCubic(clamp01((implodeP - tile.seed * 0.14) / 0.86));
                  const ang = ip * tile.spinZ * 1.1, radS = lerp(1.0, 0.06, ip);
                  x = (tile.cx * Math.cos(ang) - tile.cy * Math.sin(ang)) * radS;
                  y = (tile.cx * Math.sin(ang) + tile.cy * Math.cos(ang)) * radS;
                  z = -ip * (280 + tile.seed * 420);
                  rx = ip * tile.spinX * 2.4; ry = ip * tile.spinY * 2.4; rz = ang;
                  scale = lerp(1.0, 0.35, ip); alpha *= 1.0 - ip;
                }
                instPosData[i * 3] = x; instPosData[i * 3 + 1] = y; instPosData[i * 3 + 2] = z;
                instRotData[i * 3] = rx; instRotData[i * 3 + 1] = ry; instRotData[i * 3 + 2] = rz;
                instMetaData[i * 4] = i; instMetaData[i * 4 + 1] = scale; instMetaData[i * 4 + 2] = alpha; instMetaData[i * 4 + 3] = hi;
                instColData[i * 4] = r; instColData[i * 4 + 1] = g; instColData[i * 4 + 2] = b; instColData[i * 4 + 3] = sheen;
              }
              gl.useProgram(tileProg);
              gl.uniform2f(loc.tile.uRes, W, H);
              gl.uniform1f(loc.tile.uTileSize, tileSize);
              gl.activeTexture(gl.TEXTURE0);
              gl.bindTexture(gl.TEXTURE_2D, elementsTex);
              gl.uniform1i(loc.tile.uAtlas, 0);
              gl.bindBuffer(gl.ARRAY_BUFFER, quadBuf);
              gl.enableVertexAttribArray(loc.tile.aCorner);
              gl.vertexAttribPointer(loc.tile.aCorner, 2, gl.FLOAT, false, 0, 0);
              vertexAttribDivisor(loc.tile.aCorner, 0);
              const bindInst = (buf, aLoc, data, size) => {
                gl.bindBuffer(gl.ARRAY_BUFFER, buf);
                gl.bufferSubData(gl.ARRAY_BUFFER, 0, data);
                gl.enableVertexAttribArray(aLoc);
                gl.vertexAttribPointer(aLoc, size, gl.FLOAT, false, 0, 0);
                vertexAttribDivisor(aLoc, 1);
              };
              bindInst(instPosBuf, loc.tile.aInstPos, instPosData, 3);
              bindInst(instRotBuf, loc.tile.aInstRot, instRotData, 3);
              bindInst(instMetaBuf, loc.tile.aInstMeta, instMetaData, 4);
              bindInst(instColBuf, loc.tile.aInstCol, instColData, 4);
              drawArraysInstanced(gl.TRIANGLES, 0, 6, 118);
              vertexAttribDivisor(loc.tile.aInstPos, 0);
              vertexAttribDivisor(loc.tile.aInstRot, 0);
              vertexAttribDivisor(loc.tile.aInstMeta, 0);
              vertexAttribDivisor(loc.tile.aInstCol, 0);

              if (t >= 0.98 && t < 2.15) {
                const fadeOut = t > 1.88 ? 1.0 - easeOutCubic((t - 1.88) / 0.26) : 1.0;
                const qw = 200, qh = 25;
                for (let i = 0; i < tiles.length; i += 1) {
                  const tile = tiles[i];
                  if (!tile.spec || t < tile.spec.igniteAt + 0.06) continue;
                  const a = easeOutCubic((t - tile.spec.igniteAt - 0.06) / 0.22) * fadeOut;
                  if (a <= 0.01) continue;
                  const half = tileSize * 0.56;
                  let sx = tile.cx, sy = tile.cy, ex = sx, ey = sy, lx = sx;
                  if (tile.spec.side === 'right') { sx += half; ex = sx + 14; lx = ex + 6 + qw / 2; }
                  else if (tile.spec.side === 'top') { sy -= half; ey = sy - 16; lx = ex; }
                  else { sx -= half; ex = sx - 14; lx = ex - 6 - qw / 2; }
                  const ly = tile.spec.side === 'top' ? ey - 14 : ey;
                  gl.useProgram(lineProg);
                  gl.uniform2f(loc.line.uRes, W, H);
                  gl.uniform4f(loc.line.uCol, tile.spec.glow[0], tile.spec.glow[1], tile.spec.glow[2], a * 0.95);
                  lineVerts[0] = sx; lineVerts[1] = sy; lineVerts[2] = ex; lineVerts[3] = ey;
                  gl.bindBuffer(gl.ARRAY_BUFFER, lineBuf);
                  gl.bufferSubData(gl.ARRAY_BUFFER, 0, lineVerts);
                  gl.enableVertexAttribArray(loc.line.aPos);
                  gl.vertexAttribPointer(loc.line.aPos, 2, gl.FLOAT, false, 0, 0);
                  gl.uniform1f(loc.line.uIsPoint, 0.0);
                  gl.drawArrays(gl.LINES, 0, 2);
                  gl.uniform1f(loc.line.uIsPoint, 1.0);
                  gl.drawArrays(gl.POINTS, 1, 1);

                  const v0 = tile.spec.idx / 5.0, v1 = (tile.spec.idx + 1) / 5.0;
                  gl.useProgram(labelProg);
                  gl.uniform2f(loc.label.uRes, W, H);
                  gl.uniform1f(loc.label.uAlpha, a);
                  gl.activeTexture(gl.TEXTURE0);
                  gl.bindTexture(gl.TEXTURE_2D, labelsTex);
                  gl.uniform1i(loc.label.uTex, 0);
                  labelVerts[0] = lx - qw/2; labelVerts[1] = ly - qh/2; labelVerts[2] = 0; labelVerts[3] = v0;
                  labelVerts[4] = lx + qw/2; labelVerts[5] = ly - qh/2; labelVerts[6] = 1; labelVerts[7] = v0;
                  labelVerts[8] = lx - qw/2; labelVerts[9] = ly + qh/2; labelVerts[10] = 0; labelVerts[11] = v1;
                  labelVerts[12] = lx + qw/2; labelVerts[13] = ly - qh/2; labelVerts[14] = 1; labelVerts[15] = v0;
                  labelVerts[16] = lx + qw/2; labelVerts[17] = ly + qh/2; labelVerts[18] = 1; labelVerts[19] = v1;
                  labelVerts[20] = lx - qw/2; labelVerts[21] = ly + qh/2; labelVerts[22] = 0; labelVerts[23] = v1;
                  gl.bindBuffer(gl.ARRAY_BUFFER, labelBuf);
                  gl.bufferSubData(gl.ARRAY_BUFFER, 0, labelVerts);
                  gl.enableVertexAttribArray(loc.label.aPos); gl.vertexAttribPointer(loc.label.aPos, 2, gl.FLOAT, false, 16, 0);
                  gl.enableVertexAttribArray(loc.label.aUv); gl.vertexAttribPointer(loc.label.aUv, 2, gl.FLOAT, false, 16, 8);
                  gl.drawArrays(gl.TRIANGLES, 0, 6);
                }
              }
            }

            if (t >= 2.10 && t < 3.25) {
              gl.blendFunc(gl.ONE, gl.ONE);
              gl.useProgram(cometProg);
              gl.uniform2f(loc.comet.uRes, W, H);
              gl.enableVertexAttribArray(loc.comet.aPos); gl.enableVertexAttribArray(loc.comet.aUv); gl.enableVertexAttribArray(loc.comet.aCol);
              const ct = t - 2.10;
              for (let i = 0; i < cometRibbons.length; i += 1) {
                const cm = cometRibbons[i];
                const head = easeInOutSine((ct - cm.delay) / 0.82), tail = easeInCubic((ct - cm.delay - 0.16) / 0.78);
                if (head <= 0.01 || tail >= 0.99) continue;
                gl.bindBuffer(gl.ARRAY_BUFFER, cm.buf);
                gl.vertexAttribPointer(loc.comet.aPos, 2, gl.FLOAT, false, 28, 0);
                gl.vertexAttribPointer(loc.comet.aUv, 2, gl.FLOAT, false, 28, 8);
                gl.vertexAttribPointer(loc.comet.aCol, 3, gl.FLOAT, false, 28, 16);
                gl.uniform1f(loc.comet.uHead, head);
                gl.uniform1f(loc.comet.uTail, tail);
                gl.drawArrays(gl.TRIANGLES, 0, cm.count);
              }
              gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
            }

            if (t >= 2.12 && t < 3.45) {
              const formP = clamp01((t - 2.12) / 0.92);
              const meltOut = t > 2.90 ? 1.0 - easeInOutSine((t - 2.90) / 0.52) : 1.0;
              for (let i = 0; i < starDots.length; i += 1) {
                const d = starDots[i];
                const du = easeInOutSine(clamp01((formP - d.delay) / (1 - d.delay)));
                const rad = lerp(d.startRad, d.endRad * lerp(1.0, 0.72, clamp01((t - 2.90) / 0.52)), du);
                const ang = d.endAng + (1 - du) * d.swirlDir;
                dotPosArr[i * 2] = Math.cos(ang) * rad;
                dotPosArr[i * 2 + 1] = Math.sin(ang) * rad;
                dotSizeArr[i] = d.size * (0.84 + 0.22 * Math.sin(t * 7.5 + d.phase)) * (du > 0 ? lerp(1.15, 0.65, clamp01((t - 2.90) / 0.52)) : 0);
                dotColArr[i * 3] = d.col[0]; dotColArr[i * 3 + 1] = d.col[1]; dotColArr[i * 3 + 2] = d.col[2];
              }
              gl.blendFunc(gl.ONE, gl.ONE);
              gl.useProgram(dotProg);
              gl.uniform2f(loc.dot.uRes, W, H);
              gl.uniform1f(loc.dot.uDpr, effDpr);
              gl.uniform1f(loc.dot.uAlpha, meltOut * 0.96);
              gl.bindBuffer(gl.ARRAY_BUFFER, dotPosBuf); gl.bufferSubData(gl.ARRAY_BUFFER, 0, dotPosArr);
              gl.enableVertexAttribArray(loc.dot.aPos); gl.vertexAttribPointer(loc.dot.aPos, 2, gl.FLOAT, false, 0, 0);
              gl.bindBuffer(gl.ARRAY_BUFFER, dotSizeBuf); gl.bufferSubData(gl.ARRAY_BUFFER, 0, dotSizeArr);
              gl.enableVertexAttribArray(loc.dot.aSize); gl.vertexAttribPointer(loc.dot.aSize, 1, gl.FLOAT, false, 0, 0);
              gl.bindBuffer(gl.ARRAY_BUFFER, dotColBuf); gl.bufferSubData(gl.ARRAY_BUFFER, 0, dotColArr);
              gl.enableVertexAttribArray(loc.dot.aCol); gl.vertexAttribPointer(loc.dot.aCol, 3, gl.FLOAT, false, 0, 0);
              gl.drawArrays(gl.POINTS, 0, starDots.length);
              gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
            }

            if (t >= 2.80 && !launchStarted && !hideLogo && !videoMorphActive) {
              const bloomFill = t >= 4.45 ? 1.0 : easeInOutSine((t - 2.80) / 0.52);
              const fillIn = t >= 4.45 ? 1.0 : easeInOutSine((t - 2.80) / 0.46);
              const starGlint = t >= 2.88 && t <= 3.26 ? Math.sin(((t - 2.88) / 0.38) * Math.PI) * 0.72 : 0.0;
              const morph = t >= 4.45 ? 1.0 : (t >= 3.00 ? easeInOutSine((t - 3.00) / 1.45) : 0.0);
              const morphGlint = t >= 3.00 && t <= 4.45 ? Math.sin(morph * Math.PI) * 0.30 : 0.0;
              const glint = Math.max(starGlint, morphGlint);

              // Subtle idle breathing: scale 1.0 <-> 1.03 + periodic diagonal sheen sweep
              const breathScale = t >= 4.25 ? (1.015 + 0.015 * Math.sin((t - 4.25) * 2.4)) : 1.0;
              const sheenCycle = t >= 4.25 ? (((t - 4.25) % 2.2) / 1.3) : clamp01((t - 3.50) / 0.75);
              const sheen = sheenCycle <= 1.0 ? lerp(-1.5, 1.6, sheenCycle) : 2.6;

              gl.useProgram(morphProg);
              gl.bindBuffer(gl.ARRAY_BUFFER, morphQuadBuf);
              gl.enableVertexAttribArray(loc.morph.aPos);
              gl.vertexAttribPointer(loc.morph.aPos, 2, gl.FLOAT, false, 0, 0);
              gl.activeTexture(gl.TEXTURE0);
              gl.bindTexture(gl.TEXTURE_2D, archTex);
              gl.uniform1i(loc.morph.uArchTex, 0);
              gl.uniform2f(loc.morph.uRes, W, H);
              gl.uniform1f(loc.morph.uScale, archBaseScale * lerp(0.88, 1.0, fillIn) * breathScale);
              gl.uniform1f(loc.morph.uMorph, morph);
              gl.uniform2f(loc.morph.uOffsetPx, 0.0, 0.0);
              gl.uniform1f(loc.morph.uAlpha, fillIn);
              gl.uniform1f(loc.morph.uBloomFill, bloomFill);
              gl.uniform1f(loc.morph.uGlint, glint);
              gl.uniform1f(loc.morph.uSheenPhase, sheen);
              gl.drawArrays(gl.TRIANGLES, 0, morphVertCount);
            }

            if (hideLogo && !logoClearedNotified) {
              logoClearedNotified = true;
              gl.flush();
              if (hooks.onLogoCleared) hooks.onLogoCleared();
            }
            if (launchStarted && launchElapsed >= LAUNCH_FADE_DUR) {
              hooks.onDone();
              return;
            }
            rafId = requestAnimationFrame(render);
          }

          rafId = requestAnimationFrame(render);

          return {
            resize: (w, h, rawDpr) => { if (!disposed) layout(w, h, rawDpr); },
            converge: () => { if (!converging && !launchStarted) { converging = true; convergeStartTime = t; } },
            launch: () => { if (!launchStarted) { launchStarted = true; launchTime = t; } },
            clearLogo: () => { hideLogo = true; },
            setVideoMorph: (active) => { videoMorphActive = Boolean(active); },
            dispose: () => {
              if (disposed) return;
              disposed = true;
              if (rafId) { cancelAnimationFrame(rafId); rafId = 0; }
              try {
                const loseExt = gl.getExtension('WEBGL_lose_context');
                if (loseExt) loseExt.loseContext();
              } catch {}
            },
          };
        }

        function findLandingAnchor() {
          for (let i = 0; i < LANDING_SELECTORS.length; i += 1) {
            const el = document.querySelector(LANDING_SELECTORS[i]);
            if (!el) continue;
            const r = el.getBoundingClientRect();
            if (r.width > 0 && r.height > 0 && r.width <= 80 && r.height <= 80) {
              return { el, rect: r };
            }
          }
          return null;
        }

        function isStudioReady() {
          const root = document.getElementById('root');
          return Boolean(
            root &&
            root.firstElementChild &&
            document.documentElement.hasAttribute('data-ag-cs-style') &&
            globalThis.__agCsStaticUiStarted
          );
        }

        const overlay = document.createElement('div');
        overlay.id = 'ag-splash-overlay';
        overlay.setAttribute('role', 'status');
        overlay.setAttribute('aria-label', 'ArkGravity Splash');
        overlay.innerHTML = [
          '<canvas class="ag-sp-canvas"></canvas>',
          '<canvas class="ag-sp-morph-canvas"></canvas>',
          '<button type="button" class="ag-sp-skip" aria-label="Skip intro">ESC 跳过</button>',
        ].join('');

        function resolveAnchorColor(el) {
          try {
            const candidates = [];
            if (el) {
              const p = el.querySelector && el.querySelector('path');
              if (p) candidates.push(p);
              candidates.push(el);
            }
            for (let i = 0; i < candidates.length; i += 1) {
              const cs = getComputedStyle(candidates[i]);
              const fill = cs && cs.fill;
              if (fill && fill !== 'none' && fill !== 'transparent' && fill.indexOf('url(') === -1) {
                return fill;
              }
            }
            if (el) {
              const col = getComputedStyle(el).color;
              if (col && col !== 'none' && col !== 'transparent') return col;
            }
          } catch {}
          return '#4285F4';
        }

        // Dual-layer flight hero mounted directly on document.body (color base + blue crossfade overlay)
        function createSharedHeroEl(targetFill) {
          const agPath = 'M144.248 149.062C151.748 154.688 162.998 150.938 152.685 140.625C121.748 110.625 128.31 28.125 89.8727 28.125C51.4352 28.125 57.9977 110.625 27.0602 140.625C15.8102 151.875 27.9977 154.688 35.4977 149.062C64.5602 129.375 62.6852 94.6875 89.8727 94.6875C117.06 94.6875 115.185 129.375 144.248 149.062Z';
          const fillCol = targetFill || '#4285F4';
          const wrap = document.createElement('div');
          wrap.id = 'ag-shared-hero';
          wrap.setAttribute('aria-hidden', 'true');
          wrap.innerHTML = '<img class="ag-hero-color" src="./ark-agy-logo.png" alt="" draggable="false" style="position:absolute;inset:0;display:block;width:100%;height:100%;object-fit:contain;" />';
          return wrap;
        }

        const mount = () => {
          if (!document.body) {
            requestAnimationFrame(mount);
            return;
          }
          document.body.appendChild(overlay);
          startSplash();
        };

        const startSplash = () => {
          let canvas = overlay.querySelector('.ag-sp-canvas');
          const morphCanvas = overlay.querySelector('.ag-sp-morph-canvas');
          const skipBtn = overlay.querySelector('.ag-sp-skip');
          const root = document.getElementById('root');

          let worker = null;
          let workerUrl = '';
          let mainRenderer = null;
          let sharedHero = null;
          let anchorEl = null;
          let pollTimer = 0;
          let launchDelayTimer = 0;
          let handoffRaf = 0;
          let clearLogoTimer = 0;
          let onLogoClearedWaiter = null;
          let hardTimer = 0;
          let fadeTimer = 0;
          let resizeTimer = 0;
          let finished = false;
          let launchScheduled = false;
          let launched = false;
          let fadingOut = false;
          let readyToLaunch = false;
          let bgReadyToLaunch = false;
          let videoReady = false;
          let videoFinished = false;
          let videoPlayed = false;
          let videoFailed = false;
          let videoBlobUrl = '';
          let morphVideo = null;
          let morphRaf = 0;
          let morphGl = null;
          let seekedToStart = false;
          let morphFadeStartMs = 0;
          let morphPlayRequested = false;
          let playRequestedMs = 0;

          const handleMorphPhase = (phase) => {
            if (finished || launched || videoFailed) return;
            if (phase === 'fadeIn' && !morphFadeStartMs) {
              morphFadeStartMs = performance.now();
            } else if (phase === 'play') {
              morphPlayRequested = true;
            }
          };

          const notifyVideoMorph = (active) => {
            if (worker) {
              try { worker.postMessage({ type: 'setVideoMorph', active: Boolean(active) }); } catch {}
            } else if (mainRenderer && typeof mainRenderer.setVideoMorph === 'function') {
              mainRenderer.setVideoMorph(Boolean(active));
            }
          };

          const syncReadyToLaunch = () => {
            if (videoReady && !videoFailed) {
              readyToLaunch = bgReadyToLaunch && videoFinished;
            } else {
              readyToLaunch = bgReadyToLaunch;
            }
          };

          const stopMorphVideo = () => {
            if (morphRaf) { cancelAnimationFrame(morphRaf); morphRaf = 0; }
            if (morphVideo) {
              try { morphVideo.pause(); } catch {}
              try { morphVideo.src = ''; } catch {}
              try { morphVideo.remove(); } catch {}
              morphVideo = null;
            }
            if (videoBlobUrl) {
              try { URL.revokeObjectURL(videoBlobUrl); } catch {}
              videoBlobUrl = '';
            }
            if (morphGl) {
              try {
                const loseExt = morphGl.getExtension('WEBGL_lose_context');
                if (loseExt) loseExt.loseContext();
              } catch {}
              morphGl = null;
            }
            if (morphCanvas) morphCanvas.style.display = 'none';
          };

          const startMorphVideoPlayer = () => {
            if (!morphCanvas || typeof fetch !== 'function' || typeof URL === 'undefined' || typeof URL.createObjectURL !== 'function') {
              videoFailed = true;
              syncReadyToLaunch();
              return;
            }
            const gl = morphCanvas.getContext('webgl2', { alpha: true, premultipliedAlpha: true, antialias: false, depth: false, stencil: false, powerPreference: 'high-performance' })
              || morphCanvas.getContext('webgl', { alpha: true, premultipliedAlpha: true, antialias: false, depth: false, stencil: false, powerPreference: 'high-performance' });
            if (!gl) {
              videoFailed = true;
              syncReadyToLaunch();
              return;
            }
            morphGl = gl;
            gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
            gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
            const vsSrc = 'attribute vec2 aPos; uniform vec2 uRes; uniform float uSize; varying vec2 vUv; void main() { vUv = vec2(aPos.x * 0.5 + 0.5, 0.5 - aPos.y * 0.5); vec2 px = aPos * (uSize * 0.5); gl_Position = vec4(px / (uRes * 0.5), 0.0, 1.0); }';
            const fsSrc =
              'precision highp float;' +
              'varying vec2 vUv;' +
              'uniform sampler2D uTex;' +
              'uniform float uAlpha;' +
              'uniform float uHasFrame;' +
              'void main() {' +
              '  if (uAlpha <= 0.004 || uHasFrame < 0.5) discard;' +
              '  vec2 uv = vec2(mix(0.2118, 0.7782, vUv.x), mix(0.2568, 1.0531, vUv.y));' +
              '  if (uv.y < 0.282 || uv.y > 0.996 || uv.x < 0.01 || uv.x > 0.99) discard;' +
              '  vec3 c = texture2D(uTex, uv).rgb;' +
              '  float maxC = max(c.r, max(c.g, c.b));' +
              '  if (maxC < 0.08) discard;' +
              '  float minC = min(c.r, min(c.g, c.b));' +
              '  float d = 1.0 - minC;' +
              '  float outA = smoothstep(0.11, 0.46, d) * uAlpha;' +
              '  if (outA <= 0.004) discard;' +
              '  float cov = clamp(d / 0.84, 0.0, 1.0);' +
              '  vec3 unmixed = clamp((c - vec3(1.0 - cov)) / max(cov, 0.08), 0.0, 1.0);' +
              '  float edgeWeight = smoothstep(0.74, 0.92, maxC) * (1.0 - smoothstep(0.44, 0.68, d));' +
              '  vec3 fg = mix(c, unmixed, edgeWeight);' +
              '  gl_FragColor = vec4(fg * outA, outA);' +
              '}';
            const compile = (type, src) => {
              const s = gl.createShader(type);
              gl.shaderSource(s, src);
              gl.compileShader(s);
              if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s) || 'shader err');
              return s;
            };
            let prog;
            try {
              prog = gl.createProgram();
              gl.attachShader(prog, compile(gl.VERTEX_SHADER, vsSrc));
              gl.attachShader(prog, compile(gl.FRAGMENT_SHADER, fsSrc));
              gl.linkProgram(prog);
              if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(prog) || 'link err');
            } catch {
              videoFailed = true;
              notifyVideoMorph(false);
              syncReadyToLaunch();
              return;
            }
            const quad = gl.createBuffer();
            gl.bindBuffer(gl.ARRAY_BUFFER, quad);
            gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1,-1, 1,-1, -1,1, -1,1, 1,-1, 1,1]), gl.STATIC_DRAW);
            const aPos = gl.getAttribLocation(prog, 'aPos');
            const uRes = gl.getUniformLocation(prog, 'uRes');
            const uSize = gl.getUniformLocation(prog, 'uSize');
            const uTex = gl.getUniformLocation(prog, 'uTex');
            const uAlpha = gl.getUniformLocation(prog, 'uAlpha');
            const uHasFrame = gl.getUniformLocation(prog, 'uHasFrame');
            const tex = gl.createTexture();
            gl.bindTexture(gl.TEXTURE_2D, tex);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
            gl.enable(gl.BLEND);
            gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);

            const vid = document.createElement('video');
            vid.muted = true;
            vid.defaultMuted = true;
            vid.volume = 0;
            vid.playsInline = true;
            vid.setAttribute('muted', '');
            vid.setAttribute('playsinline', '');
            vid.preload = 'auto';
            vid.style.cssText = 'position:fixed;left:0;top:0;width:32px;height:24px;opacity:0.004;pointer-events:none;z-index:1;';
            overlay.appendChild(vid);
            morphVideo = vid;

            let hasUploaded = false;
            const START_SEC = 0.56;
            const END_SEC = 3.42;
            const PLAY_RATE = 1.0;
            let texAllocated = false;
            let frameDirty = false;
            let lastVidTime = -1;
            let rvfcActive = false;

            const scheduleRvfc = () => {
              if (rvfcActive || finished || videoFailed || !morphVideo || typeof morphVideo.requestVideoFrameCallback !== 'function') return;
              rvfcActive = true;
              morphVideo.requestVideoFrameCallback(() => {
                rvfcActive = false;
                frameDirty = true;
                scheduleRvfc();
              });
            };

            vid.addEventListener('loadedmetadata', () => {
              if (finished) return;
              try { vid.playbackRate = PLAY_RATE; } catch {}
              try { vid.currentTime = START_SEC; } catch {}
            }, { once: true });
            vid.addEventListener('seeked', () => {
              if (finished || seekedToStart || (vid.currentTime || 0) < START_SEC - 0.08) return;
              seekedToStart = true;
              videoReady = true;
              notifyVideoMorph(true);
              try {
                gl.bindTexture(gl.TEXTURE_2D, tex);
                gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, vid);
                texAllocated = true;
                hasUploaded = true;
                lastVidTime = vid.currentTime || START_SEC;
              } catch {}
              scheduleRvfc();
            });
            vid.addEventListener('error', () => {
              videoFailed = true;
              notifyVideoMorph(false);
              syncReadyToLaunch();
            }, { once: true });

            fetch('./ark-splash-morph.mp4')
              .then((r) => { if (!r.ok) throw new Error('mp4 fetch ' + r.status); return r.arrayBuffer(); })
              .then((buf) => {
                if (finished) return;
                videoBlobUrl = URL.createObjectURL(new Blob([buf], { type: 'video/mp4' }));
                vid.src = videoBlobUrl;
                vid.load();
              })
              .catch(() => {
                videoFailed = true;
                notifyVideoMorph(false);
                syncReadyToLaunch();
              });

            const renderMorphVideo = (now) => {
              morphRaf = 0;
              if (finished || launched || videoFailed) return;
              const dpr = Math.min(window.devicePixelRatio || 1, 2);
              const W = Math.max(1, window.innerWidth);
              const H = Math.max(1, window.innerHeight);
              const cw = Math.floor(W * dpr), ch = Math.floor(H * dpr);
              if (morphCanvas.width !== cw || morphCanvas.height !== ch) {
                morphCanvas.width = cw;
                morphCanvas.height = ch;
              }
              gl.viewport(0, 0, cw, ch);
              gl.clearColor(0, 0, 0, 0);
              gl.clear(gl.COLOR_BUFFER_BIT);

              if (videoReady && seekedToStart && morphFadeStartMs > 0 && vid.readyState >= 2) {
                if (morphPlayRequested && !videoPlayed) {
                  videoPlayed = true;
                  playRequestedMs = now;
                  try { vid.playbackRate = PLAY_RATE; } catch {}
                  vid.play().catch(() => {
                    videoFailed = true;
                    notifyVideoMorph(false);
                    syncReadyToLaunch();
                  });
                  scheduleRvfc();
                }
                const curT = vid.currentTime || 0;
                if (videoPlayed && !videoFinished && playRequestedMs > 0 && (now - playRequestedMs) > 1800 && curT < START_SEC + 0.08) {
                  videoFailed = true;
                  notifyVideoMorph(false);
                  syncReadyToLaunch();
                  return;
                }
                if (videoPlayed && !videoFinished && (curT >= END_SEC || vid.ended)) {
                  videoFinished = true;
                  try { vid.pause(); } catch {}
                  syncReadyToLaunch();
                }
                if (!texAllocated || frameDirty || Math.abs(curT - lastVidTime) > 0.0005) {
                  try {
                    gl.bindTexture(gl.TEXTURE_2D, tex);
                    if (!texAllocated) {
                      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, vid);
                      texAllocated = true;
                    } else {
                      gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, gl.RGBA, gl.UNSIGNED_BYTE, vid);
                    }
                    hasUploaded = true;
                    frameDirty = false;
                    lastVidTime = curT;
                  } catch {}
                }
                const fadeIn = Math.min(1, Math.max(0, (now - morphFadeStartMs) / 220));
                const breath = videoFinished ? (1.012 + 0.012 * Math.sin((now - morphFadeStartMs) * 0.0024)) : 1.0;
                const drawSize = Math.min(W, H) * ARCH_RATIO * SVG_RATIO * breath;
                gl.useProgram(prog);
                gl.bindBuffer(gl.ARRAY_BUFFER, quad);
                gl.enableVertexAttribArray(aPos);
                gl.vertexAttribPointer(aPos, 2, gl.FLOAT, false, 0, 0);
                gl.uniform2f(uRes, W, H);
                gl.uniform1f(uSize, drawSize);
                gl.uniform1i(uTex, 0);
                gl.uniform1f(uAlpha, fadeIn);
                gl.uniform1f(uHasFrame, hasUploaded ? 1.0 : 0.0);
                gl.drawArrays(gl.TRIANGLES, 0, 6);
              }
              morphRaf = requestAnimationFrame(renderMorphVideo);
            };
            morphRaf = requestAnimationFrame(renderMorphVideo);
          };

          const clearRootInline = () => {
            if (!root) return;
            root.style.transform = '';
            root.style.opacity = '';
            root.style.transition = '';
            root.style.willChange = '';
          };

          const cleanup = () => {
            if (finished) return;
            finished = true;
            if (pollTimer) { clearInterval(pollTimer); pollTimer = 0; }
            if (launchDelayTimer) { clearTimeout(launchDelayTimer); launchDelayTimer = 0; }
            if (handoffRaf) { cancelAnimationFrame(handoffRaf); handoffRaf = 0; }
            if (clearLogoTimer) { clearTimeout(clearLogoTimer); clearLogoTimer = 0; }
            onLogoClearedWaiter = null;
            if (hardTimer) { clearTimeout(hardTimer); hardTimer = 0; }
            if (fadeTimer) { clearTimeout(fadeTimer); fadeTimer = 0; }
            if (resizeTimer) { clearTimeout(resizeTimer); resizeTimer = 0; }
            window.removeEventListener('keydown', onKeyDown);
            window.removeEventListener('resize', onResize);
            if (anchorEl) {
              anchorEl.style.visibility = '';
              anchorEl = null;
            }
            if (sharedHero) {
              sharedHero.remove();
              sharedHero = null;
            }
            if (typeof globalThis.__agTriggerStudioBoot === 'function') {
              globalThis.__agTriggerStudioBoot();
            }
            clearRootInline();
            overlay.remove();
            const hmStart = document.getElementById('hm-start');
            if (hmStart) hmStart.remove();
            try { window.arkHarmony?.notifySplashComplete?.(); } catch {}
            if (worker) {
              try { worker.postMessage({ type: 'dispose' }); } catch {}
              try { worker.terminate(); } catch {}
              worker = null;
            }
            if (workerUrl) {
              try { URL.revokeObjectURL(workerUrl); } catch {}
              workerUrl = '';
            }
            stopMorphVideo();
            if (mainRenderer) {
              mainRenderer.dispose();
              mainRenderer = null;
            }
          };

          const beginGracefulFadeOut = () => {
            if (finished || launched || launchScheduled || fadingOut) return;
            fadingOut = true;
            if (pollTimer) { clearInterval(pollTimer); pollTimer = 0; }
            overlay.classList.add('ag-sp-fade');
            fadeTimer = setTimeout(cleanup, FADE_OUT_MS + 40);
          };

          const beginBodyMountedFlight = (fallbackEl) => {
            if (finished || launched || fadingOut) return;
            launched = true;

            const hit = findLandingAnchor();
            const targetEl = hit ? hit.el : fallbackEl;
            if (!targetEl) {
              beginGracefulFadeOut();
              return;
            }
            const targetRect = hit ? hit.rect : targetEl.getBoundingClientRect();
            if (!(targetRect.width > 0 && targetRect.height > 0 && targetRect.width <= 80 && targetRect.height <= 80)) {
              beginGracefulFadeOut();
              return;
            }

            const W = Math.max(1, window.innerWidth);
            const H = Math.max(1, window.innerHeight);
            const startSize = Math.min(W, H) * ARCH_RATIO * SVG_RATIO;
            const fromX = W / 2 - startSize / 2;
            const fromY = H / 2 - startSize / 2;
            const toX = targetRect.left + targetRect.width / 2 - startSize / 2;
            const toY = targetRect.top + targetRect.height / 2 - startSize / 2;
            const targetScale = targetRect.width / Math.max(1, startSize);

            // Step 1: Mount flying hero div directly on document.body (outside fading overlay)
            const fromTf = 'translate3d(' + fromX.toFixed(2) + 'px, ' + fromY.toFixed(2) + 'px, 0) scale(1)';
            const toTf = 'translate3d(' + toX.toFixed(2) + 'px, ' + toY.toFixed(2) + 'px, 0) scale(' + targetScale.toFixed(4) + ')';
            const targetFill = resolveAnchorColor(targetEl);
            sharedHero = createSharedHeroEl(targetFill);
            const blueLayer = sharedHero.querySelector('.ag-hero-blue');
            sharedHero.style.width = startSize.toFixed(2) + 'px';
            sharedHero.style.height = startSize.toFixed(2) + 'px';
            sharedHero.style.transition = 'none';
            sharedHero.style.transform = fromTf;
            document.body.appendChild(sharedHero);

            // Force reflow so browser commits starting frame before 2-rAF rasterization wait
            void sharedHero.getBoundingClientRect();

            // Step 2: Wait 2 rAF frames to guarantee #ag-shared-hero is rasterized on screen.
            handoffRaf = requestAnimationFrame(() => {
              if (finished) return;
              handoffRaf = requestAnimationFrame(() => {
                handoffRaf = 0;
                if (finished) return;

                // Step 4: Trigger fade + GPU-composited flight in the same frame after logoCleared (or 60ms timeout)
                let takeoffStarted = false;
                const triggerTakeoff = () => {
                  if (finished || takeoffStarted) return;
                  takeoffStarted = true;
                  if (clearLogoTimer) { clearTimeout(clearLogoTimer); clearLogoTimer = 0; }
                  onLogoClearedWaiter = null;

                  anchorEl = targetEl;
                  anchorEl.style.visibility = 'hidden';
                  stopMorphVideo();

                  overlay.style.transition = 'opacity 460ms cubic-bezier(0.22, 1, 0.36, 1) 40ms';
                  overlay.style.opacity = '0';
                  overlay.style.pointerEvents = 'none';

                  if (blueLayer) {
                    if (typeof blueLayer.animate === 'function') {
                      blueLayer.animate(
                        [{ opacity: 0 }, { opacity: 1 }],
                        {
                          delay: 70,
                          duration: 430,
                          easing: 'cubic-bezier(0.35, 0, 0.25, 1)',
                          fill: 'forwards',
                        }
                      );
                    } else {
                      blueLayer.style.transition = 'opacity 430ms cubic-bezier(0.35, 0, 0.25, 1) 70ms';
                      blueLayer.style.opacity = '1';
                    }
                  }

                  if (typeof sharedHero.animate === 'function') {
                    const anim = sharedHero.animate(
                      [{ transform: fromTf }, { transform: toTf }],
                      {
                        duration: FLIGHT_DUR_MS,
                        easing: 'cubic-bezier(0.22, 1, 0.36, 1)',
                        fill: 'forwards',
                      }
                    );
                    anim.onfinish = cleanup;
                    fadeTimer = setTimeout(cleanup, FLIGHT_DUR_MS + 400);
                  } else {
                    sharedHero.style.transition = 'transform ' + FLIGHT_DUR_MS + 'ms cubic-bezier(0.22, 1, 0.36, 1)';
                    sharedHero.style.transform = toTf;
                    const onDone = (ev) => {
                      if (ev && ev.propertyName && ev.propertyName !== 'transform') return;
                      cleanup();
                    };
                    sharedHero.addEventListener('transitionend', onDone);
                    fadeTimer = setTimeout(cleanup, FLIGHT_DUR_MS + 400);
                  }
                };

                // Step 3: Ask Worker (or main fallback) to stop drawing WebGL A-logo, keeping background canvas.
                onLogoClearedWaiter = triggerTakeoff;
                clearLogoTimer = setTimeout(triggerTakeoff, 60);
                if (worker) {
                  try {
                    worker.postMessage({ type: 'clearLogo' });
                  } catch {
                    triggerTakeoff();
                  }
                } else if (mainRenderer) {
                  mainRenderer.clearLogo();
                } else {
                  triggerTakeoff();
                }
              });
            });
          };

          let lastAnchorRect = null;
          pollTimer = setInterval(() => {
            if (finished || launchScheduled || launched || fadingOut) return;
            if (!readyToLaunch || !isStudioReady()) return;
            const hit = findLandingAnchor();
            if (!hit) {
              lastAnchorRect = null;
              return;
            }
            const r = hit.rect;
            const stable = lastAnchorRect &&
              Math.abs(r.left - lastAnchorRect.left) < 1 &&
              Math.abs(r.top - lastAnchorRect.top) < 1 &&
              Math.abs(r.width - lastAnchorRect.width) < 1;
            lastAnchorRect = { left: r.left, top: r.top, width: r.width };
            if (!stable) return;
            launchScheduled = true;
            clearInterval(pollTimer);
            pollTimer = 0;
            launchDelayTimer = setTimeout(() => {
              launchDelayTimer = 0;
              beginBodyMountedFlight(hit.el);
            }, LAUNCH_DELAY_MS);
          }, POLL_INTERVAL_MS);

          const onKeyDown = (e) => {
            if (e.key === 'Escape') cleanup();
          };
          const onResize = () => {
            if (finished) return;
            if (resizeTimer) clearTimeout(resizeTimer);
            resizeTimer = setTimeout(() => {
              resizeTimer = 0;
              if (finished) return;
              const w = window.innerWidth;
              const h = window.innerHeight;
              const dpr = window.devicePixelRatio || 1;
              if (worker) {
                try { worker.postMessage({ type: 'resize', w, h, dpr }); } catch {}
              } else if (mainRenderer) {
                mainRenderer.resize(w, h, dpr);
              }
            }, RESIZE_DEBOUNCE_MS);
          };

          skipBtn.addEventListener('click', cleanup);
          window.addEventListener('keydown', onKeyDown);
          window.addEventListener('resize', onResize);
          hardTimer = setTimeout(cleanup, HARD_TIMEOUT_MS);

          const startMainFallback = () => {
            if (finished) return;
            if (worker) {
              try { worker.terminate(); } catch {}
              worker = null;
            }
            if (workerUrl) {
              try { URL.revokeObjectURL(workerUrl); } catch {}
              workerUrl = '';
            }
            const freshCanvas = document.createElement('canvas');
            freshCanvas.className = 'ag-sp-canvas';
            canvas.replaceWith(freshCanvas);
            canvas = freshCanvas;
            const atlases = bakeAtlases();
            mainRenderer = createSplashRenderer(
              canvas,
              window.innerWidth,
              window.innerHeight,
              window.devicePixelRatio || 1,
              atlases.elAtlas,
              atlases.lblAtlas,
              atlases.archAtlas,
              ELEMENTS,
              {
                onMorphPhase: (phase) => handleMorphPhase(phase),
                onReadyToLaunch: () => {
                  bgReadyToLaunch = true;
                  syncReadyToLaunch();
                  if (typeof globalThis.__agTriggerStudioBoot === 'function') globalThis.__agTriggerStudioBoot();
                },
                onHoldTimeout: () => { beginGracefulFadeOut(); },
                onLogoCleared: () => {
                  if (onLogoClearedWaiter) {
                    const fn = onLogoClearedWaiter;
                    onLogoClearedWaiter = null;
                    fn();
                  }
                },
                onDone: () => { if (!launched) cleanup(); },
                onError: () => { cleanup(); },
              }
            );
            if (!mainRenderer) cleanup();
          };

          const canUseWorker =
            typeof Worker === 'function' &&
            typeof Blob === 'function' &&
            typeof URL !== 'undefined' &&
            typeof URL.createObjectURL === 'function' &&
            typeof canvas.transferControlToOffscreen === 'function';

          startMorphVideoPlayer();
          if (canUseWorker) {
            try {
              const atlases = bakeAtlases();
              const workerSrc = [
                'const createSplashRenderer = ' + createSplashRenderer.toString() + ';',
                'let renderer = null;',
                'self.onmessage = (ev) => {',
                '  const msg = ev.data;',
                '  if (!msg) return;',
                '  if (msg.type === "init") {',
                '    renderer = createSplashRenderer(msg.canvas, msg.w, msg.h, msg.dpr, msg.elAtlas, msg.lblAtlas, msg.archAtlas, msg.elements, {',
                '      onMorphPhase: (phase) => self.postMessage({ type: "morphPhase", phase }),',
                '      onReadyToLaunch: () => self.postMessage({ type: "readyToLaunch" }),',
                '      onHoldTimeout: () => self.postMessage({ type: "holdTimeout" }),',
                '      onLogoCleared: () => self.postMessage({ type: "logoCleared" }),',
                '      onDone: () => self.postMessage({ type: "done" }),',
                '      onError: (err) => self.postMessage({ type: "error", err }),',
                '    });',
                '  } else if (msg.type === "resize" && renderer) {',
                '    renderer.resize(msg.w, msg.h, msg.dpr);',
                '  } else if (msg.type === "setVideoMorph" && renderer) {',
                '    renderer.setVideoMorph(msg.active);',
                '  } else if (msg.type === "clearLogo" && renderer) {',
                '    renderer.clearLogo();',
                '  } else if (msg.type === "launch" && renderer) {',
                '    renderer.launch();',
                '  } else if (msg.type === "dispose" && renderer) {',
                '    renderer.dispose();',
                '    renderer = null;',
                '  }',
                '};',
              ].join('\n');
              workerUrl = URL.createObjectURL(new Blob([workerSrc], { type: 'text/javascript' }));
              worker = new Worker(workerUrl);
              worker.onmessage = (ev) => {
                const msg = ev.data;
                if (!msg || finished) return;
                if (msg.type === 'morphPhase') handleMorphPhase(msg.phase);
                else if (msg.type === 'readyToLaunch') {
                  bgReadyToLaunch = true;
                  syncReadyToLaunch();
                  if (typeof globalThis.__agTriggerStudioBoot === 'function') globalThis.__agTriggerStudioBoot();
                }
                else if (msg.type === 'holdTimeout') beginGracefulFadeOut();
                else if (msg.type === 'logoCleared') {
                  if (onLogoClearedWaiter) {
                    const fn = onLogoClearedWaiter;
                    onLogoClearedWaiter = null;
                    fn();
                  }
                }
                else if (msg.type === 'done') { if (!launched) cleanup(); }
                else if (msg.type === 'error') startMainFallback();
              };
              worker.onerror = () => startMainFallback();
              const offscreen = canvas.transferControlToOffscreen();
              worker.postMessage(
                {
                  type: 'init',
                  canvas: offscreen,
                  w: window.innerWidth,
                  h: window.innerHeight,
                  dpr: window.devicePixelRatio || 1,
                  elAtlas: atlases.elAtlas,
                  lblAtlas: atlases.lblAtlas,
                  archAtlas: atlases.archAtlas,
                  elements: ELEMENTS,
                },
                [offscreen, atlases.elAtlas.data.buffer, atlases.lblAtlas.data.buffer, atlases.archAtlas.data.buffer]
              );
            } catch {
              startMainFallback();
            }
          } else {
            startMainFallback();
          }
        };

        mount();
      })();
    </script>"""

_BG_TRANSPARENT_RE = re.compile(
    r"(#root\s*\{[^}]*?)background-color\s*:\s*transparent\s*;",
    re.DOTALL,
)

_HM_START_BLOCK_RE = re.compile(
    r'<div\s+id="hm-start"[^>]*>.*?</div>\s*<style>.*?</style>\s*<script>.*?</script>',
    re.DOTALL,
)


def patch_html(html: str) -> str:
    """Inject static agy-claude-studio assets and 4-act splash into hub.zip/index.html."""
    if 'data-ag-full-patch="1"' in html:
        raise ValueError("index.html is already patched with patch_full.py")

    patched, bg_count = _BG_TRANSPARENT_RE.subn(
        r"\1background-color: #0B0E14;",
        html,
        count=1,
    )
    if bg_count != 1:
        raise ValueError("Could not find #root { background-color: transparent; } in index.html")

    css_link = (
        f'    <link rel="preload" as="style" href="/{STUDIO_CSS_NAME}" onload="this.onload=null;this.rel=\'stylesheet\'" />\n'
        f'    <noscript><link rel="stylesheet" href="/{STUDIO_CSS_NAME}" /></noscript>\n  </head>'
    )
    if "</head>" not in patched:
        raise ValueError("Could not find </head> in index.html")
    patched = re.sub(
        r"<title>.*?</title>",
        "<title>ArkGravity</title>",
        patched,
        count=1,
        flags=re.IGNORECASE | re.DOTALL,
    )
    patched = patched.replace("</head>", css_link, 1)

    replacement = (
        '    <div id="hm-start" role="status" aria-hidden="true"></div>\n'
        + build_splash_snippet(is_preview=False)
        + f'\n    <script defer src="/{STUDIO_JS_NAME}"></script>'
    )
    patched, start_count = _HM_START_BLOCK_RE.subn(
        lambda _m: replacement,
        patched,
        count=1,
    )
    if start_count != 1:
        raise ValueError('Could not find <div id="hm-start"> block in index.html')

    return patched


def _clone_zip_info(src):
    import zipfile

    info = zipfile.ZipInfo(filename=src.filename, date_time=src.date_time)
    info.compress_type = src.compress_type
    info.external_attr = src.external_attr
    info.internal_attr = src.internal_attr
    info.create_system = src.create_system
    info.comment = src.comment
    return info


def patch_hub_zip(hub_bytes: bytes, studio_css: str, studio_js: str) -> bytes:
    """Patch index.html and add ag-claude-studio.css/js into hub.zip."""
    import io
    import zipfile

    out_buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(hub_bytes), "r") as zin:
        names = zin.namelist()
        if "index.html" not in names:
            raise FileNotFoundError("index.html not found inside hub.zip")
        with zipfile.ZipFile(out_buf, "w") as zout:
            for src_info in zin.infolist():
                if src_info.filename in (STUDIO_CSS_NAME, STUDIO_JS_NAME):
                    continue
                dst_info = _clone_zip_info(src_info)
                data = zin.read(src_info.filename)
                if src_info.filename == "index.html":
                    data = patch_html(data.decode("utf-8")).encode("utf-8")
                zout.writestr(dst_info, data, compress_type=src_info.compress_type)
            zout.writestr(STUDIO_CSS_NAME, studio_css.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
            zout.writestr(STUDIO_JS_NAME, studio_js.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
    return out_buf.getvalue()


def _find_hub_entry_name(names: list[str]) -> str:
    if PREFERRED_HUB_PATH in names:
        return PREFERRED_HUB_PATH
    matches = [n for n in names if n.endswith("/hub.zip") or n == "hub.zip"]
    if len(matches) == 1:
        return matches[0]
    if not matches:
        raise ValueError("No hub.zip entry found in .hap archive")
    raise ValueError(f"Multiple hub.zip entries found in .hap archive: {matches}")


def patch_hap(input_hap: str, output_hap: str, studio_src_dir: str | None = None) -> dict:
    """Repack input_hap into output_hap with static studio UI + WebGL2 single-anchor splash."""
    import zipfile

    if not os.path.isfile(input_hap):
        raise FileNotFoundError(f"Input .hap not found: {input_hap}")

    studio_css, studio_js = build_studio_assets(studio_src_dir)

    tmp_path = output_hap + ".tmp"
    try:
        with zipfile.ZipFile(input_hap, "r") as zin:
            hub_name = _find_hub_entry_name(zin.namelist())
            entry_count = 0
            with zipfile.ZipFile(tmp_path, "w", allowZip64=True) as zout:
                for src_info in zin.infolist():
                    dst_info = _clone_zip_info(src_info)
                    if src_info.filename == hub_name:
                        patched_hub = patch_hub_zip(zin.read(src_info.filename), studio_css, studio_js)
                        zout.writestr(dst_info, patched_hub, compress_type=src_info.compress_type)
                        hub_orig_size = src_info.file_size
                        hub_new_size = len(patched_hub)
                        hub_comp_type = src_info.compress_type
                    else:
                        with zin.open(src_info, "r") as src_f, zout.open(dst_info, "w") as dst_f:
                            while True:
                                chunk = src_f.read(COPY_CHUNK_SIZE)
                                if not chunk:
                                    break
                                dst_f.write(chunk)
                    entry_count += 1
        os.replace(tmp_path, output_hap)
    except Exception:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        raise

    return {
        "hub_name": hub_name,
        "entry_count": entry_count,
        "hub_orig_size": hub_orig_size,
        "hub_new_size": hub_new_size,
        "hub_compress_type": hub_comp_type,
        "studio_css_size": len(studio_css.encode("utf-8")),
        "studio_js_size": len(studio_js.encode("utf-8")),
        "output_hap": output_hap,
    }


def patch_electron_utils_js(code: str) -> str:
    """Patch dist/utils.js to keep native windowState persistence and fix HarmonyOS maximize timing."""
    if "__agWindowPatchV2" in code:
        raise ValueError("dist/utils.js is already patched with __agWindowPatchV2")

    opts_target = (
        "    const windowOptions = {\n"
        "        ...(initialWindowState.x !== undefined && initialWindowState.y !== undefined\n"
        "            ? { x: initialWindowState.x, y: initialWindowState.y }\n"
        "            : {}),\n"
        "        width: initialWindowState.width,\n"
        "        height: initialWindowState.height,\n"
        "        ...(initialWindowState.isFullScreen ? { fullscreen: true } : {}),\n"
        "        ...(options?.inactive ? { show: false } : {}),\n"
        "        minWidth: windowState_1.MIN_WINDOW_WIDTH,\n"
        "        minHeight: windowState_1.MIN_WINDOW_HEIGHT,\n"
        "        title: 'Antigravity',\n"
        "        icon: getAppIconPath(),\n"
        "        // eslint-disable-next-line no-restricted-syntax -- Hub windows draw custom caption controls on Windows/Linux and use native traffic lights on macOS\n"
        "        titleBarStyle: 'default',\n"
        "        titleBarOverlay: false,\n"
        "        backgroundColor,\n"
        "        ...(inactive ? { show: false } : {}),"
    )
    opts_replacement = (
        "    const __agWindowPatchV2 = true;\n"
        "    void __agWindowPatchV2;\n"
        "    let __agInitBounds = {\n"
        "        x: initialWindowState.x,\n"
        "        y: initialWindowState.y,\n"
        "        width: initialWindowState.width,\n"
        "        height: initialWindowState.height,\n"
        "    };\n"
        "    if (initialWindowState.isMaximized && !initialWindowState.isFullScreen) {\n"
        "        try {\n"
        "            const disp = (initialWindowState.x !== undefined && initialWindowState.y !== undefined && electron_1.screen?.getDisplayMatching)\n"
        "                ? electron_1.screen.getDisplayMatching({ x: initialWindowState.x, y: initialWindowState.y, width: initialWindowState.width, height: initialWindowState.height })\n"
        "                : electron_1.screen?.getPrimaryDisplay?.();\n"
        "            const wa = disp?.workArea || electron_1.screen?.getPrimaryDisplay?.()?.workArea;\n"
        "            if (wa && wa.width >= windowState_1.MIN_WINDOW_WIDTH && wa.height >= windowState_1.MIN_WINDOW_HEIGHT) {\n"
        "                __agInitBounds = { x: Math.round(wa.x), y: Math.round(wa.y), width: Math.round(wa.width), height: Math.round(wa.height) };\n"
        "            }\n"
        "        } catch {}\n"
        "    }\n"
        "    const windowOptions = {\n"
        "        ...(__agInitBounds.x !== undefined && __agInitBounds.y !== undefined\n"
        "            ? { x: __agInitBounds.x, y: __agInitBounds.y }\n"
        "            : {}),\n"
        "        width: __agInitBounds.width,\n"
        "        height: __agInitBounds.height,\n"
        "        ...(initialWindowState.isFullScreen ? { fullscreen: true } : {}),\n"
        "        ...(options?.inactive ? { show: false } : {}),\n"
        "        minWidth: windowState_1.MIN_WINDOW_WIDTH,\n"
        "        minHeight: windowState_1.MIN_WINDOW_HEIGHT,\n"
        "        title: 'ArkGravity',\n"
        "        icon: getAppIconPath(),\n"
        "        // eslint-disable-next-line no-restricted-syntax -- Hub windows draw custom caption controls on Windows/Linux and use native traffic lights on macOS\n"
        "        titleBarStyle: 'default',\n"
        "        titleBarOverlay: false,\n"
        "        autoHideMenuBar: false,\n"
        "        backgroundColor: '#0B0E14',\n"
        "        ...(inactive ? { show: false } : {}),"
    )
    if code.count(opts_target) != 1:
        raise ValueError("Expected windowOptions target not found uniquely in dist/utils.js")
    code = code.replace(opts_target, opts_replacement, 1)

    show_target = (
        "    if (initialWindowState.isFullScreen) {\n"
        "        if (!win.isFullScreen?.()) {\n"
        "            win.setFullScreen?.(true);\n"
        "        }\n"
        "        syncHubViewBounds?.();\n"
        "    }\n"
        "    else if (initialWindowState.isMaximized) {\n"
        "        win.maximize?.();\n"
        "        syncHubViewBounds?.();\n"
        "    }\n"
        "    if (options?.inactive) {\n"
        "        win.showInactive?.();\n"
        "    }\n"
        "    if (options?.persistBounds !== false) {\n"
        "        (0, windowState_1.trackWindowState)(win, initialWindowState);\n"
        "    }"
    )
    show_replacement = (
        "    const forceArkTitle = () => {\n"
        "        if (!win.isDestroyed?.()) {\n"
        "            try { win.setTitle?.(''); } catch {}\n"
        "            win.setTitle?.('ArkGravity');\n"
        "        }\n"
        "    };\n"
        "    win.setAutoHideMenuBar?.(false);\n"
        "    win.setMenuBarVisibility?.(false);\n"
        "    win.once?.('show', () => {\n"
        "        if (!win.isDestroyed?.()) {\n"
        "            win.setAutoHideMenuBar?.(false);\n"
        "            win.setMenuBarVisibility?.(false);\n"
        "            forceArkTitle();\n"
        "        }\n"
        "    });\n"
        "    win.once?.('ready-to-show', forceArkTitle);\n"
        "    getHubWebContents(win)?.once?.('did-finish-load', forceArkTitle);\n"
        "    const __agTitleTimer = setTimeout(forceArkTitle, 350);\n"
        "    win.once?.('closed', () => clearTimeout(__agTitleTimer));\n"
        "    if (initialWindowState.isFullScreen) {\n"
        "        if (!win.isFullScreen?.()) {\n"
        "            win.setFullScreen?.(true);\n"
        "        }\n"
        "        syncHubViewBounds?.();\n"
        "        if (options?.inactive) {\n"
        "            win.showInactive?.();\n"
        "        }\n"
        "        if (options?.persistBounds !== false) {\n"
        "            (0, windowState_1.trackWindowState)(win, initialWindowState);\n"
        "        }\n"
        "    }\n"
        "    else if (initialWindowState.isMaximized) {\n"
        "        let __agTrackerAttached = false;\n"
        "        let __agTrackerTimer = 0;\n"
        "        const attachTrackerOnce = () => {\n"
        "            if (__agTrackerAttached) return;\n"
        "            __agTrackerAttached = true;\n"
        "            if (__agTrackerTimer) {\n"
        "                clearTimeout(__agTrackerTimer);\n"
        "                __agTrackerTimer = 0;\n"
        "            }\n"
        "            if (!win.isDestroyed?.()) {\n"
        "                (0, windowState_1.trackWindowState)(win, initialWindowState);\n"
        "            }\n"
        "        };\n"
        "        const ensureMaximizedOnce = () => {\n"
        "            if (!win.isDestroyed?.() && !win.isMaximized?.()) {\n"
        "                win.maximize?.();\n"
        "                syncHubViewBounds?.();\n"
        "            }\n"
        "        };\n"
        "        win.maximize?.();\n"
        "        syncHubViewBounds?.();\n"
        "        win.once?.('show', ensureMaximizedOnce);\n"
        "        win.once?.('ready-to-show', ensureMaximizedOnce);\n"
        "        if (options?.inactive) {\n"
        "            win.showInactive?.();\n"
        "        }\n"
        "        if (options?.persistBounds !== false) {\n"
        "            win.once?.('maximize', attachTrackerOnce);\n"
        "            __agTrackerTimer = setTimeout(attachTrackerOnce, 600);\n"
        "            win.once?.('closed', () => {\n"
        "                if (__agTrackerTimer) {\n"
        "                    clearTimeout(__agTrackerTimer);\n"
        "                    __agTrackerTimer = 0;\n"
        "                }\n"
        "            });\n"
        "        }\n"
        "    }\n"
        "    else {\n"
        "        if (options?.inactive) {\n"
        "            win.showInactive?.();\n"
        "        }\n"
        "        if (options?.persistBounds !== false) {\n"
        "            (0, windowState_1.trackWindowState)(win, initialWindowState);\n"
        "        }\n"
        "    }"
    )
    if code.count(show_target) != 1:
        raise ValueError("Expected maximize/show target not found uniquely in dist/utils.js")
    code = code.replace(show_target, show_replacement, 1)

    title_lock_old = "if (!win.isDestroyed?.() && win.getTitle?.() !== 'Antigravity') win.setTitle('Antigravity');"
    title_lock_new = "if (!win.isDestroyed?.() && win.getTitle?.() !== 'ArkGravity') win.setTitle('ArkGravity');"
    if code.count(title_lock_old) != 1:
        raise ValueError("Expected title lock anchor not found uniquely in dist/utils.js")
    code = code.replace(title_lock_old, title_lock_new, 1)

    set_title_old = "win.setTitle('Antigravity');"
    if code.count(set_title_old) != 1:
        raise ValueError("Expected win.setTitle('Antigravity') anchor not found uniquely in dist/utils.js")
    code = code.replace(set_title_old, "win.setTitle('ArkGravity');", 1)

    err_box_old = "electron_1.dialog.showErrorBox('Antigravity', "
    if code.count(err_box_old) != 3:
        raise ValueError(f"Expected 3 showErrorBox('Antigravity', ...) anchors in dist/utils.js, found {code.count(err_box_old)}")
    code = code.replace(err_box_old, "electron_1.dialog.showErrorBox('ArkGravity', ")
    return code


def patch_tool_env_js(code: str) -> str:
    """Inject --jitless safely into tool-env.cjs NODE_OPTIONS (idempotent)."""
    marker = "/*__agToolEnvPatchV1*/"
    if marker in code:
        return code
    target = "NODE_OPTIONS:['--require='+JSON.stringify(path.join(__dirname,'ag-node.cjs')),env.NODE_OPTIONS].filter(Boolean).join(' '),"
    replacement = (
        "NODE_OPTIONS:[/*__agToolEnvPatchV1*/'--jitless',"
        "'--require='+JSON.stringify(path.join(__dirname,'ag-node.cjs')),env.NODE_OPTIONS]"
        ".filter(Boolean).join(' ').split(/\\s+/).filter((v,i,a)=>v&&a.indexOf(v)===i).join(' '),"
    )
    if code.count(target) != 1:
        raise ValueError("Expected NODE_OPTIONS anchor not found uniquely in tool-env.cjs")
    return code.replace(target, replacement, 1)


def patch_paths_js(code: str) -> str:
    """Switch app data dir name cleanly to official Stable channel 'antigravity'."""
    marker = "/*__agStableChannelV1*/"
    if marker in code:
        return code
    target = (
        "function getAppDataDirName() {\n"
        "    if (!electron_1.app.isPackaged) {\n"
        "        return 'antigravity-dev';\n"
        "    }\n"
        "    return electron_1.app.getName().toLowerCase().replace(/\\s+/g, '');\n"
        "}"
    )
    replacement = (
        "function getAppDataDirName() {\n"
        "    /*__agStableChannelV1*/\n"
        "    return 'antigravity';\n"
        "}"
    )
    if code.count(target) != 1:
        raise ValueError("Expected getAppDataDirName anchor not found uniquely in dist/paths.js")
    return code.replace(target, replacement, 1)


def patch_harmony_cjs(code: str) -> str:
    """Atomically migrate ~/.gemini/antigravity-dev to ~/.gemini/antigravity once on boot."""
    marker = "/*__agStableChannelMigrateV1*/"
    if marker in code:
        return code
    target = "  process.chdir(home)\n  require('./dist/main.js')"
    replacement = (
        "  process.chdir(home)\n"
        "  /*__agGpu120HzV1*/\n"
        "  try {\n"
        "    for (const sw of ['enable-gpu-rasterization','enable-oop-rasterization','enable-zero-copy','enable-accelerated-2d-canvas','enable-accelerated-video-decode','ignore-gpu-blocklist','enable-smooth-scrolling']) {\n"
        "      try { app.commandLine.appendSwitch(sw) } catch {}\n"
        "    }\n"
        "  } catch {}\n"
        "  /*__agStableChannelMigrateV1*/\n"
        "  try {\n"
        "    const geminiDir=path.join(home,'.gemini')\n"
        "    const devDir=path.join(geminiDir,'antigravity-dev')\n"
        "    const stableDir=path.join(geminiDir,'antigravity')\n"
        "    if(fs.existsSync(devDir)&&!fs.existsSync(stableDir)){\n"
        "      fs.renameSync(devDir,stableDir)\n"
        "    }\n"
        "  } catch {}\n"
        "  require('./dist/main.js')"
    )
    if code.count(target) != 1:
        raise ValueError("Expected main.js require anchor not found uniquely in harmony.cjs")
    code = code.replace(target, replacement, 1)
    log_old = "console.error('[Antigravity HMPC]',message)"
    if code.count(log_old) != 1:
        raise ValueError("Expected log anchor not found uniquely in harmony.cjs")
    code = code.replace(log_old, "console.error('[ArkGravity HMPC]',message)", 1)
    dlg_old = "dialog.showErrorBox('Antigravity 启动失败',message)"
    if code.count(dlg_old) != 1:
        raise ValueError("Expected error dialog anchor not found uniquely in harmony.cjs")
    code = code.replace(dlg_old, "dialog.showErrorBox('ArkGravity 启动失败',message)", 1)
    return code


def export_assets(
    out_dir: str,
    index_html_path: str | None = None,
    utils_js_path: str | None = None,
    tool_env_js_path: str | None = None,
    paths_js_path: str | None = None,
    harmony_cjs_path: str | None = None,
    studio_src_dir: str | None = None,
) -> dict:
    """Export ag-claude-studio.css/js (plus optional patched index.html, utils.js, tool-env.cjs, paths.js, harmony.cjs)."""
    os.makedirs(out_dir, exist_ok=True)
    studio_css, studio_js = build_studio_assets(studio_src_dir)
    css_path = os.path.join(out_dir, STUDIO_CSS_NAME)
    js_path = os.path.join(out_dir, STUDIO_JS_NAME)
    with open(css_path, "w", encoding="utf-8") as cf:
        cf.write(studio_css)
    with open(js_path, "w", encoding="utf-8") as jf:
        jf.write(studio_js)
    result = {
        "css_path": css_path,
        "js_path": js_path,
        "css_size": len(studio_css.encode("utf-8")),
        "js_size": len(studio_js.encode("utf-8")),
    }
    if index_html_path:
        with open(index_html_path, "r", encoding="utf-8") as rf:
            patched_html = patch_html(rf.read())
        out_html_path = os.path.join(out_dir, "index.html")
        with open(out_html_path, "w", encoding="utf-8") as wf:
            wf.write(patched_html)
        result["index_html_path"] = out_html_path
        result["index_html_size"] = len(patched_html.encode("utf-8"))
    if utils_js_path:
        with open(utils_js_path, "r", encoding="utf-8") as uf:
            patched_utils = patch_electron_utils_js(uf.read())
        out_utils_path = os.path.join(out_dir, "utils.js")
        with open(out_utils_path, "w", encoding="utf-8") as owf:
            owf.write(patched_utils)
        result["utils_js_path"] = out_utils_path
        result["utils_js_size"] = len(patched_utils.encode("utf-8"))
    if tool_env_js_path:
        with open(tool_env_js_path, "r", encoding="utf-8") as tf:
            patched_tool_env = patch_tool_env_js(tf.read())
        out_tool_env_path = os.path.join(out_dir, "tool-env.cjs")
        with open(out_tool_env_path, "w", encoding="utf-8") as otf:
            otf.write(patched_tool_env)
        result["tool_env_js_path"] = out_tool_env_path
        result["tool_env_js_size"] = len(patched_tool_env.encode("utf-8"))
    if paths_js_path:
        with open(paths_js_path, "r", encoding="utf-8") as pf:
            patched_paths = patch_paths_js(pf.read())
        out_paths_path = os.path.join(out_dir, "paths.js")
        with open(out_paths_path, "w", encoding="utf-8") as opf:
            opf.write(patched_paths)
        result["paths_js_path"] = out_paths_path
        result["paths_js_size"] = len(patched_paths.encode("utf-8"))
    if harmony_cjs_path:
        with open(harmony_cjs_path, "r", encoding="utf-8") as hf:
            patched_harmony = patch_harmony_cjs(hf.read())
        out_harmony_path = os.path.join(out_dir, "harmony.cjs")
        with open(out_harmony_path, "w", encoding="utf-8") as ohf:
            ohf.write(patched_harmony)
        result["harmony_cjs_path"] = out_harmony_path
        result["harmony_cjs_size"] = len(patched_harmony.encode("utf-8"))
    return result


def main(argv: list[str]) -> int:
    if len(argv) >= 3 and argv[1] == "--export-dir":
        out_dir = os.path.abspath(argv[2])
        index_html_path = os.path.abspath(argv[3]) if len(argv) >= 4 else None
        utils_js_path = os.path.abspath(argv[4]) if len(argv) >= 5 else None
        tool_env_js_path = os.path.abspath(argv[5]) if len(argv) >= 6 else None
        paths_js_path = os.path.abspath(argv[6]) if len(argv) >= 7 else None
        harmony_cjs_path = os.path.abspath(argv[7]) if len(argv) >= 8 else None
        exported = export_assets(
            out_dir,
            index_html_path,
            utils_js_path,
            tool_env_js_path,
            paths_js_path,
            harmony_cjs_path,
        )
        print(_to_json(exported))
        return 0

    if len(argv) != 2:
        print("Usage: python3 patch_full.py <input.hap>", file=sys.stderr)
        print("   or: python3 patch_full.py --export-dir <out_dir> [index.html]", file=sys.stderr)
        return 2

    input_hap = os.path.abspath(argv[1])
    stem, ext = os.path.splitext(input_hap)
    if not ext:
        ext = ".hap"
    output_hap = f"{stem}_full_patched{ext}"

    result = patch_hap(input_hap, output_hap)
    print(f"Patched {result['hub_name']} (compress_type={result['hub_compress_type']})")
    print(f"Injected CSS: {result['studio_css_size']} bytes, JS: {result['studio_js_size']} bytes")
    print(f"hub.zip size: {result['hub_orig_size']} -> {result['hub_new_size']} bytes")
    print(f"Total entries preserved: {result['entry_count']}")
    print(f"Output: {result['output_hap']}")
    print("Note: Repacked .hap drops the original signature block; re-sign before installing.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
