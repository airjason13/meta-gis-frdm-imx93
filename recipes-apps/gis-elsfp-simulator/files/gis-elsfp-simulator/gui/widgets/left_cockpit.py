#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
/******************************************************************************
* File    : gui/widgets/left_cockpit.py
* Author  : Venom
* Purpose : Left Tactical Cockpit Panel. Integrates NERV/GIS branding,
*           bus & platform selector, Asuka pilot HUD, ECG, MAGI, and SCRAM button.
* memo    : Emits Qt signals for bus switching, protocol resets, and E-Stop.
**********************************************************************************/
"""

import os
import math
from PyQt5.QtWidgets import (
    QWidget, QFrame, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QRadioButton, QButtonGroup, QGridLayout
)
from PyQt5.QtCore import Qt, QTimer, QPointF, pyqtSignal
from PyQt5.QtGui import QPainter, QColor, QPen, QBrush, QFont, QPainterPath, QPixmap
from gui.theme import (
    C_BG_PANEL, C_BG_CARD, C_BORDER, C_NERV_AMBER, C_NERV_RED,
    C_CYAN, C_GREEN, C_TEXT_LIGHT, C_TEXT_MUTED
)
import config
from hal.platform_detector import PlatformDetector, PlatformType


class HexagonLogoWidget(QWidget):
    """NERV / GIS 雙品牌六角形戰術幾何徽章"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(60, 60)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        cx, cy = w / 2.0, h / 2.0
        r = 26.0

        path = QPainterPath()
        for i in range(6):
            angle_deg = 60 * i - 30
            rad = math.radians(angle_deg)
            x = cx + r * math.cos(rad)
            y = cy + r * math.sin(rad)
            if i == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)
        path.closeSubpath()

        p.fillPath(path, QBrush(QColor("#180D04")))
        p.setPen(QPen(QColor(C_NERV_AMBER), 2))
        p.drawPath(path)

        p.setPen(QPen(QColor(C_NERV_AMBER)))
        p.setFont(QFont("DejaVu Sans Mono", 8, QFont.Bold))
        p.drawText(self.rect(), Qt.AlignCenter, "GIS\nCPO")


