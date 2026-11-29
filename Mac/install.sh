#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ -f "$SCRIPT_DIR/requirements.txt" ]]; then
    PROJECT_ROOT="$SCRIPT_DIR"
else
    PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
fi

VENV="$PROJECT_ROOT/.venv"
RUN_SH="$PROJECT_ROOT/Mac/run.sh"
chmod +x "$RUN_SH"

if ! command -v python3 >/dev/null 2>&1; then
    printf 'Python 3 is required to set up Embedded Notebook.\n' >&2
    exit 1
fi

# On Apple Silicon Macs, Arduino toolchains (e.g., esp8266 xtensa-lx106-elf-gcc) are x86_64 and need Rosetta 2
if [[ "$(uname -m)" == "arm64" ]] && ! arch -x86_64 /usr/bin/true >/dev/null 2>&1; then
    printf 'Apple Silicon detected: installing Rosetta 2 for x86_64 MCU toolchains...\n'
    softwareupdate --install-rosetta --agree-to-license >/dev/null 2>&1 || \
        printf 'Note: Run "softwareupdate --install-rosetta --agree-to-license" if x86_64 board toolchains fail to execute.\n'
fi

if [[ ! -x "$VENV/bin/python" ]]; then
    printf 'Creating the project virtual environment...\n'
    python3 -m venv "$VENV"
fi

printf 'Installing/updating Python requirements...\n'
"$VENV/bin/python" -m pip install --upgrade pip >/dev/null 2>&1 || true
"$VENV/bin/python" -m pip install -r "$PROJECT_ROOT/requirements.txt"

# Build ~/Applications/Embedded Notebook.app so it appears in Launchpad / Spotlight / Applications
APPS_DIR="$HOME/Applications"
APP_BUNDLE="$APPS_DIR/Embedded Notebook.app"
CONTENTS_DIR="$APP_BUNDLE/Contents"
MACOS_DIR="$CONTENTS_DIR/MacOS"
RESOURCES_DIR="$CONTENTS_DIR/Resources"

mkdir -p "$MACOS_DIR" "$RESOURCES_DIR"

# Convert PNG icon to .icns using built-in macOS tools (sips + iconutil) when available
PNG_ICON="$PROJECT_ROOT/Linux/embeddednotebook.png"
if [[ ! -f "$PNG_ICON" ]]; then
    PNG_ICON="$PROJECT_ROOT/embeddednotebook.png"
fi
ICNS_NAME="embeddednotebook.icns"
if [[ -f "$PNG_ICON" ]] && command -v sips >/dev/null 2>&1 && command -v iconutil >/dev/null 2>&1; then
    ICONSET_DIR="$(mktemp -d)/embeddednotebook.iconset"
    mkdir -p "$ICONSET_DIR"
    for sz in 16 32 128 256 512; do
        sips -z "$sz" "$sz" "$PNG_ICON" --out "$ICONSET_DIR/icon_${sz}x${sz}.png" >/dev/null 2>&1 || true
        dbl=$((sz * 2))
        sips -z "$dbl" "$dbl" "$PNG_ICON" --out "$ICONSET_DIR/icon_${sz}x${sz}@2x.png" >/dev/null 2>&1 || true
    done
    iconutil -c icns "$ICONSET_DIR" -o "$RESOURCES_DIR/$ICNS_NAME" >/dev/null 2>&1 || true
    rm -rf "$(dirname "$ICONSET_DIR")"
fi

cat > "$CONTENTS_DIR/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleName</key>
    <string>Embedded Notebook</string>
    <key>CFBundleDisplayName</key>
    <string>Embedded Notebook</string>
    <key>CFBundleIdentifier</key>
    <string>com.EmbeddedNotebook.EmbeddedNotebook</string>
    <key>CFBundleVersion</key>
    <string>1.0</string>
    <key>CFBundleShortVersionString</key>
    <string>1.0</string>
    <key>CFBundlePackageType</key>
    <string>APPL</string>
    <key>CFBundleExecutable</key>
    <string>Embedded Notebook</string>
    <key>CFBundleIconFile</key>
    <string>$ICNS_NAME</string>
    <key>NSHighResolutionCapable</key>
    <true/>
</dict>
</plist>
EOF

cat > "$MACOS_DIR/Embedded Notebook" <<EOF
#!/usr/bin/env bash
exec "$RUN_SH" "\$@"
EOF
chmod +x "$MACOS_DIR/Embedded Notebook"

# Create Desktop shortcut pointing to the app bundle
DESKTOP_DIR="$HOME/Desktop"
if [[ -d "$DESKTOP_DIR" ]]; then
    ln -sfn "$APP_BUNDLE" "$DESKTOP_DIR/Embedded Notebook.app"
fi

# Refresh LaunchServices database if available
LSREGISTER="/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister"
if [[ -x "$LSREGISTER" ]]; then
    "$LSREGISTER" -f "$APP_BUNDLE" >/dev/null 2>&1 || true
fi

printf '\n============================================================\n'
printf 'Embedded Notebook installed successfully!\n'
printf '  App bundle : %s\n' "$APP_BUNDLE"
printf '  Desktop    : %s/Embedded Notebook.app\n' "$DESKTOP_DIR"
printf '  Runner     : %s\n' "$RUN_SH"
printf '============================================================\n'
