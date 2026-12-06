#!/usr/bin/env bash
set -euo pipefail

root=$(pwd)
target=x86_64-unknown-linux-gnu
artifact=codex-0.174.0-x86_64-linux
manifest_dir="$root/third_party/v8"
output="$root/build-output"
cache="$root/.build-cache/rusty-v8"
mkdir -p "$output" "$cache"

cd "$root/codex-rs"
version=$(python3 "$root/.github/scripts/rusty_v8_bazel.py" resolved-v8-crate-version)
archive="librusty_v8_ptrcomp_sandbox_release_${target}.a.gz"
binding="src_binding_ptrcomp_sandbox_release_${target}.rs"
checksum="rusty_v8_ptrcomp_sandbox_release_${target}.sha256"
release_url="https://github.com/openai/codex/releases/download/rusty-v8-v${version}"

(
    cd "$cache"
    expected_manifest=$(awk -v file="$checksum" '$2 == file { print $1 }' \
        "$manifest_dir/rusty_v8_${version//./_}_release_manifests.sha256")
    test -n "$expected_manifest"
    if ! printf '%s  %s\n' "$expected_manifest" "$checksum" | sha256sum --status -c -; then
        curl --fail --silent --show-error --location --retry 2 -o "$checksum" "$release_url/$checksum"
    fi
    printf '%s  %s\n' "$expected_manifest" "$checksum" | sha256sum -c -
    test "$(wc -l < "$checksum")" -eq 2
    if ! tr -d '\r' < "$checksum" | sha256sum --status -c -; then
        for asset in "$archive" "$binding"; do
            curl --fail --silent --show-error --location --retry 2 -o "$asset" "$release_url/$asset"
        done
    fi
    tr -d '\r' < "$checksum" | sha256sum -c -
)
export RUSTY_V8_ARCHIVE="$cache/$archive"
export RUSTY_V8_SRC_BINDING_PATH="$cache/$binding"
export RUSTFLAGS="-C link-arg=-Wl,--threads=3"
export STABLE_GIT_COMMIT=2d42293d1d32079068f1e4ed8aa70fdbf146ec01

if [[ "${1:-}" == preflight ]]; then
    exit 0
fi

cargo check --locked --release --jobs 3 -p codex-cli --bin codex
cargo build --locked --release --jobs 3 --timings -p codex-cli --bin codex
install -m 0755 target/release/codex "$output/codex"
bash "$root/.github/scripts/archive-release-symbols-and-strip-binaries.sh" \
    --target "$target" --artifact-name "$artifact" \
    --release-dir "$output" --archive-dir "$output" --binaries codex

cd "$output"
./codex --version
file codex
readelf -SW codex > codex.sections
grep -q '\.eh_frame ' codex.sections
grep -q '\.gnu_debuglink ' codex.sections
if grep -Eq '\.(debug_line|debug_info|symtab) ' codex.sections; then
    printf '%s\n' 'The installed ELF still contains source debug tables or static symbols' >&2
    exit 1
fi
sha256sum codex "codex-symbols-$artifact.tar.gz" > SHA256SUMS
