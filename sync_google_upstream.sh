#!/usr/bin/env bash
set -euo pipefail

# Direct Google official Linux ARM64 release sync for Antigravity-ohos-orbit.
# Run in HiShell (requires: patchelf, node, python3, tar, and ar/dpkg-deb for .deb inputs).
#
# Usage:
#   ./sync_google_upstream.sh <base_ohos.hap> <google_antigravity_arm64.tar.gz|.deb> <version_name> <version_code> [output.hap]

if [[ $# -lt 4 ]]; then
  echo "Usage: $0 <base_ohos.hap> <google_linux_arm64.tar.gz|.deb> <version_name> <version_code> [output.hap]"
  exit 2
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BASE_HAP="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
UPSTREAM_PKG="$(cd "$(dirname "$2")" && pwd)/$(basename "$2")"
VERSION_NAME="$3"
VERSION_CODE="$4"
OUTPUT_HAP="${5:-${SCRIPT_DIR}/Antigravity_${VERSION_NAME}_ohos_orbit.hap}"

for cmd in patchelf node python3 tar; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "Error: missing required command '$cmd'. Install it in HiShell (e.g. via HarmonyBrew)." >&2
    exit 1
  fi
done

export NODE_OPTIONS="${NODE_OPTIONS:---jitless}"
export AG_PLUS_REPO="${AG_PLUS_REPO:-geoqypm-bit/antigravity-ohos-orbit}"
export AG_PLUS_VERSION="$VERSION_NAME"

WORK="$(mktemp -d "${TMPDIR:-/tmp}/ag-upstream-sync.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT
EXTRACT_DIR="$WORK/upstream"
BUILD_DIR="$WORK/build"
mkdir -p "$EXTRACT_DIR" "$BUILD_DIR"

echo "[1/5] Extracting Google upstream package: $UPSTREAM_PKG ..."
case "$UPSTREAM_PKG" in
  *.tar.gz|*.tgz)
    tar -xzf "$UPSTREAM_PKG" -C "$EXTRACT_DIR"
    ;;
  *.deb)
    if command -v dpkg-deb >/dev/null 2>&1; then
      dpkg-deb -x "$UPSTREAM_PKG" "$EXTRACT_DIR"
    elif command -v ar >/dev/null 2>&1; then
      (cd "$WORK" && ar x "$UPSTREAM_PKG" && tar -xf data.tar.* -C "$EXTRACT_DIR")
    else
      echo "Error: .deb extraction requires dpkg-deb or ar." >&2
      exit 1
    fi
    ;;
  *)
    echo "Error: unsupported archive format (expected .tar.gz, .tgz, or .deb)." >&2
    exit 1
    ;;
esac

LS_SRC="$(find "$EXTRACT_DIR" -type f \( -name "language_server" -o -name "language_server_linux_arm*" \) | head -n 1 || true)"
HUB_SRC="$(find "$EXTRACT_DIR" -type f -name "hub.zip" | head -n 1 || true)"
if [[ -z "$LS_SRC" || -z "$HUB_SRC" ]]; then
  echo "Error: could not locate language_server and hub.zip inside $UPSTREAM_PKG" >&2
  echo "  found language_server: ${LS_SRC:-none}" >&2
  echo "  found hub.zip:         ${HUB_SRC:-none}" >&2
  exit 1
fi

echo "[2/5] Relocating ELF interpreter and glibc NEEDED entries via patchelf ..."
PATCHED_LS="$WORK/agy.bin"
cp "$LS_SRC" "$PATCHED_LS"
chmod 755 "$PATCHED_LS"
patchelf --set-interpreter /data/storage/el1/bundle/libs/arm64/agloader.bin "$PATCHED_LS"
patchelf \
  --replace-needed libresolv.so.2 libagres.so \
  --replace-needed libpthread.so.0 libagpth.so \
  --replace-needed libm.so.6 libagm.so \
  --replace-needed libdl.so.2 libagdl.so \
  --replace-needed librt.so.1 libagrt.so \
  --replace-needed libc.so.6 libagc.so \
  --replace-needed ld-linux-aarch64.so.1 agloader.bin \
  "$PATCHED_LS"

echo "[3/5] Extracting base JS assets and new upstream index.html ..."
node "$SCRIPT_DIR/repack_hap.js" --input "$BASE_HAP" --extract-index \
  "$BUILD_DIR/base_index.html" "$BUILD_DIR/orig_utils.js" "$BUILD_DIR/orig_tool_env.cjs" \
  "$BUILD_DIR/orig_paths.js" "$BUILD_DIR/orig_harmony.cjs"

node -e '
const fs = require("fs");
const zlib = require("zlib");
const hub = fs.readFileSync(process.argv[1]);
let eocd = -1;
for (let i = hub.length - 22; i >= Math.max(0, hub.length - 65557); i--) {
  if (hub.readUInt32LE(i) === 0x06054b50) { eocd = i; break; }
}
if (eocd < 0) throw new Error("EOCD missing in upstream hub.zip");
const total = hub.readUInt16LE(eocd + 10);
let off = hub.readUInt32LE(eocd + 16);
for (let i = 0; i < total; i++) {
  const method = hub.readUInt16LE(off + 10);
  const compSize = hub.readUInt32LE(off + 20);
  const nameLen = hub.readUInt16LE(off + 28);
  const extraLen = hub.readUInt16LE(off + 30);
  const commentLen = hub.readUInt16LE(off + 32);
  const lfhOff = hub.readUInt32LE(off + 42);
  const name = hub.subarray(off + 46, off + 46 + nameLen).toString("utf8");
  if (name === "index.html") {
    const dataOff = lfhOff + 30 + hub.readUInt16LE(lfhOff + 26) + hub.readUInt16LE(lfhOff + 28);
    const raw = hub.subarray(dataOff, dataOff + compSize);
    fs.writeFileSync(process.argv[2], method === 0 ? raw : zlib.inflateRawSync(raw));
    process.exit(0);
  }
  off += 46 + nameLen + extraLen + commentLen;
}
throw new Error("index.html not found in upstream hub.zip");
' "$HUB_SRC" "$BUILD_DIR/upstream_index.html"

echo "[4/5] Applying Antigravity-ohos-orbit patches and checking syntax ..."
python3 -B "$SCRIPT_DIR/patch_full.py" --export-dir "$BUILD_DIR" \
  "$BUILD_DIR/upstream_index.html" "$BUILD_DIR/orig_utils.js" "$BUILD_DIR/orig_tool_env.cjs" \
  "$BUILD_DIR/orig_paths.js" "$BUILD_DIR/orig_harmony.cjs"

node --check "$BUILD_DIR/utils.js"
node --check "$BUILD_DIR/tool-env.cjs"
node --check "$BUILD_DIR/paths.js"
node --check "$BUILD_DIR/harmony.cjs"
node --check "$BUILD_DIR/ag-claude-studio.js"

echo "[5/5] Repacking $OUTPUT_HAP ..."
node "$SCRIPT_DIR/repack_hap.js" \
  --input "$BASE_HAP" \
  --output "$OUTPUT_HAP" \
  --assets-dir "$BUILD_DIR" \
  --replace-hub "$HUB_SRC" \
  --replace-ls "$PATCHED_LS" \
  --version-name "$VERSION_NAME" \
  --version-code "$VERSION_CODE"

echo "Done: $OUTPUT_HAP"
echo "Note: Re-sign before installing on HarmonyOS PC."
