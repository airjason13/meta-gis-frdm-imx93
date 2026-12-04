#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
/******************************************************************************
* File    : core/host_controller.py
* Author  : Venom
* Purpose : Host Switch Simulation Controller. Coordinates telemetry polling loops,
*           laser power management, SCRAM emergency stop, and CDB security.
* memo    : Orchestrates Layer 1 HAL, Layer 2 Protocol, and Layer 3 Models.
**********************************************************************************/
"""

import os
import time
import threading
from typing import Optional, Callable
from hal.base_bus import AbstractBusInterface
from hal.i3c_bus import I3CSysfsBus
from hal.i2c_bus import I2CDevBus
from hal.mock_bus import MockELSFPBus
from hal.platform_detector import PlatformDetector, PlatformType
from protocol.cmis_defs import CMISReg, ModuleState, PAGE_00H_VENDOR, PAGE_02H_CTRL, PAGE_10H_TELEM, PAGE_9FH_CDB
from protocol.cmis_parser import CMISParser
from protocol.cdb_engine import CDBEngine
from core.module_model import ELSFPModuleModel, LaserChannel
from common.logger import get_logger

logger = get_logger("Core.HostSwitch")


class HostSwitchSimulator:
    """
    /******************************************************************************
    * Function : HostSwitchSimulator
    * Author   : Venom
    * Purpose  : Central management engine for Host Switch controlling ELSFP slot.
    * parameter: None
    * memo     : Thread-safe polling loop with automatic bus reconnect.
    **********************************************************************************/
    """

    def __init__(self, bus: Optional[AbstractBusInterface] = None):
        self.model = ELSFPModuleModel()
        self.bus: AbstractBusInterface = bus if bus is not None else MockELSFPBus()
        self.cdb_engine = CDBEngine(self.bus)
        
        self.is_running = False
        self._poll_thread: Optional[threading.Thread] = None
        self._lock = threading.RLock()
        
        self.poll_interval_s = 0.05  # 50ms (20Hz)
        self.on_telemetry_updated: Optional[Callable[[ELSFPModuleModel], None]] = None

    """
    /******************************************************************************
    * Function : initialize_bus
    * Arthur: Venom
    * Purpose: Initialize or dynamically switch physical/mock bus (AUTO/I3C/I2C/MOCK)
    * parameter: bus_type: str, i2c_dev: Optional[str] -> bool
    * memo: Leverages state-aware I3CSysfsBus.open() (pure 2-step ENTDAA) and
    *       I2CDevBus.open() (safe RSTDAA guard without blind 0x7E re-entry).
    **********************************************************************************/
    """
    def initialize_bus(self, bus_type: str = "AUTO", i2c_dev: Optional[str] = None) -> bool:
        """
        初始化或動態切換實體/模擬通訊總線
        bus_type: "AUTO", "I3C", "I2C", "MOCK"
        """
        with self._lock:
            if self.bus and self.bus.is_open:
                self.bus.close()

            target_mode = bus_type.upper()

            if target_mode == "AUTO":
                if PlatformDetector.supports_i3c_hardware():
                    logger.info("Auto-selected MIPI I3C Bus based on i.MX93 hardware detection.")
                    self.bus = I3CSysfsBus()
                elif os.path.exists(PlatformDetector.get_default_i2c_dev()):
                    dev = i2c_dev or PlatformDetector.get_default_i2c_dev()
                    logger.info(f"Auto-selected Linux I2C Bus ({dev}).")
                    self.bus = I2CDevBus(dev_path=dev)
                else:
                    logger.info("No physical hardware detected. Auto-selected Virtual Mock Bus.")
                    self.bus = MockELSFPBus()

            elif target_mode == "I3C":
                # I3CSysfsBus.open() 內建狀態感知：若目標端在 Legacy I2C 會自動執行 2-Step 0x7E + 純標準 ENTDAA 升軌
                self.bus = I3CSysfsBus()

            elif target_mode == "I2C":
                # I2CDevBus.open() 內建狀態感知：先探測 0x50，僅在非 I2C 時才發 RSTDAA (~1.2ms 降軌)
                dev = i2c_dev or PlatformDetector.get_default_i2c_dev()
                self.bus = I2CDevBus(dev_path=dev)

            else:  # MOCK
                self.bus = MockELSFPBus()

            self.cdb_engine = CDBEngine(self.bus)
            success = self.bus.open()
            if success:
                self.bus.current_page = None
                logger.info(f"Bus interface initialized: {self.bus.get_bus_name()}")
                self.refresh_module_identity()
                self.set_all_tx_disable(False)
            else:
                logger.warning(f"Failed to open bus {bus_type}. Falling back to Mock.")
                self.bus = MockELSFPBus()
                self.bus.open()
                self.cdb_engine = CDBEngine(self.bus)
                self.set_all_tx_disable(False)

            return success

    def refresh_module_identity(self) -> bool:
        """讀取 Page 00h 模組識別資訊 (Vendor, Part, SN, Rev, Date)"""
        if not self.bus.is_open:
            return False

        with self._lock:
            # 切換至 Page 00h
            self.bus.switch_page(PAGE_00H_VENDOR)
            # 讀取 0x80 ~ 0xCF (80 Bytes)
            data = self.bus.read_bytes(0x80, 80)
            if data and len(data) >= 64:
                self.model.shadow_memory[PAGE_00H_VENDOR][:len(data)] = data
                
                # 0x80: Vendor Name (16B)
                self.model.vendor_name = CMISParser.decode_ascii(data[0x80 - 0x80 : 0x90 - 0x80]) or "GIS-CPO"
                # 0x93: Part Number (16B)
                self.model.part_number = CMISParser.decode_ascii(data[0x93 - 0x80 : 0xA3 - 0x80]) or "ELSFP-CW-8CH-100G"
                # 0xA3: Revision (2B)
                self.model.revision = CMISParser.decode_ascii(data[0xA3 - 0x80 : 0xA5 - 0x80]) or "A1"
                # 0xA5: Serial Number (16B)
                self.model.serial_number = CMISParser.decode_ascii(data[0xA5 - 0x80 : 0xB5 - 0x80]) or "GIS202611250001"
                # 0xB5: Date Code (8B)
                self.model.date_code = CMISParser.decode_ascii(data[0xB5 - 0x80 : 0xBD - 0x80]) or "20261125"
                logger.info(f"Loaded Module Info: Vendor='{self.model.vendor_name}', Part='{self.model.part_number}', SN='{self.model.serial_number}'")
                return True
            return False

    def poll_telemetry_once(self) -> bool:
        """單次週期性輪詢：採集 Lower Page (128B) 與 Upper Page 10h (32B) 遙測數值"""
        if not self.bus.is_open:
            return False

        with self._lock:
            # 1. 採集 Lower Page (0x00 ~ 0x7F: 128 Bytes)
            lower_bytes = self.bus.read_bytes(0x00, 128)
            if lower_bytes and len(lower_bytes) >= 28:
                self.model.shadow_memory[-1][:len(lower_bytes)] = lower_bytes
                # 0x03: Module State
                st_val = lower_bytes[0x03]
                try:
                    self.model.module_state = ModuleState(st_val)
                except ValueError:
                    self.model.module_state = ModuleState.READY

                # 0x0E ~ 0x0F: 模組外殼溫度
                temp_c = CMISParser.decode_temperature(lower_bytes[0x0E], lower_bytes[0x0F])
                if temp_c != 0.0:
                    self.model.case_temp_c = temp_c
                    self.model.tec_actual_temp_c = temp_c
                # 0x10 ~ 0x11: 3.3V 供電電壓
                vcc_v = CMISParser.decode_voltage(lower_bytes[0x10], lower_bytes[0x11])
                if vcc_v != 0.0:
                    self.model.vcc_voltage_v = vcc_v
                # 0x1A: 8 通道雷射發光確認 Mask
                active_mask = lower_bytes[0x1A]

            # 2. 切換至 Upper Page 10h 採集 8 路光功率與偏壓
            self.bus.switch_page(PAGE_10H_TELEM)
            p10_bytes = self.bus.read_bytes(0x80, 32)
            if p10_bytes and len(p10_bytes) >= 32:
                self.model.shadow_memory[PAGE_10H_TELEM][:len(p10_bytes)] = p10_bytes
                for ch in range(8):
                    # 功率: 0x80 + ch*2
                    p_msb = p10_bytes[(0x80 + ch * 2) - 0x80]
                    p_lsb = p10_bytes[(0x81 + ch * 2) - 0x80]
                    mW, dBm = CMISParser.decode_optical_power(p_msb, p_lsb)

                    # 偏壓: 0x90 + ch*2
                    b_msb = p10_bytes[(0x90 + ch * 2) - 0x80]
                    b_lsb = p10_bytes[(0x91 + ch * 2) - 0x80]
                    bias_mA = CMISParser.decode_bias_current(b_msb, b_lsb)

                    ch_obj = self.model.channels[ch]
                    ch_obj.optical_power_mW = mW
                    ch_obj.optical_power_dBm = dBm
                    ch_obj.bias_current_mA = bias_mA
                    ch_obj.is_lasing = (mW > 0.1)

            # 回調通知 UI 更新
            if self.on_telemetry_updated:
                self.on_telemetry_updated(self.model)

            return True

    def set_channel_tx_disable(self, channel_id: int, disable: bool) -> bool:
        """單獨設定指定通道之 TxDisable 狀態 (寫入 Page 02h Reg 0x82)"""
        with self._lock:
            # 讀取當前遮罩
            self.bus.switch_page(PAGE_02H_CTRL)
            cur = self.bus.read_bytes(0x82, 1)
            cur_mask = cur[0] if cur else 0x00
            
            if disable:
                new_mask = cur_mask | (1 << channel_id)
            else:
                new_mask = cur_mask & ~(1 << channel_id)

            success = self.bus.write_bytes(0x82, bytes([new_mask]))
            if success:
                logger.info(f"Set Channel {channel_id} TxDisable={disable} (Mask=0x{new_mask:02X})")
                self.model.channels[channel_id].tx_disabled = disable
            return success

    def set_all_tx_disable(self, disable: bool) -> bool:
        """批次開關 8 路雷射發射 (0x00 = All On, 0xFF = All Off)"""
        with self._lock:
            mask = 0xFF if disable else 0x00
            self.bus.switch_page(PAGE_02H_CTRL)
            success = self.bus.write_bytes(0x82, bytes([mask]))
            if success:
                logger.info(f"Batch set All TxDisable={disable} (Mask=0x{mask:02X})")
                for ch in self.model.channels:
                    ch.tx_disabled = disable
            return success

    def scram_emergency_cutoff(self) -> bool:
        """緊急 SCRAM 關斷：硬體級下發 0xFF 關閉所有雷射"""
        logger.warning("🚨 EMERGENCY SCRAM TRIGGERED! HARD CUTOFF DISPATCHED!")
        return self.set_all_tx_disable(True)

    def execute_cdb_authentication(self) -> dict:
        """執行 CDB 0x0100 挑戰認證"""
        with self._lock:
            res = self.cdb_engine.execute_module_authentication()
            self.model.trust_score = res.get("trust_score", 0)
            self.model.puf_status = res.get("puf_status", "UNKNOWN")
            self.model.anti_counterfeit = res.get("anti_counterfeit", "UNKNOWN")
            return res

    def start_polling(self, interval_s: float = 0.05):
        """啟動背景遙測輪詢執行緒"""
        if self.is_running:
            return
        self.poll_interval_s = interval_s
        self.is_running = True
        self._poll_thread = threading.Thread(target=self._polling_worker, daemon=True)
        self._poll_thread.start()
        logger.info(f"Telemetry polling thread started (Interval: {int(interval_s*1000)}ms / {int(1/interval_s)}Hz)")

    def stop_polling(self):
        """停止背景輪詢執行緒"""
        self.is_running = False
        if self._poll_thread and self._poll_thread.is_alive():
            self._poll_thread.join(timeout=1.0)
        logger.info("Telemetry polling thread stopped.")

    def _polling_worker(self):
        while self.is_running:
            try:
                self.poll_telemetry_once()
            except Exception as e:
                logger.error(f"Polling loop encountered error: {e}")
            time.sleep(self.poll_interval_s)
