// SPDX-License-Identifier: GPL-2.0
/*
 * Copyright (C) 2026 GIS / JBD
 * JBD2520 (Roadrunner Gen II) I2C Device Driver
 *
 * NOTE: AVEE (-2.2V) negative supply control is COMMENTED OUT in this version
 * as requested, to allow safe voltage verification and preliminary I2C probing.
 *
 * Thermal Safety: When temperature on ANY channel (R, G, B) exceeds 50.00°C,
 * AVEE is immediately shut off to protect the MicroLED panels.
 */

#include <linux/module.h>
#include <linux/init.h>
#include <linux/i2c.h>
#include <linux/fs.h>
#include <linux/uaccess.h>
#include <linux/cdev.h>
#include <linux/device.h>
#include <linux/mutex.h>
#include <linux/sysfs.h>
#include <linux/kernel.h>
#include <linux/string.h>
#include <linux/slab.h>
#include <linux/delay.h>
#include <linux/gpio/consumer.h>

#define DRV_NAME "i2c-jbd2520"
#define CLASS_NAME "gis_jbd2520"

#define JBD2520_I2C_ADDR_BROADCAST 0x50
#define JBD2520_I2C_ADDR_RED       0x51
#define JBD2520_I2C_ADDR_GREEN     0x52
#define JBD2520_I2C_ADDR_BLUE      0x53

/* JBD2520 Standard DCS / Command Set (8-bit addressing) */
#define CMD_NOP         0x00
#define CMD_SWRESET     0x01
#define CMD_RDID        0x04
#define CMD_RDDPM       0x0A
#define CMD_RDDIM       0x0D
#define CMD_SLPIN       0x10
#define CMD_SLPOUT      0x11
#define CMD_DISPOFF     0x28
#define CMD_DISPON      0x29
#define CMD_REDON       0x91
#define CMD_GREENON     0x92
#define CMD_BLUEON      0x93
#define CMD_REDOFF      0x94
#define CMD_GREENOFF    0x95
#define CMD_BLUEOFF     0x96
#define CMD_TXSEL       0x97
#define CMD_LV2_KEY     0xF0
#define CMD_PANEL_UPD   0xF4
#define CMD_GLBC        0xBA
#define CMD_TEMP_CTRL   0xD7
#define CMD_TEMP_STATE  0xD8

#define JBD2520_THERMAL_CUTOFF_TEMP_X100 5000 /* 50.00°C threshold */

struct jbd2520_priv {
	struct i2c_client *client;
	struct gpio_desc *gpiod_avdd;   /* AVDD 1.2V (GPIO2_IO03) */
	struct gpio_desc *gpiod_avee;   /* AVEE -2.2V (GPIO2_IO04) */
	struct gpio_desc *gpiod_reset;  /* RESX (GPIO2_IO24, Active Low) */
	struct mutex lock;
	uint8_t curr_reg;
	bool avee_enabled;
};

static struct jbd2520_priv *g_priv = NULL;
static dev_t jbd2520_dev_num;
static struct cdev jbd2520_cdev;
static struct class *jbd2520_class = NULL;

/* =========================================================================
 * I2C Low-level Communication Functions (Standard 8-bit addressing)
 * ========================================================================= */

static int jbd2520_i2c_write_cmd(struct i2c_client *client, uint8_t cmd)
{
	struct i2c_msg msg;
	uint8_t buf[1] = { cmd };

	if (!client || !client->adapter)
		return -ENODEV;

	msg.addr = client->addr;
	msg.flags = 0;
	msg.len = 1;
	msg.buf = buf;

	return (i2c_transfer(client->adapter, &msg, 1) == 1) ? 0 : -EIO;
}

static int jbd2520_i2c_write_reg(struct i2c_client *client, uint8_t reg, uint8_t val)
{
	struct i2c_msg msg;
	uint8_t buf[2] = { reg, val };

	if (!client || !client->adapter)
		return -ENODEV;

	msg.addr = client->addr;
	msg.flags = 0;
	msg.len = 2;
	msg.buf = buf;

	return (i2c_transfer(client->adapter, &msg, 1) == 1) ? 0 : -EIO;
}

