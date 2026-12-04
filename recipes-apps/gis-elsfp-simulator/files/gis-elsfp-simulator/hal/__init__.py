# -*- coding: utf-8 -*-
"""
/******************************************************************************
* File    : hal/__init__.py
* Author  : Venom
* Purpose : Export Hardware Abstraction Layer classes.
* memo    : Provides unified bus interfaces for I3C, I2C, and Mock modes.
**********************************************************************************/
"""

from .base_bus import AbstractBusInterface
from .platform_detector import PlatformDetector, PlatformType
from .i3c_bus import I3CSysfsBus
from .i2c_bus import I2CDevBus
from .mock_bus import MockELSFPBus

__all__ = [
    "AbstractBusInterface",
    "PlatformDetector",
    "PlatformType",
    "I3CSysfsBus",
    "I2CDevBus",
    "MockELSFPBus"
]
