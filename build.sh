#!/usr/bin/env bash
# 重新生成两份 PDF（完整截图版 + 一人一页版）
set -euo pipefail
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"
CHROME="${CHROME:-google-chrome}"

DETAILED="街头霸王6-全角色出招表.pdf"
ONEPAGE="街头霸王6-全角色出招表-一人一页.pdf"

command -v "$PYTHON" >/dev/null 2>&1 || { echo "未找到 python3"; exit 1; }
command -v "$CHROME" >/dev/null 2>&1 || { echo "未找到 google-chrome"; exit 1; }
"$PYTHON" -c "import PIL" >/dev/null 2>&1 || { echo "缺少 Pillow：pip install pillow"; exit 1; }

uri() {
  "$PYTHON" -c 'import pathlib,sys; print(pathlib.Path(sys.argv[1]).resolve().as_uri())' "$1"
}

cleanup() {
  rm -f sf6-movelist.html sf6-movelist-1p.html
  rm -rf thumbs
}
trap cleanup EXIT

echo "[1/4] 生成完整截图版 HTML"
"$PYTHON" generate.py

echo "[2/4] 生成一人一页版 HTML（并补齐演示小图）"
"$PYTHON" generate_compact.py

echo "[3/4] 逐页适配字号"
"$PYTHON" autofit.py

echo "[4/4] 导出 PDF"
"$CHROME" --headless=new --disable-gpu --no-sandbox \
  --allow-file-access-from-files --hide-scrollbars \
  --no-pdf-header-footer --virtual-time-budget=30000 \
  --print-to-pdf="$DETAILED" "$(uri sf6-movelist.html)"

"$CHROME" --headless=new --disable-gpu --no-sandbox \
  --allow-file-access-from-files --hide-scrollbars \
  --no-pdf-header-footer --virtual-time-budget=30000 \
  --print-to-pdf="$ONEPAGE" "$(uri sf6-movelist-1p.html)"

echo
if command -v pdfinfo >/dev/null 2>&1; then
  echo "完成："
  echo "  $DETAILED  ($(pdfinfo "$DETAILED" | awk '/Pages/{print $2}') 页)"
  echo "  $ONEPAGE  ($(pdfinfo "$ONEPAGE" | awk '/Pages/{print $2}') 页)"
else
  echo "完成：$DETAILED / $ONEPAGE"
fi
