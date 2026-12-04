#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Asuka Langley Soryu Telemetry Widget (EVA Unit-02 Pilot Panel)
Displays animated ECG heartbeat, A.T. Field resonance, neural sync rate, and pilot avatar.
"""

import os
import math
import random
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame
from PyQt5.QtGui import QPainter, QColor, QPen, QPixmap, QFont, QLinearGradient, QMovie
from PyQt5.QtCore import Qt, QTimer, QRect, QPointF, QSize

from eva_theme import (
    COLOR_BG_PANEL, COLOR_BG_CARD, COLOR_NERV_ORANGE, COLOR_NERV_AMBER,
    COLOR_ALERT_RED, COLOR_TACTICAL_GREEN, COLOR_TACTICAL_CYAN,
    draw_hazard_stripes
)

ASSETS_DIR = os.path.join(os.path.dirname(__file__), "assets")
ASUKA_NORMAL_IMG = os.path.join(ASSETS_DIR, "asuka_normal.jpg")
ASUKA_ALERT_IMG = os.path.join(ASSETS_DIR, "asuka_alert.jpg")
ASUKA_NORMAL_GIF = os.path.join(ASSETS_DIR, "asuka_normal.gif")
ASUKA_ALERT_GIF = os.path.join(ASSETS_DIR, "asuka_alert.gif")

class EcgWaveWidget(QWidget):
    """Real-time animated ECG Heartbeat Monitor"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(60)
        self.points = [0.0] * 80
        self.phase = 0
        self.is_alert = False

    def set_alert(self, alert: bool):
        self.is_alert = alert

    def step(self):
        self.phase = (self.phase + 1) % 40
        # Normal P-Q-R-S-T wave model
        val = 0.0
        if self.phase == 10:
            val = 0.25 # P wave
        elif self.phase == 14:
            val = -0.3 # Q wave
        elif self.phase == 16:
            val = 1.0 # R wave spike
        elif self.phase == 18:
            val = -0.45 # S wave
        elif self.phase == 24:
            val = 0.35 # T wave
            
        if self.is_alert:
            # Irregular high-stress arrhythmia
            val += random.uniform(-0.35, 0.35)
            
        self.points.pop(0)
        self.points.append(val)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        mid_y = h / 2.0
        
        # Dark Grid
        painter.fillRect(self.rect(), QColor("#0A0A0E"))
        pen_grid = QPen(QColor("#1A1A26"), 1, Qt.DotLine)
        painter.setPen(pen_grid)
        painter.drawLine(0, int(mid_y), w, int(mid_y))
        
        # ECG Line
        wave_color = QColor(COLOR_ALERT_RED) if self.is_alert else QColor(COLOR_TACTICAL_GREEN)
        pen_wave = QPen(wave_color, 2)
        painter.setPen(pen_wave)
        
        step_x = w / float(len(self.points) - 1)
        amp = h * 0.42
        
        for i in range(len(self.points) - 1):
            x1 = i * step_x
            y1 = mid_y - (self.points[i] * amp)
            x2 = (i + 1) * step_x
            y2 = mid_y - (self.points[i + 1] * amp)
            painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))


