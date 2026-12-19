# -*- coding: utf-8 -*-
"""
M2U Bridge (V2.1) - Maya to Unity Model Transfer Package.
"""

from __future__ import print_function

from .core import (
    CMD_SEND,
    CMD_UI,
    MENU_NAME,
    PLUGIN_VENDOR,
    PLUGIN_VERSION,
    UNITY_SUBFOLDER,
    WINDOW_NAME,
    collect_export_roots_from_selection,
    detect_open_unity_projects,
    focus_unity_window,
    get_icon_path,
    get_module_root,
    get_ui_pack_dir,
    norm_path,
    send_models_to_unity,
    set_module_root,
)
from .ui import M2UBridgeUI, close_ui, show_ui

__version__ = PLUGIN_VERSION

__all__ = [
    "PLUGIN_VENDOR",
    "PLUGIN_VERSION",
    "CMD_UI",
    "CMD_SEND",
    "MENU_NAME",
    "WINDOW_NAME",
    "UNITY_SUBFOLDER",
    "set_module_root",
    "get_module_root",
    "get_ui_pack_dir",
    "get_icon_path",
    "norm_path",
    "detect_open_unity_projects",
    "focus_unity_window",
    "collect_export_roots_from_selection",
    "send_models_to_unity",
    "M2UBridgeUI",
    "show_ui",
    "close_ui",
]
