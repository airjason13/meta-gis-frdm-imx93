#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
/******************************************************************************
* File    : hal/platform_detector.py
* Author  : Venom
* Purpose : Auto-detects the host hardware platform (i.MX93, Raspberry Pi 4/5, PC)
*           and resolves default device nodes and supported bus protocols.
* memo    : Compatible with Linux devicetree and sysfs interfaces.
**********************************************************************************/
"""

import os
import platform
from enum import Enum
from common.logger import get_logger

logger = get_logger("HAL.Platform")


class PlatformType(Enum):
    IMX93 = "NXP i.MX93 FRDM"
    RPI4 = "Raspberry Pi 4"
    RPI5 = "Raspberry Pi 5"
    GENERIC_RPI = "Raspberry Pi (Generic)"
    PC_LINUX = "PC / Generic Linux (x86_64)"
    UNKNOWN = "Unknown Platform"


class PlatformDetector:
    """
    /******************************************************************************
    * Function : PlatformDetector
    * Author   : Venom
    * Purpose  : Detects execution platform and queries capabilities.
    * parameter: None
    * memo     : Provides auto-selection logic for bus drivers.
    **********************************************************************************/
    """
    _detected_type = None
    _model_name = ""

    @classmethod
    def detect(cls) -> PlatformType:
        if cls._detected_type is not None:
            return cls._detected_type

        model_path = "/proc/device-tree/model"
        compatible_path = "/proc/device-tree/compatible"

        model_str = ""
        if os.path.exists(model_path):
            try:
                with open(model_path, "r", encoding="utf-8", errors="ignore") as f:
                    model_str = f.read().strip("\x00 \n\r")
            except Exception:
                pass

        compatible_str = ""
        if os.path.exists(compatible_path):
            try:
                with open(compatible_path, "r", encoding="utf-8", errors="ignore") as f:
                    compatible_str = f.read().strip("\x00 \n\r")
            except Exception:
                pass

        cls._model_name = model_str or platform.machine()
        logger.info(f"Probing hardware model: '{model_str}', compatible: '{compatible_str}'")

        # 1. 檢測 NXP i.MX93
        if "imx93" in model_str.lower() or "imx93" in compatible_str.lower() or os.path.exists("/sys/kernel/i3c_tool"):
            cls._detected_type = PlatformType.IMX93
            logger.info("Detected platform: NXP i.MX93 (MIPI I3C Master Capable)")
            return cls._detected_type

        # 2. 檢測 Raspberry Pi 4 / 5
        if "raspberry pi 5" in model_str.lower():
            cls._detected_type = PlatformType.RPI5
            logger.info("Detected platform: Raspberry Pi 5 (RP1 I/O Controller)")
            return cls._detected_type
        elif "raspberry pi 4" in model_str.lower():
            cls._detected_type = PlatformType.RPI4
            logger.info("Detected platform: Raspberry Pi 4 (BCM2711)")
            return cls._detected_type
        elif "raspberry pi" in model_str.lower():
            cls._detected_type = PlatformType.GENERIC_RPI
            logger.info("Detected platform: Generic Raspberry Pi")
            return cls._detected_type

        # 3. 預設 PC / Generic Linux
        cls._detected_type = PlatformType.PC_LINUX
        logger.info(f"Detected platform: {cls._detected_type.value} ({platform.machine()})")
        return cls._detected_type

    @classmethod
    def get_model_name(cls) -> str:
        if cls._detected_type is None:
            cls.detect()
        return cls._model_name

    @classmethod
    def supports_i3c_hardware(cls) -> bool:
        p = cls.detect()
        return p == PlatformType.IMX93 or os.path.exists("/sys/kernel/i3c_tool")

    @classmethod
    def get_default_i2c_dev(cls) -> str:
        p = cls.detect()
        if p in (PlatformType.RPI4, PlatformType.RPI5, PlatformType.GENERIC_RPI):
            return "/dev/i2c-1"
        elif p == PlatformType.IMX93:
            return "/dev/i2c-8"  # i.MX93 虛擬轉接器節點
        return "/dev/i2c-1"
