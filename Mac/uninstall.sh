#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ -f "$SCRIPT_DIR/requirements.txt" ]]; then
    PROJECT_ROOT="$SCRIPT_DIR"
else
    PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
fi

# Safety sanity check: never delete system roots or user home
if [[ -z "$PROJECT_ROOT" || "$PROJECT_ROOT" == "/" || "$PROJECT_ROOT" == "$HOME" ]]; then
    printf 'Error: Refusing to delete unsafe directory path: %s\n' "$PROJECT_ROOT" >&2
    exit 1
fi

FORCE=false
for arg in "${@:-}"; do
    if [[ "$arg" == "-y" || "$arg" == "--yes" || "$arg" == "-f" || "$arg" == "--force" ]]; then
        FORCE=true
    fi
done

if [[ "$FORCE" = false ]]; then
    printf 'WARNING: This will permanently uninstall Embedded Notebook and remove:\n'
    printf '  - Application bundle in ~/Applications and /Applications\n'
    printf '  - Desktop shortcut in ~/Desktop\n'
    printf '  - Saved preferences, caches, and application support files\n'
    printf '  - ALL files and subdirectories in: %s (including .embedded toolchains and .venv)\n\n' "$PROJECT_ROOT"
    read -rp "Are you sure you want to permanently delete everything? [y/N]: " confirm
    case "$confirm" in
        [yY]|[yY][eE][sS]) ;;
        *)
            printf 'Uninstallation aborted.\n'
            exit 0
            ;;
    esac
fi

printf '\nUninstalling Embedded Notebook...\n\n'

# 1. Remove Desktop shortcuts
for desktop_item in \
    "$HOME/Desktop/Embedded Notebook.app" \
    "$HOME/Desktop/Embedded Notebook.command" \
    "$HOME/Desktop/Embedded Notebook"; do
    if [[ -L "$desktop_item" || -e "$desktop_item" ]]; then
        printf 'Removing desktop shortcut: %s\n' "$desktop_item"
        rm -rf "$desktop_item" || true
    fi
done

# 2. Remove .app bundles and unregister from LaunchServices
LSREGISTER="/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister"
for app_bundle in \
    "$HOME/Applications/Embedded Notebook.app" \
    "/Applications/Embedded Notebook.app"; do
    if [[ -d "$app_bundle" ]]; then
        if [[ -x "$LSREGISTER" ]]; then
            "$LSREGISTER" -u "$app_bundle" >/dev/null 2>&1 || true
        fi
        printf 'Removing application bundle: %s\n' "$app_bundle"
        rm -rf "$app_bundle" || true
    fi
done

# 3. Remove macOS preferences, caches, saved state, and app support residues
for residue in \
    "$HOME/Library/Preferences/com.EmbeddedNotebook.EmbeddedNotebook.plist" \
    "$HOME/Library/Preferences/com.embeddednotebook.EmbeddedNotebook.plist" \
    "$HOME/Library/Application Support/EmbeddedNotebook" \
    "$HOME/Library/Caches/EmbeddedNotebook" \
    "$HOME/Library/Saved Application State/com.EmbeddedNotebook.EmbeddedNotebook.savedState"; do
    if [[ -e "$residue" ]]; then
        printf 'Removing user data: %s\n' "$residue"
        rm -rf "$residue" || true
    fi
done

# 4. Remove all files from project directory
printf 'Removing all files in %s...\n' "$PROJECT_ROOT"
cd /tmp
rm -rf "$PROJECT_ROOT"

printf '\nUninstallation complete! Embedded Notebook and all associated files have been removed.\n'
