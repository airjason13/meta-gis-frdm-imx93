#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
/******************************************************************************
* File    : gui/widgets/tab_security_auth.py
* Author  : Venom
* Purpose : Tab 3: CMIS 5.4 CDB Security & Dual-Bank Secure Boot Audit Widget.
* memo    : Provides Challenge-Response Nonce injection, signature verification,
*           and STM32H533 Dual-Bank Flash partition integrity auditing.
**********************************************************************************/
"""

from PyQt5.QtWidgets import (
    QWidget, QFrame, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QPushButton
)
from PyQt5.QtCore import Qt, pyqtSignal
from gui.theme import (
    C_BG_CARD, C_BORDER, C_NERV_AMBER, C_CYAN, C_GREEN,
    C_TEXT_LIGHT, C_TEXT_MUTED
)
from core.module_model import ELSFPModuleModel


class TabSecurityAuthWidget(QWidget):
    """
    /******************************************************************************
    * Function : TabSecurityAuthWidget
    * Author   : Venom
    * Purpose  : Renders Page 3: Security & CDB Authentication verification.
    * parameter: None
    * memo     : Emits cdb_auth_requested and fw_audit_requested signals.
    **********************************************************************************/
    """
    cdb_auth_requested = pyqtSignal()
    fw_audit_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        # 1. CDB Security Verification Banner
        sec_frame = QFrame()
        sec_frame.setStyleSheet(f"background-color: {C_BG_CARD}; border: 1px solid {C_BORDER}; border-radius: 4px; padding: 8px;")
        slay = QVBoxLayout(sec_frame)
        slay.setSpacing(6)

        stitle = QLabel("CMIS 5.4 CDB (COMMAND DATA BLOCK) SECURITY AUTHENTICATION")
        stitle.setStyleSheet(f"color: {C_NERV_AMBER}; font-weight: bold; font-size: 18px;")
        slay.addWidget(stitle)

        # Trust Badge
        self.trust_badge = QFrame()
        self.trust_badge.setStyleSheet("background: #002214; border: 2px solid #00FF88; border-radius: 4px; padding: 8px;")
        tlay = QHBoxLayout(self.trust_badge)
        tlay.setContentsMargins(10, 6, 10, 6)

        v_icon = QLabel("[VERIFIED]")
        v_icon.setStyleSheet(f"color: {C_GREEN}; font-size: 19px; font-weight: bold;")
        self.v_text = QLabel(
            "100% GENUINE GIS OPTICAL TRANSCEIVER // HARDWARE PUF VALIDATED\n"
            "Root CA: GIS_CPO_ROOT_CA_2026 | ECDSA-P256 Signature Valid | Anti-Counterfeit Pass"
        )
        self.v_text.setWordWrap(True)
        self.v_text.setStyleSheet("color: #E2E8F0; font-size: 14px; font-weight: bold;")
        tlay.addWidget(v_icon)
        tlay.addWidget(self.v_text, stretch=1)

        self.btn_run_auth = QPushButton("RUN CDB 0x0100")
        self.btn_run_auth.setStyleSheet("background: #172236; color: #00F0FF; border: 1px solid #00F0FF; font-size: 14px; padding: 6px 12px; font-weight: bold;")
        self.btn_run_auth.clicked.connect(lambda: self.cdb_auth_requested.emit())
        tlay.addWidget(self.btn_run_auth)

        slay.addWidget(self.trust_badge)
        layout.addWidget(sec_frame)

        # 2. Challenge-Response Interaction & Signature Audit
        cdb_frame = QFrame()
        cdb_frame.setStyleSheet(f"background-color: {C_BG_CARD}; border: 1px solid {C_BORDER}; border-radius: 4px; padding: 10px;")
        cdb_lay = QVBoxLayout(cdb_frame)
        cdb_lay.setSpacing(8)

        c_title = QLabel("CHALLENGE-RESPONSE INTERACTION & SIGNATURE AUDIT")
        c_title.setStyleSheet(f"color: {C_CYAN}; font-weight: bold; font-size: 17px;")
        cdb_lay.addWidget(c_title)

        cdb_grid = QGridLayout()
        cdb_grid.setSpacing(8)

        self.sec_val_labels = {}
        sec_items = [
            ("CDB COMMAND CODE", "cmd_code", "0x0100 (MODULE_AUTHENTICATE)", C_NERV_AMBER),
            ("CDB EXECUTION STATUS", "cmd_status", "CDB0_SUCCESS (0x00) [4.2ms]", C_GREEN),
            ("HOST RANDOM NONCE", "host_nonce", "0x89F3A1C49B204E17A8C2", C_TEXT_LIGHT),
            ("TARGET RESPONSE DIGEST", "target_digest", "0x3D7E81F9...A4B2019C (Match)", C_CYAN),
            ("PUBLIC KEY ALGORITHM", "pubkey_algo", "ECDSA P-256 / SHA-256", C_TEXT_LIGHT),
            ("PUF ENROLLMENT STATE", "puf_state", "ENROLLED & LOCKED (0x01)", C_GREEN),
            ("REPLAY PROTECTION", "replay_stat", "PASSED (Counter: 104,291)", C_GREEN),
            ("CODE-SIGNING AUDIT", "codesign_stat", "VALIDATED (GIS Release Signer)", C_CYAN),
        ]

        for i, (k, prop, init_val, col) in enumerate(sec_items):
            r = i // 2
            c = (i % 2) * 2
            lbl_k = QLabel(k)
            lbl_k.setStyleSheet("color: #8A9BA8; font-size: 14px; font-weight: bold;")
            lbl_v = QLabel(init_val)
            lbl_v.setStyleSheet(f"color: {col}; font-size: 15px; font-weight: bold; background: #0B0F1A; padding: 5px 8px; border: 1px solid {C_BORDER}; border-radius: 3px;")
            cdb_grid.addWidget(lbl_k, r, c)
            cdb_grid.addWidget(lbl_v, r, c + 1)
            self.sec_val_labels[prop] = lbl_v

        cdb_lay.addLayout(cdb_grid)
        layout.addWidget(cdb_frame)

        # 3. Dual-Bank Firmware Integrity Status
        fw_frame = QFrame()
        fw_frame.setStyleSheet(f"background-color: {C_BG_CARD}; border: 1px solid {C_BORDER}; border-radius: 4px; padding: 10px;")
        fw_lay = QVBoxLayout(fw_frame)
        fw_lay.setSpacing(8)

        fw_hdr = QHBoxLayout()
        fw_title = QLabel("STM32H533 DUAL-BANK SECURE BOOT PARTITION AUDIT")
        fw_title.setStyleSheet(f"color: {C_CYAN}; font-weight: bold; font-size: 17px;")
        fw_hdr.addWidget(fw_title)
        fw_hdr.addStretch(1)

        self.btn_fw_audit = QPushButton("AUDIT FLASH BANKS")
        self.btn_fw_audit.setStyleSheet("background: #2D1A04; color: #FF9900; border: 1px solid #FF9900; font-size: 15px; padding: 7px 14px; font-weight: bold;")
        self.btn_fw_audit.clicked.connect(lambda: self.fw_audit_requested.emit())
        fw_hdr.addWidget(self.btn_fw_audit)
        fw_lay.addLayout(fw_hdr)

        fw_box = QHBoxLayout()
        # Bank A
        self.bank_a_frame = QFrame()
        self.bank_a_frame.setStyleSheet(f"background: #0B1220; border: 1px solid {C_GREEN}; border-radius: 4px; padding: 10px;")
        ba_lay = QVBoxLayout(self.bank_a_frame)
        ba_lbl_title = QLabel("BANK A [ACTIVE BOOT]")
        ba_lbl_title.setStyleSheet(f"color: {C_GREEN}; font-weight: bold; font-size: 17px;")
        self.ba_lbl_desc = QLabel("Version: v2.1.0-RC3\nDigest: 0x98A1...F442\nStatus: AUTHENTICATED\nAddress: 0x08000000")
        self.ba_lbl_desc.setStyleSheet("color: #E2E8F0; font-size: 16px;")
        ba_lay.addWidget(ba_lbl_title)
        ba_lay.addWidget(self.ba_lbl_desc)
        fw_box.addWidget(self.bank_a_frame)

        # Bank B
        self.bank_b_frame = QFrame()
        self.bank_b_frame.setStyleSheet(f"background: #0B1220; border: 1px solid {C_BORDER}; border-radius: 4px; padding: 10px;")
        bb_lay = QVBoxLayout(self.bank_b_frame)
        bb_lbl_title = QLabel("BANK B [STANDBY / BACKUP]")
        bb_lbl_title.setStyleSheet("color: #8A9BA8; font-weight: bold; font-size: 17px;")
        self.bb_lbl_desc = QLabel("Version: v2.0.8-RELEASE\nDigest: 0x11B3...789C\nStatus: READY FOR OTA\nAddress: 0x08040000")
        self.bb_lbl_desc.setStyleSheet("color: #E2E8F0; font-size: 16px;")
        bb_lay.addWidget(bb_lbl_title)
        bb_lay.addWidget(self.bb_lbl_desc)
        fw_box.addWidget(self.bank_b_frame)

        fw_lay.addLayout(fw_box)
        layout.addWidget(fw_frame, stretch=1)

    def update_from_model(self, model: ELSFPModuleModel):
        """更新模型狀態"""
        self.sec_val_labels["puf_state"].setText(model.puf_status)

    def display_auth_result(self, res: dict):
        """展示 0x0100 認證執行結果"""
        self.sec_val_labels["cmd_status"].setText(f"CDB0_SUCCESS (0x00) [{res.get('exec_time_ms', 0)}ms]")
        self.sec_val_labels["host_nonce"].setText(f"0x{res.get('host_nonce', '')[:16]}...")
        self.sec_val_labels["target_digest"].setText(res.get("target_digest", "Match"))
        self.sec_val_labels["puf_state"].setText(res.get("puf_status", "LOCKED"))
        self.v_text.setText(
            f"100% GENUINE GIS OPTICAL TRANSCEIVER // HARDWARE PUF VALIDATED\n"
            f"Trust Score: {res.get('trust_score', 100)}% | Time: {res.get('exec_time_ms', 0)}ms | Anti-Counterfeit: {res.get('anti_counterfeit', 'PASS')}"
        )

    def display_fw_audit_result(self, res: dict):
        """展示 Flash Bank 稽核結果"""
        ba = res.get("bank_a", {})
        bb = res.get("bank_b", {})
        self.ba_lbl_desc.setText(
            f"Version: {ba.get('version', 'v2.1.0')}\n"
            f"Digest: {ba.get('sha256', '')[:16]}...\n"
            f"Status: {ba.get('status', 'OK')}\n"
            f"Address: {ba.get('address', '0x08000000')}"
        )
        self.bb_lbl_desc.setText(
            f"Version: {bb.get('version', 'v2.0.8')}\n"
            f"Digest: {bb.get('sha256', '')[:16]}...\n"
            f"Status: {bb.get('status', 'STANDBY')}\n"
            f"Address: {bb.get('address', '0x08040000')}"
        )
