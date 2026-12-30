#!/bin/sh
# Builds what a release needs: tools/release.sh FOLDER
# Two static programs that run on any Linux, x86-64 and ARM64, the one for Windows (tools/windows.sh), and SHA256SUMS.
# Needs Ubuntu 26.04 or a Debian with the same packages; they are unpacked in a temporary folder, not installed.
set -eu
cd "$(dirname "$0")/.."
out=$1
mkdir -p "$out"
out=$(cd "$out" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

mkdir "$work/x86_64" "$work/aarch64" "$work/gcc" "$work/debs"
version=$(cd "$work/debs" && apt-get download musl-dev libgcc-15-dev-arm64-cross >&2 && ls musl-dev_*_amd64.deb | sed 's/^musl-dev_//; s/_amd64.deb$//')
curl -fsSL "http://ports.ubuntu.com/ubuntu-ports/pool/universe/m/musl/musl-dev_${version}_arm64.deb" -o "$work/debs/musl-dev_arm64.deb"
# apt checks its own downloads. This one is pinned; the sum comes from the Packages list on ports.ubuntu.com
echo "8436abdaef50769edf60aee735d6f191372edbdc7b8fbb0458b2dd1fc86df5cd  $work/debs/musl-dev_arm64.deb" | sha256sum -c - >&2
dpkg -x "$work"/debs/musl-dev_*_amd64.deb "$work/x86_64"
dpkg -x "$work/debs/musl-dev_arm64.deb" "$work/aarch64"
dpkg -x "$work"/debs/libgcc-15-dev-arm64-cross_*.deb "$work/gcc"

# Clang, plus tools/keep_blocks.c in every program it links
wrap() {
    cpu=$1
    shift
    mkdir "$work/cc-$cpu"
    clang -O2 -Wall -Wextra -Werror --target="$cpu-linux-musl" -nostdinc -isystem "$work/$cpu/usr/include/$cpu-linux-musl" \
        -isystem "$(clang -print-resource-dir)/include" -c tools/keep_blocks.c -o "$work/cc-$cpu/keep_blocks.o"
    cat > "$work/cc-$cpu/clang" <<END
#!/bin/sh
case " \$* " in *" -c "* | *" -E "* | *" -S "* | *-print-* | *" --version "* | *" -v "*) exec clang $* "\$@" ;; esac
exec clang $* "\$@" $work/cc-$cpu/keep_blocks.o -Wl,--wrap=malloc -Wl,--wrap=free
END
    chmod +x "$work/cc-$cpu/clang"
}
gcc=$work/gcc/usr/lib/gcc-cross/aarch64-linux-gnu/15
wrap x86_64
wrap aarch64 -B"$gcc" -L"$gcc"

pack() {
    name=curlew-linux-$1
    folder=$work/pack/$name
    mkdir -p "$folder/licenses"
    cp "$work/curlew-$1" "$folder/curlew"
    cp LICENSE docs/assets/icon.svg "$folder/"
    cp tools/fonts/*-OFL.txt "$folder/licenses/"
    cp src/js/quickjs/LICENSE "$folder/licenses/quickjs.txt"
    cp "$work/x86_64/usr/share/doc/musl-dev/copyright" "$folder/licenses/musl.txt"
    blood=$HOME/.blood/toolchains/v$(sed -n 's/.*toolchain: "\(.*\)".*/\1/p' package.blood)
    cp "$blood/LICENSE" "$folder/licenses/blood.txt"
    cp "$blood/THIRD-PARTY-NOTICES.md" "$folder/licenses/blood-third-party.md"
    tar -czf "$out/$name.tar.gz" --owner=0 --group=0 --numeric-owner --sort=name -C "$work/pack" "$name"
}

# x86-64-v2 is every PC since about 2009. Blood's own default needs AVX2 and stops older ones with "Illegal instruction"
BLOOD_CPU=x86-64-v2 BLOOD_CC=$work/cc-x86_64/clang BLOOD_MUSL_SYSROOT=$work/x86_64 blood build curlew.main --opt s --target x86_64-unknown-linux-musl -o "$work/curlew-x86_64"
BLOOD_CPU=generic BLOOD_CC=$work/cc-aarch64/clang BLOOD_MUSL_SYSROOT=$work/aarch64 blood build curlew.main --opt s --target aarch64-unknown-linux-musl -o "$work/curlew-aarch64"
pack x86_64
pack aarch64
tools/windows.sh "$out"
(cd "$out" && sha256sum curlew-linux-*.tar.gz curlew-windows-*.zip > SHA256SUMS)
ls -l "$out"
