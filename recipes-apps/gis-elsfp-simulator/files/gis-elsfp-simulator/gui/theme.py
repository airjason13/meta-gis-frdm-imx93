#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
/******************************************************************************
* File    : gui/theme.py
* Author  : Venom
* Purpose : EVA Tactical Color Palette & Global Qt Style Sheet (QSS).
* memo    : Features NERV tactical amber, alert red, and cyber cyan accents.
**********************************************************************************/
"""

# 戰術調色盤常數
C_BG_CANVAS      = "#FFFFFF"
C_BG_WINDOW      = "#0A0D14"
C_BG_PANEL       = "#0F1420"
C_BG_CARD        = "#141B2B"
C_BORDER         = "#1F2B42"
C_NERV_AMBER     = "#FF9900"
C_NERV_RED       = "#FF3B30"
C_CYAN           = "#00F0FF"
C_GREEN          = "#00FF88"
C_TEXT_LIGHT     = "#E2E8F0"
C_TEXT_MUTED     = "#8A9BA8"
C_GRID           = "#162032"

TACTICAL_QSS = f"""
QMainWindow {{
    background-color: {C_BG_WINDOW};
}}
QWidget {{
    color: {C_TEXT_LIGHT};
    font-family: "WenQuanYi Zen Hei", "Droid Sans Fallback", "Noto Sans CJK TC", "DejaVu Sans Mono", sans-serif, monospace;
    font-size: 17px;
}}
QFrame.PanelFrame {{
    background-color: {C_BG_PANEL};
    border: 1px solid {C_BORDER};
    border-radius: 4px;
}}
QFrame.CardFrame {{
    background-color: {C_BG_CARD};
    border: 1px solid {C_BORDER};
    border-radius: 4px;
}}
QFrame.CardGlow {{
    background-color: {C_BG_CARD};
    border: 1px solid {C_NERV_AMBER};
    border-radius: 4px;
}}
QTabWidget::pane {{
    border: 1px solid {C_BORDER};
    background-color: {C_BG_PANEL};
    border-radius: 4px;
}}
QTabBar::tab {{
    background: #0D121D;
    color: {C_TEXT_MUTED};
    border: 1px solid {C_BORDER};
    padding: 9px 14px;
    margin-right: 3px;
    font-weight: bold;
    font-size: 15px;
    border-top-left-radius: 4px;
    border-top-right-radius: 4px;
}}
QTabBar::tab:selected {{
    background: {C_BG_PANEL};
    color: {C_NERV_AMBER};
    border-bottom: 3px solid {C_NERV_AMBER};
}}
QPushButton.TacticalBtn {{
    background-color: #172236;
    color: {C_CYAN};
    border: 1px solid {C_CYAN};
    border-radius: 3px;
    padding: 8px 16px;
    font-weight: bold;
    font-size: 16px;
}}
QPushButton.TacticalBtn:hover {{
    background-color: #1F2D44;
}}
QPushButton.AmberBtn {{
    background-color: #332005;
    color: {C_NERV_AMBER};
    border: 1px solid {C_NERV_AMBER};
    border-radius: 3px;
    padding: 8px 16px;
    font-weight: bold;
    font-size: 16px;
}}
QPushButton.AmberBtn:hover {{
    background-color: #4A2E07;
}}
QPushButton.RedScramBtn {{
    background-color: #3D0A0A;
    color: {C_NERV_RED};
    border: 2px solid {C_NERV_RED};
    border-radius: 4px;
    padding: 12px 18px;
    font-weight: bold;
    font-size: 17px;
}}
QPushButton.RedScramBtn:hover {{
    background-color: #5A1010;
}}
QProgressBar {{
    border: 1px solid {C_BORDER};
    border-radius: 3px;
    background-color: #0B0E17;
    text-align: center;
    color: #FFFFFF;
    font-weight: bold;
    font-size: 16px;
}}
QProgressBar::chunk {{
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0088FF, stop:1 {C_CYAN});
}}
QTableWidget {{
    background-color: {C_BG_CARD};
    border: 1px solid {C_BORDER};
    gridline-color: {C_GRID};
    color: {C_TEXT_LIGHT};
    font-size: 17px;
}}
QHeaderView::section {{
    background-color: #0B0F1A;
    color: {C_NERV_AMBER};
    padding: 6px;
    border: 1px solid {C_BORDER};
    font-weight: bold;
    font-size: 16px;
}}
QTextEdit {{
    background-color: #080B12;
    color: {C_TEXT_LIGHT};
    border: 1px solid {C_BORDER};
    font-family: "DejaVu Sans Mono", monospace;
    font-size: 15px;
}}
QComboBox {{
    background: #0D131F;
    color: {C_TEXT_LIGHT};
    border: 1px solid {C_BORDER};
    padding: 6px 12px;
    border-radius: 3px;
    font-size: 16px;
    font-weight: bold;
}}
"""
