#!/bin/sh
# Installs the other tools, in the exact versions of docs/BENCHMARKS.md, into one folder:
#
#     bench/tools.sh ~/bench-tools
#     PATH="$HOME/bench-tools/bin:$PATH" ~/bench-tools/python/bin/python bench/run.py ./curlew
#
# For Linux x86-64. curl and wget come from your system. Needs npm, curl, and uv or python3 with venv.
# Nothing outside the folder changes, except caches of pip and npm. Delete the folder to undo it.
set -eu
[ $# = 1 ] || { echo "Usage: bench/tools.sh FOLDER" >&2; exit 2; }
mkdir -p "$1/bin"
cd "$1"

# NAME VERSION URL SHA256
get() {
    [ -x "bin/$1" ] && return
    mkdir -p "$1-$2"
    curl -fsSL --retry 3 -o "$1-$2/release.tar.gz" "$3"
    echo "$4  $1-$2/release.tar.gz" | sha256sum -c --quiet
    tar -xzf "$1-$2/release.tar.gz" -C "$1-$2"
    cp "$(find "$1-$2" -type f -name "$1" -perm -100 | head -n 1)" "bin/$1"
}

github=https://github.com
get xh 0.26.3 $github/ducaale/xh/releases/download/v0.26.3/xh-v0.26.3-x86_64-unknown-linux-musl.tar.gz cbbf53bd76007d57d95e4bed8ba7fb3b7fcec22af4bdfc1ff119cd5de351e74f
get curlie 1.8.2 $github/rs/curlie/releases/download/v1.8.2/curlie_1.8.2_linux_amd64.tar.gz 033d39a06d7a4320f923c49b488b89ec415c1901413ae85d26b9f7a09b38f1a1
get restish 2.3.0 $github/rest-sh/restish/releases/download/v2.3.0/restish-2.3.0-linux-amd64.tar.gz 5de24353560597562ffc99799ea79a0cd22c5f3cabbb3ffba3ff5e9b97473357

if command -v uv > /dev/null; then
    uv venv --quiet --allow-existing python
    uv pip install --quiet --python python/bin/python httpie==3.2.4 benchexec==3.38
else
    python3 -m venv python
    python/bin/pip install --quiet httpie==3.2.4 benchexec==3.38
fi
ln -sf ../python/bin/http bin/http

npm install --silent --no-fund --no-audit --prefix npm newman@6.2.3 @usebruno/cli@4.4.0
ln -sf ../npm/node_modules/.bin/newman bin/newman
ln -sf ../npm/node_modules/.bin/bru bin/bru
ls bin
