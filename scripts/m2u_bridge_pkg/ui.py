# -*- coding: utf-8 -*-
"""
Skinned PySide2/PySide6 UI for M2U Bridge (V2.1) with native maya.cmds fallback.
"""

from __future__ import print_function

import os

import maya.cmds as cmds
import maya.OpenMayaUI as omui

try:
    from PySide6 import QtCore, QtGui, QtWidgets
    import shiboken6 as shiboken
except ImportError:
    try:
        from PySide2 import QtCore, QtGui, QtWidgets
        import shiboken2 as shiboken
    except ImportError:
        QtCore = None
        QtGui = None
        QtWidgets = None
        shiboken = None

from .core import (
    PLUGIN_VENDOR,
    UNITY_SUBFOLDER,
    WINDOW_NAME,
    collect_export_roots_from_selection,
    detect_open_unity_projects,
    get_icon_path,
    get_ui_pack_dir,
    norm_path,
    send_models_to_unity,
)

_UI_INSTANCE = None


def _get_maya_main_window():
    """Return Maya's main QWidget window when running inside Maya GUI."""
    if QtWidgets is None or shiboken is None:
        return None
    try:
        ptr = omui.MQtUtil.mainWindow()
        if not ptr:
            return None
        try:
            addr = long(ptr)  # Python 2.7
        except NameError:
            addr = int(ptr)   # Python 3.x
        return shiboken.wrapInstance(addr, QtWidgets.QWidget)
    except Exception:
        return None


def _pack_asset_path(filename):
    return os.path.join(get_ui_pack_dir(), filename)


def _load_pixmap(path):
    if QtGui is None or not path or not os.path.isfile(path):
        return QtGui.QPixmap()
    return QtGui.QPixmap(path)


def _event_global_pos(event):
    if hasattr(event, "globalPosition"):
        return event.globalPosition().toPoint()
    return event.globalPos()


def _to_bool(val, default=False):
    if isinstance(val, bool):
        return val
    if val is None:
        return default
    text = str(val).strip().lower()
    if text in ("true", "1", "yes", "on"):
        return True
    if text in ("false", "0", "no", "off"):
        return False
    return default


