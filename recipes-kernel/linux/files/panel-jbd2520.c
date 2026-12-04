// SPDX-License-Identifier: GPL-2.0
/*
 * Copyright (C) 2026 GIS / JBD
 * JBD2520 (Roadrunner Gen II) MicroLED DRM Panel Driver (800x600 @ 60Hz)
 *
 * NOTE: AVEE (-2.2V) negative supply control is COMMENTED OUT in this version
 * as requested, to allow safe voltage verification and preliminary I2C probing.
 *
 * Thermal Safety: When temperature on ANY channel (R, G, B) exceeds 50.00°C,
 * AVEE is immediately shut off to protect the MicroLED panels.
 */

#include "panel-jbd2520.h"
#include <linux/of_platform.h>
#include <linux/sysfs.h>
#include <linux/slab.h>

#define DRV_NAME "panel-jbd2520"

#define CMD_TEMP_CTRL   0xD7
#define CMD_TEMP_STATE  0xD8
#define JBD2520_THERMAL_CUTOFF_TEMP_X100 5000 /* 50.00°C */

static struct jbd2520_panel_info *g_jbd2520_ctx = NULL;

static inline struct jbd2520_panel_info *panel_to_jbd2520(struct drm_panel *panel)
{
	return container_of(panel, struct jbd2520_panel_info, panel);
}

/* =========================================================================
 * I2C Helper for RDID & Diagnostics
 * ========================================================================= */

static int jbd2520_panel_read_id(struct jbd2520_panel_info *ctx, uint8_t *id)
{
	struct i2c_adapter *adap = ctx->i2c_adap;
	uint8_t reg = 0x04; /* CMD_RDID */
	struct i2c_msg msgs[2];

	if (!adap)
		return -ENODEV;

	msgs[0].addr = JBD2520_I2C_ADDR_BROADCAST;
	msgs[0].flags = 0;
	msgs[0].len = 1;
	msgs[0].buf = &reg;

	msgs[1].addr = JBD2520_I2C_ADDR_BROADCAST;
	msgs[1].flags = I2C_M_RD;
	msgs[1].len = 3;
	msgs[1].buf = id;

	if (i2c_transfer(adap, msgs, 2) != 2)
		return -EIO;

	return 0;
}

/* =========================================================================
 * Temperature Reading & Thermal Cutoff Functionality
 * ========================================================================= */

static int jbd2520_panel_read_channel_temp_raw(struct i2c_adapter *adap, uint8_t dev_addr, int *temp_x100)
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

	/* ADC = 98 -> 0°C, 1 LSB = 1°C. temp_x100 = (ADC - 98) * 100 */
	*temp_x100 = ((int)adc_val - 98) * 100;
	return 0;
}

static ssize_t temperature_show(struct device *dev, struct device_attribute *attr, char *buf)
{
	struct jbd2520_panel_info *ctx = g_jbd2520_ctx;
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

	if (!ctx || !ctx->i2c_adap)
		return -ENODEV;

	adap = ctx->i2c_adap;

	/* 1. 平行下達量測指令：透過廣播位址 (0x50) 同時向三個面板下發 ADC 量測觸發 */
	i2c_transfer(adap, &msg_trig, 1);

	/* 2. 等待 10ms (與 JBD4040 讀取時間完全一致)，等待所有面板 ADC 轉換完成 */
	msleep(10);

	/* 3. 分別讀取三個獨立面板 (0x51: Red, 0x52: Green, 0x53: Blue) 的溫度 */
	retR = jbd2520_panel_read_channel_temp_raw(adap, JBD2520_I2C_ADDR_RED, &tempR);
	retG = jbd2520_panel_read_channel_temp_raw(adap, JBD2520_I2C_ADDR_GREEN, &tempG);
	retB = jbd2520_panel_read_channel_temp_raw(adap, JBD2520_I2C_ADDR_BLUE, &tempB);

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
		if (ctx->avee_gpio)
			gpiod_set_value_cansleep(ctx->avee_gpio, 0);

		dev_emerg(dev, "[JBD2520 EMERGENCY THERMAL CUTOFF]: Over-temperature detected (>50.00°C)! AVEE CUT OFF IMMEDIATELY! (R=%d.%02d°C, G=%d.%02d°C, B=%d.%02d°C)\n",
			  tempR / 100, abs(tempR % 100),
			  tempG / 100, abs(tempG % 100),
			  tempB / 100, abs(tempB % 100));
	}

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

