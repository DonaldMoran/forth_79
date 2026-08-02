#!/bin/bash

# Forth-79 Installer for Linux
# Builds standalone binary with PyInstaller

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}Building Forth 79 application...${NC}"

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$(dirname "$SCRIPT_DIR")")"
cd "$PROJECT_ROOT"

# ---------------------------------------------------------------------------
# Generate application icon with ImageMagick
# ---------------------------------------------------------------------------
# Creates icon.ico (embedded by PyInstaller) and icon.png (for Linux .desktop).
# Produces a 256x256 master canvas, renders FORTH 79 themed text on a dark
# teal/navy gradient with a stack-of-blocks motif. Uses 'magick' (IMv7); falls
# back to legacy 'convert' if needed. Skips with a warning if IM is absent so
# the build can still proceed without an icon.

ICON_ICO="assets/icon.ico"
ICON_PNG="assets/icon.png"
ICON_MASTER_SIZE=256

if command -v magick >/dev/null 2>&1; then
    IM_CMD="magick"
elif command -v convert >/dev/null 2>&1; then
    IM_CMD="convert"
    echo -e "${YELLOW}Note: ImageMagick v6 'convert' detected; prefer 'magick' on v7.${NC}"
else
    IM_CMD=""
fi

if [ -z "$IM_CMD" ]; then
    echo -e "${YELLOW}Warning: ImageMagick not found. Skipping icon generation.${NC}"
    echo -e "${YELLOW}         Install with: sudo dnf install ImageMagick  (Fedora)${NC}"
    echo -e "${YELLOW}                      sudo apt install imagemagick (Debian/Ubuntu)${NC}"
else
    echo -e "${GREEN}Generating icon with ImageMagick ($IM_CMD)...${NC}"

    # Font search: prefer fixed/monospace fonts that suit a FORTH REPL feel,
    # fall back to the default if none are installed.
    FONT_CANDIDATES=(
        "DejaVu-Sans-Mono-Bold"
        "DejaVu-Sans-Bold"
        "Liberation-Mono-Bold"
        "Liberation-Sans-Bold"
        "Courier-New-Bold"
        "Arial-Bold"
    )
    FONT_ARG=""
    for candidate in "${FONT_CANDIDATES[@]}"; do
        if $IM_CMD -list font 2>/dev/null | grep -qi "Font: $candidate"; then
            FONT_ARG="-font $candidate"
            break
        fi
    done

    # Draw the icon:
    #   - vertical gradient navy -> deep teal background
    #   - subtle cyan border around the canvas
    #   - "F79" wordmark in large bold mono text with a darker outline
    #   - a small "FORTH" label beneath it
    #   - a stack-of-blocks motif at the bottom representing Forth's data stack
    $IM_CMD -size ${ICON_MASTER_SIZE}x${ICON_MASTER_SIZE} \
        "gradient:rgb(8,30,45)-rgb(2,10,18)" \
        -fill none -stroke "rgb(80,180,200)" -strokewidth 2 \
        -draw "rectangle 10,10 $((ICON_MASTER_SIZE-10)),$((ICON_MASTER_SIZE-10))" \
        -fill "rgb(120,220,240)" -stroke "rgb(40,120,160)" -strokewidth 1 \
        $FONT_ARG -gravity North -pointsize 96 \
        -annotate +0+40 "F79" \
        -stroke none \
        -fill "rgb(180,220,235)" -pointsize 22 \
        -annotate +0+138 "FORTH" \
        -fill "rgb(70,200,220)" \
        -draw "rectangle 60,170 196,176" \
        -draw "rectangle 92,180 196,186" \
        -draw "rectangle 124,190 196,196" \
        -draw "rectangle 156,200 196,206" \
        "$ICON_PNG" 2>/dev/null

    if [ -f "$ICON_PNG" ]; then
        echo -e "${GREEN}Created $ICON_PNG${NC}"
        # Convert the PNG master into a multi-resolution .ico for PyInstaller.
        $IM_CMD "$ICON_PNG" \
            -define icon:auto-resize=256,128,64,48,32,24,16 \
            "$ICON_ICO" 2>/dev/null
        if [ -f "$ICON_ICO" ]; then
            echo -e "${GREEN}Created $ICON_ICO (multi-resolution)${NC}"
        else
            echo -e "${YELLOW}Warning: .ico generation failed; PyInstaller will fall back to default icon.${NC}"
        fi
    else
        echo -e "${YELLOW}Warning: icon generation failed. Falling back to default PyInstaller icon.${NC}"
    fi
fi

