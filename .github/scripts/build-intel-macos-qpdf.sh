#!/usr/bin/env bash
set -euo pipefail

version=12.4.2
sha256=8a58af5b6141319287c1883bec8bd1bd545b7567b7fc5e6ce5d25a1c85f36397
archive="qpdf-${version}.tar.gz"
work="${RUNNER_TEMP}/pdf-unlocker-qpdf"
source_dir="${work}/qpdf-${version}"
build_dir="${source_dir}/build"

brew install jpeg-turbo
jpeg_prefix="$(brew --prefix jpeg-turbo)"
mkdir -p "$work"
curl --fail --location --retry 3 --output "${work}/${archive}" \
  "https://github.com/qpdf/qpdf/releases/download/v${version}/${archive}"
printf '%s  %s\n' "$sha256" "${work}/${archive}" | shasum -a 256 --check
tar -xzf "${work}/${archive}" -C "$work"

# Match pikepdf's macOS wheels and retain support for legacy encrypted PDFs.
cmake -S "$source_dir" -B "$build_dir" \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_OSX_ARCHITECTURES=x86_64 \
  -DCMAKE_OSX_DEPLOYMENT_TARGET=15.0 \
  -DCMAKE_PREFIX_PATH="$jpeg_prefix" \
  -DBUILD_SHARED_LIBS=ON -DBUILD_STATIC_LIBS=OFF \
  -DREQUIRE_CRYPTO_NATIVE=ON -DUSE_IMPLICIT_CRYPTO=OFF
cmake --build "$build_dir" --target libqpdf --parallel 4

{
  printf '## qpdf %s (built from source)\n\n' "$version"
  cat "${source_dir}/LICENSE.txt"
  printf '\n'
  cat "${source_dir}/NOTICE.md"
  printf '\nJPEG library from Homebrew: '
  brew list --versions jpeg-turbo
} > "${work}/THIRD_PARTY_NOTICES.txt"

# pikepdf's CMake build uses these locations for its headers, library and RPATH.
{
  printf 'QPDF_SOURCE_TREE=%s\n' "$source_dir"
  printf 'QPDF_BUILD_LIBDIR=%s\n' "${build_dir}/libqpdf"
  printf 'PDF_UNLOCKER_NATIVE_NOTICES=%s\n' "${work}/THIRD_PARTY_NOTICES.txt"
  printf 'MACOSX_DEPLOYMENT_TARGET=15.0\n'
  printf 'PIP_NO_CACHE_DIR=1\n'
} >> "$GITHUB_ENV"
