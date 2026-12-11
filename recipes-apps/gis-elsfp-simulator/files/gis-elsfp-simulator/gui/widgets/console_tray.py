#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
/******************************************************************************
* File    : gui/widgets/console_tray.py
* Author  : Venom
* Purpose : Reusable Debug Console & Bus Trace Log Viewer.
* memo    : Provides real-time log streaming, multi-level filtering, and export.
**********************************************************************************/
"""

import os
from datetime import datetime
from PyQt5.QtWidgets import (
    QWidget, QFrame, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QTextEdit, QFileDialog
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor
from gui.theme import (
    C_BG_PANEL, C_BG_CARD, C_BORDER, C_NERV_AMBER, C_CYAN,
    C_GREEN, C_NERV_RED, C_TEXT_LIGHT
)
from common.logger import get_signal_emitter


class ConsoleTrayWidget(QFrame):
    """
    /******************************************************************************
    * Function : ConsoleTrayWidget
    * Author   : Venom
    * Purpose  : Renders bottom console tray with level filters and log exporter.
    * parameter: None
    * memo     : Connects to LogSignalEmitter for asynchronous log reception.
    **********************************************************************************/
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(f"background-color: {C_BG_PANEL}; border: 1px solid {C_BORDER}; border-radius: 4px; padding: 4px;")
        self.current_filter = "ALL"
        self.log_entries = []  # [(ts, lvl, msg)]

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 4, 6, 4)
        layout.setSpacing(4)

        # Control Bar (放大字體並移除易於嵌入式端變方塊之彩色 Emoji)
        top_bar = QHBoxLayout()
        c_title = QLabel("[CONSOLE] REUSABLE DEBUG CONSOLE & BUS LOG VIEWER")
        c_title.setStyleSheet(f"color: {C_NERV_AMBER}; font-weight: bold; font-size: 16px;")
        top_bar.addWidget(c_title)
        top_bar.addStretch(1)

        self.filter_buttons = {}
        for lvl in ["ALL", "DEBUG", "INFO", "WARN", "ERROR"]:
            btn = QPushButton(lvl)
            btn.setStyleSheet(f"background: #101624; color: {C_CYAN}; border: 1px solid {C_BORDER}; font-size: 14px; padding: 4px 10px;")
            btn.clicked.connect(lambda checked, l=lvl: self._set_filter(l))
            top_bar.addWidget(btn)
            self.filter_buttons[lvl] = btn

        btn_clear = QPushButton("CLEAR")
        btn_clear.setStyleSheet(f"background: #101624; color: #8A9BA8; border: 1px solid {C_BORDER}; font-size: 14px; padding: 4px 10px;")
        btn_clear.clicked.connect(self._clear_logs)
        top_bar.addWidget(btn_clear)

        btn_export = QPushButton("EXPORT LOG")
        btn_export.setStyleSheet(f"background: #2D1A04; color: {C_NERV_AMBER}; border: 1px solid {C_NERV_AMBER}; font-size: 14px; padding: 4px 12px; font-weight: bold;")
        btn_export.clicked.connect(self._export_log)
        top_bar.addWidget(btn_export)

        layout.addLayout(top_bar)

        # Text Console
        self.text_edit = QTextEdit()
        self.text_edit.setReadOnly(True)
        self.text_edit.setMinimumHeight(70)
        self.text_edit.setMaximumHeight(110)
        self.text_edit.setStyleSheet(f"background: #080B12; color: {C_TEXT_LIGHT}; border: 1px solid {C_BORDER}; font-family: 'DejaVu Sans Mono', monospace; font-size: 15px;")
        layout.addWidget(self.text_edit)

        # 連接日誌信號發射器
        emitter = get_signal_emitter()
        if emitter:
            emitter.log_received.connect(self.append_log)

    def append_log(self, ts: str, lvl: str, msg: str):
        """新增單條日誌記錄並依據過濾器刷新顯示"""
        self.log_entries.append((ts, lvl, msg))
        if len(self.log_entries) > 1000:
            self.log_entries.pop(0)

        if self._matches_filter(lvl):
            color = "#E2E8F0"
            if lvl == "DEBUG": color = "#64748B"
            elif lvl == "INFO": color = C_CYAN
            elif lvl in ("WARNING", "WARN"): color = C_NERV_AMBER
            elif lvl == "ERROR": color = C_NERV_RED

            formatted = f"<font color='#64748B'>[{ts}]</font> <font color='{color}'><b>[{lvl}]</b></font> {msg}"
            self.text_edit.append(formatted)
            # 自動捲動至最底部
            sb = self.text_edit.verticalScrollBar()
            sb.setValue(sb.maximum())

    def _matches_filter(self, lvl: str) -> bool:
        if self.current_filter == "ALL":
            return True
        if self.current_filter == "WARN" and lvl in ("WARNING", "WARN"):
            return True
        return self.current_filter == lvl

    def _set_filter(self, lvl: str):
        self.current_filter = lvl
        for k, btn in self.filter_buttons.items():
            if k == lvl:
                btn.setStyleSheet(f"background: #1E3A5F; color: #FFFFFF; border: 1px solid {C_CYAN}; font-size: 14px; padding: 4px 10px; font-weight: bold;")
            else:
                btn.setStyleSheet(f"background: #101624; color: {C_CYAN}; border: 1px solid {C_BORDER}; font-size: 14px; padding: 4px 10px;")

        self.text_edit.clear()
        for ts, l, msg in self.log_entries:
            if self._matches_filter(l):
                color = "#E2E8F0"
                if l == "DEBUG": color = "#64748B"
                elif l == "INFO": color = C_CYAN
                elif l in ("WARNING", "WARN"): color = C_NERV_AMBER
                elif l == "ERROR": color = C_NERV_RED
                self.text_edit.append(f"<font color='#64748B'>[{ts}]</font> <font color='{color}'><b>[{l}]</b></font> {msg}")

    def _clear_logs(self):
        self.log_entries.clear()
        self.text_edit.clear()

    def _export_log(self):
        default_name = f"elsfp_bus_trace_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
        out_dir = "logs"
        os.makedirs(out_dir, exist_ok=True)
        out_path = os.path.join(out_dir, default_name)
        try:
            with open(out_path, "w", encoding="utf-8") as f:
                for ts, lvl, msg in self.log_entries:
                    f.write(f"[{ts}] [{lvl}] {msg}\n")
            self.append_log(datetime.now().strftime("%H:%M:%S.000"), "INFO", f"Log successfully exported to: {out_path}")
        except Exception as e:
            self.append_log(datetime.now().strftime("%H:%M:%S.000"), "ERROR", f"Failed to export log: {e}")
