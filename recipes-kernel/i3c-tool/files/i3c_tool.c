#include <linux/module.h>
#include <linux/kernel.h>
#include <linux/init.h>
#include <linux/device.h>
#include <linux/platform_device.h>
#include <linux/i3c/master.h>
#include <linux/i3c/device.h>
#include <linux/i3c/ccc.h>
#include <linux/kobject.h>
#include <linux/sysfs.h>
#include <linux/slab.h>
#include <linux/delay.h>
#include <linux/iopoll.h>
#include <linux/pm_runtime.h>

MODULE_LICENSE("GPL");
MODULE_AUTHOR("Antigravity Pair");
MODULE_DESCRIPTION("I3C Low-Speed / 4.8MHz DAA & Debug Tool");

/* Register Offsets */
#define SVC_I3C_MCONFIG      0x000
#define   SVC_I3C_MCONFIG_MASTER_EN BIT(0)
#define   SVC_I3C_MCONFIG_ODSTOP(x) (((x) & 1) << 6)
#define   SVC_I3C_MCONFIG_PPBAUD(x) (((x) & 0xF) << 8)
#define   SVC_I3C_MCONFIG_PPLOW(x)  (((x) & 0xF) << 12)
#define   SVC_I3C_MCONFIG_ODBAUD(x) (((x) & 0xFF) << 16)
#define   SVC_I3C_MCONFIG_ODHPP(x)  (((x) & 1) << 24)

#define SVC_I3C_MCTRL        0x084
#define   SVC_I3C_MCTRL_REQUEST_STOP 2
#define   SVC_I3C_MCTRL_TYPE_I3C 0

#define SVC_I3C_MSTATUS      0x088
#define   SVC_I3C_MSTATUS_STATE(x) ((x) & 0x7)
#define   SVC_I3C_MSTATUS_STATE_IDLE(x) (SVC_I3C_MSTATUS_STATE(x) == 0)
#define   SVC_I3C_MSTATUS_NACKED(x) (((x) >> 5) & 1)

#define SVC_I3C_MERRWARN     0x09C
#define SVC_I3C_MDATACTRL    0x0AC
#define   SVC_I3C_MDATACTRL_FLUSHTB BIT(0)
#define   SVC_I3C_MDATACTRL_FLUSHRB BIT(1)
#define   SVC_I3C_MDATACTRL_UNLOCK_TRIG BIT(31)

#define SVC_I3C_MDYNADDR     0x0E4
#define SVC_I3C_MAX_DEVS     32

struct svc_i3c_regs_save {
	u32 mconfig;
	u32 mdynaddr;
};

/* Complete mirror of struct svc_i3c_master from svc-i3c-master.c */
struct svc_i3c_master_full {
	struct i3c_master_controller base;
	struct device *dev;
	void __iomem *regs;
	struct svc_i3c_regs_save saved_regs;
	u32 free_slots;
	u8 addrs[SVC_I3C_MAX_DEVS];
	struct i3c_dev_desc *descs[SVC_I3C_MAX_DEVS];
	struct work_struct hj_work;
	struct work_struct ibi_work;
	int irq;
	struct clk *pclk;
	struct clk *fclk;
	struct clk *sclk;
	struct {
		struct list_head list;
		void *cur;
		spinlock_t lock;
	} xferqueue;
	struct {
		unsigned int num_slots;
		struct i3c_dev_desc **slots;
		struct i3c_ibi_slot *tbq_slot;
		spinlock_t lock;
	} ibi;
	struct mutex lock;
	u32 mconfig_i3c;
	u32 mconfig_i2c;
};

extern int i3c_master_do_daa(struct i3c_master_controller *master);

static int match_i3c_master(struct device *dev, const void *data)
{
	return dev_name(dev) && !strcmp(dev_name(dev), "44330000.i3c-master");
}

static struct svc_i3c_master_full *get_svc_master(void)
{
	struct device *dev;
	struct platform_device *pdev;
	void *drvdata;

	dev = bus_find_device(&platform_bus_type, NULL, NULL, match_i3c_master);
	if (!dev) {
		pr_err("i3c_tool: 44330000.i3c-master platform device not found\n");
		return NULL;
	}

	pdev = to_platform_device(dev);
	drvdata = platform_get_drvdata(pdev);
	put_device(dev);

	if (!drvdata) {
		pr_err("i3c_tool: drvdata is NULL\n");
		return NULL;
	}

