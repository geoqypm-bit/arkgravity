#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <input.hap> [output.hap] [--version-name VER] [--version-code CODE] [--bundle-name ID] [--minimal-perms] [--no-backup]"
  exit 2
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INPUT_HAP="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
shift

OUTPUT_HAP=""
VERSION_NAME="${AG_PLUS_VERSION:-2.43.1}"
VERSION_CODE="${AG_VERSION_CODE:-2043020}"
AUTO_BACKUP=1
EXTRA_ARGS=()

while [[ $# -gt 0 ]]; do
  case "$1" in
    --version-name)
      VERSION_NAME="$2"; shift 2 ;;
    --version-code)
      VERSION_CODE="$2"; shift 2 ;;
    --bundle-name)
      EXTRA_ARGS+=("--bundle-name" "$2"); shift 2 ;;
    --extra-perms)
      EXTRA_ARGS+=("--extra-perms"); shift ;;
    --minimal-perms)
      EXTRA_ARGS+=("--minimal-perms"); shift ;;
    --no-backup)
      AUTO_BACKUP=0; shift ;;
    --*)
      EXTRA_ARGS+=("$1"); shift ;;
    *)
      if [[ -z "$OUTPUT_HAP" ]]; then
        OUTPUT_HAP="$1"
      else
        EXTRA_ARGS+=("$1")
      fi
      shift ;;
  esac
done

if [[ -z "$OUTPUT_HAP" ]]; then
  stem="${INPUT_HAP%.hap}"
  OUTPUT_HAP="${stem}_arkgravity.hap"
fi

export NODE_OPTIONS="${NODE_OPTIONS:---jitless}"
export AG_PLUS_REPO="${AG_PLUS_REPO:-geoqypm-bit/arkgravity}"
export AG_PLUS_VERSION="$VERSION_NAME"

TMP_BUILD="$(mktemp -d "${TMPDIR:-/tmp}/arkgravity-build.XXXXXX")"
trap 'rm -rf "$TMP_BUILD"' EXIT

echo "[1/4] Extracting base files from $INPUT_HAP ..."
node "$SCRIPT_DIR/repack_hap.js" --input "$INPUT_HAP" --extract-index \
  "$TMP_BUILD/orig_index.html" "$TMP_BUILD/orig_utils.js" "$TMP_BUILD/orig_tool_env.cjs" \
  "$TMP_BUILD/orig_paths.js" "$TMP_BUILD/orig_harmony.cjs"

echo "[2/4] Generating patched assets (repo=$AG_PLUS_REPO, version=$VERSION_NAME) ..."
python3 -B "$SCRIPT_DIR/patch_full.py" --export-dir "$TMP_BUILD" \
  "$TMP_BUILD/orig_index.html" "$TMP_BUILD/orig_utils.js" "$TMP_BUILD/orig_tool_env.cjs" \
  "$TMP_BUILD/orig_paths.js" "$TMP_BUILD/orig_harmony.cjs"

echo "[3/4] Running syntax checks ..."
node --check "$TMP_BUILD/utils.js"
node --check "$TMP_BUILD/tool-env.cjs"
node --check "$TMP_BUILD/paths.js"
node --check "$TMP_BUILD/harmony.cjs"
node --check "$TMP_BUILD/ag-claude-studio.js"
node --check "$SCRIPT_DIR/ark-ohos-bridge.cjs"
node --check "$SCRIPT_DIR/ark-cua-mcp.cjs"
node -e '
const fs = require("fs");
const code = fs.readFileSync(process.argv[1], "utf8");
const expected = "getHubWebContents(win)?.once?.(\x27did-finish-load\x27, forceArkTitle)";
if (!code.includes(expected)) {
  throw new Error("utils.js missing safe getHubWebContents(win)?.once?.(\x27did-finish-load\x27, forceArkTitle)");
}
const start = code.indexOf("const __agWindowPatchV2");
const end = code.indexOf("const hubContents = getHubWebContents(win);", start);
if (start < 0 || end < 0) {
  throw new Error("utils.js missing expected __agWindowPatchV2 / hubContents markers");
}
const slice = code.slice(start, end);
if (/\bhubContents\b/.test(slice)) {
  throw new Error("utils.js references hubContents before declaration (TDZ risk)");
}
' "$TMP_BUILD/utils.js"
node -e '
const fs = require("fs");
const html = fs.readFileSync(process.argv[1], "utf8");
const m = html.match(/<script[^>]*ag-splash-script[^>]*>([\s\S]*?)<\/script>/);
if (!m) throw new Error("ag-splash-script not found");
fs.writeFileSync(process.argv[2], m[1]);
' "$TMP_BUILD/index.html" "$TMP_BUILD/splash.js"
node --check "$TMP_BUILD/splash.js"

if [[ "$AUTO_BACKUP" -eq 1 && -f "$OUTPUT_HAP" ]]; then
  OUT_DIR="$(dirname "$OUTPUT_HAP")"
  OUT_BASE="$(basename "$OUTPUT_HAP")"
  BACKUP_DIR="$OUT_DIR/Backup"
  BACKUP_TS="$(date +%Y%m%d_%H%M%S)"
  BACKUP_PATH="$BACKUP_DIR/${OUT_BASE%.hap}_backup_${BACKUP_TS}.hap"
  mkdir -p "$BACKUP_DIR"
  echo "[backup] Saving existing $OUTPUT_HAP -> $BACKUP_PATH ..."
  cp -f "$OUTPUT_HAP" "$BACKUP_PATH"
fi

echo "[4/4] Repacking $OUTPUT_HAP ..."
node "$SCRIPT_DIR/repack_hap.js" --input "$INPUT_HAP" --output "$OUTPUT_HAP" \
  --assets-dir "$TMP_BUILD" --version-name "$VERSION_NAME" --version-code "$VERSION_CODE" \
  "${EXTRA_ARGS[@]}"

echo "Done: $OUTPUT_HAP"
echo "Note: Repacked .hap drops the original signature block; re-sign before installing."