static int jbd2520_i2c_write_block(struct i2c_client *client, uint8_t cmd,
				   const uint8_t *payload, size_t len)
{
	struct i2c_msg msg;
	uint8_t *buf;
	int ret;

	if (!client || !client->adapter)
		return -ENODEV;

	buf = kmalloc(1 + len, GFP_KERNEL);
	if (!buf)
		return -ENOMEM;

	buf[0] = cmd;
	if (len > 0 && payload)
		memcpy(&buf[1], payload, len);

	msg.addr = client->addr;
	msg.flags = 0;
	msg.len = 1 + len;
	msg.buf = buf;

	ret = i2c_transfer(client->adapter, &msg, 1);
	kfree(buf);

	return (ret == 1) ? 0 : -EIO;
}

static int jbd2520_i2c_read_reg_bytes(struct i2c_client *client, uint8_t reg,
				     uint8_t *val, size_t len)
{
	struct i2c_msg msgs[2];

	if (!client || !client->adapter)
		return -ENODEV;

	/* Stage 1: Write command / register address */
	msgs[0].addr = client->addr;
	msgs[0].flags = 0;
	msgs[0].len = 1;
	msgs[0].buf = &reg;

	/* Stage 2: Read payload using Repeated Start */
	msgs[1].addr = client->addr;
	msgs[1].flags = I2C_M_RD;
	msgs[1].len = len;
	msgs[1].buf = val;

	return (i2c_transfer(client->adapter, msgs, 2) == 2) ? 0 : -EIO;
}

/* =========================================================================
 * Power Sequencing (AVEE is deliberately commented out as requested)
 * ========================================================================= */

static void jbd2520_power_on(struct jbd2520_priv *priv)
{
	if (!priv)
		return;

	pr_info("[JBD2520] Starting power-on sequence...\n");

	/* 0. Initial state: AVDD LOW, AVEE LOW, RESX asserted (Physical 0V) */
	if (priv->gpiod_avdd)
		gpiod_set_value_cansleep(priv->gpiod_avdd, 0);
	if (priv->gpiod_avee)
		gpiod_set_value_cansleep(priv->gpiod_avee, 0);
	if (priv->gpiod_reset)
		gpiod_set_value_cansleep(priv->gpiod_reset, 1); /* Physical 0V */
	msleep(50);

	/* 1. Turn ON AVDD (1.2V) */
	if (priv->gpiod_avdd) {
		gpiod_set_value_cansleep(priv->gpiod_avdd, 1);
		pr_info("[JBD2520] AVDD (1.2V) turned ON\n");
	}
	msleep(10); /* Datasheet: wait > 2ms */

	/* 
	 * 2. Turn ON AVEE (-2.2V)
	 * ====================================================================
	 * 【注意】依使用者明確指示：
	 * 在此除錯階段先將 AVEE 註解掉，供工程師先行量測 AVDD(1.2V)/VDDIO(1.8V)
	 * 並確認 I2C 通訊正常，避免在硬體未驗證情況下開啟負壓。
	 * ====================================================================
	 *
	 * if (priv->gpiod_avee) {
	 *     msleep(5);
	 *     gpiod_set_value_cansleep(priv->gpiod_avee, 1);
	 *     priv->avee_enabled = true;
	 *     pr_info("[JBD2520] AVEE (-2.2V) turned ON\n");
	 * }
	 */
	pr_info("[JBD2520] AVEE (-2.2V) is temporarily COMMENTED OUT as requested for initial voltage & I2C test.\n");

	/* 3. Release Reset (RESX: High -> Low pulse -> High) */
	if (priv->gpiod_reset) {
		gpiod_set_value_cansleep(priv->gpiod_reset, 0); /* Physical 1.8V */
		msleep(20);
		gpiod_set_value_cansleep(priv->gpiod_reset, 1); /* Assert (0V) */
		msleep(10);
		gpiod_set_value_cansleep(priv->gpiod_reset, 0); /* Release (1.8V) */
		msleep(20);
		pr_info("[JBD2520] RESX Reset cycle completed (Active High)\n");
	}

	pr_info("[JBD2520] Power-on sequence completed.\n");
}

static void jbd2520_power_off(struct jbd2520_priv *priv)
{
	if (!priv)
		return;

	pr_info("[JBD2520] Starting power-off sequence...\n");

	/* 1. Assert Reset */
	if (priv->gpiod_reset)
		gpiod_set_value_cansleep(priv->gpiod_reset, 1); /* Physical 0V */
	msleep(10);

	/* 2. Turn OFF AVEE */
	if (priv->gpiod_avee) {
		gpiod_set_value_cansleep(priv->gpiod_avee, 0);
		priv->avee_enabled = false;
		pr_info("[JBD2520] AVEE turned OFF\n");
	}
	msleep(10);

	/* 3. Turn OFF AVDD */
	if (priv->gpiod_avdd) {
		gpiod_set_value_cansleep(priv->gpiod_avdd, 0);
		pr_info("[JBD2520] AVDD turned OFF\n");
	}

	pr_info("[JBD2520] Power-off sequence completed.\n");
}