	return (struct svc_i3c_master_full *)drvdata;
}

static u32 calc_mconfig(const char *speed_str)
{
	/* Source clock fclk = 24 MHz, T_fclk = 41.67 ns */
	/* Symmetrical 1.0MHz Open-Drain (t_HIGH = 500ns, ODBAUD=11, ODHPP=0) for 2.2k pull-up */
	u32 ppbaud = 11;
	u32 pplow = 0;

	if (!strcmp(speed_str, "12m")) {
		/* 12.0 MHz Push-Pull (t_HIGH = 41.7ns, t_LOW = 41.7ns) */
		ppbaud = 0;
		pplow = 0;
	} else if (!strcmp(speed_str, "6m")) {
		/* 6.0 MHz Push-Pull (t_HIGH = 83.3ns, t_LOW = 83.3ns) */
		ppbaud = 1;
		pplow = 0;
	} else if (!strcmp(speed_str, "4.8m")) {
		/* 4.8 MHz Push-Pull (t_HIGH = 83.3ns, t_LOW = 125ns) */
		ppbaud = 1;
		pplow = 1;
	} else if (!strcmp(speed_str, "4m")) {
		/* 4.0 MHz Push-Pull (t_HIGH = 125ns, t_LOW = 125ns) */
		ppbaud = 2;
		pplow = 0;
	} else if (!strcmp(speed_str, "3m")) {
		/* 3.0 MHz Push-Pull (t_HIGH = 166.7ns, t_LOW = 166.7ns) */
		ppbaud = 3;
		pplow = 0;
	} else if (!strcmp(speed_str, "2m")) {
		/* 2.0 MHz Push-Pull (t_HIGH = 250ns, t_LOW = 250ns) */
		ppbaud = 5;
		pplow = 0;
	} else {
		/* Default: "1m" Low Speed (1.0 MHz, Symmetrical t_HIGH = 500ns, t_LOW = 500ns) */
		ppbaud = 11;
		pplow = 0;
	}

	return SVC_I3C_MCONFIG_MASTER_EN |
	       SVC_I3C_MCONFIG_PPBAUD(ppbaud) |
	       SVC_I3C_MCONFIG_PPLOW(pplow) |
	       SVC_I3C_MCONFIG_ODBAUD(11) |
	       SVC_I3C_MCONFIG_ODHPP(0) |
	       SVC_I3C_MCONFIG_ODSTOP(1);
}

static char g_current_speed[16] = "1m";

static void svc_reset_and_flush(struct svc_i3c_master_full *m)
{
	writel(0x0FFFFFFF, m->regs + SVC_I3C_MERRWARN);
	writel(SVC_I3C_MDATACTRL_FLUSHTB | SVC_I3C_MDATACTRL_FLUSHRB |
	       SVC_I3C_MDATACTRL_UNLOCK_TRIG, m->regs + SVC_I3C_MDATACTRL);
	udelay(10);
}

static int do_trigger_daa(void)
{
	struct svc_i3c_master_full *m = get_svc_master();
	u32 low_speed_mconfig, status_before, status_after, err_after;
	int ret, pm_ret;

	if (!m)
		return -ENODEV;

	pm_ret = pm_runtime_resume_and_get(m->dev);
	if (pm_ret < 0) {
		pr_err("i3c_tool: pm_runtime_resume_and_get failed: %d\n", pm_ret);
		return pm_ret;
	}

	/* DAA always uses safe 1.0MHz (500ns t_HIGH) Open-Drain timing */
	low_speed_mconfig = calc_mconfig("1m");
	pr_info("i3c_tool: Applying safe [1m] MCONFIG=0x%08X before DAA...\n",
		low_speed_mconfig);

	m->mconfig_i3c = low_speed_mconfig;
	writel(low_speed_mconfig, m->regs + SVC_I3C_MCONFIG);
	svc_reset_and_flush(m);

	status_before = readl(m->regs + SVC_I3C_MSTATUS);
	pr_info("i3c_tool: Pre-DAA MSTATUS=0x%08X\n", status_before);

	pr_info("i3c_tool: Calling i3c_master_do_daa()...\n");
	ret = i3c_master_do_daa(&m->base);

	status_after = readl(m->regs + SVC_I3C_MSTATUS);
	err_after = readl(m->regs + SVC_I3C_MERRWARN);
	pr_info("i3c_tool: Post-DAA ret=%d, MSTATUS=0x%08X (State=%d, Nacked=%d), MERRWARN=0x%08X\n",
		ret, status_after, SVC_I3C_MSTATUS_STATE(status_after),
		SVC_I3C_MSTATUS_NACKED(status_after), err_after);

	/* Restore configured target speed (e.g. 4m, 6m, 12m) if not 1m */
	if (strcmp(g_current_speed, "1m") != 0) {
		u32 op_mconfig = calc_mconfig(g_current_speed);
		m->mconfig_i3c = op_mconfig;
		writel(op_mconfig, m->regs + SVC_I3C_MCONFIG);
		pr_info("i3c_tool: Configured operating speed [%s] MCONFIG=0x%08X after DAA\n",
			g_current_speed, op_mconfig);
	}

	pm_runtime_mark_last_busy(m->dev);
	pm_runtime_put_autosuspend(m->dev);

	return ret;
}


