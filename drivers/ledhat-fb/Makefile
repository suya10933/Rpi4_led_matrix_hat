obj-m := ledhat_fb.o

KDIR ?= /lib/modules/$(shell uname -r)/build
OVERLAY_DIR ?= /boot/firmware/overlays

.PHONY: all
all: modules ledhat.dtbo

.PHONY: modules
modules:
	$(MAKE) -C $(KDIR) M=$(CURDIR) modules

ledhat.dtbo: ledhat-overlay.dts
	dtc -@ -q -I dts -O dtb -o $@ $<

.PHONY: install
install: all
	$(MAKE) -C $(KDIR) M=$(CURDIR) modules_install
	depmod -a
	install -m 644 ledhat.dtbo $(OVERLAY_DIR)/ledhat.dtbo

.PHONY: clearn
clean:
	$(MAKE) -C $(KDIR) M=$(CURDIR) clean
	rm -f ledhat.dtbo
