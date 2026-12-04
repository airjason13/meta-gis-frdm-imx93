#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
/******************************************************************************
* File    : hal/i2c_bus.py
* Author  : Venom
* Purpose : Standard Linux /dev/i2c-* device bus driver using native ioctl.
*           Supports Raspberry Pi 4/5 (/dev/i2c-1) and i.MX93 (/dev/i2c-8).
* memo    : Employs I2C_RDWR atomic Repeated Start transfers and I2C_SLAVE_FORCE.
**********************************************************************************/
"""

import os
import fcntl
import struct
import time
from typing import Optional
from .base_bus import AbstractBusInterface
from common.logger import get_logger

logger = get_logger("HAL.I2C")

# Linux I2C ioctl 常數定義
I2C_SLAVE       = 0x0703
I2C_SLAVE_FORCE = 0x0706
I2C_RDWR        = 0x0707

I2C_M_RD        = 0x0001

import ctypes

# 全域定義 Linux i2c_rdwr ioctl 結構體 (避免在 20Hz 輪詢中重複建立 ctypes 類別造成記憶體洩漏)
class _I2CMsg(ctypes.Structure):
    _fields_ = [
        ('addr', ctypes.c_uint16),
        ('flags', ctypes.c_uint16),
        ('len', ctypes.c_uint16),
        ('buf', ctypes.c_char_p)
    ]

class _I2CRdwrIoctlData(ctypes.Structure):
    _fields_ = [
        ('msgs', ctypes.POINTER(_I2CMsg)),
        ('nmsgs', ctypes.c_uint32)
    ]


class I2CDevBus(AbstractBusInterface):
    """
    /******************************************************************************
    * Function : I2CDevBus
    * Author   : Venom
    * Purpose  : Cross-platform Linux I2C driver for RPi 4/5 and i.MX93.
    * parameter: device_path, target_addr -> I2CDevBus instance
    * memo     : High-speed atomic repeated-start reads via I2C_RDWR.
    **********************************************************************************/
    """

    def __init__(self, dev_path: str = "/dev/i2c-1", target_addr: int = 0x50):
        super().__init__()
        self.dev_path = dev_path
        self.target_addr = target_addr
        self.fd: Optional[int] = None

        # 預先配置 ctypes 緩衝區與傳輸訊息陣列，達成 0% 動態配置記憶體
        self._c_write_buf = ctypes.create_string_buffer(1)
        self._c_read_buf = ctypes.create_string_buffer(256)
        self._msg_array = (_I2CMsg * 2)(
            _I2CMsg(addr=self.target_addr, flags=0, len=1, buf=ctypes.cast(self._c_write_buf, ctypes.c_char_p)),
            _I2CMsg(addr=self.target_addr, flags=I2C_M_RD, len=0, buf=ctypes.cast(self._c_read_buf, ctypes.c_char_p))
        )
        self._rdwr_data = _I2CRdwrIoctlData(msgs=self._msg_array, nmsgs=2)

    """
    /******************************************************************************
    * Function : _ensure_imx93_environment
    * Arthur: Venom
    * Purpose: Ensure i.MX93 /dev/i2c-8 has dummy 0x50 registered and STM32 dropped to I2C.
    * parameter: None -> None
    * memo: Handles zero-jumper dynamic degradation and virtual adapter node.
    **********************************************************************************/
    """
    def _ensure_imx93_environment(self) -> None:
        if "i2c-8" in self.dev_path:
            sysfs_dev = f"/sys/bus/i2c/devices/8-{self.target_addr:04x}"
            new_dev_path = "/sys/bus/i2c/devices/i2c-8/new_device"
            if not os.path.exists(sysfs_dev) and os.path.exists(new_dev_path):
                try:
                    with open(new_dev_path, "w") as f:
                        f.write(f"dummy 0x{self.target_addr:02x}\n")
                    logger.info(f"[I2C] Registered dummy device 8-{self.target_addr:04x}")
                except Exception as e:
                    logger.debug(f"[I2C] Failed to register dummy device: {e}")

    """
    /******************************************************************************
    * Function : _probe_i2c_cmis
    * Arthur: Venom
    * Purpose: Probe STM32 over Legacy I2C (0x50) for valid CMIS 5.4 header (1E 54)
    * parameter: None -> bool
    * memo: Critical guard before RSTDAA: prevents sending 0x7E while already in I2C mode
    **********************************************************************************/
    """
    def _probe_i2c_cmis(self) -> bool:
        if self.fd is None:
            return False
        try:
            self._c_write_buf[0] = 0x00
            self._msg_array[0].addr = self.target_addr
            self._msg_array[1].addr = self.target_addr
            self._msg_array[1].len = 4
            fcntl.ioctl(self.fd, I2C_RDWR, self._rdwr_data)
            raw = self._c_read_buf.raw[:4]
            return len(raw) == 4 and raw[0] == 0x1E and raw[1] == 0x54
        except Exception:
            return False

    """
    /******************************************************************************
    * Function : open
    * Arthur: Venom
    * Purpose: Open I2C device node with I2C_SLAVE_FORCE and safely align STM32 to I2C
    * parameter: None -> bool
    * memo: On i.MX93 (/dev/i2c-8), runs state-aware send_rstdaa() only if I2C probe misses
    **********************************************************************************/
    """
    def open(self) -> bool:
        if not os.path.exists(self.dev_path):
            logger.warning(f"I2C device node not found: {self.dev_path}")
            self.is_open = False
            return False

        self._ensure_imx93_environment()

        try:
            self.fd = os.open(self.dev_path, os.O_RDWR)
            # 使用 I2C_SLAVE_FORCE 確保即使有核心 dummy 驅動也能強制存取
            fcntl.ioctl(self.fd, I2C_SLAVE_FORCE, self.target_addr)
            self.current_page = None
            self.is_open = True

            # 在 i.MX93 雙模匯流排上，先確認是否已在 I2C 模式；若仍在 I3C 才自動透過 RSTDAA 降軌
            if "i2c-8" in self.dev_path and os.path.exists("/sys/kernel/i3c_tool/send_rstdaa"):
                self.send_rstdaa()

            logger.info(f"Opened I2C device {self.dev_path} @ 0x{self.target_addr:02X}")
            return True
        except Exception as e:
            logger.error(f"Failed to open I2C dev {self.dev_path}: {e}")
            if self.fd is not None:
                os.close(self.fd)
                self.fd = None
            self.is_open = False
            return False

    def close(self) -> None:
        if self.fd is not None:
            try:
                os.close(self.fd)
            except OSError:
                pass
            self.fd = None
        self.is_open = False
        logger.info(f"Closed I2C dev {self.dev_path}")

    """
    /******************************************************************************
    * Function : read_bytes
    * Arthur: Venom
    * Purpose: 使用 I2C_RDWR 執行兩段式原子讀取 (Write Reg -> Repeated Start -> Read Data)
    * parameter: reg_addr: int, length: int -> Optional[bytes]
    * memo: 採用預先配置之 ctypes 緩衝結構，零動態類別定義，徹底根除記憶體洩漏
    **********************************************************************************/
    """
    def read_bytes(self, reg_addr: int, length: int) -> Optional[bytes]:
        if not self.is_open or self.fd is None:
            return None

        t0 = time.perf_counter()
        try:
            self._c_write_buf[0] = reg_addr
            self._msg_array[0].addr = self.target_addr
            self._msg_array[1].addr = self.target_addr
            self._msg_array[1].len = length
            
            fcntl.ioctl(self.fd, I2C_RDWR, self._rdwr_data)

            self.last_latency_ms = (time.perf_counter() - t0) * 1000.0
            return bytes(self._c_read_buf.raw[:length])

        except Exception as e:
            # 若 I2C_RDWR 失敗，降級使用連續 write + read 嘗試
            try:
                os.write(self.fd, bytes([reg_addr]))
                data = os.read(self.fd, length)
                self.last_latency_ms = (time.perf_counter() - t0) * 1000.0
                return data
            except Exception as e2:
                self.last_latency_ms = (time.perf_counter() - t0) * 1000.0
                logger.error(f"I2C read failed at Reg 0x{reg_addr:02X}: {e} / {e2}")
                return None

    def write_bytes(self, reg_addr: int, data: bytes) -> bool:
        """寫入暫存器首字節與後續負載資料"""
        if not self.is_open or self.fd is None:
            return False

        t0 = time.perf_counter()
        try:
            payload = bytes([reg_addr]) + data
            os.write(self.fd, payload)
            self.last_latency_ms = (time.perf_counter() - t0) * 1000.0
            return True
        except Exception as e:
            self.last_latency_ms = (time.perf_counter() - t0) * 1000.0
            logger.error(f"I2C write failed at Reg 0x{reg_addr:02X}: {e}")
            return False

    """
    /******************************************************************************
    * Function : send_rstdaa
    * Arthur: Venom
    * Purpose: State-aware broadcast RSTDAA (CCC 0x06) to downgrade STM32 to Legacy I2C
    * parameter: None -> bool
    * memo: Probes I2C 0x50 first; NEVER sends RSTDAA if already in I2C (avoids 0x7E
    *       snoop re-entering I3C). Polls I2C readiness every 0.5ms (~1.2ms typical).
    **********************************************************************************/
    """
    def send_rstdaa(self) -> bool:
        # 1. 狀態感知防呆：若已在 Legacy I2C 0x50 可讀，嚴禁重複發送 RSTDAA (開頭 0x7E 會反向升軌進 I3C!)
        if self._probe_i2c_cmis():
            logger.info("[I2C] Target already responding in Legacy I2C @ 0x50; skipped RSTDAA.")
            return True

        rstdaa_path = "/sys/kernel/i3c_tool/send_rstdaa"
        daa_path = "/sys/kernel/i3c_tool/trigger_daa"
        if not os.path.exists(rstdaa_path):
            logger.info("[I2C] i3c_tool not present; operating in native Legacy I2C mode.")
            return True

        # 2. 目前不在 I2C -> 發送廣播 RSTDAA (CCC 0x06) 並快速輪詢 (~1.19ms 平均降軌)
        try:
            t0 = time.perf_counter()
            with open(rstdaa_path, "w") as f:
                f.write("1\n")
            while (time.perf_counter() - t0) < 0.500:
                if self._probe_i2c_cmis():
                    elapsed_ms = (time.perf_counter() - t0) * 1000.0
                    self.current_page = None
                    logger.info(f"[I2C] Broadcast RSTDAA downgrade succeeded in {elapsed_ms:.2f}ms.")
                    return True
                time.sleep(0.0005)

            # 3. 容錯：若 STM32 處於 I3C LISTEN (無 DA) 導致未觸發 DAUPDF，先 ENTDAA 賦址再 RSTDAA 降軌
            if os.path.exists(daa_path):
                logger.warning("[I2C] RSTDAA poll timed out; recovering via ENTDAA -> RSTDAA sequence...")
                with open(daa_path, "w") as f:
                    f.write("1\n")
                time.sleep(0.015)
                t1 = time.perf_counter()
                with open(rstdaa_path, "w") as f:
                    f.write("1\n")
                while (time.perf_counter() - t1) < 0.500:
                    if self._probe_i2c_cmis():
                        self.current_page = None
                        logger.info("[I2C] Recovered STM32 back to Legacy I2C @ 0x50.")
                        return True
                    time.sleep(0.0005)

            logger.error("[I2C] Failed to confirm Legacy I2C @ 0x50 after RSTDAA.")
            return False
        except Exception as e:
            logger.error(f"[I2C] Failed to send RSTDAA: {e}")
            return False

    """
    /******************************************************************************
    * Function : trigger_daa
    * Arthur: Venom
    * Purpose: Upgrade STM32 from Legacy I2C (0x50/0x7E) to MIPI I3C via pure 2-step ENTDAA
    * parameter: None -> bool
    * memo: Step 1 trigger_daa emits 0x7E snoop wakeup -> 10ms wait -> Step 2 ENTDAA -> 3m speed
    **********************************************************************************/
    """
    def trigger_daa(self) -> bool:
        """
        純標準 2-Step 0x7E 嗅探 + ENTDAA 動態升軌：
        Step 1: 下發 trigger_daa 發出 0x7E 廣播喚醒 STM32 I2C1 (OA2=0x7E) 於 STOPF 後切至 AF3_I3C1 純 LISTEN。
        Step 2: 等待 10ms 後下發第二次 trigger_daa，執行標準 ENTDAA 動態分配任意合法 DA 並鎖定 3.0MHz SDR。
        """
        daa_path = "/sys/kernel/i3c_tool/trigger_daa"
        speed_path = "/sys/kernel/i3c_tool/set_speed"
        if not os.path.exists(daa_path):
            logger.warning("[I2C->I3C] /sys/kernel/i3c_tool/trigger_daa not found.")
            return False

        logger.info("[I2C->I3C] Upgrading via 2-step 0x7E snoop + pure standard ENTDAA...")
        try:
            with open(daa_path, "w") as f:
                f.write("1\n")
            time.sleep(0.010)
            with open(daa_path, "w") as f:
                f.write("1\n")
            if os.path.exists(speed_path):
                with open(speed_path, "w") as f:
                    f.write("3m\n")
            self.current_page = None
            logger.info("[I2C->I3C] Pure ENTDAA upgrade completed (3.0MHz SDR locked).")
            return True
        except Exception as e:
            logger.error(f"[I2C->I3C] Failed to trigger pure ENTDAA: {e}")
            return False

    def get_bus_name(self) -> str:
        return f"Legacy I2C ({self.dev_path} @ 0x{self.target_addr:02X})"
