#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
/******************************************************************************
* File    : gui/main_window.py
* Author  : Venom
* Purpose : Main Application Window for GIS ELSFP Host Switch Simulator.
* memo    : Integrates Left Tactical Cockpit, Right Central Notebook, and Bottom Tray.
**********************************************************************************/
"""

import os
import sys
import time
from datetime import datetime
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QFrame, QLabel, QTabWidget, QPushButton
)
from PyQt5.QtCore import QTimer, Qt
from gui.theme import TACTICAL_QSS, C_BG_PANEL, C_NERV_AMBER, C_CYAN
from gui.widgets.left_cockpit import LeftCockpitWidget
from gui.widgets.tab_module_info import TabModuleInfoWidget
from gui.widgets.tab_laser_thermal import TabLaserThermalWidget
from gui.widgets.tab_security_auth import TabSecurityAuthWidget
from gui.widgets.tab_stress_test import TabStressTestWidget
from gui.widgets.console_tray import ConsoleTrayWidget
from core.host_controller import HostSwitchSimulator


"""
/******************************************************************************
* Function : SystemPerfReader
* Arthur: Venom
* Purpose: Lightweight non-blocking procfs sampler for Host CPU, RSS & Free RAM
* parameter: None -> SystemPerfReader instance
* memo: Zero external dependencies; evaluates delta cpu ticks per second
**********************************************************************************/
"""
class SystemPerfReader:
    def __init__(self):
        self.last_utime = 0
        self.last_stime = 0
        self.last_time = 0.0
        self.cpu_pct = 0.0
        self.res_mb = 0.0
        self.free_ram_mb = 0.0
        try:
            self.clk_tck = float(os.sysconf(os.sysconf_names.get('SC_CLK_TCK', 100)))
        except Exception:
            self.clk_tck = 100.0

    def sample(self) -> tuple:
        now = time.time()
        dt = now - self.last_time
        if dt >= 0.5:
            try:
                with open("/proc/self/stat", "r") as f:
                    parts = f.read().split()
                    utime = int(parts[13])
                    stime = int(parts[14])
                if self.last_time > 0 and self.last_utime > 0:
                    d_ticks = (utime - self.last_utime) + (stime - self.last_stime)
                    self.cpu_pct = max(0.0, min(100.0, round((d_ticks / self.clk_tck) / dt * 100.0, 1)))
                self.last_utime = utime
                self.last_stime = stime
                self.last_time = now
            except Exception:
                pass

        try:
            with open("/proc/self/status", "r") as f:
                for line in f:
                    if line.startswith("VmRSS:"):
                        self.res_mb = round(float(line.split()[1]) / 1024.0, 1)
                        break
        except Exception:
            pass

        try:
            with open("/proc/meminfo", "r") as f:
                for line in f:
                    if line.startswith("MemAvailable:"):
                        self.free_ram_mb = round(float(line.split()[1]) / 1024.0, 0)
                        break
        except Exception:
            pass

        return self.cpu_pct, self.res_mb, self.free_ram_mb


class GISElsfpMainWindow(QMainWindow):
    """
    /******************************************************************************
    * Function : GISElsfpMainWindow
    * Author   : Venom
    * Purpose  : Top-level GUI container orchestrating UI events and controller loops.
    * parameter: controller: HostSwitchSimulator -> GISElsfpMainWindow instance
    * memo     : Follows clean MVC / MVP presentation separation.
    **********************************************************************************/
    """

    def __init__(self, controller: HostSwitchSimulator):
        super().__init__()
        self.controller = controller
        self.perf_reader = SystemPerfReader()
        self.setWindowTitle("GIS-SPINE-SW01 // ELSFP HOST SWITCH TACTICAL CONTROLLER (CMIS 5.4)")
        self.resize(1360, 840)
        self.setStyleSheet(TACTICAL_QSS)

        self._init_ui()
        self._connect_signals()
        self.left_cockpit.set_bus_mode(self.controller.bus.get_bus_name())

        # UI 局部刷新定時器 (200ms / 5Hz，分離 UI 渲染負載與底層 20Hz 總線輪詢)
        self.ui_timer = QTimer(self)
        self.ui_timer.timeout.connect(self._on_ui_refresh_tick)
        self.ui_timer.start(200)

    def _init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(8)

        # 1. Top Tactical Banner (精簡文字與寬度防溢出，確保 1920x1080 / 1366x768 皆不超寬)
        top_bar = QFrame()
        top_bar.setStyleSheet(f"background-color: {C_BG_PANEL}; border-bottom: 2px solid {C_NERV_AMBER}; padding: 4px;")
        tb_lay = QHBoxLayout(top_bar)
        tb_lay.setContentsMargins(8, 4, 8, 4)
        tb_lay.setSpacing(10)

        t_left = QLabel("NERV // GIS ELSFP HOST SIMULATOR")
        t_left.setStyleSheet(f"color: {C_NERV_AMBER}; font-weight: bold; font-size: 17px; letter-spacing: 0.5px;")
        tb_lay.addWidget(t_left)
        tb_lay.addStretch(1)

        self.lbl_telemetry_status = QLabel("BUS: CONNECTING... | 20Hz")
        self.lbl_telemetry_status.setStyleSheet(f"color: {C_CYAN}; font-weight: bold; font-size: 14px;")
        self.lbl_telemetry_status.setMinimumWidth(0)
        tb_lay.addWidget(self.lbl_telemetry_status)

        # 全螢幕切換按鈕（亦支援鍵盤 F11 切換 / ESC 離開全螢幕）
        self.btn_fullscreen = QPushButton("F11 全螢幕")
        self.btn_fullscreen.setStyleSheet(f"background-color: #172236; color: {C_NERV_AMBER}; border: 1px solid {C_NERV_AMBER}; border-radius: 3px; padding: 4px 10px; font-weight: bold; font-size: 14px;")
        self.btn_fullscreen.clicked.connect(self.toggle_fullscreen)
        tb_lay.addWidget(self.btn_fullscreen)
        main_layout.addWidget(top_bar)

        # 2. Center Body: Split Left Cockpit and Right Notebook
        body_layout = QHBoxLayout()
        body_layout.setSpacing(8)

        # Left Cockpit
        self.left_cockpit = LeftCockpitWidget()
        body_layout.addWidget(self.left_cockpit)

        # Right Tab Notebook (精簡分頁標籤文字避免橫向撐寬視窗)
        self.tabs = QTabWidget()
        self.tab_info = TabModuleInfoWidget()
        self.tab_laser = TabLaserThermalWidget()
        self.tab_sec = TabSecurityAuthWidget()

        self.tabs.addTab(self.tab_info, "模組基本訊息 [INFO]")
        self.tabs.addTab(self.tab_laser, "雷射與溫度監控 [LASER]")
        self.tabs.addTab(self.tab_sec, "資安與認證 [CDB]")

        # Tab 4: Quantitative Batch Stress Test & Zero-Jumper Handover
        self.tab_stress = TabStressTestWidget(controller=self.controller)
        self.tabs.addTab(self.tab_stress, "定量壓測與換軌 [STRESS]")

        body_layout.addWidget(self.tabs, stretch=1)
        main_layout.addLayout(body_layout, stretch=1)

        # 3. Bottom Debug Console Tray
        self.console_tray = ConsoleTrayWidget()
        main_layout.addWidget(self.console_tray)

    def _connect_signals(self):
        """連接所有 UI 事件與業務控制層"""
        # 左側駕駛艙匯流排切換
        self.left_cockpit.bus_changed.connect(self._on_bus_mode_changed)
        self.left_cockpit.rstdaa_requested.connect(self._on_rstdaa_requested)
        self.left_cockpit.entdaa_requested.connect(self._on_entdaa_requested)
        self.left_cockpit.scram_triggered.connect(self._on_scram_triggered)

        # Tab 2 雷射控制
        self.tab_laser.channel_toggled.connect(self._on_channel_toggled)
        self.tab_laser.all_enable_requested.connect(lambda: self.controller.set_all_tx_disable(False))
        self.tab_laser.all_disable_requested.connect(lambda: self.controller.set_all_tx_disable(True))

        # Tab 3 資安認證
        self.tab_sec.cdb_auth_requested.connect(self._on_cdb_auth_requested)
        self.tab_sec.fw_audit_requested.connect(self._on_fw_audit_requested)

    """
    /******************************************************************************
    * Function : _on_bus_mode_changed
    * Arthur: Venom
    * Purpose: Switch active host bus mode (I3C/I2C/MOCK) with state-aware handover
    * parameter: bus_type: str -> None
    * memo: Synchronizes hardware protocol state, UI radio button, and CMIS module identity
    **********************************************************************************/
    """
    def _on_bus_mode_changed(self, bus_type: str):
        self.controller.initialize_bus(bus_type)
        # 同步左側 Radio 狀態，確保若硬體開啟失敗退回 Mock 時介面顯示與實際總線一致
        self.left_cockpit.set_bus_mode(self.controller.bus.get_bus_name())
        self.tab_info.update_from_model(self.controller.model)

    """
    /******************************************************************************
    * Function : _on_rstdaa_requested
    * Arthur: Venom
    * Purpose: Downgrade STM32 via state-aware RSTDAA and switch controller to I2CDevBus
    * parameter: None -> None
    * memo: Avoids bus mismatch where 20Hz polling keeps hitting I3C after RSTDAA
    **********************************************************************************/
    """
    def _on_rstdaa_requested(self):
        self.controller.initialize_bus("I2C")
        self.tab_info.update_from_model(self.controller.model)

    """
    /******************************************************************************
    * Function : _on_entdaa_requested
    * Arthur: Venom
    * Purpose: Upgrade STM32 via pure 2-step ENTDAA and switch controller to I3CSysfsBus
    * parameter: None -> None
    * memo: Performs 0x7E snoop + 10ms + ENTDAA dynamic assignment and updates UI
    **********************************************************************************/
    """
    def _on_entdaa_requested(self):
        self.controller.initialize_bus("I3C")
        self.tab_info.update_from_model(self.controller.model)

    def _on_scram_triggered(self):
        self.controller.scram_emergency_cutoff()
        self.left_cockpit.ecg.set_alert(True)
        QTimer.singleShot(3000, lambda: self.left_cockpit.ecg.set_alert(False))

    def _on_channel_toggled(self, channel_id: int, disable: bool):
        self.controller.set_channel_tx_disable(channel_id, disable)

    def _on_cdb_auth_requested(self):
        res = self.controller.execute_cdb_authentication()
        self.tab_sec.display_auth_result(res)

    def _on_fw_audit_requested(self):
        res = self.controller.cdb_engine.execute_fw_integrity_check()
        self.tab_sec.display_fw_audit_result(res)

    """
    /******************************************************************************
    * Function : _on_ui_refresh_tick
    * Arthur: Venom
    * Purpose: 定期局部刷新 UI 數據與頂部遙測文字，進行臟檢查避免重複排版計算
    * parameter: None -> None
    * memo: 抑制高頻 HarfBuzz 文本重塑與 Layout Resize 消耗，大幅降低 CPU 佔用
    **********************************************************************************/
    """
    def _on_ui_refresh_tick(self):
        model = self.controller.model
        self.tab_info.update_from_model(model)
        self.tab_laser.update_from_model(model)
        self.tab_sec.update_from_model(model)

        cpu_pct, res_mb, free_ram = self.perf_reader.sample()
        bus_name = self.controller.bus.get_bus_name()
        # 簡化長總線描述避免頂部狀態列撐寬視窗
        if "Virtual Mock" in bus_name:
            bus_short = "Mock Bus (CMIS 5.4)"
        else:
            bus_short = bus_name
        latency = self.controller.bus.get_latency_ms()
        new_status = (
            f"{bus_short} ({latency:.1f}ms) | "
            f"CPU {cpu_pct:.1f}% | RES {res_mb:.0f}MB | FREE {free_ram:.0f}MB | 20Hz"
        )
        if self.lbl_telemetry_status.text() != new_status:
            self.lbl_telemetry_status.setText(new_status)

    """
    /******************************************************************************
    * Function : toggle_fullscreen
    * Arthur: Venom
    * Purpose: Toggle main window between fullscreen and normal windowed state
    * parameter: None -> None
    * memo: Bound to top-bar button and F11 shortcut
    **********************************************************************************/
    """
    def toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    """
    /******************************************************************************
    * Function : keyPressEvent
    * Arthur: Venom
    * Purpose: Support F11 fullscreen toggle and Escape to exit fullscreen
    * parameter: event (QKeyEvent) -> None
    * memo: Improves usability on embedded touch/HDMI displays
    **********************************************************************************/
    """
    def keyPressEvent(self, event):
        if event.key() == Qt.Key_F11:
            self.toggle_fullscreen()
        elif event.key() == Qt.Key_Escape and self.isFullScreen():
            self.showNormal()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        self.controller.stop_polling()
        self.controller.bus.close()
        event.accept()
