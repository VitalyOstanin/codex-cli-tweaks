FROM docker.io/library/rust:1-bookworm
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      binutils clang cmake curl file python3 libcap-dev ninja-build pkg-config protobuf-compiler \
    && rm -rf /var/lib/apt/lists/* \
    && rustup toolchain install 1.99.1 --profile minimal --component clippy,rustfmt,rust-src
