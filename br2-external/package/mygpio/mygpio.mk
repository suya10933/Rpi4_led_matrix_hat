MYGPIO_VERSION = 1.0
MYGPIO_SITE = $(BR2_EXTERNAL_LEDHAT_PATH)/../drivers/mygpio
MYGPIO_SITE_METHOD = local
MYGPIO_LICENSE = GPL-2.0

$(eval $(kernel-module))
$(eval $(generic-package))
