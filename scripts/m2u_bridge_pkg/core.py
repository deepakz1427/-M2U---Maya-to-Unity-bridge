# -*- coding: utf-8 -*-
"""
Core Unity detection and Maya FBX model export logic for M2U Bridge (V2.1).
Compatible with Autodesk Maya 2019 through the latest versions (Python 2.7 & 3.x).
"""

from __future__ import print_function

import json
import msvcrt
import os
import re
import subprocess

import maya.cmds as cmds
import maya.mel as mel

try:
    basestring
except NameError:
    basestring = str

try:
    import winreg
except ImportError:
    import _winreg as winreg


PLUGIN_VENDOR = "AGY"
PLUGIN_VERSION = "2.1.0"

CMD_UI = "m2uBridgeUI"
CMD_SEND = "m2uSendToUnity"

MENU_NAME = "M2UBridgeMainMenu"
WINDOW_NAME = "M2UBridgeWindow"

UNITY_SUBFOLDER = "M2U bridge"
CREATE_NO_WINDOW = 0x08000000

_MODULE_ROOT = None


def _has_resources(directory):
    return bool(directory) and os.path.isdir(os.path.join(directory, "resources", "ui_pack"))


def set_module_root(directory):
    """Explicitly register the M2U Bridge module root directory."""
    global _MODULE_ROOT
    if directory and os.path.isdir(directory):
        _MODULE_ROOT = os.path.abspath(directory)


def get_module_root():
    """Return the resolved M2U Bridge module root directory."""
    global _MODULE_ROOT
    if _has_resources(_MODULE_ROOT):
        return _MODULE_ROOT

    # Derive from scripts/m2u_bridge_pkg/core.py -> module root
    if "__file__" in globals():
        pkg_dir = os.path.dirname(os.path.abspath(__file__))
        candidate = os.path.dirname(os.path.dirname(pkg_dir))
        if _has_resources(candidate):
            _MODULE_ROOT = candidate
            return candidate

    return _MODULE_ROOT or os.getcwd()


def get_ui_pack_dir():
    return os.path.join(get_module_root(), "resources", "ui_pack")


def get_icon_path(filename="m2u_bridge.png"):
    return os.path.join(get_module_root(), "icons", filename)


def norm_path(path):
    if not path:
        return ""
    return os.path.normpath(path).replace("\\", "/")


def sanitize_filename(name):
    cleaned = re.sub(r'[<>:"/\\|?*]+', "_", (name or "").strip())
    if cleaned.lower().endswith(".fbx"):
        cleaned = cleaned[:-4]
    return cleaned.strip(" .")


# ---------------------------------------------------------------------------
# Open Unity Project Detection (Windows)
# ---------------------------------------------------------------------------

def _is_unity_editor_running():
    """Quickly check if any Unity.exe process is currently running."""
    try:
        out = subprocess.check_output(
            ["tasklist", "/FI", "IMAGENAME eq Unity.exe", "/FO", "CSV", "/NH"],
            creationflags=CREATE_NO_WINDOW,
        )
        text = out.decode("utf-8", "replace").lower()
        return '"unity.exe"' in text
    except Exception:
        return False


def _parse_project_path_from_cmdline(cmdline):
    """Extract -projectpath / -projectPath argument from a Unity.exe command line."""
    if not cmdline:
        return None
    lower = cmdline.lower()
    if "unity hub" in lower and "-projectpath" not in lower:
        return None

    match = re.search(r'(?:^|\s)-projectpath\s+', cmdline, flags=re.IGNORECASE)
    if not match:
        return None

    rest = cmdline[match.end():].lstrip()
    if not rest:
        return None

    if rest.startswith('"'):
        end_idx = rest.find('"', 1)
        if end_idx == -1:
            return None
        candidate = rest[1:end_idx]
    else:
        flag_match = re.search(r'\s+-[A-Za-z]', rest)
        candidate = rest[:flag_match.start()] if flag_match else rest

    candidate = candidate.strip().strip('"')
    if candidate and os.path.isdir(os.path.join(candidate, "Assets")):
        return candidate
    return None


def _is_lockfile_held(project_path):
    """Return True if <project>/Temp/UnityLockfile exists and is actively locked."""
    lockfile = os.path.join(project_path, "Temp", "UnityLockfile")
    if not os.path.isfile(lockfile):
        return False
    try:
        fh = open(lockfile, "r+b")
    except (IOError, OSError):
        return True
    try:
        msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
        fh.close()
        return False
    except (IOError, OSError):
        try:
            fh.close()
        except Exception:
            pass
        return True


