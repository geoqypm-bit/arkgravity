#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC="$SCRIPT_DIR/native/ark-cua.c"
OUT="$SCRIPT_DIR/native/ark-cua.bin"
NAPI_SRC="$SCRIPT_DIR/native/ark-cua-napi.c"
NAPI_OUT="$SCRIPT_DIR/native/ark_cua_napi.node"

if [[ ! -f "$SRC" ]]; then
  echo "Error: source file not found: $SRC" >&2
  exit 1
fi

CC_BIN=""
for candidate in \
  "${CC:-}" \
  "$(command -v clang 2>/dev/null || true)" \
  "$(command -v gcc 2>/dev/null || true)" \
  "$HOME/.devbox/toolchains/clang/bin/clang" \
  "/data/service/hnp/bin/clang" \
  "/data/app/bin/clang"
do
  if [[ -n "$candidate" && -x "$candidate" ]]; then
    CC_BIN="$candidate"
    break
  fi
done

if [[ -z "$CC_BIN" ]]; then
  echo "Error: clang/gcc compiler not found. Run this script in HiShell or after installing C/C++ in DevBox." >&2
  exit 1
fi

echo "Compiling $SRC -> $OUT using $CC_BIN ..."
"$CC_BIN" -O2 -Wall -Wextra -fPIE -pie -o "$OUT" "$SRC" -ldl -lm
chmod 755 "$OUT"

SIZE=$(wc -c < "$OUT" | tr -d ' ')
echo "Built $OUT ($SIZE bytes)"

# Verify ELF magic and ARM64 machine type (EM_AARCH64 = 183 = 0x00b7 LE)
node -e '
const fs = require("fs");
const b = fs.readFileSync(process.argv[1]);
if (b.length < 64 || b[0] !== 0x7f || b[1] !== 0x45 || b[2] !== 0x4c || b[3] !== 0x46) {
  throw new Error("Output is not a valid ELF binary");
}
const eiClass = b[4];
const eMachine = b.readUInt16LE(18);
if (eiClass !== 2 || eMachine !== 183) {
  throw new Error(`Expected ELF64 AArch64 (class=2, machine=183), got class=${eiClass}, machine=${eMachine}`);
}
console.log("PASS: verified ELF64 AArch64 executable (" + b.length + " bytes)");
' "$OUT"

if [[ -f "$NAPI_SRC" ]]; then
  echo "Compiling $NAPI_SRC -> $NAPI_OUT using $CC_BIN ..."
  "$CC_BIN" -O2 -Wall -Wextra -fPIC -shared -Wl,--allow-shlib-undefined -o "$NAPI_OUT" "$NAPI_SRC" -ldl -lm
  chmod 755 "$NAPI_OUT"
  NAPI_SIZE=$(wc -c < "$NAPI_OUT" | tr -d ' ')
  echo "Built $NAPI_OUT ($NAPI_SIZE bytes)"
  node -e '
const fs = require("fs");
const b = fs.readFileSync(process.argv[1]);
if (b.length < 64 || b[0] !== 0x7f || b[1] !== 0x45 || b[2] !== 0x4c || b[3] !== 0x46) {
  throw new Error("N-API output is not a valid ELF binary");
}
const eiClass = b[4];
const eMachine = b.readUInt16LE(18);
if (eiClass !== 2 || eMachine !== 183) {
  throw new Error(`Expected ELF64 AArch64 shared object (class=2, machine=183), got class=${eiClass}, machine=${eMachine}`);
}
console.log("PASS: verified ELF64 AArch64 N-API addon (" + b.length + " bytes)");
' "$NAPI_OUT"
fi
