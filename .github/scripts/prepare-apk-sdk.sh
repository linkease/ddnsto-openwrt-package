#!/usr/bin/env bash
set -euo pipefail
: "${SDK_FILENAME:?}" "${SDK_URL:?}" "${SDK_SHA256:?}" "${SDK_ARCH:?}" "${SDK_DIR:?}" "${SDK_CACHE:?}"
mode="${1:-all}"
case "$mode" in download|unpack|all) ;; *) echo 'Usage: prepare-apk-sdk.sh download|unpack|all' >&2; exit 2 ;; esac
repo=$(cd "$(dirname "$0")/../.." && pwd)
mkdir -p "$SDK_CACHE"
archive="$SDK_CACHE/$SDK_FILENAME"
manifest="$SDK_CACHE/$SDK_FILENAME.sha256sums"
signature="$manifest.asc"
if [[ "$mode" == unpack ]]; then
    # Build variants must use the SDK prepared once by the architecture job.
    for file in "$archive" "$manifest" "$signature"; do
        [[ -f "$file" ]] || { echo "Prepared SDK cache missing: $file" >&2; exit 1; }
    done
fi
if [[ -f "$archive" ]] && ! python3 "$repo/.github/scripts/apk_sdk.py" "$SDK_ARCH" --verify "$archive"; then
    [[ "$mode" != unpack ]] || exit 1
    echo 'Discarding corrupt cached SDK'
    rm -f -- "$archive"
fi
if [[ ! -f "$archive" ]]; then
    echo "Downloading fixed SDK with 8 connections: $SDK_URL"
    # aria2 keeps a control file for resumable segments. Final SHA256 is mandatory.
    timeout --kill-after=10 1200 aria2c \
        --max-connection-per-server=8 --split=8 --min-split-size=1M \
        --continue=true --auto-file-renaming=false --allow-overwrite=true \
        --file-allocation=none --max-tries=5 --retry-wait=3 \
        --connect-timeout=15 --timeout=30 --summary-interval=10 \
        --console-log-level=notice --check-integrity=true \
        --checksum="sha-256=$SDK_SHA256" \
        --dir="$SDK_CACHE" --out="$SDK_FILENAME.part" "$SDK_URL"
    python3 "$repo/.github/scripts/apk_sdk.py" "$SDK_ARCH" --verify "$archive.part"
    mv "$archive.part" "$archive"
fi
# Cache the signed release manifest alongside the archive; verify on every use.
if [[ ! -f "$manifest" || ! -f "$signature" ]]; then
    for file in sha256sums sha256sums.asc; do
        curl --fail --location --retry 3 --retry-delay 3 --connect-timeout 15 --max-time 120 \
            --output "$SDK_CACHE/$SDK_FILENAME.$file.part" "${SDK_URL%/*}/$file"
    done
    mv "$manifest.part" "$manifest"
    mv "$signature.part" "$signature"
fi
verify_dir=$(mktemp -d)
trap 'rm -rf -- "$verify_dir"' EXIT
gpg --homedir "$verify_dir" --import "$repo/.github/sdk/openwrt-build.asc"
gpg --homedir "$verify_dir" --verify "$signature" "$manifest"
awk -v name="$SDK_FILENAME" '$2 == "*"name || $2 == name' "$manifest" > "$verify_dir/sdk.sha256"
[[ $(wc -l < "$verify_dir/sdk.sha256") -eq 1 ]]
(cd "$SDK_CACHE" && sha256sum -c "$verify_dir/sdk.sha256")
if [[ "$mode" != download ]]; then
    mkdir -p "$SDK_DIR"
    echo "Extracting $SDK_FILENAME into $SDK_DIR"
    tar --zstd -xf "$archive" --strip-components=1 -C "$SDK_DIR"
fi
