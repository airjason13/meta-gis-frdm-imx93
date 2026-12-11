#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
/******************************************************************************
* File    : gui/widgets/tab_module_info.py
* Author  : Venom
* Purpose : Tab 1: ELSFP Module Information & CMIS 5.4 Memory Inspector Widget.
* memo    : Displays module identity cards, MSM progression, and 128B hex dumps.
**********************************************************************************/
"""

from PyQt5.QtWidgets import (
    QWidget, QFrame, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QTableWidget, QTableWidgetItem, QComboBox,
    QHeaderView, QAbstractItemView
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QFont
from gui.theme import (
    C_BG_CARD, C_BORDER, C_NERV_AMBER, C_CYAN, C_GREEN,
    C_TEXT_LIGHT, C_TEXT_MUTED
)
from core.module_model import ELSFPModuleModel
from protocol.cmis_defs import ModuleState


class TabModuleInfoWidget(QWidget):
    """
    /******************************************************************************
    * Function : TabModuleInfoWidget
    * Author   : Venom
    * Purpose  : Renders Page 1: Module identification, MSM, and Hex matrix.
    * parameter: None
    * memo     : Dynamically updates fields via update_from_model().
    **********************************************************************************/
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        # 1. Identity Grid
        grid_frame = QFrame()
        grid_frame.setStyleSheet(f"background-color: {C_BG_CARD}; border: 1px solid {C_BORDER}; border-radius: 4px; padding: 8px;")
        glay = QGridLayout(grid_frame)
        glay.setSpacing(8)

        self.val_labels = {}
        fields = [
            ("VENDOR NAME", "vendor_name", "GIS-CPO", C_NERV_AMBER),
            ("PART NUMBER", "part_number", "ELSFP-CW-8CH-100G", C_CYAN),
            ("SERIAL NUMBER", "serial_number", "GIS202611250001", C_TEXT_LIGHT),
            ("DATE CODE", "date_code", "20261125 [Y26 W47]", C_TEXT_LIGHT),
            ("REVISION", "revision", "A1 [Tapeout Prod]", C_TEXT_LIGHT),
            ("FORM FACTOR", "form_factor", "ELSFP (OIF-ELSFP-IA-01.0)", C_GREEN),
            ("MAX POWER CLASS", "power_class", "Class 8 (20W Target)", C_NERV_AMBER),
            ("ACTIVE FIRMWARE", "firmware_rev", "v2.1.0-RC3 [Dual Bank A]", C_CYAN),
            ("TARGET HW ID", "target_hw_id", "STM32H533 (PID: 0x020813811000)", C_TEXT_LIGHT),
            ("MODULE STATE", "module_state", "READY (0x03) // ACTIVE", C_GREEN),
        ]

        for i, (k, prop, init_val, col) in enumerate(fields):
            r = i // 2
            c = (i % 2) * 2
            lbl_k = QLabel(k)
            lbl_k.setStyleSheet("color: #8A9BA8; font-size: 15px; font-weight: bold;")
            lbl_v = QLabel(init_val)
            lbl_v.setStyleSheet(f"color: {col}; font-size: 16px; font-weight: bold; background: #0B0F1A; padding: 5px 8px; border: 1px solid {C_BORDER}; border-radius: 3px;")
            glay.addWidget(lbl_k, r, c)
            glay.addWidget(lbl_v, r, c + 1)
            self.val_labels[prop] = lbl_v

        layout.addWidget(grid_frame)

        # 2. Module State Machine (MSM) visual progression
        msm_frame = QFrame()
        msm_frame.setStyleSheet(f"background-color: {C_BG_CARD}; border: 1px solid {C_BORDER}; border-radius: 4px; padding: 6px;")
        mlay = QVBoxLayout(msm_frame)
        mlay.setSpacing(6)
        m_head = QLabel("CMIS 5.4 MODULE STATE MACHINE (MSM) STATUS")
        m_head.setStyleSheet(f"color: {C_NERV_AMBER}; font-weight: bold; font-size: 16px;")
        mlay.addWidget(m_head)

        self.msm_indicators = {}
        steps_box = QHBoxLayout()
        steps = [
            ("RESET (0x00)", ModuleState.RESET),
            ("LOW_PWR (0x01)", ModuleState.LOW_PWR),
            ("PWR_UP (0x02)", ModuleState.PWR_UP),
            ("READY (0x03)", ModuleState.READY),
            ("FAULT (0x04)", ModuleState.FAULT)
        ]
        for name, st in steps:
            lbl = QLabel(f"● {name}")
            lbl.setAlignment(Qt.AlignCenter)
            self._set_step_active(lbl, st == ModuleState.READY)
            steps_box.addWidget(lbl)
            self.msm_indicators[st] = lbl
        mlay.addLayout(steps_box)
        layout.addWidget(msm_frame)

        # 3. 128-Byte Shadow Memory Hex Dump Table (全螢幕自動延展，大字體防擠壓)
        # 嚴格限定 QFrame#HexFrame 樣式作用域，避免 padding 繼承到內部 QHeaderView 造成 +0~+F 標頭文字被裁切
        hex_frame = QFrame()
        hex_frame.setObjectName("HexFrame")
        hex_frame.setStyleSheet(f"QFrame#HexFrame {{ background-color: {C_BG_CARD}; border: 1px solid {C_BORDER}; border-radius: 4px; }}")
        hlay = QVBoxLayout(hex_frame)
        hlay.setContentsMargins(12, 10, 12, 10)
        hlay.setSpacing(8)

        h_bar = QHBoxLayout()
        h_title = QLabel("CMIS 5.4 128-BYTE SHADOW REGISTER MEMORY DUMP")
        h_title.setStyleSheet(f"color: {C_CYAN}; font-weight: bold; font-size: 18px;")
        h_bar.addWidget(h_title)
        h_bar.addStretch(1)

        self.pg_select = QComboBox()
        self.pg_select.setMinimumWidth(260)
        self.pg_select.addItems([
            "Lower Page 00h (0x00~0x7F)",
            "Page 00h [Vendor Info]",
            "Page 01h [Capabilities]",
            "Page 02h [Control Registers]",
            "Page 10h [Lane Telemetry]",
            "Page 9Fh [CDB / Security]"
        ])
        self.pg_select.currentIndexChanged.connect(self._on_page_select_changed)
        h_bar.addWidget(self.pg_select)
        hlay.addLayout(h_bar)

        self.table = QTableWidget(8, 16)
        self.table.setHorizontalHeaderLabels([f"+{i:01X}" for i in range(16)])
        self.table.setVerticalHeaderLabels([f"0x{i*16:02X}" for i in range(8)])
        # 水平與垂直皆採 Stretch 自適應撐滿全螢幕空間，並壓低最小欄寬避免窄螢幕超寬
        h_hdr = self.table.horizontalHeader()
        h_hdr.setSectionResizeMode(QHeaderView.Stretch)
        h_hdr.setMinimumSectionSize(38)
        h_hdr.setFixedHeight(42)
        h_hdr.setDefaultAlignment(Qt.AlignCenter)

        v_hdr = self.table.verticalHeader()
        v_hdr.setSectionResizeMode(QHeaderView.Stretch)
        v_hdr.setMinimumSectionSize(28)
        v_hdr.setFixedWidth(84)
        v_hdr.setDefaultAlignment(Qt.AlignCenter)

        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setMinimumHeight(240)
        self.table.setStyleSheet(
            f"QTableWidget {{ background: #080C14; border: 1px solid {C_BORDER}; "
            f"font-family: 'DejaVu Sans Mono', monospace; font-size: 19px; font-weight: bold; "
            f"gridline-color: #1B2942; padding: 0px; }}"
            f"QHeaderView {{ background: #0B0F1A; padding: 0px; margin: 0px; border: none; }}"
            f"QHeaderView::section {{ background: #0B0F1A; color: {C_NERV_AMBER}; "
            f"font-family: 'DejaVu Sans Mono', monospace; font-size: 16px; font-weight: bold; "
            f"padding: 2px 3px; border: 1px solid {C_BORDER}; }}"
            f"QTableCornerButton::section {{ background: #0B0F1A; border: 1px solid {C_BORDER}; }}"
        )
        hlay.addWidget(self.table, stretch=1)
        # 給予 Memory Dump 區塊 stretch=1，確保全螢幕時優先佔滿主畫面剩餘高度
        layout.addWidget(hex_frame, stretch=1)

        # 預先配置 128 格 Item 物件，避免 20Hz 高頻重複 new 物件造成記憶體飆升與 CPU 100%
        cell_font = QFont("DejaVu Sans Mono", 15, QFont.Bold)
        self._table_items = []
        for r in range(8):
            row_items = []
            for c in range(16):
                item = QTableWidgetItem("00")
                item.setTextAlignment(Qt.AlignCenter)
                item.setFont(cell_font)
                item.setForeground(QColor("#475569"))
                self.table.setItem(r, c, item)
                row_items.append(item)
            self._table_items.append(row_items)

        self._current_dump = bytearray(128)
        self._last_rendered_dump = bytearray(128)
        self._refresh_hex_table(force=True)

    """
    /******************************************************************************
    * Function : _set_step_active
    * Arthur: Venom
    * Purpose: Set visual state for MSM state pill label.
    * parameter: lbl (QLabel), active (bool) -> None
    * memo: None
    **********************************************************************************/
    """
    def _set_step_active(self, lbl: QLabel, active: bool):
        if getattr(lbl, "_active_state", None) != active:
            lbl._active_state = active
            if active:
                lbl.setStyleSheet(f"background: #003322; color: {C_GREEN}; border: 1px solid {C_GREEN}; border-radius: 3px; padding: 6px; font-weight: bold; font-size: 15px;")
            else:
                lbl.setStyleSheet("background: #0D131F; color: #475569; border: 1px solid #1E293B; border-radius: 3px; padding: 6px; font-size: 15px;")

    """
    /******************************************************************************
    * Function : update_from_model
    * Arthur: Venom
    * Purpose: Update module info widgets with dirty-check caching.
    * parameter: model (ELSFPModuleModel) -> None
    * memo: Avoids full table redraw if memory dump is unchanged.
    **********************************************************************************/
    """
    def update_from_model(self, model: ELSFPModuleModel):
        new_state_str = f"{model.module_state.name} (0x{model.module_state.value:02X})"
        if self.val_labels["module_state"].text() != new_state_str:
            self.val_labels["module_state"].setText(new_state_str)
        if self.val_labels["vendor_name"].text() != model.vendor_name:
            self.val_labels["vendor_name"].setText(model.vendor_name)
        if self.val_labels["part_number"].text() != model.part_number:
            self.val_labels["part_number"].setText(model.part_number)
        if self.val_labels["serial_number"].text() != model.serial_number:
            self.val_labels["serial_number"].setText(model.serial_number)
        if self.val_labels["revision"].text() != model.revision:
            self.val_labels["revision"].setText(model.revision)
        if self.val_labels["date_code"].text() != model.date_code:
            self.val_labels["date_code"].setText(model.date_code)

        # 更新 MSM 狀態燈 (僅狀態轉換時套用樣式變更)
        for st, lbl in self.msm_indicators.items():
            self._set_step_active(lbl, st == model.module_state)

        # 更新目前分頁的 Hex 矩陣快取 (僅在內容變更時刷新)
        idx = self.pg_select.currentIndex()
        page_map = {0: -1, 1: 0x00, 2: 0x01, 3: 0x02, 4: 0x10, 5: 0x9F}
        target_page = page_map.get(idx, -1)
        if target_page in model.shadow_memory:
            new_dump = model.shadow_memory[target_page]
            if new_dump != self._last_rendered_dump:
                self._current_dump = bytearray(new_dump)
                self._refresh_hex_table(force=False)

    """
    /******************************************************************************
    * Function : _on_page_select_changed
    * Arthur: Venom
    * Purpose: Handle page selection dropdown change.
    * parameter: idx (int) -> None
    * memo: Forces table refresh on page switch.
    **********************************************************************************/
    """
    def _on_page_select_changed(self, idx: int):
        self._refresh_hex_table(force=True)

    """
    /******************************************************************************
    * Function : _refresh_hex_table
    * Arthur: Venom
    * Purpose: Refresh hex table cells in-place with zero memory allocation.
    * parameter: force (bool) -> None
    * memo: Only mutates changed cells to achieve 0% idle CPU overhead.
    **********************************************************************************/
    """
    def _refresh_hex_table(self, force: bool = False):
        for r in range(8):
            for c in range(16):
                idx = r * 16 + c
                val = self._current_dump[idx] if idx < len(self._current_dump) else 0
                old_val = self._last_rendered_dump[idx] if idx < len(self._last_rendered_dump) else -1

                if force or val != old_val:
                    item = self._table_items[r][c]
                    item.setText(f"{val:02X}")
                    if val != 0:
                        item.setForeground(QColor(C_CYAN if (r < 4) else C_NERV_AMBER))
                    else:
                        item.setForeground(QColor("#475569"))
        self._last_rendered_dump = bytearray(self._current_dump)
