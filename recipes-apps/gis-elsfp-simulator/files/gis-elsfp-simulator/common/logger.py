#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
/******************************************************************************
* File    : common/logger.py
* Author  : Venom
* Purpose : Reusable multi-level logging module with rotating file handler
*           and PyQt5 Signal integration for real-time UI console streaming.
* memo    : Provides standard logging levels: DEBUG, INFO, WARN, ERROR.
**********************************************************************************/
"""

import os
import sys
import logging
from logging.handlers import RotatingFileHandler
from datetime import datetime

# 檢查 PyQt5 是否可用於信號發射
try:
    from PyQt5.QtCore import QObject, pyqtSignal
    HAS_PYQT = True
except ImportError:
    HAS_PYQT = False
    class QObject: pass


class LogSignalEmitter(QObject):
    """PyQt5 信號轉發器，用於將日誌行即時推播至 GUI 視窗"""
    if HAS_PYQT:
        log_received = pyqtSignal(str, str, str)  # (timestamp, level, message)
    else:
        def emit(self, *args): pass


class QtLogHandler(logging.Handler):
    """客製化 Logging Handler，將日誌轉換為 Qt 信號"""
    def __init__(self, emitter: LogSignalEmitter):
        super().__init__()
        self.emitter = emitter

    def emit(self, record):
        try:
            msg = self.format(record)
            ts = datetime.fromtimestamp(record.created).strftime("%H:%M:%S.%f")[:-3]
            lvl = record.levelname
            if HAS_PYQT and self.emitter:
                self.emitter.log_received.emit(ts, lvl, msg)
        except Exception:
            self.handleError(record)


class LoggerModule:
    """
    /******************************************************************************
    * Function : LoggerModule
    * Author   : Venom
    * Purpose  : Centralized logging manager. Configures console, rotating file,
    *            and Qt UI stream handlers.
    * parameter: log_dir, log_filename, default_level -> LoggerModule instance
    * memo     : Thread-safe and supports sub-system logger creation.
    **********************************************************************************/
    """
    _instance = None

    def __init__(self, log_dir="logs", log_filename="elsfp_host.log", default_level=logging.INFO):
        self.log_dir = log_dir
        self.log_filename = log_filename
        self.log_filepath = os.path.join(log_dir, log_filename)
        try:
            os.makedirs(log_dir, exist_ok=True)
        except OSError:
            # Fallback to /tmp if current dir is read-only
            self.log_dir = "/tmp"
            self.log_filepath = os.path.join(self.log_dir, log_filename)
        
        self.emitter = LogSignalEmitter() if HAS_PYQT else None
        self._init_root_logger(default_level)

    def _init_root_logger(self, default_level):
        self.root_logger = logging.getLogger("GIS_ELSFP")
        self.root_logger.setLevel(default_level)
        self.root_logger.propagate = False

        if not self.root_logger.handlers:
            fmt = logging.Formatter(
                "[%(asctime)s.%(msecs)03d] [%(levelname)s] [%(name)s] %(message)s",
                datefmt="%H:%M:%S"
            )

            # 1. 控制台標準輸出
            ch = logging.StreamHandler(sys.stdout)
            ch.setLevel(default_level)
            ch.setFormatter(fmt)
            self.root_logger.addHandler(ch)

            # 2. 自動輪替檔案輸出 (最大 5MB，保留 5 份備份)
            try:
                fh = RotatingFileHandler(
                    self.log_filepath, maxBytes=5 * 1024 * 1024, backupCount=5, encoding="utf-8"
                )
                fh.setLevel(logging.DEBUG)  # 檔案記錄完整 DEBUG
                fh.setFormatter(fmt)
                self.root_logger.addHandler(fh)
            except Exception as e:
                pass

            # 3. Qt GUI 即時信號轉發 Handler
            if self.emitter:
                qh = QtLogHandler(self.emitter)
                qh.setLevel(default_level)
                qh.setFormatter(fmt)
                self.root_logger.addHandler(qh)

    def set_level(self, level):
        """動態調整日誌級別"""
        if isinstance(level, str):
            level = getattr(logging, level.upper(), logging.INFO)
        self.root_logger.setLevel(level)
        for h in self.root_logger.handlers:
            h.setLevel(level)

    def get_logger(self, name: str) -> logging.Logger:
        """獲取子系統專屬 Logger (例如: 'GIS_ELSFP.HAL', 'GIS_ELSFP.CMIS')"""
        return self.root_logger.getChild(name)


# 全域單例助手
_GLOBAL_MGR = None

def get_logger(name: str = "Host") -> logging.Logger:
    """便捷獲取 Logger 實例"""
    global _GLOBAL_MGR
    if _GLOBAL_MGR is None:
        _GLOBAL_MGR = LoggerModule()
    return _GLOBAL_MGR.get_logger(name)

def get_signal_emitter() -> LogSignalEmitter:
    """獲取 Qt 信號發射器"""
    global _GLOBAL_MGR
    if _GLOBAL_MGR is None:
        _GLOBAL_MGR = LoggerModule()
    return _GLOBAL_MGR.emitter
