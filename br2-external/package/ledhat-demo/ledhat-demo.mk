LEDHAT_DEMO_VERSION = 1.0
LEDHAT_DEMO_SITE = $(BR2_EXTERNAL_LEDHAT_PATH)/../demo
LEDHAT_DEMO_SITE_METHOD = local

define LEDHAT_DEMO_INSTALL_TARGET_CMDS
	$(INSTALL) -D -m 0644 -t $(TARGET_DIR)/usr/share/ledhat-demo \
		$(@D)/ledhat_demo.py $(@D)/mygpio.py $(@D)/video.mp4
endef

define LEDHAT_DEMO_INSTALL_INIT_SYSV
	$(INSTALL) -D -m 0755 $(LEDHAT_DEMO_PKGDIR)/S99ledhat-demo \
		$(TARGET_DIR)/etc/init.d/S99ledhat-demo
endef

$(eval $(generic-package))
