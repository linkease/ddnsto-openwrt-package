#!/usr/bin/env bash
# APK snapshot SDK initialization. Keep OpenWrt's signed manifest and hash checks.
set -euo pipefail

TARGET="${TARGET:-x86/64}"
VERSION_PATH="${VERSION_PATH:-snapshots}"
FILE_HOST="${UPSTREAM_URL:-${FILE_HOST:-https://downloads.openwrt.org}}"
[[ "$FILE_HOST" == *://* ]] || FILE_HOST="https://$FILE_HOST"
[[ "$FILE_HOST" == https://* ]] || { echo 'SDK source must use HTTPS' >&2; exit 1; }
DOWNLOAD_FILE="${DOWNLOAD_FILE:-sdk-.*Linux-x86_64.tar.[xz|zst]}"
keys_dir="${SDK_KEYS_DIR:-/builder/keys}"
attempts="${SDK_DOWNLOAD_ATTEMPTS:-3}"
archive_timeout="${SDK_DOWNLOAD_TIMEOUT:-600}"
retry_delay="${SDK_RETRY_DELAY:-5}"
# Retry the normal official entry and an independent mirror, not only the
# image's downloads.cdn.openwrt.org endpoint. Explicit lists aid local testing.
read -r -a source_hosts <<< "${SDK_DOWNLOAD_HOSTS:-https://downloads.openwrt.org https://mirrors.ustc.edu.cn/openwrt $FILE_HOST}"
for host in "${source_hosts[@]}"; do
    [[ "$host" == https://* ]] || { echo 'SDK sources must use HTTPS' >&2; exit 1; }
done
for value in "$attempts" "$archive_timeout"; do
    [[ "$value" =~ ^[1-9][0-9]*$ ]] || { echo 'Invalid SDK download limit' >&2; exit 1; }
done
[[ "$retry_delay" =~ ^[0-9]+$ ]] || { echo 'Invalid SDK retry delay' >&2; exit 1; }

sdk_dir="$PWD"
work_dir=$(mktemp -d "$sdk_dir/.sdk-download.XXXXXX")
trap 'rm -rf -- "$work_dir"' EXIT
cd "$work_dir"
base=

download() {
    local name="$1" limit="$2" attempt
    for ((attempt=1; attempt<=attempts; attempt++)); do
        printf 'Downloading %s (attempt %s/%s, timeout %ss)\n' "$base/$name" "$attempt" "$attempts" "$limit"
        if timeout --kill-after=5 "$limit" wget --continue --timeout=30 --tries=1 \
                --progress=dot:mega -O "$name.part" "$base/$name"; then
            mv -- "$name.part" "$name"
            return 0
        fi
        # Preserve partial bytes on this source; GPG/SHA256 still gate all use.
        echo "Download attempt $attempt failed: $name" >&2
        if ((attempt < attempts)); then sleep "$retry_delay"; fi
    done
    echo "Download failed after $attempts attempts: $base/$name" >&2
    return 1
}

prepare_sdk() {
    local -a matches
    download sha256sums 120 || return 1
    download sha256sums.asc 120 || return 1
    echo 'Verifying OpenWrt checksum manifest signature'
    gpg --with-fingerprint --verify sha256sums.asc sha256sums || return 1

    mapfile -t matches < <(awk -v pattern="$DOWNLOAD_FILE" '{name=$2; sub(/^\*/, "", name); if (name ~ pattern) print name}' sha256sums)
    if ((${#matches[@]} != 1)); then
        echo "Expected exactly one SDK matching '$DOWNLOAD_FILE'; found ${#matches[@]}" >&2
        return 1
    fi
    file_name="${matches[0]}"
    [[ "$file_name" =~ ^openwrt-sdk-[a-zA-Z0-9._+-]+\.tar\.(xz|zst)$ ]] || {
        echo 'Invalid SDK archive filename in manifest' >&2; return 1;
    }
    echo "Selected SDK: $file_name"
    download "$file_name" "$archive_timeout" || return 1
    awk -v name="$file_name" '$2 == "*"name || $2 == name' sha256sums > sha256sums_min
    echo 'Verifying downloaded SDK SHA256'
    sha256sum -c sha256sums_min || return 1
}

gpg --import "$keys_dir"/*.asc
ready=false
seen=' '
for host in "${source_hosts[@]}"; do
    [[ "$seen" == *" $host "* ]] && continue
    seen+="$host "
    base="${host%/}/$VERSION_PATH/targets/$TARGET"
    # Never mix different snapshot generations or partial bytes across mirrors.
    rm -f -- "$work_dir"/*
    echo "Trying SDK source: $base"
    if prepare_sdk; then
        ready=true
        break
    fi
    echo "SDK source failed; trying next configured source: $base" >&2
done
if [[ "$ready" != true ]]; then
    echo 'SDK initialization failed on all configured sources' >&2
    exit 1
fi
echo "Extracting verified SDK: $file_name"
tar xf "$file_name" --strip-components=1 --no-same-owner -C "$sdk_dir"
echo 'SDK initialization complete'
