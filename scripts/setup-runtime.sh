#!/usr/bin/env bash
set -euo pipefail

# Helper script to fetch official Windows x64 node.exe and workbuddy2api-hub's generate.cjs
# into ./runtime/. Does NOT download or redistribute Tencent proprietary Turing SDK binaries.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
RUNTIME_DIR="${ROOT_DIR}/runtime"
NODE_VERSION="${NODE_VERSION:-v22.14.0}"
USE_CHINA_MIRROR="${USE_CHINA_MIRROR:-0}"

if [[ "${1:-}" == "--china" ]]; then
  USE_CHINA_MIRROR=1
fi

mkdir -p "${RUNTIME_DIR}/turing-sdk"

echo "[1/2] Downloading official Windows x64 node.exe (${NODE_VERSION})..."
if [[ "${USE_CHINA_MIRROR}" == "1" ]]; then
  NODE_URL="https://npmmirror.com/mirrors/node/${NODE_VERSION}/win-x64/node.exe"
else
  NODE_URL="https://nodejs.org/dist/${NODE_VERSION}/win-x64/node.exe"
fi
curl -fSL "${NODE_URL}" -o "${RUNTIME_DIR}/node.exe"

echo "[2/2] Downloading official scripts/device-token/generate.cjs from workbuddy2api-hub..."
curl -fSL "https://raw.githubusercontent.com/niyouqianma/workbuddy2api-hub/main/scripts/device-token/generate.cjs" \
  -o "${RUNTIME_DIR}/generate.cjs"

echo ""
echo "Done! Next step:"
echo "Copy your locally installed official WorkBuddy CN desktop SDK directory:"
echo "  <WorkBuddyDir>\\versions\\5.13.2\\resources\\app.asar.unpacked\\native\\turing-sdk\\*"
echo "into:"
echo "  ${RUNTIME_DIR}/turing-sdk/"
echo ""
echo "Then verify runtime/turing-sdk/build/Release/turing-sdk-variant.json contains {\"variant\":\"domestic\"}."
