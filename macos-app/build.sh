#!/bin/bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

APP_NAME="RollSync"
VENV_DIR=".venv"

echo "=== $APP_NAME macOS Build ==="
echo ""

# ---- Python check (prefer Homebrew Python 3.10+ for modern Tcl/Tk) ----
PYTHON=""
for candidate in \
    /opt/homebrew/bin/python3.12 \
    /opt/homebrew/bin/python3.13 \
    /opt/homebrew/bin/python3.11 \
    /opt/homebrew/bin/python3.10 \
    /usr/local/bin/python3.12 \
    /usr/local/bin/python3.11 \
    /usr/local/bin/python3.10 \
    python3.12 python3.11 python3.10; do
    if command -v "$candidate" &>/dev/null; then
        PYTHON="$candidate"
        break
    fi
done

if [ -z "$PYTHON" ]; then
    echo "ERROR: Python 3.10+ not found. The system Python 3.9 ships Tk 8.5"
    echo "which crashes on modern macOS. Install via:"
    echo "  brew install python@3.12 python-tk@3.12"
    exit 1
fi

echo "Using Python: $($PYTHON --version)"

# ---- Virtual environment ----
if [ ! -d "$VENV_DIR" ]; then
    echo "Creating virtual environment…"
    "$PYTHON" -m venv "$VENV_DIR"
fi

source "$VENV_DIR/bin/activate"
pip install --upgrade pip -q
pip install -r requirements.txt -q

echo "Dependencies installed."
echo ""

# ---- Clean previous build ----
rm -rf build dist

# ---- Build .app via PyInstaller ----
echo "Building $APP_NAME.app…"
pyinstaller "$APP_NAME.spec" --noconfirm --clean 2>&1 | tail -5

if [ ! -d "dist/$APP_NAME.app" ]; then
    echo "ERROR: Build failed — dist/$APP_NAME.app not found."
    exit 1
fi

echo ""
echo "✓ $APP_NAME.app created at: dist/$APP_NAME.app"

# ---- Create DMG ----
if command -v hdiutil &>/dev/null; then
    echo ""
    echo "Creating DMG…"
    DMG_PATH="dist/$APP_NAME.dmg"
    rm -f "$DMG_PATH"

    # Create a temporary directory with the .app and a symlink to /Applications
    DMG_STAGING="dist/dmg-staging"
    rm -rf "$DMG_STAGING"
    mkdir -p "$DMG_STAGING"
    cp -R "dist/$APP_NAME.app" "$DMG_STAGING/"
    ln -s /Applications "$DMG_STAGING/Applications"

    hdiutil create \
        -volname "$APP_NAME" \
        -srcfolder "$DMG_STAGING" \
        -ov \
        -format UDZO \
        "$DMG_PATH" \
        -quiet

    rm -rf "$DMG_STAGING"
    echo "✓ DMG created at: $DMG_PATH"
fi

echo ""
echo "=== Build complete ==="
echo ""
echo "To install:"
echo "  1. Open dist/$APP_NAME.dmg"
echo "  2. Drag $APP_NAME.app to Applications"
echo "  3. Make sure exiftool is installed: brew install exiftool"
