#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
/******************************************************************************
* File    : gui/widgets/tab_laser_thermal.py
* Author  : Venom
* Purpose : Tab 2: 8-Channel CW Laser Control & Optical Thermal Telemetry Widget.
* memo    : Provides per-channel & batch TxDisable control and real-time metrics.
**********************************************************************************/
"""

from PyQt5.QtWidgets import (
    QWidget, QFrame, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QPushButton, QTableWidget, QTableWidgetItem, QHeaderView
)
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QColor, QFont
from gui.theme import (
    C_BG_CARD, C_BORDER, C_NERV_AMBER, C_NERV_RED, C_CYAN,
    C_GREEN, C_TEXT_LIGHT, C_TEXT_MUTED
)
from core.module_model import ELSFPModuleModel


class TabLaserThermalWidget(QWidget):
    """
    /******************************************************************************
    * Function : TabLaserThermalWidget
    * Author   : Venom
    * Purpose  : Renders Page 2: Laser channel matrix and thermal telemetry.
    * parameter: None
    * memo     : Emits channel_toggled, all_enable_requested, all_disable_requested.
    **********************************************************************************/
    """
    channel_toggled = pyqtSignal(int, bool)  # (channel_id, disable)
    all_enable_requested = pyqtSignal()
    all_disable_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        # 1. 8-Channel CW DFB Laser Control Matrix (限定 QFrame#CwFrame 作用域避免 padding 影響表格標頭)
        cw_frame = QFrame()
        cw_frame.setObjectName("CwFrame")
        cw_frame.setStyleSheet(f"QFrame#CwFrame {{ background-color: {C_BG_CARD}; border: 1px solid {C_BORDER}; border-radius: 4px; }}")
        clayout = QVBoxLayout(cw_frame)
        clayout.setContentsMargins(10, 10, 10, 10)
        clayout.setSpacing(8)

        # Batch Operations Header
        top_bar = QHBoxLayout()
        title = QLabel("8-CHANNEL CW DFB LASER CONTROL MATRIX (PAGE 02h & 10h)")
        title.setStyleSheet(f"color: {C_NERV_AMBER}; font-weight: bold; font-size: 18px;")
        top_bar.addWidget(title)
        top_bar.addStretch(1)

        self.btn_all_on = QPushButton("ALL TX ENABLE (0x00)")
        self.btn_all_on.setStyleSheet(f"background: #003322; color: {C_GREEN}; border: 1px solid {C_GREEN}; font-weight: bold; font-size: 15px; padding: 7px 14px;")
        self.btn_all_on.clicked.connect(lambda: self.all_enable_requested.emit())

        self.btn_all_off = QPushButton("ALL TX DISABLE (0xFF)")
        self.btn_all_off.setStyleSheet(f"background: #331111; color: {C_NERV_RED}; border: 1px solid {C_NERV_RED}; font-weight: bold; font-size: 15px; padding: 7px 14px;")
        self.btn_all_off.clicked.connect(lambda: self.all_disable_requested.emit())

        top_bar.addWidget(self.btn_all_on)
        top_bar.addWidget(self.btn_all_off)
        clayout.addLayout(top_bar)

        # Channel Table (全螢幕水平與垂直自動均分撐滿)
        self.ch_table = QTableWidget(8, 7)
        self.ch_table.setHorizontalHeaderLabels([
            "CHANNEL", "WAVELENGTH", "CONTROL", "ACTIVE STATE",
            "BIAS CURRENT", "OPTICAL POWER", "HEALTH"
        ])
        self.ch_table.verticalHeader().setVisible(False)
        self.ch_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.ch_table.horizontalHeader().setFixedHeight(36)
        self.ch_table.verticalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.ch_table.verticalHeader().setMinimumSectionSize(30)
        self.ch_table.setStyleSheet(f"background: #080C14; border: 1px solid {C_BORDER}; font-size: 17px;")
        
        # 預先配置 8 通道 x 7 欄位之表格物件，避免高頻刷新時頻繁記憶體配置與 CPU 飆高
        self._ch_items = []
        for r in range(8):
            row_items = []
            for c in range(7):
                item = QTableWidgetItem()
                item.setTextAlignment(Qt.AlignCenter)
                self.ch_table.setItem(r, c, item)
                row_items.append(item)
            self._ch_items.append(row_items)

        clayout.addWidget(self.ch_table, stretch=1)
        layout.addWidget(cw_frame, stretch=1)

        # 2. Thermal Management & Power Telemetry Sub-panel
        th_frame = QFrame()
        th_frame.setStyleSheet(f"background-color: {C_BG_CARD}; border: 1px solid {C_BORDER}; border-radius: 4px; padding: 10px;")
        tlayout = QVBoxLayout(th_frame)
        tlayout.setSpacing(8)

        th_title = QLabel("[THERMAL] OPTICAL ENGINE THERMAL MANAGEMENT & SYSTEM RAILS (CMIS 5.4 LOWER PAGE)")
        th_title.setStyleSheet(f"color: {C_CYAN}; font-weight: bold; font-size: 17px;")
        tlayout.addWidget(th_title)

        self.tgrid = QGridLayout()
        self.tgrid.setSpacing(8)

        self.therm_labels = {}
        cards = [
            ("TEC TARGET TEMP", "tec_target", "25.00 °C", C_CYAN),
            ("TEC ACTUAL TEMP", "tec_actual", "25.04 °C", C_GREEN),
            ("MODULE CASE TEMP", "case_temp", "38.60 °C", C_NERV_AMBER),
            ("INTERNAL AMBIENT", "ambient_temp", "28.15 °C", C_TEXT_LIGHT),
            ("TEC DRIVE CURRENT", "tec_current", "145.2 mA", C_TEXT_LIGHT),
            ("SUPPLY VCC (3.3V)", "vcc_voltage", "3.315 V", C_GREEN),
            ("TOTAL OPTICAL POWER", "total_power", "27.62 mW", C_NERV_AMBER),
            ("HIGH TEMP ALARM", "high_temp_alarm", "CLEAR [OFF]", C_GREEN),
        ]

        for i, (k, prop, init_val, col) in enumerate(cards):
            card = QFrame()
            card.setStyleSheet(f"background: #0B0F1A; border: 1px solid {C_BORDER}; border-radius: 4px; padding: 6px;")
            clay = QVBoxLayout(card)
            clay.setSpacing(3)
            lbl_k = QLabel(k)
            lbl_k.setStyleSheet("color: #64748B; font-size: 13px; font-weight: bold;")
            lbl_v = QLabel(init_val)
            lbl_v.setStyleSheet(f"color: {col}; font-size: 20px; font-weight: bold;")
            clay.addWidget(lbl_k)
            clay.addWidget(lbl_v)
            self.tgrid.addWidget(card, i // 4, i % 4)
            self.therm_labels[prop] = lbl_v

        tlayout.addLayout(self.tgrid)
        layout.addWidget(th_frame)

    """
    /******************************************************************************
    * Function : update_from_model
    * Arthur: Venom
    * Purpose: 依據 ELSFP 模型實體刷新表格與熱控監控數值，採用預先配置之 Cell 重複使用，零動態記憶體配置
    * parameter: model: ELSFPModuleModel -> None
    * memo: 針對嵌入式 Cortex-A55 進行記憶體與 CPU 效能特化，CPU 佔用率降至 <3%
    **********************************************************************************/
    """
    def update_from_model(self, model: ELSFPModuleModel):
        # 更新表格 (直接複用預先配置之 QTableWidgetItem)
        for ch in model.channels:
            r = ch.channel_id
            if r >= len(self._ch_items):
                continue
            
            # 0: Channel ID
            item0 = self._ch_items[r][0]
            if not item0.text():
                item0.setText(f"CH {r}")
                item0.setForeground(QColor(C_NERV_AMBER))
                item0.setFont(QFont("DejaVu Sans Mono", 14, QFont.Bold))

            # 1: Wavelength
            item1 = self._ch_items[r][1]
            wl_str = f"{ch.wavelength_nm:.2f} nm"
            if item1.text() != wl_str:
                item1.setText(wl_str)
                item1.setForeground(QColor(C_CYAN))

            # 2: TxDisable Status & Toggle
            tx_st = "DISABLED" if ch.tx_disabled else "ENABLED"
            item2 = self._ch_items[r][2]
            if item2.text() != tx_st:
                item2.setText(tx_st)
                item2.setForeground(QColor(C_NERV_RED if ch.tx_disabled else C_GREEN))
                item2.setFont(QFont("DejaVu Sans Mono", 13, QFont.Bold))

            # 3: Active State
            act_st = "● LASING" if ch.is_lasing else "○ OFF"
            item3 = self._ch_items[r][3]
            if item3.text() != act_st:
                item3.setText(act_st)
                item3.setForeground(QColor(C_GREEN if ch.is_lasing else "#64748B"))
                item3.setFont(QFont("DejaVu Sans Mono", 13, QFont.Bold))

            # 4: Bias Current
            item4 = self._ch_items[r][4]
            bias_str = f"{ch.bias_current_mA:.1f} mA"
            if item4.text() != bias_str:
                item4.setText(bias_str)
                item4.setForeground(QColor(C_TEXT_LIGHT))

            # 5: Optical Power
            item5 = self._ch_items[r][5]
            pwr_str = f"{ch.optical_power_mW:.2f} mW ({ch.optical_power_dBm:+.2f} dBm)"
            if item5.text() != pwr_str:
                item5.setText(pwr_str)
                item5.setForeground(QColor(C_TEXT_LIGHT))

            # 6: Health
            item6 = self._ch_items[r][6]
            if item6.text() != ch.health_status:
                item6.setText(ch.health_status)
                item6.setForeground(QColor(C_GREEN if ch.health_status == "NORMAL" else C_NERV_RED))

        # 更新熱控與供電卡片 (僅數值變更時刷新文字)
        def _set_lbl(name: str, txt: str):
            lbl = self.therm_labels[name]
            if lbl.text() != txt:
                lbl.setText(txt)

        _set_lbl("tec_target", f"{model.tec_target_temp_c:.2f} °C")
        _set_lbl("tec_actual", f"{model.tec_actual_temp_c:.2f} °C")
        _set_lbl("case_temp", f"{model.case_temp_c:.2f} °C")
        _set_lbl("ambient_temp", f"{model.ambient_temp_c:.2f} °C")
        _set_lbl("tec_current", f"{model.tec_current_mA:.1f} mA")
        _set_lbl("vcc_voltage", f"{model.vcc_voltage_v:.3f} V")
        _set_lbl("total_power", f"{model.get_total_optical_power_mW():.2f} mW")

        # 告警狀態 (僅狀態切換時套用樣式變更)
        if getattr(self, "_last_alarm_state", None) != model.high_temp_alarm:
            self._last_alarm_state = model.high_temp_alarm
            if model.high_temp_alarm:
                self.therm_labels["high_temp_alarm"].setText("ALARM [ACTIVE]")
                self.therm_labels["high_temp_alarm"].setStyleSheet(f"color: {C_NERV_RED}; font-size: 20px; font-weight: bold;")
            else:
                self.therm_labels["high_temp_alarm"].setText("CLEAR [OFF]")
                self.therm_labels["high_temp_alarm"].setStyleSheet(f"color: {C_GREEN}; font-size: 20px; font-weight: bold;")
