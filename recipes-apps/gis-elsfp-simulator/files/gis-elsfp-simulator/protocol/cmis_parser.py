#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
/******************************************************************************
* File    : protocol/cmis_parser.py
* Author  : Venom
* Purpose : CMIS 5.4 Telemetry and Configuration encoder / decoder routines.
* memo    : High-precision conversions for optical power, bias, temperature, voltage.
**********************************************************************************/
"""

import math
from typing import Tuple, List


class CMISParser:
    """
    /******************************************************************************
    * Function : CMISParser
    * Author   : Venom
    * Purpose  : Binary encoding/decoding helper for CMIS 5.4 standard types.
    * parameter: None
    * memo     : Pure stateless utility functions.
    **********************************************************************************/
    """

    @staticmethod
    def decode_temperature(msb: int, lsb: int) -> float:
        """
        CMIS 5.4 溫度解碼：16-bit 2's complement, 單位 1/256 °C
        範圍: -128 °C ~ +128 °C
        """
        raw = (msb << 8) | lsb
        if raw >= 0x8000:
            raw -= 0x10000
        return round(raw / 256.0, 2)

    @staticmethod
    def encode_temperature(temp_c: float) -> Tuple[int, int]:
        """溫度編碼為 2 位元組 (MSB, LSB)"""
        val = int(round(temp_c * 256.0))
        if val < 0:
            val += 0x10000
        val = max(0, min(0xFFFF, val))
        return (val >> 8) & 0xFF, val & 0xFF

    @staticmethod
    def decode_voltage(msb: int, lsb: int) -> float:
        """
        CMIS 5.4 供電電壓解碼：16-bit unsigned, 單位 100 uV (0.1 mV)
        例如: 33150 -> 3.315 V
        """
        raw = (msb << 8) | lsb
        return round(raw * 0.0001, 3)

    @staticmethod
    def encode_voltage(voltage_v: float) -> Tuple[int, int]:
        """供電電壓編碼為 2 位元組"""
        raw = int(round(voltage_v / 0.0001))
        raw = max(0, min(0xFFFF, raw))
        return (raw >> 8) & 0xFF, raw & 0xFF

    @staticmethod
    def decode_optical_power(msb: int, lsb: int) -> Tuple[float, float]:
        """
        CMIS 5.4 光功率解碼：16-bit unsigned, 單位 0.1 uW
        傳回: (mW, dBm)
        """
        raw_0_1uW = (msb << 8) | lsb
        power_mW = (raw_0_1uW * 0.1) / 1000.0  # 轉為 mW
        if power_mW > 0.0001:
            power_dBm = round(10.0 * math.log10(power_mW), 2)
        else:
            power_dBm = -40.0  # 極限底噪或關閉
        return round(power_mW, 3), power_dBm

    @staticmethod
    def decode_bias_current(msb: int, lsb: int) -> float:
        """
        CMIS 5.4 雷射偏壓解碼：16-bit unsigned, 單位 2 uA
        傳回: 偏壓電流 (mA)
        """
        raw_2uA = (msb << 8) | lsb
        bias_mA = (raw_2uA * 2.0) / 1000.0
        return round(bias_mA, 2)

    @staticmethod
    def decode_ascii(data: bytes) -> str:
        """解析 ASCII 字串，過濾尾端空格與 null"""
        try:
            return data.decode("ascii", errors="replace").strip("\x00 \r\n")
        except Exception:
            return ""

    @staticmethod
    def decode_tx_disable(mask: int) -> List[bool]:
        """
        解碼 8 通道 TxDisable 狀態 (1: Disabled, 0: Enabled)
        傳回 8 個布林值清單: True 代表正在開光發射 (Active Lasing)
        """
        return [(mask & (1 << ch)) == 0 for ch in range(8)]

    @staticmethod
    def encode_tx_disable(active_channels: List[bool]) -> int:
        """
        根據 8 個通道的開光意圖生成 TxDisable 暫存器遮罩
        active_channels[ch] == True -> TxDisable 位元為 0
        active_channels[ch] == False -> TxDisable 位元為 1
        """
        mask = 0
        for ch in range(min(8, len(active_channels))):
            if not active_channels[ch]:
                mask |= (1 << ch)
        return mask & 0xFF
