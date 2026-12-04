#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
/******************************************************************************
* File    : common/file_io.py
* Author  : Venom
* Purpose : Reusable File I/O module for atomic JSON configurations,
*           CMIS memory dump files (.bin / .hex), and CSV telemetry logging.
* memo    : Ensures safe atomic writes (temp file + rename) to avoid corruption.
**********************************************************************************/
"""

import os
import json
import csv
import time
from datetime import datetime
from typing import Dict, Any, List, Optional


class FileIOModule:
    """
    /******************************************************************************
    * Function : FileIOModule
    * Author   : Venom
    * Purpose  : Provides robust file read/write operations with error handling.
    * parameter: None
    * memo     : Standard utility class across all layers.
    **********************************************************************************/
    """

    @staticmethod
    def load_json(filepath: str, default: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """安全載入 JSON 檔案"""
        if not os.path.exists(filepath):
            return default if default is not None else {}
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"[FileIO Error] Failed to read JSON from {filepath}: {e}")
            return default if default is not None else {}

    @staticmethod
    def save_json(filepath: str, data: Dict[str, Any], indent: int = 2) -> bool:
        """以原子方式安全寫入 JSON 檔案"""
        try:
            os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
            tmp_path = f"{filepath}.tmp_{int(time.time()*1000)}"
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=indent, ensure_ascii=False)
            os.replace(tmp_path, filepath)
            return True
        except Exception as e:
            print(f"[FileIO Error] Failed to write JSON to {filepath}: {e}")
            if os.path.exists(tmp_path):
                try: os.remove(tmp_path)
                except OSError: pass
            return False

    @staticmethod
    def export_memory_dump(filepath: str, memory_map: Dict[int, bytearray]) -> bool:
        """
        匯出 CMIS 分頁記憶體 Dump 為標準格式
        memory_map: {page_id: bytearray(128)}
        """
        try:
            os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(f"# GIS ELSFP CMIS 5.4 MEMORY DUMP\n")
                f.write(f"# Timestamp: {datetime.now().isoformat()}\n\n")
                for page_id, data in sorted(memory_map.items()):
                    p_name = f"Page_{page_id:02X}h" if page_id >= 0 else "LowerPage"
                    f.write(f"[{p_name}]\n")
                    for row in range(0, len(data), 16):
                        chunk = data[row:row+16]
                        hex_str = " ".join(f"{b:02X}" for b in chunk)
                        ascii_str = "".join(chr(b) if 32 <= b <= 126 else "." for b in chunk)
                        f.write(f"0x{row:02X}: {hex_str:<48} | {ascii_str}\n")
                    f.write("\n")
            return True
        except Exception as e:
            print(f"[FileIO Error] Failed to export memory dump to {filepath}: {e}")
            return False

    @staticmethod
    def append_telemetry_csv(filepath: str, headers: List[str], row_data: List[Any]) -> bool:
        """附加寫入單行遙測指標至 CSV 檔案"""
        try:
            file_exists = os.path.exists(filepath)
            os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
            with open(filepath, "a", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                if not file_exists:
                    writer.writerow(["Timestamp"] + headers)
                ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
                writer.writerow([ts] + row_data)
            return True
        except Exception as e:
            print(f"[FileIO Error] Failed to append telemetry CSV: {e}")
            return False
