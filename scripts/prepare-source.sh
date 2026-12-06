#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 2 ]]; then
    printf 'Usage: %s <openai/codex-clone> <new-source-directory>\n' "$0" >&2
    exit 2
fi

patch_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../patches" && pwd)"
tag=rust-v0.174.0
base=2d42293d1d32079068f1e4ed8aa70fdbf146ec01

actual=$(git -C "$1" rev-parse --verify "refs/tags/$tag^{commit}")
if [[ "$actual" != "$base" ]]; then
    printf 'Tag %s resolves to %s, expected %s\n' "$tag" "$actual" "$base" >&2
    exit 1
fi

mkdir -- "$2"
git -C "$1" archive "$base" | tar -xf - -C "$2"
(
    cd -- "$2"
    export GIT_CEILING_DIRECTORIES="$(dirname -- "$(pwd -P)")"
    while IFS= read -r patch; do
        git apply --whitespace=error --check "$patch_dir/$patch"
        git apply --whitespace=error "$patch_dir/$patch"
    done < "$patch_dir/series"
)
