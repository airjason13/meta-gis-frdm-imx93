# -*- coding: utf-8 -*-
"""
/******************************************************************************
* File    : protocol/__init__.py
* Author  : Venom
* Purpose : Export CMIS 5.4 protocol definitions and CDB engine.
* memo    : Encapsulates standard optical transceiver memory map and CDB security.
**********************************************************************************/
"""

from .cmis_defs import (
    CMISReg, ModuleState, PAGE_LOWER, PAGE_00H_VENDOR,
    PAGE_01H_CAPS, PAGE_02H_CTRL, PAGE_10H_TELEM, PAGE_9FH_CDB
)
from .cmis_parser import CMISParser
from .cdb_engine import CDBEngine, CDBSecurityCommand

__all__ = [
    "CMISReg", "ModuleState", "PAGE_LOWER", "PAGE_00H_VENDOR",
    "PAGE_01H_CAPS", "PAGE_02H_CTRL", "PAGE_10H_TELEM", "PAGE_9FH_CDB",
    "CMISParser", "CDBEngine", "CDBSecurityCommand"
]