static struct attribute *jbd2520_panel_attrs[] = {
	&dev_attr_temperature.attr,
	NULL,
};
static const struct attribute_group jbd2520_panel_attr_group = {
	.attrs = jbd2520_panel_attrs,
};

/* =========================================================================
 * DRM Panel Callbacks
 * ========================================================================= */

static int jbd2520_prepare(struct drm_panel *panel)
{
	struct jbd2520_panel_info *ctx = panel_to_jbd2520(panel);
	uint8_t id[3] = {0};
	int ret;

	if (ctx->prepared)
		return 0;

	dev_info(&ctx->dsi->dev, "[JBD2520] Starting prepare sequence...\n");

	/* 0. Initial state: All power rails low, reset asserted (Physical 0V) */
	if (ctx->avee_gpio)
		gpiod_set_value_cansleep(ctx->avee_gpio, 0);
	if (ctx->avdd_gpio)
		gpiod_set_value_cansleep(ctx->avdd_gpio, 0);
	if (ctx->reset_gpio)
		gpiod_set_value_cansleep(ctx->reset_gpio, 1);
	msleep(50);

	/* 1. Turn ON AVDD (1.2V) */
	if (ctx->avdd_gpio) {
		gpiod_set_value_cansleep(ctx->avdd_gpio, 1);
		dev_info(&ctx->dsi->dev, "[JBD2520] AVDD (1.2V) turned ON\n");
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
	 * if (ctx->avee_gpio) {
	 *     msleep(5);
	 *     gpiod_set_value_cansleep(ctx->avee_gpio, 1);
	 *     dev_info(&ctx->dsi->dev, "[JBD2520] AVEE (-2.2V) turned ON\n");
	 * }
	 */
	dev_info(&ctx->dsi->dev, "[JBD2520] AVEE (-2.2V) is temporarily COMMENTED OUT as requested for initial voltage & I2C test.\n");

	/* 3. Release Reset (RESX: Physical 0V -> 1.8V) */
	if (ctx->reset_gpio) {
		gpiod_set_value_cansleep(ctx->reset_gpio, 0); /* Physical 1.8V */
		msleep(20);
		gpiod_set_value_cansleep(ctx->reset_gpio, 1); /* Assert (0V) */
		msleep(10);
		gpiod_set_value_cansleep(ctx->reset_gpio, 0); /* Release (1.8V) */
		msleep(20);
		dev_info(&ctx->dsi->dev, "[JBD2520] RESX Reset cycle completed (Active High)\n");
	}

	/* 4. Test I2C communication if I2C bus is attached */
	if (ctx->i2c_adap) {
		ret = jbd2520_panel_read_id(ctx, id);
		if (ret == 0) {
			dev_info(&ctx->dsi->dev, "========================================================\n");
			dev_info(&ctx->dsi->dev, "[JBD2520 SUCCESS]: I2C communication verified via ddc-i2c-bus!\n");
			dev_info(&ctx->dsi->dev, "[JBD2520 SUCCESS]: Maker ID   = 0x%02X\n", id[0]);
			dev_info(&ctx->dsi->dev, "[JBD2520 SUCCESS]: SoC/Ver ID = 0x%02X\n", id[1]);
			dev_info(&ctx->dsi->dev, "[JBD2520 SUCCESS]: Project ID = 0x%02X\n", id[2]);
			dev_info(&ctx->dsi->dev, "========================================================\n");
		} else {
			dev_warn(&ctx->dsi->dev, "[JBD2520 WARN]: I2C read RDID returned %d. Ready for manual test.\n", ret);
		}
	}

	ctx->prepared = true;
	dev_info(&ctx->dsi->dev, "[JBD2520] Panel prepare completed.\n");
	return 0;
}

static int jbd2520_unprepare(struct drm_panel *panel)
{
	struct jbd2520_panel_info *ctx = panel_to_jbd2520(panel);

	if (!ctx->prepared)
		return 0;

	dev_info(&ctx->dsi->dev, "[JBD2520] Starting unprepare sequence...\n");

	/* 1. Assert Reset */
	if (ctx->reset_gpio)
		gpiod_set_value_cansleep(ctx->reset_gpio, 1);
	msleep(10);

	/* 2. Turn OFF AVEE */
	if (ctx->avee_gpio)
		gpiod_set_value_cansleep(ctx->avee_gpio, 0);
	msleep(10);

	/* 3. Turn OFF AVDD */
	if (ctx->avdd_gpio)
		gpiod_set_value_cansleep(ctx->avdd_gpio, 0);

	ctx->prepared = false;
	dev_info(&ctx->dsi->dev, "[JBD2520] Panel unprepared.\n");
	return 0;
}

static int jbd2520_enable(struct drm_panel *panel)
{
	struct jbd2520_panel_info *ctx = panel_to_jbd2520(panel);

	if (!ctx->prepared)
		return -EIO;
	if (ctx->enabled)
		return 0;

	/* Send DCS Sleep Out (0x11) & Display On (0x29) */
	mipi_dsi_dcs_exit_sleep_mode(ctx->dsi);
	msleep(10);
	mipi_dsi_dcs_set_display_on(ctx->dsi);

	ctx->enabled = true;
	dev_info(&ctx->dsi->dev, "[JBD2520] Panel enabled (Display ON)\n");
	return 0;
}

static int jbd2520_disable(struct drm_panel *panel)
{
	struct jbd2520_panel_info *ctx = panel_to_jbd2520(panel);

	if (!ctx->enabled)
		return 0;

	mipi_dsi_dcs_set_display_off(ctx->dsi);
	msleep(10);
	mipi_dsi_dcs_enter_sleep_mode(ctx->dsi);

	ctx->enabled = false;
	dev_info(&ctx->dsi->dev, "[JBD2520] Panel disabled (Display OFF)\n");
	return 0;
}

/* =========================================================================
 * Display Mode (SVGA 800x600 @ 60Hz)
 * ========================================================================= */

static const struct drm_display_mode jbd2520_60hz_mode = {
	.hdisplay = 800,
	.hsync_start = 800 + 81,
	.hsync_end = 800 + 81 + 4,
	.htotal = 800 + 81 + 4 + 12, /* 897 */

	.vdisplay = 600,
	.vsync_start = 600 + 36,
	.vsync_end = 600 + 36 + 2,
	.vtotal = 600 + 36 + 2 + 18, /* 656 */

	.clock = 35306, /* 897 * 656 * 60 / 1000 = 35.306 MHz */
	.width_mm = 6,
	.height_mm = 8,
	.type = DRM_MODE_TYPE_DRIVER | DRM_MODE_TYPE_PREFERRED,
};

static int jbd2520_get_modes(struct drm_panel *panel, struct drm_connector *connector)
{
	struct drm_display_mode *mode;

	mode = drm_mode_duplicate(connector->dev, &jbd2520_60hz_mode);
	if (!mode) {
		dev_err(panel->dev, "Failed to duplicate display mode\n");
		return -ENOMEM;
	}

	drm_mode_set_name(mode);
	drm_mode_probed_add(connector, mode);

	connector->display_info.width_mm = mode->width_mm;
	connector->display_info.height_mm = mode->height_mm;
	connector->display_info.bpc = 8;

	return 1;
}

static const struct drm_panel_funcs jbd2520_drm_funcs = {
	.prepare   = jbd2520_prepare,
	.unprepare = jbd2520_unprepare,
	.enable    = jbd2520_enable,
	.disable   = jbd2520_disable,
	.get_modes = jbd2520_get_modes,
};

/* =========================================================================
 * DSI Driver Probe & Remove
 * ========================================================================= */

static int jbd2520_dsi_probe(struct mipi_dsi_device *dsi)
{
	struct device *dev = &dsi->dev;
	struct device_node *i2c_node;
	struct jbd2520_panel_info *ctx;
	int ret;

	dev_info(dev, "[JBD2520] Probing JBD2520 MIPI DSI Panel...\n");

	ctx = devm_kzalloc(dev, sizeof(*ctx), GFP_KERNEL);
	if (!ctx)
		return -ENOMEM;

	ctx->dsi = dsi;
	mipi_dsi_set_drvdata(dsi, ctx);
	g_jbd2520_ctx = ctx;

	/* 1. Request GPIOs from Device Tree */
	ctx->avdd_gpio = devm_gpiod_get_optional(dev, "avdd", GPIOD_OUT_LOW);
	if (IS_ERR(ctx->avdd_gpio))
		return dev_err_probe(dev, PTR_ERR(ctx->avdd_gpio), "Failed to get avdd gpio\n");

	ctx->avee_gpio = devm_gpiod_get_optional(dev, "avee", GPIOD_OUT_LOW);
	if (IS_ERR(ctx->avee_gpio))
		return dev_err_probe(dev, PTR_ERR(ctx->avee_gpio), "Failed to get avee gpio\n");

	ctx->reset_gpio = devm_gpiod_get_optional(dev, "reset", GPIOD_OUT_LOW);
	if (IS_ERR(ctx->reset_gpio))
		return dev_err_probe(dev, PTR_ERR(ctx->reset_gpio), "Failed to get reset gpio\n");

	/* 2. Optional: Bind I2C bus via ddc-i2c-bus or i2c-bus property */
	i2c_node = of_parse_phandle(dev->of_node, "i2c-bus", 0);
	if (!i2c_node)
		i2c_node = of_parse_phandle(dev->of_node, "ddc-i2c-bus", 0);

	if (i2c_node) {
		ctx->i2c_adap = of_find_i2c_adapter_by_node(i2c_node);
		of_node_put(i2c_node);
		if (IS_ERR_OR_NULL(ctx->i2c_adap))
			dev_warn(dev, "Waiting for I2C adapter or I2C bus not ready\n");
	}

	/* 3. Configure DSI device: 1 Data Lane, RGB888, Video Mode */
	dsi->lanes = 1;
	dsi->format = MIPI_DSI_FMT_RGB888;
	dsi->mode_flags = MIPI_DSI_MODE_VIDEO |
			  MIPI_DSI_MODE_VIDEO_SYNC_PULSE |
			  MIPI_DSI_MODE_LPM;

	/* 4. Register DRM Panel */
	drm_panel_init(&ctx->panel, dev, &jbd2520_drm_funcs, DRM_MODE_CONNECTOR_DSI);
	drm_panel_add(&ctx->panel);

	/* 5. Create sysfs group for temperature */
	ret = sysfs_create_group(&dev->kobj, &jbd2520_panel_attr_group);
	if (ret)
		dev_warn(dev, "Failed to create sysfs group for jbd2520 panel\n");

	/* 6. Attach DSI device */
	ret = mipi_dsi_attach(dsi);
	if (ret < 0) {
		dev_err(dev, "Failed to attach DSI host: %d\n", ret);
		sysfs_remove_group(&dev->kobj, &jbd2520_panel_attr_group);
		drm_panel_remove(&ctx->panel);
		return ret;
	}

	dev_info(dev, "[JBD2520] DRM panel driver attached and probed successfully.\n");
	return 0;
}

static void jbd2520_dsi_remove(struct mipi_dsi_device *dsi)
{
	struct jbd2520_panel_info *ctx = mipi_dsi_get_drvdata(dsi);

	sysfs_remove_group(&dsi->dev.kobj, &jbd2520_panel_attr_group);
	mipi_dsi_detach(dsi);
	drm_panel_remove(&ctx->panel);
}

static const struct of_device_id jbd2520_panel_of_match[] = {
	{ .compatible = "gis,jbd2520" },
	{ .compatible = "gis,jbd2520_panel" },
	{ /* sentinel */ }
};
MODULE_DEVICE_TABLE(of, jbd2520_panel_of_match);

static struct mipi_dsi_driver jbd2520_panel_driver = {
	.driver = {
		.name = DRV_NAME,
		.of_match_table = jbd2520_panel_of_match,
	},
	.probe = jbd2520_dsi_probe,
	.remove = jbd2520_dsi_remove,
};

module_mipi_dsi_driver(jbd2520_panel_driver);

MODULE_AUTHOR("GIS / JBD");
MODULE_DESCRIPTION("JBD2520 (Roadrunner Gen II) MicroLED DRM Panel Driver");
MODULE_LICENSE("GPL");
