#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
/******************************************************************************
* File    : protocol/cmis_defs.py
* Author  : Venom
* Purpose : Standard CMIS 5.4 & OIF ELSFP register offsets, bit masks, and enums.
* memo    : Defines the architectural single source of truth for optical registers.
**********************************************************************************/
"""

from enum import IntEnum

# 分頁識別常數
PAGE_LOWER       = -1    # Lower Page (0x00 ~ 0x7F)
PAGE_00H_VENDOR  = 0x00  # Page 00h: Vendor Identification
PAGE_01H_CAPS    = 0x01  # Page 01h: Advertising & Capabilities
PAGE_02H_CTRL    = 0x02  # Page 02h: Module Controls (TxDisable, Power Mode)
PAGE_10H_TELEM   = 0x10  # Page 10h: Lane Telemetry (Optical Power, Bias Current)
PAGE_9FH_CDB     = 0x9F  # Page 9Fh: Command Data Block (Security & FW Upgrade)


class ModuleState(IntEnum):
    """CMIS 5.4 模組狀態機 (MSM)"""
    RESET    = 0x00
    LOW_PWR  = 0x01
    PWR_UP   = 0x02
    READY    = 0x03
    FAULT    = 0x04


class CMISReg:
    """暫存器地址偏移常數表"""
    # --- Lower Page 00h (0x00 ~ 0x7F) ---
    LOWER_IDENTIFIER        = 0x00  # 0x1E: ELSFP
    LOWER_REVISION          = 0x01  # 0x54: CMIS 5.4
    LOWER_FLAT_MEM_IND      = 0x02  # Flat memory indicator
    LOWER_MODULE_STATE      = 0x03  # Module MSM State (0x01: LowPwr, 0x03: Ready)
    LOWER_FAULT_FLAGS       = 0x08  # Module Fault Flags
    LOWER_TEMP_MSB          = 0x0E  # Temperature (1/256 °C)
    LOWER_TEMP_LSB          = 0x0F
    LOWER_VCC_MSB           = 0x10  # Supply Voltage (100 uV)
    LOWER_VCC_LSB           = 0x11
    LOWER_LASER_ACTIVE_MASK = 0x1A  # 8-Channel Laser Active Confirmation Mask (0xFF=All On)
    LOWER_PAGE_SELECT       = 0x7F  # Active Upper Page Select register

    # --- Upper Page 00h (Vendor Information: 0x80 ~ 0xFF) ---
    P00_VENDOR_NAME         = 0x80  # 16 Bytes ASCII
    P00_VENDOR_OUI          = 0x90  # 3 Bytes IEEE OUI
    P00_PART_NUMBER         = 0x93  # 16 Bytes ASCII
    P00_REVISION_NUM        = 0xA3  # 2 Bytes ASCII
    P00_SERIAL_NUMBER       = 0xA5  # 16 Bytes ASCII
    P00_DATE_CODE           = 0xB5  # 8 Bytes ASCII (YYYYMMDD)

    # --- Upper Page 02h (Module Controls) ---
    P02_MODULE_CTRL         = 0x80  # Low power mode request
    P02_TX_DISABLE          = 0x82  # 8-Channel TxDisable Bitmask (Bit 0: CH0, 1: Disabled)

    # --- Upper Page 10h (Lane Telemetry) ---
    P10_OPT_POWER_BASE      = 0x80  # 8 Channels x 2 Bytes (0.1 uW) -> 0x80 ~ 0x8F
    P10_BIAS_CURRENT_BASE   = 0x90  # 8 Channels x 2 Bytes (2 uA)   -> 0x90 ~ 0x9F

    # --- Upper Page 9Fh (CDB Security & Authentication) ---
    P9F_CDB_STATUS          = 0x80  # CDB Status (Bit 7: Busy, Bits 0..3: Status)
    P9F_CDB_RETURN_CODE     = 0x81  # CDB Return Code (0x00: Success)
    P9F_CDB_COMMAND_MSB     = 0x82  # Command Code (e.g. 0x0100 Module Authenticate)
    P9F_CDB_COMMAND_LSB     = 0x83
    P9F_CDB_PAYLOAD_LEN     = 0x84  # Payload Length
    P9F_CDB_PAYLOAD_START   = 0x86  # Challenge / Response data buffer
