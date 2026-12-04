#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
/******************************************************************************
* Function : monitor_perf.py
* Arthur: Venom
* Purpose: 針對 i.MX93 上運行的 gis_elsfp_host_simulator 進行即時 CPU、記憶體與遙測穩定性採樣
* parameter: --pid, --phase, --interval -> log file output
* memo: 支援 3 小時 I2C 與 3 小時 I3C 長程壓測數據採集
**********************************************************************************/
"""

import sys
import os
import time
import argparse
import subprocess
from datetime import datetime

"""
/******************************************************************************
* Function : get_process_metrics
* Arthur: Venom
* Purpose: 採樣特定 PID 的 CPU 使用率、VIRT、RES 記憶體佔用與系統整體負載
* parameter: pid: int -> dict
* memo: 透過解析 Linux /proc/[pid]/stat 與 /proc/[pid]/status 取得低負載數據
**********************************************************************************/
"""
def get_process_metrics(pid: int) -> dict:
    metrics = {
        "cpu_pct": 0.0,
        "res_mb": 0.0,
        "virt_mb": 0.0,
        "threads": 0,
        "load_1m": 0.0,
        "free_ram_mb": 0.0
    }
    
    # 讀取 /proc/[pid]/status
    status_path = f"/proc/{pid}/status"
    if os.path.exists(status_path):
        with open(status_path, "r") as f:
            for line in f:
                if line.startswith("VmRSS:"):
                    metrics["res_mb"] = float(line.split()[1]) / 1024.0
                elif line.startswith("VmSize:"):
                    metrics["virt_mb"] = float(line.split()[1]) / 1024.0
                elif line.startswith("Threads:"):
                    metrics["threads"] = int(line.split()[1])
    
    # 讀取 loadavg
    if os.path.exists("/proc/loadavg"):
        with open("/proc/loadavg", "r") as f:
            parts = f.read().split()
            if len(parts) >= 1:
                metrics["load_1m"] = float(parts[0])

    if os.path.exists("/proc/meminfo"):
        with open("/proc/meminfo", "r") as f:
            for line in f:
                if line.startswith("MemAvailable:"):
                    metrics["free_ram_mb"] = float(line.split()[1]) / 1024.0
                    break

    # CPU 百分比採樣 (top 單次)
    try:
        out = subprocess.check_output(f"top -b -n 1 -p {pid} | tail -n 2", shell=True, text=True)
        for line in out.strip().split("\n"):
            parts = line.split()
            if len(parts) >= 9 and parts[0] == str(pid):
                metrics["cpu_pct"] = float(parts[8])
                break
    except Exception:
        pass

    return metrics


"""
/******************************************************************************
* Function : main
* Arthur: Venom
* Purpose: 效能監控常駐迴圈，依指定間隔將數據格式化寫入 CSV 與文字日誌
* parameter: None -> int
* memo: 支援每 30 秒自動記錄一行精準數據
**********************************************************************************/
"""
def main():
    parser = argparse.ArgumentParser(description="ELSFP Performance & Telemetry Monitor")
    parser.add_argument("--pid", type=int, required=True, help="Target process PID")
    parser.add_argument("--phase", type=str, default="I2C", choices=["I2C", "I3C"], help="Test Phase")
    parser.add_argument("--interval", type=int, default=30, help="Sampling interval in seconds")
    parser.add_argument("--csv", type=str, default="/tmp/elsfp_perf_log.csv", help="CSV output path")
    args = parser.parse_args()

    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Starting ELSFP Perf Monitor for PID {args.pid} (Phase: {args.phase}, Interval: {args.interval}s)")

    # 建立或附加 CSV
    write_header = not os.path.exists(args.csv) or os.path.getsize(args.csv) == 0
    with open(args.csv, "a") as f:
        if write_header:
            f.write("timestamp,phase,pid,cpu_pct,res_mb,virt_mb,threads,load_1m,free_ram_mb\n")

    while True:
        # 確認進程是否存在
        if not os.path.exists(f"/proc/{args.pid}"):
            print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Process {args.pid} terminated! Stopping monitor.")
            break

        m = get_process_metrics(args.pid)
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        log_line = (
            f"[{now_str}] [{args.phase}] PID {args.pid} | "
            f"CPU: {m['cpu_pct']:5.1f}% | RES: {m['res_mb']:6.1f}MB | VIRT: {m['virt_mb']:6.1f}MB | "
            f"Load: {m['load_1m']:4.2f} | Free RAM: {m['free_ram_mb']:6.1f}MB | Threads: {m['threads']}"
        )
        print(log_line, flush=True)

        with open(args.csv, "a") as f:
            f.write(f"{now_str},{args.phase},{args.pid},{m['cpu_pct']},{m['res_mb']:.2f},{m['virt_mb']:.2f},{m['threads']},{m['load_1m']},{m['free_ram_mb']:.2f}\n")
            f.flush()

        time.sleep(args.interval)

    return 0


if __name__ == "__main__":
    sys.exit(main())
