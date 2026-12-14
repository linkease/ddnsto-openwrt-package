# Copyright (C) 2016 Openwrt.org
#
# This is free software, licensed under the Apache License, Version 2.0 .
#

include $(TOPDIR)/rules.mk

LUCI_TITLE:=LuCI support for ddnsto
LUCI_DEPENDS:=+ddnsto
LUCI_PKGARCH:=all
PKG_VERSION:=4.2.8-r4
PKG_RELEASE:=

# Kwrt runs uci-defaults before postinst-pkg; older OpenWrt runs them after it.
# Override luci.mk's unguarded default so both orders and retries are safe.
define Package/luci-app-ddnsto/postinst
	[ -n "$$$${IPKG_INSTROOT}" ] || {
		if [ -f /etc/uci-defaults/50_luci-ddnsto ]; then
			(. /etc/uci-defaults/50_luci-ddnsto) && rm -f /etc/uci-defaults/50_luci-ddnsto
		fi
		rm -f /tmp/luci-indexcache /tmp/luci-indexcache.*
		rm -rf /tmp/luci-modulecache/
		killall -HUP rpcd 2>/dev/null
		exit 0
	}
endef

include $(TOPDIR)/feeds/luci/luci.mk

# call BuildPackage - OpenWrt buildroot signature
