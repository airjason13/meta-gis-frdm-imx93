#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
/******************************************************************************
* File    : hal/base_bus.py
* Author  : Venom
* Purpose : Abstract Base Class for Hardware Bus Interfaces.
* memo    : Defines the standardized API for I3C, I2C, and Mock buses.
**********************************************************************************/
"""

from abc import ABC, abstractmethod
from typing import Optional, Tuple


class AbstractBusInterface(ABC):
    """
    /******************************************************************************
    * Function : AbstractBusInterface
    * Author   : Venom
    * Purpose  : Contract for physical and simulated communication buses.
    * parameter: None
    * memo     : All bus drivers must inherit from this base class.
    **********************************************************************************/
    """

    def __init__(self):
        self.last_latency_ms: float = 0.0
        self.current_page: Optional[int] = None
        self.is_open: bool = False

    @abstractmethod
    def open(self) -> bool:
        """開啟並初始化通訊總線介面"""
        pass

    @abstractmethod
    def close(self) -> None:
        """關閉總線介面並釋放資源"""
        pass

    @abstractmethod
    def read_bytes(self, reg_addr: int, length: int) -> Optional[bytes]:
        """
        自指定暫存器位址連續讀取位元組
        :param reg_addr: 暫存器起始地址 (0x00 ~ 0xFF)
        :param length: 讀取長度 (1 ~ 256 bytes)
        :return: bytes 物件，失敗則傳回 None
        """
        pass

    @abstractmethod
    def write_bytes(self, reg_addr: int, data: bytes) -> bool:
        """
        向指定暫存器位址連續寫入位元組
        :param reg_addr: 暫存器起始地址
        :param data: 欲寫入之位元組串
        :return: 成功傳回 True，失敗傳回 False
        """
        pass

    """
    /******************************************************************************
    * Function : switch_page
    * Arthur: Venom
    * Purpose: Switch CMIS Upper Page via Register 0x7F.
    * parameter: page (int) -> bool
    * memo: None
    **********************************************************************************/
    """
    def switch_page(self, page: int) -> bool:
        """
        切換 CMIS Upper Page (寫入暫存器 0x7F)
        :param page: 目標分頁編號 (0x00, 0x01, 0x02, 0x10, 0x9F 等)
        """
        if self.current_page is not None and self.current_page == page:
            return True
        success = self.write_bytes(0x7F, bytes([page]))
        if success:
            self.current_page = page
        return success

    @abstractmethod
    def send_rstdaa(self) -> bool:
        """發送廣播 RSTDAA (CCC 0x06)，降級目標端為 I2C 模式"""
        pass

    @abstractmethod
    def trigger_daa(self) -> bool:
        """觸發動態地址分派 (ENTDAA)，升級目標端為 I3C 模式"""
        pass

    @abstractmethod
    def get_bus_name(self) -> str:
        """獲取總線識別名稱"""
        pass

    def get_latency_ms(self) -> float:
        """獲取最近一次傳輸耗時 (ms)"""
        return self.last_latency_ms
