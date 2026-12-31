# -*- coding: utf-8 -*-
# Blue Workbench 12 | generated from blue_workbench | Maya Python 3
def _blue_direct(_entry):
    from maya import mel

    import os as _blue_os
    _BLUE_ICON_DIR = _blue_os.path.join(_blue_os.path.dirname(_entry), "icons", "svg")

    import maya.cmds as cmds
    import maya.OpenMayaUI as omui


    try:
        from PySide6 import QtWidgets, QtCore, QtGui
        from shiboken6 import wrapInstance, isValid, getCppPointer
    except ImportError:
        from PySide2 import QtWidgets, QtCore, QtGui
        from shiboken2 import wrapInstance, isValid, getCppPointer
    WORKBENCH_VERSION = "12.0.0"
    def get_maya_main_window():
        """\u83b7\u53d6 Maya \u4e3b\u7a97\u53e3 QMainWindow \u5b9e\u4f8b"""
        cached = getattr(get_maya_main_window,"_main",None)
        if cached is not None and isValid(cached):
            return cached
        ptr = omui.MQtUtil.mainWindow()
        if ptr:
            get_maya_main_window._main = wrapInstance(int(ptr), QtWidgets.QMainWindow)
            return get_maya_main_window._main
        return None


    def exec_menu(menu, global_pos):
        """\u517c\u5bb9 PySide2 / PySide6 \u7684\u83dc\u5355\u5f39\u51fa"""
        if hasattr(menu, "exec"):
            return menu.exec(global_pos)
        return menu.exec_(global_pos)


    def get_event_local_pos(event):
        """\u517c\u5bb9 PySide2 / PySide6 \u83b7\u53d6\u9f20\u6807\u5c40\u90e8\u5750\u6807 (QPoint)"""
        if hasattr(event, "position"):
            return event.position().toPoint()
        return event.pos()


    def get_text_width(font_metrics, text):
        """\u517c\u5bb9 PySide2 / PySide6 \u83b7\u53d6\u6587\u672c\u50cf\u7d20\u5bbd\u5ea6"""
        if hasattr(font_metrics, "horizontalAdvance"):
            return font_metrics.horizontalAdvance(text)
        return font_metrics.width(text)


    def get_screen_available_geometry(global_pos):
        """\u517c\u5bb9 PySide2 / PySide6 \u83b7\u53d6\u5750\u6807\u6240\u5728\u5c4f\u5e55\u53ef\u7528\u533a\u57df"""
        try:
            screen = QtGui.QGuiApplication.screenAt(global_pos)
            if screen is None:
                screen = QtGui.QGuiApplication.primaryScreen()
            if screen is not None:
                return screen.availableGeometry()
        except Exception:
            pass
        return QtCore.QRect(0, 0, 1920, 1080)


    # \u8f7b\u91cf\u77e2\u91cf\u56fe\u6807\uff0c\u4e0d\u4f9d\u8d56\u672c\u5730\u8d44\u6e90\u6216\u5916\u90e8\u5b57\u4f53
    MENU_QSS = """
    QMenu { background:#272e38; color:#e2eaf2; border:1px solid #465364; padding:5px; }
    QMenu::item { padding:6px 24px 6px 14px; border-radius:4px; }
    QMenu::item:selected { background:#315367; color:white; }
    QMenu::item:disabled { color:#91a1b2; }
    QMenu::separator { height:1px; background:#404b58; margin:5px 8px; }
    """
    def blue_menu(parent=None):
        menu = QtWidgets.QMenu(parent)
        menu.setStyleSheet(MENU_QSS)
        return menu


    def glyph(name, color="#dce7f0", size=18):
        theme = {"#dce7f0": "light", "#12232d": "dark", "#59c8ef": "blue"}.get(color)
        if theme:
            path = _blue_os.path.join(_BLUE_ICON_DIR, theme, name + ".svg")
            if _blue_os.path.isfile(path):
                icon = QtGui.QIcon(path)
                if not icon.pixmap(size, size).isNull():
                    return icon
        paths = {
            "batch": ["3 7 3 3 7 3","17 3 21 3 21 7","3 17 3 21 7 21","17 21 21 21 21 17","7 10 14 10 14 17 7 17 7 10","10 7 17 7 17 14"],
            "brand": ["2 8 12 3 22 8 12 13 2 8", "2 12 12 17 22 12", "2 16 12 21 22 16"],
            "dock": ["3 4 21 4 21 20 3 20 3 4", "15 4 15 20"],
            "pop": ["12 5 4 5 4 20 19 20 19 12", "11 13 21 3 14 3", "21 3 21 10"],
            "back": ["10 6 4 12 10 18","4 12 15 12 18 13 20 16 20 19"],
            "library": ["4 4 4 20", "8 4 8 20", "12 4 12 20","16 5 21 19"],
            "capture": ["3 9 3 4 8 4","16 4 21 4 21 9","3 15 3 20 8 20","16 20 21 20 21 15","8 12 16 12","12 8 12 16"],
            "pick": ["5 17 14 8 16 10 7 19 3 21 5 17", "12 6 18 12", "15 7 19 3 21 5 17 9"],
            "focus": ["3 8 3 3 8 3","16 3 21 3 21 8","3 16 3 21 8 21","16 21 21 21 21 16"],
            "all": ["3 9 3 4 8 4","16 4 21 4 21 9","3 15 3 20 8 20","16 20 21 20 21 15","7 9 17 9 17 15 7 15 7 9"],
            "locate": ["15 15 21 21"],
            "layout": ["3 3 10 3 10 10 3 10 3 3","14 3 21 3 21 10 14 10 14 3","3 14 10 14 10 21 3 21 3 14","14 14 21 14 21 21 14 21 14 14"],
            "mini": ["19 5 12 12 12 6","12 12 18 12", "5 5 3 5 3 21 19 21 19 19"],
            "close": ["6 6 18 18","18 6 6 18"], "plus":["5 12 19 12","12 5 12 19"],
            "pin":["7 4 17 4 15 7 15 11 19 15 5 15 9 11 9 7 7 4", "12 15 12 21"],
            "down":["5 9 12 16 19 9"], "up":["5 15 12 8 19 15"],
            "help":["9 9 10 7 13 7 15 9 15 11 12 13 12 14"],
            "restore":["4 10 4 4","4 10 10 10","4 10 7 6 12 4 17 5 20 9 20 14 18 18 14 20 9 20 5 17"],
        }
        pm = QtGui.QPixmap(size * 3, size * 3)
        pm.fill(QtCore.Qt.transparent)
        p = QtGui.QPainter(pm)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        p.scale(size / 8., size / 8.)
        c = QtGui.QColor(color)
        p.setPen(QtGui.QPen(c, 1.8, QtCore.Qt.SolidLine, QtCore.Qt.RoundCap, QtCore.Qt.RoundJoin))
        for path in paths.get(name, []):
            a = list(map(int, path.split()))
            p.drawPolyline(QtGui.QPolygonF([QtCore.QPointF(x, y) for x,y in zip(a[0::2], a[1::2])]))
        if name in ("locate", "focus", "help"):
            x,r = {"locate":(10,7), "focus":(12,4), "help":(12,10)}[name]
            p.drawEllipse(QtCore.QPointF(x,x),r,r)
        p.setPen(QtCore.Qt.NoPen)
        p.setBrush(c)
        if name == "more":
            for x in (4,12,20):
                p.drawEllipse(QtCore.QPointF(x,12),1.7,1.7)
        if name == "help":
            p.drawEllipse(QtCore.QPointF(12,17),1.1,1.1)
        p.end()
        pm.setDevicePixelRatio(3)
        return QtGui.QIcon(pm)


    class BlueButton(QtWidgets.QToolButton):
        def __init__(self, icon, label, tip, action, primary=False, small=False):
            super(BlueButton,self).__init__()
            self.label = label
            self.setAutoRaise(True)
            self.setToolTip(tip)
            self.setAccessibleName(label or tip)
            self.setCursor(QtCore.Qt.PointingHandCursor)
            self.setFocusPolicy(QtCore.Qt.NoFocus)
            self.setToolButtonStyle(QtCore.Qt.ToolButtonTextBesideIcon)
            self.setIconSize(QtCore.QSize(15,15) if small else QtCore.QSize(17,17))
            self.setIcon(glyph(icon, "#12232d" if primary else "#e0eaf2"))
            self.setFixedHeight(21 if small else 28)
            self.setStyleSheet("""
                QToolButton { border:0; border-radius:5px; background:%s; color:%s;
                    padding:0px; font-size:12px; font-weight:500; }
                QToolButton:hover { background:%s; }
                QToolButton:pressed { background:#427895; }
            """ % ("#64cef4" if primary else "transparent", "#12232d" if primary else "#e9eff5",
                   "#98e1fa" if primary else ("#b14752" if icon=="close" else "#455362")))
            self.small = small
            self.full(bool(label))
            self.clicked.connect(lambda checked=False: action())

        def full(self, enabled):
            label = self.label if enabled else ""
            if self.text()!=label:
                self.setText(label)
            width=21 if self.small else (35 + get_text_width(self.fontMetrics(),label) if label else 28)
            if width!=self.minimumWidth() or width!=self.maximumWidth():
                self.setFixedWidth(width)


    class ToolMap(QtWidgets.QWidget):
        """\u72ec\u7acb\u4e8e\u573a\u666f\u6e32\u67d3\u7684\u5c0f\u5730\u56fe\u3002\u53ea\u63cf\u753b\u77e9\u5f62\uff0c\u70b9\u51fb\u6216\u62d6\u52a8\u53ef\u5e73\u79fb\u3002"""
        def __init__(self, view):
            super(ToolMap,self).__init__(view.viewport())
            self.view = view
            self.setFixedSize(164,102)
            self.setCursor(QtCore.Qt.CrossCursor)
            view.scene.changed.connect(self.refresh)
            view.horizontalScrollBar().valueChanged.connect(self.refresh)
            view.verticalScrollBar().valueChanged.connect(self.refresh)
            self.hide()

        def refresh(self,*args):
            if self.isVisible():
                self.update()

        def projection(self):
            box = self.view.mapToScene(self.view.viewport().rect()).boundingRect()
            area = box.united(self.view.scene.itemsBoundingRect())
            ratio = min((self.width()-16)/max(1,area.width()),(self.height()-16)/max(1,area.height()))
            t = QtGui.QTransform()
            t.translate(self.width()*.5, self.height()*.5)
            t.scale(ratio,ratio)
            t.translate(-area.center().x(),-area.center().y())
            return box,t

        def paintEvent(self, event):
            box,t = self.projection()
            p = QtGui.QPainter(self)
            p.setRenderHint(QtGui.QPainter.Antialiasing)
            p.setBrush(QtGui.QColor(21,26,34,238))
            p.setPen(QtGui.QColor("#405365"))
            p.drawRoundedRect(self.rect().adjusted(0,0,-1,-1),7,7)
            p.setPen(QtCore.Qt.NoPen)
            for item in self.view.scene.items(QtCore.Qt.AscendingOrder):
                if item.isVisible():
                    p.setBrush(QtGui.QColor("#4fc6ef" if item.isSelected() else "#4b6274"))
                    p.drawRect(t.mapRect(item.sceneBoundingRect()))
            p.setPen(QtGui.QColor("#85daf4"))
            p.setBrush(QtGui.QColor(70,150,210,35))
            p.drawRect(t.mapRect(box))
            p.end()

        def mousePressEvent(self,event):
            self.inverse = self.projection()[1].inverted()[0]
            self.mouseMoveEvent(event)

        def mouseMoveEvent(self,event):
            if event.buttons() & QtCore.Qt.LeftButton:
                self.view.centerOn(self.inverse.map(QtCore.QPointF(get_event_local_pos(event))))


    class FloatingWorkbenchButton(QtWidgets.QWidget):
        """\u53ef\u81ea\u7531\u62d6\u52a8\u3001\u5355\u51fb\u5373\u53ef\u6062\u590d\u6574\u4e2a\u5de5\u4f5c\u53f0\u7684\u72ec\u7acb\u60ac\u6d6e\u80f6\u56ca\u6309\u94ae"""
        OBJ_NAME = "BlueWBFloatingButton"

        def __init__(self, workbench_win, parent=None):
            super(FloatingWorkbenchButton, self).__init__(parent)
            self.workbench_win = workbench_win
            self.setObjectName(self.OBJ_NAME)
            self.setWindowTitle("\u4e91\u53f0\u60ac\u6d6e\u6309\u94ae")

            self.setWindowFlags(
                QtCore.Qt.Tool
                | QtCore.Qt.FramelessWindowHint
                | QtCore.Qt.WindowDoesNotAcceptFocus
            )
            self.setAttribute(QtCore.Qt.WA_TranslucentBackground, True)
            self.setAttribute(QtCore.Qt.WA_ShowWithoutActivating, True)
            self.setFont(QtGui.QFont("Microsoft YaHei UI",10))

            self._tool_count = 0
            self._hovered = False
            self._pressed = False
            self._is_dragging = False
            self._press_global_pos = None
            self._drag_offset = None
            self._shown_ms = 0
            self._user_saved_pos = None

            self.setCursor(QtCore.Qt.PointingHandCursor)
            self.setToolTip("\u5355\u51fb\u6062\u590d\u5de5\u4f5c\u53f0 | \u6309\u4f4f\u5de6\u952e\u62d6\u62fd\u79fb\u52a8 | \u53f3\u952e\u83dc\u5355")
            self._update_size()

        def mark_just_shown(self):
            self._shown_ms = QtCore.QDateTime.currentMSecsSinceEpoch()
            self._pressed = False
            self._is_dragging = False
            self._hovered = False

        def update_tool_count(self, count):
            self._tool_count = int(count)
            self._update_size()
            self.update()

        def _get_label_text(self):
            if self._tool_count > 0:
                return "\u4e91\u53f0 ({0})".format(self._tool_count)
            return "\u4e91\u53f0"

        def _update_size(self):
            font = QtGui.QFont(self.font())
            font.setBold(True)
            font.setPointSize(10)
            fm = QtGui.QFontMetrics(font)
            text_w = get_text_width(fm, self._get_label_text())
            width = max(116, min(200, int(text_w + 68)))
            self.setFixedSize(width, 40)

        def place_on_screen(self, anchor_global_pos=None):
            """\u4f18\u5148\u6062\u590d\u5230\u7528\u6237\u4e0a\u6b21\u62d6\u62fd\u6446\u653e\u7684\u4f4d\u7f6e\uff0c\u5426\u5219\u5c31\u5730\u51fa\u73b0\u5728\u53cc\u51fb\u9f20\u6807\u4f4d\u7f6e"""
            if self._user_saved_pos is not None:
                target_x = self._user_saved_pos.x()
                target_y = self._user_saved_pos.y()
                ref_pos = self._user_saved_pos
            else:
                ref_pos = anchor_global_pos if anchor_global_pos is not None else QtGui.QCursor.pos()
                target_x = ref_pos.x() - self.width() // 2
                target_y = ref_pos.y() - self.height() // 2

            screen_geo = get_screen_available_geometry(ref_pos)
            clamped_x = max(screen_geo.left() + 8, min(target_x, screen_geo.right() - self.width() - 8))
            clamped_y = max(screen_geo.top() + 8, min(target_y, screen_geo.bottom() - self.height() - 8))
            self.move(clamped_x, clamped_y)

        def enterEvent(self, event):
            self._hovered = True
            self.update()
            super(FloatingWorkbenchButton, self).enterEvent(event)

        def leaveEvent(self, event):
            self._hovered = False
            self.update()
            super(FloatingWorkbenchButton, self).leaveEvent(event)

        def paintEvent(self, event):
            painter = QtGui.QPainter(self)
            painter.setRenderHint(QtGui.QPainter.Antialiasing)

            rect = QtCore.QRectF(self.rect()).adjusted(2.5, 2.5, -2.5, -2.5)
            radius = rect.height() / 2.0

            # \u5916\u5708\u5fae\u9634\u5f71
            shadow_rect = rect.adjusted(-1.0, 1.0, 1.0, 1.5)
            painter.setPen(QtCore.Qt.NoPen)
            painter.setBrush(QtGui.QBrush(QtGui.QColor(0, 0, 0, 95)))
            painter.drawRoundedRect(shadow_rect, radius, radius)

            # \u4e3b\u4f53\u80cc\u666f\u4e0e\u8fb9\u6846
            if self._pressed and not self._is_dragging:
                bg = QtGui.QColor(46, 86, 118, 245)
                border = QtGui.QColor(125, 215, 245)
            elif self._hovered or self._is_dragging:
                bg = QtGui.QColor(56, 102, 138, 245)
                border = QtGui.QColor(102, 204, 238)
            else:
                bg = QtGui.QColor(38, 52, 66, 238)
                border = QtGui.QColor(82, 158, 196)

            painter.setBrush(QtGui.QBrush(bg))
            painter.setPen(QtGui.QPen(border, 1.8))
            painter.drawRoundedRect(rect, radius, radius)

            # \u5de6\u4fa7 6 \u70b9\u62d6\u62fd\u628a\u624b\u56fe\u6807
            grip_color = QtGui.QColor(175, 210, 230, 190 if self._hovered else 130)
            painter.setPen(QtCore.Qt.NoPen)
            painter.setBrush(QtGui.QBrush(grip_color))
            gx = rect.left() + 14.0
            gy = rect.center().y()
            for col in range(2):
                for row in (-1, 0, 1):
                    painter.drawEllipse(QtCore.QPointF(gx + col * 5.0, gy + row * 4.5), 1.4, 1.4)

            # \u4e2d\u95f4\u6807\u9898\u6587\u5b57
            font = QtGui.QFont(painter.font())
            font.setBold(True)
            font.setPointSize(10)
            painter.setFont(font)
            text_rect = QtCore.QRectF(rect.left() + 26.0, rect.top(), rect.width() - 56.0, rect.height())
            painter.setPen(QtGui.QColor(245, 250, 255))
            painter.drawText(text_rect, QtCore.Qt.AlignCenter, self._get_label_text())

            # \u53f3\u4fa7\u5c55\u5f00\u7bad\u5934\u56fe\u6807
            badge_r = QtCore.QRectF(rect.right() - 26.0, rect.center().y() - 9.0, 18.0, 18.0)
            painter.setBrush(QtGui.QBrush(QtGui.QColor(91, 192, 222, 65 if self._hovered else 38)))
            painter.setPen(QtCore.Qt.NoPen)
            painter.drawEllipse(badge_r)

            pen = QtGui.QPen(QtGui.QColor(235, 248, 255), 1.6)
            painter.setPen(pen)
            cx, cy = badge_r.center().x(), badge_r.center().y()
            painter.drawLine(QtCore.QPointF(cx - 3.5, cy + 3.5), QtCore.QPointF(cx + 3.5, cy - 3.5))
            painter.drawLine(QtCore.QPointF(cx - 0.5, cy - 3.5), QtCore.QPointF(cx + 3.5, cy - 3.5))
            painter.drawLine(QtCore.QPointF(cx + 3.5, cy - 3.5), QtCore.QPointF(cx + 3.5, cy + 0.5))

        def mousePressEvent(self, event):
            if event.button() == QtCore.Qt.LeftButton:
                now_ms = QtCore.QDateTime.currentMSecsSinceEpoch()
                if now_ms - self._shown_ms < 220:
                    event.accept()
                    return
                self._pressed = True
                self._is_dragging = False
                self._press_global_pos = QtGui.QCursor.pos()
                self._drag_offset = self._press_global_pos - self.frameGeometry().topLeft()
                self.update()
                event.accept()
            elif event.button() == QtCore.Qt.RightButton:
                self._show_context_menu(QtGui.QCursor.pos())
                event.accept()

        def mouseMoveEvent(self, event):
            if not self._pressed:
                return
            curr_global = QtGui.QCursor.pos()
            if not self._is_dragging:
                threshold = max(5, QtWidgets.QApplication.startDragDistance())
                if (curr_global - self._press_global_pos).manhattanLength() >= threshold:
                    self._is_dragging = True
                    self.setCursor(QtCore.Qt.ClosedHandCursor)
                    self.update()
            if self._is_dragging:
                self.move(curr_global - self._drag_offset)
            event.accept()

        def mouseReleaseEvent(self, event):
            if event.button() == QtCore.Qt.LeftButton and self._pressed:
                was_dragging = self._is_dragging
                self._pressed = False
                self._is_dragging = False
                self.setCursor(QtCore.Qt.PointingHandCursor)
                self.update()

                if was_dragging:
                    self._user_saved_pos = QtCore.QPoint(self.pos())
                    area = get_screen_available_geometry(self.frameGeometry().center())
                    if abs(self.x()-area.left()) < 26:
                        self._user_saved_pos.setX(area.left()+8)
                    elif abs(self.x()+self.width()-area.right()) < 26:
                        self._user_saved_pos.setX(area.right()-self.width()-8)
                    self.place_on_screen()
                    self.workbench_win.save_button_pos()
                else:
                    if self.workbench_win and isValid(self.workbench_win):
                        QtCore.QTimer.singleShot(0, self.workbench_win.restore_from_floating_button)
                event.accept()


        def _show_context_menu(self, global_pos):
            menu = blue_menu(self)
            restore = menu.addAction("\u5c55\u5f00\u5de5\u4f5c\u53f0")
            center = menu.addAction("\u5c45\u4e2d\u6062\u590d")
            menu.addSeparator()
            win = self.workbench_win
            tools = {menu.addAction(c.canvas_view.page_title+"   /   "+c.header_bar.lbl.text()):c for c in win.all_cards()}
            menu.addSeparator()
            detach = menu.addAction("\u5168\u90e8\u5f39\u51fa\u81f3 Maya")
            close = menu.addAction("\u9000\u51fa\u4e91\u53f0")
            res = exec_menu(menu,global_pos)
            menu.deleteLater()
            if not res:
                return
            win.restore_from_floating_button(res==center)
            if res in tools:
                win.focus_target(tools[res])
            elif res==detach:
                win.detach_all()
            elif res==close:
                win.close()


    import re


    # Qt \u7684\u9876\u7ea7\u7a97\u53e3\u4e5f\u5305\u542b Maya \u7684\u6d6e\u52a8\u5de5\u4f5c\u533a\u3002\u6b64\u7c7b\u5bbf\u4e3b\u53ef\u80fd\u540c\u65f6\u5305\u542b\u591a\u4e2a\u9875\u7b7e\u3002
    _BLUE_PANEL_NAMES = (
        "scriptEditorPanel1Window", "polyTexturePlacementPanel1Window",
        "outlinerPanel1Window", "graphEditor1Window", "nodeEditorPanel1Window",
        "hyperShadePanel1Window", "timeEditorPanel1Window", "dopeSheetPanel1Window",
    )
    _BLUE_NATIVE_NAME = re.compile(
        r"^(?:maya|polyTexturePlacementPanel|scriptEditor|commandWindow|colorEditor|"
        r"UV(?:Texture)?Editor|UVToolkit|renderView|spreadSheet|hyperShade|hyperGraph|"
        r"outlinerPanel|graphEditor|nodeEditorPanel|modelPanel|timeEditorPanel|dopeSheetPanel|"
        r"playblastWindow|profilerPanel|shapePanel|nexFloatWindow|toolSettings|attributeEditor|"
        r"channelBoxLayerEditor|pluginManager|preferencesWindow|hotkeyEditor|multilister|"
        r"contentBrowserPanel|componentEditor|renderSettings|unifiedRenderGlobals|"
        r"poly\w+Options|.*(?:Panel|Editor)\d+Window$|.*(?:workspace|dock)Control$)", re.I)
    _BLUE_NATIVE_TITLE = re.compile(
        '^(?:Maya(?:\\s|$)|Script\\s*Editor|UV\\s*(?:Texture\\s*)?Editor|Graph\\s*Editor|Node\\s*Editor|Render\\s*(?:View|Settings|Setup)|Hypershade|Outliner|Time\\s*Editor|Dope\\s*Sheet|Plugin\\s*Manager|Plug-in\\s*Manager|Preferences|Attribute\\s*Editor|Tool\\s*Settings|Channel\\s*Box|\u811a\u672c\u7f16\u8f91\u5668|UV\\s*(?:\u7eb9\u7406)?\u7f16\u8f91\u5668|\u66f2\u7ebf\u56fe?\u7f16\u8f91\u5668|\u8282\u70b9\u7f16\u8f91\u5668|\u6e32\u67d3\u89c6\u56fe|\u6e32\u67d3\u8bbe\u7f6e|\u5927\u7eb2\u89c6\u56fe|\u65f6\u95f4\u7f16\u8f91\u5668|\u63d2\u4ef6\u7ba1\u7406\u5668|\u5c5e\u6027\u7f16\u8f91\u5668|\u5de5\u5177\u8bbe\u7f6e)(?:$|[\\s\\-:\uff1a*\uff08(])', re.I)
    _BLUE_DOCK_NAMES = QtCore.QRegularExpression(
        r"(?i)(?:WorkspaceControl|DockControl|Panel\d+Window|graphEditor\d+Window)$")


    def _blue_workspace(name):
        if not name:
            return False
        try:
            return bool(cmds.workspaceControl(name, query=True, exists=True))
        except (AttributeError, TypeError, RuntimeError):
            return False


    def _blue_host(w):
        return (isinstance(w, QtWidgets.QDockWidget)
                or any(s in w.metaObject().className().lower()
                       for s in ("workspace", "dockwidget", "dockwindow", "dockarea"))
                or w.findChild(QtWidgets.QDockWidget) is not None
                or bool(w.findChildren(QtWidgets.QWidget, _BLUE_DOCK_NAMES)))


    def _blue_native(w):
        if not isinstance(w, QtWidgets.QWidget) or not isValid(w):
            return False
        return (w.objectName() == "BlueWBNativeLink"
                or bool(_BLUE_NATIVE_NAME.match(w.objectName()))
                or bool(_BLUE_NATIVE_TITLE.match(w.windowTitle().strip()))
                or _blue_host(w) or _blue_workspace(w.objectName()))


    def _blue_link_reason(w):
        if _blue_host(w) or _blue_workspace(w.objectName()):
            return "\u4fdd\u7559\u5de5\u4f5c\u533a\u548c\u9875\u7b7e\u5e03\u5c40"
        for child in [w] + w.findChildren(QtWidgets.QWidget):
            if (child.testAttribute(QtCore.Qt.WA_PaintOnScreen)
                    or any(child.inherits(n) for n in (
                        "QOpenGLWidget", "QGLWidget", "QWindowContainer", "QAxWidget",
                        "QQuickWidget", "QWebEngineView"))):
                return "\u4fdd\u7559\u72ec\u7acb\u7ed8\u5236\u533a\u57df"
        return ""


    def _blue_visible_panels():
        """\u6309 workspaceControl \u5b9a\u4f4d\uff0c\u907f\u514d\u5171\u7528\u540c\u4e00\u6d6e\u7a97\u7684\u591a\u4e2a\u539f\u751f\u9875\u7b7e\u76f8\u4e92\u906e\u853d\u3002"""
        for name in _BLUE_PANEL_NAMES:
            if not _blue_workspace(name):
                continue
            try:
                if not cmds.workspaceControl(name, query=True, visible=True):
                    continue
                ptr = omui.MQtUtil.findControl(name)
                panel = wrapInstance(int(ptr), QtWidgets.QWidget) if ptr else None
                title = cmds.workspaceControl(name, query=True, label=True)
                if not isinstance(title, str) or not title.strip():
                    title = name
                yield title, name, panel.window() if panel is not None else None
            except (AttributeError, TypeError, RuntimeError):
                continue


    class _BlueNativeLink(QtWidgets.QWidget):
        """\u7279\u6b8a\u539f\u751f\u7a97\u53e3\u4ecd\u7531 Maya \u6240\u6709\uff0c\u5361\u7247\u53ea\u63d0\u4f9b\u5524\u8d77\u64cd\u4f5c\u3002"""
        def __init__(self, title, reason, target=None, control=None):
            super(_BlueNativeLink, self).__init__()
            self.target, self.control = target, control
            self.setObjectName("BlueWBNativeLink")
            self.setWindowTitle(title + " \xb7 \u5173\u8054")
            self.resize(264, 96)
            layout = QtWidgets.QVBoxLayout(self)
            label = QtWidgets.QLabel("Maya \u539f\u751f\u7a97\u53e3  \xb7  " + reason)
            label.setWordWrap(True)
            label.setStyleSheet("color:#b4c1d3;font-size:12px;")
            layout.addWidget(label)
            button = QtWidgets.QPushButton("\u5524\u8d77\u539f\u7a97\u53e3")
            button.setStyleSheet(
                "QPushButton{background:#225c96;border:1px solid #407eb6;color:white;"
                "border-radius:5px;padding:6px} QPushButton:hover{background:#347bbc}")
            button.clicked.connect(self.reveal)
            layout.addWidget(button)

        def reveal(self):
            if self.control and _blue_workspace(self.control):
                try:
                    cmds.workspaceControl(self.control, edit=True, restore=True)
                    return
                except RuntimeError:
                    pass
            if (self.target is not None and isValid(self.target)
                    and self.target.isWindow() and self.target != get_maya_main_window()):
                if self.target.isMinimized():
                    self.target.showNormal()
                self.target.show()
                self.target.raise_()
                self.target.activateWindow()
            else:
                cmds.warning("\u539f\u7a97\u53e3\u5df2\u5173\u95ed\u6216\u5df2\u505c\u9760\uff0c\u8bf7\u91cd\u65b0\u6253\u5f00\u5e76\u5173\u8054\u3002")


    def remember_window(w):
        return dict(native=_blue_native(w), linked=isinstance(w, _BlueNativeLink),
                    parent=w.parentWidget(), flags=w.windowFlags(), title=w.windowTitle(),
                    geometry=w.saveGeometry(), pos=w.pos(), size=w.size(), state=w.windowState(),
                    minimum=w.minimumSize(), maximum=w.maximumSize(), policy=w.sizePolicy(),
                    modality=w.windowModality(), delete_on_close=w.testAttribute(QtCore.Qt.WA_DeleteOnClose))


    def restore_window(w, state):
        if not isValid(w):
            return
        if state.get("linked"):
            w.reveal()
            w.deleteLater()
            return
        parent = state["parent"]
        if parent is not None and not isValid(parent):
            parent = get_maya_main_window()
        w.hide()
        w.setParent(parent, state["flags"])
        w.setWindowTitle(state["title"])
        w.setWindowModality(state["modality"])
        w.setAttribute(QtCore.Qt.WA_DeleteOnClose, state["delete_on_close"])
        w.setMaximumSize(state["maximum"])
        w.setMinimumSize(state["minimum"])
        w.setSizePolicy(state["policy"])
        if not w.restoreGeometry(state["geometry"]):
            w.resize(state["size"])
            w.move(state["pos"])
        w.setWindowState(state["state"])
        w.show()
        w.raise_()


    class _BluePicker(QtCore.QObject):
        def __init__(self, owner):
            super(_BluePicker, self).__init__(owner)
            self.owner = owner
            self.pending = None
            self.active = False

        def start(self):
            if not self.active:
                self.active = True
                QtWidgets.QApplication.instance().installEventFilter(self)
                QtWidgets.QApplication.setOverrideCursor(QtGui.QCursor(QtCore.Qt.CrossCursor))

        def stop(self):
            if self.active:
                self.active = False
                self.pending = None
                QtWidgets.QApplication.instance().removeEventFilter(self)
                QtWidgets.QApplication.restoreOverrideCursor()

        def eventFilter(self, obj, event):
            if not self.active:
                return False
            kind = event.type()
            if kind == QtCore.QEvent.ApplicationDeactivate:
                self.stop()
                return False
            if kind == QtCore.QEvent.KeyPress and event.key() == QtCore.Qt.Key_Escape:
                self.stop()
                return True
            if kind in (QtCore.QEvent.MouseButtonPress, QtCore.QEvent.MouseButtonDblClick):
                if event.button() != QtCore.Qt.LeftButton:
                    self.stop()
                else:
                    target = QtWidgets.QApplication.widgetAt(QtGui.QCursor.pos())
                    if target is None and isinstance(obj, QtWidgets.QWidget):
                        target = obj
                    self.pending = target.window() if target is not None else None
                return True
            if kind == QtCore.QEvent.MouseButtonRelease and event.button() == QtCore.Qt.LeftButton:
                target = self.pending
                self.stop()
                # \u79bb\u5f00\u9f20\u6807\u4e8b\u4ef6\u5206\u53d1\u6808\u4e4b\u540e\u518d\u6539\u53d8\u76ee\u6807\u7a97\u53e3\u7684\u7236\u7ea7\u3002
                owner = self.owner
                QtCore.QTimer.singleShot(
                    0, lambda: isValid(owner) and owner.isVisible() and owner.capture_widget(target))
                return True
            return False


    class CaptureMixin(object):
        def start_pick(self):
            if not hasattr(self, "_blue_picker"):
                self._blue_picker = _BluePicker(self)
                self.destroyed.connect(self._blue_picker.stop)
            self._blue_picker.start()
            self.notice("\u5de6\u952e\u62fe\u53d6\u72ec\u7acb\u63d2\u4ef6\uff0c\u53f3\u952e\u6216 Esc \u53d6\u6d88\u3002\u539f\u751f\u7a97\u53e3\u8bf7\u4ece\u6355\u83b7\u83dc\u5355\u9009\u62e9\u3002")

        def stop_pick(self):
            if hasattr(self, "_blue_picker"):
                self._blue_picker.stop()

        def is_native_window(self, w):
            return _blue_native(w)

        def _capture_ok(self, w):
            if not isinstance(w, QtWidgets.QWidget) or not isValid(w):
                return False
            if (not w.isWindow() or not w.isVisible() or w.isModal()
                    or not w.windowTitle().strip() or w.graphicsProxyWidget() is not None):
                return False
            if w.windowType() not in (QtCore.Qt.Window, QtCore.Qt.Tool, QtCore.Qt.Dialog):
                return False
            if isinstance(w, (QtWidgets.QMessageBox, QtWidgets.QInputDialog, QtWidgets.QFileDialog,
                              QtWidgets.QColorDialog, QtWidgets.QFontDialog, QtWidgets.QProgressDialog)):
                return False
            if w in (self.window(), get_maya_main_window(), getattr(self, "floating_btn", None)):
                return False
            if w.objectName() in ("MayaWindow", "TAWorkbenchProWindow", "TAWorkbenchFloatingButton"):
                return False
            ancestor = w
            while ancestor is not None:
                if ancestor == self or ancestor.objectName().startswith(("BlueWB", "BlueWorkbench")):
                    return False
                ancestor = ancestor.parentWidget()
            return True

        def _capture_lists(self):
            windows = list(QtWidgets.QApplication.topLevelWidgets())
            try:
                names = cmds.lsUI(windows=True) or []
            except (AttributeError, TypeError, RuntimeError):
                names = []
            for name in names:
                try:
                    ptr = omui.MQtUtil.findWindow(name) or omui.MQtUtil.findControl(name)
                    if ptr:
                        w = wrapInstance(int(ptr), QtWidgets.QWidget)
                        if w is not None and w not in windows:
                            windows.append(w)
                except (AttributeError, TypeError, RuntimeError):
                    continue
            scripts, native = [], []
            for w in windows:
                try:
                    if self._capture_ok(w):
                        (native if _blue_native(w) else scripts).append(w)
                except RuntimeError:
                    continue
            scripts = [w for w in scripts if isValid(w)]
            native = [w for w in native if isValid(w)]
            for group in (scripts, native):
                group.sort(key=lambda w: (w.windowTitle().casefold(), w.objectName()))
            return scripts, native

        def capture_candidates(self, native=False):
            return self._capture_lists()[1 if native else 0]

        def _link_native(self, title, reason, target=None, control=None):
            for card in self.all_cards():
                link = getattr(card, "_keep_alive_widget", None)
                if isinstance(link, _BlueNativeLink) and isValid(link):
                    if (control and control == link.control) or (target is not None and target == link.target):
                        self.focus_target(card)
                        return card
            link = _BlueNativeLink(title, reason, target, control)
            return self._do_capture_widget(link)

        def capture_widget(self, w, native=False):
            try:
                return self._checked_capture(w, native)
            except RuntimeError as error:
                self.notice("\u7a97\u53e3\u5df2\u66f4\u65b0\uff0c\u8bf7\u91cd\u65b0\u9009\u62e9")
                cmds.warning(str(error))
                return None

        def _checked_capture(self, w, native):
            if not self._capture_ok(w):
                self.notice("\u8bf7\u9009\u53d6\u4ecd\u5728\u663e\u793a\u7684\u72ec\u7acb\u5de5\u5177\u7a97\u53e3\u3002")
                return None
            if _blue_native(w) != bool(native):
                self.notice("\u8bf7\u5728\u300c\u6355\u83b7 \u2192 Maya \u539f\u751f\u7a97\u53e3\u300d\u4e2d\u5355\u72ec\u9009\u62e9\u539f\u751f\u5de5\u5177\u3002")
                return None
            reason = _blue_link_reason(w)
            if reason:
                if native:
                    control = w.objectName() if _blue_workspace(w.objectName()) else None
                    return self._link_native(w.windowTitle(), reason, w, control)
                self.notice("\u6b64\u63d2\u4ef6\u5305\u542b\u72ec\u7acb\u7ed8\u5236\u63a7\u4ef6\uff0c\u8bf7\u4fdd\u7559\u4e3a\u72ec\u7acb\u7a97\u53e3\u3002")
                return None
            return self._do_capture_widget(w)

        def capture_all(self, *args):
            self.stop_pick()
            windows = self.capture_candidates(native=False)
            if not windows:
                self.notice("\u6ca1\u6709\u53ef\u6355\u83b7\u7684\u72ec\u7acb\u63d2\u4ef6\u7a97\u53e3")
                return
            self.leave_focus()
            self._batch = True
            count = 0
            try:
                for w in windows:
                    if isValid(w) and self.capture_widget(w) is not None:
                        count += 1
            finally:
                self._batch = False
            if count:
                self.canvas.frame_all_view()
                if self.canvas.get_current_zoom() > 1:
                    self.canvas.reset_zoom_100()
                    self.canvas.centerOn(self.canvas.scene.itemsBoundingRect().center())
                self.canvas.setFocus()
            self.notice("\u5df2\u6355\u83b7 {} \u4e2a\u63d2\u4ef6\uff0c\u8df3\u8fc7 {} \u4e2a".format(count, len(windows) - count))

        def capture_menu(self, anchor=None):
            self.stop_pick()
            scripts, native = self._capture_lists()
            menu = blue_menu(self)
            menu.setToolTipsVisible(True)
            batch = menu.addAction("\u5168\u90e8\u6355\u83b7\u5df2\u6253\u5f00\u7684\u63d2\u4ef6 / \u811a\u672c")
            batch.setEnabled(bool(scripts))
            menu.addSeparator()
            actions = {}
            used = set()
            for w in scripts:
                if not isValid(w):
                    continue
                title = w.windowTitle().strip().replace("&", "&&")
                text = title
                index = 1
                while text in used:
                    index += 1
                    text = "{}  \xb7  {}".format(title, index)
                used.add(text)
                action = menu.addAction(text)
                action.setToolTip(w.objectName() or title)
                actions[action] = (w, False)
            if not scripts:
                menu.addAction("\u5148\u6253\u5f00\u8981\u6355\u83b7\u7684\u63d2\u4ef6\u7a97\u53e3").setEnabled(False)
            menu.addSeparator()
            pick = menu.addAction("\u5438\u7ba1\u62fe\u53d6\u63d2\u4ef6")
            menu.addSeparator()
            special = blue_menu(menu)
            special.setTitle("Maya \u539f\u751f\u7a97\u53e3")
            special.setToolTipsVisible(True)
            menu.addMenu(special)
            controls = {}
            panels = list(_blue_visible_panels())
            for w in native:
                if not isValid(w):
                    continue
                if any(w == host or w.objectName() == name for _, name, host in panels):
                    continue
                reason = _blue_link_reason(w)
                label = "\u5173\u8054" if reason else "\u5d4c\u5165"
                action = special.addAction(label + "  \xb7  " + w.windowTitle().strip().replace("&", "&&"))
                action.setToolTip(reason or "\u5c06\u6b64\u72ec\u7acb\u7a97\u53e3\u5d4c\u5165\u753b\u5e03")
                actions[action] = (w, True)
            # \u5e38\u7528\u539f\u751f\u9762\u677f\u53ef\u80fd\u662f Maya \u4e3b\u7a97\u53e3\u5185\u7684\u6807\u7b7e\uff0c\u800c\u975e\u9876\u7ea7 QWidget\u3002
            for title, name, _ in panels:
                action = special.addAction("\u5173\u8054  \xb7  " + title.replace("&", "&&"))
                action.setToolTip("\u4fdd\u7559\u5de5\u4f5c\u533a\u548c\u9875\u7b7e\u5e03\u5c40")
                controls[action] = (title, name)
            if not special.actions():
                special.addAction("\u8bf7\u5148\u6253\u5f00\u811a\u672c\u7f16\u8f91\u5668\u7b49\u539f\u751f\u7a97\u53e3").setEnabled(False)
            if isinstance(anchor, QtWidgets.QWidget):
                pos = anchor.mapToGlobal(QtCore.QPoint(0, anchor.height() + 4))
            elif isinstance(anchor, QtCore.QPoint):
                pos = anchor
            else:
                pos = QtGui.QCursor.pos()
            chosen = exec_menu(menu, pos)
            if isValid(menu):
                menu.deleteLater()
            if not chosen or not isValid(self):
                return
            if chosen == batch:
                self.capture_all()
            elif chosen == pick:
                self.start_pick()
            elif chosen in actions:
                return self.capture_widget(*actions[chosen])
            elif chosen in controls:
                title, name = controls[chosen]
                return self._link_native(title, "\u4fdd\u7559\u5de5\u4f5c\u533a\u548c\u9875\u7b7e\u5e03\u5c40", control=name)


    class CardResizeHandle(QtWidgets.QWidget):
        """\u9002\u914d\u753b\u5e03\u7f29\u653e\u77e9\u9635\u7684\u53f3\u4e0b\u89d2\u62d6\u62fd\u7f29\u653e\u5668"""
        def __init__(self, proxy_item, frame, min_w=180, min_h=90, parent=None):
            super(CardResizeHandle, self).__init__(parent)
            self.proxy_item = proxy_item
            self.frame = frame
            self.min_w = min_w
            self.min_h = min_h
            self._resizing = False
            self._last_mouse_pos = None

            self.setFixedSize(16, 16)
            self.setCursor(QtCore.Qt.SizeFDiagCursor)
            self.setToolTip("\u62d6\u62fd\u7f29\u653e\u5f53\u524d\u5361\u7247\u5c3a\u5bf8")

        def paintEvent(self, event):
            painter = QtGui.QPainter(self)
            painter.setRenderHint(QtGui.QPainter.Antialiasing)
            pen = QtGui.QPen(QtGui.QColor(130, 130, 130), 1.5)
            painter.setPen(pen)
            for i in range(3):
                offset = 4 + i * 4
                painter.drawLine(16 - offset, 14, 14, 16 - offset)

        def mousePressEvent(self, event):
            if event.button() == QtCore.Qt.LeftButton:
                if getattr(self.proxy_item, "is_pinned", False):
                    cmds.warning("\u8bf7\u5148\u70b9\u51fb\u56fe\u9489\u89e3\u9501\uff0c\u518d\u8c03\u6574\u5c3a\u5bf8")
                    return
                self._resizing = True
                self._last_mouse_pos = QtGui.QCursor.pos()
                self.proxy_item.select_exclusively()
                self.proxy_item.bring_to_front()
                event.accept()

        def mouseMoveEvent(self, event):
            if self._resizing and self.proxy_item.scene() and isValid(self.frame):
                curr_pos = QtGui.QCursor.pos()
                delta = curr_pos - self._last_mouse_pos
                self._last_mouse_pos = curr_pos

                views = self.proxy_item.scene().views()
                zoom_x = views[0].transform().m11() if views else 1.0
                zoom_y = views[0].transform().m22() if views else 1.0

                new_w = max(self.min_w, int(self.frame.width() + delta.x() / (zoom_x * self.proxy_item.scale())))
                new_h = max(self.min_h, int(self.frame.height() + delta.y() / (zoom_y * self.proxy_item.scale())))
                self.frame.resize(new_w, new_h)
                self.proxy_item.resize(new_w, new_h)

                if isinstance(self.proxy_item.parentItem(), ToolGroupItem) and views:
                    views[0].update_group_bounds(self.proxy_item.parentItem())
                event.accept()

        def mouseReleaseEvent(self, event):
            if event.button() == QtCore.Qt.LeftButton:
                self._resizing = False
                event.accept()


    # ==============================================================================
    # 4. \u5de5\u5177\u5361\u7247\u4ee3\u7406\u5c42\u4e0e\u6807\u9898\u680f (\u542b C++ \u6307\u9488\u5b89\u5168\u9632\u62a4)
    # ==============================================================================
    class ToolProxyWidget(QtWidgets.QGraphicsProxyWidget):
        """\u81ea\u5b9a\u4e49\u5de5\u5177\u5361\u7247\u4ee3\u7406\u5c42"""
        _global_z_counter = 1.0

        def __init__(self, frame_widget, canvas_view, parent=None):
            super(ToolProxyWidget, self).__init__(parent)
            self.frame_widget = frame_widget
            self.canvas_view = canvas_view
            self._is_closing = False

            self.setFlag(QtWidgets.QGraphicsItem.ItemIsSelectable, True)
            self.setFlag(QtWidgets.QGraphicsItem.ItemIsFocusable, True)
            self.setCacheMode(QtWidgets.QGraphicsItem.NoCache)

            self._keep_alive_widget = None
            self.orig_title = "Tool"
            self.orig_size = QtCore.QSize(300, 400)
            self.is_pinned = False
            self.header_bar = None
            self.content_layout = None

        def select_exclusively(self, additive=False):
            """\u5c06\u5f53\u524d\u5361\u7247\u8bbe\u4e3a\u552f\u4e00\u9009\u4e2d\u9879\uff0c\u786e\u4fdd\u6309 F \u952e\u80fd\u7cbe\u51c6\u5b9a\u4f4d\u5230\u8be5\u5361\u7247"""
            if self._is_closing or not self.scene():
                return
            if not additive and not self.isSelected():
                self.scene().clearSelection()
            self.setSelected(True)


        def bring_to_front(self):
            if self._is_closing or not self.scene():
                return
            ToolProxyWidget._global_z_counter += 1
            z = ToolProxyWidget._global_z_counter
            if self.parentItem():
                self.parentItem().setZValue(z)
            self.setZValue(z)

        def sceneEvent(self, event):
            if not self._is_closing and event.type() == QtCore.QEvent.GraphicsSceneMousePress:
                additive = bool(event.modifiers() & (QtCore.Qt.ControlModifier | QtCore.Qt.ShiftModifier))
                self.select_exclusively(additive=additive)
                self.bring_to_front()
            return super(ToolProxyWidget, self).sceneEvent(event)

        def itemChange(self, change, value):
            if self._is_closing:
                return super(ToolProxyWidget, self).itemChange(change, value)
            if change == QtWidgets.QGraphicsItem.ItemSelectedHasChanged:
                self.update_border_style(bool(value))
            return super(ToolProxyWidget, self).itemChange(change, value)

        def update_border_style(self, selected=None):
            """\u5b89\u5168\u66f4\u65b0\u8fb9\u6846\u6837\u5f0f\uff1a\u4e25\u683c\u6821\u9a8c C++ QFrame \u6307\u9488\u662f\u5426\u6709\u6548"""
            if self._is_closing:
                return
            if not hasattr(self, "frame_widget") or self.frame_widget is None:
                return
            if not isValid(self.frame_widget):
                return

            try:
                if selected is None:
                    selected = self.isSelected()
                if self.is_pinned:
                    border_col = "#f0ad4e" if selected else "#a67c37"
                    px = 2
                else:
                    border_col = "#5bc0de" if selected else "#3d4a5c"
                    px = 2 if selected else 1
                self.frame_widget.setStyleSheet(
                    "#WorkbenchCard {{ background-color: #383838; border: {0}px solid {1}; border-radius: 6px; }}".format(
                        px, border_col
                    )
                )
            except RuntimeError:
                pass


        def detach_to_maya(self):
            return self.release(False)

        def release(self, destroy=False, gone=False):
            if self._is_closing:
                return False
            self._is_closing = True
            view = self.canvas_view
            win = view.workbench_win
            w = self._keep_alive_widget
            parent = self.parentItem()
            if not gone and w and isValid(w):
                try:
                    w.destroyed.disconnect(self._destroy_hook)
                except (TypeError, RuntimeError):
                    pass
                self.content_layout.removeWidget(w)
                try:
                    if destroy and self.window_state.get("linked"):
                        w.deleteLater()
                    else:
                        restore_window(w, self.window_state)
                except Exception as exc:
                    if isValid(w):
                        w.setParent(self.content_layout.parentWidget(),QtCore.Qt.Widget)
                        self.content_layout.addWidget(w,1)
                        w.destroyed.connect(self._destroy_hook)
                        w.show()
                        self._is_closing = False
                        win.notice("\u65e0\u6cd5\u5f39\u51fa\u5de5\u5177 \xb7 " + str(exc))
                        return False
                if destroy and not self.window_state.get("linked") and isValid(w):
                    if w.close():
                        if not self.window_state.get("native") and isValid(w):
                            w.deleteLater()
                    else:
                        win.notice("\u5de5\u5177\u53d6\u6d88\u4e86\u5173\u95ed\uff0c\u5df2\u4fdd\u7559\u4e3a\u72ec\u7acb\u7a97\u53e3")
            self._keep_alive_widget = None
            self.setFlag(QtWidgets.QGraphicsItem.ItemIsSelectable, False)
            self.setParentItem(None)
            if self.scene():
                self.scene().removeItem(self)
            if parent and isValid(parent):
                view.update_group_bounds(parent)
            # \u4ee3\u7406\u62e5\u6709\u5916\u6846\u3002\u7531 Qt \u7edf\u4e00\u91ca\u653e\uff0c\u907f\u514d\u5728\u4fe1\u53f7\u56de\u8c03\u5185\u9500\u6bc1\u6807\u9898\u680f\u3002
            self.deleteLater()
            if win and isValid(win) and not win._shutting_down:
                if win._target is self:
                    win.leave_focus()
                win.sync_ui_state()
            return True


    class ToolTitleBar(QtWidgets.QWidget):
        def __init__(self, proxy_item, title_text, content_container, frame):
            super(ToolTitleBar,self).__init__()
            self.proxy_item = proxy_item
            self.content_container = content_container
            self.frame = frame
            self.is_collapsed = False
            self.expanded_size = None
            self._is_dragging = False
            self.setObjectName("BlueWBHeader")
            self.setFont(QtGui.QFont("Microsoft YaHei UI",9))
            self.setAttribute(QtCore.Qt.WA_StyledBackground,True)
            self.setFixedHeight(28)
            layout = QtWidgets.QHBoxLayout(self)
            layout.setContentsMargins(8,2,4,2)
            layout.setSpacing(2)
            self.lbl = QtWidgets.QLabel(title_text)
            self.lbl.setSizePolicy(QtWidgets.QSizePolicy.Ignored,QtWidgets.QSizePolicy.Preferred)
            self.lbl.setTextFormat(QtCore.Qt.PlainText)
            self.lbl.setStyleSheet("color:#ecf3fa; font-size:12px; font-weight:600; background:transparent; border:none")
            self.lbl.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents)
            layout.addWidget(self.lbl,1)
            def button(name, tip, fn):
                b = BlueButton(name,"",tip,fn,small=True)
                layout.addWidget(b)
                return b
            self.btn_pin = button("pin","\u9501\u5b9a\u6216\u89e3\u9501\u4f4d\u7f6e", self.toggle_pin)
            self.btn_collapse = button("up","\u6298\u53e0\u6216\u5c55\u5f00 \xb7 \u53cc\u51fb\u6807\u9898\u680f", self.toggle_collapse)
            self.btn_detach = button("pop","\u5f39\u51fa\u81f3 Maya",proxy_item.detach_to_maya)
            button("close","\u5173\u95ed\u5de5\u5177\u7a97\u53e3\uff0c\u5173\u8054\u5361\u53ea\u79fb\u9664\u5361\u7247", self.close_tool)
            self.update_header_style()

        def update_header_style(self):
            color = "#725334" if self.proxy_item.is_pinned else ("#384453" if self.is_collapsed else "#32495f")
            self.setStyleSheet("#BlueWBHeader { background:"+color+"; border-top-left-radius:5px; border-top-right-radius:5px; }")
            self.btn_pin.setIcon(glyph("pin","#ffcf73" if self.proxy_item.is_pinned else "#c5d8e6",15))
            self.btn_collapse.setIcon(glyph("down" if self.is_collapsed else "up",size=15))

        def toggle_pin(self):
            self.proxy_item.is_pinned = not self.proxy_item.is_pinned
            self.update_header_style()
            self.proxy_item.update_border_style()

        def close_tool(self):
            self.proxy_item.release(True)

        def toggle_collapse(self):
            if self.proxy_item._is_closing or not isValid(self.frame):
                return
            self.is_collapsed = not self.is_collapsed
            if self.is_collapsed:
                self.expanded_size = self.frame.size()
                self.content_container.hide()
                title_h = self.height()
                title_h += 4
                self.frame.setMaximumHeight(title_h)
                self.frame.resize(self.expanded_size.width(), title_h)
                self.proxy_item.resize(self.expanded_size.width(), title_h)
                self.btn_collapse.setIcon(glyph("down",size=15))
            else:
                self.frame.setMaximumHeight(16777215)
                self.content_container.show()
                if self.expanded_size:
                    self.frame.resize(self.expanded_size)
                    self.proxy_item.resize(self.expanded_size.width(), self.expanded_size.height())
                self.btn_collapse.setIcon(glyph("up",size=15))

            self.update_header_style()

            if isinstance(self.proxy_item.parentItem(), ToolGroupItem) and self.proxy_item.canvas_view:
                self.proxy_item.canvas_view.update_group_bounds(self.proxy_item.parentItem())

        def mouseDoubleClickEvent(self, event):
            if event.button() == QtCore.Qt.LeftButton:
                self.toggle_collapse()
                event.accept()

        def mousePressEvent(self, event):
            if event.button() == QtCore.Qt.LeftButton:
                additive = bool(event.modifiers() & (QtCore.Qt.ControlModifier | QtCore.Qt.ShiftModifier))
                self.proxy_item.select_exclusively(additive=additive)
                self.proxy_item.canvas_view.setFocus()
                self.proxy_item.clearFocus()
                self.proxy_item.bring_to_front()
                if not self.proxy_item.is_pinned:
                    self._is_dragging = True
                    self._last_mouse_pos = QtGui.QCursor.pos()
                event.accept()
            elif event.button() == QtCore.Qt.RightButton:
                self.proxy_item.select_exclusively(additive=False)
                self._show_card_context_menu(QtGui.QCursor.pos())
                event.accept()


        def _show_card_context_menu(self, global_pos):
            card = self.proxy_item
            view = card.canvas_view
            win = view.workbench_win
            menu = blue_menu(self)
            focus = menu.addAction("\u805a\u7126\u6b64\u5de5\u5177    F")
            rename = menu.addAction("\u91cd\u547d\u540d\u5361\u7247")
            pin = menu.addAction("\u89e3\u9501\u4f4d\u7f6e" if card.is_pinned else "\u9501\u5b9a\u4f4d\u7f6e")
            zoom = menu.addMenu("\u754c\u9762\u6bd4\u4f8b")
            sizes = {}
            for value in (50, 67, 75, 85, 100, 110, 125, 150, 175, 200):
                a = zoom.addAction(str(value)+"%")
                a.setCheckable(True)
                a.setChecked(round(card.scale()*100)==value)
                sizes[a] = value/100.
            move = menu.addMenu("\u79fb\u52a8\u5230\u5176\u4ed6\u9875")
            pages = {move.addAction(c.page_title):c for c in win.canvases() if c is not view}
            new = move.addAction("\u65b0\u5efa\u9875\u2026")
            ungroup = menu.addAction("\u4ece\u5206\u7ec4\u79fb\u51fa") if card.parentItem() else None
            menu.addSeparator()
            win.card_library_menu(menu,card)
            detach = menu.addAction("\u5f39\u51fa\u81f3 Maya")
            res = exec_menu(menu,global_pos)
            menu.deleteLater()
            if not res or not isValid(card) or card._is_closing:
                return
            if res==focus:
                win.focus_target(card)
            elif res==rename:
                name,ok=QtWidgets.QInputDialog.getText(win,"\u91cd\u547d\u540d","\u5de5\u5177\u540d\u79f0",QtWidgets.QLineEdit.Normal,self.lbl.text())
                if ok and name.strip():
                    self.lbl.setText(name.strip())
            elif res==pin:
                self.toggle_pin()
            elif res in sizes:
                card.setScale(sizes[res])
                if card.parentItem():
                    view.update_group_bounds(card.parentItem())
                if win._target is card:
                    win.refit()
            elif res in pages or res==new:
                target = pages.get(res) or win.new_page()
                if target:
                    win.move_card(card,target)
                    win.activate_page(target)
                    target.frame_all_view()
            elif res==ungroup:
                view.remove_member(card)
            elif res==detach:
                card.detach_to_maya()
            win.sync_ui_state()

        def mouseMoveEvent(self, event):
            if self._is_dragging and self.proxy_item.scene():
                now = QtGui.QCursor.pos()
                delta = now - self._last_mouse_pos
                self._last_mouse_pos = now
                view = self.proxy_item.canvas_view
                step = QtCore.QPointF(delta) / view.get_current_zoom()
                view.move_selection(self.proxy_item,step)
                event.accept()

        def mouseReleaseEvent(self, event):
            if event.button()==QtCore.Qt.LeftButton and self._is_dragging:
                self._is_dragging = False
                view = self.proxy_item.canvas_view
                if view and view.snap_to_grid:
                    grid = view.grid_snap_size
                    pos = self.proxy_item.scenePos()
                    dest = QtCore.QPointF(round(pos.x()/grid)*grid,round(pos.y()/grid)*grid)
                    view.move_selection(self.proxy_item,dest-pos)
                event.accept()

    # ==============================================================================
    # 5. \u667a\u80fd\u6253\u7ec4\u5bb9\u5668
    # ==============================================================================
    class ToolGroupItem(QtWidgets.QGraphicsRectItem):
        """\u53ef\u91cd\u547d\u540d\u3001\u53ef\u6362\u80a4\u7684\u667a\u80fd\u6253\u7ec4\u6846"""
        COLOR_THEMES = {
            "\u79d1\u6280\u84dd (Blue)": QtGui.QColor(70, 130, 180),
            "\u7fe1\u7fe0\u7eff (Green)": QtGui.QColor(60, 150, 95),
            "\u7425\u73c0\u6a59 (Orange)": QtGui.QColor(190, 120, 50),
            "\u6697\u591c\u7d2b (Purple)": QtGui.QColor(130, 85, 170),
            "\u6731\u7802\u7ea2 (Red)": QtGui.QColor(180, 70, 70),
            "\u6781\u7b80\u7070 (Gray)": QtGui.QColor(120, 125, 130),
        }

        def __init__(self, rect, title="\u65b0\u5efa\u5de5\u5177\u7ec4 (\u53cc\u51fb\u6539\u540d)", canvas_view=None, parent=None):
            super(ToolGroupItem, self).__init__(rect, parent)
            self.canvas_view = canvas_view
            self.group_title = title
            self.theme_color = QtGui.QColor(70, 130, 180)

            self.setFlag(QtWidgets.QGraphicsItem.ItemIsMovable, True)
            self.setFlag(QtWidgets.QGraphicsItem.ItemIsSelectable, True)
            self.setFlag(QtWidgets.QGraphicsItem.ItemSendsGeometryChanges, True)
            self.setZValue(-1.0)


            self.is_collapsed = False

        @property
        def is_pinned(self):
            return any(c.is_pinned for c in self.childItems() if isinstance(c,ToolProxyWidget))

        def toggle_collapse(self):
            self.is_collapsed = not self.is_collapsed
            for c in self.childItems():
                c.setVisible(not self.is_collapsed)
            self.canvas_view.update_group_bounds(self)
            self.canvas_view.workbench_win.sync_ui_state()

        def mousePressEvent(self,event):
            if event.button()==QtCore.Qt.LeftButton and event.pos().y()<=self.rect().top()+30 and event.pos().x()<=self.rect().left()+31:
                self.toggle_collapse()
                event.accept()
                return
            if self.is_pinned and event.button()==QtCore.Qt.LeftButton:
                self.scene().clearSelection()
                self.setSelected(True)
                event.accept()
                return
            super(ToolGroupItem,self).mousePressEvent(event)
        def paint(self, painter, option, widget=None):
            painter.setRenderHint(QtGui.QPainter.Antialiasing)
            r = self.rect()

            bg_color = QtGui.QColor(self.theme_color.red(), self.theme_color.green(), self.theme_color.blue(), 22)
            painter.setBrush(QtGui.QBrush(bg_color))

            if self.isSelected():
                pen = QtGui.QPen(QtGui.QColor(91, 192, 222, 255), 2.5, QtCore.Qt.DashLine)
            else:
                border_c = QtGui.QColor(self.theme_color.red(), self.theme_color.green(), self.theme_color.blue(), 190)
                pen = QtGui.QPen(border_c, 2.0, QtCore.Qt.DashLine)

            painter.setPen(pen)
            painter.drawRoundedRect(r, 8, 8)

            header_rect = QtCore.QRectF(r.left(), r.top(), r.width(), 30.0)
            header_c = QtGui.QColor(self.theme_color.red(), self.theme_color.green(), self.theme_color.blue(), 150)
            painter.setPen(QtCore.Qt.NoPen)
            painter.setBrush(QtGui.QBrush(header_c))
            painter.drawRoundedRect(header_rect, 7, 7)

            painter.setPen(QtGui.QColor(255, 255, 255, 240))
            font = painter.font()
            font.setBold(True)
            font.setPointSize(10)
            painter.setFont(font)
            text_rect = header_rect.adjusted(12, 0, -12, 0)
            child_count = len([c for c in self.childItems() if isinstance(c, ToolProxyWidget)])
            painter.drawText(
                text_rect,
                QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter,
                ("\u25b6   " if self.is_collapsed else "\u25bc   ") + "{0}   \xb7   {1}".format(self.group_title, child_count)
            )

        def mouseDoubleClickEvent(self, event):
            if event.button() == QtCore.Qt.LeftButton:
                if event.pos().y() <= self.rect().top() + 30.0:
                    new_title, ok = QtWidgets.QInputDialog.getText(
                        None, "\u91cd\u547d\u540d\u5de5\u5177\u7ec4", "\u8bf7\u8f93\u5165\u65b0\u7684\u5206\u7ec4\u540d\u79f0:", QtWidgets.QLineEdit.Normal, self.group_title
                    )
                    if ok and new_title.strip():
                        self.group_title = new_title.strip()
                        self.update()
                        if self.canvas_view and self.canvas_view.workbench_win:
                            self.canvas_view.workbench_win.sync_ui_state()
                    event.accept()
                    return
            super(ToolGroupItem, self).mouseDoubleClickEvent(event)

        def mouseReleaseEvent(self, event):
            super(ToolGroupItem, self).mouseReleaseEvent(event)
            if self.canvas_view and self.canvas_view.snap_to_grid and not self.is_pinned:
                grid_snap = self.canvas_view.grid_snap_size
                pos = self.pos()
                snapped_x = round(pos.x() / grid_snap) * grid_snap
                snapped_y = round(pos.y() / grid_snap) * grid_snap
                self.setPos(snapped_x, snapped_y)


    class InfiniteCanvas(QtWidgets.QGraphicsView):
        """\u65e0\u9650\u7f29\u653e\u5e73\u79fb\u753b\u5e03"""
        zoom_changed = QtCore.Signal(float)

        def __init__(self, workbench_win=None, parent=None):
            super(InfiniteCanvas, self).__init__(parent)
            self.workbench_win = workbench_win
            self.scene = QtWidgets.QGraphicsScene(self)
            self.setScene(self.scene)

            self.setRenderHint(QtGui.QPainter.Antialiasing)
            self.setTransformationAnchor(QtWidgets.QGraphicsView.AnchorUnderMouse)
            self.setResizeAnchor(QtWidgets.QGraphicsView.AnchorUnderMouse)
            self.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
            self.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
            self.setViewportUpdateMode(QtWidgets.QGraphicsView.BoundingRectViewportUpdate)
            self.scene.setSceneRect(-500000, -500000, 1000000, 1000000)

            self.setDragMode(QtWidgets.QGraphicsView.RubberBandDrag)
            self.setFocusPolicy(QtCore.Qt.StrongFocus)

            self.snap_to_grid = True
            self.grid_snap_size = 25.0
            self.min_zoom = 0.08
            self.max_zoom = 2.50

            self._is_panning = False
            self._space_pressed = False
            self._last_pan_pos = None


            self.setFrameShape(QtWidgets.QFrame.NoFrame)
            self.setAcceptDrops(True)
            self.init_overlays()
        def get_current_zoom(self):
            return self.transform().m11()

        def drawBackground(self, painter, rect):
            super(InfiniteCanvas, self).drawBackground(painter, rect)
            painter.fillRect(rect, QtGui.QColor(27, 32, 39))

            zoom = self.get_current_zoom()
            minor_step = 25
            major_step = 125

            left = int(rect.left()) - (int(rect.left()) % minor_step)
            top = int(rect.top()) - (int(rect.top()) % minor_step)

            if zoom > 0.45:
                minor_lines = []
                x = left
                while x < rect.right():
                    if x % major_step != 0:
                        minor_lines.append(QtCore.QLineF(x, rect.top(), x, rect.bottom()))
                    x += minor_step
                y = top
                while y < rect.bottom():
                    if y % major_step != 0:
                        minor_lines.append(QtCore.QLineF(rect.left(), y, rect.right(), y))
                    y += minor_step
                painter.setPen(QtGui.QPen(QtGui.QColor(33, 39, 47), 1))
                painter.drawLines(minor_lines)

            major_left = int(rect.left()) - (int(rect.left()) % major_step)
            major_top = int(rect.top()) - (int(rect.top()) % major_step)
            major_lines = []
            x = major_left
            while x < rect.right():
                major_lines.append(QtCore.QLineF(x, rect.top(), x, rect.bottom()))
                x += major_step
            y = major_top
            while y < rect.bottom():
                major_lines.append(QtCore.QLineF(rect.left(), y, rect.right(), y))
                y += major_step
            painter.setPen(QtGui.QPen(QtGui.QColor(41, 49, 59), 1.2))
            painter.drawLines(major_lines)

            origin_pen = QtGui.QPen(QtGui.QColor(50, 66, 80, 140), 1.8)
            painter.setPen(origin_pen)
            if rect.left() <= 0 <= rect.right():
                painter.drawLine(QtCore.QLineF(0, rect.top(), 0, rect.bottom()))
            if rect.top() <= 0 <= rect.bottom():
                painter.drawLine(QtCore.QLineF(rect.left(), 0, rect.right(), 0))

        # --- \u6253\u7ec4\u4e0e\u89e3\u7ec4 ---
        def group_selected(self):
            items = self.scene.selectedItems()
            valid_items = [i for i in items if isinstance(i, ToolProxyWidget)]

            if len(valid_items) < 2:
                cmds.warning("\u8bf7\u81f3\u5c11\u6846\u9009 2 \u4e2a\u5de5\u5177\u5361\u7247\u624d\u80fd\u6253\u7ec4\uff01")
                return

            group = ToolGroupItem(QtCore.QRectF(0, 0, 100, 100), title="\u5de5\u5177\u5206\u7ec4 (\u53cc\u51fb\u6539\u540d)", canvas_view=self)
            self.scene.addItem(group)

            base_pos = valid_items[0].scenePos()
            group.setPos(base_pos)

            for item in valid_items:
                self.remove_member(item)
                scene_pos = item.scenePos()
                item.setParentItem(group)
                item.setPos(group.mapFromScene(scene_pos))
                item.setSelected(False)

            self.update_group_bounds(group)
            group.setSelected(True)
            if self.workbench_win:
                self.workbench_win.sync_ui_state()

        def ungroup_selected(self):
            items = self.scene.selectedItems()
            groups_to_delete = set()

            for item in items:
                if isinstance(item, ToolGroupItem):
                    groups_to_delete.add(item)
                elif isinstance(item, ToolProxyWidget) and isinstance(item.parentItem(), ToolGroupItem):
                    groups_to_delete.add(item.parentItem())

            for group in groups_to_delete:
                for child in list(group.childItems()):
                    scene_pos = child.scenePos()
                    child.setParentItem(None)
                    child.show()
                    child.setPos(scene_pos)
                    child.setSelected(True)
                self.scene.removeItem(group)

            if self.workbench_win:
                self.workbench_win.sync_ui_state()

        def update_group_bounds(self, group_item):
            children = [c for c in group_item.childItems() if isinstance(c, ToolProxyWidget) and not c._is_closing]
            if not children:
                if group_item.scene():
                    self.scene.removeItem(group_item)
                return

            rect = QtCore.QRectF()
            for child in children:
                child_rect = child.mapToParent(child.boundingRect()).boundingRect()
                rect = rect.united(child_rect)

            rect.adjust(-22, -44, 22, 22)
            if group_item.is_collapsed:
                rect.setHeight(32)
                rect.setWidth(max(180,min(rect.width(),340)))
            group_item.setRect(rect)
            group_item.update()

        # --- \u53f3\u952e\u4e0a\u4e0b\u6587\u83dc\u5355 ---

        def contextMenuEvent(self, event):
            item_under = self.itemAt(event.pos())
            if isinstance(item_under, ToolProxyWidget):
                super(InfiniteCanvas, self).contextMenuEvent(event)
                return


            menu = blue_menu(self)

            target_group = item_under if isinstance(item_under, ToolGroupItem) else None
            act_rename_grp = None
            theme_actions = {}

            if target_group:
                target_group.setSelected(True)
                menu.addAction("\u5c55\u5f00\u5206\u7ec4" if target_group.is_collapsed else "\u6298\u53e0\u5206\u7ec4",target_group.toggle_collapse)
                act_rename_grp = menu.addAction("\u91cd\u547d\u540d\u5206\u7ec4: {0}".format(target_group.group_title))
                color_menu = menu.addMenu("\u5207\u6362\u5206\u7ec4\u4e3b\u9898\u8272")
                for name, col in ToolGroupItem.COLOR_THEMES.items():
                    a = color_menu.addAction(name)
                    theme_actions[a] = col
                menu.addSeparator()

            action_float_btn = menu.addAction("\u7f29\u5c0f\u5de5\u4f5c\u53f0\u4e3a\u60ac\u6d6e\u6309\u94ae (\u53cc\u51fb\u7a7a\u767d\u5904)")
            menu.addSeparator()
            self.workbench_win.add_align_menu(menu)
            action_group = menu.addAction("\u6253\u7ec4\u9009\u4e2d\u7684\u5361\u7247 (Ctrl+G)")
            action_ungroup = menu.addAction("\u62c6\u89e3\u9009\u4e2d\u7684\u7ec4 (Ctrl+Shift+G)")
            menu.addSeparator()

            action_collapse_all = menu.addAction("\u5168\u90e8\u6298\u53e0\u5361\u7247")
            action_expand_all = menu.addAction("\u5168\u90e8\u5c55\u5f00\u5361\u7247")
            action_layout = menu.addAction("\u4e00\u952e\u77e9\u9635\u6392\u7248\u6574\u7406")
            action_frame_sel = menu.addAction("\u6309\u5217\u8868\u805a\u7126\u4e0b\u4e00\u4e2a\u63d2\u4ef6 (F)")
            action_frame_all = menu.addAction("\u6846\u663e\u5168\u90e8\u63d2\u4ef6\u89c6\u56fe (Shift+F)")
            action_reset_zoom = menu.addAction("\u91cd\u7f6e\u7f29\u653e\u4e3a 100% (Home)")
            menu.addSeparator()
            action_eject_all = menu.addAction("\u5f39\u51fa\u672c\u9875\u5de5\u5177\u81f3 Maya")
            action_clear = menu.addAction("\u5173\u95ed\u672c\u9875\u6240\u6709\u5de5\u5177\u2026")

            action = exec_menu(menu, QtGui.QCursor.pos())
            menu.deleteLater()
            if not action:
                return

            if action == action_float_btn and self.workbench_win:
                self.workbench_win.minimize_to_floating_button(QtGui.QCursor.pos())
            elif act_rename_grp and action == act_rename_grp:
                new_title, ok = QtWidgets.QInputDialog.getText(
                    self, "\u91cd\u547d\u540d\u5de5\u5177\u7ec4", "\u8bf7\u8f93\u5165\u65b0\u7684\u5206\u7ec4\u540d\u79f0:", QtWidgets.QLineEdit.Normal, target_group.group_title
                )
                if ok and new_title.strip():
                    target_group.group_title = new_title.strip()
                    target_group.update()
                    if self.workbench_win:
                        self.workbench_win.sync_ui_state()
            elif action in theme_actions and target_group:
                target_group.theme_color = theme_actions[action]
                target_group.update()
            elif action == action_group:
                self.group_selected()
            elif action == action_ungroup:
                self.ungroup_selected()
            elif action == action_collapse_all:
                self.set_all_cards_collapsed(True)
            elif action == action_expand_all:
                self.set_all_cards_collapsed(False)
            elif action == action_layout:
                self.auto_layout_cards()
            elif action == action_frame_sel:
                self.frame_selected_or_hovered()
            elif action == action_frame_all:
                self.frame_all_view()
            elif action == action_reset_zoom:
                self.reset_zoom_100()
            elif action == action_eject_all:
                self.detach_all_cards()
            elif action == action_clear:
                self.clear_all_cards()


        def set_all_cards_collapsed(self, collapse_state):
            for item in self.scene.items():
                if isinstance(item, ToolProxyWidget) and not item._is_closing and item.header_bar:
                    if item.header_bar.is_collapsed != collapse_state:
                        item.header_bar.toggle_collapse()


        def move_selection(self, anchor, step):
            moved = set()
            for item in self.scene.selectedItems() if anchor.isSelected() else [anchor]:
                if isinstance(item, ToolProxyWidget) and not item.is_pinned:
                    item.moveBy(step.x(),step.y())
                    if item.parentItem():
                        moved.add(item.parentItem())
            for group in moved:
                self.update_group_bounds(group)

        def remove_member(self, item):
            group = item.parentItem()
            if group:
                pos = item.scenePos()
                item.setParentItem(None)
                item.setPos(pos)
                item.show()
                self.update_group_bounds(group)

        def align(self,mode):
            cards = [c for c in self.scene.selectedItems() if isinstance(c,ToolProxyWidget)
                     and not c.is_pinned and c.isVisible()]
            if len(cards)<2:
                self.workbench_win.notice("\u8bf7\u6846\u9009\u81f3\u5c11\u4e24\u4e2a\u672a\u9501\u5b9a\u7684\u5de5\u5177")
                return
            horizontal = mode in ("\u5de6\u5bf9\u9f50","\u53f3\u5bf9\u9f50","\u6c34\u5e73\u7b49\u8ddd")
            axis = (lambda r:r.left()) if horizontal else (lambda r:r.top())
            size = (lambda r:r.width()) if horizontal else (lambda r:r.height())
            cards.sort(key=lambda c:axis(c.sceneBoundingRect()))
            rects = [c.sceneBoundingRect() for c in cards]
            start = axis(rects[0])
            end = max(axis(r)+size(r) for r in rects)
            gap = max(0,(end-start-sum(map(size,rects)))/(len(cards)-1))
            for card,rect in zip(cards,rects):
                diff = (end-size(rect) if mode in ("\u53f3\u5bf9\u9f50","\u4e0b\u5bf9\u9f50") else start)-axis(rect)
                card.moveBy(diff if horizontal else 0, 0 if horizontal else diff)
                if mode.endswith("\u7b49\u8ddd"):
                    start += size(rect)+gap
                if card.parentItem():
                    self.update_group_bounds(card.parentItem())

        def auto_layout_cards(self):
            self.workbench_win.leave_focus()
            items = [x for x in reversed(self.scene.items()) if not x.parentItem()]
            fixed = [x.sceneBoundingRect() for x in items if getattr(x,"is_pinned",False)]
            movable = [x for x in items if not getattr(x,"is_pinned",False)]
            area = sum((x.sceneBoundingRect().width()+24)*(x.sceneBoundingRect().height()+24) for x in movable)
            ratio = self.width()/max(1,self.height())
            limit = max(260,(area * ratio)**.5)
            left = top = bottom = 0.
            for item in movable:
                rect = item.sceneBoundingRect()
                width,height = rect.width(),rect.height()
                while True:
                    if left and left+width>limit:
                        left,top = 0.,bottom+24
                    trial = QtCore.QRectF(left,top,width,height)
                    hits = [r for r in fixed if trial.intersects(r.adjusted(-23,-23,23,23))]
                    if not hits:
                        break
                    left = max(r.right() for r in hits)+24
                    if left+width>limit:
                        bottom = max(bottom,min(r.bottom() for r in hits))
                item.moveBy(left-rect.left(),top-rect.top())
                left += width+24
                bottom = max(bottom,top+height)
            self.frame_all_view()

        def detach_all_cards(self):
            """\u5c06\u753b\u5e03\u5185\u6240\u6709\u5361\u7247\u5b89\u5168\u5f39\u51fa\u56de Maya \u684c\u9762"""
            cards = [item for item in list(self.scene.items()) if isinstance(item, ToolProxyWidget) and not item._is_closing]
            for card in cards:
                card.detach_to_maya()
            for grp in [item for item in list(self.scene.items()) if isinstance(item, ToolGroupItem)]:
                self.update_group_bounds(grp)
            if self.workbench_win:
                self.workbench_win.sync_ui_state()

        def clear_all_cards(self):
            cards = [item for item in list(self.scene.items()) if isinstance(item, ToolProxyWidget) and not item._is_closing]
            if not cards:
                return
            res = cmds.confirmDialog(
                title="\u786e\u8ba4\u6e05\u7a7a\u9500\u6bc1",
                message="\u5373\u5c06\u5f7b\u5e95\u5173\u95ed\u5e76\u9500\u6bc1\u753b\u5e03\u5185\u7684 {0} \u4e2a\u63d2\u4ef6\u7a97\u53e3\u3002\n\u82e5\u60f3\u4fdd\u7559\u5b83\u4eec\uff0c\u8bf7\u9009\u62e9 [\u5168\u90e8\u5f39\u51fa\u8fd8\u539f]\uff01".format(len(cards)),
                button=["\u5168\u90e8\u5f39\u51fa\u8fd8\u539f", "\u5f7b\u5e95\u9500\u6bc1", "\u53d6\u6d88"],
                defaultButton="\u5168\u90e8\u5f39\u51fa\u8fd8\u539f",
                cancelButton="\u53d6\u6d88",
                dismissString="\u53d6\u6d88"
            )
            if res == "\u5168\u90e8\u5f39\u51fa\u8fd8\u539f":
                self.detach_all_cards()
            elif res == "\u5f7b\u5e95\u9500\u6bc1":
                for card in cards:
                    if card.header_bar:
                        card.header_bar.close_tool()
                for grp in [item for item in list(self.scene.items()) if isinstance(item, ToolGroupItem)]:
                    self.update_group_bounds(grp)

        def reset_zoom_100(self):
            self.resetTransform()
            self.zoom_changed.emit(1.0)


        def focus_on_item(self, target_item):
            self.workbench_win.focus_target(target_item)

        def frame_selected_or_hovered(self):
            self.workbench_win.focus_next()

        def fit_items(self,items,pad=24):
            rect = QtCore.QRectF()
            for item in items:
                if item.isVisible():
                    rect = rect.united(item.sceneBoundingRect())
            if rect.isEmpty():
                self.reset_zoom_100()
                self.centerOn(0,0)
                return
            self.fitInView(rect.adjusted(-pad,-pad,pad,pad),QtCore.Qt.KeepAspectRatio)
            self._clamp_zoom()
            self.centerOn(rect.center())

        def frame_all_view(self):
            self.workbench_win.leave_focus()
            self.fit_items(self.scene.items())

        def _clamp_zoom(self):
            curr_zoom = self.get_current_zoom()
            if curr_zoom < self.min_zoom:
                factor = self.min_zoom / curr_zoom
                self.scale(factor, factor)
            elif curr_zoom > self.max_zoom:
                factor = self.max_zoom / curr_zoom
                self.scale(factor, factor)
            self.zoom_changed.emit(self.get_current_zoom())


        def is_typing_in_text_widget(self):
            return self.workbench_win.typing()

        def resizeEvent(self,event):
            super(InfiniteCanvas,self).resizeEvent(event)
            if hasattr(self,"mini_map"):
                self.place_overlays()
                win = self.workbench_win
                if win._target is not None and win.canvas is self and not win._fitting:
                    win._refit_timer.start(30)

        def place_overlays(self):
            w,h=self.viewport().width(),self.viewport().height()
            self.mini_map.move(w-self.mini_map.width()-13,h-self.mini_map.height()-13)
            self.mini_map.setVisible(bool(self.map_enabled and w>370 and h>245 and self.scene.items()
                                          and not self.workbench_win._target))
            self.intro.setGeometry(0,max(0,(h-184)//2),w,min(184,h))
            self.intro.setVisible(not self.scene.items() and w>=190 and h>=160)
            self.intro_text.setVisible(w>=330)
            self.intro_title.setVisible(w>=220)

        def init_overlays(self):
            self.map_enabled = False
            self.mini_map = ToolMap(self)
            self.intro = QtWidgets.QWidget(self.viewport())
            self.intro.setStyleSheet('font-family:"Microsoft YaHei UI";')
            col = QtWidgets.QVBoxLayout(self.intro)
            col.setContentsMargins(0,2,0,2)
            col.setSpacing(7)
            col.setAlignment(QtCore.Qt.AlignCenter)
            logo = QtWidgets.QLabel()
            logo.setPixmap(glyph("brand","#69d1f6",36).pixmap(36,36))
            col.addWidget(logo,0,QtCore.Qt.AlignHCenter)
            self.intro_title = QtWidgets.QLabel("\u628a\u5e38\u7528\u5de5\u5177\u653e\u5230\u8fd9\u91cc")
            self.intro_title.setStyleSheet("font-size:18px;font-weight:bold;color:#e3edf6")
            col.addWidget(self.intro_title,0,QtCore.Qt.AlignHCenter)
            self.intro_text=QtWidgets.QLabel("\u62fe\u53d6\u5df2\u6253\u5f00\u7684\u7a97\u53e3\uff0c\u6216\u62d6\u5165 .py / .mel \u811a\u672c")
            self.intro_text.setStyleSheet("font-size:12px;color:#a4b3c3")
            col.addWidget(self.intro_text,0,QtCore.Qt.AlignHCenter)
            col.addSpacing(6)
            row = QtWidgets.QHBoxLayout()
            row.setAlignment(QtCore.Qt.AlignCenter)
            win=self.workbench_win
            row.addWidget(BlueButton("pick","\u62fe\u53d6\u7a97\u53e3","\u5728 Maya \u4e2d\u5355\u51fb\u4e00\u4e2a\u811a\u672c\u7a97\u53e3",win.start_pick,True))
            row.addWidget(BlueButton("library","\u63d2\u4ef6\u5e93","\u7ba1\u7406\u811a\u672c\u4e0e\u5e03\u5c40",win.show_library))
            col.addLayout(row)
            self.restore_btn = BlueButton("restore","\u6062\u590d\u4e0a\u6b21\u5e03\u5c40","\u590d\u7528\u5df2\u6253\u5f00\u7684\u5de5\u5177\uff0c\u81ea\u52a8\u542f\u52a8\u5df2\u5173\u8054\u7684\u811a\u672c",win.restore_last_layout)
            col.addWidget(self.restore_btn,0,QtCore.Qt.AlignHCenter)
            self.restore_btn.setVisible(bool(win._library.get("last")))
            self.place_overlays()

        def dragEnterEvent(self,event):
            if self.workbench_win.accept_scripts(event):
                return
            super(InfiniteCanvas,self).dragEnterEvent(event)

        def dragMoveEvent(self,event):
            if not self.workbench_win.accept_scripts(event):
                super(InfiniteCanvas,self).dragMoveEvent(event)

        def dropEvent(self,event):
            if not self.workbench_win.accept_scripts(event,True):
                super(InfiniteCanvas,self).dropEvent(event)

        def keyPressEvent(self, event):
            if self.is_typing_in_text_widget():
                super(InfiniteCanvas, self).keyPressEvent(event)
                return

            if event.key() == QtCore.Qt.Key_Space and not event.isAutoRepeat():
                self._space_pressed = True
                self.setCursor(QtCore.Qt.OpenHandCursor)
                event.accept()
            elif event.key() == QtCore.Qt.Key_F and event.modifiers() in (QtCore.Qt.NoModifier, QtCore.Qt.ShiftModifier):
                if not event.isAutoRepeat():
                    self.frame_all_view() if event.modifiers() == QtCore.Qt.ShiftModifier else self.frame_selected_or_hovered()
                event.accept()
            elif event.key() == QtCore.Qt.Key_A and event.modifiers() == QtCore.Qt.NoModifier:
                self.workbench_win.show_locator()
                event.accept()
            elif event.key() == QtCore.Qt.Key_Home:
                self.reset_zoom_100()
                event.accept()
            elif event.key() == QtCore.Qt.Key_G and (event.modifiers() & QtCore.Qt.ControlModifier):
                if event.modifiers() & QtCore.Qt.ShiftModifier:
                    self.ungroup_selected()
                else:
                    self.group_selected()
                event.accept()
            else:
                super(InfiniteCanvas, self).keyPressEvent(event)

        def keyReleaseEvent(self, event):
            if event.key() == QtCore.Qt.Key_Space and not event.isAutoRepeat():
                self._space_pressed = False
                if not self._is_panning:
                    self.setCursor(QtCore.Qt.ArrowCursor)
                event.accept()
            else:
                super(InfiniteCanvas, self).keyReleaseEvent(event)

        def wheelEvent(self, event):


            pos = get_event_local_pos(event)
            item = self.itemAt(pos)
            if isinstance(item,ToolProxyWidget) and not (event.modifiers() & QtCore.Qt.ControlModifier):
                QtWidgets.QGraphicsView.wheelEvent(self,event)
                event.accept()
                return
            if hasattr(event, "angleDelta"):
                delta = event.angleDelta().y()
            else:
                delta = event.delta()

            if delta == 0:
                return

            curr_zoom = self.get_current_zoom()
            step = 1.15 if delta > 0 else (1.0 / 1.15)
            target_zoom = max(self.min_zoom, min(self.max_zoom, curr_zoom * step))
            factor = target_zoom / curr_zoom

            if abs(factor - 1.0) > 1e-4:
                self.scale(factor, factor)
                self.zoom_changed.emit(self.get_current_zoom())
            event.accept()

        def mouseDoubleClickEvent(self, event):
            """\u53cc\u51fb\u753b\u5e03\u7a7a\u767d\u5904 \u2192 \u6574\u4e2a\u5de5\u4f5c\u53f0\u7f29\u5c0f\u4e3a\u53ef\u79fb\u52a8\u60ac\u6d6e\u6309\u94ae"""
            if event.button() == QtCore.Qt.LeftButton and not self._space_pressed:
                view_pos = get_event_local_pos(event)
                items_at_pos = self.items(view_pos)

                # \u5224\u5b9a\u662f\u5426\u70b9\u5728\u753b\u5e03\u7a7a\u767d\u533a\u57df\uff08\u65e0\u63d2\u4ef6\u5361\u7247\uff0c\u4e14\u672a\u70b9\u5728\u5206\u7ec4\u6807\u9898\u680f\u4e0a\uff09
                hit_card = any(isinstance(i, ToolProxyWidget) for i in items_at_pos)
                hit_group_header = False
                if not hit_card:
                    scene_pos = self.mapToScene(view_pos)
                    for item in items_at_pos:
                        if isinstance(item, ToolGroupItem):
                            grp_local = item.mapFromScene(scene_pos)
                            if grp_local.y() <= item.rect().top() + 30.0:
                                hit_group_header = True
                                break

                if not hit_card and not hit_group_header and self.workbench_win:
                    click_global = QtGui.QCursor.pos()
                    QtCore.QTimer.singleShot(
                        0, lambda p=click_global: self.workbench_win.minimize_to_floating_button(p)
                    )
                    event.accept()
                    return

            super(InfiniteCanvas, self).mouseDoubleClickEvent(event)

        def mousePressEvent(self, event):
            is_alt = bool(event.modifiers() & QtCore.Qt.AltModifier)
            if (
                event.button() == QtCore.Qt.MiddleButton
                or (self._space_pressed and event.button() == QtCore.Qt.LeftButton)
                or (is_alt and event.button() in (QtCore.Qt.LeftButton, QtCore.Qt.MiddleButton))
            ):
                self._is_panning = True
                self._last_pan_pos = get_event_local_pos(event)
                self.setCursor(QtCore.Qt.ClosedHandCursor)
                event.accept()
            else:
                super(InfiniteCanvas, self).mousePressEvent(event)

        def mouseMoveEvent(self, event):
            if self._is_panning:
                curr_pos = get_event_local_pos(event)
                delta = curr_pos - self._last_pan_pos
                self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - delta.x())
                self.verticalScrollBar().setValue(self.verticalScrollBar().value() - delta.y())
                self._last_pan_pos = curr_pos
                event.accept()
            else:
                super(InfiniteCanvas, self).mouseMoveEvent(event)

        def mouseReleaseEvent(self, event):
            if self._is_panning:
                self._is_panning = False
                self.setCursor(QtCore.Qt.OpenHandCursor if self._space_pressed else QtCore.Qt.ArrowCursor)
                event.accept()
            else:
                super(InfiniteCanvas, self).mouseReleaseEvent(event)


        def _on_captured_widget_destroyed(self, card):
            if (isValid(self) and isValid(card) and not card._is_closing
                    and isValid(self.workbench_win) and not self.workbench_win._shutting_down):
                card.release(gone=True)

        def add_tool_widget(self, title_text, qt_widget, pos_x=0, pos_y=0, orig_w=None, orig_h=None):
            """\u5c06\u4efb\u610f QWidget \u5c01\u88c5\u4e3a\u5de5\u4f5c\u53f0\u5361\u7247"""
            for item in self.scene.items():
                if isinstance(item, ToolProxyWidget) and not item._is_closing and item._keep_alive_widget == qt_widget:
                    cmds.warning("\u7a97\u53e3 [{0}] \u5df2\u7ecf\u5728\u5de5\u4f5c\u53f0\u4e2d\u4e86\uff01".format(title_text))
                    self.focus_on_item(item)
                    return item

            orig_w = max(126, int(orig_w or qt_widget.width() or 320))
            orig_h = max(24, int(orig_h or qt_widget.height() or 380))

            frame = QtWidgets.QFrame()
            frame.setObjectName("WorkbenchCard")

            main_layout = QtWidgets.QVBoxLayout(frame)
            main_layout.setContentsMargins(2, 2, 2, 2)
            main_layout.setSpacing(0)

            content_container = QtWidgets.QWidget()
            content_layout = QtWidgets.QVBoxLayout(content_container)
            content_layout.setContentsMargins(2, 2, 2, 0)
            content_layout.setSpacing(0)

            proxy = ToolProxyWidget(frame, canvas_view=self)
            proxy._keep_alive_widget = qt_widget
            proxy.orig_title = qt_widget.windowTitle() or title_text
            proxy.orig_size = QtCore.QSize(orig_w, orig_h)
            proxy.content_layout = content_layout

            proxy.window_state = remember_window(qt_widget)
            proxy._destroy_hook = lambda obj=None,p=proxy: p.canvas_view._on_captured_widget_destroyed(p) if isValid(p) else None
            qt_widget.destroyed.connect(proxy._destroy_hook)

            clean_title = title_text.split(" [")[0] if " [" in title_text else title_text
            header = ToolTitleBar(proxy, clean_title, content_container, frame)
            proxy.header_bar = header
            main_layout.addWidget(header, 0)

            qt_widget.setParent(content_container, QtCore.Qt.Widget)
            content_layout.addWidget(qt_widget, 1)
            qt_widget.show()

            bottom_layout = QtWidgets.QHBoxLayout()
            bottom_layout.setContentsMargins(4, 0, 1, 1)
            bottom_layout.addStretch()
            grip = CardResizeHandle(proxy, frame, min_w=126, min_h=56)
            bottom_layout.addWidget(grip)
            content_layout.addLayout(bottom_layout)

            main_layout.addWidget(content_container, 1)
            frame.resize(orig_w + 8, orig_h + 51)

            proxy.setWidget(frame)
            proxy.geometryChanged.connect(lambda p=proxy: p.canvas_view.workbench_win.card_resized(p))
            proxy.update_border_style(False)
            self.scene.addItem(proxy)

            if self.snap_to_grid:
                pos_x = round(pos_x / self.grid_snap_size) * self.grid_snap_size
                pos_y = round(pos_y / self.grid_snap_size) * self.grid_snap_size

            proxy.setPos(pos_x, pos_y)
            proxy.select_exclusively()
            proxy.bring_to_front()

            if self.workbench_win:
                self.workbench_win.sync_ui_state()
            return proxy


    class _BlueLocatorDelegate(QtWidgets.QStyledItemDelegate):
        """\u4e00\u6b21\u7ed8\u5236\u6574\u884c\u3002\u63d2\u4ef6\u7a97\u53e3\u4fdd\u7559\u5728\u753b\u5e03\u4e0a\uff0c\u4e0d\u7528\u518d\u751f\u6210\u7f29\u7565\u56fe\u3002"""

        def sizeHint(self, option, index):
            return QtCore.QSize(100, max(50, 2 * option.fontMetrics.height() + 10))

        def paint(self, painter, option, index):
            painter.save()
            painter.setRenderHint(QtGui.QPainter.Antialiasing)
            r = option.rect.adjusted(3, 1, -3, -1)
            selected = bool(option.state & QtWidgets.QStyle.State_Selected)
            hover = bool(option.state & QtWidgets.QStyle.State_MouseOver)
            if selected or hover:
                painter.setPen(QtCore.Qt.NoPen)
                painter.setBrush(QtGui.QColor("#294859" if selected else "#2b323d"))
                painter.drawRoundedRect(r, 5, 5)

            title = index.data()
            crumb = index.data(QtCore.Qt.UserRole)
            label = index.data(QtCore.Qt.UserRole + 1)
            accent = {"\u5206\u7ec4": "#acc2ff", "\u539f\u751f": "#efc587"}.get(label, "#59c8ef")
            font = QtGui.QFont(option.font)
            font.setPixelSize(12)
            painter.setFont(font)
            badge = QtCore.QRect(r.left() + 10, r.center().y() - 10, 36, 22)
            bg = QtGui.QColor(accent)
            bg.setAlpha(30)
            painter.setPen(QtCore.Qt.NoPen)
            painter.setBrush(bg)
            painter.drawRoundedRect(badge, 4, 4)
            painter.setPen(QtGui.QColor(accent))
            painter.drawText(badge, QtCore.Qt.AlignCenter, label)
            if selected:
                painter.setPen(QtGui.QColor("#8dd9f4"))
                painter.drawText(r.adjusted(0, 0, -12, 0),
                                 QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter, "Enter")
            text = r.adjusted(57, 0, -56 if selected else -10, 0)
            text.setHeight(r.height() // 2)
            flags = QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter
            painter.setPen(QtGui.QColor("#a7b7c6"))
            painter.drawText(text.translated(0, text.height() - 2), flags,
                             painter.fontMetrics().elidedText(crumb, QtCore.Qt.ElideRight, text.width()))
            font.setPixelSize(14)
            font.setBold(selected)
            painter.setFont(font)
            painter.setPen(QtGui.QColor("#f0f6fc"))
            painter.drawText(text.translated(0, 2), flags,
                             painter.fontMetrics().elidedText(title, QtCore.Qt.ElideMiddle, text.width()))
            painter.restore()


    def _blue_place_panel(panel, owner, width, height):
        anchor = owner.mapToGlobal(owner.rect().center()) if owner.isVisible() else QtGui.QCursor.pos()
        area = get_screen_available_geometry(anchor).adjusted(12, 12, -12, -12)
        panel.resize(min(width, area.width()), min(height, area.height()))
        panel.move(max(area.left(), min(anchor.x() - panel.width() // 2, area.right() - panel.width())),
                   max(area.top(), min(anchor.y() - panel.height() // 2, area.bottom() - panel.height())))


    class _BlueLocator(QtWidgets.QDialog):
        def __init__(self, owner):
            super(_BlueLocator, self).__init__(owner, QtCore.Qt.Popup | QtCore.Qt.FramelessWindowHint)
            self.setObjectName("BlueWBLocator")
            self.setWindowTitle("\u5feb\u901f\u5b9a\u4f4d")
            self.setAttribute(QtCore.Qt.WA_DeleteOnClose)
            self.owner = owner
            self._composing = False
            self._rows = self._collect(owner)
            self.setStyleSheet("""
                QDialog#BlueWBLocator { background: #20252d; border: 1px solid #486477; }
                QLabel { color: #afbfce; background: transparent; font-size: 12px; }
                QLabel#BlueWBLocationTitle { color: #e6edf4; font-size: 15px; font-weight: bold; }
                QLineEdit { background: #1b2027; color: #e6edf4; border: 1px solid #59c8ef;
                            border-radius: 5px; padding: 7px 9px; font-size: 14px;
                            selection-background-color: #326481; }
                QListWidget { border: none; outline: none; background: transparent; font-size: 13px; }
            """)
            layout = QtWidgets.QVBoxLayout(self)
            layout.setContentsMargins(12, 12, 12, 10)
            layout.setSpacing(8)
            header = QtWidgets.QHBoxLayout()
            title = QtWidgets.QLabel("\u5feb\u901f\u5b9a\u4f4d")
            title.setObjectName("BlueWBLocationTitle")
            header.addWidget(title)
            header.addStretch()
            self.count_label = QtWidgets.QLabel()
            header.addWidget(self.count_label)
            layout.addLayout(header)
            self.query = QtWidgets.QLineEdit()
            self.query.setPlaceholderText("\u641c\u7d22\u63d2\u4ef6\u3001\u5206\u7ec4\u6216\u9875\u7b7e\u2026")
            self.query.setClearButtonEnabled(True)
            layout.addWidget(self.query)
            self.results = QtWidgets.QListWidget()
            self.results.setFocusPolicy(QtCore.Qt.NoFocus)
            self.results.setMouseTracking(True)
            self.results.setCursor(QtCore.Qt.PointingHandCursor)
            self.results.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
            self.results.setVerticalScrollMode(QtWidgets.QAbstractItemView.ScrollPerPixel)
            self.results.setUniformItemSizes(True)
            self.results.setItemDelegate(_BlueLocatorDelegate(self.results))
            layout.addWidget(self.results, 1)
            self.empty = QtWidgets.QLabel()
            self.empty.setAlignment(QtCore.Qt.AlignCenter)
            self.empty.setWordWrap(True)
            layout.addWidget(self.empty, 1)
            layout.addWidget(QtWidgets.QLabel("\u2191 \u2193 \u9009\u62e9      Enter \u5b9a\u4f4d      Esc \u53d6\u6d88"))
            self.query.installEventFilter(self)
            self.query.textChanged.connect(self._filter)
            self.query.returnPressed.connect(self._activate)
            self.results.itemClicked.connect(self._activate)
            self._filter("")
            _blue_place_panel(self, owner, 452, 117 + max(2, min(8, len(self._rows))) * 51)

        @staticmethod
        def _collect(owner):
            rows = []
            for idx, page in enumerate(owner.canvases()):
                for item in page.scene.items():
                    alias = ""
                    path = [page.page_title]
                    if isinstance(item, ToolProxyWidget) and not item._is_closing:
                        title = item.header_bar.lbl.text() if item.header_bar else item.orig_title
                        alias = item.orig_title
                        parent = item.parentItem()
                        if isinstance(parent, ToolGroupItem):
                            path.append(parent.group_title)
                        widget = item._keep_alive_widget
                        native = widget and isValid(widget) and owner.is_native_window(widget)
                        kind = "\u539f\u751f" if native else "\u63d2\u4ef6"
                        if item.header_bar and item.header_bar.is_collapsed:
                            path.append("\u5df2\u6298\u53e0")
                        if item.is_pinned:
                            path.append("\u5df2\u9501\u5b9a")
                    elif isinstance(item, ToolGroupItem):
                        title = item.group_title
                        kind = "\u5206\u7ec4"
                        path.append("%d \u4e2a\u5de5\u5177" % sum(isinstance(c, ToolProxyWidget) for c in item.childItems()))
                    else:
                        continue
                    crumb = "  /  ".join(path)
                    key = (kind == "\u539f\u751f", idx, kind == "\u5206\u7ec4", title.casefold(), id(item))
                    words = " ".join([title, alias, crumb, kind]).casefold()
                    rows.append((key, words, item, title, crumb, kind))
            return sorted(rows, key=lambda row: row[0])

        def _filter(self, text):
            words = text.casefold().split()
            self._targets = []
            self.results.clear()
            for key, haystack, target, title, crumb, kind in self._rows:
                if not all(w in haystack for w in words):
                    continue
                choice = QtWidgets.QListWidgetItem(title)
                choice.setData(QtCore.Qt.UserRole, crumb)
                choice.setData(QtCore.Qt.UserRole + 1, kind)
                self.results.addItem(choice)
                self._targets.append(target)
            self.results.setVisible(bool(self._targets))
            self.empty.setVisible(not self._targets)
            self.empty.setText("\u627e\u4e0d\u5230\u5339\u914d\u9879\uff0c\u8bd5\u8bd5\u66f4\u77ed\u7684\u5173\u952e\u8bcd\u3002" if self._rows else
                               "\u753b\u5e03\u4e0a\u8fd8\u6ca1\u6709\u63d2\u4ef6\u3002\n\u5148\u7528\u300c\u6355\u83b7\u300d\u6dfb\u52a0\u7a97\u53e3\uff0c\u6216\u4ece\u63d2\u4ef6\u5e93\u542f\u52a8\u5de5\u5177\u3002")
            self.count_label.setText("%d / %d" % (len(self._targets), len(self._rows)))
            if self._targets:
                self.results.setCurrentRow(0)
                self.results.scrollToTop()

        def eventFilter(self, obj, event):
            if obj is self.query:
                if event.type() == QtCore.QEvent.InputMethod:
                    self._composing = bool(event.preeditString())
                if not self._composing and event.type() == QtCore.QEvent.KeyPress:
                    if event.key() == QtCore.Qt.Key_Escape:
                        self.close()
                        return True
                    if event.key() in (QtCore.Qt.Key_Down, QtCore.Qt.Key_Up):
                        step = 1 if event.key() == QtCore.Qt.Key_Down else -1
                        if self._targets:
                            row = (self.results.currentRow() + step) % len(self._targets)
                            self.results.setCurrentRow(row)
                        return True
            return super(_BlueLocator, self).eventFilter(obj, event)

        def _activate(self, clicked=None):
            row = self.results.row(clicked) if clicked is not None else self.results.currentRow()
            if self._composing or not (0 <= row < len(self._targets)):
                return
            owner = self.owner
            target = self._targets[row]
            self.close()
            if isValid(owner) and isValid(target) and target.scene() and not getattr(target, "_is_closing", False):
                owner.focus_target(target)


    class LocatorMixin(object):
        def hovered_card(self, pos):
            view = self.canvas
            local = view.viewport().mapFromGlobal(pos)
            item = view.itemAt(local) if view.viewport().rect().contains(local) else None
            while item and not isinstance(item, ToolProxyWidget):
                item = item.parentItem()
            return item

        def focus_next(self):
            # \u5171\u7528\u5b9a\u4f4d\u5217\u8868\u7684\u6392\u5e8f\u3002\u8df3\u8fc7\u5206\u7ec4\uff0c\u5207\u9875\u548c\u6539\u53d8 Z \u987a\u5e8f\u90fd\u4e0d\u6539\u53d8\u5faa\u73af\u3002
            cards = [r[2] for r in _BlueLocator._collect(self) if isinstance(r[2], ToolProxyWidget)]
            if not cards:
                self.notice("\u8fd8\u6ca1\u6709\u5de5\u5177\uff0c\u8bf7\u5148\u6355\u83b7\u6216\u4ece\u63d2\u4ef6\u5e93\u542f\u52a8")
                return
            pos = QtGui.QCursor.pos()
            view = self.canvas
            hovered = self.hovered_card(pos)
            current = self._target
            moved = (pos - getattr(self, "_focus_cursor", pos)).manhattanLength() > 4
            if hovered in cards and hovered is not current and (current not in cards or moved):
                target = hovered
            elif current in cards:
                target = cards[(cards.index(current) + 1) % len(cards)]
            else:
                target = next((c for c in cards if c.canvas_view is view and c.isSelected()), cards[0])
            self.focus_target(target)

        def show_locator(self):
            locator = getattr(self, "_locator", None)
            if locator and isValid(locator) and locator.isVisible():
                locator.query.setFocus()
                locator.query.selectAll()
                return
            self._locator = locator = _BlueLocator(self)
            locator.show()
            locator.raise_()
            locator.activateWindow()
            locator.query.setFocus()

        def show_help(self):
            dlg = getattr(self, "_help_panel", None)
            if dlg and isValid(dlg) and dlg.isVisible():
                dlg.raise_()
                dlg.activateWindow()
                return
            self._help_panel = dlg = QtWidgets.QDialog(self, QtCore.Qt.Tool |
                                                        QtCore.Qt.WindowTitleHint |
                                                        QtCore.Qt.WindowCloseButtonHint)
            dlg.setAttribute(QtCore.Qt.WA_DeleteOnClose)
            dlg.setObjectName("BlueWBHelp")
            dlg.setWindowTitle("Blue \u4e91\u53f0  \xb7  \u4f7f\u7528\u5e2e\u52a9")
            dlg.setStyleSheet("""
                QDialog#BlueWBHelp { background: #20252d; }
                QTabWidget::pane { background: #292f39; border: 1px solid #3a4350; }
                QTabBar::tab { background: #20252d; color: #a7b7c6; padding: 8px 12px;
                                font-size: 13px; border-bottom: 2px solid transparent; }
                QTabBar::tab:hover { color: #e6edf4; }
                QTabBar::tab:selected { color: #59c8ef; border-bottom-color: #59c8ef; }
                QScrollArea, QWidget#BlueWBHelpPage { background: #292f39; border: none; }
                QLabel { color: #e6edf4; background: transparent; font-size: 13px; }
                QLabel#BlueWBHelpKey { color: #8edcfa; background: #203340; border-radius: 4px;
                                       padding: 4px 7px; font-weight: bold; }
            """)
            body = QtWidgets.QVBoxLayout(dlg)
            body.setContentsMargins(12, 8, 12, 12)
            tabs = QtWidgets.QTabWidget()
            body.addWidget(tabs)
            chapters = (
                ("\u5feb\u901f\u4e0a\u624b", (
                    ("\u6355\u83b7", "\u70b9\u300c\u5168\u6355\u83b7\u300d\u6536\u96c6\u5168\u90e8\u53ef\u5d4c\u5165\u7684\u72ec\u7acb\u63d2\u4ef6\u7a97\u53e3\uff0c\u7a84\u7a97\u53e3\u4e2d\u53ef\u4ece\u300c\u6355\u83b7\u300d\u83dc\u5355\u4f7f\u7528\u3002\u4e5f\u80fd\u7528\u5438\u7ba1\u70b9\u9009\u5355\u4e2a\u7a97\u53e3\uff0cEsc \u53d6\u6d88\u3002"),
                    ("A  \u5feb\u901f\u5b9a\u4f4d", "\u5217\u51fa\u5404\u9875\u7684\u5de5\u5177\u548c\u5206\u7ec4\u3002\u8f93\u5165\u540d\u79f0\u3001\u5206\u7ec4\u6216\u9875\u7b7e\u540d\uff0c\u7528 \u2191 \u2193 \u9009\u62e9\uff0c\u6309 Enter \u5b9a\u4f4d\u3002\u4e5f\u53ef\u4ee5\u76f4\u63a5\u5355\u51fb\u3002"),
                    ("F  \u805a\u7126", "\u9f20\u6807\u505c\u5728\u63d2\u4ef6\u4e0a\u6309 F \u76f4\u63a5\u805a\u7126\uff0c\u65e0\u9700\u70b9\u51fb\u3002\u8fde\u7eed\u6309 F \u6309\u5b9a\u4f4d\u5217\u8868\u987a\u5e8f\u5faa\u73af\uff0c\u8df3\u8fc7\u5206\u7ec4\u3002Esc \u8fd4\u56de\uff0cShift + F \u5168\u89c8\u3002"),
                    ("\u6d6e\u52a8\u7a97\u53e3", "\u7528 F \u805a\u7126\u5355\u4e2a\u63d2\u4ef6\uff0c\u6216\u6309 A \u9009\u4e2d\u5b83\uff0c\u4e91\u53f0\u4f1a\u8d34\u5408\u63d2\u4ef6\u5c3a\u5bf8\u3002\u5de5\u5177\u592a\u5927\u65f6\uff0c\u4f1a\u6309\u5c4f\u5e55\u53ef\u7528\u7a7a\u95f4\u7f29\u5c0f\u3002"),
                    ("\u4fa7\u680f\u505c\u9760", "\u9876\u90e8\u300c\u505c\u9760\u300d\u53ef\u9009\u62e9\u5de6\u4fa7\u3001\u53f3\u4fa7\u6216\u6d6e\u52a8\u3002\u505c\u9760\u65f6\uff0c\u5b9a\u4f4d\u53ea\u8c03\u6574\u753b\u5e03\u89c6\u56fe\uff0c\u4fa7\u680f\u4fdd\u6301\u539f\u6709\u5c3a\u5bf8\u3002"),
                    ("\u6536\u8d77\u4e91\u53f0", "\u53cc\u51fb\u9876\u90e8\u7a7a\u767d\u5904\u3001\u54c1\u724c\u6587\u5b57\u3001\u7a97\u53e3\u6807\u9898\u680f\u6216\u753b\u5e03\u7a7a\u767d\u5904\u6536\u4e3a\u60ac\u6d6e\u94ae\u3002\u5207\u8d70 Maya \u65f6\u6309\u94ae\u81ea\u52a8\u9690\u85cf\uff0c\u56de\u5230 Maya \u540e\u5355\u51fb\u6309\u94ae\u6062\u590d\u3002"),
                )),
                ("\u753b\u5e03\u4e0e\u5feb\u6377\u952e", (
                    ("Shift + F", "\u67e5\u770b\u5f53\u524d\u9875\u7684\u5168\u90e8\u5361\u7247\u548c\u5206\u7ec4\u3002"),
                    ("Home", "\u6062\u590d\u753b\u5e03\u7684 100% \u7f29\u653e\u3002"),
                    ("\u6eda\u8f6e", "\u5728\u7a7a\u767d\u5904\u6eda\u52a8\u53ef\u7f29\u653e\u753b\u5e03\u3002\u5728\u63d2\u4ef6\u4e0a\u6eda\u52a8\u4f18\u5148\u64cd\u4f5c\u63d2\u4ef6\uff0c\u6309\u4f4f Ctrl \u6eda\u52a8\u53ef\u7f29\u653e\u753b\u5e03\u3002"),
                    ("\u5e73\u79fb", "\u7528\u4e2d\u952e\u62d6\u52a8\uff0c\u6216\u6309\u4f4f\u7a7a\u683c\u952e\u6216 Alt \u952e\u540e\u7528\u5de6\u952e\u62d6\u52a8\u3002\u5f00\u542f\u5c0f\u5730\u56fe\u540e\uff0c\u4e5f\u53ef\u4ee5\u5728\u5c0f\u5730\u56fe\u4e0a\u5355\u51fb\u6216\u62d6\u52a8\u3002"),
                    ("Ctrl + G", "\u6846\u9009\u81f3\u5c11\u4e24\u5f20\u5361\u7247\u540e\u6253\u7ec4\u3002\u62d6\u52a8\u7ec4\u6846\u53ef\u4e00\u8d77\u79fb\u52a8\uff0c\u53cc\u51fb\u7ec4\u6807\u9898\u6539\u540d\uff0c\u70b9\u51fb\u7ec4\u6807\u9898\u5de6\u4fa7\u7684\u7bad\u5934\u6298\u53e0\u6216\u5c55\u5f00\u3002"),
                    ("Ctrl + Shift + G", "\u9009\u4e2d\u5206\u7ec4\u6216\u7ec4\u5185\u5361\u7247\u540e\u89e3\u7ec4\u3002\u53ea\u60f3\u79fb\u51fa\u4e00\u5f20\u5361\u7247\u65f6\uff0c\u53f3\u952e\u5355\u51fb\u8be5\u5361\u7247\u6807\u9898\u680f\u3002"),
                    ("\u8f93\u5165\u6587\u5b57", "\u8f93\u5165\u6846\u6709\u7126\u70b9\u65f6\uff0c\u5148\u5355\u51fb\u5361\u7247\u6807\u9898\u6216\u753b\u5e03\u7a7a\u767d\u5904\uff0c\u518d\u4f7f\u7528\u4e91\u53f0\u5feb\u6377\u952e\u3002"),
                )),
                ("\u7a97\u53e3\u4e0e\u5361\u7247", (
                    ("\u79fb\u52a8\u4e0e\u8c03\u6574", "\u62d6\u52a8\u6807\u9898\u680f\u79fb\u52a8\u5361\u7247\uff0c\u62d6\u52a8\u53f3\u4e0b\u89d2\u8c03\u6574\u5c3a\u5bf8\u3002\u9501\u5b9a\u540e\uff0c\u5148\u89e3\u9501\u624d\u80fd\u624b\u52a8\u79fb\u52a8\u6216\u8c03\u6574\u5927\u5c0f\u3002"),
                    ("\u53cc\u51fb\u6807\u9898", "\u6298\u53e0\u6216\u5c55\u5f00\u63d2\u4ef6\u3002\u53f3\u952e\u5355\u51fb\u6807\u9898\u680f\u53ef\u91cd\u547d\u540d\u3001\u9501\u5b9a\u6216\u5f39\u51fa\u3002"),
                    ("\u754c\u9762\u6bd4\u4f8b", "\u53f3\u952e\u5355\u51fb\u6807\u9898\u680f\uff0c\u9009\u62e9\u300c\u754c\u9762\u6bd4\u4f8b\u300d\u53ef\u5355\u72ec\u7f29\u653e\u4e00\u5f20\u5361\u7247\uff0c\u6587\u5b57\u548c\u6309\u94ae\u4f1a\u540c\u6b65\u7f29\u653e\u3002"),
                    ("\u9875\u7b7e", "\u70b9\u9875\u7b7e\u65c1\u7684 + \u65b0\u5efa\u5de5\u4f5c\u9875\uff0c\u53cc\u51fb\u9875\u7b7e\u6539\u540d\u3002\u53f3\u952e\u5355\u51fb\u7a7a\u767d\u9875\u7684\u9875\u7b7e\u53ef\u5173\u95ed\u8be5\u9875\u3002"),
                    ("\u8de8\u9875\u6574\u7406", "\u53f3\u952e\u5355\u51fb\u6807\u9898\u680f\uff0c\u9009\u62e9\u300c\u79fb\u52a8\u5230\u5176\u4ed6\u9875\u300d\uff0c\u53ef\u4ee5\u6311\u9009\u5df2\u6709\u9875\u7b7e\uff0c\u6216\u65b0\u5efa\u4e00\u9875\u3002"),
                    ("\u5f39\u51fa\u548c\u5173\u95ed", "\u5f39\u51fa\u4f1a\u628a\u63d2\u4ef6\u8fd8\u539f\u4e3a\u72ec\u7acb\u7a97\u53e3\u3002\u5173\u95ed\u5361\u7247\u4f1a\u5173\u95ed\u5176\u4e2d\u7684\u63d2\u4ef6\u7a97\u53e3\uff0c\u8bf7\u5148\u4fdd\u5b58\u9700\u8981\u4fdd\u7559\u7684\u5185\u5bb9\u3002"),
                    ("Maya \u539f\u751f\u7a97\u53e3", "\u811a\u672c\u7f16\u8f91\u5668\u3001UV \u7f16\u8f91\u5668\u7b49\u9700\u5728\u300c\u6355\u83b7\u300d\u83dc\u5355\u672b\u5c3e\u7684\u300cMaya \u539f\u751f\u7a97\u53e3\u300d\u4e2d\u5355\u72ec\u9009\u62e9\u3002\u5438\u7ba1\u548c\u81ea\u52a8\u6355\u83b7\u4f1a\u8df3\u8fc7\u5b83\u4eec\u3002"),
                    ("\u5d4c\u5165\u4e0e\u5173\u8054", "\u652f\u6301\u5d4c\u5165\u7684\u72ec\u7acb\u7a97\u53e3\u53ef\u653e\u8fdb\u5361\u7247\u3002\u90e8\u5206\u505c\u9760\u9762\u677f\u548c\u7279\u6b8a\u89c6\u53e3\u4f1a\u751f\u6210\u5173\u8054\u5361\uff0c\u5728\u5361\u7247\u4e2d\u70b9\u300c\u5524\u8d77\u539f\u7a97\u53e3\u300d\u5373\u53ef\u4f7f\u7528\u3002"),
                )),
                ("\u63d2\u4ef6\u5e93\u4e0e\u5e03\u5c40", (
                    ("\u6dfb\u52a0\u811a\u672c", "\u628a .py \u6216 .mel \u6587\u4ef6\u62d6\u5230\u753b\u5e03\u4e0a\uff0c\u6216\u4ece\u5e93\u4e2d\u6dfb\u52a0\u3002\u53cc\u51fb\u6761\u76ee\u6216\u70b9\u300c\u542f\u52a8\u300d\uff0c\u786e\u8ba4\u8def\u5f84\u540e\u8fd0\u884c\u3002\u53ea\u8fd0\u884c\u4f60\u4fe1\u4efb\u7684\u811a\u672c\u3002"),
                    ("\u5173\u8054\u542f\u52a8\u811a\u672c", "\u53f3\u952e\u5355\u51fb\u5361\u7247\u6807\u9898\uff0c\u9009\u62e9\u300c\u5173\u8054\u542f\u52a8\u811a\u672c\u2026\u300d\u6307\u5b9a\u6587\u4ef6\uff0c\u65b9\u4fbf\u4e0b\u6b21\u6062\u590d\u3002"),
                    ("\u4fdd\u5b58\u5e03\u5c40\u4e3a\u2026", "\u4fdd\u5b58\u5404\u9875\u7684\u5361\u7247\u3001\u5206\u7ec4\u548c\u7f29\u653e\u3002\u63d2\u4ef6\u5185\u90e8\u53c2\u6570\u548c Maya \u573a\u666f\u5185\u5bb9\u9700\u53e6\u5916\u4fdd\u5b58\u3002"),
                    ("\u6062\u590d\u5e03\u5c40", "\u6253\u5f00\u9884\u8bbe\u6216\u6062\u590d\u4e0a\u6b21\u5e03\u5c40\u65f6\uff0c\u4f18\u5148\u590d\u7528\u5df2\u6253\u5f00\u7684\u5de5\u5177\uff0c\u7f3a\u5c11\u7684\u5de5\u5177\u4f1a\u81ea\u52a8\u8fd0\u884c\u5df2\u5173\u8054\u7684 .py \u6216 .mel\u3002\u8bf7\u53ea\u5173\u8054\u53ef\u4fe1\u6587\u4ef6\u3002"),
                    ("\u8865\u9f50\u5de5\u5177", "\u624b\u52a8\u6355\u83b7\u7684\u7a97\u53e3\u53ef\u5728\u4fdd\u5b58\u65f6\u8865\u9009\u542f\u52a8\u6587\u4ef6\u3002\u65e7\u9884\u8bbe\u53ef\u5728\u5361\u7247\u4e0a\u5173\u8054\u540e\u8986\u76d6\u4fdd\u5b58\u3002\u627e\u4e0d\u5230\u6587\u4ef6\u65f6\u4fdd\u7559\u4f4d\u7f6e\uff0c\u539f\u751f\u7a97\u53e3\u9700\u5355\u72ec\u9009\u62e9\u3002"),
                )),
            )
            for name, notes in chapters:
                area = QtWidgets.QScrollArea()
                area.setWidgetResizable(True)
                page = QtWidgets.QWidget()
                page.setObjectName("BlueWBHelpPage")
                grid = QtWidgets.QGridLayout(page)
                grid.setContentsMargins(15, 18, 15, 18)
                grid.setHorizontalSpacing(14)
                grid.setVerticalSpacing(15)
                grid.setColumnStretch(1, 1)
                for row, (key, text) in enumerate(notes):
                    label = QtWidgets.QLabel(key)
                    label.setObjectName("BlueWBHelpKey")
                    grid.addWidget(label, row, 0, QtCore.Qt.AlignLeft | QtCore.Qt.AlignTop)
                    desc = QtWidgets.QLabel(text)
                    desc.setWordWrap(True)
                    desc.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
                    grid.addWidget(desc, row, 1)
                grid.setRowStretch(len(notes), 1)
                area.setWidget(page)
                tabs.addTab(area, name)
            _blue_place_panel(dlg, self, 590, 452)
            dlg.show()
            dlg.raise_()
            dlg.activateWindow()


    import json
    import os
    import sys
    import tempfile
    import traceback
    import uuid


    class LibraryMixin(object):
        def init_library(self):
            root = os.path.join(cmds.internalVar(userAppDir=True), "BlueWorkbench")
            self._library_file = os.path.join(root, "workspace.json")
            self._library = {"version": 1, "files": [], "layouts": {}, "last": None}
            self._library_readonly = False
            self._library_pending = []
            self._restoring_layout = False
            self._launching = False
            self._auto_restoring = False
            self._script_contexts = {}
            self._launch_path = ""
            self._save_timer = QtCore.QTimer(self)
            self._save_timer.setSingleShot(True)
            self._save_timer.setInterval(1200)
            self._save_timer.timeout.connect(self.flush_save)
            if os.path.isfile(self._library_file):
                try:
                    with open(self._library_file, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    if (data.get("version") != 1 or not isinstance(data.get("files"), list)
                            or not isinstance(data.get("layouts"), dict)
                            or not all(isinstance(p, str) for p in data["files"])):
                        raise ValueError("\u4e0d\u652f\u6301\u7684\u5de5\u4f5c\u533a\u683c\u5f0f")
                    self._library.update(data)
                except Exception as error:
                    self._library_readonly = True
                    cmds.warning("\u6682\u4e0d\u8986\u76d6\u65e0\u6cd5\u8bfb\u53d6\u7684\u4e91\u53f0\u914d\u7f6e {} ({})".format(self._library_file, error))

        def _write_library(self):
            if self._library_readonly:
                return False
            folder = os.path.dirname(self._library_file)
            tmp = None
            try:
                os.makedirs(folder, exist_ok=True)
                with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=folder,
                                                 prefix="workspace_", delete=False) as f:
                    tmp = f.name
                    json.dump(self._library, f, ensure_ascii=False, indent=2)
                os.replace(tmp, self._library_file)
                return True
            except Exception as error:
                cmds.warning("\u4e91\u53f0\u914d\u7f6e\u4fdd\u5b58\u5931\u8d25\uff1a{}".format(error))
                if tmp and os.path.exists(tmp):
                    try:
                        os.remove(tmp)
                    except OSError:
                        pass
                return False

        def schedule_save(self, *args):
            if (hasattr(self, "_save_timer") and not self._restoring_layout
                    and not getattr(self, "_shutting_down", False)):
                self._save_timer.start()

        def flush_save(self):
            if (not hasattr(self, "_save_timer") or self._restoring_layout
                    or getattr(self, "_shutting_down", False) or self._library_readonly):
                return
            self._save_timer.stop()
            # \u5168\u90e8\u5f39\u51fa\u3001\u5173\u95ed\u5de5\u4f5c\u53f0\u3001\u573a\u666f\u5207\u6362\u7559\u4e0b\u7684\u7a7a\u753b\u5e03\u4e0d\u8986\u76d6\u4e0a\u6b21\u5e03\u5c40\u3002
            if not self.all_cards():
                return
            data = self._snapshot_layout()
            if data != self._library["last"]:
                self._library["last"] = data
                self._write_library()

        def _card_record(self, card):
            w = card._keep_alive_widget
            header = card.header_bar
            pos = card.scenePos()
            size = header.expanded_size if header.is_collapsed else card.frame_widget.size()
            group = card.parentItem()
            info = None
            if isinstance(group, ToolGroupItem):
                if not hasattr(group, "_layout_id"):
                    group._layout_id = uuid.uuid4().hex
                info = dict(id=group._layout_id, title=group.group_title, color=group.theme_color.name(),
                            folded=getattr(group, "is_collapsed", False))
            return dict(title=card.orig_title, obj=w.objectName(), label=header.lbl.text(),
                        native=self.is_native_window(w), script=getattr(card, "_script_file", ""),
                        pos=[pos.x(), pos.y()], size=[size.width(), size.height()],
                        pinned=card.is_pinned, collapsed=header.is_collapsed,
                        scale=card.scale(), group=info)

        def _snapshot_layout(self):
            pages = []
            for view in self.canvases():
                center = view.mapToScene(view.viewport().rect().center())
                zoom = view.get_current_zoom()
                # \u805a\u7126\u662f\u4e34\u65f6\u89c6\u56fe\uff0c\u91cd\u542f\u540e\u6309\u7528\u6237\u6574\u7406\u7684\u603b\u89c8\u6062\u590d\u3002
                if self._snapshot and self._snapshot[0] is view:
                    center = self._snapshot[2]
                    zoom = self._snapshot[1].m11()
                cards = [self._card_record(c) for c in reversed(view.scene.items())
                         if isinstance(c, ToolProxyWidget) and not c._is_closing
                         and c._keep_alive_widget and isValid(c._keep_alive_widget)]
                cards.extend(rec for canvas, rec in self._library_pending if canvas is view)
                pages.append(dict(name=view.page_title, cards=cards, zoom=zoom,
                                  center=[center.x(), center.y()], snap=view.snap_to_grid))
            return dict(pages=pages, active=self.canvases().index(self.canvas))

        def _library_confirm(self, title, text, accept, files=None):
            dialog = QtWidgets.QDialog(self)
            dialog.setObjectName("BlueWBConfirm")
            dialog.setWindowTitle(title)
            box = QtWidgets.QVBoxLayout(dialog)
            box.setContentsMargins(16, 16, 16, 16)
            box.setSpacing(12)
            label = QtWidgets.QLabel()
            label.setTextFormat(QtCore.Qt.PlainText)
            label.setText(text)
            label.setWordWrap(True)
            box.addWidget(label)
            if files:
                details = QtWidgets.QPlainTextEdit()
                details.setReadOnly(True)
                details.setPlainText("\n".join(files))
                details.setFixedHeight(min(260, 52 + len(files)*32))
                box.addWidget(details)
            buttons = QtWidgets.QHBoxLayout()
            buttons.addStretch()
            cancel = QtWidgets.QPushButton("\u53d6\u6d88")
            action = QtWidgets.QPushButton(accept)
            action.setObjectName("BlueWBConfirmAction")
            action.setAutoDefault(False)
            cancel.setDefault(True)
            cancel.clicked.connect(dialog.reject)
            action.clicked.connect(dialog.accept)
            buttons.addWidget(cancel)
            buttons.addWidget(action)
            box.addLayout(buttons)
            dialog.resize(480 if files else 320, dialog.sizeHint().height())
            result = dialog.exec() if hasattr(dialog, "exec") else dialog.exec_()
            dialog.deleteLater()
            return bool(result)

        def _bind_for_preset(self):
            missing = [c for c in self.all_cards() if not self.is_native_window(c._keep_alive_widget)
                       and not os.path.isfile(getattr(c, "_script_file", ""))]
            if not missing:
                return True
            dlg = QtWidgets.QDialog(self)
            dlg.setWindowTitle("\u9884\u8bbe \xb7 \u5173\u8054\u542f\u52a8\u6587\u4ef6")
            dlg.setObjectName("BlueWBBind")
            box = QtWidgets.QVBoxLayout(dlg)
            tip = QtWidgets.QLabel("\u4e0b\u6b21\u6253\u5f00\u9884\u8bbe\u65f6\uff0c\u4e91\u53f0\u4f1a\u81ea\u52a8\u8fd0\u884c\u5173\u8054\u7684\u811a\u672c\u3002\u8bf7\u4ec5\u9009\u62e9\u53ef\u4fe1\u7684 .py \u6216 .mel\u3002\n\u6ca1\u6709\u542f\u52a8\u6587\u4ef6\u7684\u5de5\u5177\u4e5f\u53ef\u4ee5\u4fdd\u5b58\u4f4d\u7f6e\uff0c\u4e4b\u540e\u624b\u52a8\u6355\u83b7\u3002")
            tip.setWordWrap(True)
            box.addWidget(tip)
            scroll = QtWidgets.QScrollArea()
            scroll.setWidgetResizable(True)
            body = QtWidgets.QWidget()
            rows = QtWidgets.QGridLayout(body)
            scroll.setWidget(body)
            box.addWidget(scroll)
            bindings = {}
            def choose(card, button):
                path = QtWidgets.QFileDialog.getOpenFileName(dlg, "\u9009\u62e9\u542f\u52a8\u6587\u4ef6",
                    bindings.get(card, getattr(card, "_script_file", "")), "Maya \u811a\u672c (*.py *.mel)")[0]
                if path:
                    bindings[card] = os.path.normpath(path)
                    button.setText(os.path.basename(path))
                    button.setToolTip(path)
            for row, card in enumerate(missing):
                label = QtWidgets.QLabel()
                label.setTextFormat(QtCore.Qt.PlainText)
                label.setText(card.canvas_view.page_title + " / " + card.header_bar.lbl.text())
                btn = QtWidgets.QPushButton("\u9009\u62e9\u542f\u52a8\u6587\u4ef6\u2026")
                btn.clicked.connect(lambda checked=False, c=card, b=btn: choose(c, b))
                rows.addWidget(label, row, 0)
                rows.addWidget(btn, row, 1)
            rows.setRowStretch(len(missing), 1)
            footer = QtWidgets.QHBoxLayout()
            footer.addStretch()
            for title, fn in (("\u53d6\u6d88", dlg.reject), ("\u4fdd\u5b58\u9884\u8bbe", dlg.accept)):
                btn = QtWidgets.QPushButton(title)
                btn.clicked.connect(fn)
                footer.addWidget(btn)
            box.addLayout(footer)
            dlg.resize(520, min(520, 170 + 40 * len(missing)))
            ok = dlg.exec() if hasattr(dlg, "exec") else dlg.exec_()
            dlg.deleteLater()
            if ok:
                for c, path in bindings.items():
                    if isValid(c) and not c._is_closing:
                        c._script_file = path
                if bindings:
                    self.add_script_files(list(bindings.values()))
            return bool(ok)

        def _save_named_layout(self):
            if not self.all_cards() and not self._library_pending:
                self.notice("\u8bf7\u5148\u6355\u83b7\u4e00\u4e2a\u5de5\u5177")
                return
            name, ok = QtWidgets.QInputDialog.getText(self, "\u4fdd\u5b58\u5e03\u5c40", "\u5e03\u5c40\u540d\u79f0")
            name = name.strip()
            if not ok or not name:
                return
            layouts = self._library["layouts"]
            if name in layouts and not self._library_confirm(
                    "\u4fdd\u5b58\u5e03\u5c40", "\u8986\u76d6\u5df2\u6709\u5e03\u5c40\u300c{}\u300d\uff1f".format(name), "\u8986\u76d6"):
                return
            if not self._bind_for_preset():
                return
            layouts[name] = self._snapshot_layout()
            if self._write_library():
                self.notice("\u5df2\u4fdd\u5b58\u5e03\u5c40 \xb7 " + name)

        def _delete_layout(self, name):
            if self._library_confirm("\u5220\u9664\u5e03\u5c40", "\u5220\u9664\u5e03\u5c40\u300c{}\u300d\uff1f".format(name), "\u5220\u9664"):
                self._library["layouts"].pop(name, None)
                self._write_library()

        def _match_score(self, rec, obj, title, script, native):
            if rec["native"] != native:
                return 0
            if script and rec["script"]:
                if self._file_key(script) != self._file_key(rec["script"]):
                    return 0
                return 5 if title == rec["title"] else 4
            # Maya \u7684 window1 \u7b49\u540d\u79f0\u4f1a\u88ab\u590d\u7528\uff0c\u539f\u751f\u5173\u8054\u5361\u4e5f\u5171\u4eab objectName\u3002
            if obj and obj == rec["obj"] and not native and not obj.lower().startswith(("window", "dialog", "formlayout", "qt_", "mainwindow")):
                return 3 if title == rec["title"] else 2
            if title and title == rec["title"]:
                return 3 if obj and rec["obj"] == obj else 1
            return 0

        def _match_window(self, rec, widgets):
            scored = [(self._match_score(rec, w.objectName(), w.windowTitle(), "", False), w)
                      for w in widgets if isValid(w) and w.isVisible()]
            best = max((n for n, w in scored), default=0)
            tied = [w for n, w in scored if n == best and n]
            return tied[0] if len(tied) == 1 else None

        def _apply_record(self, card, view, rec):
            old_group = card.parentItem()
            if isinstance(old_group, ToolGroupItem):
                card.setParentItem(None)
                card.setVisible(True)
                card.canvas_view.update_group_bounds(old_group)
            if card.canvas_view is not view:
                self.move_card(card, view)
            bar = card.header_bar
            if bar.is_collapsed:
                bar.toggle_collapse()
            bar.lbl.setText(rec["label"])
            card.frame_widget.resize(*rec["size"])
            card.resize(*rec["size"])
            card.setScale(rec["scale"])
            if rec["pinned"] != card.is_pinned:
                bar.toggle_pin()
            if rec["collapsed"]:
                bar.toggle_collapse()
            if rec["script"] and not rec["native"]:
                card._script_file = rec["script"]
            pos = QtCore.QPointF(*rec["pos"])
            card.setPos(pos)
            data = rec["group"]
            if data:
                group = next((g for g in view.scene.items() if isinstance(g, ToolGroupItem)
                              and getattr(g, "_layout_id", None) == data["id"]), None)
                if group is None:
                    group = ToolGroupItem(QtCore.QRectF(0, 0, 100, 100), title=data["title"], canvas_view=view)
                    group._layout_id = data["id"]
                    group.setPos(pos)
                    view.scene.addItem(group)
                if getattr(group, "is_collapsed", False):
                    group.toggle_collapse()
                group.group_title = data["title"]
                group.theme_color = QtGui.QColor(data["color"])
                card.setParentItem(group)
                card.setPos(group.mapFromScene(pos))
                view.update_group_bounds(group)
                if data["folded"] and hasattr(group, "toggle_collapse"):
                    group.toggle_collapse()
            self._library_pending.remove((view, rec))

        def on_captured(self, card):
            """\u663e\u5f0f\u542f\u52a8\u811a\u672c\u6216\u6b63\u5e38\u6355\u83b7\u540e\uff0c\u518d\u5339\u914d\u7528\u6237\u9009\u62e9\u7684\u5e03\u5c40\u3002"""
            if self._launch_path:
                card._script_file = self._launch_path
            if self._library_pending:
                w = card._keep_alive_widget
                native = self.is_native_window(w)
                scores = [(self._match_score(rec, w.objectName(), card.orig_title,
                                             getattr(card, "_script_file", ""), native), view, rec)
                          for view, rec in self._library_pending if view in self.canvases()]
                if scores:
                    score, view, rec = max(scores, key=lambda row: row[0])
                    if score:
                        self._apply_record(card, view, rec)
                        if not (self._restoring_layout or self._auto_restoring or self._batch):
                            self.activate_page(view)
                            self.sync_ui_state()
            self.schedule_save()

        def restore_last_layout(self, *args):
            self._restore_layout(self._library["last"])

        def _restore_layout(self, layout, auto=True):
            if self._launching:
                self.notice("\u6b63\u5728\u542f\u52a8\u5de5\u5177\uff0c\u8bf7\u7a0d\u540e\u518d\u6062\u590d\u5e03\u5c40")
                return
            if not layout:
                self.notice("\u6682\u65e0\u5df2\u8bb0\u5fc6\u7684\u5e03\u5c40")
                return
            self._restoring_layout = True
            try:
                self.leave_focus()
                self._library_pending = []
                pages = []
                # \u91cd\u542f\u540e\u53ea\u6709\u521d\u59cb\u7a7a\u9875\u65f6\uff0c\u76f4\u63a5\u590d\u7528\u5b83\uff0c\u907f\u514d\u6062\u590d\u5df2\u6539\u540d\u7684\u5e03\u5c40\u540e\u591a\u51fa\u4e00\u4e2a\u7a7a\u9875\u3002
                if (len(self.canvases()) == 1 and not self.canvas.scene.items()
                        and self.canvas.page_title == "\u5e38\u7528\u5de5\u5177" and layout["pages"]):
                    title = layout["pages"][0]["name"]
                    self.canvas.page_title = title
                    self.tabs.setTabText(0, title)
                    self.tabs.setTabToolTip(0, title + "  \xb7  \u53cc\u51fb\u6539\u540d / \u53f3\u952e\u7ba1\u7406")
                for data in layout["pages"]:
                    view = next((v for v in self.canvases() if v not in pages and v.page_title == data["name"]), None)
                    if view is None:
                        view = self.add_page(data["name"])
                    pages.append(view)
                    self._library_pending.extend((view, rec) for rec in data["cards"])
                for card in list(self.all_cards()):
                    self.on_captured(card)
                # \u53ea\u5339\u914d\u7528\u6237\u5df2\u6253\u5f00\u7684\u666e\u901a\u5de5\u5177\u3002\u539f\u751f\u9762\u677f\u5fc5\u987b\u624b\u52a8\u4ece\u4e13\u7528\u5165\u53e3\u6355\u83b7\u3002
                windows = self.capture_candidates(native=False)
                for view, rec in list(self._library_pending):
                    if rec["native"]:
                        continue
                    w = self._match_window(rec, windows)
                    if w is not None:
                        windows.remove(w)
                        self.capture_widget(w)
                for view, data in zip(pages, layout["pages"]):
                    view.snap_to_grid = data["snap"]
                    self.activate_page(view)
                    view.resetTransform()
                    view.scale(data["zoom"], data["zoom"])
                    view.centerOn(QtCore.QPointF(*data["center"]))
                    view.zoom_changed.emit(data["zoom"])
                self.activate_page(pages[layout["active"]])
                self.sync_ui_state()
                count = len(self._library_pending)
                self.notice("\u5df2\u6062\u590d\u5e03\u5c40 \xb7 {} \u4e2a\u5f85\u6253\u5f00\u6216\u624b\u52a8\u6355\u83b7".format(count) if count else "\u5e03\u5c40\u5df2\u6062\u590d")
            except Exception as error:
                traceback.print_exc()
                cmds.warning("\u6062\u590d\u5e03\u5c40\u65f6\u9047\u5230\u95ee\u9898\uff1a{}".format(error))
                return
            finally:
                self._restoring_layout = False
            self.schedule_save()
            if auto and self._library_pending:
                self._launch_pending()

        @staticmethod
        def _file_key(path):
            return os.path.normcase(os.path.abspath(path)) if path else ""

        def _launch_pending(self):
            # \u4ec5\u5728\u7528\u6237\u4e3b\u52a8\u9009\u62e9\u6062\u590d\u65f6\u8fd0\u884c\u3002\u5df2\u6709\u5de5\u5177\u4f18\u5148\uff0c\u91cd\u590d\u8def\u5f84\u53ea\u6267\u884c\u4e00\u6b21\u3002
            seen = {self._file_key(getattr(c, "_script_file", "")) for c in self.all_cards()}
            files = []
            for view, rec in self._library_pending:
                path = rec.get("script")
                key = self._file_key(path)
                if rec["native"] or not key or key in seen:
                    continue
                seen.add(key)
                if not os.path.isfile(path) or not path.lower().endswith((".py", ".mel")):
                    cmds.warning("\u4fdd\u7559\u9884\u8bbe\u4f4d\u7f6e\uff0c\u672a\u627e\u5230\u542f\u52a8\u811a\u672c " + path)
                    continue
                files.append(os.path.abspath(path))
            if files:
                self._auto_restoring = self._launching = True
                self.notice("\u6b63\u5728\u81ea\u52a8\u542f\u52a8 {} \u4e2a\u811a\u672c\u2026".format(len(files)))
                self._run_next_script(files)

        def _pending_for(self, path):
            key = self._file_key(path)
            return [r for v, r in self._library_pending if not r["native"] and v in self.canvases()
                    and key == self._file_key(r.get("script"))]

        def library_menu(self, anchor):
            menu = blue_menu(self)
            menu.addAction(glyph("library"), "\u811a\u672c\u5e93\u2026").triggered.connect(self.show_library)
            menu.addAction("\u6dfb\u52a0\u811a\u672c\u2026").triggered.connect(self._pick_scripts)
            menu.addSeparator()
            recent = menu.addAction(glyph("restore"), "\u6062\u590d\u4e0a\u6b21\u5e03\u5c40 \xb7 \u81ea\u52a8\u542f\u52a8")
            recent.setEnabled(bool(self._library["last"]))
            recent.triggered.connect(self.restore_last_layout)
            menu.addAction("\u4fdd\u5b58\u5e03\u5c40\u4e3a\u2026").triggered.connect(self._save_named_layout)
            layouts = self._library["layouts"]
            restore = menu.addMenu("\u6062\u590d\u9884\u8bbe \xb7 \u81ea\u52a8\u542f\u52a8")
            delete = menu.addMenu("\u5220\u9664\u9884\u8bbe")
            restore.setEnabled(bool(layouts))
            delete.setEnabled(bool(layouts))
            for name in sorted(layouts):
                restore.addAction(name).triggered.connect(
                    lambda checked=False, key=name: self._restore_layout(layouts[key]))
                delete.addAction(name).triggered.connect(
                    lambda checked=False, key=name: self._delete_layout(key))
            self._library_pending = [(v, rec) for v, rec in self._library_pending if v in self.canvases()]
            if self._library_pending:
                menu.addSeparator()
                files = []
                waiting = menu.addMenu("\u5f85\u6062\u590d \xb7 {}".format(len(self._library_pending)))
                for view, rec in self._library_pending:
                    path = rec["script"]
                    runnable = bool(path and not rec["native"])
                    label = view.page_title + "  /  " + rec["label"]
                    action = waiting.addAction(label if runnable else label + "   \xb7 \u624b\u52a8\u6355\u83b7")
                    action.setEnabled(runnable)
                    if runnable:
                        files.append(path)
                        action.triggered.connect(lambda checked=False, p=path: self._launch_files([p]))
                run = menu.addAction("\u542f\u52a8\u5f85\u6062\u590d\u811a\u672c\u2026")
                run.setEnabled(bool(files) and not self._launching)
                run.triggered.connect(lambda: self._launch_files(files))
                menu.addAction("\u53d6\u6d88\u5f85\u6062\u590d\u9879\u76ee").triggered.connect(self._cancel_pending)
            pos = anchor.mapToGlobal(QtCore.QPoint(0, anchor.height())) if anchor else QtGui.QCursor.pos()
            exec_menu(menu, pos)
            menu.deleteLater()

        def _cancel_pending(self):
            self._library_pending.clear()
            self.schedule_save()

        def card_library_menu(self, menu, card):
            if self.is_native_window(card._keep_alive_widget):
                return
            menu.addAction("\u5173\u8054\u542f\u52a8\u811a\u672c\u2026").triggered.connect(lambda: self._bind_script(card))
            path = getattr(card, "_script_file", "")
            if path:
                menu.addAction("\u53d6\u6d88\u5173\u8054 \xb7 " + os.path.basename(path)).triggered.connect(
                    lambda: self._bind_script(card, clear=True))

        def _bind_script(self, card, clear=False):
            path = ""
            if not clear:
                path = QtWidgets.QFileDialog.getOpenFileName(
                    self, "\u5173\u8054\u542f\u52a8\u811a\u672c", getattr(card, "_script_file", ""), "Maya \u811a\u672c (*.py *.mel)")[0]
                if not path:
                    return
                path = os.path.normpath(path)
                self.add_script_files([path])
            if isValid(card) and not card._is_closing:
                card._script_file = path
                self.schedule_save()
                self.notice("\u5df2\u5173\u8054 " + os.path.basename(path) if path else "\u5df2\u53d6\u6d88\u5173\u8054")

        def _pick_scripts(self):
            paths = QtWidgets.QFileDialog.getOpenFileNames(self, "\u6dfb\u52a0\u811a\u672c", "", "Maya \u811a\u672c (*.py *.mel)")[0]
            self.add_script_files(paths)

        def add_script_files(self, paths):
            files = self._library["files"]
            known = {os.path.normcase(p) for p in files}
            count = 0
            for p in paths:
                p = os.path.abspath(p)
                key = os.path.normcase(p)
                if key not in known and p.lower().endswith((".py", ".mel")) and os.path.isfile(p):
                    files.append(p)
                    known.add(key)
                    count += 1
            if count:
                self._write_library()
                self.notice("\u5df2\u6dfb\u52a0 {} \u4e2a\u811a\u672c".format(count))
            elif paths:
                self.notice("\u6ca1\u6709\u53ef\u65b0\u589e\u7684 .py \u6216 .mel \u6587\u4ef6")

        def show_library(self, *args):
            dialog = QtWidgets.QDialog(self)
            dialog.setObjectName("BlueWBLibrary")
            dialog.setWindowTitle("\u4e91\u53f0  /  \u811a\u672c\u5e93")
            dialog.resize(520, 380)
            dialog.setStyleSheet("""
                QDialog { background:#222933; color:#dce7f0 }
                QListWidget, QLineEdit { background:#19202a; color:#e1eaf4; padding:6px;
                                         border:1px solid #364656; border-radius:5px }
                QListWidget::item { padding:7px; border-radius:3px }
                QListWidget::item:selected { background:#305c73 }
                QLabel { color:#aebdcd }
                QPushButton { background:#344353; color:#e2eaf2; border:0; border-radius:4px; padding:7px 12px }
                QPushButton:hover { background:#42627b }
                QPushButton:disabled { color:#83909c }
                QPushButton#launch:enabled { background:#64cef4; color:#12232d }
            """)
            layout = QtWidgets.QVBoxLayout(dialog)
            layout.setContentsMargins(16, 16, 16, 16)
            layout.setSpacing(10)
            search = QtWidgets.QLineEdit()
            search.setPlaceholderText("\u641c\u7d22\u811a\u672c\u540d\u79f0\u6216\u8def\u5f84")
            layout.addWidget(search)
            listing = QtWidgets.QListWidget()
            layout.addWidget(listing)
            path_label = QtWidgets.QLabel()
            path_label.setTextFormat(QtCore.Qt.PlainText)
            path_label.setWordWrap(True)
            layout.addWidget(path_label)
            buttons = QtWidgets.QHBoxLayout()
            add = QtWidgets.QPushButton("\u6dfb\u52a0\u811a\u672c")
            remove = QtWidgets.QPushButton("\u4ece\u5217\u8868\u79fb\u9664")
            run = QtWidgets.QPushButton("\u542f\u52a8")
            run.setObjectName("launch")
            buttons.addWidget(add)
            buttons.addWidget(remove)
            buttons.addStretch(1)
            buttons.addWidget(run)
            layout.addLayout(buttons)

            def selected():
                item = listing.currentItem()
                return item.data(QtCore.Qt.UserRole) if item else ""

            def update_buttons():
                path = selected()
                remove.setEnabled(bool(path))
                run.setEnabled(bool(path) and os.path.isfile(path) and not self._launching)
                path_label.setText(path or "\u6dfb\u52a0 .py \u6216 .mel \u6587\u4ef6\uff0c\u542f\u52a8\u540e\u4e91\u53f0\u4f1a\u67e5\u627e\u65b0\u6253\u5f00\u7684\u5de5\u5177\u7a97\u53e3\u3002")

            def refresh(*args):
                listing.clear()
                query = search.text().strip().lower()
                for path in sorted(self._library["files"], key=lambda p: os.path.basename(p).lower()):
                    if query not in path.lower():
                        continue
                    title = os.path.basename(path)
                    item = QtWidgets.QListWidgetItem(title if os.path.isfile(path) else title + "   \xb7 \u6587\u4ef6\u4e0d\u5b58\u5728")
                    item.setToolTip(path)
                    item.setData(QtCore.Qt.UserRole, path)
                    listing.addItem(item)
                listing.setCurrentRow(0)
                update_buttons()

            def add_files():
                paths = QtWidgets.QFileDialog.getOpenFileNames(
                    dialog, "\u6dfb\u52a0\u811a\u672c", "", "Maya \u811a\u672c (*.py *.mel)")[0]
                if paths:
                    self.add_script_files(paths)
                    search.clear()
                    refresh()

            def remove_file():
                if selected():
                    self._library["files"].remove(selected())
                    self._write_library()
                    refresh()

            add.clicked.connect(add_files)
            remove.clicked.connect(remove_file)
            listing.itemActivated.connect(lambda item: run.click())
            listing.currentItemChanged.connect(lambda *args: update_buttons())
            run.clicked.connect(dialog.accept)
            run.setDefault(True)
            search.textChanged.connect(refresh)
            refresh()
            search.setFocus()
            result = dialog.exec() if hasattr(dialog, "exec") else dialog.exec_()
            path = selected()
            dialog.deleteLater()
            if result and path:
                self._launch_files([path])

        def _launch_files(self, paths):
            if self._launching:
                return
            files = []
            for path in dict.fromkeys(paths):
                card = next((c for c in self.all_cards() if getattr(c, "_script_file", "") == path), None)
                if card:
                    self.activate_page(card.canvas_view)
                    self.focus_target(card)
                    continue
                if os.path.isfile(path) and path.lower().endswith((".py", ".mel")):
                    files.append(os.path.abspath(path))
                else:
                    cmds.warning("\u627e\u4e0d\u5230\u53ef\u542f\u52a8\u7684\u811a\u672c\uff1a{}".format(path))
            if not files:
                return
            if self._library_confirm("\u542f\u52a8\u811a\u672c", "\u5728 Maya \u4e2d\u8fd0\u884c\u4ee5\u4e0b\u6587\u4ef6\uff1f", "\u8fd0\u884c", files):
                self._launching = True
                self._run_next_script(files)

        def _run_next_script(self, files):
            if not isValid(self) or getattr(self, "_shutting_down", False):
                return
            if not files:
                self._launching = False
                if self._auto_restoring:
                    self._auto_restoring = False
                    self.sync_ui_state()
                    self.schedule_save()
                    count = len(self._library_pending)
                    self.notice("\u5e03\u5c40\u5df2\u6062\u590d\uff0c{} \u4e2a\u5de5\u5177\u5f85\u624b\u52a8\u5904\u7406".format(count) if count else "\u9884\u8bbe\u5de5\u5177\u5df2\u5168\u90e8\u6062\u590d")
                return
            path = files.pop(0)
            if self._auto_restoring and not self._pending_for(path):
                QtCore.QTimer.singleShot(0, lambda: self._run_next_script(files))
                return
            existing = self.capture_candidates(native=False)
            try:
                if path.lower().endswith(".py"):
                    # \u6bcf\u4e2a\u6587\u4ef6\u6709\u72ec\u7acb\u7684\u8fd0\u884c\u73af\u5883\uff0c\u4fdd\u7559\u8be5\u811a\u672c\u81ea\u5df1\u7684\u5355\u4f8b\u548c\u56de\u8c03\u5f15\u7528\u3002
                    context = self._script_contexts.setdefault(path, {"__file__": path, "__name__": "__main__"})
                    with open(path, "rb") as f:
                        code = compile(f.read(), path, "exec")
                    folder = os.path.dirname(path)
                    sys.path.insert(0, folder)
                    try:
                        exec(code, context, context)
                    finally:
                        if folder in sys.path:
                            sys.path.remove(folder)
                else:
                    import maya.mel as mel
                    mel.eval('source "{}";'.format(path.replace("\\", "/").replace('"', '\\"')))
            except (Exception, SystemExit):
                traceback.print_exc()
                cmds.warning("\u811a\u672c\u6267\u884c\u5931\u8d25\uff1a{}".format(path))
                QtCore.QTimer.singleShot(0, lambda: self._run_next_script(files))
                return

            def collect(tries=0):
                if not isValid(self) or getattr(self, "_shutting_down", False):
                    return
                try:
                    windows = [w for w in self.capture_candidates(native=False) if w not in existing]
                    if self._auto_restoring:
                        pending = self._pending_for(path)
                        for rec in pending:
                            w = self._match_window(rec, windows)
                            if w is not None:
                                windows.remove(w)
                                self._launch_path = path
                                self.capture_widget(w)
                                self._launch_path = ""
                        if self._pending_for(path) and tries < 14:
                            QtCore.QTimer.singleShot(180, lambda: collect(tries + 1))
                            return
                        if self._pending_for(path):
                            cmds.warning("\u672a\u5339\u914d\u5230\u9884\u8bbe\u7a97\u53e3\uff0c\u8bf7\u624b\u52a8\u6355\u83b7 " + path)
                        QtCore.QTimer.singleShot(0, lambda: self._run_next_script(files))
                        return
                    if not windows and tries < 10:
                        QtCore.QTimer.singleShot(180, lambda: collect(tries + 1))
                        return
                    w = windows[0] if len(windows) == 1 else None
                    if len(windows) > 1:
                        labels = ["{}   {}".format(i + 1, item.windowTitle()) for i, item in enumerate(windows)]
                        name, ok = QtWidgets.QInputDialog.getItem(self, "\u9009\u62e9\u5de5\u5177\u7a97\u53e3",
                            os.path.basename(path), labels, 0, False)
                        if ok:
                            w = windows[labels.index(name)]
                    if w and isValid(w):
                        self._launch_path = path
                        self.capture_widget(w)
                    elif not windows:
                        self.notice("\u672a\u53d1\u73b0\u65b0\u5de5\u5177\u7a97\u53e3\uff0c\u53ef\u7a0d\u540e\u624b\u52a8\u6355\u83b7")
                except Exception:
                    traceback.print_exc()
                    cmds.warning("\u8bf7\u624b\u52a8\u6355\u83b7\u811a\u672c\u6253\u5f00\u7684\u5de5\u5177\u7a97\u53e3")
                finally:
                    self._launch_path = ""
                self._run_next_script(files)

            QtCore.QTimer.singleShot(240, collect)


    class BlueSidePanel(QtWidgets.QDockWidget):
        def sizeHint(self):
            return QtCore.QSize(358,540)

        def minimumSizeHint(self):
            return QtCore.QSize(158,130)

        def closeEvent(self,event):
            widget=self.widget()
            if widget and isValid(widget) and not widget._shutting_down:
                event.ignore()
                widget.minimize_to_floating_button()
                return
            super(BlueSidePanel,self).closeEvent(event)


    class ScriptCanvasWindow(CaptureMixin, LocatorMixin, LibraryMixin, QtWidgets.QWidget):
        DOCK = "BlueWBToolShelf"
        def __init__(self,parent=None):
            super(ScriptCanvasWindow,self).__init__(parent,QtCore.Qt.Window)
            self.setObjectName("BlueWorkbenchWindow")
            self.setWindowTitle("Blue \u4e91\u53f0    /    " + WORKBENCH_VERSION)
            self.setWindowIcon(glyph("brand","#60d3ff",32))
            self.setAttribute(QtCore.Qt.WA_DeleteOnClose)
            self._flags = self.windowFlags()
            self._target = self._snapshot = self._dock_host = None
            self._dock_side="right"
            self._fitting = self._shutting_down = self._is_floating_minimized = False
            self._batch = False
            self._was_maximized = False
            self._normal_box = None
            self._refit_timer = QtCore.QTimer(self)
            self._refit_timer.setSingleShot(True)
            self._refit_timer.timeout.connect(self.refit)
            self.floating_btn = FloatingWorkbenchButton(self,parent)
            self.floating_btn.hide()
            self.init_library()
            if self._library.get("button_pos"):
                self.floating_btn._user_saved_pos = QtCore.QPoint(*self._library["button_pos"])
            self.setMinimumSize(138,92)
            self.setAcceptDrops(True)
            self._build_ui()
            font=QtGui.QFont("Microsoft YaHei UI")
            font.setPixelSize(12)
            for item in (self.top,self.tabrow,self.bottom):
                item.setFont(font)
            self.resize(940,610)
            self.add_page("\u5e38\u7528\u5de5\u5177")
            self.sync_ui_state()
            app = QtWidgets.QApplication.instance()
            app.installEventFilter(self)
            app.applicationStateChanged.connect(self.sync_floating)
            app.aboutToQuit.connect(self._quitting)

        @property
        def canvas(self):
            return self.stack.currentWidget()

        def minimumSizeHint(self):
            return QtCore.QSize(138,92)

        def sizeHint(self):
            return QtCore.QSize(358,510) if getattr(self,"_dock_host",None) else QtCore.QSize(940,610)

        def canvases(self):
            return [self.stack.widget(i) for i in range(self.stack.count())]

        def all_cards(self):
            return [c for v in self.canvases() for c in v.scene.items()
                    if isinstance(c,ToolProxyWidget) and not c._is_closing]

        def _build_ui(self):
            self.setStyleSheet("#BlueWorkbenchWindow{background:#20252d;} #BlueWBTop{background:#292f39;}")
            root = QtWidgets.QVBoxLayout(self)
            root.setContentsMargins(0,0,0,0)
            root.setSpacing(0)
            # \u7a84\u7a97\u53e3\u5141\u8bb8\u5de5\u5177\u680f\u6536\u7f29\u5230\u56fe\u6807\u5bbd\u5ea6\uff0c\u4e0d\u8ba9\u5e03\u5c40\u7684 sizeHint \u6491\u5927\u63d2\u4ef6\u3002
            root.setSizeConstraint(QtWidgets.QLayout.SetNoConstraint)
            self.top = QtWidgets.QFrame()
            self.top.setObjectName("BlueWBTop")
            self.top.setFixedHeight(38)
            top = QtWidgets.QHBoxLayout(self.top)
            top.setSpacing(2)
            top.setContentsMargins(5,4,5,4)
            top.setSizeConstraint(QtWidgets.QLayout.SetNoConstraint)
            root.addWidget(self.top)
            self.brand = QtWidgets.QLabel("  BLUE   /   \u4e91\u53f0    ")
            self.brand.setStyleSheet("color:#7cdafa;font-size:13px;font-weight:bold")
            top.addWidget(self.brand)
            def button(icon,label,tip,fn,primary=False):
                b = BlueButton(icon,label,tip,fn,primary)
                top.addWidget(b)
                return b
            self.cap = button("capture","\u6355\u83b7","\u9009\u62e9\u7a97\u53e3 \xb7 \u539f\u751f\u7a97\u53e3\u5728\u5217\u8868\u672b\u5c3e",lambda:self.capture_menu(self.cap),True)
            self.batch = button("batch","\u5168\u6355\u83b7","\u4e00\u952e\u6355\u83b7\u5168\u90e8\u5df2\u6253\u5f00\u7684\u72ec\u7acb\u63d2\u4ef6\uff0c\u8df3\u8fc7 Maya \u539f\u751f\u7a97\u53e3",self.capture_all)
            self.pick = button("pick","\u62fe\u53d6","\u5438\u7ba1\u62fe\u53d6\u811a\u672c\u7a97\u53e3",self.start_pick)
            self.lib = button("library","\u63d2\u4ef6\u5e93","\u63d2\u4ef6\u5e93\u4e0e\u5e03\u5c40\u9884\u8bbe",lambda:self.library_menu(self.lib))
            top.addStretch()
            self.find_btn = button("locate","\u5b9a\u4f4d  A","\u5feb\u901f\u5b9a\u4f4d    A",self.show_locator)
            self.focus_btn = button("focus","\u805a\u7126  F","\u60ac\u505c\u805a\u7126 / \u5faa\u73af    F",self.focus_or_back)
            self.full_btn = button("all","\u5168\u89c8","\u6846\u663e\u672c\u9875    Shift + F",lambda:self.canvas.frame_all_view())
            self.layout_btn = button("layout","\u6392\u7248","\u81ea\u52a8\u6392\u7248\u672c\u9875",lambda:self.canvas.auto_layout_cards())
            top.addStretch()
            self.dock_btn = button("dock","\u505c\u9760","\u5de6\u4fa7\u3001\u53f3\u4fa7\u6216\u72ec\u7acb\u6d6e\u7a97",self.dock_menu)
            self.mini = button("mini","","\u6536\u4e3a\u60ac\u6d6e\u94ae",self.minimize_to_floating_button)
            self.help_btn = button("help","\u5e2e\u52a9","\u4f7f\u7528\u5e2e\u52a9    F1",self.show_help)
            self.more = button("more","","\u66f4\u591a\u64cd\u4f5c",self.more_menu)
            self.tabrow = QtWidgets.QFrame()
            self.tabrow.setObjectName("BlueWBTabs")
            self.tabrow.setStyleSheet("#BlueWBTabs{background:#20252d}")
            tabs = QtWidgets.QHBoxLayout(self.tabrow)
            tabs.setContentsMargins(5,0,5,0)
            tabs.setSpacing(2)
            self.tabrow.setFixedHeight(32)
            root.addWidget(self.tabrow)
            self.tabs = QtWidgets.QTabBar()
            self.tabs.setExpanding(False)
            self.tabs.setDrawBase(False)
            self.tabs.setUsesScrollButtons(True)
            self.tabs.setElideMode(QtCore.Qt.ElideRight)
            self.tabs.setFocusPolicy(QtCore.Qt.NoFocus)
            self.tabs.setStyleSheet("""
            QTabBar::tab{height:29px; min-width:58px; padding:0 13px; font-size:12px; color:#a1afbf;
                background:transparent; border-bottom:2px solid transparent}
            QTabBar::tab:hover{background:#2b333f;color:#f3f9ff}
            QTabBar::tab:selected{border-bottom-color:#5bc4ec;color:#82daf8;background:#243442}
            """)
            self.tabs.currentChanged.connect(self._switch)
            self.tabs.tabBarDoubleClicked.connect(self.rename_page)
            self.tabs.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
            self.tabs.customContextMenuRequested.connect(self.page_menu)
            tabs.addWidget(self.tabs)
            tabs.addWidget(BlueButton("plus","","\u6dfb\u52a0\u5de5\u4f5c\u9875",self.new_page))
            tabs.addStretch()
            self.stack=QtWidgets.QStackedWidget()
            root.addWidget(self.stack,1)
            self.bottom = QtWidgets.QFrame()
            self.bottom.setObjectName("BlueWBStatus")
            self.bottom.setStyleSheet("#BlueWBStatus{background:#20252d}")
            self.bottom.setFixedHeight(26)
            row = QtWidgets.QHBoxLayout(self.bottom)
            row.setContentsMargins(10,0,10,0)
            self.stats = QtWidgets.QLabel()
            self.stats.setStyleSheet("color:#a7b5c5;font-size:11px")
            row.addWidget(self.stats)
            row.addStretch()
            self.hints = QtWidgets.QLabel("A  \u5b9a\u4f4d      F  \u60ac\u505c / \u5faa\u73af      Esc  \u8fd4\u56de      Shift + F  \u5168\u89c8")
            self.hints.setStyleSheet("color:#8798ac;font-size:11px")
            row.addWidget(self.hints)
            row.addStretch()
            self.zoom_label = QtWidgets.QPushButton("100%")
            self.zoom_label.setStyleSheet("QPushButton{color:#7ad6f7;font-size:11px;background:transparent;border:none}")
            self.zoom_label.setFocusPolicy(QtCore.Qt.NoFocus)
            self.zoom_label.setToolTip("\u91cd\u7f6e\u7f29\u653e   Home")
            self.zoom_label.clicked.connect(lambda:self.canvas.reset_zoom_100())
            row.addWidget(self.zoom_label)
            root.addWidget(self.bottom)
            self.toast = QtWidgets.QLabel(self)
            self.toast.setTextFormat(QtCore.Qt.PlainText)
            self.toast.setStyleSheet("background:#254557; color:#e4f7ff; padding:7px 10px;border:1px solid #3b6377;border-radius:5px;")
            self.toast.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents)
            self.toast.hide()
            self._toast_timer=QtCore.QTimer(self)
            self._toast_timer.setSingleShot(True)
            self._toast_timer.timeout.connect(self.toast.hide)

        def notice(self,text):
            self.toast.setToolTip(text)
            self.toast.setText(self.toast.fontMetrics().elidedText(text,QtCore.Qt.ElideRight,max(90,self.width()-46)))
            self.toast.adjustSize()
            self.toast.move((self.width()-self.toast.width())//2,max(1,self.height()-self.toast.height()-34))
            self.toast.show()
            self.toast.raise_()
            self._toast_timer.start(2850)

        def resizeEvent(self,event):
            super(ScriptCanvasWindow,self).resizeEvent(event)
            if hasattr(self,"bottom"):
                self.arrange_bar()

        def arrange_bar(self):
            w = self.width()
            focus = self._target is not None
            compact = focus and self.isWindow() and isinstance(self._target,ToolProxyWidget)
            state=(focus,compact,self.height()>153,self.height()>205,
                   sum(w>=n for n in (170,205,235,270,304,335,385,410,455,545,611,760,925)))
            if state==getattr(self,"_bar_state",None):
                return
            self._bar_state=state
            self.tabrow.setVisible(not compact and self.height()>153)
            self.bottom.setVisible(not compact and self.height()>205)
            self.hints.setVisible(w>610)
            self.brand.setVisible(w>=925)
            self.batch.setVisible(w>=335)
            self.pick.setVisible(w>=385)
            self.lib.setVisible(w>=205)
            self.cap.setVisible(w>=170)
            self.dock_btn.setVisible(w>=235)
            self.full_btn.setVisible(w>=270)
            self.layout_btn.setVisible(w>=410)
            self.mini.setVisible(w>=304)
            self.focus_btn.label = "\u8fd4\u56de" if focus else "\u805a\u7126  F"
            self.focus_btn.setToolTip("\u8fd4\u56de\u4e4b\u524d\u7684\u89c6\u56fe    Esc" if focus else "\u60ac\u505c\u805a\u7126 / \u5faa\u73af    F")
            self.focus_btn.setIcon(glyph("back" if focus else "focus"))
            for b in (self.cap,self.batch,self.pick,self.lib,self.find_btn,self.focus_btn,self.full_btn,self.layout_btn,self.dock_btn,self.help_btn):
                b.full(w>=760 or (w>=545 and b in (self.cap,self.find_btn,self.focus_btn,self.help_btn)) or
                       (w>=455 and b in (self.cap,self.find_btn)) or (w>=385 and b is self.find_btn))

        def add_page(self,title):
            self.leave_focus()
            view = InfiniteCanvas(self)
            view.page_title = title
            self.stack.addWidget(view)
            view.scene.changed.connect(self.schedule_save)
            view.zoom_changed.connect(self.schedule_save)
            view.zoom_changed.connect(self.update_zoom)
            view.horizontalScrollBar().valueChanged.connect(self.schedule_save)
            view.verticalScrollBar().valueChanged.connect(self.schedule_save)
            idx=self.tabs.addTab(title)
            self.tabs.setTabToolTip(idx,title+"  \xb7  \u53cc\u51fb\u6539\u540d / \u53f3\u952e\u7ba1\u7406")
            self.activate_page(view)
            return view

        def new_page(self):
            name,ok=QtWidgets.QInputDialog.getText(self,"\u65b0\u5efa\u5de5\u4f5c\u9875","\u9875\u7b7e\u540d\u79f0")
            if ok and name.strip():
                return self.add_page(name.strip())

        def rename_page(self,index):
            if index<0:
                return
            page=self.stack.widget(index)
            name,ok=QtWidgets.QInputDialog.getText(self,"\u91cd\u547d\u540d\u5de5\u4f5c\u9875","\u9875\u7b7e\u540d\u79f0",QtWidgets.QLineEdit.Normal,page.page_title)
            if ok and name.strip():
                page.page_title=name.strip()
                self.tabs.setTabText(index,page.page_title)
                self.tabs.setTabToolTip(index,page.page_title)
                self.schedule_save()

        def page_menu(self,pos):
            i=self.tabs.tabAt(pos)
            if i<0:
                return
            page=self.stack.widget(i)
            menu=blue_menu(self)
            rename=menu.addAction("\u91cd\u547d\u540d")
            remove=menu.addAction("\u5173\u95ed\u7a7a\u767d\u9875")
            remove.setEnabled(self.stack.count()>1 and not page.scene.items() and not any(v is page for v,r in self._library_pending))
            result=exec_menu(menu,self.tabs.mapToGlobal(pos))
            menu.deleteLater()
            if result==rename:
                self.rename_page(i)
            elif result==remove:
                self.leave_focus()
                self.stack.removeWidget(page)
                self.tabs.removeTab(i)
                page.deleteLater()
                self.sync_ui_state()

        def _switch(self,index):
            if index<0:
                return
            self.leave_focus()
            self.stack.setCurrentIndex(index)
            self.canvas.setFocus()
            self.sync_ui_state()

        def activate_page(self,view):
            if self.canvas is not view or self.tabs.currentIndex()!=self.stack.indexOf(view):
                self.tabs.setCurrentIndex(self.stack.indexOf(view))
            self.canvas.setFocus()

        def move_card(self,card,view):
            if card.canvas_view is view:
                return
            self.leave_focus()
            prev = card.canvas_view
            prev.remove_member(card)
            prev.scene.removeItem(card)
            card.canvas_view=view
            view.scene.addItem(card)
            card.setPos(view.mapToScene(view.viewport().rect().center())-card.boundingRect().center())
            prev.place_overlays()
            self.sync_ui_state()

        def update_zoom(self,*args):
            if self.canvas:
                self.zoom_label.setText("{:.0%}".format(self.canvas.get_current_zoom()))

        def sync_ui_state(self):
            if self._shutting_down or not self.canvas:
                return
            if self._target is not None and (not isValid(self._target) or not self._target.scene()):
                self.leave_focus()
            cards=self.all_cards()
            n=sum(c.canvas_view is self.canvas for c in cards)
            groups=sum(isinstance(g,ToolGroupItem) for g in self.canvas.scene.items())
            self.stats.setText("{} \u5de5\u5177   /   {} \u5206\u7ec4".format(n,groups))
            self.floating_btn.update_tool_count(len(cards))
            self.update_zoom()
            for view in self.canvases():
                view.restore_btn.setVisible(bool(self._library.get("last")))
                view.place_overlays()
            self.schedule_save()

        def accept_scripts(self,event,drop=False):
            if event.mimeData().hasUrls():
                files = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile() and
                         u.toLocalFile().lower().endswith((".py",".mel"))]
                if files:
                    event.setDropAction(QtCore.Qt.CopyAction)
                    event.accept()
                    if drop:
                        self.add_script_files(files)
                        self.show_library()
                    return True
            return False

        def dragEnterEvent(self,event):
            self.accept_scripts(event)

        def dropEvent(self,event):
            self.accept_scripts(event,True)

        def _do_capture_widget(self,w):
            if not w or not isValid(w):
                return
            for card in self.all_cards():
                if card._keep_alive_widget==w:
                    self.focus_target(card)
                    return card
            self.leave_focus()
            view=self.canvas
            center=view.mapToScene(view.viewport().rect().center())
            x,y=center.x()-w.width()/2.,center.y()-w.height()/2.
            opened=[i.sceneBoundingRect() for i in view.scene.items() if i.isVisible()]
            if opened:
                x=max(r.right() for r in opened)+35
                y=min(r.top() for r in opened)
                if x+w.width()>min(r.left() for r in opened)+max(650,view.width()*1.25):
                    x=min(r.left() for r in opened)
                    y=max(r.bottom() for r in opened)+35
            try:
                card=view.add_tool_widget(w.windowTitle() or w.objectName(),w,x,y,w.width(),w.height())
            except RuntimeError as exc:
                self.notice("\u65e0\u6cd5\u5d4c\u5165\u8be5\u7a97\u53e3\uff0c\u8bf7\u91cd\u65b0\u6253\u5f00\u540e\u518d\u8bd5")
                cmds.warning(str(exc))
                return
            had=len(self._library_pending)
            self.on_captured(card)
            if not (self._restoring_layout or self._batch or self._auto_restoring):
                if had==len(self._library_pending):
                    view.frame_all_view()
                    if view.get_current_zoom()>1:
                        view.reset_zoom_100()
                        view.centerOn(view.scene.itemsBoundingRect().center())
                self.canvas.setFocus()
            self.sync_ui_state()
            return card

        def typing(self):
            fw = QtWidgets.QApplication.focusWidget()
            if self.canvas:
                proxy = self.canvas.scene.focusItem()
                if isinstance(proxy,ToolProxyWidget) and proxy.hasFocus() and proxy.frame_widget:
                    sub = proxy.frame_widget.focusWidget()
                    if sub:
                        fw=sub
            while fw:
                if isinstance(fw,(QtWidgets.QLineEdit,QtWidgets.QTextEdit,QtWidgets.QPlainTextEdit,QtWidgets.QAbstractSpinBox)):
                    return True
                if isinstance(fw,QtWidgets.QComboBox) and fw.isEditable():
                    return True
                if fw is self or fw.isWindow():
                    break
                fw=fw.parentWidget()
            return False

        def eventFilter(self,obj,ev):
            kind=ev.type()
            if not self._shutting_down:
                if kind == QtCore.QEvent.WindowStateChange and self._is_floating_minimized and obj is self.floating_btn.parentWidget():
                    QtCore.QTimer.singleShot(0, self.sync_floating)
                if kind in (QtCore.QEvent.MouseButtonDblClick, QtCore.QEvent.NonClientAreaMouseButtonDblClick):
                    title = (obj is self and kind == QtCore.QEvent.NonClientAreaMouseButtonDblClick)
                    dock = obj is self._dock_host and self._dock_host is not None and ev.pos().y() < self.y()
                    if (title or dock or obj in (self.top, self.brand, self.tabrow)) and ev.button() == QtCore.Qt.LeftButton:
                        self.shrink_at_cursor()
                        ev.accept()
                        return True
            if kind not in (QtCore.QEvent.KeyPress,QtCore.QEvent.ShortcutOverride) or self._shutting_down:
                return False
            if not self.isVisible() or not isinstance(obj,QtWidgets.QWidget):
                return False
            app=QtWidgets.QApplication
            if (obj is not self and not self.isAncestorOf(obj)) or obj.window() is not self.window():
                # \u7126\u70b9\u4ecd\u5728 Maya \u89c6\u53e3\u65f6\uff0c\u4ec5\u5728\u9f20\u6807\u5b9e\u9645\u60ac\u505c\u4e8e\u4e91\u53f0\u5de5\u5177\u4e0a\u65f6\u63a5\u7ba1 F\u3002
                if ev.key() != QtCore.Qt.Key_F or ev.modifiers() != QtCore.Qt.NoModifier:
                    return False
                mouse = QtGui.QCursor.pos()
                under = app.widgetAt(mouse)
                vp = self.canvas.viewport()
                if under is not vp and not (under and vp.isAncestorOf(under)):
                    return False
                if self.hovered_card(mouse) is None:
                    return False
            if app.activePopupWidget() or app.activeModalWidget() or self.typing():
                return False
            k,m=ev.key(),ev.modifiers()
            q=QtCore.Qt
            fn=None
            if m==q.NoModifier:
                fn={q.Key_A:self.show_locator, q.Key_F:self.canvas.frame_selected_or_hovered,
                    q.Key_F1:self.show_help, q.Key_Home:self.canvas.reset_zoom_100}.get(k)
                if self._target is not None and k==q.Key_Escape:
                    fn=self.leave_focus
            elif m==q.ShiftModifier and k==q.Key_F:
                fn=self.canvas.frame_all_view
            elif k==q.Key_G:
                if m==q.ControlModifier:
                    fn=self.canvas.group_selected
                elif m==(q.ControlModifier|q.ShiftModifier):
                    fn=self.canvas.ungroup_selected
            if fn:
                ev.accept()
                if kind==QtCore.QEvent.KeyPress and not ev.isAutoRepeat():
                    fn()
                return True
            return False

        def focus_or_back(self):
            if self._target is not None:
                self.leave_focus()
            else:
                self.canvas.frame_selected_or_hovered()

        def focus_target(self,item):
            if not item or not isValid(item) or not item.scene() or getattr(item,"_is_closing",False):
                return
            self.activate_page(item.canvas_view)
            view=self.canvas
            self._focus_cursor = QtGui.QCursor.pos()
            if self._dock_host is not None and self._host_floating():
                self.undock()
            if self._target is not None and isinstance(self._target,ToolProxyWidget) and isinstance(item,ToolGroupItem):
                self.leave_focus()
            if self._snapshot is None:
                self._snapshot=(view,view.transform(),view.mapToScene(view.viewport().rect().center()),
                                self.saveGeometry() if self.isWindow() else None)
            self._target=item
            if item.parentItem() and item.parentItem().is_collapsed:
                item.parentItem().toggle_collapse()
            if isinstance(item,ToolProxyWidget):
                if item.header_bar.is_collapsed:
                    item.header_bar.toggle_collapse()
                item.bring_to_front()
            view.scene.clearSelection()
            item.setSelected(True)
            view.setFocus()
            self.arrange_bar()
            self.refit()
            self._refit_timer.start(28)

        def card_resized(self,card):
            if not self._shutting_down and self._target is card and not self._fitting:
                self._refit_timer.start(24)

        def refit(self):
            target=self._target
            if self._shutting_down or not self.isVisible() or self._fitting or target is None:
                return
            if not isValid(target) or target.scene() is not self.canvas.scene or not target.isVisible():
                self.leave_focus()
                return
            self._fitting=True
            try:
                view=self.canvas
                r=target.sceneBoundingRect()
                if r.isEmpty():
                    return
                # \u505c\u9760\u548c\u591a\u5de5\u5177\u9009\u62e9\u53ea\u6539\u753b\u5e03\u53d8\u6362\uff0c\u7edd\u4e0d\u8c03\u6574 Maya \u4e3b\u7a97\u53e3\u6216\u505c\u9760\u533a\u3002
                tight=(self.isWindow() and self._dock_host is None and isinstance(target,ToolProxyWidget))
                if tight:
                    if self.isMaximized() or self.isFullScreen():
                        self.showNormal()
                    frame=self.frameGeometry()
                    area=get_screen_available_geometry(frame.center()).adjusted(8,8,-8,-8)
                    dx=max(0,frame.width()-self.width())
                    dy=max(0,frame.height()-self.height())
                    extra=self.top.height()
                    ratio=min(1.,(area.width()-dx-4)/max(1,r.width()),(area.height()-dy-extra-4)/max(1,r.height()))
                    ratio=max(.01,ratio)
                    self.resize(int(r.width()*ratio+.99)+4,int(r.height()*ratio+.99)+extra+4)
                    self.layout().activate()
                    self.stack.layout().activate()
                    frame=self.frameGeometry()
                    self.move(max(area.left(),min(frame.left(),area.right()-frame.width()+1)),
                              max(area.top(),min(frame.top(),area.bottom()-frame.height()+1)))
                else:
                    ratio=min(1.25,(view.viewport().width()-12)/max(1,r.width()),(view.viewport().height()-12)/max(1,r.height()))
                    ratio=max(.01,ratio)
                view.setTransform(QtGui.QTransform.fromScale(ratio,ratio))
                view.centerOn(r.center())
                view.zoom_changed.emit(ratio)
                view.place_overlays()
            finally:
                self._fitting=False

        def leave_focus(self):
            if self._snapshot is None:
                return
            view,t,center,geometry=self._snapshot
            self._refit_timer.stop()
            self._target=self._snapshot=None
            self.arrange_bar()
            if geometry is not None and self.isWindow() and self._dock_host is None:
                self.restoreGeometry(geometry)
            self.layout().activate()
            self.stack.layout().activate()
            if isValid(view):
                view.setTransform(t)
                view.centerOn(center)
                view.zoom_changed.emit(view.get_current_zoom())
                view.place_overlays()
                view.setFocus()

        def _host_floating(self):
            return isinstance(self._dock_host,QtWidgets.QDockWidget) and self._dock_host.isFloating()

        def dock_menu(self):
            menu=blue_menu(self)
            for title,side in (("\u505c\u9760\u5de6\u4fa7","left"),("\u505c\u9760\u53f3\u4fa7","right")):
                menu.addAction(title).triggered.connect(lambda checked=False,s=side:self.dock(s))
            floating=menu.addAction("\u72ec\u7acb\u6d6e\u7a97")
            floating.setEnabled(self._dock_host is not None)
            floating.triggered.connect(self.undock)
            self.popup(menu,self.dock_btn)

        def dock(self,side="right"):
            """\u7528 Maya \u4e3b\u7a97\u53e3\u7684\u5de6\u53f3\u505c\u9760\u533a\u3002\u5173\u95ed\u4fa7\u680f\u4ec5\u9690\u85cf\u5de5\u5177\uff0c\u4e0d\u91cd\u5efa\u63d2\u4ef6\u3002"""
            self.leave_focus()
            self.stop_pick()
            main=get_maya_main_window()
            if not main:
                self.notice("\u6ca1\u6709\u627e\u5230 Maya \u4e3b\u7a97\u53e3")
                return
            host=self._dock_host
            area=QtCore.Qt.LeftDockWidgetArea if side=="left" else QtCore.Qt.RightDockWidgetArea
            if host is None:
                self._normal_box=self.saveGeometry()
                host=BlueSidePanel("Blue \u4e91\u53f0",main)
                host.setObjectName(self.DOCK)
                host.setAllowedAreas(QtCore.Qt.LeftDockWidgetArea|QtCore.Qt.RightDockWidgetArea)
                host.setAttribute(QtCore.Qt.WA_DeleteOnClose,False)
                host.setMinimumWidth(158)
                self._dock_host=host
                main.addDockWidget(area,host)
                # Qt 5 \u9700\u8981\u539f\u751f\u53e5\u67c4\u4fee\u6b63\u591a\u5c4f\u5b9a\u4f4d\u3002Qt 6 \u5f3a\u5236\u521b\u5efa\u539f\u751f\u5b50\u7a97\u53e3\u4f1a\u5e72\u6270\u5bbf\u4e3b\u9500\u6bc1\u3002
                if QtCore.qVersion().startswith("5."):
                    host.winId()
                self.hide()
                self.setWindowState(QtCore.Qt.WindowNoState)
                self.setParent(host,QtCore.Qt.Widget)
                host.setWidget(self)
            else:
                if host.isFloating():
                    host.setFloating(False)
                main.addDockWidget(area,host)
            host.show()
            self.show()
            main.resizeDocks([host],[358],QtCore.Qt.Horizontal)
            host.raise_()
            self.canvas.setFocus()
            QtCore.QTimer.singleShot(120,self._after_dock)

        def _release_panel(self):
            host=self._dock_host
            self._dock_host=None
            host.hide()
            self.hide()
            host.setWidget(None)
            main=get_maya_main_window()
            self.setParent(main,self._flags)
            main.removeDockWidget(host)
            host.deleteLater()

        def _after_dock(self):
            if isValid(self) and self._dock_host is not None and self._target is None and self.isVisible():
                cards=[c for c in self.all_cards() if c.canvas_view is self.canvas and c.isSelected()]
                if len(cards)==1:
                    self.canvas.fit_items(cards,pad=7)
                else:
                    self.canvas.frame_all_view()

        def undock(self):
            if self._dock_host is None:
                return
            self.leave_focus()
            self._release_panel()
            if self._normal_box:
                self.restoreGeometry(self._normal_box)
            self.show()
            self.raise_()
            self.activateWindow()
            self.canvas.setFocus()

        def save_button_pos(self):
            pos=self.floating_btn.pos()
            self._library["button_pos"]=[pos.x(),pos.y()]
            self._write_library()

        def shrink_at_cursor(self):
            p = QtGui.QCursor.pos()
            QtCore.QTimer.singleShot(0, lambda: isValid(self) and not self._shutting_down and self.minimize_to_floating_button(p))

        def nativeEvent(self, event_type, message):
            # Windows \u5728\u9ed8\u8ba4\u5904\u7406\u975e\u5ba2\u6237\u533a\u53cc\u51fb\u65f6\u4f1a\u5148\u6700\u5927\u5316\u3002\u53ea\u63a5\u7ba1\u6807\u9898\u680f\u7684\u53cc\u51fb\u3002
            import sys
            if sys.platform == "win32" and self.isWindow() and hasattr(self, "floating_btn"):
                from ctypes import wintypes
                msg = wintypes.MSG.from_address(int(message))
                if msg.message == 0x00A3 and msg.wParam == 2:
                    self.shrink_at_cursor()
                    return True, 0
            return super(ScriptCanvasWindow, self).nativeEvent(event_type, message)

        def sync_floating(self, *args):
            if not isValid(self) or self._shutting_down or not self._is_floating_minimized:
                return
            main = self.floating_btn.parentWidget()
            active = QtWidgets.QApplication.applicationState() == QtCore.Qt.ApplicationActive
            visible = active and (main is None or (main.isVisible() and not main.isMinimized()))
            self.floating_btn.setVisible(visible)
            if visible:
                self.floating_btn.raise_()

        def minimize_to_floating_button(self,anchor_global_pos=None):
            if self._is_floating_minimized:
                return
            self.stop_pick()
            self._is_floating_minimized=True
            if self._dock_host is not None:
                self._dock_host.hide()
            else:
                self.hide()
            self.floating_btn.place_on_screen(anchor_global_pos)
            self.floating_btn.mark_just_shown()
            self.sync_floating()

        def restore_from_floating_button(self,center_on_screen=False):
            self.floating_btn.hide()
            self._is_floating_minimized=False
            if self._dock_host is not None:
                self._dock_host.show()
                self._dock_host.raise_()
                self.show()
            else:
                if self.isMinimized() or center_on_screen:
                    self.showNormal()
                self.show()
                if center_on_screen:
                    self.move(get_screen_available_geometry(QtGui.QCursor.pos()).center()-self.rect().center())
                self.raise_()
                self.activateWindow()
            self.canvas.setFocus()
            if self._target:
                self._refit_timer.start(20)

        def popup(self,menu,button):
            exec_menu(menu,button.mapToGlobal(QtCore.QPoint(0,button.height()+4)))
            menu.deleteLater()

        def add_align_menu(self,menu):
            sub=menu.addMenu("\u5bf9\u9f50\u9009\u4e2d\u5de5\u5177")
            for mode in ("\u5de6\u5bf9\u9f50","\u53f3\u5bf9\u9f50","\u4e0a\u5bf9\u9f50","\u4e0b\u5bf9\u9f50","\u6c34\u5e73\u7b49\u8ddd","\u5782\u76f4\u7b49\u8ddd"):
                sub.addAction(mode).triggered.connect(lambda checked=False,m=mode:self.canvas.align(m))

        def install_button(self):
            install = getattr(self, "_installer", None)
            if install and install():
                self.notice("\u5de5\u5177\u67b6\u6309\u94ae\u5df2\u66f4\u65b0")

        def more_menu(self):
            menu=blue_menu(self)
            view=self.canvas
            for btn,title,fn in ((self.cap,"\u6355\u83b7\u7a97\u53e3\u2026",lambda:self.capture_menu(self.more)),
                                 (self.lib,"\u63d2\u4ef6\u5e93\u4e0e\u5e03\u5c40\u2026",lambda:self.library_menu(self.more)),
                                 (self.dock_btn,"\u505c\u9760\u65b9\u5f0f\u2026",self.dock_menu),
                                 (self.full_btn,"\u5168\u89c8\u672c\u9875    Shift + F",view.frame_all_view),
                                 (self.layout_btn,"\u81ea\u52a8\u6392\u7248",view.auto_layout_cards),
                                 (self.mini,"\u6536\u4e3a\u60ac\u6d6e\u94ae",self.minimize_to_floating_button)):
                if not btn.isVisible():
                    menu.addAction(title).triggered.connect(lambda checked=False,f=fn:QtCore.QTimer.singleShot(0,f))
            pages=menu.addMenu("\u5de5\u4f5c\u9875")
            for v in self.canvases():
                pages.addAction(v.page_title).triggered.connect(lambda checked=False,c=v:self.activate_page(c))
            pages.addAction("\u65b0\u5efa\u5de5\u4f5c\u9875\u2026").triggered.connect(self.new_page)
            menu.addSeparator()
            snap=menu.addAction("\u7f51\u683c\u5438\u9644")
            snap.setCheckable(True)
            snap.setChecked(view.snap_to_grid)
            snap.toggled.connect(lambda on:setattr(view,"snap_to_grid",on))
            thumb=menu.addAction("\u663e\u793a\u5c0f\u5730\u56fe")
            thumb.setCheckable(True)
            thumb.setChecked(view.map_enabled)
            thumb.toggled.connect(lambda on:setattr(view,"map_enabled",on))
            menu.addAction("\u6062\u590d 100%    Home").triggered.connect(view.reset_zoom_100)
            menu.addSeparator()
            menu.addAction("\u6253\u7ec4    Ctrl + G").triggered.connect(view.group_selected)
            menu.addAction("\u89e3\u7ec4    Ctrl + Shift + G").triggered.connect(view.ungroup_selected)
            self.add_align_menu(menu)
            menu.addAction("\u5168\u90e8\u6298\u53e0").triggered.connect(lambda:view.set_all_cards_collapsed(True))
            menu.addAction("\u5168\u90e8\u5c55\u5f00").triggered.connect(lambda:view.set_all_cards_collapsed(False))
            menu.addSeparator()
            menu.addAction("\u5f39\u51fa\u672c\u9875\u5de5\u5177").triggered.connect(view.detach_all_cards)
            menu.addAction("\u5f39\u51fa\u6240\u6709\u5de5\u5177").triggered.connect(self.detach_all)
            menu.addAction("\u6dfb\u52a0\u5230 Maya \u5de5\u5177\u67b6").triggered.connect(self.install_button)
            menu.addAction("\u9000\u51fa\u4e91\u53f0\u2026").triggered.connect(self.close)
            self.popup(menu,self.more)
            if isValid(self) and not self._shutting_down:
                self.sync_ui_state()

        def detach_all(self):
            self.leave_focus()
            self.flush_save()
            for v in self.canvases():
                v.detach_all_cards()

        def _quitting(self):
            if isValid(self) and not self._shutting_down:
                self.flush_save()
                self._shutting_down=True
                self.stop_pick()

        def closeEvent(self,event):
            if self._shutting_down:
                event.accept()
                return
            if self.all_cards():
                res=cmds.confirmDialog(title="\u5173\u95ed Blue \u4e91\u53f0",message="\u8fd8\u6709 {} \u4e2a\u5de5\u5177\uff0c\u5982\u4f55\u5904\u7406\uff1f".format(len(self.all_cards())),
                        button=["\u6536\u4e3a\u60ac\u6d6e\u94ae","\u5f39\u51fa\u5168\u90e8\u5e76\u9000\u51fa","\u53d6\u6d88"],defaultButton="\u6536\u4e3a\u60ac\u6d6e\u94ae",cancelButton="\u53d6\u6d88",dismissString="\u53d6\u6d88")
                if res!="\u5f39\u51fa\u5168\u90e8\u5e76\u9000\u51fa":
                    event.ignore()
                    if res=="\u6536\u4e3a\u60ac\u6d6e\u94ae":
                        self.minimize_to_floating_button()
                    return
            self.stop_pick()
            self.detach_all()
            if self.all_cards():
                event.ignore()
                return
            self._shutting_down=True
            self._refit_timer.stop()
            QtWidgets.QApplication.instance().removeEventFilter(self)
            if self._dock_host is not None:
                self._release_panel()
            self.floating_btn.hide()
            self.floating_btn.deleteLater()
            event.accept()

    """Blue \u4e91\u53f0\u3002\u666e\u901a\u6253\u5f00\u590d\u7528\u73b0\u6709\u7a97\u53e3\uff0c\u53f3\u952e\u91cd\u8f7d\u8fc1\u79fb\u6d3b\u52a8\u5de5\u5177\u3002"""


    def show(reload=False, installer=None):
        app = QtWidgets.QApplication.instance()
        old = getattr(app, "_blue_workbench_v11", None)
        main = get_maya_main_window()
        snapshot = geometry = side = None
        contexts, tools, links = {}, [], []
        if old is not None and isValid(old) and not old._shutting_down:
            if not reload and getattr(old, "_blue_version", None) == WORKBENCH_VERSION:
                old.restore_from_floating_button()
                return old
            if old._launching:
                old.notice("\u8bf7\u7b49\u811a\u672c\u542f\u52a8\u5b8c\u6210\u518d\u91cd\u8f7d")
                return old
            old.leave_focus()
            snapshot = old._snapshot_layout()
            contexts = old._script_contexts
            if old._dock_host is not None:
                area = main.dockWidgetArea(old._dock_host)
                side = "left" if area == QtCore.Qt.LeftDockWidgetArea else "right"
            else:
                geometry = old.saveGeometry()
            for card in old.all_cards():
                w = card._keep_alive_widget
                if card.window_state.get("linked"):
                    links.append((card.orig_title.rsplit(" \xb7 \u5173\u8054", 1)[0], "\u4fdd\u7559\u539f\u751f\u5de5\u4f5c\u533a", w.target, w.control))
                else:
                    tools.append((w, getattr(card, "_script_file", "")))
            old.detach_all()
            if old.all_cards() or not old.close():
                old.notice("\u8fd8\u6709\u65e0\u6cd5\u5f39\u51fa\u7684\u5de5\u5177\uff0c\u5df2\u4fdd\u7559\u539f\u4e91\u53f0")
                return old
        win = ScriptCanvasWindow(parent=main)
        app._blue_workbench_v11 = win
        win._blue_version = WORKBENCH_VERSION
        win._installer = installer
        win._script_contexts = contexts
        if geometry is not None:
            win.restoreGeometry(geometry)
        if side:
            win.dock(side)
        win.restore_from_floating_button()
        if snapshot:
            win._batch = True
            try:
                for w, path in tools:
                    if isValid(w):
                        card = win._do_capture_widget(w)
                        if card:
                            card._script_file = path
                for args in links:
                    win._link_native(*args)
            finally:
                win._batch = False
            win._restore_layout(snapshot, auto=False)
        return win

    TAG = "BlueWorkbench/launch"

    def make_button(command, icon, menus):
        top = mel.eval("$blueShelf = $gShelfTopLevel")
        shelf = cmds.shelfTabLayout(top, query=True, selectTab=True)
        if not shelf:
            cmds.warning("\u8bf7\u5148\u9009\u62e9 Maya \u5de5\u5177\u67b6\u9875\u7b7e")
            return
        old = []
        for tab in cmds.shelfTabLayout(top, query=True, childArray=True) or []:
            if not cmds.shelfLayout(tab, exists=True):
                continue
            for child in cmds.shelfLayout(tab, query=True, childArray=True) or []:
                if not cmds.shelfButton(child, exists=True):
                    continue
                source = cmds.shelfButton(child, query=True, command=True) or ""
                owned = cmds.shelfButton(child, query=True, docTag=True) == TAG
                legacy = (cmds.shelfButton(child, query=True, label=True) == "Blue Workbench"
                          and "runpy.run_path(" in source and "BlueWorkbench.py" in source)
                if owned or legacy:
                    old.append(child)
        button = cmds.shelfButton(parent=shelf, label="Blue Workbench", annotation="Blue Workbench 12",
            docTag=TAG, image=icon if os.path.isfile(icon) else "pythonFamily.png",
            sourceType="python", command=command)
        if menus:
            popup = cmds.popupMenu(parent=button, button=3)
            for label, code in menus:
                cmds.menuItem(parent=popup, label=label, command=code, sourceType="python")
        for child in old:
            cmds.deleteUI(child)
        return button




    def install_direct():
        filename = _entry
        if not os.path.isfile(filename) or not os.path.basename(filename).lower().startswith("blueworkbench"):
            paths = cmds.fileDialog2(fileMode=1, fileFilter="Python (*.py)", caption="\u9009\u62e9\u4e91\u53f0\u5355\u6587\u4ef6\u76f4\u8dd1\u7248")
            if not paths:
                return
            filename = paths[0]
        cmd = "import runpy\nrunpy.run_path(" + ascii(filename) + ")"
        return make_button(cmd, "", [])

    return show(installer=install_direct)

def onMayaDroppedPythonFile(*args, **kwargs):
    import sys
    my_script_canvas.restore_from_floating_button()
    if __name__.lower().startswith("blueworkbench"):
        sys.modules.pop(__name__, None)
    return True

my_script_canvas = _blue_direct(globals().get("__file__", "") or "")
