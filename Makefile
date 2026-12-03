# Makefile

PROJECT_ROOT	:= $(dir $(realpath $(lastword $(MAKEFILE_LIST))))
BUILDROOT_SRC	:= $(PROJECT_ROOT)buildroot
OUT		:= $(PROJECT_ROOT)out
OUT_MAKEFILE	:= $(OUT)/Makefile
BR2_EXT		:= $(PROJECT_ROOT)br2-external
DEFCONFIG	:= ledhat_rpi4_defconfig


.PHONY: all
all: build

$(OUT_MAKEFILE):
	$(MAKE) -C $(BUILDROOT_SRC) O=$(OUT) BR2_EXTERNAL=$(BR2_EXT) $(DEFCONFIG)

.PHONY: menuconfig
menuconfig: $(OUT_MAKEFILE)
	$(MAKE) -C $(OUT) menuconfig

.PHONY: savedefconfig
savedefconfig: $(OUT_MAKEFILE)
	$(MAKE) -C $(OUT) savedefconfig

.PHONY: distclean
distclean:
	rm -rf $(OUT)

.PHONY: build
build: $(OUT_MAKEFILE)
	$(MAKE) -C $(OUT)
