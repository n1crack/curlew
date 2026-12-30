#!/bin/sh
# Builds curlew-windows-x86_64.zip on Linux: tools/windows.sh FOLDER
# Needs Ubuntu 26.04 or a Debian with the same packages; they are unpacked in a temporary folder, not installed.
# The program only uses libraries that every Windows 10 and 11 has.
set -eu
cd "$(dirname "$0")/.."
out=$1
mkdir -p "$out"
out=$(cd "$out" && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

mkdir "$work/debs" "$work/cc"
(cd "$work/debs" && apt-get download mingw-w64-common mingw-w64-ucrt64-dev >&2)
for deb in "$work"/debs/*.deb; do dpkg -x "$deb" "$work/mingw"; done
lib=$work/mingw/usr/x86_64-w64-mingw32ucrt/lib
flags="--target=x86_64-w64-mingw32 -O2 -nostdinc -isystem $(clang -print-resource-dir)/include -isystem $work/mingw/usr/x86_64-w64-mingw32ucrt/include"
# shellcheck disable=SC2086
clang $flags -Wall -Wextra -Werror -c tools/win_crt.c -o "$work/win_crt.o"
# shellcheck disable=SC2086
clang $flags -Wall -Wextra -Werror -c src/win/launch.c -o "$work/launch.o"
lld-link /lldmingw /brepro /subsystem:windows /entry:start "/out:$work/curlew-window.exe" "$work/launch.o" "$lib/libkernel32.a" "$lib/libuser32.a"

# Blood asks Clang for Microsoft's C library. This one compiles C and links with MinGW's instead
cat > "$work/cc/clang" <<END
#!/bin/bash
case " \$* " in
    *" -print-"* | *" --version "* | *" -v "*) exec clang "\$@" ;;
    *" -c "* | *" -E "* | *" -S "*)
        case " \$* " in *.c\ *) ;; *) exec clang "\$@" ;; esac
        args=()
        for a in "\$@"; do case \$a in --target=* | -fms-* | -mno-incremental*) ;; *) args+=("\$a") ;; esac; done
        exec clang $flags "\${args[@]}" ;;
esac
args=()
for a in "\$@"; do case \$a in
    -llegacy_stdio_definitions | -lmsvcrt | -lvcruntime | -fms-runtime-lib=dll | -Wl,/NODEFAULTLIB:libcmt) ;;
    -l*) args+=("$lib/lib\${a#-l}.a") ;;
    *) args+=("\$a") ;;
esac; done
exec clang "\${args[@]}" -nostdlib -Wl,/lldmingw -Wl,/ENTRY:mainCRTStartup "$lib/crt2.o" "$lib/libmingw32.a" "$lib/libmingwex.a" "$lib/libucrt.a" "$lib/libkernel32.a" "$lib/libntdll.a" "$work/win_crt.o"
END
chmod +x "$work/cc/clang"

BLOOD_CPU=x86-64-v2 BLOOD_CC=$work/cc/clang blood build curlew.main --opt s --target x86_64-pc-windows-msvc -o "$work/curlew.exe"

folder=$work/pack/curlew-windows-x86_64
mkdir -p "$folder/licenses"
cp "$work/curlew.exe" "$work/curlew-window.exe" LICENSE "$folder/"
cp tools/fonts/*-OFL.txt "$folder/licenses/"
cp src/js/quickjs/LICENSE "$folder/licenses/quickjs.txt"
cp "$work/mingw/usr/share/doc/mingw-w64-common/copyright" "$folder/licenses/mingw-w64.txt"
blood=$HOME/.blood/toolchains/v$(sed -n 's/.*toolchain: "\(.*\)".*/\1/p' package.blood)
cp "$blood/LICENSE" "$folder/licenses/blood.txt"
cp "$blood/THIRD-PARTY-NOTICES.md" "$folder/licenses/blood-third-party.md"
rm -f "$out/curlew-windows-x86_64.zip"
(cd "$work/pack" && python3 -m zipfile -c "$out/curlew-windows-x86_64.zip" curlew-windows-x86_64)
ls -l "$out/curlew-windows-x86_64.zip"
