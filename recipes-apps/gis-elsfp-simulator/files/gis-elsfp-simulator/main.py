#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
/******************************************************************************
* File    : main.py
* Author  : Venom
* Purpose : Application entry point for GIS ELSFP Host Switch Simulator.
* memo    : Supports NXP i.MX93, Raspberry Pi 4/5, and standalone PC simulation.
**********************************************************************************/
"""

import os
import sys
import argparse

# 加入目前專案根目錄至 sys.path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import config
from common.logger import LoggerModule, get_logger
from core.host_controller import HostSwitchSimulator
from hal.platform_detector import PlatformDetector

logger = get_logger("Main")


def parse_arguments():
    """解析命令列參數"""
    parser = argparse.ArgumentParser(
        description="GIS Optical Switch Host ELSFP Tactical Controller [CMIS 5.4]"
    )
    parser.add_argument(
        "--bus", choices=["AUTO", "I3C", "I2C", "MOCK"], default=config.DEFAULT_BUS_MODE,
        help="實體通訊總線模式 (預設: AUTO 自動探測硬體)"
    )
    parser.add_argument(
        "--i2c-dev", default=None,
        help="指定 I2C 設備節點 (例如 /dev/i2c-1 或 /dev/i2c-8)"
    )
    parser.add_argument(
        "--poll-rate", type=float, default=20.0,
        help="遙測輪詢頻率 Hz (預設: 20Hz / 50ms)"
    )
    parser.add_argument(
        "--log-level", choices=["DEBUG", "INFO", "WARN", "ERROR"], default="INFO",
        help="全域日誌級別 (預設: INFO)"
    )
    parser.add_argument(
        "--export-preview", type=str, default=None,
        help="以 Offscreen 模式渲染視窗截圖至指定路徑後退出 (例如 preview.png)"
    )
    parser.add_argument(
        "--batch-test", choices=["all", "i3c", "transition", "i2c"], default=None,
        help="以 GUI 模式啟動後自動切換至定量壓測分頁並執行指定批次測試 (all/i3c/transition/i2c)"
    )
    parser.add_argument(
        "--auto-exit", action="store_true",
        help="批次測試完成後自動截圖並退出程式"
    )
    parser.add_argument(
        "--windowed", action="store_true",
        help="以視窗模式啟動（預設為全螢幕模式，可按 F11 切換）"
    )
    return parser.parse_args()


"""
/******************************************************************************
* Function : setup_application_fonts
* Arthur: Venom
* Purpose: Register cross-platform CJK font (i.MX93 / RPi 4 / Ubuntu) to prevent tofu boxes
* parameter: app (QApplication) -> None
* memo: Supports WenQuanYi, DroidSansFallbackFull (Yocto RPi4), and NotoSansCJK
**********************************************************************************/
"""
def setup_application_fonts(app):
    from PyQt5.QtGui import QFontDatabase, QFont
    # 跨平台中文字型候選清單：涵蓋 i.MX93 (文泉驛)、Pi 4 Yocto (DroidSansFallbackFull) 與 Debian/Ubuntu (Noto CJK)
    font_paths = [
        "/usr/share/fonts/truetype/wqy-zenhei.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
        "/usr/share/fonts/truetype/DroidSansFallbackFull.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    ]
    loaded = False
    for fp in font_paths:
        if os.path.exists(fp):
            font_id = QFontDatabase.addApplicationFont(fp)
            if font_id != -1:
                families = QFontDatabase.applicationFontFamilies(font_id)
                if families:
                    # 放大應用程式全域基準字體至 15pt，確保全螢幕遠距清晰易讀
                    font = QFont(families[0], 15)
                    font.setStyleHint(QFont.SansSerif)
                    app.setFont(font)
                    logger.info(f"Loaded application font: {families[0]} from {fp}")
                    loaded = True
                    break
    if not loaded:
        logger.warning("No bundled CJK font found, falling back to system default.")


def main():
    args = parse_arguments()

    # 1. 初始化日誌系統
    log_mgr = LoggerModule(log_dir=config.LOG_DIR, default_level=args.log_level)
    logger.info("=" * 70)
    logger.info(f" 啟動 {config.APP_TITLE}")
    logger.info(f" 軟體版本: {config.APP_VERSION}  |  規範: {config.SPEC_VERSION}")
    logger.info(f" 探測平台: {PlatformDetector.detect().value} ({PlatformDetector.get_model_name()})")
    logger.info(f" 總線模式: {args.bus}  |  輪詢頻率: {args.poll_rate} Hz")
    logger.info("=" * 70)

    # 2. 實例化 Host Switch Controller
    controller = HostSwitchSimulator()
    controller.initialize_bus(bus_type=args.bus, i2c_dev=args.i2c_dev)

    # 計算輪詢間隔 (秒) 若指定 --batch-test 則延後至測試完畢再啟動常規輪詢
    poll_interval = 1.0 / max(1.0, args.poll_rate)
    if not args.batch_test:
        controller.start_polling(interval_s=poll_interval)

    # 3. 處理離線截圖導出 (Offscreen Mode - 以 1920x1080 全螢幕比例輸出預覽)
    if args.export_preview:
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from PyQt5.QtWidgets import QApplication
        from gui.main_window import GISElsfpMainWindow

        app = QApplication(sys.argv)
        setup_application_fonts(app)
        win = GISElsfpMainWindow(controller)
        win.resize(1920, 1080)
        win.show()
        app.processEvents()

        # 擷取視窗畫面
        pixmap = win.grab()
        pixmap.save(args.export_preview)
        logger.info(f"[OK] Preview saved to: {args.export_preview}")

        controller.stop_polling()
        controller.bus.close()
        return 0

    # 4. 常規 GUI 互動模式（預設全螢幕啟動，可加 --windowed 改為視窗化）
    from PyQt5.QtWidgets import QApplication
    from gui.main_window import GISElsfpMainWindow

    app = QApplication(sys.argv)
    setup_application_fonts(app)
    win = GISElsfpMainWindow(controller)
    if args.windowed:
        win.show()
    else:
        win.showFullScreen()

    # 5. 自動化批次定量測試觸發 (若指定 --batch-test)
    if args.batch_test:
        from PyQt5.QtCore import QTimer
        logger.info(f"自動化批次測試觸發: {args.batch_test}，自動切換至 Tab 4 定量壓測工作站...")
        win.tabs.setCurrentWidget(win.tab_stress)

        def _on_batch_complete(results):
            logger.info("🏁 [Batch Test] 所有指定測試序列完畢，擷取 GUI 視窗畫面...")
            try:
                # 僅儲存至專案本身與已存在之 Report 目錄，避免在 Pi 4 等平台誤建開發機絕對路徑
                shot_paths = [
                    os.path.join(BASE_DIR, "elsfp_pyqt5_batch_test_white.png"),
                    "/tmp/elsfp_pyqt5_batch_test_white.png",
                ]
                parent_dir = os.path.abspath(os.path.join(BASE_DIR, ".."))
                if os.path.basename(parent_dir) == "Report" and os.path.isdir(parent_dir):
                    shot_paths.insert(0, os.path.join(parent_dir, "elsfp_pyqt5_batch_test_white.png"))
                elif os.path.isdir(os.path.join(parent_dir, "Report")):
                    shot_paths.insert(0, os.path.join(parent_dir, "Report", "elsfp_pyqt5_batch_test_white.png"))

                pix = win.grab()
                for sp in shot_paths:
                    try:
                        os.makedirs(os.path.dirname(os.path.abspath(sp)), exist_ok=True)
                        pix.save(sp)
                        logger.info(f"  [OK] 測試畫面截圖儲存至: {sp}")
                    except Exception:
                        pass
            except Exception as e:
                logger.warning(f"擷取視窗截圖失敗: {e}")

            if args.auto_exit:
                logger.info("[Batch Test] 指定 --auto-exit，將於 2 秒後安全退出...")
                QTimer.singleShot(2000, app.quit)

        win.tab_stress.set_batch_done_callback(_on_batch_complete)
        # 延遲 500ms 確保視窗完成繪製後啟動測試執行緒
        QTimer.singleShot(500, lambda: win.tab_stress.start_test(args.batch_test))

    logger.info("Tactical GUI Window launched successfully.")
    exit_code = app.exec_()

    # 清理資源
    controller.stop_polling()
    controller.bus.close()
    logger.info("Application shutdown cleanly.")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
