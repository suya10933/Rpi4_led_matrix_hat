LEDHAT_FB_VERSION = 1.0
LEDHAT_FB_SITE = $(BR2_EXTERNAL_LEDHAT_PATH)/../drivers/ledhat-fb
LEDHAT_FB_SITE_METHOD = local
LEDHAT_FB_LICENSE = GPL-2.0
LEDHAT_FB_DEPENDENCIES = host-dtc
LEDHAT_FB_INSTALL_IMAGES = YES

define LEDHAT_FB_BUILD_CMDS
	$(HOST_DIR)/bin/dtc -@ -q -I dts -O dtb \
		-o $(@D)/ledhat.dtbo $(@D)/ledhat-overlay.dts
endef

define LEDHAT_FB_INSTALL_IMAGES_CMDS
	$(INSTALL) -D -m 0644 $(@D)/ledhat.dtbo \
		$(BINARIES_DIR)/rpi-firmware/overlays/ledhat.dtbo
endef

ifeq ($(BR2_PACKAGE_PYTHON3),y)
define LEDHAT_FB_INSTALL_TARGET_CMDS
	$(INSTALL) -D -m 0755 $(@D)/examples/ledhat_demo.py \
		$(TARGET_DIR)/usr/bin/ledhat_demo.py
endef
endif

$(eval $(kernel-module))
$(eval $(generic-package))