def _read_recent_unity_registry_paths():
    """Read recently used Unity project paths from Windows Registry."""
    paths = []
    reg_key_path = r"Software\Unity Technologies\Unity Editor 5.x"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, reg_key_path) as key:
            idx = 0
            while True:
                try:
                    name, val, _reg_type = winreg.EnumValue(key, idx)
                    idx += 1
                except OSError:
                    break
                if not name.startswith("RecentlyUsedProjectPaths-"):
                    continue
                if isinstance(val, bytes):
                    decoded = val.decode("utf-8", "replace").rstrip("\x00").strip()
                else:
                    decoded = str(val).rstrip("\x00").strip()
                if decoded and os.path.isdir(os.path.join(decoded, "Assets")):
                    paths.append(decoded)
    except Exception:
        pass
    return paths


def detect_open_unity_projects():
    """
    Detect all currently opened Unity Editor projects.
    Returns list of dicts: [{"name": str, "path": str, "pid": int or None}]
    """
    if not _is_unity_editor_running():
        return []

    found = []
    seen_keys = set()

    def _add_project(proj_path, pid=None):
        norm = norm_path(proj_path)
        key = os.path.normcase(os.path.abspath(proj_path))
        if key in seen_keys:
            return
        if not os.path.isdir(os.path.join(proj_path, "Assets")):
            return
        seen_keys.add(key)
        found.append({
            "name": os.path.basename(norm.rstrip("/")) or norm,
            "path": norm,
            "pid": pid,
        })

    ps_script = (
        "Get-CimInstance Win32_Process -Filter \"Name='Unity.exe'\" "
        "| Select-Object ProcessId, CommandLine | ConvertTo-Json -Compress"
    )
    try:
        raw = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", ps_script],
            creationflags=CREATE_NO_WINDOW,
        ).decode("utf-8", "replace").strip()
        if raw:
            data = json.loads(raw)
            if isinstance(data, dict):
                data = [data]
            for entry in data:
                cmdline = entry.get("CommandLine") or ""
                pid = entry.get("ProcessId")
                proj = _parse_project_path_from_cmdline(cmdline)
                if proj:
                    _add_project(proj, pid=pid)
    except Exception:
        pass

    for recent_proj in _read_recent_unity_registry_paths():
        key = os.path.normcase(os.path.abspath(recent_proj))
        if key not in seen_keys and _is_lockfile_held(recent_proj):
            _add_project(recent_proj, pid=None)

    return found


def focus_unity_window(pid=None):
    """Best-effort bring open Unity Editor window to foreground to trigger immediate import."""
    try:
        if pid:
            ps = (
                "$p = Get-Process -Id {0} -ErrorAction SilentlyContinue; "
                "if ($p -and $p.MainWindowHandle -ne 0) {{ "
                "Add-Type -Namespace Win32 -Name Native -MemberDefinition "
                "'[DllImport(\"user32.dll\")] public static extern bool SetForegroundWindow(IntPtr hWnd);'; "
                "[Win32.Native]::SetForegroundWindow($p.MainWindowHandle) | Out-Null }}"
            ).format(int(pid))
        else:
            ps = (
                "$p = Get-Process Unity -ErrorAction SilentlyContinue | "
                "Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1; "
                "if ($p) { "
                "Add-Type -Namespace Win32 -Name Native -MemberDefinition "
                "'[DllImport(\"user32.dll\")] public static extern bool SetForegroundWindow(IntPtr hWnd);'; "
                "[Win32.Native]::SetForegroundWindow($p.MainWindowHandle) | Out-Null }"
            )
        subprocess.Popen(
            ["powershell", "-NoProfile", "-Command", ps],
            creationflags=CREATE_NO_WINDOW,
        )
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Maya Selection & FBX Model Export
# ---------------------------------------------------------------------------

def collect_export_roots_from_selection():
    """
    Validate current Maya selection contains at least one polygon mesh and return:
    (selected_roots, default_name)
    """
    sel = cmds.ls(selection=True, long=True) or []
    if not sel:
        return [], ""

    roots = []
    seen = set()

    for item in sel:
        node = item.split(".", 1)[0]
        if not cmds.objExists(node):
            continue
        ntype = cmds.nodeType(node)

        if ntype == "mesh":
            if cmds.getAttr(node + ".intermediateObject"):
                continue
            parents = cmds.listRelatives(node, parent=True, fullPath=True) or []
            target = parents[0] if parents else node
            if target not in seen:
                seen.add(target)
                roots.append(target)
        elif ntype == "transform":
            meshes = cmds.listRelatives(node, allDescendents=True, noIntermediate=True, type="mesh", fullPath=True) or []
            if meshes and node not in seen:
                seen.add(node)
                roots.append(node)

    if not roots:
        return [], ""

    short_name = roots[0].rsplit("|", 1)[-1]
    return roots, sanitize_filename(short_name)


def _ensure_fbx_plugin():
    if not cmds.pluginInfo("fbxmaya", query=True, loaded=True):
        cmds.loadPlugin("fbxmaya", quiet=True)


