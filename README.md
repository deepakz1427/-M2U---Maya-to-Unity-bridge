Features

- **Live Open Unity Detection (Windows)** — Automatically detects currently open Unity Editor projects by inspecting running `Unity.exe` processes and active `Temp/UnityLockfile` locks. Transfers are safely blocked when no Unity Editor project is open.
- **Zero-Setup Unity Destination** — Automatically creates and exports into `<OpenUnityProject>/Assets/M2U bridge/`.
- **Clean Model-Only FBX Export** — Exports selected polygon meshes or transform hierarchies containing meshes with isolated `FBXPushSettings` / `FBXPopSettings` (animations, skins, blendshapes, cameras, lights, and embedded textures are disabled).
- **Single or Per-Object Export** — Combine your selection into one named `.fbx` file or export each selected object/group as its own `.fbx`.
---

Requirements

- **OS:** Windows (open Unity project detection and foreground focus use Windows process/registry APIs)
- **Autodesk Maya:** Maya 2019 through latest versions (supports both Python 2.7 / PySide2 and Python 3.x / PySide2 or PySide6)
- **Maya FBX Plugin:** `fbxmaya` (auto-loaded on export if not already loaded)

---

Repository Structure

M2U Bridge (V2.1)/
├── plug-ins/
│   └── m2u_bridge.py            
├── scripts/
│   └── m2u_bridge_pkg/
│       ├── __init__.py
│       ├── core.py               
│       └── ui.py              
├── icons/
│   ├── m2u_bridge.png            
│   ├── m2u_bridge_32.png         
│   └── m2u_bridge.ico            
├── resources/
│   └── ui_pack/                  
├── m2u_bridge.mod
└── README.md

Installation

Maya Module Install

1. Clone or download this repository anywhere on disk.
2. Copy and paste all folders in to "Documents\maya\version (2023 or anything you have)\ and update the path on the first line to match your folder location.
3. Launch Maya and open **Windows > Settings/Preferences > Plug-in Manager**.
4. Find **`m2u_bridge.py`** and check **Loaded** (and **Auto load** to enable on startup).

---

Usage

1. Open your target project in **Unity Editor**.
2. In Maya, open **M2U Bridge > Open M2U Bridge UI...** from the top menu bar (or click **Add Shelf Button (Current Shelf)** to pin a shortcut to your active shelf).
3. Select one or more polygon meshes or groups in Maya.
4. Confirm the detected **Target** Unity project (click **Refresh** if you opened Unity after opening the window).
5. Enter a filename or click **From Selection**, adjust FBX options if needed, and click **Send Selected Model to Unity**.

UI Options

| Option | Description | Default |
| **Target** | Selects which currently open Unity Editor project receives exports | First detected |
| **Model Filename** | Output `.fbx` name (auto-populated from first selected node) | Selection name |
| **Export Each Selected Object as Separate FBX** | Exports one `.fbx` per selected mesh/group | `Off` |
| **Smoothing Groups** | Exports polygon smoothing groups | `On` |
| **Triangulate Mesh** | Triangulates geometry during FBX export | `Off` |
| **Include Tangents & Binormals** | Exports tangent & binormal vectors | `Off` |
| **Zero Position (Export at 0,0,0 Origin)** | Temporarily shifts each selected transform's rotate pivot to world `(0, 0, 0)` during export, then restores it | `Off` |
| **Unity Scale (Convert Units to Meters)** | Converts units to meters (`1` Unity unit = `1m`) | `On` |
| **Focus Unity Window After Send** | Brings the Unity Editor window to foreground to trigger immediate asset reimport | `Off` |

**Keyboard shortcuts in UI:** `Enter` in the filename field sends the selection; `Esc` closes the window.
