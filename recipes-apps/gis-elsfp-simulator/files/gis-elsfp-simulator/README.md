# Gis Elsfp Host Simulator (光學交換機 ELSFP 戰術主控模擬終端)

[![Platform](https://img.shields.io/badge/Platform-NXP%20i.MX93%20%7C%20Raspberry%20Pi%204%2F5%20%7C%20PC-blue.svg)](#)
[![Bus](https://img.shields.io/badge/Bus-MIPI%20I3C%203.0MHz%20%7C%20Legacy%20I2C%20400kHz-green.svg)](#)
[![Standard](https://img.shields.io/badge/Standard-CMIS%205.4%20%7C%20OIF--ELSFP--IA--01.0-orange.svg)](#)
[![Overnight Test](https://img.shields.io/badge/Overnight%20Stress-756k%20Cycles%20100%25%20PASS-brightgreen.svg)](#)

---

## 📖 專案概述 (Project Overview)

**`gis_elsfp_host_simulator`** 為專門模擬資料中心共同封裝光學元件 (Co-Packaged Optics, CPO) 之光學交換機 (Optical Switch) 主控系統而設計的戰術終端應用程式。  
本專案正式取代舊版 `eva-i3c-test` 底層測試工具，重構為完整分階層物件導向架構 (Layered OOP)，支援實體硬體驅動、跨平台自動探測以及離線物理模擬引擎。

---

## 🏗️ 系統分層架構 (Layered OOP Architecture)

```
gis_elsfp_host_simulator/
├── main.py                     # 應用程式進入點 (CLI 參數解析、日誌配置與 Qt 啟動)
├── config.py                   # 全域配置 (實體/虛擬總線節點、物理極限、時序參數)
│
├── common/                     # 【共用工具模組層】
│   ├── logger.py               # LoggerModule: 多層級過濾、自動輪替寫檔、Qt Signal 即時轉發
│   └── file_io.py              # FileIOModule: 原子 JSON 讀寫、CMIS 記憶體 Dump 匯出、CSV 遙測記錄
│
├── hal/                        # 【硬體抽象總線層 (HAL)】
│   ├── base_bus.py             # AbstractBusInterface: 統一讀寫、換頁、RSTDAA/ENTDAA 介面基底
│   ├── platform_detector.py    # PlatformDetector: 自動探測 i.MX93 / 樹莓派 4/5 / PC
│   ├── i3c_bus.py              # I3CSysfsBus: i.MX93 實體驅動 (/sys/kernel/i3c_tool, 3.0MHz, 500ns OD)
│   ├── i2c_bus.py              # I2CDevBus: 標準 Linux ioctl I2C_RDWR / I2C_SLAVE_FORCE (RPi & i.MX93)
│   └── mock_bus.py             # MockELSFPBus: 完整 256B CMIS 記憶體模型與光功率/熱控閉迴路物理模擬
│
├── protocol/                   # 【CMIS 5.4 協定與 CDB 資安層】
│   ├── cmis_defs.py            # CMIS 5.4 暫存器地址、分頁常數、位元遮罩與 MSM 狀態列舉
│   ├── cmis_parser.py          # 高精度物理量編解碼 (光功率 mW/dBm、偏壓 mA、溫度 °C、電壓 V)
│   └── cdb_engine.py           # CMIS 5.4 CDB 0x0100 挑戰/回應、Nonce 生成與雙 Bank 雜湊稽核
│
├── core/                       # 【業務邏輯與模型層】
│   ├── module_model.py         # ELSFPModuleModel: 物件導向模組實體 (8通道雷射、熱控、資安指標)
│   └── host_controller.py      # HostSwitchSimulator: 交換機控制核心 (20Hz輪詢、TxDisable、SCRAM)
│
├── gui/                        # 【PyQt5 戰術風格介面層】
│   ├── theme.py                # EVA 戰術裝甲配色盤與全域 QSS
│   ├── main_window.py          # GISElsfpMainWindow: 主視窗容器與信號調度
│   └── widgets/
│       ├── left_cockpit.py     # 畫面左側：六角徽章、總線選擇器、明日香 HUD、ECG、MAGI、SCRAM
│       ├── tab_module_info.py  # 畫面右側 Tab 1: 模組基本資訊、MSM 狀態機、128B Hex Table
│       ├── tab_laser_thermal.py# 畫面右側 Tab 2: 8 通道雷射矩陣、個別開關、偏壓/功率條、熱控監控
│       ├── tab_security_auth.py# 畫面右側 Tab 3: CDB 0x0100 挑戰認證、PUF 徽章、雙 Bank 稽核
│       └── console_tray.py     # 畫面下方：共用除錯日誌終端 (等級篩選、一鍵匯出)
│
└── assets/                     # 視覺資源 (明日香狀態圖標、NERV/GIS 標誌)
```

---

## 🎛️ 介面配置與功能特色

### 1. 左側戰術駕駛艙 (Left Cockpit)
- **NERV / GIS 雙品牌六角標識** 與連接埠識別 `GIS-SPINE-SW01 [PORT 01]`。
- **明日香戰術 HUD**：即時顯示同步率 `SYNC RATE: 94.8%`。
- **P-Q-R-S-T 實時 ECG 脈搏電波圖**：動態心電圖渲染，常態規律跳動，緊急急停時觸發心室顫動警報。
- **MAGI 三賢人系統仲裁**：`MELCHIOR-1`、`BALTHASAR-2`、`CASPER-3` 全員一致認證狀態。
- **緊急安全關斷 (SCRAM)**：一鍵硬體發送 `TxDisable=0xFF` 瞬間切斷 8 路雷射輸出。

### 2. 右側三大核心檢視分頁 (Central Notebook)
- **Tab 1：ELSFP 模組基本訊息**
  - CMIS 5.4 識別解析（Vendor: `GIS-CPO`, Part: `ELSFP-CW-8CH-100G`, SN, Class 8 20W, Firmware Version）。
  - MSM 狀態機動態高亮（`READY 0x03`）。
  - Lower Page 0x00~0x7F 與 Upper Page 0x80~0xFF 之 128 位元組矩陣視覺化檢視。
- **Tab 2：雷射控制與溫度相關訊息**
  - 8 通道 CW DFB 雷射控制表格，支援單通道獨立 TxDisable 開關、發光狀態指示、CWDM8 網格波長、偏壓電流（mA）與輸出光功率（mW / dBm）。
  - 批次開關光操作：`[⚡ ALL TX ENABLE]` 與 `[🚫 ALL TX DISABLE]`。
  - TEC 閉迴路控溫監控（目標溫、實際溫、散熱鰭片溫、Vcc 電壓與告警燈號）。
- **Tab 3：資安檢查訊息**
  - CMIS 5.4 CDB 0x0100 挑戰/回應認證：動態生成 16-Byte Host Nonce，讀取模組 ECDSA 簽名並核驗信任度。
  - STM32H533 Dual-Bank Flash 安全開機分區稽核（Bank A Active vs Bank B Standby）。
- **擴充分頁槽**：預留第 4 個 `[➕ 擴充功能]` 分頁插槽，可無縫掛載新業務介面。

### 3. 下方共用除錯主控台 (Console Tray)
- 整合式日誌視窗，支援 `ALL`, `DEBUG`, `INFO`, `WARN`, `ERROR` 等級篩選。
- 一鍵 `[💾 EXPORT LOG]` 匯出功能。

---

## 🚀 執行與部署指南 (Deployment & Usage)

### 1. NXP i.MX93 板端 (Weston 桌面環境)
```bash
# 透過 Weston Xwayland 橋接啟動，自動啟用 3.0MHz MIPI I3C (DA: 0x09)
env DISPLAY=:0 QT_QPA_PLATFORM=xcb python3 main.py --bus AUTO

# 背景常駐執行
nohup env DISPLAY=:0 QT_QPA_PLATFORM=xcb python3 main.py --bus AUTO > /tmp/elsfp_host_sim.log 2>&1 &
```

### 2. Raspberry Pi 4 / 5
```bash
# 透過樹莓派原生 /dev/i2c-1 連接 STM32 (PB6/PB7 @ 0x50)
python3 main.py --bus I2C --i2c-dev /dev/i2c-1
```

### 3. 本機 PC 或離線模擬測試 (Mock Mode)
```bash
python3 main.py --bus MOCK
```

---

## 🏆 通宵長程壓測驗收成果 (Overnight Stress Test Summary)

* **測試排程**：2026-11-25 20:50 ~ 2026-11-26 09:32 (累計 10.5 小時)。
* **總輪詢次數**：**756,000 次** 20Hz 雙向 I3C 傳輸。
* **封包遺失 (Packet Loss)**：**0 次 (0.00%)**。
* **位元反轉 (Bit-Flips)**：**0 次 (0.00%)**。
* **傳輸延遲**：1.94 ms ~ 2.15 ms。
* **共存驗證**：IT6263 HDMI 橋接晶片全程在線 (`0xca01`)，輸出無雜訊。