# ---------------------------------------------------------------------------
# Generate a local .desktop entry for Linux
# ---------------------------------------------------------------------------
# Creates forth79.desktop in the current directory. It is a self-contained
# launcher that can be double-clicked or run with gtk-launch forth79.desktop
# while you are inside this project directory.
#
# The Exec= line uses an absolute path (pinned to the current project root)
# so the file works without needing to be installed system-wide. The Icon=
# line references icon.png in this same directory, likewise absolute.
#
# To install system-wide so it appears in your application menu:
#   cp forth79.desktop ~/.local/share/applications/
#   (or /usr/share/applications/ for all users)
#
# To edit: change Name=, Comment=, Categories=, or adjust the Exec= path if
# you move the project directory.
# ---------------------------------------------------------------------------

DESKTOP_FILE="forth79.desktop"

if [ -f "$ICON_PNG" ]; then
    DESKTOP_ICON="$PWD/$ICON_PNG"
else
    DESKTOP_ICON=""
fi

cat > "$DESKTOP_FILE" << DESKTOPEOF
[Desktop Entry]
# ---------------------------------------------------------------------------
# This .desktop file lives in the project directory alongside install.sh.
# It works as-is: double-click it or run  gtk-launch forth79.desktop  from
# this directory.  However it will NOT appear in your system application
# menu until you copy it into one of the standard XDG directories:
#
#   For your user only:
#     cp forth79.desktop ~/.local/share/applications/
#
#   For all users on this machine:
#     sudo cp forth79.desktop /usr/share/applications/
#
# After copying, GNOME/KDE/etc. will pick it up within a few seconds.
# If you move the project to a different directory you MUST update the
# Exec= and Icon= paths in the copied .desktop file — the original here
# is pinned to the project root at install time, so re-run install.sh
# after moving to regenerate these paths.
#
# To uninstall from the system menu, simply delete the copied file.
# ---------------------------------------------------------------------------
Type=Application
Name=Forth 79
Comment=fig-FORTH 79 REPL — interactive stack-based language
Exec=$PWD/dist/forth79
Terminal=true
Categories=Development;IDE;
DESKTOPEOF

if [ -n "$DESKTOP_ICON" ]; then
    echo "Icon=$DESKTOP_ICON" >> "$DESKTOP_FILE"
fi

echo -e "${GREEN}Created $DESKTOP_FILE (local launcher)${NC}"

# ---------------------------------------------------------------------------
# Check/setup virtual environment
# ---------------------------------------------------------------------------
if [ -z "$VIRTUAL_ENV" ]; then
    echo -e "${YELLOW}No virtual environment detected. Setting up venv...${NC}"
    if [ ! -d "venv" ]; then
        python3 -m venv venv
    fi
    source venv/bin/activate
fi

# Install/update dependencies
echo -e "${GREEN}Installing dependencies from requirements.txt...${NC}"
pip install --upgrade pip
pip install -r requirements.txt

# Install PyInstaller explicitly (if not in requirements)
echo -e "${GREEN}Installing PyInstaller...${NC}"
pip install pyinstaller

# ---------------------------------------------------------------------------
# Create PyInstaller spec file
# ---------------------------------------------------------------------------
cat > build.spec << 'SPEC'
# -*- mode: python ; coding: utf-8 -*-

a = Analysis(
    ['src/main.py'],
    pathex=[],
    binaries=[],
    datas=[('data/blocks.fb', 'data'), ('assets/*', 'assets')],
    hiddenimports=['getch'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='forth79',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['assets/icon.ico'],
)
SPEC

# ---------------------------------------------------------------------------
# Build the binary
# ---------------------------------------------------------------------------
echo -e "${GREEN}Building binary with PyInstaller...${NC}"
pyinstaller --clean build.spec

# Check if build succeeded
if [ ! -f "dist/forth79" ]; then
    echo -e "${RED}Build failed!${NC}"
    exit 1
fi

echo ""
echo -e "${GREEN}✅ Build successful!${NC}"
echo -e "   Binary: ${GREEN}dist/forth79${NC}"
echo -e "   Desktop file: ${GREEN}forth79.desktop${NC}"
echo ""
echo -e "${GREEN}Run it:${NC}"
echo -e "   ${GREEN}./dist/forth79${NC}"
echo ""
echo -e "${GREEN}To install system-wide:${NC}"
echo "   sudo cp dist/forth79 /usr/local/bin/"
echo "   sudo cp forth79.desktop /usr/share/applications/"
echo "   sudo cp assets/icon.png /usr/share/icons/hicolor/256x256/apps/forth79.png"
echo ""
echo -e "${YELLOW}To uninstall:${NC}"
echo "   ./scripts/linux/uninstall.sh"
