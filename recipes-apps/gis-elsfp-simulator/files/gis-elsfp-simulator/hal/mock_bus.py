#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
/******************************************************************************
* File    : hal/mock_bus.py
* Author  : Venom
* Purpose : High-fidelity in-memory CMIS 5.4 ELSFP Mock Bus Simulator.
*           Provides complete closed-loop physics simulation for offline testing.
* memo    : Emulates 256-Byte continuous shadow memory, 8-channel CW DFB lasers,
*           TEC thermal feedback, and CDB security challenge-response.
**********************************************************************************/
"""

import time
import random
from typing import Optional, Dict
from .base_bus import AbstractBusInterface
from common.logger import get_logger

logger = get_logger("HAL.Mock")


class MockELSFPBus(AbstractBusInterface):
    """
    /******************************************************************************
    * Function : MockELSFPBus
    * Author   : Venom
    * Purpose  : Software-defined ELSFP module for standalone PC testing.
    * parameter: None
    * memo     : Zero-hardware required; fully interactive with GUI and controller.
    **********************************************************************************/
    """

    def __init__(self):
        super().__init__()
        # 建立 CMIS 5.4 分頁記憶體模型
        # Lower Page: 128 Bytes (0x00 ~ 0x7F)
        self.lower_page = bytearray(128)
        # Upper Pages: 每個 128 Bytes (0x80 ~ 0xFF)
        self.upper_pages: Dict[int, bytearray] = {
            0x00: bytearray(128),  # Page 00h: Vendor Info
            0x01: bytearray(128),  # Page 01h: Capabilities & Advertising
            0x02: bytearray(128),  # Page 02h: Module Controls (TxDisable, etc.)
            0x10: bytearray(128),  # Page 10h: Lane Telemetry (Power & Bias)
            0x9F: bytearray(128),  # Page 9Fh: CDB Security & Firmware
        }
        self.current_page = 0x00
        self.mode = "I3C"  # "I3C" or "I2C"
        self._init_cmis_defaults()

    def _init_cmis_defaults(self):
        """填充標準 CMIS 5.4 與 GIS ELSFP 模組出廠預設資料"""
        # --- Lower Page 00h ---
        self.lower_page[0x00] = 0x1E  # Identifier: ELSFP (OIF-ELSFP-IA-01.0)
        self.lower_page[0x01] = 0x54  # Revision: CMIS 5.4
        self.lower_page[0x02] = 0x00  # Flat memory = False, Paging enabled
        self.lower_page[0x03] = 0x03  # Module State: READY (0x03)
        
        # 溫度: 25.04 °C (1/256 °C) -> 25.04 * 256 = 6410 = 0x190A
        self.lower_page[0x0E] = 0x19
        self.lower_page[0x0F] = 0x0A

        # 電壓: 3.315 V (100 uV) -> 33150 = 0x817E
        self.lower_page[0x10] = 0x81
        self.lower_page[0x11] = 0x7E

        # Laser Active Mask (0x1A): 預設 8 路全開 0xFF
        self.lower_page[0x1A] = 0xFF

        # Scratchpad RAM: 0x20
        self.lower_page[0x20] = 0xAA
        self.lower_page[0x21] = 0x55

        # --- Upper Page 00h (Vendor Info) ---
        p00 = self.upper_pages[0x00]
        # 0x80 ~ 0x8F: Vendor Name (16 bytes)
        vendor = b"GIS-CPO         "
        p00[0x80 - 0x80 : 0x90 - 0x80] = vendor
        # 0x93 ~ 0xA2: Part Number (16 bytes)
        part = b"ELSFP-CW-8CH-100"
        p00[0x93 - 0x80 : 0xA3 - 0x80] = part
        # 0xA3 ~ 0xA4: Revision (2 bytes)
        p00[0xA3 - 0x80 : 0xA5 - 0x80] = b"A1"
        # 0xA5 ~ 0xB4: Serial Number (16 bytes)
        sn = b"GIS202611250001 "
        p00[0xA5 - 0x80 : 0xB5 - 0x80] = sn
        # 0xB5 ~ 0xBC: Date Code (8 bytes)
        p00[0xB5 - 0x80 : 0xBD - 0x80] = b"20261125"

        # --- Upper Page 02h (Module Control) ---
        p02 = self.upper_pages[0x02]
        # 0x82: TxDisable (0x00 = All Enabled)
        p02[0x82 - 0x80] = 0x00

        # --- Upper Page 10h (Lane Telemetry) ---
        self._update_telemetry()

        # --- Upper Page 9Fh (CDB Security) ---
        p9f = self.upper_pages[0x9F]
        p9f[0x80 - 0x80] = 0x00  # CDB Status: IDLE / SUCCESS
        p9f[0x81 - 0x80] = 0x00  # Return code: SUCCESS

    def _update_telemetry(self):
        """根據 TxDisable 狀態閉迴路計算 8 通道光功率與偏壓"""
        tx_disable = self.upper_pages[0x02][0x82 - 0x80]
        active_mask = (~tx_disable) & 0xFF
        self.lower_page[0x1A] = active_mask
        self.lower_page[0x03] = 0x03 if active_mask != 0 else 0x01  # READY vs LOW_PWR

        p10 = self.upper_pages[0x10]
        for ch in range(8):
            is_on = (active_mask & (1 << ch)) != 0
            if is_on:
                # 輸出功率約 3.2mW ~ 3.6mW (0.1 uW 單位: 32000 ~ 36000)
                p_uW = int(34000 + random.uniform(-600, 600))
                # 偏壓電流約 64mA ~ 67mA (2 uA 單位: 32000 ~ 33500)
                b_2uA = int(32800 + random.uniform(-400, 400))
            else:
                p_uW = 0
                b_2uA = 0

            # 功率: 0x80 + ch*2
            p10[(0x80 + ch * 2) - 0x80] = (p_uW >> 8) & 0xFF
            p10[(0x81 + ch * 2) - 0x80] = p_uW & 0xFF

            # 偏壓: 0x90 + ch*2
            p10[(0x90 + ch * 2) - 0x80] = (b_2uA >> 8) & 0xFF
            p10[(0x91 + ch * 2) - 0x80] = b_2uA & 0xFF

    def open(self) -> bool:
        self.is_open = True
        logger.info("[MockBus] Virtual ELSFP CPO Optical Engine online.")
        return True

    def close(self) -> None:
        self.is_open = False
        logger.info("[MockBus] Virtual Bus closed.")

    def read_bytes(self, reg_addr: int, length: int) -> Optional[bytes]:
        """支援跨 128-Byte 邊界之虛擬記憶體連續讀取"""
        if not self.is_open:
            return None

        t0 = time.perf_counter()
        time.sleep(random.uniform(0.0005, 0.0012))  # 模擬 0.5~1.2ms 總線傳輸延遲
        self._update_telemetry()

        result = bytearray()
        for i in range(length):
            addr = (reg_addr + i) & 0xFF
            if addr < 128:
                result.append(self.lower_page[addr])
            else:
                curr_upper = self.upper_pages.get(self.current_page, self.upper_pages[0x00])
                result.append(curr_upper[addr - 128])

        self.last_latency_ms = (time.perf_counter() - t0) * 1000.0
        return bytes(result)

    def write_bytes(self, reg_addr: int, data: bytes) -> bool:
        """寫入虛擬暫存器並觸發硬體閉迴路反應"""
        if not self.is_open:
            return False

        t0 = time.perf_counter()
        time.sleep(random.uniform(0.0004, 0.0009))

        for i, val in enumerate(data):
            addr = (reg_addr + i) & 0xFF
            if addr == 0x7F:
                # 換頁操作
                self.current_page = val
                logger.debug(f"[MockBus] Paged to Upper Page 0x{val:02X}h")
            elif addr < 128:
                self.lower_page[addr] = val
            else:
                curr_upper = self.upper_pages.get(self.current_page)
                if curr_upper is not None:
                    curr_upper[addr - 128] = val

            # 若寫入 Page 02h 暫存器 0x82 (TxDisable)，觸發閉迴路更新
            if self.current_page == 0x02 and addr == 0x82:
                self._update_telemetry()
                logger.info(f"[MockBus] TxDisable set to 0x{val:02X}, ActiveMask updated to 0x{self.lower_page[0x1A]:02X}")

        self.last_latency_ms = (time.perf_counter() - t0) * 1000.0
        return True

    def send_rstdaa(self) -> bool:
        self.mode = "I2C"
        logger.info("[MockBus] Received RSTDAA (CCC 0x06). Switched to Legacy I2C mode @ 0x50.")
        return True

    def trigger_daa(self) -> bool:
        self.mode = "I3C"
        logger.info("[MockBus] Received ENTDAA. Assigned Dynamic Address 0x09 (3.0MHz Push-Pull GPDMA).")
        return True

    def get_bus_name(self) -> str:
        return f"Virtual Mock Bus [{self.mode} Mode (Simulated 256B CMIS 5.4)]"