class EcgWaveWidget(QWidget):
    """即時動態心跳脈搏電波監視器 (P-Q-R-S-T 數學模型)"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(32)
        self.points = [0.0] * 80
        self.phase = 0
        self.is_alert = False

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.step)
        self.timer.start(100)

    def set_alert(self, alert: bool):
        self.is_alert = alert

    def step(self):
        self.phase = (self.phase + 1) % 40
        val = 0.0
        if self.phase == 10:   val = 0.20  # P wave
        elif self.phase == 14: val = -0.25 # Q wave
        elif self.phase == 16: val = 0.95  # R wave spike
        elif self.phase == 18: val = -0.40 # S wave
        elif self.phase == 24: val = 0.30  # T wave

        self.points.pop(0)
        self.points.append(val)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        mid_y = h / 2.0
        p.fillRect(self.rect(), QColor("#090C14"))
        p.setPen(QPen(QColor("#151D2C"), 1, Qt.DotLine))
        p.drawLine(0, int(mid_y), w, int(mid_y))

        pen_color = QColor(C_NERV_RED) if self.is_alert else QColor(C_GREEN)
        p.setPen(QPen(pen_color, 1.8))
        step_x = w / float(len(self.points) - 1)
        amp = h * 0.42
        for i in range(len(self.points) - 1):
            x1 = i * step_x
            y1 = mid_y - self.points[i] * amp
            x2 = (i + 1) * step_x
            y2 = mid_y - self.points[i + 1] * amp
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))


class LeftCockpitWidget(QFrame):
    """
    /******************************************************************************
    * Function : LeftCockpitWidget
    * Author   : Venom
    * Purpose  : Tactical cockpit sidebar widget.
    * parameter: None
    * memo     : Emits bus_changed, rstdaa_requested, entdaa_requested, scram_triggered.
    **********************************************************************************/
    """
    bus_changed = pyqtSignal(str)       # "I3C", "I2C", "MOCK"
    rstdaa_requested = pyqtSignal()
    entdaa_requested = pyqtSignal()
    scram_triggered = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        # 適度收回左側駕駛艙寬度至 365px，讓右側主分頁擁有更充裕寬度且不超螢幕邊界
        self.setFixedWidth(365)
        self.setStyleSheet(f"background-color: {C_BG_PANEL}; border: 1px solid {C_BORDER}; border-radius: 4px;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(5)

        # 1. NERV Logo & Switch Identity
        hdr = QHBoxLayout()
        hdr.addWidget(HexagonLogoWidget())
        title_box = QVBoxLayout()
        l_brand = QLabel("NERV // GIS OPTICS")
        l_brand.setStyleSheet(f"color: {C_NERV_AMBER}; font-weight: bold; font-size: 16px; letter-spacing: 0.5px;")
        l_sw = QLabel("SWITCH: GIS-SPINE-SW01")
        l_sw.setStyleSheet(f"color: {C_CYAN}; font-size: 14px; font-weight: bold;")
        l_slot = QLabel("PORT 01 [ELSFP SLOT 0]")
        l_slot.setStyleSheet("color: #8A9BA8; font-size: 13px;")
        title_box.addWidget(l_brand)
        title_box.addWidget(l_sw)
        title_box.addWidget(l_slot)
        hdr.addLayout(title_box)
        layout.addLayout(hdr)

        layout.addWidget(self._divider())

        # 2. Hardware Bus & Platform Selector (限定 QFrame#ID 避免 padding 繼承到子標籤撐高左側欄)
        bus_card = QFrame()
        bus_card.setObjectName("BusCard")
        bus_card.setStyleSheet(f"QFrame#BusCard {{ background-color: {C_BG_CARD}; border: 1px solid {C_BORDER}; border-radius: 4px; }}")
        b_lay = QVBoxLayout(bus_card)
        b_lay.setContentsMargins(10, 8, 10, 8)
        b_lay.setSpacing(6)

        b_title = QLabel("PHYSICAL BUS & PLATFORM")
        b_title.setStyleSheet(f"color: {C_NERV_AMBER}; font-weight: bold; font-size: 15px;")
        b_lay.addWidget(b_title)

        # Platform detection badge
        p_type = PlatformDetector.detect()
        p_name = PlatformDetector.get_model_name()
        plat_lbl = QLabel(f"PLATFORM: {p_type.value}\nCOMPAT: i.MX93 & RPi 4/5 READY")
        plat_lbl.setStyleSheet(f"color: {C_GREEN}; font-size: 13px; font-weight: bold; background-color: #0A1E14; padding: 5px; border: 1px solid #165B33; border-radius: 3px;")
        b_lay.addWidget(plat_lbl)

        # Bus Radio Selection (依偵測平台動態顯示 I2C 節點，並在非 I3C 平台如 Pi 4 停用原生 I3C 選項)
        has_i3c = PlatformDetector.supports_i3c_hardware()
        default_i2c_dev = PlatformDetector.get_default_i2c_dev()

        self.rb_i3c = QRadioButton("MIPI I3C (3.0MHz, DA: 0x09)")
        self.rb_i2c = QRadioButton(f"Legacy I2C ({default_i2c_dev} @ 0x50)")
        self.rb_mock = QRadioButton("Pure Virtual Mock Bus")

        self.rb_i3c.setStyleSheet(f"color: {C_CYAN}; font-weight: bold; font-size: 14px;")
        self.rb_i2c.setStyleSheet("color: #CBD5E1; font-size: 14px;")
        self.rb_mock.setStyleSheet("color: #94A3B8; font-size: 14px;")

        self.btn_group = QButtonGroup(self)
        self.btn_group.addButton(self.rb_i3c, 1)
        self.btn_group.addButton(self.rb_i2c, 2)
        self.btn_group.addButton(self.rb_mock, 3)

        if has_i3c:
            self.rb_i3c.setChecked(True)
        elif os.path.exists(default_i2c_dev):
            # Pi 4 / Pi 5 等無 I3C 硬體但具原生 I2C 節點之平台，預設選取 Legacy I2C
            self.rb_i2c.setChecked(True)
        else:
            self.rb_mock.setChecked(True)

        if not has_i3c:
            self.rb_i3c.setEnabled(False)
            self.rb_i3c.setToolTip("原生 MIPI I3C 硬體控制僅支援 NXP i.MX93")

        self.btn_group.buttonClicked.connect(self._on_bus_radio_changed)

        b_lay.addWidget(self.rb_i3c)
        b_lay.addWidget(self.rb_i2c)
        b_lay.addWidget(self.rb_mock)

        # Triggers (RSTDAA / ENTDAA 為 MIPI I3C 專屬指令，於 Pi 4 等非 I3C 平台自動停用)
        btn_box = QHBoxLayout()
        self.btn_rst = QPushButton("RSTDAA")
        self.btn_rst.setStyleSheet("background: #172236; color: #00F0FF; border: 1px solid #00F0FF; font-size: 15px; font-weight: bold; padding: 6px;")
        self.btn_rst.clicked.connect(lambda: self.rstdaa_requested.emit())
        self.btn_ent = QPushButton("ENTDAA")
        self.btn_ent.setStyleSheet("background: #2D1A04; color: #FF9900; border: 1px solid #FF9900; font-size: 15px; font-weight: bold; padding: 6px;")
        self.btn_ent.clicked.connect(lambda: self.entdaa_requested.emit())
        if not has_i3c:
            self.btn_rst.setEnabled(False)
            self.btn_rst.setToolTip("RSTDAA (CCC 0x06) 僅支援具備 I3C Master 之平台")
            self.btn_ent.setEnabled(False)
            self.btn_ent.setToolTip("ENTDAA (CCC 0x07) 僅支援具備 I3C Master 之平台")
        btn_box.addWidget(self.btn_rst)
        btn_box.addWidget(self.btn_ent)
        b_lay.addLayout(btn_box)
        layout.addWidget(bus_card)

        # 3. Asuka HUD & Pilot Telemetry
        hud_card = QFrame()
        hud_card.setObjectName("HudCard")
        hud_card.setStyleSheet(f"QFrame#HudCard {{ background-color: {C_BG_CARD}; border: 1px solid {C_BORDER}; border-radius: 4px; }}")
        h_lay = QVBoxLayout(hud_card)
        h_lay.setContentsMargins(10, 8, 10, 8)
        h_lay.setSpacing(6)

        h_title = QLabel("TACTICAL PILOT / ASUKA HUD")
        h_title.setStyleSheet(f"color: {C_NERV_AMBER}; font-weight: bold; font-size: 16px;")
        h_lay.addWidget(h_title)

        p_row = QHBoxLayout()
        self.avatar_lbl = QLabel()
        self.avatar_lbl.setFixedSize(68, 68)
        # 改用專案相對路徑 config.ASSETS_DIR，確保跨平台部署至 i.MX93 / Pi 4 均能正確載入頭像
        asuka_img = os.path.join(config.ASSETS_DIR, "asuka_normal.jpg")
        if os.path.exists(asuka_img):
            pix = QPixmap(asuka_img).scaled(68, 68, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            self.avatar_lbl.setPixmap(pix)
        else:
            self.avatar_lbl.setText("ASUKA")
            self.avatar_lbl.setAlignment(Qt.AlignCenter)
        self.avatar_lbl.setStyleSheet(f"border: 1px solid {C_NERV_RED}; border-radius: 2px; background: #2A0808;")
        p_row.addWidget(self.avatar_lbl)

        p_info = QVBoxLayout()
        p_name = QLabel("PILOT: SORYU ASUKA L.")
        p_name.setStyleSheet(f"color: {C_NERV_RED}; font-weight: bold; font-size: 15px;")
        p_sync = QLabel("SYNC RATE: 94.8% [OPTIMAL]")
        p_sync.setStyleSheet(f"color: {C_GREEN}; font-size: 14px; font-weight: bold;")
        p_stat = QLabel("STATUS: A.T. FIELD HARMONIZED")
        p_stat.setStyleSheet("color: #8A9BA8; font-size: 13px;")
        p_info.addWidget(p_name)
        p_info.addWidget(p_sync)
        p_info.addWidget(p_stat)
        p_row.addLayout(p_info)
        h_lay.addLayout(p_row)

        self.ecg = EcgWaveWidget()
        h_lay.addWidget(self.ecg)
        layout.addWidget(hud_card)

        # 4. MAGI Consensus
        magi_card = QFrame()
        magi_card.setObjectName("MagiCard")
        magi_card.setStyleSheet(f"QFrame#MagiCard {{ background-color: {C_BG_CARD}; border: 1px solid {C_BORDER}; border-radius: 4px; }}")
        m_lay = QVBoxLayout(magi_card)
        m_lay.setContentsMargins(10, 8, 10, 8)
        m_lay.setSpacing(5)
        m_title = QLabel("MAGI TRI-SYSTEM ARBITRATION")
        m_title.setStyleSheet(f"color: {C_NERV_AMBER}; font-weight: bold; font-size: 16px;")
        m_lay.addWidget(m_title)

        m_grid = QGridLayout()
        nodes = [("MELCHIOR-1", "AGREE", C_GREEN), ("BALTHASAR-2", "AGREE", C_GREEN), ("CASPER-3", "AGREE", C_GREEN)]
        for i, (name, st, col) in enumerate(nodes):
            n_lbl = QLabel(name)
            n_lbl.setStyleSheet("color: #8A9BA8; font-size: 15px; font-weight: bold;")
            s_lbl = QLabel(f"[{st}]")
            s_lbl.setStyleSheet(f"color: {col}; font-weight: bold; font-size: 15px;")
            m_grid.addWidget(n_lbl, i, 0)
            m_grid.addWidget(s_lbl, i, 1)
        m_lay.addLayout(m_grid)
        layout.addWidget(magi_card)

        layout.addStretch(1)

        # 5. Emergency SCRAM Cutoff Button
        self.btn_scram = QPushButton("EMERGENCY LASER SCRAM\n[8-CHANNEL HARD SHUTDOWN]")
        self.btn_scram.setStyleSheet(f"background-color: #380B0B; color: {C_NERV_RED}; border: 2px solid {C_NERV_RED}; border-radius: 4px; padding: 12px; font-weight: bold; font-size: 16px;")
        self.btn_scram.clicked.connect(lambda: self.scram_triggered.emit())
        layout.addWidget(self.btn_scram)

    """
    /******************************************************************************
    * Function : set_bus_mode
    * Arthur: Venom
    * Purpose: Set the selected bus mode radio button in cockpit UI.
    * parameter: bus_type (str) -> None
    * memo: Checks MOCK/VIRTUAL first because MockELSFPBus name includes "[I3C Mode]".
    **********************************************************************************/
    """
    def set_bus_mode(self, bus_type: str) -> None:
        self.btn_group.blockSignals(True)
        b = bus_type.upper()
        if "MOCK" in b or "VIRTUAL" in b:
            self.rb_mock.setChecked(True)
        elif "I3C" in b:
            self.rb_i3c.setChecked(True)
        elif "I2C" in b:
            self.rb_i2c.setChecked(True)
        else:
            self.rb_mock.setChecked(True)
        self.btn_group.blockSignals(False)

    def _on_bus_radio_changed(self, button):
        if button == self.rb_i3c:
            self.bus_changed.emit("I3C")
        elif button == self.rb_i2c:
            self.bus_changed.emit("I2C")
        elif button == self.rb_mock:
            self.bus_changed.emit("MOCK")

    def _divider(self):
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet(f"background-color: {C_BORDER}; max-height: 1px;")
        return line