class AtFieldWaveWidget(QWidget):
    """Real-time animated A.T. Field Resonance Harmonic Wave"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(60)
        self.time_val = 0.0
        self.is_alert = False

    def set_alert(self, alert: bool):
        self.is_alert = alert

    def step(self):
        self.time_val += 0.12 if not self.is_alert else 0.35
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        mid_y = h / 2.0
        
        painter.fillRect(self.rect(), QColor("#0A0A0E"))
        
        color = QColor(COLOR_ALERT_RED) if self.is_alert else QColor(COLOR_NERV_AMBER)
        pen = QPen(color, 2)
        painter.setPen(pen)
        
        points = []
        samples = 60
        amp = h * 0.38
        
        for i in range(samples):
            x = (w / float(samples - 1)) * i
            norm_x = (i / float(samples)) * 4.0 * math.pi
            
            # Harmonic combination of sine waves
            y_norm = math.sin(norm_x + self.time_val) * 0.6 + math.sin(norm_x * 2.3 - self.time_val * 1.5) * 0.4
            if self.is_alert:
                y_norm += random.uniform(-0.25, 0.25)
                
            y = mid_y - (y_norm * amp)
            points.append(QPointF(x, y))
            
        for i in range(len(points) - 1):
            painter.drawLine(points[i], points[i + 1])


class AsukaWidget(QFrame):
    """Complete Pilot Telemetry Dashboard with Asuka Avatar and Dynamic Biometrics"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("asukaPanel")
        self.setProperty("class", "evaPanel")
        self.setFixedWidth(280)
        
        self.is_alert = None  # Force initial trigger
        self.sync_rate = 94.6
        
        # Load character animations (QMovie) and fallback static images
        self.movie_normal = None
        self.movie_alert = None
        if os.path.exists(ASUKA_NORMAL_GIF):
            self.movie_normal = QMovie(ASUKA_NORMAL_GIF)
            self.movie_normal.setScaledSize(QSize(260, 260))
        if os.path.exists(ASUKA_ALERT_GIF):
            self.movie_alert = QMovie(ASUKA_ALERT_GIF)
            self.movie_alert.setScaledSize(QSize(260, 260))

        self.pixmap_normal = QPixmap(ASUKA_NORMAL_IMG) if os.path.exists(ASUKA_NORMAL_IMG) else None
        self.pixmap_alert = QPixmap(ASUKA_ALERT_IMG) if os.path.exists(ASUKA_ALERT_IMG) else None
        
        self._init_ui()
        self.set_alert_mode(False)
        
        # 30 FPS animation timer
        self.anim_timer = QTimer(self)
        self.anim_timer.timeout.connect(self._on_tick)
        self.anim_timer.start(33)

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)
        
        # Header
        self.lbl_title = QLabel("PILOT TELEMETRY // EVA-02")
        self.lbl_title.setStyleSheet(f"color: {COLOR_NERV_ORANGE}; font-weight: bold; font-size: 11px;")
        layout.addWidget(self.lbl_title)
        
        # Pilot Avatar Image / GIF Label
        self.lbl_avatar = QLabel()
        self.lbl_avatar.setFixedSize(260, 260)
        self.lbl_avatar.setScaledContents(True)
        self.lbl_avatar.setStyleSheet(f"border: 2px solid {COLOR_NERV_ORANGE}; background: #000;")
        layout.addWidget(self.lbl_avatar)
        
        # Sync Rate Section
        sync_box = QFrame()
        sync_box.setStyleSheet(f"background: #15151E; border: 1px solid #2B2B3A; padding: 4px;")
        sync_layout = QVBoxLayout(sync_box)
        sync_layout.setContentsMargins(6, 4, 6, 4)
        sync_layout.setSpacing(2)
        
        self.lbl_sync_title = QLabel("NEURAL SYNCHRONIZATION")
        self.lbl_sync_title.setStyleSheet("color: #888899; font-size: 9px; font-weight: bold;")
        
        self.lbl_sync_val = QLabel("94.6%")
        self.lbl_sync_val.setStyleSheet(f"color: {COLOR_NERV_AMBER}; font-size: 20px; font-weight: bold;")
        
        self.lbl_status = QLabel("STATUS: NORMAL NOMINAL")
        self.lbl_status.setStyleSheet(f"color: {COLOR_TACTICAL_GREEN}; font-size: 9px; font-weight: bold;")
        
        sync_layout.addWidget(self.lbl_sync_title)
        sync_layout.addWidget(self.lbl_sync_val)
        sync_layout.addWidget(self.lbl_status)
        layout.addWidget(sync_box)
        
        # Live Heartbeat (ECG) Wave
        lbl_ecg_title = QLabel("CARDIAC PULSE // ECG")
        lbl_ecg_title.setStyleSheet("color: #888899; font-size: 9px; font-weight: bold;")
        layout.addWidget(lbl_ecg_title)
        self.ecg_wave = EcgWaveWidget()
        layout.addWidget(self.ecg_wave)
        
        # Live A.T. Field Resonance Wave
        lbl_at_title = QLabel("A.T. FIELD RESONANCE // HARMONICS")
        lbl_at_title.setStyleSheet("color: #888899; font-size: 9px; font-weight: bold;")
        layout.addWidget(lbl_at_title)
        self.at_wave = AtFieldWaveWidget()
        layout.addWidget(self.at_wave)
        
        layout.addStretch()

    def set_alert_mode(self, alert: bool):
        if self.is_alert == alert:
            return
        self.is_alert = alert
        self.ecg_wave.set_alert(alert)
        self.at_wave.set_alert(alert)
        self._update_avatar()
        
        if alert:
            self.lbl_title.setText("ALERT! PILOT CRITICAL // EVA-02")
            self.lbl_title.setStyleSheet(f"color: {COLOR_ALERT_RED}; font-weight: bold; font-size: 11px;")
            self.lbl_status.setText("STATUS: HIGH STRESS ALERT")
            self.lbl_status.setStyleSheet(f"color: {COLOR_ALERT_RED}; font-size: 9px; font-weight: bold;")
            self.lbl_avatar.setStyleSheet(f"border: 2px solid {COLOR_ALERT_RED}; background: #000;")
        else:
            self.lbl_title.setText("PILOT TELEMETRY // EVA-02")
            self.lbl_title.setStyleSheet(f"color: {COLOR_NERV_ORANGE}; font-weight: bold; font-size: 11px;")
            self.lbl_status.setText("STATUS: NORMAL NOMINAL")
            self.lbl_status.setStyleSheet(f"color: {COLOR_TACTICAL_GREEN}; font-size: 9px; font-weight: bold;")
            self.lbl_avatar.setStyleSheet(f"border: 2px solid {COLOR_NERV_ORANGE}; background: #000;")

    def _update_avatar(self):
        if self.is_alert:
            if self.movie_alert and self.movie_alert.isValid():
                if self.movie_normal:
                    self.movie_normal.stop()
                self.lbl_avatar.setMovie(self.movie_alert)
                self.movie_alert.start()
            elif self.pixmap_alert:
                self.lbl_avatar.setPixmap(self.pixmap_alert)
            else:
                self.lbl_avatar.setText("ASUKA LANGLEY\n[ALERT]")
                self.lbl_avatar.setAlignment(Qt.AlignCenter)
        else:
            if self.movie_normal and self.movie_normal.isValid():
                if self.movie_alert:
                    self.movie_alert.stop()
                self.lbl_avatar.setMovie(self.movie_normal)
                self.movie_normal.start()
            elif self.pixmap_normal:
                self.lbl_avatar.setPixmap(self.pixmap_normal)
            else:
                self.lbl_avatar.setText("ASUKA LANGLEY\nEVA-02")
                self.lbl_avatar.setAlignment(Qt.AlignCenter)

    def _on_tick(self):
        # Update animated waves
        self.ecg_wave.step()
        self.at_wave.step()
        
        # Animate sync rate smoothly
        if self.is_alert:
            # Sync rate drops rapidly during alert
            target_sync = random.uniform(34.0, 48.0)
            self.sync_rate = self.sync_rate * 0.9 + target_sync * 0.1
            self.lbl_sync_val.setText(f"{self.sync_rate:.1f}% [DROP]")
            self.lbl_sync_val.setStyleSheet(f"color: {COLOR_ALERT_RED}; font-size: 20px; font-weight: bold;")
        else:
            target_sync = random.uniform(92.0, 97.2)
            self.sync_rate = self.sync_rate * 0.95 + target_sync * 0.05
            self.lbl_sync_val.setText(f"{self.sync_rate:.1f}%")
            self.lbl_sync_val.setStyleSheet(f"color: {COLOR_NERV_AMBER}; font-size: 20px; font-weight: bold;")