/* =========================================================================
 * Temperature Reading & Thermal Cutoff Functionality
 *
 * 1. Read Timing: Parallel ADC trigger -> msleep(10) -> Read R/G/B (identical to JBD4040)
 * 2. Format: R: xx.xx \n G: xx.xx \n B: xx.xx (identical to JBD4040)
 * 3. Thermal Protection: If ANY channel exceeds 50.00°C, cut off AVEE immediately!
 * ========================================================================= */

static int jbd2520_read_channel_temp_raw(struct i2c_adapter *adap, uint8_t dev_addr, int *temp_x100)
{
	uint8_t reg = CMD_TEMP_STATE;
	uint8_t adc_val = 0;
	struct i2c_msg msgs[2];

	if (!adap)
		return -ENODEV;

	msgs[0].addr = dev_addr;
	msgs[0].flags = 0;
	msgs[0].len = 1;
	msgs[0].buf = &reg;

	msgs[1].addr = dev_addr;
	msgs[1].flags = I2C_M_RD;
	msgs[1].len = 1;
	msgs[1].buf = &adc_val;

	if (i2c_transfer(adap, msgs, 2) != 2)
		return -EIO;

	/*
	 * JBD2520 Datasheet Section 10.1.10 (D8h TEMP_STATE):
	 * ADC = 98 -> 0°C, 1 LSB = 1°C.
	 * Temperature (°C) = ADC - 98
	 * temp_x100 = (ADC - 98) * 100
	 */
	*temp_x100 = ((int)adc_val - 98) * 100;
	return 0;
}

