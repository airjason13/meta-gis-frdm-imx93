#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
NERV I3C TACTICAL BUS TERMINAL
Main Application Window for i.MX93 <-> STM32 I3C Read/Write Stress Testing
"""

import sys
import os
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QLineEdit, QComboBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QFrame, QSplitter, QProgressBar
)
from PyQt5.QtGui import QPainter, QColor, QFont, QFontDatabase, QPen, QLinearGradient, QIcon
from PyQt5.QtCore import Qt, QTimer, QRect, QPointF

from eva_theme import (
    QSS_NORMAL, COLOR_BG_DARK, COLOR_BG_PANEL, COLOR_BG_CARD,
    COLOR_NERV_ORANGE, COLOR_NERV_AMBER, COLOR_ALERT_RED,
    COLOR_TACTICAL_GREEN, COLOR_TACTICAL_CYAN, COLOR_BORDER,
    draw_hazard_stripes
)
from asuka_widget import AsukaWidget
from angel_alert_widget import AngelAlertWidget
from i3c_worker import I3CWorker, SYSFS_TRIGGER_DAA


class LatencyChartWidget(QWidget):
    """Real-time dynamic latency history chart"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(90)
        self.latency_history = []
        self.max_history = 50

    def add_latency(self, latency_ms: float):
        self.latency_history.append(latency_ms)
        if len(self.latency_history) > self.max_history:
            self.latency_history.pop(0)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        
        # Background
        painter.fillRect(self.rect(), QColor("#0C0C12"))
        
        # Grid lines
        pen_grid = QPen(QColor("#1A1A24"), 1, Qt.DashLine)
        painter.setPen(pen_grid)
        painter.drawLine(0, int(h * 0.25), w, int(h * 0.25))
        painter.drawLine(0, int(h * 0.5), w, int(h * 0.5))
        painter.drawLine(0, int(h * 0.75), w, int(h * 0.75))
        
        if len(self.latency_history) < 2:
            return
            
        max_lat = max(10.0, max(self.latency_history) * 1.25)
        step_x = w / float(self.max_history - 1)
        points = []
        
        for i, val in enumerate(self.latency_history):
            x = i * step_x
            norm = min(1.0, val / max_lat)
            y = h - (norm * (h - 16)) - 8
            points.append(QPointF(x, y))
            
        # Draw gradient fill under curve
        fill_poly = list(points)
        fill_poly.append(QPointF(points[-1].x(), h))
        fill_poly.append(QPointF(points[0].x(), h))
        
        grad = QLinearGradient(0, 0, 0, h)
        grad.setColorAt(0, QColor(255, 136, 0, 90))
        grad.setColorAt(1, QColor(255, 136, 0, 0))
        painter.setBrush(grad)
        painter.setPen(Qt.NoPen)
        painter.drawPolygon(fill_poly)
        
        # Draw curve line
        pen_line = QPen(QColor(COLOR_NERV_AMBER), 2)
        painter.setPen(pen_line)
        for i in range(len(points) - 1):
            painter.drawLine(points[i], points[i + 1])
            
        # Legend / Top value
        painter.setPen(QColor("#777788"))
        font_legend = QFont("Noto Sans Mono CJK TC", 8)
        font_legend.setStyleHint(QFont.Monospace)
        painter.setFont(font_legend)
        painter.drawText(6, 12, f"MAX: {max_lat:.1f}ms")
        painter.drawText(w - 75, 12, f"LAT: {self.latency_history[-1]:.1f}ms")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("NERV I3C TACTICAL BUS TERMINAL // i.MX93 <-> STM32")
        self.resize(1120, 680)
        self.setStyleSheet(QSS_NORMAL)
        
        # Worker Thread - Default to 3.0MHz SDR on scratchpad Register 0x20 (max 8 bytes burst)
        self.worker = I3CWorker(
            addr="0x09", reg="0x20", min_interval=0.2, max_interval=2.0,
            min_len=1, max_len=8, clock_mode="3m"
        )
        self.worker.signal_cycle_started.connect(self._on_cycle_started)
        self.worker.signal_cycle_result.connect(self._on_cycle_result)
        self.worker.signal_stats_updated.connect(self._on_stats_updated)
        self.worker.signal_angel_attack.connect(self._on_angel_attack)
        self.worker.signal_status.connect(self._on_status_updated)
        
        self.is_angel_attack = False
        
        self._init_ui()

        # 10-Second Auto-Start Countdown Timer for 3.0MHz Overnight Test
        self.auto_start_remaining = 10
        self.timer_auto_start = QTimer(self)
        self.timer_auto_start.setInterval(1000)
        self.timer_auto_start.timeout.connect(self._on_auto_start_tick)
        self.timer_auto_start.start()

    def _init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(10, 8, 10, 10)
        main_layout.setSpacing(8)
        
        # 1. Top Command Bar
        top_bar = QFrame()
        top_bar.setObjectName("topBar")
        top_bar.setFixedHeight(54)
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(10, 4, 10, 4)
        top_layout.setSpacing(14)
        
        # Logo / Title
        lbl_nerv = QLabel("NERV //")
        lbl_nerv.setStyleSheet(f"color: {COLOR_ALERT_RED}; font-size: 16px; font-weight: bold;")
        
        self.lbl_title = QLabel("I3C TACTICAL BUS TERMINAL [i.MX93 <-> STM32]")
        self.lbl_title.setStyleSheet(f"color: {COLOR_NERV_AMBER}; font-size: 13px; font-weight: bold;")
        
        top_layout.addWidget(lbl_nerv)
        top_layout.addWidget(self.lbl_title)
        top_layout.addStretch()
        
        # Target Indicator
        self.lbl_target_info = QLabel("TARGET: STM32 [0x09] // REG: 0x20")
        self.lbl_target_info.setStyleSheet("color: #00E5FF; font-weight: bold; font-size: 11px;")
        top_layout.addWidget(self.lbl_target_info)

        # Auto-Start Countdown Badge
        self.lbl_auto_countdown = QLabel("AUTO-START IN 10s (3.0MHz)")
        self.lbl_auto_countdown.setStyleSheet(
            "background: #2B1600; color: #FFAA00; border: 1px solid #FF8800; padding: 3px 8px; font-weight: bold; font-size: 11px; border-radius: 2px;"
        )
        top_layout.addWidget(self.lbl_auto_countdown)
        
        # Hardware Status Badge
        hw_text = "HW: SYSFS ACTIVE" if self.worker.has_hardware else "SIMULATION MODE"
        hw_color = COLOR_TACTICAL_GREEN if self.worker.has_hardware else COLOR_NERV_AMBER
        self.lbl_hw_status = QLabel(hw_text)
        self.lbl_hw_status.setStyleSheet(f"border: 1px solid {hw_color}; color: {hw_color}; padding: 3px 6px; border-radius: 2px;")
        top_layout.addWidget(self.lbl_hw_status)
        
        # Buttons
        self.btn_start = QPushButton("INITIATE / START")
        self.btn_start.setObjectName("btnStart")
        self.btn_start.clicked.connect(self._on_start_clicked)
        top_layout.addWidget(self.btn_start)
        
        self.btn_stop = QPushButton("ABORT / STOP")
        self.btn_stop.setObjectName("btnStop")
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self._on_stop_clicked)
        top_layout.addWidget(self.btn_stop)
        
        # Inject Anomaly / Error button (for testing the 使徒襲來 mode!)
        self.btn_inject = QPushButton("SIMULATE ERROR // 模擬使徒")
        self.btn_inject.setObjectName("btnInject")
        self.btn_inject.clicked.connect(self._on_inject_clicked)
        top_layout.addWidget(self.btn_inject)
        
        main_layout.addWidget(top_bar)
        
        # 2. Main Content Splitter (Left: Asuka, Right: Telemetry & Log)
        content_layout = QHBoxLayout()
        content_layout.setSpacing(10)
        
        # Left: Asuka Telemetry Widget
        self.asuka_widget = AsukaWidget()
        content_layout.addWidget(self.asuka_widget)
        
        # Right: Telemetry, Counters, Table, and Alert Overlay
        right_panel = QVBoxLayout()
        right_panel.setSpacing(8)
        
        # Angel Attack Alert Widget (Hidden by default, shown during alert)
        self.alert_widget = AngelAlertWidget()
        self.alert_widget.setVisible(False)
        self.alert_widget.signal_clear_alarm.connect(self._on_clear_alarm)
        self.alert_widget.signal_reset_bus.connect(self._on_reset_bus)
        right_panel.addWidget(self.alert_widget)
        
        # Stats Cards Row
        stats_row = QHBoxLayout()
        stats_row.setSpacing(8)
        
        self.card_cycles = self._create_stat_card("TOTAL CYCLES", "00000", "statValue")
        self.card_pass = self._create_stat_card("SUCCESS (PASS)", "00000", "statValueGreen")
        self.card_fail = self._create_stat_card("FAILURE (FAIL)", "00000", "statValueRed")
        self.card_latency = self._create_stat_card("AVG LATENCY", "0.0 ms", "statValue")
        
        stats_row.addWidget(self.card_cycles)
        stats_row.addWidget(self.card_pass)
        stats_row.addWidget(self.card_fail)
        stats_row.addWidget(self.card_latency)
        right_panel.addLayout(stats_row)
        
        # Interval & Configuration Row
        cfg_row = QHBoxLayout()
        cfg_row.setSpacing(10)
        
        lbl_addr_tag = QLabel("TARGET:")
        lbl_addr_tag.setStyleSheet("color: #888899;")
        self.edit_addr = QLineEdit("0x09")
        self.edit_addr.setFixedWidth(50)
        self.edit_addr.setStyleSheet("background: #14141E; color: #FFF; border: 1px solid #333344;")
        
        lbl_reg_tag = QLabel("REG:")
        lbl_reg_tag.setStyleSheet("color: #888899;")
        self.edit_reg = QLineEdit("0x20")
        self.edit_reg.setFixedWidth(50)
        self.edit_reg.setStyleSheet("background: #14141E; color: #FFF; border: 1px solid #333344;")
        
        # Clock Mode Selector - 3.0MHz Ceiling
        lbl_clock_tag = QLabel("CLOCK:")
        lbl_clock_tag.setStyleSheet("color: #888899;")
        self.combo_clock = QComboBox()
        self.combo_clock.addItem("3.0MHz SDR [OPTIMAL/MAX]", "3m")
        self.combo_clock.addItem("2.0MHz SDR [STABLE]", "2m")
        self.combo_clock.addItem("1.0MHz SDR [SAFE]", "1m")
        self.combo_clock.addItem("DYNAMIC (1M/2M/3M)", "dynamic")
        self.combo_clock.setStyleSheet("""
            QComboBox {
                background-color: #14141E;
                color: #00DDFF;
                border: 1px solid #333344;
                padding: 2px 6px;
                font-weight: bold;
            }
            QComboBox QAbstractItemView {
                background-color: #14141E;
                color: #00DDFF;
                selection-background-color: #FF8800;
                selection-color: #000;
            }
        """)
        self.combo_clock.currentIndexChanged.connect(self._on_clock_changed)

        # Burst Length Range (Strictly capped at <= 8 Bytes)
        lbl_burst_tag = QLabel("BURST:")
        lbl_burst_tag.setStyleSheet("color: #888899;")
        self.combo_burst = QComboBox()
        self.combo_burst.addItem("RANDOM 1~8 BYTES [SAFE]", (1, 8))
        self.combo_burst.addItem("RANDOM 1~4 BYTES", (1, 4))
        self.combo_burst.addItem("FIXED 4 BYTES", (4, 4))
        self.combo_burst.addItem("FIXED 8 BYTES", (8, 8))
        self.combo_burst.addItem("FIXED 1 BYTE", (1, 1))
        self.combo_burst.setStyleSheet("""
            QComboBox {
                background-color: #14141E;
                color: #FFAA00;
                border: 1px solid #333344;
                padding: 2px 6px;
                font-weight: bold;
            }
            QComboBox QAbstractItemView {
                background-color: #14141E;
                color: #FFAA00;
                selection-background-color: #FF8800;
                selection-color: #000;
            }
        """)
        self.combo_burst.currentIndexChanged.connect(self._on_burst_changed)

        self.lbl_interval_status = QLabel("JITTER: 200~2000ms")
        self.lbl_interval_status.setStyleSheet(f"color: {COLOR_NERV_AMBER}; font-weight: bold;")
        
        cfg_row.addWidget(lbl_addr_tag)
        cfg_row.addWidget(self.edit_addr)
        cfg_row.addWidget(lbl_reg_tag)
        cfg_row.addWidget(self.edit_reg)
        cfg_row.addWidget(lbl_clock_tag)
        cfg_row.addWidget(self.combo_clock)
        cfg_row.addWidget(lbl_burst_tag)
        cfg_row.addWidget(self.combo_burst)
        cfg_row.addSpacing(10)
        cfg_row.addWidget(self.lbl_interval_status)
        cfg_row.addStretch()
        right_panel.addLayout(cfg_row)
        
        # I3C Transaction Stream Table (9 Columns)
        self.table_stream = QTableWidget(0, 9)
        self.table_stream.setHorizontalHeaderLabels([
            "CYCLE", "CLOCK", "BURST", "ADDR", "REG", "TX (PAYLOAD)", "RX (RESPONSE)", "LATENCY", "STATUS"
        ])
        header = self.table_stream.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents) # CYCLE
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents) # CLOCK
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents) # BURST
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents) # ADDR
        header.setSectionResizeMode(4, QHeaderView.ResizeToContents) # REG
        header.setSectionResizeMode(5, QHeaderView.Stretch)          # TX
        header.setSectionResizeMode(6, QHeaderView.Stretch)          # RX
        header.setSectionResizeMode(7, QHeaderView.ResizeToContents) # LATENCY
        header.setSectionResizeMode(8, QHeaderView.ResizeToContents) # STATUS
        self.table_stream.verticalHeader().setVisible(False)
        right_panel.addWidget(self.table_stream)
        
        # Real-time Latency Curve Chart
        lbl_chart_tag = QLabel("LIVE TELEMETRY LATENCY SPECTRUM // DYNAMIC SAMPLES")
        lbl_chart_tag.setStyleSheet("color: #888899; font-size: 9px; font-weight: bold;")
        right_panel.addWidget(lbl_chart_tag)
        self.latency_chart = LatencyChartWidget()
        right_panel.addWidget(self.latency_chart)
        
        content_layout.addLayout(right_panel)
        main_layout.addLayout(content_layout)

    def _create_stat_card(self, title, init_val, val_style_class):
        card = QFrame()
        card.setProperty("class", "statCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(2)
        
        lbl_title = QLabel(title)
        lbl_title.setProperty("class", "statTitle")
        
        lbl_val = QLabel(init_val)
        lbl_val.setProperty("class", val_style_class)
        
        layout.addWidget(lbl_title)
        layout.addWidget(lbl_val)
        card.lbl_val = lbl_val
        return card

    def _on_clock_changed(self, idx):
        mode = self.combo_clock.currentData()
        self.worker.set_clock_mode(mode)

    def _on_burst_changed(self, idx):
        min_len, max_len = self.combo_burst.currentData()
        self.worker.set_burst_range(min_len, max_len)

    def _on_auto_start_tick(self):
        self.auto_start_remaining -= 1
        if self.auto_start_remaining > 0:
            self.lbl_auto_countdown.setText(f"AUTO-START IN {self.auto_start_remaining}s (3.0MHz)")
        else:
            self.timer_auto_start.stop()
            self.lbl_auto_countdown.setText("3.0MHz OVERNIGHT ACTIVE")
            self.lbl_auto_countdown.setStyleSheet(
                "background: #002B11; color: #00FF66; border: 1px solid #00AA44; padding: 3px 8px; font-weight: bold; font-size: 11px; border-radius: 2px;"
            )
            # Ensure clock is set to 3.0MHz
            idx_3m = self.combo_clock.findData("3m")
            if idx_3m >= 0:
                self.combo_clock.setCurrentIndex(idx_3m)
            self._on_start_clicked()

    def _on_start_clicked(self):
        if hasattr(self, "timer_auto_start") and self.timer_auto_start.isActive():
            self.timer_auto_start.stop()
            self.lbl_auto_countdown.setText("RUNNING (3.0MHz)")
            self.lbl_auto_countdown.setStyleSheet(
                "background: #002B11; color: #00FF66; border: 1px solid #00AA44; padding: 3px 8px; font-weight: bold; font-size: 11px; border-radius: 2px;"
            )
            
        addr = self.edit_addr.text().strip()
        reg = self.edit_reg.text().strip()
        self.worker.set_target(addr, reg)
        self.worker.set_clock_mode(self.combo_clock.currentData())
        min_len, max_len = self.combo_burst.currentData()
        self.worker.set_burst_range(min_len, max_len)
        self.worker.start_testing()
        
        self.btn_start.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.edit_addr.setEnabled(False)
        self.edit_reg.setEnabled(False)
        self.combo_clock.setEnabled(False)
        self.combo_burst.setEnabled(False)
        self.lbl_target_info.setText(f"TARGET: STM32 [{addr}] // REG: {reg}")

    def _on_stop_clicked(self):
        if hasattr(self, "timer_auto_start") and self.timer_auto_start.isActive():
            self.timer_auto_start.stop()
            self.lbl_auto_countdown.setText("HALTED")
            self.lbl_auto_countdown.setStyleSheet(
                "background: #1A1A24; color: #888899; border: 1px solid #333344; padding: 3px 8px; font-weight: bold; font-size: 11px; border-radius: 2px;"
            )
            
        self.worker.stop_testing()
        self.btn_start.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.edit_addr.setEnabled(True)
        self.edit_reg.setEnabled(True)
        self.combo_clock.setEnabled(True)
        self.combo_burst.setEnabled(True)

    def _on_inject_clicked(self):
        self.worker.inject_error()

    def _on_cycle_started(self, cycle_num, interval_sec):
        self.lbl_interval_status.setText(f"JITTER: {interval_sec * 1000.0:.0f}ms")

    def _on_cycle_result(self, cycle_num, success, addr, reg, clk_mode, burst_len, tx_hex, rx_hex, latency_ms, interval, err_msg):
        self.latency_chart.add_latency(latency_ms)
        
        row = self.table_stream.rowCount()
        self.table_stream.insertRow(row)
        
        item_cycle = QTableWidgetItem(f"{cycle_num:05d}")
        
        # Clock Mode
        spd_display = {
            "3m": "3.0MHz SDR",
            "2m": "2.0MHz SDR",
            "1m": "1.0MHz SDR",
            "fast": "3.0MHz SDR",
            "safe": "1.0MHz SDR",
        }
        clk_str = spd_display.get(clk_mode, f"{clk_mode.upper()} SDR")
        item_clk = QTableWidgetItem(clk_str)
        item_clk.setForeground(QColor(COLOR_NERV_AMBER if clk_mode in ("3m", "fast") else COLOR_TACTICAL_CYAN))
        
        # Burst Length
        item_burst = QTableWidgetItem(f"{burst_len}B")
        
        item_addr = QTableWidgetItem(addr)
        item_reg = QTableWidgetItem(reg)
        item_tx = QTableWidgetItem(tx_hex)
        item_rx = QTableWidgetItem(rx_hex)
        item_lat = QTableWidgetItem(f"{latency_ms:.1f}ms")
        
        if success:
            item_status = QTableWidgetItem("PASS // OK")
            item_status.setForeground(QColor(COLOR_TACTICAL_GREEN))
        else:
            status_text = "MISMATCH // BIT FLIP" if "MISMATCH" in err_msg or "BIT FLIP" in err_msg else "FAIL // NACK"
            item_status = QTableWidgetItem(status_text)
            item_status.setForeground(QColor(COLOR_ALERT_RED))
            item_rx.setForeground(QColor(COLOR_ALERT_RED))
            
        self.table_stream.setItem(row, 0, item_cycle)
        self.table_stream.setItem(row, 1, item_clk)
        self.table_stream.setItem(row, 2, item_burst)
        self.table_stream.setItem(row, 3, item_addr)
        self.table_stream.setItem(row, 4, item_reg)
        self.table_stream.setItem(row, 5, item_tx)
        self.table_stream.setItem(row, 6, item_rx)
        self.table_stream.setItem(row, 7, item_lat)
        self.table_stream.setItem(row, 8, item_status)
        
        self.table_stream.scrollToBottom()
        
        # Limit rows in table to avoid memory growth
        if self.table_stream.rowCount() > 100:
            self.table_stream.removeRow(0)

    def _on_stats_updated(self, total, pass_count, fail_count, avg_latency):
        self.card_cycles.lbl_val.setText(f"{total:05d}")
        self.card_pass.lbl_val.setText(f"{pass_count:05d}")
        self.card_fail.lbl_val.setText(f"{fail_count:05d}")
        self.card_latency.lbl_val.setText(f"{avg_latency:.1f} ms")

    def _on_angel_attack(self, title, reason, dump_hex):
        """Switch GUI into 使徒襲來 (Angel Attack) Emergency Mode!"""
        self.is_angel_attack = True
        self.asuka_widget.set_alert_mode(True)
        self.alert_widget.set_alert_info(title, reason, dump_hex)
        self.alert_widget.setVisible(True)
        self.lbl_title.setText("!!! 使徒襲來 // EMERGENCY CRITICAL BREACH !!!")
        self.lbl_title.setStyleSheet(f"color: {COLOR_ALERT_RED}; font-size: 13px; font-weight: bold;")

    def _on_clear_alarm(self):
        """Clear Angel Attack alert and return to normal monitoring"""
        self.is_angel_attack = False
        self.alert_widget.setVisible(False)
        self.asuka_widget.set_alert_mode(False)
        self.lbl_title.setText("I3C TACTICAL BUS TERMINAL [i.MX93 <-> STM32]")
        self.lbl_title.setStyleSheet(f"color: {COLOR_NERV_AMBER}; font-size: 13px; font-weight: bold;")

    def _on_reset_bus(self):
        """Invoke I3C Bus hardware reset"""
        if os.path.exists("/sys/kernel/i3c_tool/send_rstdaa"):
            try:
                with open("/sys/kernel/i3c_tool/send_rstdaa", "w") as f:
                    f.write("1\n")
                time.sleep(0.1)
                with open("/sys/kernel/i3c_tool/trigger_daa", "w") as f:
                    f.write("1\n")
            except Exception:
                pass
        elif os.path.exists(SYSFS_TRIGGER_DAA):
            try:
                with open(SYSFS_TRIGGER_DAA, "w") as f:
                    f.write("1\n")
            except Exception:
                pass
        self._on_clear_alarm()

    def _on_status_updated(self, status_text):
        self.statusBar().showMessage(status_text)

    def closeEvent(self, event):
        self.worker.stop_testing()
        self.worker.wait(1000)
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    
    # Register Chinese CJK Fonts (思源黑體 / 文泉驛) into Qt Database to fix broken glyphs
    for font_path in [
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/wqy-zenhei.ttc"
    ]:
        if os.path.exists(font_path):
            QFontDatabase.addApplicationFont(font_path)
            
    app_font = QFont("Noto Sans Mono CJK TC", 10)
    app_font.setStyleHint(QFont.Monospace)
    app.setFont(app_font)
    
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())
