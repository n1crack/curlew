#!/bin/sh
# Installs Curlew for the current user:
#   curl -fsSL https://n1crack.github.io/curlew/install.sh | sh
#
# It downloads the latest release from GitHub, checks its SHA-256 sum, and writes
#   ~/.local/bin/curlew                                       the program
#   ~/.local/share/applications/curlew.desktop and its icon   only on a desktop
# It never uses sudo. CURLEW_BIN changes the first folder, CURLEW_VERSION (like v0.1.0) picks a release.
set -eu

main() {
    say() { printf '%s\n' "$*"; }
    die() { say "Curlew wasn't installed: $*" >&2; exit 1; }

    [ "$(uname -s)" = Linux ] || die "it runs on Linux for now. On Windows, use it inside WSL2."
    case "$(uname -m)" in
        x86_64 | amd64) cpu=x86_64 ;;
        aarch64 | arm64) cpu=aarch64 ;;
        *) die "there is no build for $(uname -m) yet." ;;
    esac

    if command -v curl >/dev/null 2>&1; then get() { curl -fsSL "$1" -o "$2"; }
    elif command -v wget >/dev/null 2>&1; then get() { wget -qO "$2" "$1"; }
    else die "it needs curl or wget to download."; fi

    releases=https://github.com/n1crack/curlew/releases
    if [ -n "${CURLEW_VERSION:-}" ]; then from=$releases/download/$CURLEW_VERSION; else from=$releases/latest/download; fi
    from=${CURLEW_FROM:-$from}
    file=curlew-linux-$cpu.tar.gz
    folder=$(mktemp -d)
    trap 'rm -rf "$folder"' EXIT

    get "$from/$file" "$folder/$file" || die "couldn't download $from/$file"
    get "$from/SHA256SUMS" "$folder/SHA256SUMS" || die "couldn't download $from/SHA256SUMS"
    want=$(awk -v f="$file" '$2 == f { print $1 }' "$folder/SHA256SUMS")
    have=$(sha256sum "$folder/$file" | cut -d ' ' -f 1)
    [ -n "$want" ] && [ "$want" = "$have" ] || die "the download doesn't match its SHA-256 sum."
    tar -xzf "$folder/$file" -C "$folder"

    bin=${CURLEW_BIN:-$HOME/.local/bin}
    mkdir -p "$bin"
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

    say ""
    case ":$PATH:" in
        *":$bin:"*) say "Try it:  curlew example.com" ;;
        *) say "$bin isn't on your PATH. Add it, or start $bin/curlew" ;;
    esac
}

main
