#!/bin/sh
# Installs Curlew for the current user:
#   curl -fsSL https://usecurlew.com/install.sh | sh
#
# It downloads the latest release from GitHub, checks its SHA-256 sum, and writes on a Mac
#   ~/Applications/Curlew.app and ~/.local/bin/curlew, a link into it
# and on Linux
#   ~/.local/bin/curlew                                       the program
#   ~/.local/share/applications/curlew.desktop and its icon   only on a desktop
# It never uses sudo. CURLEW_BIN changes the first folder, CURLEW_APPS the Mac's, CURLEW_VERSION (like v0.1.0) picks a release.
set -eu

main() {
    say() { printf '%s\n' "$*"; }
    die() { say "Curlew wasn't installed: $*" >&2; exit 1; }

    case "$(uname -s) $(uname -m)" in
        "Linux x86_64" | "Linux amd64") cpu=x86_64; file=curlew-linux-x86_64.tar.gz ;;
        "Linux aarch64" | "Linux arm64") cpu=aarch64; file=curlew-linux-aarch64.tar.gz ;;
        "Darwin arm64")
            [ "$(sw_vers -productVersion | cut -d . -f 1)" -ge 15 ] || die "it needs macOS 15 or newer."
            cpu=; file=curlew-macos-arm64.zip ;;
        Darwin*) die "on a Mac it needs an Apple chip for now." ;;
        *) die "there is no build for $(uname -s) on $(uname -m) yet. On Windows, use it inside WSL2." ;;
    esac

    if command -v curl >/dev/null 2>&1; then get() { curl -fsSL "$1" -o "$2"; }
    elif command -v wget >/dev/null 2>&1; then get() { wget -qO "$2" "$1"; }
    else die "it needs curl or wget to download."; fi

    releases=https://github.com/n1crack/curlew/releases
    if [ -n "${CURLEW_VERSION:-}" ]; then from=$releases/download/$CURLEW_VERSION; else from=$releases/latest/download; fi
    from=${CURLEW_FROM:-$from}
    folder=$(mktemp -d)
    trap 'rm -rf "$folder"' EXIT

    get "$from/$file" "$folder/$file" || die "couldn't download $from/$file"
    get "$from/SHA256SUMS" "$folder/SHA256SUMS" || die "couldn't download $from/SHA256SUMS"
    want=$(awk -v f="$file" '$2 == f { print $1 }' "$folder/SHA256SUMS")
    have=$( (sha256sum "$folder/$file" 2>/dev/null || shasum -a 256 "$folder/$file") | cut -d ' ' -f 1)
    [ -n "$want" ] && [ "$want" = "$have" ] || die "the download doesn't match its SHA-256 sum."
    bin=${CURLEW_BIN:-$HOME/.local/bin}
    mkdir -p "$bin"
    if [ -z "$cpu" ]; then
        apps=${CURLEW_APPS:-$HOME/Applications}
        ditto -x -k "$folder/$file" "$folder"
        codesign --verify --strict -R='anchor apple generic and certificate leaf[subject.OU] = "GVLFQN5XDY"' "$folder/Curlew.app" || die "the app isn't signed by its maker."
        mkdir -p "$apps"
        # The old one goes only once the new one is there
        rm -rf "$apps/.Curlew.old"
        [ ! -e "$apps/Curlew.app" ] || mv "$apps/Curlew.app" "$apps/.Curlew.old"
        mv "$folder/Curlew.app" "$apps/Curlew.app"
        rm -rf "$apps/.Curlew.old"
        ln -sf "$apps/Curlew.app/Contents/MacOS/curlew" "$bin/curlew"
        say "Installed $("$bin/curlew" --version) in $apps, and the command in $bin"
        ready
        return
    fi
    tar -xzf "$folder/$file" -C "$folder"
    # A new file and a rename, so a running Curlew isn't disturbed
    cp "$folder/curlew-linux-$cpu/curlew" "$bin/.curlew.new"
    chmod 755 "$bin/.curlew.new"
    mv "$bin/.curlew.new" "$bin/curlew"
    say "Installed $("$bin/curlew" --version) in $bin"

    if [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
        share=${XDG_DATA_HOME:-$HOME/.local/share}
        mkdir -p "$share/applications" "$share/icons/hicolor/scalable/apps"
        cp "$folder/curlew-linux-$cpu/icon.svg" "$share/icons/hicolor/scalable/apps/curlew.svg"
        cat > "$share/applications/curlew.desktop" <<END
[Desktop Entry]
Type=Application
Name=Curlew
Comment=A small, fast API client
Exec="$bin/curlew" window
Icon=curlew
Categories=Development;
StartupWMClass=curlew
END
        say "Added Curlew to your applications"
    fi

    ready
}

ready() {
    say ""
    case ":$PATH:" in
        *":$bin:"*) say "Try it:  curlew example.com" ;;
        *) say "$bin isn't on your PATH. Add it, or start $bin/curlew" ;;
    esac
}

main