static int do_send_rstdaa(void)
{
	struct svc_i3c_master_full *m = get_svc_master();
	struct i3c_ccc_cmd_dest dest = {
		.addr = 0x7E,
		.payload = { .len = 0, .data = NULL },
	};
	struct i3c_ccc_cmd ccc = {
		.rnw = 0,
		.id = 0x06, /* Broadcast RSTDAA */
		.ndests = 1,
		.dests = &dest,
	};
	int ret;

	if (!m)
		return -ENODEV;

	pr_info("i3c_tool: Sending Broadcast RSTDAA (CCC 0x06)...\n");
	ret = m->base.ops->send_ccc_cmd(&m->base, &ccc);
	pr_info("i3c_tool: RSTDAA returned %d, ccc.err=%d\n", ret, ccc.err);
	return ret;
}

/* Sysfs Attributes */
static ssize_t trigger_daa_store(struct kobject *kobj, struct kobj_attribute *attr,
				 const char *buf, size_t count)
{
	int ret = do_trigger_daa();
	return ret < 0 ? ret : count;
}

static ssize_t trigger_daa_show(struct kobject *kobj, struct kobj_attribute *attr,
				char *buf)
{
	return sprintf(buf, "Echo 1 to trigger DAA (current speed: %s)\n", g_current_speed);
}
static struct kobj_attribute daa_attr = __ATTR(trigger_daa, 0644, trigger_daa_show, trigger_daa_store);

static ssize_t set_speed_store(struct kobject *kobj, struct kobj_attribute *attr,
			       const char *buf, size_t count)
{
	char s[16];
	struct svc_i3c_master_full *m;
	u32 val;
	int pm_ret;

	if (sscanf(buf, "%15s", s) != 1)
		return -EINVAL;

	m = get_svc_master();
	if (!m)
		return -ENODEV;

	pm_ret = pm_runtime_resume_and_get(m->dev);
	if (pm_ret < 0) {
		pr_err("i3c_tool: pm_runtime_resume_and_get failed: %d\n", pm_ret);
		return pm_ret;
	}

	val = calc_mconfig(s);
	strncpy(g_current_speed, s, sizeof(g_current_speed) - 1);
	m->mconfig_i3c = val;
	writel(val, m->regs + SVC_I3C_MCONFIG);

	pm_runtime_mark_last_busy(m->dev);
	pm_runtime_put_autosuspend(m->dev);

	pr_info("i3c_tool: Speed set to [%s], MCONFIG=0x%08X\n", g_current_speed, val);
	return count;
}

static ssize_t set_speed_show(struct kobject *kobj, struct kobj_attribute *attr,
			      char *buf)
{
	return sprintf(buf, "Current speed: %s (Available: 1m, 2m, 3m, 4m, 4.8m, 6m, 12m)\n", g_current_speed);
}
static struct kobj_attribute speed_attr = __ATTR(set_speed, 0644, set_speed_show, set_speed_store);

static ssize_t send_rstdaa_store(struct kobject *kobj, struct kobj_attribute *attr,
				 const char *buf, size_t count)
{
	int ret = do_send_rstdaa();
	return ret < 0 ? ret : count;
}

static ssize_t send_rstdaa_show(struct kobject *kobj, struct kobj_attribute *attr,
				char *buf)
{
	return sprintf(buf, "Echo 1 to send Broadcast RSTDAA\n");
}
static struct kobj_attribute rstdaa_attr = __ATTR(send_rstdaa, 0644, send_rstdaa_show, send_rstdaa_store);

