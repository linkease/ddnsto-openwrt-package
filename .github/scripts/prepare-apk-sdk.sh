#!/usr/bin/env bash
set -euo pipefail
: "${SDK_FILENAME:?}" "${SDK_URL:?}" "${SDK_SHA256:?}" "${SDK_ARCH:?}" "${SDK_DIR:?}" "${SDK_CACHE:?}"
repo=$(cd "$(dirname "$0")/../.." && pwd)
mkdir -p "$SDK_CACHE" "$SDK_DIR"
archive="$SDK_CACHE/$SDK_FILENAME"
if [[ -f "$archive" ]] && ! python3 "$repo/.github/scripts/apk_sdk.py" "$SDK_ARCH" --verify "$archive"; then
    echo 'Discarding corrupt cached SDK'
    rm -f -- "$archive"
fi
if [[ ! -f "$archive" ]]; then
    echo "Downloading fixed SDK: $SDK_URL"
    curl --fail --location --retry 5 --retry-all-errors --retry-delay 5 \
        --connect-timeout 30 --max-time 1800 --output "$archive.part" "$SDK_URL"
    python3 "$repo/.github/scripts/apk_sdk.py" "$SDK_ARCH" --verify "$archive.part"
    mv "$archive.part" "$archive"
fi
# Authenticate the release manifest as well as checking the pinned archive hash.
verify_dir=$(mktemp -d)
trap 'rm -rf -- "$verify_dir"' EXIT
for file in sha256sums sha256sums.asc; do
    curl --fail --location --retry 3 --retry-delay 3 --connect-timeout 15 --max-time 120 \
        --output "$verify_dir/$file" "${SDK_URL%/*}/$file"
done
gpg --homedir "$verify_dir" --import "$repo/.github/sdk/openwrt-build.asc"
gpg --homedir "$verify_dir" --verify "$verify_dir/sha256sums.asc" "$verify_dir/sha256sums"
awk -v name="$SDK_FILENAME" '$2 == "*"name || $2 == name' "$verify_dir/sha256sums" > "$verify_dir/sdk.sha256"
[[ $(wc -l < "$verify_dir/sdk.sha256") -eq 1 ]]
(cd "$SDK_CACHE" && sha256sum -c "$verify_dir/sdk.sha256")
echo "Extracting $SDK_FILENAME into $SDK_DIR"
tar --zstd -xf "$archive" --strip-components=1 -C "$SDK_DIR"
