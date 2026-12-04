#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
/******************************************************************************
* File    : core/module_model.py
* Author  : Venom
* Purpose : Object-Oriented Domain Model for ELSFP Optical Transceiver.
* memo    : Encapsulates 8 laser channels, telemetry metrics, and CMIS state machine.
**********************************************************************************/
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any
from protocol.cmis_defs import ModuleState


@dataclass
class LaserChannel:
    """單一雷射通道實體資料模型"""
    channel_id: int
    wavelength_nm: float
    tx_disabled: bool = False
    is_lasing: bool = True
    optical_power_mW: float = 3.42
    optical_power_dBm: float = 5.34
    bias_current_mA: float = 65.4
    health_status: str = "NORMAL"  # "NORMAL", "WARN", "CRITICAL"


@dataclass
class ELSFPModuleModel:
    """
    /******************************************************************************
    * Function : ELSFPModuleModel
    * Author   : Venom
    * Purpose  : Comprehensive domain model capturing real-time state of ELSFP module.
    * parameter: None
    * memo     : Updated automatically by HostSwitchSimulator polling cycles.
    **********************************************************************************/
    """
    # 模組識別標籤
    vendor_name: str = "GIS-CPO"
    part_number: str = "ELSFP-CW-8CH-100G"
    serial_number: str = "GIS202611250001"
    revision: str = "A1"
    date_code: str = "20261125"
    form_factor: str = "ELSFP (OIF-ELSFP-IA-01.0)"
    power_class: str = "Class 8 (20W Target)"
    firmware_rev: str = "v2.1.0-RC3"
    target_hw_id: str = "STM32H533 (PID: 0x020813811000)"

    # 狀態機
    module_state: ModuleState = ModuleState.READY
    active_upper_page: int = 0x00

    # 8 通道 CW DFB 雷射
    channels: List[LaserChannel] = field(default_factory=list)

    # 溫控與供電指標
    tec_target_temp_c: float = 25.00
    tec_actual_temp_c: float = 25.04
    case_temp_c: float = 38.60
    ambient_temp_c: float = 28.15
    tec_current_mA: float = 145.2
    vcc_voltage_v: float = 3.315

    # 告警狀態
    high_temp_alarm: bool = False
    low_temp_alarm: bool = False
    overcurrent_alarm: bool = False
    los_alarm: bool = False

    # 資安防偽與信任評分
    trust_score: int = 100
    puf_status: str = "LOCKED & ENROLLED"
    anti_counterfeit: str = "PASSED (GENUINE HARDWARE)"
    active_bank: str = "Bank A (FW v2.1.0-RC3)"

    # 記憶體鏡像快取: {page_id: bytearray(128)}
    shadow_memory: Dict[int, bytearray] = field(default_factory=dict)

    def __post_init__(self):
        if not self.channels:
            wavelengths = [
                1311.00, 1313.00, 1315.00, 1317.00,
                1319.00, 1321.00, 1323.00, 1325.00
            ]
            self.channels = [
                LaserChannel(channel_id=i, wavelength_nm=wavelengths[i])
                for i in range(8)
            ]
        if not self.shadow_memory:
            self.shadow_memory[-1] = bytearray(128)  # Lower Page
            self.shadow_memory[0x00] = bytearray(128) # Page 00h
            self.shadow_memory[0x01] = bytearray(128) # Page 01h
            self.shadow_memory[0x02] = bytearray(128) # Page 02h
            self.shadow_memory[0x10] = bytearray(128) # Page 10h
            self.shadow_memory[0x9F] = bytearray(128) # Page 9Fh

    def get_total_optical_power_mW(self) -> float:
        """計算 8 通道光發射總功率 (mW)"""
        return round(sum(ch.optical_power_mW for ch in self.channels if ch.is_lasing), 2)

    def get_active_laser_mask(self) -> int:
        """計算當前發光遮罩 (0xFF 代表 8 通道皆發光)"""
        mask = 0
        for ch in self.channels:
            if ch.is_lasing:
                mask |= (1 << ch.channel_id)
        return mask