static ssize_t temperature_show(struct device *dev, struct device_attribute *attr, char *buf)
{
	struct jbd2520_priv *priv = dev_get_drvdata(dev);
	struct i2c_adapter *adap;
	int tempR = 0, tempG = 0, tempB = 0;
	int retR = -1, retG = -1, retB = -1;
	ssize_t count = 0;
	int int_part, frac_part;
	bool thermal_alert = false;
	uint8_t ctrl_trig[2] = { CMD_TEMP_CTRL, 0x11 }; /* TS_MODE=1, TS_CMD_ON=1 */
	uint8_t ctrl_stop[2] = { CMD_TEMP_CTRL, 0x00 };
	struct i2c_msg msg_trig = {
		.addr = JBD2520_I2C_ADDR_BROADCAST,
		.flags = 0,
		.len = 2,
		.buf = ctrl_trig,
	};
	struct i2c_msg msg_stop = {
		.addr = JBD2520_I2C_ADDR_BROADCAST,
		.flags = 0,
		.len = 2,
		.buf = ctrl_stop,
	};

	if (!priv || !priv->client || !priv->client->adapter)
		return -ENODEV;

	adap = priv->client->adapter;
	mutex_lock(&priv->lock);

	/* 1. 平行下達量測指令：透過廣播位址 (0x50) 同時向三個面板下發 ADC 量測觸發 */
	i2c_transfer(adap, &msg_trig, 1);

	/* 2. 等待 10ms (與 JBD4040 讀取時間完全一致)，等待所有面板 ADC 轉換完成 */
	msleep(10);

	/* 3. 分別讀取三個獨立面板 (0x51: Red, 0x52: Green, 0x53: Blue) 的溫度 */
	retR = jbd2520_read_channel_temp_raw(adap, JBD2520_I2C_ADDR_RED, &tempR);
	retG = jbd2520_read_channel_temp_raw(adap, JBD2520_I2C_ADDR_GREEN, &tempG);
	retB = jbd2520_read_channel_temp_raw(adap, JBD2520_I2C_ADDR_BLUE, &tempB);

	/* 4. 關閉溫度量測功能以節省功耗 */
	i2c_transfer(adap, &msg_stop, 1);

	/* 
	 * 5. 【過溫保護 (Thermal Protection)】
	 * 當任一通道溫度超過 50.00°C 時，立即緊急斷開 AVEE 負壓！
	 */
	if ((retR == 0 && tempR > JBD2520_THERMAL_CUTOFF_TEMP_X100) ||
	    (retG == 0 && tempG > JBD2520_THERMAL_CUTOFF_TEMP_X100) ||
	    (retB == 0 && tempB > JBD2520_THERMAL_CUTOFF_TEMP_X100)) {
		thermal_alert = true;
		if (priv->gpiod_avee) {
			gpiod_set_value_cansleep(priv->gpiod_avee, 0);
			priv->avee_enabled = false;
		}
		pr_emerg("[JBD2520 EMERGENCY THERMAL CUTOFF]: Over-temperature detected (>50.00°C)! AVEE CUT OFF IMMEDIATELY! (R=%d.%02d°C, G=%d.%02d°C, B=%d.%02d°C)\n",
			 tempR / 100, abs(tempR % 100),
			 tempG / 100, abs(tempG % 100),
			 tempB / 100, abs(tempB % 100));
	}

	mutex_unlock(&priv->lock);

	/* 6. 格式化輸出，格式與 JBD4040 完全一致 */

	/* 處理 Red */
	count += scnprintf(buf + count, PAGE_SIZE - count, "R: ");
	if (retR == 0) {
		int_part = tempR / 100;
		frac_part = abs(tempR % 100);
		if (tempR < 0 && int_part == 0)
			count += scnprintf(buf + count, PAGE_SIZE - count, "-0.%02d\n", frac_part);
		else
			count += scnprintf(buf + count, PAGE_SIZE - count, "%d.%02d\n", int_part, frac_part);
	} else {
		count += scnprintf(buf + count, PAGE_SIZE - count, "Error\n");
	}

	/* 處理 Green */
	count += scnprintf(buf + count, PAGE_SIZE - count, "G: ");
	if (retG == 0) {
		int_part = tempG / 100;
		frac_part = abs(tempG % 100);
		if (tempG < 0 && int_part == 0)
			count += scnprintf(buf + count, PAGE_SIZE - count, "-0.%02d\n", frac_part);
		else
			count += scnprintf(buf + count, PAGE_SIZE - count, "%d.%02d\n", int_part, frac_part);
	} else {
		count += scnprintf(buf + count, PAGE_SIZE - count, "Error\n");
	}

	/* 處理 Blue */
	count += scnprintf(buf + count, PAGE_SIZE - count, "B: ");
	if (retB == 0) {
		int_part = tempB / 100;
		frac_part = abs(tempB % 100);
		if (tempB < 0 && int_part == 0)
			count += scnprintf(buf + count, PAGE_SIZE - count, "-0.%02d\n", frac_part);
		else
			count += scnprintf(buf + count, PAGE_SIZE - count, "%d.%02d\n", int_part, frac_part);
	} else {
		count += scnprintf(buf + count, PAGE_SIZE - count, "Error\n");
	}

	if (thermal_alert) {
		count += scnprintf(buf + count, PAGE_SIZE - count, "WARNING: Temperature exceeded 50.00°C! AVEE shut down!\n");
	}

	return count;
}
static DEVICE_ATTR_RO(temperature);

/* =========================================================================
 * Other Sysfs Attributes for Board-level Testing & Voltage Verification
 * ========================================================================= */

static ssize_t rdid_show(struct device *dev, struct device_attribute *attr, char *buf)
{
	struct jbd2520_priv *priv = dev_get_drvdata(dev);
	uint8_t id[3] = {0};
	int ret;

	if (!priv || !priv->client)
		return -ENODEV;

	mutex_lock(&priv->lock);
	ret = jbd2520_i2c_read_reg_bytes(priv->client, CMD_RDID, id, 3);
	mutex_unlock(&priv->lock);

	if (ret < 0)
		return scnprintf(buf, PAGE_SIZE, "ERROR: I2C read RDID (0x04) failed (%d)\n", ret);

	return scnprintf(buf, PAGE_SIZE, "Maker ID (ID1): 0x%02X\nSoC/Module Ver (ID2): 0x%02X\nProject Name (ID3): 0x%02X\n",
			 id[0], id[1], id[2]);
}
static DEVICE_ATTR_RO(rdid);

