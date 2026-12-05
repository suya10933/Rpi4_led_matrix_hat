obj-m := mygpio_output.o

KDIR ?= /lib/modules/$(shell uname -r)/build

.PHONY: all
all:
	$(MAKE) -C $(KDIR) M=$(CURDIR) modules

.PHONY: clean
clean:
	$(MAKE) -C $(KDIR) M=$(CURDIR) clean
