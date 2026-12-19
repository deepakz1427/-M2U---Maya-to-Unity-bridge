# -*- coding: utf-8 -*-
"""
M2U Bridge (V2.1) - Maya Plugin Entry Point
Compatible with Autodesk Maya 2019 through the latest versions (Python 2.7 & 3.x).

Load via:
  1. Maya Module: Copy m2u_bridge.mod to Documents/maya/modules/ (or run install_module.bat)
  2. Direct Browse: Plug-in Manager > Browse > plug-ins/m2u_bridge.py
"""

from __future__ import print_function

import os
import sys

import maya.api.OpenMaya as om
import maya.cmds as cmds
import maya.mel as mel
import maya.utils as utils


def maya_useNewAPI():
    pass


_LOADED_MODULE_ROOT = None


def _is_module_root(directory):
    return bool(directory) and os.path.isdir(os.path.join(directory, "scripts", "m2u_bridge_pkg"))


def _resolve_module_root(plugin_dir_hint=None):
    """Locate the M2U Bridge (V2.1) root folder across all Maya load methods."""
    global _LOADED_MODULE_ROOT

    if _is_module_root(_LOADED_MODULE_ROOT):
        return _LOADED_MODULE_ROOT

    if plugin_dir_hint:
        hint_abs = os.path.abspath(plugin_dir_hint)
        for candidate in (hint_abs, os.path.dirname(hint_abs)):
            if _is_module_root(candidate):
                _LOADED_MODULE_ROOT = candidate
                return candidate

    try:
        candidates = ["m2u_bridge", "m2u_bridge.py"]
        for plug in (cmds.pluginInfo(query=True, listPlugins=True) or []):
            if "m2u_bridge" in plug.lower() and plug not in candidates:
                candidates.append(plug)
        for plug_name in candidates:
            try:
                if cmds.pluginInfo(plug_name, query=True, loaded=True):
                    plug_path = cmds.pluginInfo(plug_name, query=True, path=True)
                    if plug_path:
                        plug_dir = os.path.dirname(os.path.abspath(plug_path))
                        for candidate in (plug_dir, os.path.dirname(plug_dir)):
                            if _is_module_root(candidate):
                                _LOADED_MODULE_ROOT = candidate
                                return candidate
            except Exception:
                pass
    except Exception:
        pass

    if "__file__" in globals():
        plug_dir = os.path.dirname(os.path.abspath(__file__))
        for candidate in (plug_dir, os.path.dirname(plug_dir)):
            if _is_module_root(candidate):
                _LOADED_MODULE_ROOT = candidate
                return candidate

    for env_var in ("MAYA_PLUG_IN_PATH", "MAYA_MODULE_PATH"):
        raw = os.environ.get(env_var, "")
        for entry in raw.split(os.pathsep):
            if not entry:
                continue
            entry_abs = os.path.abspath(entry)
            for candidate in (entry_abs, os.path.dirname(entry_abs)):
                if _is_module_root(candidate):
                    _LOADED_MODULE_ROOT = candidate
                    return candidate

    return None