static ssize_t dump_regs_show(struct kobject *kobj, struct kobj_attribute *attr,
			      char *buf)
{
	struct svc_i3c_master_full *m = get_svc_master();
	ssize_t off = 0;
	int pm_ret;

	if (!m)
		return sprintf(buf, "Error: Master not found\n");

	pm_ret = pm_runtime_resume_and_get(m->dev);
	if (pm_ret < 0)
		return sprintf(buf, "Error: pm_runtime_resume_and_get failed (%d)\n", pm_ret);

	off += sprintf(buf + off, "=== Silvaco I3C Master Registers ===\n");
	off += sprintf(buf + off, "  MCONFIG   (0x000): 0x%08X\n", readl(m->regs + SVC_I3C_MCONFIG));
	off += sprintf(buf + off, "  MCTRL     (0x084): 0x%08X\n", readl(m->regs + SVC_I3C_MCTRL));
	off += sprintf(buf + off, "  MSTATUS   (0x088): 0x%08X\n", readl(m->regs + SVC_I3C_MSTATUS));
	off += sprintf(buf + off, "  MERRWARN  (0x09C): 0x%08X\n", readl(m->regs + SVC_I3C_MERRWARN));
	off += sprintf(buf + off, "  MDATACTRL (0x0AC): 0x%08X\n", readl(m->regs + SVC_I3C_MDATACTRL));
	off += sprintf(buf + off, "  MDYNADDR  (0x0E4): 0x%08X\n", readl(m->regs + SVC_I3C_MDYNADDR));
	off += sprintf(buf + off, "  mconfig_i3c (cached): 0x%08X\n", m->mconfig_i3c);
	off += sprintf(buf + off, "  mconfig_i2c (cached): 0x%08X\n", m->mconfig_i2c);

	pm_runtime_mark_last_busy(m->dev);
	pm_runtime_put_autosuspend(m->dev);

	return off;
}
static struct kobj_attribute dump_attr = __ATTR(dump_regs, 0444, dump_regs_show, NULL);


/* STM32 I3C Client Driver */
static struct i3c_device *g_stm32_dev;

static int stm32_probe(struct i3c_device *i3cdev)
{
	struct i3c_device_info info;

	i3c_device_get_info(i3cdev, &info);
	dev_info(&i3cdev->dev, ">>> STM32 Target Discovered! DynAddr: 0x%02X, PID: 0x%llX, BCR: 0x%02X, DCR: 0x%02X <<<\n",
		 info.dyn_addr, info.pid, info.bcr, info.dcr);
	g_stm32_dev = i3cdev;
	return 0;
}

static void stm32_remove(struct i3c_device *i3cdev)
{
	dev_info(&i3cdev->dev, "STM32 Target Removed\n");
	if (g_stm32_dev == i3cdev)
		g_stm32_dev = NULL;
}

static const struct i3c_device_id stm32_ids[] = {
	{ .match_flags = I3C_MATCH_MANUF, .manuf_id = 0x0104 },
	{ .match_flags = I3C_MATCH_DCR,   .dcr = 0x00 },
	{ },
};
MODULE_DEVICE_TABLE(i3c, stm32_ids);

static struct i3c_driver stm32_driver = {
	.driver = {
		.name = "stm32_i3c_client",
	},
	.id_table = stm32_ids,
	.probe = stm32_probe,
	.remove = stm32_remove,
};

static u8 g_read_reg = 0x00;
static u16 g_read_count = 16;

static ssize_t read_regs_store(struct kobject *kobj, struct kobj_attribute *attr,
			       const char *buf, size_t count)
{
	unsigned int reg = 0, num = 16;

	if (sscanf(buf, "%x %u", &reg, &num) >= 1) {
		g_read_reg = (u8)reg;
		g_read_count = (num > 64 || num == 0) ? 16 : (u16)num;
		pr_info("i3c_tool: Next read set to reg=0x%02X, count=%u\n", g_read_reg, g_read_count);
	}
	return count;
}

