# -*- coding: utf-8 -*-
"""
/******************************************************************************
* File    : gui/widgets/__init__.py
* Author  : Venom
* Purpose : Export tactical GUI widgets.
* memo    : Modular presentation components.
**********************************************************************************/
"""

from .left_cockpit import LeftCockpitWidget
from .tab_module_info import TabModuleInfoWidget
from .tab_laser_thermal import TabLaserThermalWidget
from .tab_security_auth import TabSecurityAuthWidget
from .console_tray import ConsoleTrayWidget

__all__ = [
    "LeftCockpitWidget",
    "TabModuleInfoWidget",
    "TabLaserThermalWidget",
    "TabSecurityAuthWidget",
    "ConsoleTrayWidget"
]
