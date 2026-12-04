#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
/******************************************************************************
* File    : config.py
* Author  : Venom
* Purpose : Global configuration for GIS ELSFP Host Switch Simulator.
*           Defines bus parameters, default paths, physical limits, and constants.
* memo    : Supports NXP i.MX93, Raspberry Pi 4/5, and standalone PC simulation.
**********************************************************************************/
"""

import os
import sys

# 應用程式元數據
APP_NAME = "GIS-ELSFP-HOST-CONTROLLER"
APP_TITLE = "GIS-SPINE-SW01 // ELSFP HOST SWITCH TACTICAL CONTROLLER"
APP_VERSION = "2.5.0-TACTICAL"
SPEC_VERSION = "CMIS 5.4 // OIF-ELSFP-IA-01.0"

# 路徑配置
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
LOG_DIR = os.path.join(BASE_DIR, "logs")
CONFIG_DIR = os.path.join(BASE_DIR, "configs")
DUMP_DIR = os.path.join(BASE_DIR, "dumps")

for d in [LOG_DIR, CONFIG_DIR, DUMP_DIR]:
    try:
        os.makedirs(d, exist_ok=True)
    except OSError:
        pass

# 匯流排預設設定
DEFAULT_BUS_MODE = "AUTO"  # "AUTO", "I3C", "I2C", "MOCK"

# i.MX93 實體節點 (MIPI I3C v1.1.1)
I3C_SYSFS_PATH = "/sys/kernel/i3c_tool"
I3C_DYNAMIC_ADDR = 0x09
I3C_DEFAULT_SPEED = "3m"  # 3.0MHz SDR (物理杜邦線極限穩定時脈)

# Linux I2C 節點 (樹莓派 / i.MX93 雙模降級)
RPI_I2C_DEV = "/dev/i2c-1"      # 樹莓派 4/5 預設 I2C 總線
IMX93_I2C_DEV = "/dev/i2c-8"    # i.MX93 虛擬轉接器 (IT6263 / STM32 降級位址)
DEFAULT_I2C_ADDR = 0x50         # CMIS 靜態位址
I2C_SPEED_HZ = 400000           # 400kHz Fast Mode

# 光學與熱控物理常數 (8 通道 CW DFB)
NUM_CHANNELS = 8
WAVELENGTH_GRID_NM = [
    1311.00, 1313.00, 1315.00, 1317.00,
    1319.00, 1321.00, 1323.00, 1325.00
]
DEFAULT_TARGET_TEMP_C = 25.0
TEMP_ALARM_HIGH_C = 70.0
TEMP_WARN_HIGH_C = 65.0
DEFAULT_VCC_V = 3.30
MAX_BIAS_CURRENT_MA = 100.0
MAX_OPTICAL_POWER_MW = 5.0

# 預設輪詢間隔 (秒)
DEFAULT_POLL_INTERVAL_S = 0.05  # 50ms (20Hz)