static ssize_t read_regs_show(struct kobject *kobj, struct kobj_attribute *attr,
			      char *buf)
{
	struct i3c_priv_xfer xfers[2];
	u8 reg_addr = g_read_reg;
	u8 rx_data[64] = {0};
	int ret, i;
	ssize_t off = 0;

	if (!g_stm32_dev)
		return sprintf(buf, "STM32 device not bound yet\n");

	xfers[0].rnw = 0;
	xfers[0].len = 1;
	xfers[0].data.out = &reg_addr;

	xfers[1].rnw = 1;
	xfers[1].len = g_read_count;
	xfers[1].data.in = rx_data;

	ret = i3c_device_do_priv_xfers(g_stm32_dev, xfers, 2);
	if (ret)
		return sprintf(buf, "Error: i3c_device_do_priv_xfers failed (%d)\n", ret);

	off += sprintf(buf + off, "STM32 Reg 0x%02X..0x%02X (%u bytes):\n  HEX  : ",
		       g_read_reg, g_read_reg + g_read_count - 1, g_read_count);
	for (i = 0; i < g_read_count; i++)
		off += sprintf(buf + off, "%02X ", rx_data[i]);
	off += sprintf(buf + off, "\n  ASCII: ");
	for (i = 0; i < g_read_count; i++) {
		char c = (char)rx_data[i];
		off += sprintf(buf + off, "%c", (c >= 32 && c <= 126) ? c : '.');
	}
	off += sprintf(buf + off, "\n");

	return off;
}
static struct kobj_attribute read_attr = __ATTR(read_regs, 0644, read_regs_show, read_regs_store);

static ssize_t write_reg_store(struct kobject *kobj, struct kobj_attribute *attr,
			       const char *buf, size_t count)
{
	struct i3c_priv_xfer xfer;
	unsigned int reg = 0, val = 0;
	u8 tx_buf[2];
	int ret;

	if (sscanf(buf, "%x %x", &reg, &val) != 2)
		return -EINVAL;

	if (!g_stm32_dev) {
		pr_err("i3c_tool: write_reg error: STM32 not bound\n");
		return -ENODEV;
	}

	tx_buf[0] = (u8)reg;
	tx_buf[1] = (u8)val;

	xfer.rnw = 0;
	xfer.len = 2;
	xfer.data.out = tx_buf;

	ret = i3c_device_do_priv_xfers(g_stm32_dev, &xfer, 1);
	if (ret) {
		pr_err("i3c_tool: write_reg failed: %d\n", ret);
		return ret;
	}

	pr_info("i3c_tool: Successfully wrote STM32 Reg 0x%02X = 0x%02X\n", (u8)reg, (u8)val);
	return count;
}

static ssize_t write_reg_show(struct kobject *kobj, struct kobj_attribute *attr,
			      char *buf)
{
	return sprintf(buf, "Usage: echo '<hex_reg> <hex_val>' > write_reg (e.g. echo '0x20 0xAA' > write_reg)\n");
}
static struct kobj_attribute write_attr = __ATTR(write_reg, 0644, write_reg_show, write_reg_store);

static struct kobject *i3c_kobj;

static int __init i3c_tool_init(void)
{
	int ret;

	pr_info("i3c_tool: initializing module (speed=%s)...\n", g_current_speed);

	ret = i3c_driver_register(&stm32_driver);
	if (ret)
		pr_warn("i3c_tool: i3c_driver_register returned %d\n", ret);

	i3c_kobj = kobject_create_and_add("i3c_tool", kernel_kobj);
	if (i3c_kobj) {
		sysfs_create_file(i3c_kobj, &daa_attr.attr);
		sysfs_create_file(i3c_kobj, &speed_attr.attr);
		sysfs_create_file(i3c_kobj, &rstdaa_attr.attr);
		sysfs_create_file(i3c_kobj, &dump_attr.attr);
		sysfs_create_file(i3c_kobj, &read_attr.attr);
		sysfs_create_file(i3c_kobj, &write_attr.attr);
	}

	/* Immediately trigger DAA at low speed 1.0MHz upon insmod */
	do_trigger_daa();

	return 0;
}

static void __exit i3c_tool_exit(void)
{
	pr_info("i3c_tool: exiting module...\n");
	if (i3c_kobj) {
		sysfs_remove_file(i3c_kobj, &daa_attr.attr);
		sysfs_remove_file(i3c_kobj, &speed_attr.attr);
		sysfs_remove_file(i3c_kobj, &rstdaa_attr.attr);
		sysfs_remove_file(i3c_kobj, &dump_attr.attr);
		sysfs_remove_file(i3c_kobj, &read_attr.attr);
		sysfs_remove_file(i3c_kobj, &write_attr.attr);
		kobject_put(i3c_kobj);
	}
	i3c_driver_unregister(&stm32_driver);
}

module_init(i3c_tool_init);
module_exit(i3c_tool_exit);
