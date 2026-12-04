#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Evangelion "使徒來襲" (Angel Attack) Emergency Alert Overlay Widget
Displays blood-orange / red hazard warning stripes, critical diagnostic dump, and reset controls.
"""

from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTextEdit, QFrame
from PyQt5.QtGui import QPainter, QColor, QFont, QPen
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QRect

from eva_theme import (
    COLOR_ALERT_RED, COLOR_ALERT_CRIMSON, COLOR_ALERT_DARK,
    draw_hazard_stripes
)

class HazardHeaderWidget(QWidget):
    """Animated Hazard Stripes Header Banner"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(38)
        self.flash_state = True
        
        self.flash_timer = QTimer(self)
        self.flash_timer.timeout.connect(self._toggle_flash)
        self.flash_timer.start(500)

    def _toggle_flash(self):
        self.flash_state = not self.flash_state
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        
        rect = self.rect()
        c1 = QColor("#000000")
        c2 = QColor(COLOR_ALERT_RED) if self.flash_state else QColor(COLOR_ALERT_CRIMSON)
        draw_hazard_stripes(painter, rect, color1=c1, color2=c2, stripe_width=14)
        
        # Center Text Box
        text_rect = QRect(rect.width() // 4, 4, rect.width() // 2, rect.height() - 8)
        painter.fillRect(text_rect, QColor("#110000"))
        painter.setPen(QPen(QColor(COLOR_ALERT_RED), 2))
        painter.drawRect(text_rect)
        
        font = QFont("Noto Sans Mono CJK TC", 12, QFont.Bold)
        font.setStyleHint(QFont.Monospace)
        painter.setFont(font)
        painter.setPen(QColor("#FFFFFF"))
        painter.drawText(text_rect, Qt.AlignCenter, "EMERGENCY / 使徒襲來 / 警告")


class AngelAlertWidget(QFrame):
    """Full Angel Attack Emergency Control Panel"""
    signal_clear_alarm = pyqtSignal()
    signal_reset_bus = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("angelAlertPanel")
        self.setStyleSheet(f"""
            QFrame#angelAlertPanel {{
                background-color: {COLOR_ALERT_DARK};
                border: 2px solid {COLOR_ALERT_RED};
                border-radius: 4px;
            }}
        """)
        
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(8)
        
        # Top Hazard Banner
        self.hazard_header = HazardHeaderWidget()
        layout.addWidget(self.hazard_header)
        
        # Pattern Title
        self.lbl_pattern = QLabel("PATTERN: BLOOD ORANGE // A.T. FIELD BREACH DETECTED")
        self.lbl_pattern.setStyleSheet(f"color: {COLOR_ALERT_RED}; font-size: 14px; font-weight: bold;")
        self.lbl_pattern.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.lbl_pattern)
        
        # Subtitle / Reason
        self.lbl_reason = QLabel("CRITICAL ERROR: I3C TARGET NACK / HARDWARE TIMEOUT")
        self.lbl_reason.setStyleSheet("color: #FFAAAA; font-size: 11px; font-weight: bold;")
        self.lbl_reason.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.lbl_reason)
        
        # Diagnostic Dump Area
        lbl_dump_title = QLabel("FAILED TRANSACTION TELEMETRY DUMP:")
        lbl_dump_title.setStyleSheet("color: #FF8888; font-size: 10px; font-weight: bold;")
        layout.addWidget(lbl_dump_title)
        
        self.txt_dump = QTextEdit()
        self.txt_dump.setReadOnly(True)
        self.txt_dump.setFixedHeight(90)
        self.txt_dump.setStyleSheet(f"""
            QTextEdit {{
                background-color: #140505;
                color: #FF6666;
                border: 1px solid {COLOR_ALERT_CRIMSON};
                font-family: 'Noto Sans Mono CJK TC', 'Noto Sans CJK TC', 'WenQuanYi Zen Hei Mono', 'DejaVu Sans Mono', monospace;
                font-size: 10px;
            }}
        """)
        layout.addWidget(self.txt_dump)
        
        # Action Buttons
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(12)
        
        self.btn_reset_bus = QPushButton("RESET I3C BUS // 復位匯流排")
        self.btn_reset_bus.setStyleSheet(f"""
            QPushButton {{
                background-color: #4a0c0c;
                border: 2px solid {COLOR_ALERT_RED};
                color: #FFFFFF;
                font-weight: bold;
                font-size: 11px;
                padding: 6px 14px;
                border-radius: 3px;
            }}
            QPushButton:hover {{
                background-color: {COLOR_ALERT_RED};
                color: #000000;
            }}
        """)
        self.btn_reset_bus.clicked.connect(self.signal_reset_bus.emit)
        btn_layout.addWidget(self.btn_reset_bus)
        
        self.btn_clear = QPushButton("CLEAR ALARM // 解除警報")
        self.btn_clear.setStyleSheet("""
            QPushButton {
                background-color: #222230;
                border: 1px solid #666688;
                color: #DDDDEE;
                font-weight: bold;
                font-size: 11px;
                padding: 6px 14px;
                border-radius: 3px;
            }
            QPushButton:hover {
                background-color: #444455;
                color: #FFFFFF;
            }
        """)
        self.btn_clear.clicked.connect(self.signal_clear_alarm.emit)
        btn_layout.addWidget(self.btn_clear)
        
        layout.addLayout(btn_layout)

    def set_alert_info(self, title: str, reason: str, dump_hex: str):
        self.lbl_pattern.setText(f"PATTERN: BLOOD ORANGE // {title.upper()}")
        self.lbl_reason.setText(reason)
        self.txt_dump.setPlainText(
            f"[CRITICAL ANOMALY DETECTED]\n"
            f"TIMESTAMP: {QTimer().remainingTime()} ms\n"
            f"REASON: {reason}\n"
            f"{dump_hex}"
        )