def _draw_nine_slice(painter, rect, pixmap, left, top, right, bottom, scale=0.5):
    """
    Draw a 9-slice pixmap into target rect.
    (left, top, right, bottom) are in source pixels; scale maps source border
    thickness to logical UI pixels (0.5 for 2x UI Pack assets).
    """
    if pixmap.isNull() or rect.width() <= 0 or rect.height() <= 0:
        return

    sw = pixmap.width()
    sh = pixmap.height()
    dl = min(int(round(left * scale)), rect.width() // 2)
    dr = min(int(round(right * scale)), rect.width() - dl)
    dt = min(int(round(top * scale)), rect.height() // 2)
    db = min(int(round(bottom * scale)), rect.height() - dt)

    smw = max(0, sw - left - right)
    smh = max(0, sh - top - bottom)
    dmw = max(0, rect.width() - dl - dr)
    dmh = max(0, rect.height() - dt - db)

    x0 = rect.x()
    x1 = x0 + dl
    x2 = x1 + dmw
    y0 = rect.y()
    y1 = y0 + dt
    y2 = y1 + dmh

    sx0, sx1, sx2 = 0, left, left + smw
    sy0, sy1, sy2 = 0, top, top + smh

    painter.save()
    painter.setRenderHint(QtGui.QPainter.SmoothPixmapTransform, True)

    patches = [
        (QtCore.QRect(x0, y0, dl, dt), QtCore.QRect(sx0, sy0, left, top)),
        (QtCore.QRect(x1, y0, dmw, dt), QtCore.QRect(sx1, sy0, smw, top)),
        (QtCore.QRect(x2, y0, dr, dt), QtCore.QRect(sx2, sy0, right, top)),
        (QtCore.QRect(x0, y1, dl, dmh), QtCore.QRect(sx0, sy1, left, smh)),
        (QtCore.QRect(x1, y1, dmw, dmh), QtCore.QRect(sx1, sy1, smw, smh)),
        (QtCore.QRect(x2, y1, dr, dmh), QtCore.QRect(sx2, sy1, right, smh)),
        (QtCore.QRect(x0, y2, dl, db), QtCore.QRect(sx0, sy2, left, bottom)),
        (QtCore.QRect(x1, y2, dmw, db), QtCore.QRect(sx1, sy2, smw, bottom)),
        (QtCore.QRect(x2, y2, dr, db), QtCore.QRect(sx2, sy2, right, bottom)),
    ]
    for dst, src in patches:
        if dst.width() > 0 and dst.height() > 0 and src.width() > 0 and src.height() > 0:
            painter.drawPixmap(dst, pixmap, src)

    painter.restore()


if QtWidgets is not None:

    class _PackSectionBar(QtWidgets.QWidget):
        """Static section header bar skinned with a UI Pack PNG."""

        def __init__(self, title, asset_name, parent=None):
            super(_PackSectionBar, self).__init__(parent)
            self._title = title
            self._pixmap = _load_pixmap(_pack_asset_path(asset_name))
            self.setFixedHeight(30)

        def paintEvent(self, _event):
            painter = QtGui.QPainter(self)
            painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
            _draw_nine_slice(painter, self.rect(), self._pixmap, 14, 12, 14, 12)
            painter.setPen(QtGui.QColor("#F2F2F7"))
            font = painter.font()
            font.setPointSize(9)
            font.setBold(True)
            painter.setFont(font)
            text_rect = self.rect().adjusted(12, 0, -12, 0)
            painter.drawText(text_rect, QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter, self._title)

    class _PackCollapsibleBar(QtWidgets.QPushButton):
        """Clickable collapsible section header skinned with dropdwon box 2.png."""

        def __init__(self, title, asset_name, expanded=True, parent=None):
            super(_PackCollapsibleBar, self).__init__(parent)
            self._title = title
            self._expanded = bool(expanded)
            self._pixmap = _load_pixmap(_pack_asset_path(asset_name))
            self._hovered = False
            self.setFixedHeight(30)
            self.setCursor(QtCore.Qt.PointingHandCursor)
            self.setFlat(True)

        def setExpanded(self, expanded):
            self._expanded = bool(expanded)
            self.update()

        def enterEvent(self, event):
            self._hovered = True
            self.update()
            super(_PackCollapsibleBar, self).enterEvent(event)

        def leaveEvent(self, event):
            self._hovered = False
            self.update()
            super(_PackCollapsibleBar, self).leaveEvent(event)

        def paintEvent(self, _event):
            painter = QtGui.QPainter(self)
            painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
            _draw_nine_slice(painter, self.rect(), self._pixmap, 56, 12, 14, 12)

            if self._hovered:
                painter.setPen(QtCore.Qt.NoPen)
                painter.setBrush(QtGui.QColor(255, 255, 255, 14))
                painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 6, 6)

            painter.setPen(QtGui.QColor("#F2F2F7"))
            font = painter.font()
            font.setPointSize(9)
            font.setBold(True)
            painter.setFont(font)
            text_rect = self.rect().adjusted(30, 0, -12, 0)
            painter.drawText(text_rect, QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter, self._title)

            hint = "Hide" if self._expanded else "Show"
            hint_font = painter.font()
            hint_font.setPointSize(8)
            hint_font.setBold(False)
            painter.setFont(hint_font)
            painter.setPen(QtGui.QColor("#8E8E93"))
            painter.drawText(text_rect, QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter, hint)

    class _PackButton(QtWidgets.QPushButton):
        """Push button skinned with a 9-sliced UI Pack PNG."""

        def __init__(self, label, asset_name, slice_borders=(16, 12, 16, 12),
                     height=29, bold=False, font_pt=9, parent=None):
            super(_PackButton, self).__init__(label, parent)
            self._pixmap = _load_pixmap(_pack_asset_path(asset_name))
            self._slices = slice_borders
            self._bold = bold
            self._font_pt = font_pt
            self._hovered = False
            self.setFixedHeight(height)
            self.setCursor(QtCore.Qt.PointingHandCursor)
            self.setFlat(True)

        def enterEvent(self, event):
            self._hovered = True
            self.update()
            super(_PackButton, self).enterEvent(event)

        def leaveEvent(self, event):
            self._hovered = False
            self.update()
            super(_PackButton, self).leaveEvent(event)

        def paintEvent(self, _event):
            painter = QtGui.QPainter(self)
            painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
            enabled = self.isEnabled()
            if not enabled:
                painter.setOpacity(0.45)

            l, t, r, b = self._slices
            _draw_nine_slice(painter, self.rect(), self._pixmap, l, t, r, b)

            if enabled and self.isDown():
                painter.setPen(QtCore.Qt.NoPen)
                painter.setBrush(QtGui.QColor(0, 0, 0, 45))
                painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 7, 7)
            elif enabled and self._hovered:
                painter.setPen(QtCore.Qt.NoPen)
                painter.setBrush(QtGui.QColor(255, 255, 255, 24))
                painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 7, 7)

            painter.setPen(QtGui.QColor("#FFFFFF" if enabled else "#AEAEB2"))
            font = painter.font()
            font.setPointSize(self._font_pt)
            font.setBold(self._bold)
            painter.setFont(font)
            text_rect = self.rect().adjusted(8, 1 if self.isDown() else 0, -8, 0)
            painter.drawText(text_rect, QtCore.Qt.AlignCenter, self.text())

    class _PackIconButton(QtWidgets.QPushButton):
        """Titlebar icon button skinned with close/minimize PNGs."""

        def __init__(self, asset_name, icon_size=16, tooltip="", is_close=False, parent=None):
            super(_PackIconButton, self).__init__(parent)
            self._pixmap = _load_pixmap(_pack_asset_path(asset_name))
            self._icon_size = icon_size
            self._is_close = is_close
            self._hovered = False
            self.setFixedSize(22, 22)
            self.setToolTip(tooltip)
            self.setCursor(QtCore.Qt.PointingHandCursor)
            self.setFlat(True)

        def enterEvent(self, event):
            self._hovered = True
            self.update()
            super(_PackIconButton, self).enterEvent(event)

        def leaveEvent(self, event):
            self._hovered = False
            self.update()
            super(_PackIconButton, self).leaveEvent(event)

        def paintEvent(self, _event):
            painter = QtGui.QPainter(self)
            painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
            painter.setRenderHint(QtGui.QPainter.SmoothPixmapTransform, True)

            if self.isDown():
                bg = QtGui.QColor(255, 95, 86, 95) if self._is_close else QtGui.QColor(255, 255, 255, 45)
                painter.setPen(QtCore.Qt.NoPen)
                painter.setBrush(bg)
                painter.drawEllipse(self.rect().adjusted(1, 1, -1, -1))
            elif self._hovered:
                bg = QtGui.QColor(255, 95, 86, 70) if self._is_close else QtGui.QColor(255, 255, 255, 28)
                painter.setPen(QtCore.Qt.NoPen)
                painter.setBrush(bg)
                painter.drawEllipse(self.rect().adjusted(1, 1, -1, -1))

            if not self._pixmap.isNull():
                sz = self._icon_size
                x = (self.width() - sz) // 2
                y = (self.height() - sz) // 2
                painter.drawPixmap(QtCore.QRect(x, y, sz, sz), self._pixmap)

    class _PackComboBox(QtWidgets.QComboBox):
        """Dropdown skinned with dropdown box.png (including built-in chevron)."""

        def __init__(self, parent=None):
            super(_PackComboBox, self).__init__(parent)
            self._pixmap = _load_pixmap(_pack_asset_path("dropdown box.png"))
            self._hovered = False
            self.setFixedHeight(29)
            self.setCursor(QtCore.Qt.PointingHandCursor)
            self.setStyleSheet(
                "QComboBox { background: transparent; border: none; color: #F2F2F7; padding: 0 28px 0 10px; }"
                "QComboBox::drop-down { border: none; width: 0px; }"
                "QComboBox QAbstractItemView {"
                "  background-color: #252527;"
                "  color: #F2F2F7;"
                "  border: 1px solid #545458;"
                "  selection-background-color: #1E88FF;"
                "  selection-color: #FFFFFF;"
                "  outline: 0;"
                "  padding: 2px;"
                "}"
            )

        def enterEvent(self, event):
            self._hovered = True
            self.update()
            super(_PackComboBox, self).enterEvent(event)

        def leaveEvent(self, event):
            self._hovered = False
            self.update()
            super(_PackComboBox, self).leaveEvent(event)

        def paintEvent(self, _event):
            painter = QtGui.QPainter(self)
            painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
            enabled = self.isEnabled()
            if not enabled:
                painter.setOpacity(0.55)

            _draw_nine_slice(painter, self.rect(), self._pixmap, 14, 12, 56, 12)

            if enabled and self._hovered:
                painter.setPen(QtCore.Qt.NoPen)
                painter.setBrush(QtGui.QColor(255, 255, 255, 14))
                painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 6, 6)

            text_rect = self.rect().adjusted(10, 0, -28, 0)
            metrics = QtGui.QFontMetrics(self.font())
            elided = metrics.elidedText(self.currentText(), QtCore.Qt.ElideMiddle, text_rect.width())
            painter.setPen(QtGui.QColor("#F2F2F7" if enabled else "#8E8E93"))
            painter.drawText(text_rect, QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter, elided)

    class _PackTextFieldFrame(QtWidgets.QWidget):
        """Input field frame skinned with box 4.png wrapping a transparent QLineEdit."""

        def __init__(self, placeholder="", parent=None):
            super(_PackTextFieldFrame, self).__init__(parent)
            self._pixmap = _load_pixmap(_pack_asset_path("box 4.png"))
            self.setFixedHeight(29)

            layout = QtWidgets.QHBoxLayout(self)
            layout.setContentsMargins(10, 2, 10, 2)
            layout.setSpacing(0)

            self.line_edit = QtWidgets.QLineEdit(self)
            self.line_edit.setPlaceholderText(placeholder)
            self.line_edit.setFrame(False)
            self.line_edit.setStyleSheet(
                "QLineEdit {"
                "  background: transparent;"
                "  border: none;"
                "  color: #F2F2F7;"
                "  selection-background-color: #1E88FF;"
                "  selection-color: #FFFFFF;"
                "}"
                "QLineEdit:disabled { color: #6E6E73; }"
            )
            palette = self.line_edit.palette()
            if hasattr(QtGui.QPalette, "PlaceholderText"):
                palette.setColor(QtGui.QPalette.PlaceholderText, QtGui.QColor("#7D7D82"))
            self.line_edit.setPalette(palette)
            layout.addWidget(self.line_edit)

        def setFieldEnabled(self, enabled):
            self.line_edit.setEnabled(bool(enabled))
            self.update()

        def paintEvent(self, _event):
            painter = QtGui.QPainter(self)
            if not self.line_edit.isEnabled():
                painter.setOpacity(0.55)
            _draw_nine_slice(painter, self.rect(), self._pixmap, 14, 12, 14, 12)

    class _PackCheckBox(QtWidgets.QCheckBox):
        """Checkbox skinned with check box.png and uncheck box.png."""

        def __init__(self, label, checked=False, tooltip="", parent=None):
            super(_PackCheckBox, self).__init__(label, parent)
            self._pix_checked = _load_pixmap(_pack_asset_path("check box.png"))
            self._pix_unchecked = _load_pixmap(_pack_asset_path("uncheck box.png"))
            self._hovered = False
            self.setChecked(bool(checked))
            self.setFixedHeight(22)
            if tooltip:
                self.setToolTip(tooltip)
            self.setCursor(QtCore.Qt.PointingHandCursor)

        def enterEvent(self, event):
            self._hovered = True
            self.update()
            super(_PackCheckBox, self).enterEvent(event)

        def leaveEvent(self, event):
            self._hovered = False
            self.update()
            super(_PackCheckBox, self).leaveEvent(event)

        def hitButton(self, pos):
            return self.rect().contains(pos)

        def paintEvent(self, _event):
            painter = QtGui.QPainter(self)
            painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
            painter.setRenderHint(QtGui.QPainter.SmoothPixmapTransform, True)

            enabled = self.isEnabled()
            if not enabled:
                painter.setOpacity(0.5)

            if enabled and self._hovered:
                painter.setPen(QtCore.Qt.NoPen)
                painter.setBrush(QtGui.QColor(255, 255, 255, 10))
                painter.drawRoundedRect(self.rect(), 5, 5)

            box_sz = 16
            box_y = (self.height() - box_sz) // 2
            box_rect = QtCore.QRect(4, box_y, box_sz, box_sz)
            pix = self._pix_checked if self.isChecked() else self._pix_unchecked
            if not pix.isNull():
                painter.drawPixmap(box_rect, pix)

            text_rect = self.rect().adjusted(28, 0, -4, 0)
            painter.setPen(QtGui.QColor("#E5E5EA" if enabled else "#8E8E93"))
            font = painter.font()
            font.setPointSize(9)
            painter.setFont(font)
            painter.drawText(text_rect, QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter, self.text())

    class _M2UBridgeWindow(QtWidgets.QWidget):
        """Frameless dark-card Maya-to-Unity UI built from the V2.1 UI Pack."""

        CARD_WIDTH = 421
        CARD_HEIGHT_EXPANDED = 621
        TITLEBAR_HEIGHT = 36

        def __init__(self, parent=None):
            flags = QtCore.Qt.Window | QtCore.Qt.FramelessWindowHint
            super(_M2UBridgeWindow, self).__init__(parent, flags)
            self.setObjectName(WINDOW_NAME)
            self.setWindowTitle("M2U Bridge v2.1 (Maya to Unity)")
            self.setAttribute(QtCore.Qt.WA_TranslucentBackground, True)
            self.setAttribute(QtCore.Qt.WA_DeleteOnClose, True)

            self._settings = QtCore.QSettings(PLUGIN_VENDOR, "M2UBridge_v2_1")
            self._app_icon_pix = _load_pixmap(get_icon_path("m2u_bridge.png"))
            if not self._app_icon_pix.isNull():
                self.setWindowIcon(QtGui.QIcon(self._app_icon_pix))

            self._card_pixmap = _load_pixmap(_pack_asset_path("Main window card.png"))
            self._drag_offset = None
            self._options_expanded = _to_bool(self._settings.value("options_expanded", True), True)
            self.open_projects = []

            self._build_ui()
            self._load_preferences()
            self._options_panel.setVisible(self._options_expanded)
            self._options_bar.setExpanded(self._options_expanded)

            self.setFixedWidth(self.CARD_WIDTH)
            self._update_window_height()
            self._center_on_parent_or_screen()

            self._refresh_projects_ui()
            self._on_fill_name_from_selection()

        def _build_ui(self):
            root_layout = QtWidgets.QVBoxLayout(self)
            root_layout.setContentsMargins(0, 0, 0, 0)
            root_layout.setSpacing(0)

            # --- Custom Titlebar ---
            self._titlebar = QtWidgets.QWidget(self)
            self._titlebar.setFixedHeight(self.TITLEBAR_HEIGHT)
            tb_layout = QtWidgets.QHBoxLayout(self._titlebar)
            tb_layout.setContentsMargins(14, 0, 10, 0)
            tb_layout.setSpacing(8)

            icon_lbl = QtWidgets.QLabel(self._titlebar)
            icon_lbl.setFixedSize(18, 18)
            if not self._app_icon_pix.isNull():
                icon_lbl.setPixmap(
                    self._app_icon_pix.scaled(18, 18, QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation)
                )
            tb_layout.addWidget(icon_lbl)

            title_lbl = QtWidgets.QLabel("M2U Bridge v2.1 (Maya to Unity)", self._titlebar)
            title_lbl.setStyleSheet("color: #F2F2F7; font-size: 12px; font-weight: 600; background: transparent;")
            tb_layout.addWidget(title_lbl)
            tb_layout.addStretch(1)

            self._min_btn = _PackIconButton("minimize button.png", icon_size=16, tooltip="Minimize", parent=self._titlebar)
            self._min_btn.clicked.connect(self.showMinimized)
            tb_layout.addWidget(self._min_btn)

            self._close_btn = _PackIconButton("close button.png", icon_size=16, tooltip="Close", is_close=True, parent=self._titlebar)
            self._close_btn.clicked.connect(self.close)
            tb_layout.addWidget(self._close_btn)

            root_layout.addWidget(self._titlebar)

            # --- Body Content ---
            body = QtWidgets.QWidget(self)
            body_layout = QtWidgets.QVBoxLayout(body)
            body_layout.setContentsMargins(18, 14, 18, 14)
            body_layout.setSpacing(0)

            # Section 1: Open Unity Project
            body_layout.addWidget(_PackSectionBar("Open Unity Project", "unity info box.png", body))
            body_layout.addSpacing(8)

            target_row = QtWidgets.QHBoxLayout()
            target_row.setContentsMargins(0, 0, 0, 0)
            target_row.setSpacing(8)

            target_lbl = QtWidgets.QLabel("Target:", body)
            target_lbl.setFixedWidth(44)
            target_lbl.setStyleSheet("color: #AEAEB2; font-size: 12px; background: transparent;")
            target_row.addWidget(target_lbl)

            self.ctrl_proj_menu = _PackComboBox(body)
            self.ctrl_proj_menu.setToolTip("Select a currently open Unity Editor project")
            self.ctrl_proj_menu.currentIndexChanged.connect(self._on_project_changed)
            target_row.addWidget(self.ctrl_proj_menu, 1)

            self._refresh_btn = _PackButton("Refresh", "small box.png", height=29, parent=body)
            self._refresh_btn.setFixedWidth(68)
            self._refresh_btn.setToolTip("Re-scan running Unity Editor instances")
            self._refresh_btn.clicked.connect(self._on_refresh_projects)
            target_row.addWidget(self._refresh_btn)

            body_layout.addLayout(target_row)
            body_layout.addSpacing(6)

            self.ctrl_dest_label = QtWidgets.QLabel("Destination: (checking...)", body)
            self.ctrl_dest_label.setFixedHeight(18)
            self.ctrl_dest_label.setStyleSheet("color: #8E8E93; font-size: 11px; background: transparent;")
            body_layout.addWidget(self.ctrl_dest_label)

            body_layout.addSpacing(12)

            # Section 2: Model Export
            body_layout.addWidget(_PackSectionBar("Model Export", "info box 2.png", body))
            body_layout.addSpacing(8)

            name_row = QtWidgets.QHBoxLayout()
            name_row.setContentsMargins(0, 0, 0, 0)
            name_row.setSpacing(8)

            self.ctrl_name_frame = _PackTextFieldFrame("Model filename (auto from selection)", body)
            self.ctrl_name_field = self.ctrl_name_frame.line_edit
            self.ctrl_name_field.setToolTip("Output FBX filename (without .fbx extension)")
            self.ctrl_name_field.returnPressed.connect(self._on_send_shortcut)
            name_row.addWidget(self.ctrl_name_frame, 1)

            self._from_sel_btn = _PackButton("From Selection", "small box.png", height=29, parent=body)
            self._from_sel_btn.setFixedWidth(96)
            self._from_sel_btn.setToolTip("Populate filename from the first selected mesh or group")
            self._from_sel_btn.clicked.connect(self._on_fill_name_from_selection)
            name_row.addWidget(self._from_sel_btn)

            body_layout.addLayout(name_row)
            body_layout.addSpacing(8)

            self.ctrl_separate = _PackCheckBox(
                "Export Each Selected Object as Separate FBX",
                checked=False,
                tooltip="Export each selected mesh/group as its own FBX file named after the node",
                parent=body,
            )
            self.ctrl_separate.toggled.connect(self._on_separate_toggled)
            body_layout.addWidget(self.ctrl_separate)

            body_layout.addSpacing(12)

            # Section 3: FBX Model Options (collapsable)
            self._options_bar = _PackCollapsibleBar("FBX Model Options", "dropdwon box 2.png", expanded=True, parent=body)
            self._options_bar.clicked.connect(self._on_toggle_options)
            body_layout.addWidget(self._options_bar)

            self._options_panel = QtWidgets.QWidget(body)
            opt_layout = QtWidgets.QVBoxLayout(self._options_panel)
            opt_layout.setContentsMargins(0, 8, 0, 0)
            opt_layout.setSpacing(5)

            self.ctrl_smooth = _PackCheckBox(
                "Smoothing Groups",
                checked=True,
                tooltip="Export polygon smoothing groups to FBX",
                parent=self._options_panel,
            )
            self.ctrl_tri = _PackCheckBox(
                "Triangulate Mesh",
                checked=False,
                tooltip="Convert polygons to triangles on FBX export",
                parent=self._options_panel,
            )
            self.ctrl_tangents = _PackCheckBox(
                "Include Tangents & Binormals",
                checked=False,
                tooltip="Include tangent and binormal vectors for normal mapping",
                parent=self._options_panel,
            )
            self.ctrl_zero = _PackCheckBox(
                "Zero Position (Export at 0,0,0 Origin)",
                checked=False,
                tooltip="Temporarily move each selected root's pivot to world origin (0,0,0) during export",
                parent=self._options_panel,
            )
            self.ctrl_unity_scale = _PackCheckBox(
                "Unity Scale (Convert Units to Meters)",
                checked=True,
                tooltip="Convert Maya centimeters to Unity meters (1 unit = 1m)",
                parent=self._options_panel,
            )
            self.ctrl_focus = _PackCheckBox(
                "Focus Unity Window After Send",
                checked=False,
                tooltip="Bring Unity Editor to the foreground after exporting so Unity imports immediately",
                parent=self._options_panel,
            )

            for chk in (
                self.ctrl_smooth,
                self.ctrl_tri,
                self.ctrl_tangents,
                self.ctrl_zero,
                self.ctrl_unity_scale,
                self.ctrl_focus,
            ):
                chk.toggled.connect(self._save_preferences)
                opt_layout.addWidget(chk)

            body_layout.addWidget(self._options_panel)
            body_layout.addStretch(1)

            # Actions
            self.ctrl_send_btn = _PackButton(
                "Send Selected Model to Unity",
                "save button.png",
                slice_borders=(20, 16, 20, 16),
                height=38,
                bold=True,
                font_pt=10,
                parent=body,
            )
            self.ctrl_send_btn.setToolTip("Export selected Maya polygon mesh(es) as FBX into Assets/M2U bridge/")
            self.ctrl_send_btn.clicked.connect(self._on_send)
            body_layout.addWidget(self.ctrl_send_btn)
            body_layout.addSpacing(8)

            self._open_folder_btn = _PackButton("Open 'M2U bridge' Folder in Explorer", "small box.png", height=29, parent=body)
            self._open_folder_btn.setToolTip("Open <UnityProject>/Assets/M2U bridge in Windows Explorer")
            self._open_folder_btn.clicked.connect(self._on_open_folder)
            body_layout.addWidget(self._open_folder_btn)
            body_layout.addSpacing(8)

            self.ctrl_status = QtWidgets.QLabel("Ready.", body)
            self.ctrl_status.setFixedHeight(18)
            self.ctrl_status.setStyleSheet("color: #AEAEB2; font-size: 11px; background: transparent;")
            body_layout.addWidget(self.ctrl_status)

            root_layout.addWidget(body, 1)

        def _load_preferences(self):
            pairs = [
                (self.ctrl_separate, "separate_files", False),
                (self.ctrl_smooth, "smoothing_groups", True),
                (self.ctrl_tri, "triangulate", False),
                (self.ctrl_tangents, "tangents", False),
                (self.ctrl_zero, "zero_origin", False),
                (self.ctrl_unity_scale, "unity_scale", True),
                (self.ctrl_focus, "focus_unity", False),
            ]
            for chk, key, default in pairs:
                chk.blockSignals(True)
                chk.setChecked(_to_bool(self._settings.value(key, default), default))
                chk.blockSignals(False)
            self.ctrl_name_frame.setFieldEnabled(not self.ctrl_separate.isChecked())

        def _save_preferences(self, *_args):
            self._settings.setValue("options_expanded", bool(self._options_expanded))
            self._settings.setValue("separate_files", bool(self.ctrl_separate.isChecked()))
            self._settings.setValue("smoothing_groups", bool(self.ctrl_smooth.isChecked()))
            self._settings.setValue("triangulate", bool(self.ctrl_tri.isChecked()))
            self._settings.setValue("tangents", bool(self.ctrl_tangents.isChecked()))
            self._settings.setValue("zero_origin", bool(self.ctrl_zero.isChecked()))
            self._settings.setValue("unity_scale", bool(self.ctrl_unity_scale.isChecked()))
            self._settings.setValue("focus_unity", bool(self.ctrl_focus.isChecked()))

        def _update_window_height(self):
            if self._options_expanded:
                self.setFixedHeight(self.CARD_HEIGHT_EXPANDED)
            else:
                collapsed_delta = self._options_panel.sizeHint().height() + 10
                self.setFixedHeight(max(410, self.CARD_HEIGHT_EXPANDED - collapsed_delta))

        def _center_on_parent_or_screen(self):
            parent = self.parentWidget()
            if parent is not None:
                center = parent.frameGeometry().center()
            else:
                screen = QtWidgets.QApplication.primaryScreen()
                center = screen.availableGeometry().center() if screen else QtCore.QPoint(400, 400)
            self.move(center.x() - self.width() // 2, center.y() - self.height() // 2)

        def paintEvent(self, _event):
            painter = QtGui.QPainter(self)
            painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
            if not self._card_pixmap.isNull():
                _draw_nine_slice(painter, self.rect(), self._card_pixmap, 28, 76, 28, 28)
            else:
                rect = QtCore.QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
                painter.setPen(QtGui.QPen(QtGui.QColor("#48484A"), 1.0))
                painter.setBrush(QtGui.QColor("#1E1E1E"))
                painter.drawRoundedRect(rect, 12.0, 12.0)
                tb_rect = QtCore.QRectF(1.0, 1.0, rect.width() - 1.0, self.TITLEBAR_HEIGHT)
                painter.setPen(QtCore.Qt.NoPen)
                painter.setBrush(QtGui.QColor("#323234"))
                painter.drawRoundedRect(tb_rect, 11.0, 11.0)

        def keyPressEvent(self, event):
            if event.key() == QtCore.Qt.Key_Escape:
                self.close()
                event.accept()
                return
            super(_M2UBridgeWindow, self).keyPressEvent(event)

        def mousePressEvent(self, event):
            if event.button() == QtCore.Qt.LeftButton:
                if event.pos().y() <= self.TITLEBAR_HEIGHT:
                    self._drag_offset = _event_global_pos(event) - self.frameGeometry().topLeft()
                    event.accept()
                    return
            super(_M2UBridgeWindow, self).mousePressEvent(event)

        def mouseMoveEvent(self, event):
            if self._drag_offset is not None and (event.buttons() & QtCore.Qt.LeftButton):
                self.move(_event_global_pos(event) - self._drag_offset)
                event.accept()
                return
            super(_M2UBridgeWindow, self).mouseMoveEvent(event)

        def mouseReleaseEvent(self, event):
            self._drag_offset = None
            super(_M2UBridgeWindow, self).mouseReleaseEvent(event)

        def closeEvent(self, event):
            self._save_preferences()
            super(_M2UBridgeWindow, self).closeEvent(event)

        def _on_toggle_options(self):
            self._options_expanded = not self._options_expanded
            self._options_panel.setVisible(self._options_expanded)
            self._options_bar.setExpanded(self._options_expanded)
            self._update_window_height()
            self._save_preferences()

        def _set_status(self, msg):
            self._full_status = msg or ""
            metrics = QtGui.QFontMetrics(self.ctrl_status.font())
            elided = metrics.elidedText(self._full_status, QtCore.Qt.ElideMiddle, max(120, self.CARD_WIDTH - 40))
            self.ctrl_status.setText(elided)
            self.ctrl_status.setToolTip(self._full_status)

        def _set_dest_text(self, text):
            metrics = QtGui.QFontMetrics(self.ctrl_dest_label.font())
            elided = metrics.elidedText(text or "", QtCore.Qt.ElideMiddle, max(120, self.CARD_WIDTH - 40))
            self.ctrl_dest_label.setText(elided)
            self.ctrl_dest_label.setToolTip(text or "")

        def _get_selected_project(self):
            if not self.open_projects:
                return None
            idx = self.ctrl_proj_menu.currentIndex()
            if 0 <= idx < len(self.open_projects):
                return self.open_projects[idx]
            return self.open_projects[0]

        def _refresh_projects_ui(self):
            self.ctrl_proj_menu.blockSignals(True)
            self.ctrl_proj_menu.clear()

            self.open_projects = detect_open_unity_projects()
            if self.open_projects:
                for proj in self.open_projects:
                    self.ctrl_proj_menu.addItem("{0}  ({1})".format(proj["name"], proj["path"]))
                self.ctrl_proj_menu.setCurrentIndex(0)
                self.ctrl_proj_menu.setEnabled(True)
                self.ctrl_send_btn.setEnabled(True)
                self.ctrl_proj_menu.blockSignals(False)
                self._update_dest_label()
                self._set_status("Found {0} open Unity project(s).".format(len(self.open_projects)))
            else:
                self.ctrl_proj_menu.addItem("(No open Unity project detected)")
                self.ctrl_proj_menu.setCurrentIndex(0)
                self.ctrl_proj_menu.setEnabled(False)
                self.ctrl_send_btn.setEnabled(False)
                self.ctrl_proj_menu.blockSignals(False)
                self._set_dest_text("Open a Unity project first, then click Refresh.")
                self._set_status("No open Unity project found.")

        def _update_dest_label(self):
            proj = self._get_selected_project()
            if proj:
                dest = norm_path(os.path.join(proj["path"], "Assets", UNITY_SUBFOLDER))
                self._set_dest_text("Destination: {0}".format(dest))

        def _on_project_changed(self, *_args):
            self._update_dest_label()

        def _on_refresh_projects(self, *_args):
            self._refresh_projects_ui()

        def _on_fill_name_from_selection(self, *_args):
            _, default_name = collect_export_roots_from_selection()
            if default_name:
                self.ctrl_name_field.setText(default_name)

        def _on_separate_toggled(self, val):
            self.ctrl_name_frame.setFieldEnabled(not bool(val))
            self._save_preferences()

        def _on_open_folder(self, *_args):
            proj = self._get_selected_project()
            if not proj:
                self._set_status("No open Unity project selected.")
                return
            dest = os.path.join(proj["path"], "Assets", UNITY_SUBFOLDER)
            if not os.path.isdir(dest):
                os.makedirs(dest)
            os.startfile(os.path.normpath(dest))

        def _on_send_shortcut(self):
            if self.ctrl_send_btn.isEnabled():
                self._on_send()

        def _on_send(self, *_args):
            self._refresh_projects_ui()
            proj = self._get_selected_project()
            if not proj:
                self._set_status("Blocked: No open Unity project detected.")
                return

            separate = self.ctrl_separate.isChecked()
            asset_name = self.ctrl_name_field.text().strip()
            if not separate and not asset_name:
                _, default_name = collect_export_roots_from_selection()
                asset_name = default_name
                if asset_name:
                    self.ctrl_name_field.setText(asset_name)

            exported = send_models_to_unity(
                project_path=proj["path"],
                asset_name=asset_name,
                separate_files=separate,
                smoothing_groups=self.ctrl_smooth.isChecked(),
                triangulate=self.ctrl_tri.isChecked(),
                tangents=self.ctrl_tangents.isChecked(),
                zero_origin=self.ctrl_zero.isChecked(),
                unity_scale=self.ctrl_unity_scale.isChecked(),
                focus_unity=self.ctrl_focus.isChecked(),
            )

            if exported:
                if len(exported) == 1:
                    fname = os.path.basename(exported[0])
                    self._set_status("Sent '{0}' -> {1}/Assets/{2}".format(fname, proj["name"], UNITY_SUBFOLDER))
                else:
                    self._set_status("Sent {0} models -> {1}/Assets/{2}".format(len(exported), proj["name"], UNITY_SUBFOLDER))
            else:
                self._set_status("Transfer canceled: select polygon mesh(es) and ensure Unity is open.")


class _LegacyM2UBridgeUI(object):
    """Fallback native Maya cmds window if PySide is unavailable."""

    def __init__(self):
        self.win = WINDOW_NAME
        self.open_projects = []
        self.ctrl_proj_menu = None
        self.ctrl_dest_label = None
        self.ctrl_name_field = None
        self.ctrl_separate = None
        self.ctrl_smooth = None
        self.ctrl_tri = None
        self.ctrl_tangents = None
        self.ctrl_zero = None
        self.ctrl_unity_scale = None
        self.ctrl_focus = None
        self.ctrl_send_btn = None
        self.ctrl_status = None

    def show(self):
        if cmds.window(self.win, exists=True):
            cmds.deleteUI(self.win, window=True)

        self.win = cmds.window(
            WINDOW_NAME,
            title="M2U Bridge v2.1 (Maya to Unity)",
            widthHeight=(395, 455),
            sizeable=True,
            maximizeButton=False,
        )

        main_col = cmds.columnLayout(adjustableColumn=True, rowSpacing=8, columnAttach=("both", 10))
        cmds.separator(height=4, style="none")

        cmds.frameLayout(label="Open Unity Project", collapsable=False, marginWidth=8, marginHeight=6)
        cmds.columnLayout(adjustableColumn=True, rowSpacing=5)
        cmds.rowLayout(numberOfColumns=2, columnWidth2=(280, 75), adjustableColumn=1)
        self.ctrl_proj_menu = cmds.optionMenu(label="Target:", changeCommand=self._on_project_changed)
        cmds.button(label="Refresh", height=22, command=self._on_refresh_projects)
        cmds.setParent("..")
        self.ctrl_dest_label = cmds.text(label="Destination: (checking...)", align="left")
        cmds.setParent("..")
        cmds.setParent("..")

        cmds.frameLayout(label="Model Export", collapsable=False, marginWidth=8, marginHeight=6)
        cmds.columnLayout(adjustableColumn=True, rowSpacing=5)
        cmds.rowLayout(numberOfColumns=2, columnWidth2=(265, 90), adjustableColumn=1)
        self.ctrl_name_field = cmds.textField(placeholderText="Model filename (auto from selection)")
        cmds.button(label="From Selection", height=22, command=self._on_fill_name_from_selection)
        cmds.setParent("..")
        self.ctrl_separate = cmds.checkBox(
            label="Export Each Selected Object as Separate FBX",
            value=False,
            changeCommand=self._on_separate_toggled,
        )
        cmds.setParent("..")
        cmds.setParent("..")

        cmds.frameLayout(label="FBX Model Options", collapsable=True, marginWidth=8, marginHeight=6)
        cmds.columnLayout(adjustableColumn=True, rowSpacing=3)
        self.ctrl_smooth = cmds.checkBox(label="Smoothing Groups", value=True)
        self.ctrl_tri = cmds.checkBox(label="Triangulate Mesh", value=False)
        self.ctrl_tangents = cmds.checkBox(label="Include Tangents & Binormals", value=False)
        self.ctrl_zero = cmds.checkBox(label="Zero Position (Export at 0,0,0 Origin)", value=False)
        self.ctrl_unity_scale = cmds.checkBox(label="Unity Scale (Convert Units to Meters)", value=True)
        self.ctrl_focus = cmds.checkBox(label="Focus Unity Window After Send", value=False)
        cmds.setParent("..")
        cmds.setParent("..")

        self.ctrl_send_btn = cmds.button(
            label="Send Selected Model to Unity",
            height=36,
            backgroundColor=(0.22, 0.52, 0.36),
            command=self._on_send,
        )
        cmds.button(label="Open 'M2U bridge' Folder in Explorer", height=26, command=self._on_open_folder)
        self.ctrl_status = cmds.text(label="Ready.", align="left")
        cmds.separator(height=4, style="none")
        cmds.setParent(main_col)

        self._refresh_projects_ui()
        self._on_fill_name_from_selection()
        cmds.showWindow(self.win)

    def _set_status(self, msg):
        if self.ctrl_status and cmds.text(self.ctrl_status, exists=True):
            cmds.text(self.ctrl_status, edit=True, label=msg)

    def _get_selected_project(self):
        if not self.open_projects:
            return None
        idx = cmds.optionMenu(self.ctrl_proj_menu, query=True, select=True) - 1
        if 0 <= idx < len(self.open_projects):
            return self.open_projects[idx]
        return self.open_projects[0]

    def _refresh_projects_ui(self):
        existing_items = cmds.optionMenu(self.ctrl_proj_menu, query=True, itemListLong=True) or []
        for item in existing_items:
            cmds.deleteUI(item)

        self.open_projects = detect_open_unity_projects()
        if self.open_projects:
            for proj in self.open_projects:
                cmds.menuItem(label="{0}  ({1})".format(proj["name"], proj["path"]), parent=self.ctrl_proj_menu)
            cmds.optionMenu(self.ctrl_proj_menu, edit=True, enable=True, select=1)
            cmds.button(self.ctrl_send_btn, edit=True, enable=True)
            self._update_dest_label()
            self._set_status("Found {0} open Unity project(s).".format(len(self.open_projects)))
        else:
            cmds.menuItem(label="(No open Unity project detected)", parent=self.ctrl_proj_menu)
            cmds.optionMenu(self.ctrl_proj_menu, edit=True, enable=False, select=1)
            cmds.button(self.ctrl_send_btn, edit=True, enable=False)
            cmds.text(self.ctrl_dest_label, edit=True, label="Open a Unity project first, then click Refresh.")
            self._set_status("No open Unity project found.")

    def _update_dest_label(self):
        proj = self._get_selected_project()
        if proj:
            dest = norm_path(os.path.join(proj["path"], "Assets", UNITY_SUBFOLDER))
            cmds.text(self.ctrl_dest_label, edit=True, label="Destination: {0}".format(dest))

    def _on_project_changed(self, *_args):
        self._update_dest_label()

    def _on_refresh_projects(self, *_args):
        self._refresh_projects_ui()

    def _on_fill_name_from_selection(self, *_args):
        _, default_name = collect_export_roots_from_selection()
        if default_name:
            cmds.textField(self.ctrl_name_field, edit=True, text=default_name)

    def _on_separate_toggled(self, val):
        cmds.textField(self.ctrl_name_field, edit=True, enable=not bool(val))

    def _on_open_folder(self, *_args):
        proj = self._get_selected_project()
        if not proj:
            self._set_status("No open Unity project selected.")
            return
        dest = os.path.join(proj["path"], "Assets", UNITY_SUBFOLDER)
        if not os.path.isdir(dest):
            os.makedirs(dest)
        os.startfile(os.path.normpath(dest))

    def _on_send(self, *_args):
        self._refresh_projects_ui()
        proj = self._get_selected_project()
        if not proj:
            self._set_status("Blocked: No open Unity project detected.")
            return

        separate = cmds.checkBox(self.ctrl_separate, query=True, value=True)
        asset_name = cmds.textField(self.ctrl_name_field, query=True, text=True).strip()
        if not separate and not asset_name:
            _, default_name = collect_export_roots_from_selection()
            asset_name = default_name
            if asset_name:
                cmds.textField(self.ctrl_name_field, edit=True, text=asset_name)

        exported = send_models_to_unity(
            project_path=proj["path"],
            asset_name=asset_name,
            separate_files=separate,
            smoothing_groups=cmds.checkBox(self.ctrl_smooth, query=True, value=True),
            triangulate=cmds.checkBox(self.ctrl_tri, query=True, value=True),
            tangents=cmds.checkBox(self.ctrl_tangents, query=True, value=True),
            zero_origin=cmds.checkBox(self.ctrl_zero, query=True, value=True),
            unity_scale=cmds.checkBox(self.ctrl_unity_scale, query=True, value=True),
            focus_unity=cmds.checkBox(self.ctrl_focus, query=True, value=True),
        )

        if exported:
            if len(exported) == 1:
                fname = os.path.basename(exported[0])
                self._set_status("Sent '{0}' -> {1}/Assets/{2}".format(fname, proj["name"], UNITY_SUBFOLDER))
            else:
                self._set_status("Sent {0} models -> {1}/Assets/{2}".format(len(exported), proj["name"], UNITY_SUBFOLDER))
        else:
            self._set_status("Transfer canceled: select polygon mesh(es) and ensure Unity is open.")


class M2UBridgeUI(object):
    """Controller wrapper for M2U Bridge UI (UI Pack PySide window with cmds fallback)."""

    def __init__(self):
        self._widget = None
        self._fallback = None

    def show(self):
        self.close()
        if QtWidgets is not None:
            parent = _get_maya_main_window()
            self._widget = _M2UBridgeWindow(parent=parent)
            self._widget.show()
            self._widget.raise_()
            self._widget.activateWindow()
        else:
            self._fallback = _LegacyM2UBridgeUI()
            self._fallback.show()

    def close(self):
        if QtWidgets is not None:
            try:
                for widget in QtWidgets.QApplication.topLevelWidgets():
                    if widget.objectName() == WINDOW_NAME:
                        widget.close()
                        widget.deleteLater()
            except Exception:
                pass
        self._widget = None
        if cmds.window(WINDOW_NAME, exists=True):
            try:
                cmds.deleteUI(WINDOW_NAME, window=True)
            except Exception:
                pass


def show_ui():
    global _UI_INSTANCE
    if _UI_INSTANCE is not None:
        _UI_INSTANCE.close()
    _UI_INSTANCE = M2UBridgeUI()
    _UI_INSTANCE.show()


def close_ui():
    global _UI_INSTANCE
    if _UI_INSTANCE is not None:
        _UI_INSTANCE.close()
        _UI_INSTANCE = None