def _export_selection_to_fbx(fbx_path, smoothing_groups=True, triangulate=False,
                             tangents=False, zero_origin=False, unity_scale=True,
                             targets=None):
    """Export target transforms to FBX using isolated FBXPushSettings/FBXPopSettings."""
    _ensure_fbx_plugin()
    prev_sel = cmds.ls(selection=True, long=True) or []
    saved_translates = []

    if targets:
        cmds.select(targets, replace=True)

    mel.eval("FBXPushSettings;")
    try:
        if zero_origin and targets:
            for node in targets:
                if cmds.nodeType(node) == "transform":
                    try:
                        pivot_ws = cmds.xform(node, query=True, worldSpace=True, rotatePivot=True)
                        orig_t = cmds.getAttr(node + ".translate")[0]
                        saved_translates.append((node, orig_t))
                        cmds.move(-pivot_ws[0], -pivot_ws[1], -pivot_ws[2], node, relative=True, worldSpace=True)
                    except Exception:
                        pass

        mel.eval("FBXExportSmoothingGroups -v {0};".format("true" if smoothing_groups else "false"))
        mel.eval("FBXExportHardEdges -v false;")
        mel.eval("FBXExportTangents -v {0};".format("true" if tangents else "false"))
        mel.eval("FBXExportSmoothMesh -v true;")
        mel.eval("FBXExportTriangulate -v {0};".format("true" if triangulate else "false"))
        mel.eval("FBXExportEmbeddedTextures -v false;")
        mel.eval("FBXExportInstances -v false;")
        mel.eval("FBXExportAnimationOnly -v false;")
        mel.eval("FBXExportBakeComplexAnimation -v false;")
        mel.eval("FBXExportSkins -v false;")
        mel.eval("FBXExportShapes -v false;")
        mel.eval("FBXExportCameras -v false;")
        mel.eval("FBXExportLights -v false;")
        mel.eval("FBXExportUpAxis y;")
        if unity_scale:
            mel.eval('FBXExportConvertUnitString -v "m";')
            try:
                mel.eval('FBXProperty "Export|AdvOptGrp|UnitsGrp|UnitsSelector" -v "Meters";')
            except Exception:
                pass

        safe_path = norm_path(fbx_path).replace('"', '\\"')
        mel.eval('FBXExport -f "{0}" -s;'.format(safe_path))
    finally:
        for node, orig_t in saved_translates:
            try:
                cmds.setAttr(node + ".translate", orig_t[0], orig_t[1], orig_t[2], type="double3")
            except Exception:
                pass
        mel.eval("FBXPopSettings;")
        if prev_sel:
            try:
                cmds.select(prev_sel, replace=True)
            except Exception:
                pass


def send_models_to_unity(project_path=None, asset_name=None, separate_files=False,
                         smoothing_groups=True, triangulate=False, tangents=False,
                         zero_origin=False, unity_scale=True, focus_unity=False):
    """
    Export selected Maya polygon model(s) as FBX into:
    <OpenUnityProject>/Assets/M2U bridge/
    Returns list of exported FBX file paths.
    """
    open_projects = detect_open_unity_projects()
    if not open_projects:
        cmds.warning("M2U Bridge: No open Unity project detected. Please open a project in Unity first.")
        return []

    selected_project = None
    if project_path:
        target_key = os.path.normcase(os.path.abspath(project_path))
        for proj in open_projects:
            if os.path.normcase(os.path.abspath(proj["path"])) == target_key:
                selected_project = proj
                break
        if selected_project is None:
            cmds.warning("M2U Bridge: Selected Unity project is not currently open: {0}".format(project_path))
            return []
    else:
        selected_project = open_projects[0]

    roots, default_name = collect_export_roots_from_selection()
    if not roots:
        cmds.warning("M2U Bridge: Please select one or more polygon meshes or groups.")
        return []

    dest_dir = os.path.join(selected_project["path"], "Assets", UNITY_SUBFOLDER)
    if not os.path.isdir(dest_dir):
        os.makedirs(dest_dir)

    exported = []
    if separate_files:
        used_names = {}
        for root in roots:
            base = sanitize_filename(root.rsplit("|", 1)[-1]) or "Model"
            count = used_names.get(base, 0) + 1
            used_names[base] = count
            final_name = base if count == 1 else "{0}_{1}".format(base, count)
            fbx_path = os.path.join(dest_dir, final_name + ".fbx")
            _export_selection_to_fbx(
                fbx_path,
                smoothing_groups=smoothing_groups,
                triangulate=triangulate,
                tangents=tangents,
                zero_origin=zero_origin,
                unity_scale=unity_scale,
                targets=[root],
            )
            exported.append(norm_path(fbx_path))
    else:
        name = sanitize_filename(asset_name) or default_name or "MayaModel"
        fbx_path = os.path.join(dest_dir, name + ".fbx")
        _export_selection_to_fbx(
            fbx_path,
            smoothing_groups=smoothing_groups,
            triangulate=triangulate,
            tangents=tangents,
            zero_origin=zero_origin,
            unity_scale=unity_scale,
            targets=roots,
        )
        exported.append(norm_path(fbx_path))

    if focus_unity and exported:
        focus_unity_window(pid=selected_project.get("pid"))

    return exported