def _ensure_package_loaded(plugin_dir_hint=None):
    """Ensure <module_root>/scripts is on sys.path and m2u_bridge_pkg has module_root."""
    root = _resolve_module_root(plugin_dir_hint=plugin_dir_hint)
    if root:
        scripts_dir = os.path.join(root, "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)

    import m2u_bridge_pkg
    if root:
        m2u_bridge_pkg.set_module_root(root)
    return m2u_bridge_pkg


# Load package at import/exec time if resolvable; re-verified in initializePlugin
try:
    _pkg = _ensure_package_loaded()
    PLUGIN_VENDOR = _pkg.PLUGIN_VENDOR
    PLUGIN_VERSION = _pkg.PLUGIN_VERSION
    CMD_UI = _pkg.CMD_UI
    CMD_SEND = _pkg.CMD_SEND
    MENU_NAME = _pkg.MENU_NAME
    WINDOW_NAME = _pkg.WINDOW_NAME
except Exception:
    PLUGIN_VENDOR = "AGY"
    PLUGIN_VERSION = "2.1.0"
    CMD_UI = "m2uBridgeUI"
    CMD_SEND = "m2uSendToUnity"
    MENU_NAME = "M2UBridgeMainMenu"
    WINDOW_NAME = "M2UBridgeWindow"


def show_ui():
    pkg = _ensure_package_loaded()
    pkg.show_ui()


def send_models_to_unity(**kwargs):
    pkg = _ensure_package_loaded()
    return pkg.send_models_to_unity(**kwargs)


def detect_open_unity_projects():
    pkg = _ensure_package_loaded()
    return pkg.detect_open_unity_projects()


def add_shelf_button():
    if cmds.about(batch=True):
        return
    try:
        pkg = _ensure_package_loaded()
        icon_file = pkg.get_icon_path("m2u_bridge.png")
        icon_arg = icon_file if os.path.isfile(icon_file) else "polyCube.png"
        overlay = "" if os.path.isfile(icon_file) else "M2U"

        top_shelf = mel.eval("$tmpShelf = $gShelfTopLevel")
        current_shelf = cmds.tabLayout(top_shelf, query=True, selectTab=True)
        cmds.shelfButton(
            parent=current_shelf,
            label="M2U Bridge v2.1",
            annotation="Open M2U Bridge v2.1 (Maya to Unity)",
            image=icon_arg,
            imageOverlayLabel=overlay,
            command="import maya.cmds as cmds; cmds.m2uBridgeUI()",
            sourceType="python",
        )
        print("M2U Bridge v2.1: Added shelf button to '{0}'.".format(current_shelf))
    except Exception as exc:
        cmds.warning("M2U Bridge: Could not add shelf button: {0}".format(exc))


def _create_menu():
    if cmds.about(batch=True):
        return
    try:
        if cmds.menu(MENU_NAME, exists=True):
            cmds.deleteUI(MENU_NAME)
        main_win = mel.eval("$tmpWin = $gMainWindow")
        if not main_win:
            return
        cmds.menu(MENU_NAME, label="M2U Bridge", parent=main_win, tearOff=True)
        cmds.menuItem(label="Open M2U Bridge UI...", command=lambda *_: show_ui())
        cmds.menuItem(divider=True)
        cmds.menuItem(label="Quick Send Selected to Unity", command=lambda *_: cmds.m2uSendToUnity())
        cmds.menuItem(divider=True)
        cmds.menuItem(label="Add Shelf Button (Current Shelf)", command=lambda *_: add_shelf_button())
    except Exception as exc:
        cmds.warning("M2U Bridge: Failed to create menu: {0}".format(exc))


def _remove_menu():
    if cmds.about(batch=True):
        return
    try:
        pkg = _ensure_package_loaded()
        pkg.close_ui()
    except Exception:
        pass
    try:
        if cmds.menu(MENU_NAME, exists=True):
            cmds.deleteUI(MENU_NAME)
    except Exception:
        pass
    try:
        if cmds.window(WINDOW_NAME, exists=True):
            cmds.deleteUI(WINDOW_NAME, window=True)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Maya MPxCommand Definitions
# ---------------------------------------------------------------------------

class M2UBridgeUICmd(om.MPxCommand):
    @staticmethod
    def creator():
        return M2UBridgeUICmd()

    def doIt(self, args):
        show_ui()


class M2USendToUnityCmd(om.MPxCommand):
    @staticmethod
    def creator():
        return M2USendToUnityCmd()

    @staticmethod
    def syntax_creator():
        syntax = om.MSyntax()
        syntax.addFlag("-p", "-project", om.MSyntax.kString)
        syntax.addFlag("-n", "-name", om.MSyntax.kString)
        syntax.addFlag("-s", "-separate", om.MSyntax.kBoolean)
        syntax.addFlag("-sg", "-smoothingGroups", om.MSyntax.kBoolean)
        syntax.addFlag("-tri", "-triangulate", om.MSyntax.kBoolean)
        syntax.addFlag("-t", "-tangents", om.MSyntax.kBoolean)
        syntax.addFlag("-z", "-zeroOrigin", om.MSyntax.kBoolean)
        syntax.addFlag("-us", "-unityScale", om.MSyntax.kBoolean)
        syntax.addFlag("-f", "-focus", om.MSyntax.kBoolean)
        return syntax

    def doIt(self, args):
        arg_data = om.MArgParser(self.syntax(), args)
        proj = arg_data.flagArgumentString("-p", 0) if arg_data.isFlagSet("-p") else None
        name = arg_data.flagArgumentString("-n", 0) if arg_data.isFlagSet("-n") else None
        sep = arg_data.flagArgumentBool("-s", 0) if arg_data.isFlagSet("-s") else False
        sg = arg_data.flagArgumentBool("-sg", 0) if arg_data.isFlagSet("-sg") else True
        tri = arg_data.flagArgumentBool("-tri", 0) if arg_data.isFlagSet("-tri") else False
        tan = arg_data.flagArgumentBool("-t", 0) if arg_data.isFlagSet("-t") else False
        zero = arg_data.flagArgumentBool("-z", 0) if arg_data.isFlagSet("-z") else False
        uscale = arg_data.flagArgumentBool("-us", 0) if arg_data.isFlagSet("-us") else True
        focus = arg_data.flagArgumentBool("-f", 0) if arg_data.isFlagSet("-f") else False

        exported = send_models_to_unity(
            project_path=proj,
            asset_name=name,
            separate_files=sep,
            smoothing_groups=sg,
            triangulate=tri,
            tangents=tan,
            zero_origin=zero,
            unity_scale=uscale,
            focus_unity=focus,
        )
        self.setResult(exported)


# ---------------------------------------------------------------------------
# Plugin Entry Points
# ---------------------------------------------------------------------------

def initializePlugin(mobject):
    plugin = om.MFnPlugin(mobject, PLUGIN_VENDOR, PLUGIN_VERSION)
    try:
        _ensure_package_loaded(plugin_dir_hint=plugin.loadPath())
    except Exception as exc:
        raise RuntimeError("Failed to initialize M2U Bridge package: {0}".format(exc))

    try:
        plugin.registerCommand(CMD_UI, M2UBridgeUICmd.creator)
        plugin.registerCommand(CMD_SEND, M2USendToUnityCmd.creator, M2USendToUnityCmd.syntax_creator)
    except Exception as exc:
        raise RuntimeError("Failed to register M2U Bridge commands: {0}".format(exc))

    if not cmds.about(batch=True):
        utils.executeDeferred(_create_menu)


def uninitializePlugin(mobject):
    _remove_menu()
    plugin = om.MFnPlugin(mobject)
    for cmd_name in (CMD_UI, CMD_SEND):
        try:
            plugin.deregisterCommand(cmd_name)
        except Exception as exc:
            cmds.warning("Failed to deregister command {0}: {1}".format(cmd_name, exc))
