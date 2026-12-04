#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
NERV / Evangelion Tactical UI Theme & Styling
Color scheme and QSS for the NERV I3C Terminal
"""

from PyQt5.QtGui import QColor, QFont, QPainter, QBrush, QPen, QLinearGradient
from PyQt5.QtCore import Qt, QRect

# --- Color Constants ---
COLOR_BG_DARK = "#08080A"
COLOR_BG_PANEL = "#111116"
COLOR_BG_CARD = "#171720"
COLOR_BORDER = "#2A2A38"

# NERV Signature Orange & Amber
COLOR_NERV_ORANGE = "#FF8800"
COLOR_NERV_AMBER = "#FFAA00"
COLOR_NERV_ORANGE_DARK = "#8A4700"

# Warning Red (使徒來襲)
COLOR_ALERT_RED = "#FF1A1A"
COLOR_ALERT_CRIMSON = "#990000"
COLOR_ALERT_DARK = "#280505"

# Tactical Green & Cyan
COLOR_TACTICAL_GREEN = "#00FF66"
COLOR_TACTICAL_CYAN = "#00DDFF"

# Neutral Text
COLOR_TEXT_PRIMARY = "#FFFFFF"
COLOR_TEXT_MUTED = "#8E8EA0"

# Main QSS Stylesheet (Normal Mode)
QSS_NORMAL = f"""
QMainWindow {{
    background-color: {COLOR_BG_DARK};
    color: {COLOR_TEXT_PRIMARY};
}}

QWidget {{
    font-family: 'Noto Sans Mono CJK TC', 'Noto Sans CJK TC', 'WenQuanYi Zen Hei Mono', 'WenQuanYi Zen Hei', 'DejaVu Sans Mono', monospace;
    font-size: 11px;
}}

/* Top Command Bar */
QFrame#topBar {{
    background-color: {COLOR_BG_PANEL};
    border-bottom: 2px solid {COLOR_NERV_ORANGE};
}}

/* General Panels */
QFrame.evaPanel {{
    background-color: {COLOR_BG_PANEL};
    border: 1px solid {COLOR_NERV_ORANGE_DARK};
    border-radius: 2px;
}}

QFrame.evaPanelAlert {{
    background-color: {COLOR_ALERT_DARK};
    border: 2px solid {COLOR_ALERT_RED};
    border-radius: 2px;
}}

/* Buttons */
QPushButton#btnStart {{
    background-color: #052614;
    border: 2px solid {COLOR_TACTICAL_GREEN};
    color: {COLOR_TACTICAL_GREEN};
    font-weight: bold;
    font-size: 13px;
    padding: 6px 16px;
    border-radius: 3px;
}}
QPushButton#btnStart:hover {{
    background-color: {COLOR_TACTICAL_GREEN};
    color: #000000;
}}
QPushButton#btnStart:disabled {{
    background-color: #111a14;
    border-color: #335533;
    color: #446644;
}}

QPushButton#btnStop {{
    background-color: #2b0808;
    border: 2px solid {COLOR_ALERT_RED};
    color: {COLOR_ALERT_RED};
    font-weight: bold;
    font-size: 13px;
    padding: 6px 16px;
    border-radius: 3px;
}}
QPushButton#btnStop:hover {{
    background-color: {COLOR_ALERT_RED};
    color: #000000;
}}
QPushButton#btnStop:disabled {{
    background-color: #1a0e0e;
    border-color: #552222;
    color: #663333;
}}

QPushButton#btnInject {{
    background-color: #2b1405;
    border: 1px solid {COLOR_NERV_ORANGE};
    color: {COLOR_NERV_ORANGE};
    font-weight: bold;
    font-size: 10px;
    padding: 4px 8px;
    border-radius: 2px;
}}
QPushButton#btnInject:hover {{
    background-color: {COLOR_NERV_ORANGE};
    color: #000000;
}}

/* Stat Cards */
QFrame.statCard {{
    background-color: {COLOR_BG_CARD};
    border: 1px solid {COLOR_BORDER};
    border-left: 3px solid {COLOR_NERV_ORANGE};
    padding: 4px;
}}

QLabel.statTitle {{
    color: {COLOR_TEXT_MUTED};
    font-size: 10px;
    text-transform: uppercase;
}}

QLabel.statValue {{
    color: {COLOR_NERV_AMBER};
    font-size: 18px;
    font-weight: bold;
}}

QLabel.statValueGreen {{
    color: {COLOR_TACTICAL_GREEN};
    font-size: 18px;
    font-weight: bold;
}}

QLabel.statValueRed {{
    color: {COLOR_ALERT_RED};
    font-size: 18px;
    font-weight: bold;
}}

/* Table / Stream View */
QTableWidget {{
    background-color: {COLOR_BG_CARD};
    gridline-color: {COLOR_BORDER};
    border: 1px solid {COLOR_BORDER};
    color: {COLOR_TEXT_PRIMARY};
    selection-background-color: #382400;
}}

QHeaderView::section {{
    background-color: #1c1c24;
    color: {COLOR_NERV_AMBER};
    font-weight: bold;
    border: 1px solid {COLOR_BORDER};
    padding: 3px;
}}

QScrollBar:vertical {{
    background: {COLOR_BG_DARK};
    width: 8px;
}}
QScrollBar::handle:vertical {{
    background: {COLOR_NERV_ORANGE_DARK};
    min-height: 20px;
}}
"""

def draw_hazard_stripes(painter: QPainter, rect: QRect, color1=QColor("#111116"), color2=QColor("#FF8800"), stripe_width=12):
    """Draw classic NERV hazard warning diagonal stripes"""
    painter.save()
    painter.setClipRect(rect)
    painter.fillRect(rect, color1)
    
    pen = QPen(color2)
    pen.setWidth(stripe_width)
    painter.setPen(pen)
    
    w = rect.width()
    h = rect.height()
    step = stripe_width * 2
    
    x = -h
    while x < w + h:
        painter.drawLine(rect.x() + x, rect.y() + h, rect.x() + x + h, rect.y())
        x += step
        
    painter.restore()