static ssize_t power_state_show(struct device *dev, struct device_attribute *attr, char *buf)
{
	struct jbd2520_priv *priv = dev_get_drvdata(dev);
	uint8_t dpm = 0;
	int ret;

	if (!priv || !priv->client)
		return -ENODEV;

	mutex_lock(&priv->lock);
	ret = jbd2520_i2c_read_reg_bytes(priv->client, CMD_RDDPM, &dpm, 1);
	mutex_unlock(&priv->lock);

	if (ret < 0)
		return scnprintf(buf, PAGE_SIZE, "ERROR: I2C read RDDPM (0x0A) failed (%d)\n", ret);

	return scnprintf(buf, PAGE_SIZE, "Display Power Mode (0x0A): 0x%02X (Sleep: %s, Display: %s)\n",
			 dpm,
			 (dpm & 0x10) ? "Sleep Out" : "Sleep In",
			 (dpm & 0x04) ? "Display ON" : "Display OFF");
}
static DEVICE_ATTR_RO(power_state);

static ssize_t reg_show(struct device *dev, struct device_attribute *attr, char *buf)
{
	struct jbd2520_priv *priv = dev_get_drvdata(dev);
	return scnprintf(buf, PAGE_SIZE, "0x%02X\n", priv ? priv->curr_reg : 0);
}

static ssize_t reg_store(struct device *dev, struct device_attribute *attr,
			 const char *buf, size_t count)
{
	struct jbd2520_priv *priv = dev_get_drvdata(dev);
	unsigned int val;

	if (kstrtouint(buf, 0, &val) == 0 && priv)
		priv->curr_reg = (uint8_t)val;

	return count;
}
static DEVICE_ATTR_RW(reg);

static ssize_t val_show(struct device *dev, struct device_attribute *attr, char *buf)
{
	struct jbd2520_priv *priv = dev_get_drvdata(dev);
	uint8_t data = 0;
	int ret;

	if (!priv || !priv->client)
		return -ENODEV;

	mutex_lock(&priv->lock);
	ret = jbd2520_i2c_read_reg_bytes(priv->client, priv->curr_reg, &data, 1);
	mutex_unlock(&priv->lock);

	if (ret < 0)
		return scnprintf(buf, PAGE_SIZE, "ERROR: Read reg 0x%02X failed (%d)\n",
				 priv->curr_reg, ret);

	return scnprintf(buf, PAGE_SIZE, "Reg[0x%02X] = 0x%02X\n", priv->curr_reg, data);
}

static ssize_t val_store(struct device *dev, struct device_attribute *attr,
			 const char *buf, size_t count)
{
	struct jbd2520_priv *priv = dev_get_drvdata(dev);
	unsigned int val;
	int ret;

	if (!priv || !priv->client)
		return -ENODEV;

	if (kstrtouint(buf, 0, &val) == 0) {
		mutex_lock(&priv->lock);
		ret = jbd2520_i2c_write_reg(priv->client, priv->curr_reg, (uint8_t)val);
		mutex_unlock(&priv->lock);
		if (ret < 0)
			pr_err("[JBD2520] Write reg 0x%02X = 0x%02X failed!\n",
			       priv->curr_reg, (uint8_t)val);
		else
			pr_info("[JBD2520] Write reg 0x%02X = 0x%02X OK\n",
				priv->curr_reg, (uint8_t)val);
	}

	return count;
}
static DEVICE_ATTR_RW(val);

/* 手動控制 AVEE 負壓開關 (供工程師量測確認無誤後隨時透過 sysfs 啟用) */
static ssize_t avee_manual_show(struct device *dev, struct device_attribute *attr, char *buf)
{
	struct jbd2520_priv *priv = dev_get_drvdata(dev);
	return scnprintf(buf, PAGE_SIZE, "AVEE status: %s\n",
			 (priv && priv->avee_enabled) ? "ON (-2.2V)" : "OFF (0V)");
}

static ssize_t avee_manual_store(struct device *dev, struct device_attribute *attr,
				 const char *buf, size_t count)
{
	struct jbd2520_priv *priv = dev_get_drvdata(dev);
	unsigned int en;

	if (!priv || !priv->gpiod_avee)
		return -ENODEV;

	if (kstrtouint(buf, 0, &en) == 0) {
		if (en) {
			gpiod_set_value_cansleep(priv->gpiod_avee, 1);
			priv->avee_enabled = true;
			pr_info("[JBD2520 MANUAL]: AVEE (-2.2V) ENABLED by user\n");
		} else {
			gpiod_set_value_cansleep(priv->gpiod_avee, 0);
			priv->avee_enabled = false;
			pr_info("[JBD2520 MANUAL]: AVEE DISABLED by user\n");
		}
	}

	return count;
}
static DEVICE_ATTR_RW(avee_manual);

