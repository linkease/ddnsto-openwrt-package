#!/usr/bin/env bash
set -euo pipefail
: "${SDK_DIR:?}" "${SDK_ARCH:?}" "${SOURCE_CACHE:?}"
repo=$(cd "$(dirname "$0")/../.." && pwd)
mkdir -p "$repo/build-logs"
cd "$SDK_DIR"
case "${1:-}" in
prepare)
    # As in openwrt-app-actions: base + LuCI suffice for these prebuilt packages.
    grep -E '^src-git(-full)? (\-\-root=package )?(base|luci) ' feeds.conf.default > feeds.conf
    printf '\nsrc-link packages_ci %s\n' "$repo" >> feeds.conf
    ./scripts/feeds update -a
    # This package still ships po/zh-cn; retain the reference project's alias.
    sed -i '/^LUCI_LANG.zh_Hans=/a LUCI_LANG.zh-cn=$(LUCI_LANG.zh_Hans)' feeds/luci/luci.mk
    ./scripts/feeds install -f -p packages_ci ddnsto luci-app-ddnsto
    cat > .config <<'EOF'
CONFIG_ALL_NONSHARED=n
CONFIG_ALL_KMODS=n
CONFIG_ALL=n
CONFIG_SIGNED_PACKAGES=n
CONFIG_CCACHE=y
CONFIG_LUCI_LANG_zh-cn=y
CONFIG_PACKAGE_ddnsto=m
CONFIG_PACKAGE_luci-app-ddnsto=m
EOF
    make defconfig
    grep -Fx 'CONFIG_USE_APK=y' .config
    grep -Fx "CONFIG_TARGET_ARCH_PACKAGES=\"$SDK_ARCH\"" .config
    mkdir -p "$SOURCE_CACHE"
    if [[ -d dl && ! -L dl ]]; then cp -an dl/. "$SOURCE_CACHE/"; rm -rf dl; fi
    ln -sfn "$SOURCE_CACHE" dl
    ;;
download)
    if ! make -j4 download 2>&1 | tee "$repo/build-logs/download.log"; then
        make -j1 V=s download 2>&1 | tee "$repo/build-logs/download-retry.log"
    fi
    ;;
compile)
    if ! make -j4 package/luci-app-ddnsto/compile 2>&1 | tee "$repo/build-logs/compile.log"; then
        make -j1 V=s package/luci-app-ddnsto/compile 2>&1 | tee "$repo/build-logs/compile-retry.log"
    fi
    packages="bin/packages/$SDK_ARCH/packages_ci"
    compgen -G "$packages/ddnsto-*.apk" >/dev/null
    compgen -G "$packages/luci-app-ddnsto-*.apk" >/dev/null
    mkdir -p "$repo/bin/packages/$SDK_ARCH/packages_ci"
    cp "$packages/"*.apk "$repo/bin/packages/$SDK_ARCH/packages_ci/"
    ;;
*) echo 'Usage: build-apk.sh prepare|download|compile' >&2; exit 2 ;;
esac
