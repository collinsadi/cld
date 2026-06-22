#!/usr/bin/env bash
# install.sh — installs cld to ~/.local/bin

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST_DIR="$HOME/.local/bin"
DEST="$DEST_DIR/cld"

mkdir -p "$DEST_DIR"

# Copy and make executable
cp "$SCRIPT_DIR/cld.py" "$DEST"
chmod +x "$DEST"

echo "✓ cld installed to $DEST"

# Check if ~/.local/bin is on PATH
if ! echo "$PATH" | grep -q "$DEST_DIR"; then
  echo ""
  echo "  ⚠️  $DEST_DIR is not on your PATH."
  echo "  Add this line to your ~/.bashrc or ~/.zshrc:"
  echo ""
  echo '      export PATH="$HOME/.local/bin:$PATH"'
  echo ""
  echo "  Then run: source ~/.bashrc  (or ~/.zshrc)"
else
  echo "  $DEST_DIR is already on your PATH — you're good to go."
fi

echo ""
echo "Try it: cld auth --help"