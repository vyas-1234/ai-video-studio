#!/usr/bin/env bash
set -euo pipefail

SOURCE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_DIR="$HOME/.gemini/config/plugins/ai-video-studio"

if [[ ! -f "$SOURCE_DIR/plugin.json" ]]; then
  echo "Error: plugin.json not found in $SOURCE_DIR" >&2
  exit 1
fi

mkdir -p "$TARGET_DIR"
rm -rf "${TARGET_DIR:?}/"*

for item in plugin.json README.md install.ps1 install.sh assets rules skills; do
  if [[ -e "$SOURCE_DIR/$item" ]]; then
    cp -R "$SOURCE_DIR/$item" "$TARGET_DIR/$item"
  fi
done

echo ""
echo "AI Video Studio installed to: $TARGET_DIR"
echo "Restart or reload Antigravity if open, then try:"
echo '  "Make a 30-second vertical Reel explaining <my idea> using my voice"'
echo ""