static struct attribute *jbd2520_attrs[] = {
	&dev_attr_temperature.attr,
	&dev_attr_rdid.attr,
	&dev_attr_power_state.attr,
	&dev_attr_reg.attr,
	&dev_attr_val.attr,
	&dev_attr_avee_manual.attr,
	NULL,
};
ATTRIBUTE_GROUPS(jbd2520);

/* =========================================================================
 * I2C Driver Probe & Remove
 * ========================================================================= */

static int jbd2520_probe(struct i2c_client *client)
{
	struct device *dev = &client->dev;
	struct jbd2520_priv *priv;
	uint8_t id[3] = {0};
	int ret;

	dev_info(dev, "[JBD2520] Probing JBD2520 I2C client at 0x%02X...\n", client->addr);

	priv = devm_kzalloc(dev, sizeof(*priv), GFP_KERNEL);
	if (!priv)
		return -ENOMEM;

	priv->client = client;
	mutex_init(&priv->lock);
	i2c_set_clientdata(client, priv);
	g_priv = priv;

	/* 1. Request GPIOs from Device Tree */
	priv->gpiod_avdd = devm_gpiod_get_optional(dev, "avdd", GPIOD_OUT_LOW);
	if (IS_ERR(priv->gpiod_avdd))
		return dev_err_probe(dev, PTR_ERR(priv->gpiod_avdd), "Failed to get avdd gpio\n");

	priv->gpiod_avee = devm_gpiod_get_optional(dev, "avee", GPIOD_OUT_LOW);
	if (IS_ERR(priv->gpiod_avee))
		return dev_err_probe(dev, PTR_ERR(priv->gpiod_avee), "Failed to get avee gpio\n");

	priv->gpiod_reset = devm_gpiod_get_optional(dev, "reset", GPIOD_OUT_LOW);
	if (IS_ERR(priv->gpiod_reset))
		return dev_err_probe(dev, PTR_ERR(priv->gpiod_reset), "Failed to get reset gpio\n");

	/* 2. Execute Power-on Sequence (AVDD=1.2V ON, AVEE left OFF, RESX Released) */
	jbd2520_power_on(priv);

	/* 3. Test I2C Communication by reading RDID (0x04) */
	msleep(20);
	ret = jbd2520_i2c_read_reg_bytes(client, CMD_RDID, id, 3);
	if (ret == 0) {
		dev_info(dev, "========================================================\n");
		dev_info(dev, "[JBD2520 SUCCESS]: I2C communication verified!\n");
		dev_info(dev, "[JBD2520 SUCCESS]: Maker ID   = 0x%02X\n", id[0]);
		dev_info(dev, "[JBD2520 SUCCESS]: SoC/Ver ID = 0x%02X\n", id[1]);
		dev_info(dev, "[JBD2520 SUCCESS]: Project ID = 0x%02X\n", id[2]);
		dev_info(dev, "========================================================\n");
	} else {
		dev_warn(dev, "[JBD2520 WARN]: I2C probe read RDID returned %d. Check physical I2C pull-ups and power rails.\n", ret);
	}

	dev_info(dev, "[JBD2520] I2C driver probe completed successfully.\n");
	return 0;
}

static void jbd2520_remove(struct i2c_client *client)
{
	struct jbd2520_priv *priv = i2c_get_clientdata(client);

	dev_info(&client->dev, "[JBD2520] Removing driver...\n");
	if (priv)
		jbd2520_power_off(priv);
}

static const struct of_device_id jbd2520_of_match[] = {
	{ .compatible = "gis,jbd2520_i2c" },
	{ .compatible = "gis,jbd2520" },
	{ /* sentinel */ }
};
MODULE_DEVICE_TABLE(of, jbd2520_of_match);

static const struct i2c_device_id jbd2520_id[] = {
	{ "jbd2520_i2c", 0 },
	{ }
};
MODULE_DEVICE_TABLE(i2c, jbd2520_id);

static struct i2c_driver jbd2520_i2c_driver = {
	.driver = {
		.name = DRV_NAME,
		.of_match_table = jbd2520_of_match,
		.dev_groups = jbd2520_groups,
	},
	.probe = jbd2520_probe,
	.remove = jbd2520_remove,
	.id_table = jbd2520_id,
};

module_i2c_driver(jbd2520_i2c_driver);

MODULE_AUTHOR("GIS / JBD");
MODULE_DESCRIPTION("JBD2520 (Roadrunner Gen II) I2C Device Driver (AVEE commented out with thermal shutdown)");
MODULE_LICENSE("GPL");
