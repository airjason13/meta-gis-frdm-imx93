#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
I3C Worker Thread for i.MX93 <-> STM32 Communication Testing
Performs randomized 200ms~2s test cycles via sysfs or high-fidelity simulation.
"""

import os
import time
import random
import re
from PyQt5.QtCore import QThread, pyqtSignal

# Candidate sysfs base paths on i.MX93
CANDIDATE_SYSFS_PATHS = [
    "/sys/kernel/i3c_tool",
    "/sys/bus/platform/devices/44330000.i3c-master",
    "/sys/devices/platform/soc@0/44000000.bus/44330000.i3c-master",
    "/sys/devices/platform/soc@0/44330000.i3c-master",
]

def find_i3c_sysfs_base():
    """Locate the active Silvaco I3C master sysfs interface directory"""
    for p in CANDIDATE_SYSFS_PATHS:
        if os.path.exists(p) and (
            os.path.exists(os.path.join(p, "read_regs")) or
            os.path.exists(os.path.join(p, "read_reg")) or
            os.path.exists(os.path.join(p, "trigger_daa"))
        ):
            return p
    return CANDIDATE_SYSFS_PATHS[0]

SYSFS_I3C_BASE = find_i3c_sysfs_base()
SYSFS_TRIGGER_DAA = os.path.join(SYSFS_I3C_BASE, "trigger_daa")


class I3CWorker(QThread):
    # Signals
    # cycle_num, interval_sec
    signal_cycle_started = pyqtSignal(int, float)
    # cycle_num, success, addr_str, reg_str, clk_mode, burst_len, tx_hex, rx_hex, latency_ms, interval_sec, error_msg
    signal_cycle_result = pyqtSignal(int, bool, str, str, str, int, str, str, float, float, str)
    # total, pass_count, fail_count, avg_latency_ms
    signal_stats_updated = pyqtSignal(int, int, int, float)
    # error_title, error_detail, dump_hex
    signal_angel_attack = pyqtSignal(str, str, str)
    # status text
    signal_status = pyqtSignal(str)

    def __init__(self, addr="0x09", reg="0x20", min_interval=0.2, max_interval=2.0,
                 min_len=1, max_len=8, clock_mode="3m", parent=None):
        super().__init__(parent)
        self.target_addr = addr
        self.target_reg = reg
        self.min_interval = min_interval
        self.max_interval = max_interval
        self.min_len = max(1, min(8, min_len))
        self.max_len = max(self.min_len, min(8, max_len))
        self.clock_mode = clock_mode # "3m", "2m", "1m", "dynamic"
        
        self._running = False
        self._inject_error_next = False
        
        # Statistics
        self.total_cycles = 0
        self.pass_cycles = 0
        self.fail_cycles = 0
        self.total_latency_ms = 0.0
        
        # Detect if running on real hardware
        self.sysfs_base = find_i3c_sysfs_base()
        self.is_i3c_tool = os.path.exists("/sys/kernel/i3c_tool/read_regs")
        if self.is_i3c_tool:
            self.sysfs_read_reg = "/sys/kernel/i3c_tool/read_regs"
            self.sysfs_write_reg = "/sys/kernel/i3c_tool/write_reg"
            self.sysfs_trigger_daa = "/sys/kernel/i3c_tool/trigger_daa"
            self.sysfs_set_speed = "/sys/kernel/i3c_tool/set_speed"
        else:
            self.sysfs_read_reg = os.path.join(self.sysfs_base, "read_reg")
            self.sysfs_write_reg = os.path.join(self.sysfs_base, "write_reg")
            self.sysfs_trigger_daa = os.path.join(self.sysfs_base, "trigger_daa")
            self.sysfs_set_speed = None
            
        self.has_hardware = os.path.exists(self.sysfs_read_reg) and os.path.exists(self.sysfs_write_reg)

    def set_target(self, addr, reg):
        self.target_addr = addr
        self.target_reg = reg

    def set_clock_mode(self, mode):
        """Set clock mode: '3m', '2m', '1m', 'fast', 'safe', or 'dynamic'"""
        self.clock_mode = mode
        if self.is_i3c_tool and self.sysfs_set_speed and os.path.exists(self.sysfs_set_speed):
            spd_map = {
                "3m": "3m",
                "2m": "2m",
                "1m": "1m",
                "fast": "3m",
                "safe": "1m",
                "dynamic": "3m",
            }
            target_spd = spd_map.get(mode, "3m")
            try:
                with open(self.sysfs_set_speed, "w") as f:
                    f.write(target_spd + "\n")
            except Exception:
                pass

    def set_burst_range(self, min_len, max_len):
        """Configure burst transfer length range (Strictly capped at 1 ~ 8 Bytes)"""
        self.min_len = max(1, min(8, min_len))
        self.max_len = max(self.min_len, min(8, max_len))

    def set_interval_range(self, min_sec, max_sec):
        self.min_interval = max(0.05, min_sec)
        self.max_interval = max(self.min_interval, max_sec)

    def start_testing(self):
        if not self.isRunning():
            self._running = True
            self.start()

    def stop_testing(self):
        self._running = False

    def inject_error(self):
        """Manually trigger an error/bit flip to test the 使徒來襲 (Angel Attack) mode"""
        self._inject_error_next = True

    def reset_stats(self):
        self.total_cycles = 0
        self.pass_cycles = 0
        self.fail_cycles = 0
        self.total_latency_ms = 0.0
        self.signal_stats_updated.emit(0, 0, 0, 0.0)

    def run(self):
        # Refresh hardware detection upon starting
        self.sysfs_base = find_i3c_sysfs_base()
        self.is_i3c_tool = os.path.exists("/sys/kernel/i3c_tool/read_regs")
        if self.is_i3c_tool:
            self.sysfs_read_reg = "/sys/kernel/i3c_tool/read_regs"
            self.sysfs_write_reg = "/sys/kernel/i3c_tool/write_reg"
            self.sysfs_trigger_daa = "/sys/kernel/i3c_tool/trigger_daa"
            self.sysfs_set_speed = "/sys/kernel/i3c_tool/set_speed"
        else:
            self.sysfs_read_reg = os.path.join(self.sysfs_base, "read_reg")
            self.sysfs_write_reg = os.path.join(self.sysfs_base, "write_reg")
            self.sysfs_trigger_daa = os.path.join(self.sysfs_base, "trigger_daa")
            self.sysfs_set_speed = None
            
        self.has_hardware = os.path.exists(self.sysfs_read_reg) and os.path.exists(self.sysfs_write_reg)
        
        mode_label = "I3C_TOOL (/sys/kernel/i3c_tool)" if self.is_i3c_tool else ("IMX93_SYSFS" if self.has_hardware else "SIMULATION")
        self.signal_status.emit(f"TACTICAL LINK ACTIVE // HARDWARE: {mode_label}")
        
        while self._running:
            # 1. Randomized jitter delay: 200ms ~ 2000ms
            interval = random.uniform(self.min_interval, self.max_interval)
            self.total_cycles += 1
            cycle_idx = self.total_cycles
            
            self.signal_cycle_started.emit(cycle_idx, interval)
            
            # Wait for the randomized interval
            sleep_chunks = int(interval / 0.05)
            for _ in range(sleep_chunks):
                if not self._running:
                    break
                time.sleep(0.05)
            if not self._running:
                break

            # 2. Dynamic Clock Mode Determination
            if self.clock_mode == "dynamic":
                clk_mode = random.choice(["1m", "2m", "3m"])
                if self.is_i3c_tool and self.sysfs_set_speed and os.path.exists(self.sysfs_set_speed):
                    try:
                        with open(self.sysfs_set_speed, "w") as f:
                            f.write(clk_mode + "\n")
                    except Exception:
                        pass
            else:
                clk_mode = self.clock_mode
                if self.is_i3c_tool and self.sysfs_set_speed and os.path.exists(self.sysfs_set_speed):
                    spd_map = {"fast": "3m", "safe": "1m", "3m": "3m", "2m": "2m", "1m": "1m"}
                    real_spd = spd_map.get(clk_mode, "3m")
                    try:
                        with open(self.sysfs_set_speed, "w") as f:
                            f.write(real_spd + "\n")
                    except Exception:
                        pass

            # 3. Randomized Burst Length: 1 ~ 16 Bytes
            burst_len = random.randint(self.min_len, self.max_len)
            tx_bytes = [random.randint(0x00, 0xFF) for _ in range(burst_len)]
            tx_hex = " ".join(f"{b:02X}" for b in tx_bytes)
            
            t_start = time.perf_counter()
            success = False
            rx_hex = ""
            err_msg = ""
            
            # Check if error injection requested
            force_error = self._inject_error_next
            self._inject_error_next = False
            
            if self.has_hardware and not force_error:
                success, rx_hex, err_msg = self._hardware_xfer(
                    self.target_addr, self.target_reg, tx_bytes, burst_len, clk_mode
                )
            else:
                # Simulated Hardware Access (or forced error injection)
                sim_lat = random.uniform(0.0005, 0.0015) if clk_mode in ("3m", "fast") else random.uniform(0.002, 0.005)
                time.sleep(sim_lat)
                if force_error:
                    if random.choice([True, False]):
                        success = False
                        err_msg = "PATTERN BLOOD ORANGE: I3C TARGET NACK / TIMEOUT (-110)"
                        rx_hex = " ".join("FF" for _ in range(burst_len)) + " [NACK]"
                    else:
                        success = True
                        corrupted = list(tx_bytes)
                        corrupted[0] = corrupted[0] ^ 0x01
                        rx_hex = " ".join(f"{b:02X}" for b in corrupted)
                else:
                    success = True
                    rx_hex = tx_hex

            # 4. Strict Bit Flip Verification
            if success and tx_hex != rx_hex:
                success = False
                err_msg = f"DATA INTEGRITY MISMATCH // BIT FLIP DETECTED (TX: {tx_hex} != RX: {rx_hex})"
            
            t_end = time.perf_counter()
            latency_ms = (t_end - t_start) * 1000.0
            
            # Update stats
            if success:
                self.pass_cycles += 1
                self.total_latency_ms += latency_ms
            else:
                self.fail_cycles += 1
            
            avg_latency = self.total_latency_ms / max(1, self.pass_cycles)
            
            # Emit results
            self.signal_cycle_result.emit(
                cycle_idx, success, self.target_addr, self.target_reg,
                clk_mode, burst_len, tx_hex, rx_hex, latency_ms, interval, err_msg
            )
            self.signal_stats_updated.emit(
                self.total_cycles, self.pass_cycles, self.fail_cycles, avg_latency
            )
            
            # If failed, trigger the Angel Attack Emergency Mode!
            if not success:
                self.signal_angel_attack.emit(
                    "使徒襲來 // A.T. FIELD BREACH",
                    err_msg if err_msg else "I3C TARGET COMMUNICATION FAILED",
                    f"ADDR: {self.target_addr} REG: {self.target_reg} [{clk_mode.upper()} / {burst_len}B]\nTX: {tx_hex}\nRX: {rx_hex}"
                )
                
        self.signal_status.emit("TACTICAL LINK STANDBY // TEST HALTED")

    def _hardware_xfer(self, addr_str, reg_str, tx_bytes, burst_len, clk_mode):
        """Execute real physical I3C Write and Read on i.MX93 sysfs nodes"""
        if self.is_i3c_tool:
            return self._hardware_xfer_i3c_tool(addr_str, reg_str, tx_bytes, burst_len, clk_mode)
        else:
            return self._hardware_xfer_legacy(addr_str, reg_str, tx_bytes, burst_len, clk_mode)

    def _hardware_xfer_i3c_tool(self, addr_str, reg_str, tx_bytes, burst_len, clk_mode):
        try:
            base_reg = int(reg_str, 16)
            
            # 1. Write Phase: write tx_bytes to reg_str .. reg_str + burst_len - 1
            for i, b in enumerate(tx_bytes):
                curr_reg = (base_reg + i) & 0xFF
                with open(self.sysfs_write_reg, "w") as f:
                    f.write(f"0x{curr_reg:02X} 0x{b:02X}\n")
            
            # Settle delay
            time.sleep(0.001)
            
            # 2. Read Phase: request burst_len bytes from reg_str
            with open(self.sysfs_read_reg, "w") as f:
                f.write(f"0x{base_reg:02X} {burst_len}\n")
                
            # 3. Read back result
            with open(self.sysfs_read_reg, "r") as f:
                content = f.read()
                
            if "Error" in content or "failed" in content or "not bound" in content:
                return False, "ERR [NACK]", f"I3C transfer failed: {content.strip()}"
                
            # Parse format:
            # STM32 Reg 0x20..0x23 (4 bytes):
            #   HEX  : 55 AA 12 34 
            #   ASCII: U...
            match = re.search(r"HEX\s*:\s*([0-9a-fA-F ]+)", content)
            if match:
                raw_hex = match.group(1).strip().split()
                if len(raw_hex) >= burst_len:
                    rx_bytes = [int(x, 16) for x in raw_hex[:burst_len]]
                    rx_hex = " ".join(f"{b:02X}" for b in rx_bytes)
                    tx_hex = " ".join(f"{b:02X}" for b in tx_bytes)
                    if tx_hex == rx_hex:
                        return True, rx_hex, ""
                    else:
                        return False, rx_hex, f"BIT FLIP DETECTED: TX({tx_hex}) != RX({rx_hex})"
                        
            return False, "ERR [PARSE]", f"Failed to parse read response: {content[:40]}"
        except Exception as e:
            return False, "ERR [EXC]", str(e)

    def _hardware_xfer_legacy(self, addr_str, reg_str, tx_bytes, burst_len, clk_mode):
        try:
            write_payload = f"{addr_str} {reg_str} " + " ".join(f"0x{b:02x}" for b in tx_bytes)
            with open(self.sysfs_write_reg, "w") as f:
                f.write(write_payload + "\n")
            time.sleep(0.001)
            read_cmd = f"{addr_str} {reg_str} {burst_len} {clk_mode}"
            with open(self.sysfs_read_reg, "w") as f:
                f.write(read_cmd + "\n")
            with open(self.sysfs_read_reg, "r") as f:
                content = f.read()
            match = re.search(r"Data:\s*(.+)", content)
            if match:
                bytes_list = re.findall(r"(?:0x)?([0-9a-fA-F]{1,2})", match.group(1))
                if bytes_list:
                    rx_hex = " ".join(b.zfill(2).upper() for b in bytes_list)
                    return True, rx_hex, ""
            return False, "ERR", f"Legacy read error: {content[:40]}"
        except Exception as e:
            return False, "ERR", str(e)
