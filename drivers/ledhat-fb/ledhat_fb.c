#include <linux/delay.h>
#include <linux/fb.h>
#include <linux/gpio/consumer.h>
#include <linux/kthread.h>
#include <linux/mm.h>
#include <linux/module.h>
#include <linux/sched.h>
#include <linux/slab.h>
#include <linux/spi/spi.h>

#define LEDHAT_W	16
#define LEDHAT_H	8
#define LEDHAT_BITS	7
#define LEDHAT_WORDS	(LEDHAT_H << LEDHAT_BITS)

struct ledhat {
	struct spi_device *spi;
	struct gpio_desc *oe;
	struct task_struct *thread;
	u8 *vmem;
	__be32 *tx;
};

static void ledhat_build_frame(struct ledhat *lh)
{
	__be32 *out = lh->tx;
	unsigned int r, c, b, k;

	for (r = 0; r < LEDHAT_H; r++) {
		const u8 *line = lh->vmem + (LEDHAT_H - 1 - r) * LEDHAT_W;
		u8 lvl[LEDHAT_W];

		for (c = 0; c < LEDHAT_W; c++) {
			unsigned int v = line[LEDHAT_W - 1 - c];

			lvl[c] = v * v >> (16 - LEDHAT_BITS);	/* gamma 2 */
		}
		for (b = 0; b < LEDHAT_BITS; b++) {
			u32 word = BIT(16 + r);

			for (c = 0; c < LEDHAT_W; c++)
				if (lvl[c] & BIT(b))
					word |= BIT(c);
			for (k = 0; k < BIT(b); k++)
				*out++ = cpu_to_be32(word);
		}
		*out++ = 0;
	}
}

static int ledhat_thread(void *data)
{
	struct ledhat *lh = data;
	int ret;

	sched_set_fifo_low(current);

	while (!kthread_should_stop()) {
		ledhat_build_frame(lh);
		ret = spi_write(lh->spi, lh->tx, LEDHAT_WORDS * sizeof(*lh->tx));
		gpiod_set_value_cansleep(lh->oe, !ret);
		if (ret) {
			dev_err_ratelimited(&lh->spi->dev, "SPI write failed: %d\n", ret);
			msleep(100);
		}
	}
	gpiod_set_value_cansleep(lh->oe, 0);
	return 0;
}

static int ledhat_mmap(struct fb_info *info, struct vm_area_struct *vma)
{
	struct page *page = virt_to_page(info->screen_buffer);

	return vm_map_pages_zero(vma, &page, 1);
}

static void ledhat_destroy(struct fb_info *info)
{
	struct ledhat *lh = info->par;

	kfree(lh->tx);
	free_page((unsigned long)lh->vmem);
	framebuffer_release(info);
}

static const struct fb_ops ledhat_fbops = {
	.owner		= THIS_MODULE,
	__FB_DEFAULT_SYSMEM_OPS_RDWR,
	__FB_DEFAULT_SYSMEM_OPS_DRAW,
	.fb_mmap	= ledhat_mmap,
	.fb_destroy	= ledhat_destroy,
};

static const struct fb_fix_screeninfo ledhat_fix = {
	.id		= "ledhat",
	.type		= FB_TYPE_PACKED_PIXELS,
	.visual		= FB_VISUAL_STATIC_PSEUDOCOLOR,
	.line_length	= LEDHAT_W,
	.smem_len	= LEDHAT_W * LEDHAT_H,
};

static const struct fb_var_screeninfo ledhat_var = {
	.xres		= LEDHAT_W,
	.yres		= LEDHAT_H,
	.xres_virtual	= LEDHAT_W,
	.yres_virtual	= LEDHAT_H,
	.bits_per_pixel	= 8,
	.grayscale	= 1,
	.red		= { .length = 8 },
	.green		= { .length = 8 },
	.blue		= { .length = 8 },
};

static int ledhat_probe(struct spi_device *spi)
{
	struct gpio_desc *oe;
	struct fb_info *info;
	struct ledhat *lh;
	int ret;

	oe = devm_gpiod_get(&spi->dev, "oe", GPIOD_OUT_LOW);
	if (IS_ERR(oe))
		return PTR_ERR(oe);

	info = framebuffer_alloc(sizeof(*lh), &spi->dev);
	if (!info)
		return -ENOMEM;
	lh = info->par;
	lh->spi = spi;
	lh->oe = oe;
	lh->vmem = (u8 *)get_zeroed_page(GFP_KERNEL);
	lh->tx = kmalloc_array(LEDHAT_WORDS, sizeof(*lh->tx), GFP_KERNEL);
	if (!lh->vmem || !lh->tx) {
		ret = -ENOMEM;
		goto err;
	}

	info->fbops = &ledhat_fbops;
	info->fix = ledhat_fix;
	info->var = ledhat_var;
	info->flags = FBINFO_VIRTFB;
	info->screen_buffer = lh->vmem;
	ret = register_framebuffer(info);
	if (ret)
		goto err;

	lh->thread = kthread_run(ledhat_thread, lh, "ledhat");
	if (IS_ERR(lh->thread)) {
		unregister_framebuffer(info);
		return PTR_ERR(lh->thread);
	}
	spi_set_drvdata(spi, info);
	dev_info(&spi->dev, "fb%d: 16x8 LED matrix\n", info->node);
	return 0;

err:
	ledhat_destroy(info);
	return ret;
}

static void ledhat_shutdown(struct spi_device *spi)
{
	struct fb_info *info = spi_get_drvdata(spi);
	struct ledhat *lh = info->par;

	if (lh->thread)
		kthread_stop(lh->thread);
	lh->thread = NULL;
}

static void ledhat_remove(struct spi_device *spi)
{
	ledhat_shutdown(spi);
	unregister_framebuffer(spi_get_drvdata(spi));
}

static const struct of_device_id ledhat_of_match[] = {
	{ .compatible = "team1,ledhat-8x16" },
	{ }
};
MODULE_DEVICE_TABLE(of, ledhat_of_match);

static const struct spi_device_id ledhat_spi_ids[] = {
	{ "ledhat-8x16" },
	{ }
};
MODULE_DEVICE_TABLE(spi, ledhat_spi_ids);

static struct spi_driver ledhat_driver = {
	.driver = {
		.name		= "ledhat-fb",
		.of_match_table	= ledhat_of_match,
	},
	.id_table	= ledhat_spi_ids,
	.probe		= ledhat_probe,
	.remove		= ledhat_remove,
	.shutdown	= ledhat_shutdown,
};
module_spi_driver(ledhat_driver);

MODULE_DESCRIPTION("Framebuffer driver for the 8x16 LED matrix HAT");
MODULE_LICENSE("GPL");
