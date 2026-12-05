// mygpio_output.c

#include <linux/module.h>
#include <linux/kernel.h>
#include <linux/fs.h>
#include <linux/ioctl.h>
#include <linux/uaccess.h>
#include <linux/io.h>

#define DEVICE_NAME	"mygpio_output"
#define MAJOR_NUM	340
#define MYGPIO_MAGIC	'G'
#define SET_PIN		_IO(MYGPIO_MAGIC, 0)

#define GPIO_PHYS_BASE	0xFE200000
#define GPIO_MAP_SIZE	0x1000

#define GPFSEL0_OFFSET	0x00
#define GPSET0_OFFSET	0x1C
#define GPCLR0_OFFSET	0x28

#define GPIO_MAX	27
#define GPIO_NOT_SET	(GPIO_MAX + 1)

static u8 __iomem *gpio_base;

static int mygpio_open(struct inode *inode, struct file *file);
static int mygpio_release(struct inode *inode, struct file *file);
static ssize_t mygpio_write(struct file *file, const char __user *buf, size_t count, loff_t *offset);
static long mygpio_ioctl(struct file *file, unsigned int ioctl_cmd, unsigned long pin_no);

static int __init mygpio_init(void);
static void __exit mygpio_exit(void);

static const struct file_operations mygpio_fops = {
	.owner		= THIS_MODULE,
	.open		= mygpio_open,
	.release	= mygpio_release,
	.write		= mygpio_write,
	.unlocked_ioctl	= mygpio_ioctl,
};

static int __init mygpio_init(void)
{
	gpio_base = ioremap(GPIO_PHYS_BASE, GPIO_MAP_SIZE);

	if (!gpio_base)
		return -ENOMEM;

	if (register_chrdev(MAJOR_NUM, DEVICE_NAME, &mygpio_fops) < 0) {
		iounmap(gpio_base);
		return -EBUSY;
	}

	pr_info("mygpio_output: loaded\n");

	return 0;
}

static void __exit mygpio_exit(void)
{
	unregister_chrdev(MAJOR_NUM, DEVICE_NAME);

	iounmap(gpio_base);

	pr_info("mygpio_output: unloaded\n");
}

static int mygpio_open(struct inode *inode, struct file *file)
{
	file->private_data = (void *)(unsigned long)GPIO_NOT_SET;

	return 0;
}

static long mygpio_ioctl(struct file *file, unsigned int ioctl_cmd, unsigned long pin_no)
{
	unsigned int selected_pin;

	unsigned int reg_index;
	unsigned int bit;

	void __iomem *reg;
	u32 value;

	if (ioctl_cmd != SET_PIN || pin_no > GPIO_MAX)
		return -EINVAL;

	selected_pin = (unsigned int)pin_no;

	file->private_data = (void *)(unsigned long)selected_pin;

	writel(1U << selected_pin, gpio_base + GPCLR0_OFFSET);

	reg_index = selected_pin / 10;
	bit = (selected_pin % 10) * 3;

	reg = gpio_base + GPFSEL0_OFFSET + reg_index * 4;

	value = readl(reg);

	value &= ~(0x7U << bit);
	value |= (0x1U << bit);

	writel(value, reg);

	return 0;
}

static ssize_t mygpio_write(struct file *file, const char __user *buf, size_t count, loff_t *offset)
{
	unsigned int selected_pin;
	char value;

	selected_pin = (unsigned int)(unsigned long)file->private_data;

	if (selected_pin == GPIO_NOT_SET)
		return -EINVAL;

	if (copy_from_user(&value, buf, 1))
		return -EFAULT;

	if (value == '1') {
		writel(1U << selected_pin, gpio_base + GPSET0_OFFSET);
	} else if (value == '0') {
		writel(1U << selected_pin, gpio_base + GPCLR0_OFFSET);
	} else {
		return -EINVAL;
	}

	return 1;
}

static int mygpio_release(struct inode *inode, struct file *file)
{
	unsigned int selected_pin;

	unsigned int reg_index;
	unsigned int bit;

	void __iomem *reg;
	u32 value;

	selected_pin = (unsigned int)(unsigned long)file->private_data;

	if (selected_pin <= GPIO_MAX) {
		reg_index = selected_pin / 10;
		bit = (selected_pin % 10) * 3;

		reg = gpio_base + GPFSEL0_OFFSET + reg_index * 4;

		value = readl(reg);
		value &= ~(0x7U << bit);

		writel(value, reg);
	}

	file->private_data = (void *)(unsigned long)GPIO_NOT_SET;

	return 0;
}

module_init(mygpio_init);
module_exit(mygpio_exit);

MODULE_LICENSE("GPL");
MODULE_AUTHOR("22101288");
