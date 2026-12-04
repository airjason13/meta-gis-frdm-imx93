// SPDX-License-Identifier: GPL-2.0
/*
 * Copyright (C) 2026 GIS / JBD
 * JBD2520 (Roadrunner Gen II) MicroLED Panel Driver Header
 */

#ifndef __PANEL_JBD2520_H__
#define __PANEL_JBD2520_H__

#include <linux/kernel.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/i2c.h>
#include <linux/gpio/consumer.h>
#include <linux/delay.h>
#include <drm/drm_mipi_dsi.h>
#include <drm/drm_panel.h>
#include <drm/drm_modes.h>

#define JBD2520_I2C_ADDR_BROADCAST 0x50
#define JBD2520_I2C_ADDR_RED       0x51
#define JBD2520_I2C_ADDR_GREEN     0x52
#define JBD2520_I2C_ADDR_BLUE      0x53

struct jbd2520_panel_info {
	struct drm_panel panel;
	struct mipi_dsi_device *dsi;
	struct i2c_adapter *i2c_adap;
	struct gpio_desc *avdd_gpio;   /* AVDD 1.2V */
	struct gpio_desc *avee_gpio;   /* AVEE -2.2V */
	struct gpio_desc *reset_gpio;  /* RESX */
	bool prepared;
	bool enabled;
	bool bist;
};

#endif /* __PANEL_JBD2520_H__ */
