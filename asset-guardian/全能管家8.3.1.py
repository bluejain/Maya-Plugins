# -*- coding: utf-8 -*-
"""全能资产管家 8.3.1 · Maya Python 脚本编辑器直接运行版。"""
import maya.cmds as cmds
import maya.api.OpenMaya as oma
import os
import re
import maya.mel as mel
import maya.OpenMayaUI as omui
import math
import json
import uuid
from functools import wraps
from collections import deque
import sys
import time
import colorsys
import glob
import shutil
import filecmp


def _ag_undo(func):
    """装饰器：将多步 Maya 操作自动打包为单步 Ctrl+Z 撤销事务，彻底避免 with 语句缩进报错"""
    def wrapper(*args, **kwargs):
        import maya.cmds as _cmds
        _cmds.undoInfo(openChunk=True, chunkName=func.__name__)
        try:
            return func(*args, **kwargs)
        finally:
            _cmds.undoInfo(closeChunk=True)
    return wrapper


class ArchiveEvents:
    def _start_archive_watch(self):
        self._archive_callbacks = []
        self._archive_active = True
        self._archive_pending = set()
        self._archive_editing = False
        self._archive_signature = self._archive_tree()
        cmds.scriptJob(uiDeleted=[self.workspace_name, self._stop_archive_watch], runOnce=True)
        for event in ("Undo", "Redo"):
            cmds.scriptJob(event=[event, self._archive_undo], parent=self.workspace_name)
        self._archive_callbacks.append(oma.MDagMessage.addParentAddedCallback(self._archive_event))
        self._archive_callbacks.append(oma.MDagMessage.addParentRemovedCallback(self._archive_event))
        self._archive_callbacks.append(oma.MNodeMessage.addNameChangedCallback(
            oma.MObject.kNullObj, self._archive_renamed))
        self._watch_archive_nodes()

    def _stop_archive_watch(self, *_):
        self._archive_active = False
        self._drop_callbacks(self._archive_callbacks)
        self._drop_callbacks(self._node_callbacks)
        self._drop_callbacks(self._manual_callbacks)

    @staticmethod
    def _drop_callbacks(callbacks):
        while callbacks:
            try:
                oma.MMessage.removeCallback(callbacks.pop())
            except RuntimeError:
                pass

    def _archive_tree(self):
        if not cmds.objExists(self._archive):
            return ()
        nodes = cmds.listRelatives(self._archive, allDescendents=True, fullPath=True, type="transform") or []
        # 组改名只需更新文字。层级变化才重新计算排版。
        uuids = {node: cmds.ls(node, uuid=True)[0] for node in [self._archive] + nodes}
        return tuple(sorted((uid, uuids.get(node.rpartition("|")[0], "")) for node, uid in uuids.items()))

    def _watch_archive_nodes(self):
        self._drop_callbacks(getattr(self, "_node_callbacks", []))
        self._node_callbacks = []
        self._watch_manual_labels()
        if not cmds.objExists(self._archive):
            return
        paths = cmds.listRelatives(self._archive, allDescendents=True, fullPath=True, type="transform") or []
        for path in [self._archive] + paths:
            selected = oma.MSelectionList()
            selected.add(path)
            obj = selected.getDependNode(0)
            self._node_callbacks.append(oma.MNodeMessage.addAttributeChangedCallback(obj, self._archive_attribute))

    def _watch_manual_labels(self):
        self._drop_callbacks(getattr(self, "_manual_callbacks", []))
        self._manual_callbacks = []
        if not getattr(self, "_archive_active", False):
            return
        for label, uid in self._label_nodes():
            paths = cmds.ls(uid, long=True) or []
            if not paths or paths[0].startswith(self._archive + "|") or paths[0] == self._archive:
                continue
            selected = oma.MSelectionList()
            selected.add(paths[0])
            self._manual_callbacks.append(oma.MNodeMessage.addAttributeChangedCallback(
                selected.getDependNode(0), self._archive_attribute, "manual"))

    def _archive_attribute(self, msg, plug, other, data):
        if self._archive_editing or not msg & oma.MNodeMessage.kAttributeSet:
            return
        attr = plug.partialName(useLongNames=True)
        if attr.startswith(("useOutlinerColor", "outlinerColor")):
            self._schedule_archive("color")
        elif attr.startswith(("visibility", "translate", "rotate", "scale", "shear", "offsetParentMatrix")):
            self._schedule_archive("manual" if data == "manual" else "position")

    def _archive_renamed(self, obj, old_name, data):
        if self._archive_editing or not obj.hasFn(oma.MFn.kTransform):
            return
        path = oma.MFnDagNode(obj).fullPathName()
        if old_name == self.BACKUP_GRP or path == self._archive or path.startswith(self._archive + "|"):
            self._schedule_archive()

    def _archive_event(self, first, second, data):
        if self._archive_editing or "tree" in self._archive_pending:
            return
        for path in (first, second):
            name = path.fullPathName()
            if name == self._archive or name.startswith(self._archive + "|"):
                self._schedule_archive()
                break

    def _archive_undo(self, *_):
        # 撤销队列已包含联动结果。仅重新绑定节点，避免新操作截断重做队列。
        if self._archive_active:
            self._archive_signature = self._archive_tree()
            self._watch_archive_nodes()
            self._backup_status()

    def _schedule_archive(self, change="tree"):
        if not self._archive_active or self._archive_editing:
            return
        if oma.MGlobal.isUndoing() or oma.MGlobal.isRedoing():
            return
        from maya.OpenMaya import MFileIO
        if MFileIO.isReadingFile() or MFileIO.isNewingFile():
            return
        # 在 Maya 完成整次打组/解组后读取最终 DAG，合并同一轮的回调。
        queued = bool(self._archive_pending)
        self._archive_pending.add(change)
        if queued:
            return
        try:
            cmds.scriptJob(idleEvent=self._flush_archive, runOnce=True,
                           compressUndo=True, parent=self.workspace_name)
        except RuntimeError:
            self._archive_pending.clear()
            raise

    def _flush_archive(self, *_):
        changes, self._archive_pending = self._archive_pending, set()
        if not self._archive_active or not changes:
            return
        self._archive_editing = True
        try:
            if "tree" in changes:
                signature = self._archive_tree()
                if signature != self._archive_signature:
                    self._archive_signature = signature
                    self._watch_archive_nodes()
                    self._layout_archive()
            if changes - {"color"}:
                self._update_labels(backup_only="manual" not in changes)
                self._backup_status()
            if "color" in changes:
                self._sync_label_colors()
        except (RuntimeError, ValueError, TypeError) as exc:
            self.log(f"备份联动未完成。{exc}", "warn")
        finally:
            self._archive_editing = False


# 兼容 Maya 2020-2024 (PySide2) 与 Maya 2025+ (PySide6)
try:
    from PySide2 import QtWidgets, QtCore, QtGui
    from shiboken2 import isValid, getCppPointer
    ActionClass = QtWidgets.QAction
except ImportError:
    from PySide6 import QtWidgets, QtCore, QtGui
    from shiboken6 import isValid, getCppPointer
    ActionClass = QtGui.QAction

TEXTURE_RULES = {
    'mra_pack':   ['mrae', 'mrao', 'mra', 'metalroughao', 'metallicroughnessao', 'maskmap', 'packed', 'pack'],
    'base_color': ['basecolor', 'albedo', 'diffuse', 'color', 'diff', 'col', 'bc', 'd', 'c', 'b'],
    'normal':     ['normal', 'norm', 'nrm', 'nor', 'nml', 'n'],
    'roughness':  ['roughness', 'rough', 'rgh', 'gloss', 'r'],
    'metalness':  ['metallic', 'metalness', 'metal', 'met', 'mtl', 'm'],
    'specular':   ['specular', 'spec', 'spc', 's'],
    'ao':         ['ambientocclusion', 'occlusion', 'ao'],
    'emission':   ['emission', 'emissive', 'emit', 'emi', 'e'],
    'opacity':    ['opacity', 'alpha', 'opac', 'op', 'o', 'a'],
    'height':     ['height', 'disp', 'displacement', 'bump', 'bmp', 'dsp', 'h']
}

CHANNEL_LABELS = {
    'base_color': '基础颜色 (BaseColor)',
    'normal':     '法线贴图 (Normal)',
    'roughness':  '粗糙度 (Roughness)',
    'metalness':  '金属度 (Metalness)',
    'specular':   '高光颜色 (Specular)',
    'ao':         '环境光遮蔽 (AO)',
    'emission':   '自发光 (Emission)',
    'opacity':    '透明度 (Opacity)',
    'height':     '置换/高度 (Height)'
}

SUPPORTED_EXTS = (
    '.psd', '.psb', '.png', '.jpg', '.jpeg', '.tga',
    '.tif', '.tiff', '.exr', '.hdr', '.tx', '.dds', '.bmp'
)

FILE_DIALOG_FILTER = (
    "贴图文件 (*.tga *.psd *.psb *.png *.jpg *.jpeg *.tif *.tiff *.exr *.hdr *.tx *.dds *.bmp);;"
    "TGA 贴图 (*.tga);;"
    "Photoshop 文件 (*.psd *.psb);;"
    "常规图片 (*.png *.tga *.jpg *.jpeg *.tif *.tiff *.bmp);;"
    "所有文件 (*.*)"
)

HDR_DIALOG_FILTER = "HDR 环境贴图 (*.hdr *.exr *.tx *.jpg *.jpeg *.png *.tif *.tiff);;所有文件 (*.*)"

PBR_SHADER_TYPES = ('standardSurface', 'aiStandardSurface')
DEFAULT_LOCKED_SHADERS = ('lambert1', 'standardSurface1', 'particleCloud1', 'shaderGlow1')

UTILITY_PASSTHROUGH_TYPES = (
    'bump2d', 'aiNormalMap', 'displacementShader', 'aiMultiply',
    'reverse', 'blendColors', 'luminance', 'remapHsv',
    'colorCorrect', 'aiColorCorrect', 'remapValue'
)

_IGNORED_DST_TYPES = (
    'defaultTextureList', 'defaultRenderUtilityList', 'defaultShaderList',
    'defaultLightList', 'nodeGraphEditorInfo', 'materialInfo', 'hyperGraphInfo',
    'hyperLayout', 'hyperView', 'renderLayer', 'displayLayer'
)

HDR_DOME_TRANSFORM = "Auto_HDR_EnvDome"
HDR_DOME_FILE_NODE = "Auto_HDR_EnvFile"


class NoWheelSlider(QtWidgets.QSlider):
    def __init__(self, *args, **kwargs):
        QtWidgets.QSlider.__init__(self, *args, **kwargs)
        self.setFocusPolicy(QtCore.Qt.StrongFocus)

    def wheelEvent(self, event):
        event.ignore()


class NoWheelDoubleSpinBox(QtWidgets.QDoubleSpinBox):
    def __init__(self, *args, **kwargs):
        QtWidgets.QDoubleSpinBox.__init__(self, *args, **kwargs)
        self.setFocusPolicy(QtCore.Qt.StrongFocus)

    def wheelEvent(self, event):
        event.ignore()


class NoWheelComboBox(QtWidgets.QComboBox):
    def __init__(self, *args, **kwargs):
        QtWidgets.QComboBox.__init__(self, *args, **kwargs)
        self.setFocusPolicy(QtCore.Qt.StrongFocus)

    def wheelEvent(self, event):
        event.ignore()


class ChannelSlotTableWidget(QtWidgets.QTableWidget):
    """支持在通道卡槽之间直接拖拽移动/互换/复制贴图，同时支持从外部拖入单张贴图"""
    channelDragDropped = QtCore.Signal(int, int, bool)
    externalFileDroppedOnRow = QtCore.Signal(int, str)

    def __init__(self, rows, cols, parent=None):
        QtWidgets.QTableWidget.__init__(self, rows, cols, parent)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.viewport().setAcceptDrops(True)
        self.setDragDropOverwriteMode(False)
        self.setDropIndicatorShown(True)
        self.setDragDropMode(QtWidgets.QAbstractItemView.DragDrop)
        self._drag_source_row = -1

    def _get_event_pos(self, event):
        if hasattr(event, 'position'):
            return event.position().toPoint()
        return event.pos()

    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            pos = self._get_event_pos(event)
            self._drag_source_row = self.rowAt(pos.y())
        QtWidgets.QTableWidget.mousePressEvent(self, event)

    def dragEnterEvent(self, event):
        if event.source() == self or event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        if event.source() == self or event.mimeData().hasUrls():
            pos = self._get_event_pos(event)
            hover_row = self.rowAt(pos.y())
            if hover_row >= 0:
                self.selectRow(hover_row)
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        pos = self._get_event_pos(event)
        target_row = self.rowAt(pos.y())
        if target_row < 0:
            event.ignore()
            return

        if event.mimeData().hasUrls():
            for u in event.mimeData().urls():
                fpath = u.toLocalFile()
                if os.path.isfile(fpath) and fpath.lower().endswith(SUPPORTED_EXTS):
                    self.externalFileDroppedOnRow.emit(target_row, fpath.replace('\\', '/'))
                    break
            event.acceptProposedAction()
            return

        if event.source() == self and self._drag_source_row >= 0:
            src_row = self._drag_source_row
            self._drag_source_row = -1
            if src_row != target_row:
                is_copy = bool(event.keyboardModifiers() & QtCore.Qt.ControlModifier)
                self.channelDragDropped.emit(src_row, target_row, is_copy)
            event.accept()
            return

        event.ignore()


# ==========================================
# 3. 贴图识别、节点图追踪、反转/去色与 MRA 拆分核心逻辑
# ==========================================
def _get_real_outgoing_plugs(node):
    """获取节点的真实下游目标接口（过滤 Maya 默认贴图/工具列表节点）"""
    if not node or not cmds.objExists(node):
        return []
    dst_plugs = cmds.listConnections(node, source=False, destination=True, plugs=True) or []
    real = []
    for dp in dst_plugs:
        d_node = dp.split('.')[0]
        if cmds.objExists(d_node) and cmds.nodeType(d_node) not in _IGNORED_DST_TYPES:
            real.append(dp)
    return real


def _cleanup_orphan_upstream_nodes(start_nodes):
    """递归清理已无下游连接的中间工具节点与独立 file / place2dTexture 节点（保护多通道共用 MRA）"""
    visited = set()
    queue = list(set(start_nodes))
    while queue:
        node = queue.pop(0)
        if node in visited or not cmds.objExists(node):
            continue
        visited.add(node)
        if _get_real_outgoing_plugs(node):
            continue

        ntype = cmds.nodeType(node)
        if ntype in UTILITY_PASSTHROUGH_TYPES:
            upstream = cmds.listConnections(node, source=True, destination=False) or []
            if cmds.objExists(node):
                try:
                    cmds.delete(node)
                except Exception:
                    pass
            for up in set(upstream):
                if up not in visited and cmds.objExists(up):
                    queue.append(up)
        elif ntype == 'file':
            p2ds = cmds.listConnections(node, source=True, destination=False, type='place2dTexture') or []
            if cmds.objExists(node):
                try:
                    cmds.delete(node)
                except Exception:
                    pass
            for p2d in set(p2ds):
                if cmds.objExists(p2d) and not _get_real_outgoing_plugs(p2d):
                    try:
                        cmds.delete(p2d)
                    except Exception:
                        pass


def trace_upstream_file_plug(target_plug, visited=None, depth=0):
    """沿指定输入接口向上游递归查找最终的 file 贴图节点及其原始输出通道名"""
    if visited is None:
        visited = set()
    if depth > 6 or not target_plug or not cmds.objExists(target_plug):
        return None, ''

    conns = cmds.listConnections(target_plug, source=True, destination=False, plugs=True) or []
    if not conns:
        return None, ''

    src_plug = conns[0]
    node = src_plug.split('.')[0]
    out_attr = src_plug.split('.', 1)[1] if '.' in src_plug else ''
    if node in visited or not cmds.objExists(node):
        return None, ''
    visited.add(node)

    ntype = cmds.nodeType(node)
    if ntype == 'file':
        return node, out_attr

    attr_priority = {
        'bump2d':             ['bumpValue'],
        'aiNormalMap':        ['input'],
        'displacementShader': ['displacement'],
        'reverse':            ['inputX', 'input', 'inputY', 'inputZ'],
        'blendColors':        ['blender', 'color1', 'color2'],
        'luminance':          ['value'],
        'remapHsv':           ['color'],
        'colorCorrect':       ['inColor'],
        'aiColorCorrect':     ['input'],
        'aiMultiply':         ['input1', 'input2'],
        'remapValue':         ['inputValue']
    }

    if ntype in attr_priority:
        for attr in attr_priority[ntype]:
            if cmds.attributeQuery(attr, node=node, exists=True):
                fn, fn_attr = trace_upstream_file_plug(f"{node}.{attr}", visited, depth + 1)
                if fn:
                    return fn, fn_attr
    return None, ''


def texture_has_alpha_channel(filepath, file_node=None):
    """
    精准检测 TGA / PNG / TIF 等贴图是否真实包含 Alpha 通道 (32-bit RGBA vs 24-bit RGB)。
    如果 TGA 只有 RGB 三个通道 (24位色深，无 Alpha)，返回 False，从而自动跳过自发光连接！
    """
    if not filepath or not os.path.isfile(filepath):
        return False

    ext = os.path.splitext(filepath)[1].lower()

    if ext == '.tga':
        try:
            with open(filepath, 'rb') as f:
                header = f.read(18)
            if len(header) >= 18:
                pixel_depth = header[16] if isinstance(header[16], int) else ord(header[16])
                img_desc = header[17] if isinstance(header[17], int) else ord(header[17])
                alpha_bits = img_desc & 0x0F
                if pixel_depth == 32 or alpha_bits > 0:
                    return True
                return False
        except Exception:
            pass

    try:
        img = QtGui.QImage(filepath)
        if not img.isNull():
            return bool(img.hasAlphaChannel())
    except Exception:
        pass

    if file_node and cmds.objExists(file_node):
        if cmds.attributeQuery('fileHasAlpha', node=file_node, exists=True):
            try:
                return bool(cmds.getAttr(f"{file_node}.fileHasAlpha"))
            except Exception:
                pass

    return False


def is_hdri_environment_file(filepath):
    ext = os.path.splitext(filepath)[1].lower()
    name_lower = os.path.splitext(os.path.basename(filepath))[0].lower()
    if ext == '.hdr':
        return True
    if ext == '.exr' and any(k in name_lower for k in ('hdr', 'hdri', 'env', 'studio', 'sky')):
        if detect_texture_type(os.path.basename(filepath)) is None:
            return True
    return False


def detect_texture_type(filename):
    name_no_ext = os.path.splitext(filename)[0].lower()
    tokens = [t for t in re.split(r'[_\-\.\s]+', name_no_ext) if t]

    for token in reversed(tokens):
        for tex_type, keywords in TEXTURE_RULES.items():
            if token in keywords:
                return tex_type

    all_pairs = []
    for tex_type, keywords in TEXTURE_RULES.items():
        for kw in keywords:
            if len(kw) >= 2:
                all_pairs.append((kw, tex_type))
    all_pairs.sort(key=lambda x: len(x[0]), reverse=True)

    for kw, tex_type in all_pairs:
        if name_no_ext.endswith(kw):
            return tex_type
    return None


def get_material_prefix(filepaths):
    if not filepaths:
        return "Auto_Mtl"
    basename = os.path.splitext(os.path.basename(filepaths[0]))[0]
    tokens = [t for t in re.split(r'[_\-\.\s]+', basename) if t]
    all_keywords = set(kw for kws in TEXTURE_RULES.values() for kw in kws)
    clean_tokens = [t for t in tokens if t.lower() not in all_keywords]
    if clean_tokens:
        return "_".join(clean_tokens)
    elif len(tokens) > 1:
        return "_".join(tokens[:-1])
    return basename


def ensure_shader_plugin(shader_type):
    if shader_type == 'aiStandardSurface':
        if not cmds.pluginInfo('mtoa', query=True, loaded=True):
            try:
                cmds.loadPlugin('mtoa', quiet=True)
            except Exception:
                cmds.warning("[提示] 未能加载 Arnold (mtoa) 插件，已自动切换为 standardSurface 材质。")
                return 'standardSurface'
    return shader_type


def get_sg_assigned_items_for_shape(sg, shape):
    if not sg or not cmds.objExists(sg) or not shape or not cmds.objExists(shape):
        return []
    parent_tr = (cmds.listRelatives(shape, parent=True, fullPath=True) or [None])[0]
    short_tr = parent_tr.split('|')[-1] if parent_tr else ''
    short_sh = shape.split('|')[-1]

    members = cmds.sets(sg, query=True) or []
    matched = []
    for m in members:
        base_part = m.split('.')[0].split('|')[-1]
        if base_part in (short_tr, short_sh):
            if '.' in m:
                comp = m.split('.', 1)[1]
                target_prefix = parent_tr if parent_tr else shape
                matched.append(f"{target_prefix}.{comp}")
            else:
                matched.append(parent_tr if parent_tr else shape)
    return matched


def shader_has_file_textures(shader, sg=None):
    """检测某个材质球或其 SG 是否连接有任何 file 贴图节点"""
    if not shader or not cmds.objExists(shader):
        return False
    nodes_to_check = [shader]
    if sg and cmds.objExists(sg):
        disp = cmds.listConnections(f"{sg}.displacementShader", source=True, destination=False) or []
        nodes_to_check.extend(disp)
    for n in nodes_to_check:
        hist = cmds.listHistory(n, pruneDagObjects=True) or []
        if cmds.ls(hist, type='file'):
            return True
    return False


def get_transforms_from_sg(sg):
    """获取某个 ShadingGroup 关联的所有模型 Transform 节点列表"""
    if not sg or not cmds.objExists(sg):
        return []
    members = cmds.sets(sg, query=True) or []
    transforms = []
    seen = set()

    for m in members:
        base_node = m.split('.')[0]
        if not cmds.objExists(base_node):
            continue
        ntype = cmds.nodeType(base_node)
        tr = None
        if ntype in ('mesh', 'nurbsSurface', 'subdiv'):
            parents = cmds.listRelatives(base_node, parent=True, fullPath=True) or []
            tr = parents[0] if parents else None
        elif ntype == 'transform':
            tr = (cmds.ls(base_node, long=True) or [base_node])[0]

        if tr and tr not in seen and not tr.endswith(HDR_DOME_TRANSFORM):
            seen.add(tr)
            transforms.append(tr)
    return transforms


def find_scene_objects_by_material_mode(mode='custom_material', target_sg=None):
    """扫描场景中符合指定材质条件的模型对象"""
    if mode == 'specific_sg':
        return get_transforms_from_sg(target_sg)

    all_shapes = cmds.ls(type=('mesh', 'nurbsSurface', 'subdiv'), long=True, noIntermediate=True) or []
    matched_transforms = []
    seen_tr = set()

    initial_shader = cmds.listConnections('initialShadingGroup.surfaceShader', s=True, d=False) or []
    initial_has_tex = bool(initial_shader and shader_has_file_textures(initial_shader[0], 'initialShadingGroup'))

    for shape in all_shapes:
        parents = cmds.listRelatives(shape, parent=True, fullPath=True) or []
        if not parents:
            continue
        tr = parents[0]
        if tr in seen_tr or tr.endswith(HDR_DOME_TRANSFORM):
            continue

        sgs = list(set(cmds.listConnections(shape, type='shadingEngine') or []))
        if not sgs:
            continue

        active_sgs = []
        for sg in sgs:
            if len(sgs) > 1 and sg == 'initialShadingGroup':
                if not get_sg_assigned_items_for_shape(sg, shape):
                    continue
            active_sgs.append(sg)
        if not active_sgs:
            active_sgs = sgs

        has_custom_mat = any(sg != 'initialShadingGroup' for sg in active_sgs) or initial_has_tex
        has_texture = False
        for sg in active_sgs:
            shds = cmds.listConnections(f"{sg}.surfaceShader") or []
            if shds and shader_has_file_textures(shds[0], sg):
                has_texture = True
                break

        if mode == 'custom_material' and has_custom_mat:
            seen_tr.add(tr)
            matched_transforms.append(tr)
        elif mode == 'textured_only' and has_texture:
            seen_tr.add(tr)
            matched_transforms.append(tr)
        elif mode == 'default_white' and (not has_custom_mat and not has_texture):
            seen_tr.add(tr)
            matched_transforms.append(tr)

    return matched_transforms


def get_scene_active_material_summary():
    """获取场景中所有正在被模型使用的材质球列表及其关联物体数"""
    summary = []
    for sg in cmds.ls(type='shadingEngine') or []:
        if sg == 'initialParticleSE':
            continue
        shds = cmds.listConnections(f"{sg}.surfaceShader") or []
        if not shds:
            continue
        trs = get_transforms_from_sg(sg)
        if not trs:
            continue
        shd = shds[0]
        has_tex = shader_has_file_textures(shd, sg)
        summary.append({
            'shader': shd,
            'sg': sg,
            'shader_type': cmds.nodeType(shd),
            'count': len(trs),
            'has_tex': has_tex
        })
    summary.sort(key=lambda x: (x['sg'] == 'initialShadingGroup', not x['has_tex'], x['shader'].lower()))
    return summary


def get_all_material_slots_from_selection(selection=None):
    if selection is None:
        selection = cmds.ls(selection=True, long=True)
    if not selection:
        return []

    slots = []
    seen_sgs = set()

    for item in selection:
        if not cmds.objExists(item):
            continue
        ntype = cmds.nodeType(item)
        if ntype == 'shadingEngine':
            shaders = cmds.listConnections(f"{item}.surfaceShader") or []
            if shaders and item not in seen_sgs:
                seen_sgs.add(item)
                slots.append({
                    'shader': shaders[0],
                    'sg': item,
                    'shader_type': cmds.nodeType(shaders[0]),
                    'faces': cmds.sets(item, query=True) or []
                })
        elif cmds.ls(item, materials=True):
            sgs = cmds.listConnections(item, type='shadingEngine') or []
            sg = sgs[0] if sgs else None
            if sg and sg not in seen_sgs:
                seen_sgs.add(sg)
                slots.append({
                    'shader': item,
                    'sg': sg,
                    'shader_type': ntype,
                    'faces': cmds.sets(sg, query=True) or []
                })
    if slots:
        return slots

    shapes = cmds.ls(selection, dag=True, leaf=True, shapes=True, long=True, noIntermediate=True) or []
    if not shapes:
        obj_roots = list(set(s.split('.')[0] for s in selection if '.' in s and cmds.objExists(s.split('.')[0])))
        if obj_roots:
            shapes = cmds.ls(obj_roots, dag=True, leaf=True, shapes=True, long=True, noIntermediate=True) or []

    valid_shapes = [s for s in shapes if cmds.nodeType(s) in ('mesh', 'nurbsSurface', 'subdiv')]

    for shape in valid_shapes:
        sgs = cmds.listConnections(shape, type='shadingEngine') or []
        unique_sgs = []
        for sg in sgs:
            if sg not in unique_sgs:
                unique_sgs.append(sg)

        for sg in unique_sgs:
            assigned_items = get_sg_assigned_items_for_shape(sg, shape)
            if len(unique_sgs) > 1 and sg == 'initialShadingGroup' and not assigned_items:
                continue
            shaders = cmds.listConnections(f"{sg}.surfaceShader") or []
            if not shaders:
                continue
            shd = shaders[0]

            if sg not in seen_sgs:
                seen_sgs.add(sg)
                slots.append({
                    'shader': shd,
                    'sg': sg,
                    'shader_type': cmds.nodeType(shd),
                    'faces': assigned_items
                })
            else:
                for existing in slots:
                    if existing['sg'] == sg:
                        existing['faces'].extend(assigned_items)
                        break

    return slots


def is_default_material(shader, sg):
    return shader in DEFAULT_LOCKED_SHADERS or sg == 'initialShadingGroup'


def upgrade_legacy_shader_to_pbr(old_shader, sg, preferred_type='standardSurface', default_roughness=0.55):
    actual_type = ensure_shader_plugin(preferred_type)

    if is_default_material(old_shader, sg):
        new_shader = cmds.shadingNode(actual_type, asShader=True, name="Auto_Standard_MAT")
        new_sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=f"{new_shader}SG")
        cmds.connectAttr(f"{new_shader}.outColor", f"{new_sg}.surfaceShader", f=True)
        cmds.setAttr(f"{new_shader}.specularRoughness", default_roughness)
        return new_shader, new_sg, True

    orig_name = old_shader.split('|')[-1]
    old_color_conn = (cmds.listConnections(f"{old_shader}.color", source=True, destination=False, plugs=True) or [None])[0] \
        if cmds.attributeQuery('color', node=old_shader, exists=True) else None
    old_norm_conn = (cmds.listConnections(f"{old_shader}.normalCamera", source=True, destination=False, plugs=True) or [None])[0] \
        if cmds.attributeQuery('normalCamera', node=old_shader, exists=True) else None
    old_color_val = None
    if not old_color_conn and cmds.attributeQuery('color', node=old_shader, exists=True):
        try:
            old_color_val = cmds.getAttr(f"{old_shader}.color")[0]
        except Exception:
            pass

    temp_old_name = cmds.rename(old_shader, f"{orig_name}_legacyTmp")
    new_shader = cmds.shadingNode(actual_type, asShader=True, name=orig_name)
    cmds.setAttr(f"{new_shader}.specularRoughness", default_roughness)

    if old_color_conn:
        try:
            cmds.connectAttr(old_color_conn, f"{new_shader}.baseColor", f=True)
        except Exception:
            pass
    elif old_color_val:
        try:
            cmds.setAttr(f"{new_shader}.baseColor", old_color_val[0], old_color_val[1], old_color_val[2], type="double3")
        except Exception:
            pass

    if old_norm_conn:
        try:
            cmds.connectAttr(old_norm_conn, f"{new_shader}.normalCamera", f=True)
        except Exception:
            pass

    cmds.connectAttr(f"{new_shader}.outColor", f"{sg}.surfaceShader", f=True)
    if cmds.objExists(temp_old_name):
        cmds.delete(temp_old_name)

    return new_shader, sg, False


def get_basecolor_plug(shader):
    if not shader or not cmds.objExists(shader):
        return None
    if cmds.attributeQuery('baseColor', node=shader, exists=True):
        return f"{shader}.baseColor"
    if cmds.attributeQuery('color', node=shader, exists=True):
        return f"{shader}.color"
    return None


def _find_desat_chain(target_plug):
    """检测颜色接口是否已接入本工具的去色链 (src -> luminance -> blendColors -> target_plug)"""
    if not target_plug or not cmds.objExists(target_plug):
        return None
    conns = cmds.listConnections(target_plug, source=True, destination=False, plugs=True) or []
    if not conns:
        return None
    src_plug = conns[0]
    blend_node = src_plug.split('.')[0]
    if cmds.nodeType(blend_node) != 'blendColors':
        return None
    lum_conns = cmds.listConnections(f"{blend_node}.blender", source=True, destination=False, plugs=True) or []
    if not lum_conns:
        return None
    lum_node = lum_conns[0].split('.')[0]
    if cmds.nodeType(lum_node) != 'luminance':
        return None
    orig_conns = cmds.listConnections(f"{lum_node}.value", source=True, destination=False, plugs=True) or []
    orig_plug = orig_conns[0] if orig_conns else None
    return {
        'blend_node': blend_node,
        'blend_out_plug': src_plug,
        'lum_node': lum_node,
        'orig_plug': orig_plug
    }


def apply_roughness_invert_on_shader(shader, invert=False):
    """
    通过原生 reverse 节点实时反转粗糙度贴图 (1 - Roughness / Glossiness 互转)。
    不修改 file.invert 属性，完全兼容 MRA 合并贴图而不影响金属度/AO/自发光通道。
    """
    if not shader or not cmds.objExists(shader):
        return False
    if not cmds.attributeQuery('specularRoughness', node=shader, exists=True):
        return False

    target_plug = f"{shader}.specularRoughness"
    conns = cmds.listConnections(target_plug, source=True, destination=False, plugs=True) or []
    if not conns:
        return False

    src_plug = conns[0]
    src_node = src_plug.split('.')[0]
    src_type = cmds.nodeType(src_node)

    if invert:
        if src_type == 'reverse':
            return True
        if src_type == 'file' and cmds.attributeQuery('invert', node=src_node, exists=True):
            try:
                if cmds.getAttr(f"{src_node}.invert") and len(_get_real_outgoing_plugs(src_node)) <= 1:
                    return True
            except Exception:
                pass
        rev_node = cmds.shadingNode('reverse', asUtility=True, name=f"{shader}_roughInvert")
        cmds.connectAttr(src_plug, f"{rev_node}.inputX", f=True)
        cmds.connectAttr(f"{rev_node}.outputX", target_plug, f=True)
        try:
            cmds.dgdirty(rev_node)
        except Exception:
            pass
        return True
    else:
        if src_type == 'reverse':
            in_conns = cmds.listConnections(f"{src_node}.inputX", source=True, destination=False, plugs=True) or []
            if not in_conns:
                in_conns = cmds.listConnections(f"{src_node}.input", source=True, destination=False, plugs=True) or []
            try:
                cmds.disconnectAttr(src_plug, target_plug)
            except Exception:
                pass
            if in_conns and cmds.objExists(in_conns[0].split('.')[0]):
                cmds.connectAttr(in_conns[0], target_plug, f=True)
            if cmds.objExists(src_node) and not _get_real_outgoing_plugs(src_node):
                cmds.delete(src_node)
            return True
        elif src_type == 'file' and cmds.attributeQuery('invert', node=src_node, exists=True):
            try:
                if cmds.getAttr(f"{src_node}.invert") and len(_get_real_outgoing_plugs(src_node)) <= 1:
                    cmds.setAttr(f"{src_node}.invert", 0)
                    cmds.dgdirty(src_node)
                    return True
            except Exception:
                pass
        return False


def apply_basecolor_desat_on_shader(shader, desat=False):
    """
    通过原生 luminance -> blendColors 节点链将基础颜色贴图实时转为黑白灰度。
    输出标准 float3 颜色信号，兼容 Viewport 2.0、standardSurface、aiStandardSurface 与 Arnold 渲染。
    """
    target_plug = get_basecolor_plug(shader)
    if not target_plug:
        return False

    chain = _find_desat_chain(target_plug)
    if desat:
        if chain:
            return True
        conns = cmds.listConnections(target_plug, source=True, destination=False, plugs=True) or []
        if not conns:
            return False
        src_plug = conns[0]

        lum_node = cmds.shadingNode('luminance', asUtility=True, name=f"{shader}_desatLum")
        blend_node = cmds.shadingNode('blendColors', asUtility=True, name=f"{shader}_desatBW")
        cmds.setAttr(f"{blend_node}.color1", 1.0, 1.0, 1.0, type="double3")
        cmds.setAttr(f"{blend_node}.color2", 0.0, 0.0, 0.0, type="double3")

        cmds.connectAttr(src_plug, f"{lum_node}.value", f=True)
        cmds.connectAttr(f"{lum_node}.outValue", f"{blend_node}.blender", f=True)
        cmds.connectAttr(f"{blend_node}.output", target_plug, f=True)
        try:
            cmds.dgdirty(lum_node)
            cmds.dgdirty(blend_node)
        except Exception:
            pass
        return True
    else:
        if not chain:
            return False
        blend_node = chain['blend_node']
        lum_node = chain['lum_node']
        orig_plug = chain['orig_plug']

        try:
            cmds.disconnectAttr(chain['blend_out_plug'], target_plug)
        except Exception:
            pass
        if orig_plug and cmds.objExists(orig_plug.split('.')[0]):
            cmds.connectAttr(orig_plug, target_plug, f=True)

        if cmds.objExists(blend_node) and not _get_real_outgoing_plugs(blend_node):
            cmds.delete(blend_node)
        if cmds.objExists(lum_node) and not _get_real_outgoing_plugs(lum_node):
            cmds.delete(lum_node)
        return True


def get_channel_target_plugs(shader, sg, channel_key):
    if not shader or not cmds.objExists(shader):
        return []
    ntype = cmds.nodeType(shader)
    if ntype in PBR_SHADER_TYPES:
        plug_map = {
            'base_color': [f"{shader}.baseColor"],
            'ao':         [f"{shader}.base"],
            'metalness':  [f"{shader}.metalness"],
            'roughness':  [f"{shader}.specularRoughness"],
            'specular':   [f"{shader}.specularColor"],
            'emission':   [f"{shader}.emissionColor", f"{shader}.emission"],
            'opacity':    [f"{shader}.opacity"],
            'normal':     [f"{shader}.normalCamera"],
            'height':     [f"{sg}.displacementShader"] if sg else []
        }
    else:
        plug_map = {
            'base_color': [f"{shader}.color"],
            'ao':         [f"{shader}.diffuse"],
            'specular':   [f"{shader}.specularColor"],
            'emission':   [f"{shader}.incandescence"],
            'opacity':    [f"{shader}.transparency"],
            'normal':     [f"{shader}.normalCamera"],
            'height':     [f"{sg}.displacementShader"] if sg else []
        }
    return [p for p in plug_map.get(channel_key, []) if p and cmds.objExists(p)]


def disconnect_or_clear_channel(shader, sg, channel_key, delete_nodes=True, default_roughness=0.55):
    """断开指定通道的贴图连接（自动清理 reverse/去色等中间节点，并智能保护 MRA 共用 file 节点）"""
    plugs = get_channel_target_plugs(shader, sg, channel_key)
    if not plugs:
        return False

    disconnected_nodes = []
    any_disconnected = False

    for plug in plugs:
        pairs = cmds.listConnections(plug, source=True, destination=False, connections=True, plugs=True) or []
        for i in range(0, len(pairs), 2):
            dst_plug = pairs[i]
            src_plug = pairs[i + 1]
            try:
                cmds.disconnectAttr(src_plug, dst_plug)
                any_disconnected = True
                disconnected_nodes.append(src_plug.split('.')[0])
            except Exception:
                pass

    if not any_disconnected:
        return False

    if delete_nodes:
        _cleanup_orphan_upstream_nodes(disconnected_nodes)

    if cmds.nodeType(shader) in PBR_SHADER_TYPES:
        try:
            if channel_key == 'base_color':
                cmds.setAttr(f"{shader}.baseColor", 0.8, 0.8, 0.8, type="double3")
            elif channel_key == 'ao':
                cmds.setAttr(f"{shader}.base", 1.0)
            elif channel_key == 'metalness':
                cmds.setAttr(f"{shader}.metalness", 0.0)
            elif channel_key == 'roughness':
                cmds.setAttr(f"{shader}.specularRoughness", default_roughness)
            elif channel_key == 'specular':
                cmds.setAttr(f"{shader}.specularColor", 1.0, 1.0, 1.0, type="double3")
            elif channel_key == 'emission':
                cmds.setAttr(f"{shader}.emission", 0.0)
                cmds.setAttr(f"{shader}.emissionColor", 1.0, 1.0, 1.0, type="double3")
            elif channel_key == 'opacity':
                cmds.setAttr(f"{shader}.opacity", 1.0, 1.0, 1.0, type="double3")
        except Exception:
            pass

    return True


def set_file_color_space(file_node, is_raw=False, alpha_is_luminance=None):
    if cmds.attributeQuery('ignoreColorSpaceFileRules', node=file_node, exists=True):
        if not cmds.getAttr(f"{file_node}.ignoreColorSpaceFileRules"):
            cmds.setAttr(f"{file_node}.ignoreColorSpaceFileRules", 1)
    target_space = "Raw" if is_raw else "sRGB"
    try:
        cur_space = cmds.getAttr(f"{file_node}.colorSpace") or ""
        if cur_space != target_space:
            cmds.setAttr(f"{file_node}.colorSpace", target_space, type="string")
    except Exception:
        pass
    if alpha_is_luminance is None:
        alpha_is_luminance = (1 if is_raw else 0)
    target_ail = 1 if alpha_is_luminance else 0
    if cmds.getAttr(f"{file_node}.alphaIsLuminance") != target_ail:
        cmds.setAttr(f"{file_node}.alphaIsLuminance", target_ail)


def create_file_node(filepath, is_raw=False, channel_tag="", alpha_is_luminance=None):
    base_prefix = os.path.splitext(os.path.basename(filepath))[0]
    node_name = f"{base_prefix}_file" if not channel_tag else f"{base_prefix}_{channel_tag}_file"

    file_node = cmds.shadingNode('file', asTexture=True, isColorManaged=True, name=node_name)
    p2d_node = cmds.shadingNode('place2dTexture', asUtility=True)

    connections = [
        'coverage', 'translateFrame', 'rotateFrame', 'mirrorU', 'mirrorV',
        'stagger', 'wrapU', 'wrapV', 'repeatUV', 'offset', 'rotateUV',
        'noiseUV', 'vertexUvOne', 'vertexUvTwo', 'vertexUvThree', 'vertexCameraOne'
    ]
    for conn in connections:
        cmds.connectAttr(f"{p2d_node}.{conn}", f"{file_node}.{conn}", f=True)
    cmds.connectAttr(f"{p2d_node}.outUV", f"{file_node}.uvCoord", f=True)
    cmds.connectAttr(f"{p2d_node}.outUvFilterSize", f"{file_node}.uvFilterSize", f=True)

    cmds.setAttr(f"{file_node}.fileTextureName", filepath, type="string")
    set_file_color_space(file_node, is_raw=is_raw, alpha_is_luminance=alpha_is_luminance)
    return file_node


def apply_normal_flip_y_on_nodes(file_node, bump_node=None, flip_y=False):
    if file_node and cmds.objExists(file_node):
        if flip_y:
            cmds.setAttr(f"{file_node}.colorGain", 1.0, -1.0, 1.0, type="double3")
            cmds.setAttr(f"{file_node}.colorOffset", 0.0, 1.0, 0.0, type="double3")
        else:
            cmds.setAttr(f"{file_node}.colorGain", 1.0, 1.0, 1.0, type="double3")
            cmds.setAttr(f"{file_node}.colorOffset", 0.0, 0.0, 0.0, type="double3")
        try:
            cmds.dgdirty(file_node)
        except Exception:
            pass

    if bump_node and cmds.objExists(bump_node):
        if cmds.attributeQuery('aiFlipG', node=bump_node, exists=True):
            try:
                cmds.setAttr(f"{bump_node}.aiFlipG", 0)
            except Exception:
                pass
        try:
            cmds.dgdirty(bump_node)
        except Exception:
            pass


def connect_normal_map(file_node, shader, bump_depth=1.0, flip_y=False):
    bump_node = cmds.shadingNode('bump2d', asUtility=True, name=f"{shader}_normalBump")
    cmds.setAttr(f"{bump_node}.bumpInterp", 1)
    cmds.setAttr(f"{bump_node}.bumpDepth", bump_depth)
    cmds.setAttr(f"{file_node}.alphaIsLuminance", 0)

    cmds.connectAttr(f"{file_node}.outAlpha", f"{bump_node}.bumpValue", f=True)
    cmds.connectAttr(f"{bump_node}.outNormal", f"{shader}.normalCamera", f=True)
    apply_normal_flip_y_on_nodes(file_node, bump_node, flip_y=flip_y)
    return bump_node


def connect_mra_packed_texture(shader, sg, filepath, enable_alpha_emission=True, default_roughness=0.55, invert_roughness=False):
    """
    将一张 MRA 合并通道贴图拆分连接到对应通道：
    - R (outColorR) -> 金属度 (metalness)
    - G (outColorG) -> 粗糙度 (specularRoughness，支持勾选粗糙度反转)
    - B (outColorB) -> 环境光遮蔽 (base / AO)
    - A (outAlpha)  -> 仅当贴图真实存在 Alpha 通道 (32-bit RGBA) 且开启勾选时，才连入自发光 (emission)
    返回值: (file_node, alpha_connected_bool)
    """
    disconnect_or_clear_channel(shader, sg, 'metalness', delete_nodes=True, default_roughness=default_roughness)
    disconnect_or_clear_channel(shader, sg, 'roughness', delete_nodes=True, default_roughness=default_roughness)
    disconnect_or_clear_channel(shader, sg, 'ao', delete_nodes=True, default_roughness=default_roughness)

    fn = create_file_node(filepath, is_raw=True, channel_tag='MRA_Pack', alpha_is_luminance=False)

    if cmds.attributeQuery('metalness', node=shader, exists=True):
        cmds.connectAttr(f"{fn}.outColorR", f"{shader}.metalness", f=True)

    if cmds.attributeQuery('specularRoughness', node=shader, exists=True):
        cmds.connectAttr(f"{fn}.outColorG", f"{shader}.specularRoughness", f=True)
        if invert_roughness:
            apply_roughness_invert_on_shader(shader, invert=True)

    if cmds.attributeQuery('base', node=shader, exists=True):
        cmds.connectAttr(f"{fn}.outColorB", f"{shader}.base", f=True)

    has_real_alpha = texture_has_alpha_channel(filepath, file_node=fn)
    alpha_connected = False

    if enable_alpha_emission and has_real_alpha and cmds.attributeQuery('emission', node=shader, exists=True):
        disconnect_or_clear_channel(shader, sg, 'emission', delete_nodes=True, default_roughness=default_roughness)
        cmds.connectAttr(f"{fn}.outAlpha", f"{shader}.emission", f=True)
        if not cmds.listConnections(f"{shader}.emissionColor", source=True, destination=False):
            try:
                cmds.setAttr(f"{shader}.emissionColor", 1.0, 1.0, 1.0, type="double3")
            except Exception:
                pass
        alpha_connected = True

    return fn, alpha_connected


def connect_single_channel_texture(
    shader, sg, tex_type, filepath,
    bump_depth=1.0, flip_y=False, default_roughness=0.55,
    mra_alpha_emit=True, invert_roughness=False, desat_color=False
):
    if tex_type == 'mra_pack':
        _, alpha_ok = connect_mra_packed_texture(
            shader, sg, filepath,
            enable_alpha_emission=mra_alpha_emit,
            default_roughness=default_roughness,
            invert_roughness=invert_roughness
        )
        return alpha_ok

    disconnect_or_clear_channel(shader, sg, tex_type, delete_nodes=True, default_roughness=default_roughness)

    if tex_type == 'base_color':
        fn = create_file_node(filepath, is_raw=False, channel_tag='BaseColor')
        cmds.connectAttr(f"{fn}.outColor", f"{shader}.baseColor", f=True)
        if desat_color:
            apply_basecolor_desat_on_shader(shader, desat=True)
    elif tex_type == 'ao':
        fn = create_file_node(filepath, is_raw=True, channel_tag='AO')
        cmds.connectAttr(f"{fn}.outColorR", f"{shader}.base", f=True)
    elif tex_type == 'metalness':
        fn = create_file_node(filepath, is_raw=True, channel_tag='Metalness')
        cmds.connectAttr(f"{fn}.outColorR", f"{shader}.metalness", f=True)
    elif tex_type == 'roughness':
        fn = create_file_node(filepath, is_raw=True, channel_tag='Roughness')
        cmds.connectAttr(f"{fn}.outColorR", f"{shader}.specularRoughness", f=True)
        if invert_roughness:
            apply_roughness_invert_on_shader(shader, invert=True)
    elif tex_type == 'specular':
        fn = create_file_node(filepath, is_raw=False, channel_tag='Specular')
        cmds.connectAttr(f"{fn}.outColor", f"{shader}.specularColor", f=True)
    elif tex_type == 'emission':
        fn = create_file_node(filepath, is_raw=False, channel_tag='Emission')
        cmds.setAttr(f"{shader}.emission", 1.0)
        cmds.connectAttr(f"{fn}.outColor", f"{shader}.emissionColor", f=True)
    elif tex_type == 'opacity':
        fn = create_file_node(filepath, is_raw=True, channel_tag='Opacity')
        cmds.connectAttr(f"{fn}.outColor", f"{shader}.opacity", f=True)
    elif tex_type == 'normal':
        fn = create_file_node(filepath, is_raw=True, channel_tag='Normal')
        connect_normal_map(fn, shader, bump_depth=bump_depth, flip_y=flip_y)
    elif tex_type == 'height' and sg:
        fn = create_file_node(filepath, is_raw=True, channel_tag='Height')
        disp_node = cmds.shadingNode('displacementShader', asShader=True)
        cmds.connectAttr(f"{fn}.outColorR", f"{disp_node}.displacement", f=True)
        cmds.connectAttr(f"{disp_node}.displacement", f"{sg}.displacementShader", f=True)
    return True


def query_shader_live_params(shader):
    params = {
        'flip_y': False,
        'invert_roughness': False,
        'desat_color': False,
        'bump_depth': 1.0,
        'roughness': 0.55
    }
    if not shader or not cmds.objExists(shader):
        return params

    if cmds.attributeQuery('specularRoughness', node=shader, exists=True):
        try:
            params['roughness'] = float(cmds.getAttr(f"{shader}.specularRoughness"))
        except Exception:
            pass
        rough_conns = cmds.listConnections(f"{shader}.specularRoughness", source=True, destination=False) or []
        if rough_conns:
            r_node = rough_conns[0]
            r_type = cmds.nodeType(r_node)
            if r_type == 'reverse':
                params['invert_roughness'] = True
            elif r_type == 'file' and cmds.attributeQuery('invert', node=r_node, exists=True):
                try:
                    if cmds.getAttr(f"{r_node}.invert") and len(_get_real_outgoing_plugs(r_node)) <= 1:
                        params['invert_roughness'] = True
                except Exception:
                    pass

    color_plug = get_basecolor_plug(shader)
    if color_plug and _find_desat_chain(color_plug):
        params['desat_color'] = True

    if cmds.attributeQuery('normalCamera', node=shader, exists=True):
        for node in cmds.listConnections(f"{shader}.normalCamera", source=True, destination=False) or []:
            if cmds.nodeType(node) == 'bump2d':
                try:
                    params['bump_depth'] = float(cmds.getAttr(f"{node}.bumpDepth"))
                except Exception:
                    pass
                files = cmds.listConnections(f"{node}.bumpValue", source=True, destination=False, type='file') or []
                if files:
                    try:
                        if float(cmds.getAttr(f"{files[0]}.colorGainG")) < 0.0:
                            params['flip_y'] = True
                    except Exception:
                        pass
                if not params['flip_y'] and cmds.attributeQuery('aiFlipG', node=node, exists=True):
                    try:
                        if cmds.getAttr(f"{node}.aiFlipG"):
                            params['flip_y'] = True
                    except Exception:
                        pass
    return params


def fix_shader_normals_and_colorspace(
    shader, bump_depth=1.0, flip_y=False, roughness_val=None,
    invert_roughness=None, desat_color=None, fix_colorspace=True
):
    if not shader or not cmds.objExists(shader):
        return None

    cmds.undoInfo(openChunk=True)
    try:
        if cmds.attributeQuery('normalCamera', node=shader, exists=True):
            for node in cmds.listConnections(f"{shader}.normalCamera", source=True, destination=False) or []:
                ntype = cmds.nodeType(node)
                if ntype == 'aiNormalMap':
                    files = cmds.listConnections(f"{node}.input", source=True, destination=False, type='file') or []
                    if files:
                        fn = files[0]
                        if fix_colorspace:
                            set_file_color_space(fn, is_raw=True, alpha_is_luminance=False)
                        cmds.delete(node)
                        connect_normal_map(fn, shader, bump_depth=bump_depth, flip_y=flip_y)
                elif ntype == 'bump2d':
                    cmds.setAttr(f"{node}.bumpInterp", 1)
                    cmds.setAttr(f"{node}.bumpDepth", bump_depth)
                    for fn in cmds.listConnections(f"{node}.bumpValue", source=True, destination=False, type='file') or []:
                        if fix_colorspace:
                            set_file_color_space(fn, is_raw=True, alpha_is_luminance=False)
                        apply_normal_flip_y_on_nodes(fn, node, flip_y=flip_y)

        if invert_roughness is not None:
            apply_roughness_invert_on_shader(shader, invert=bool(invert_roughness))

        if desat_color is not None:
            apply_basecolor_desat_on_shader(shader, desat=bool(desat_color))

        if fix_colorspace:
            if cmds.attributeQuery('specularRoughness', node=shader, exists=True):
                r_fn, r_attr = trace_upstream_file_plug(f"{shader}.specularRoughness")
                if r_fn:
                    is_mra = len(_get_real_outgoing_plugs(r_fn)) > 1 or r_attr in ('outColorG', 'outColorB', 'outAlpha')
                    set_file_color_space(r_fn, is_raw=True, alpha_is_luminance=(not is_mra))
            c_plug = get_basecolor_plug(shader)
            if c_plug:
                c_fn, _ = trace_upstream_file_plug(c_plug)
                if c_fn:
                    set_file_color_space(c_fn, is_raw=False, alpha_is_luminance=False)

        if roughness_val is not None and cmds.attributeQuery('specularRoughness', node=shader, exists=True):
            if not cmds.listConnections(f"{shader}.specularRoughness", source=True, destination=False):
                cmds.setAttr(f"{shader}.specularRoughness", roughness_val)

        refresh_viewport_display()
        cmds.refresh(force=True)
    finally:
        cmds.undoInfo(closeChunk=True)

    return shader


def refresh_viewport_display(use_all_lights=None):
    for panel in cmds.getPanel(type='modelPanel') or []:
        try:
            kwargs = {
                'edit': True,
                'displayAppearance': 'smoothShaded',
                'displayTextures': True,
                'useDefaultMaterial': False
            }
            if use_all_lights is not None:
                kwargs['displayLights'] = 'all' if use_all_lights else 'default'
            cmds.modelEditor(panel, **kwargs)
        except Exception:
            pass


def get_shader_channel_details(shader, sg):
    """获取当前材质球所有通道的连接详情，自动穿透反转/去色节点并标注 MRA 与状态标签"""
    details = {}
    if not shader or not cmds.objExists(shader):
        return details

    raw_records = {}
    file_node_usage_count = {}

    for ch_key in CHANNEL_LABELS.keys():
        plugs = get_channel_target_plugs(shader, sg, ch_key)
        for plug in plugs:
            file_node, out_attr = trace_upstream_file_plug(plug)
            if file_node and cmds.objExists(file_node):
                raw_records[ch_key] = (file_node, out_attr)
                file_node_usage_count[file_node] = file_node_usage_count.get(file_node, 0) + 1
                break

    live_params = query_shader_live_params(shader)
    packed_outputs = {'metalness': 'outColorR', 'roughness': 'outColorG', 'ao': 'outColorB', 'emission': 'outAlpha'}
    sub_channel_names = {
        'outColorR': '[R-金属] ',
        'outColorG': '[G-粗糙] ',
        'outColorB': '[B-AO] ',
        'outAlpha':  '[A-发光] '
    }

    for ch_key, (file_node, out_attr) in raw_records.items():
        fpath = cmds.getAttr(f"{file_node}.fileTextureName") or ""
        base_name = os.path.basename(fpath) if fpath else file_node
        is_shared_mra = (
            packed_outputs.get(ch_key) == out_attr and
            (file_node_usage_count[file_node] > 1 or detect_texture_type(base_name) == 'mra_pack')
        )
        prefix_tag = sub_channel_names.get(out_attr, '') if is_shared_mra else ''

        state_tag = ''
        if ch_key == 'normal' and live_params['flip_y']:
            state_tag = '[FlipY] '
        elif ch_key == 'roughness' and live_params['invert_roughness']:
            state_tag = '[反转] '
        elif ch_key == 'base_color' and live_params['desat_color']:
            state_tag = '[黑白] '

        details[ch_key] = {
            'file_node': file_node,
            'filepath': fpath,
            'filename': f"{state_tag}{prefix_tag}{base_name}",
            'is_mra_split': is_shared_mra
        }
    return details


# ==========================================
# 4. HDR 环境球 (aiSkyDomeLight) 核心管理模块
# ==========================================
def find_existing_hdr_dome():
    if cmds.objExists(HDR_DOME_TRANSFORM):
        shapes = cmds.listRelatives(HDR_DOME_TRANSFORM, shapes=True, fullPath=True) or []
        if shapes:
            return HDR_DOME_TRANSFORM, shapes[0]
    domes = cmds.ls(type='aiSkyDomeLight', long=True) or []
    if domes:
        tr = (cmds.listRelatives(domes[0], parent=True, fullPath=True) or [domes[0]])[0]
        return tr, domes[0]
    return None, None


def create_or_update_hdr_dome(filepath=None, rotation=0.0, intensity=1.0, hide_bg=True):
    prev_sel = cmds.ls(selection=True, long=True)
    if not cmds.pluginInfo('mtoa', query=True, loaded=True):
        try:
            cmds.loadPlugin('mtoa', quiet=True)
        except Exception:
            cmds.warning("[警告] 当前环境未安装或无法加载 Arnold (mtoa) 插件，无法创建 aiSkyDomeLight。")
            return None, None

    tr, shape = find_existing_hdr_dome()
    if not tr or not shape:
        shape_node = cmds.shadingNode('aiSkyDomeLight', asLight=True)
        if cmds.nodeType(shape_node) == 'transform':
            tr = cmds.rename(shape_node, HDR_DOME_TRANSFORM)
            shapes = cmds.listRelatives(tr, shapes=True, fullPath=True) or []
            shape = shapes[0] if shapes else tr
        else:
            parents = cmds.listRelatives(shape_node, parent=True, fullPath=True) or []
            tr = cmds.rename(parents[0], HDR_DOME_TRANSFORM) if parents else shape_node
            shapes = cmds.listRelatives(tr, shapes=True, fullPath=True) or []
            shape = shapes[0] if shapes else shape_node

    if filepath and os.path.exists(filepath):
        conns = cmds.listConnections(f"{shape}.color", source=True, destination=False, type='file') or []
        if conns:
            fn = conns[0]
        else:
            fn = cmds.shadingNode('file', asTexture=True, isColorManaged=True, name=HDR_DOME_FILE_NODE)
            cmds.connectAttr(f"{fn}.outColor", f"{shape}.color", f=True)

        cmds.setAttr(f"{fn}.fileTextureName", filepath.replace('\\', '/'), type="string")
        ext = os.path.splitext(filepath)[1].lower()
        set_file_color_space(fn, is_raw=(ext in ('.hdr', '.exr', '.tx')))

    update_hdr_dome_params(rotation=rotation, intensity=intensity, hide_bg=hide_bg)
    refresh_viewport_display(use_all_lights=True)

    if prev_sel:
        valid_prev = [o for o in prev_sel if cmds.objExists(o)]
        if valid_prev:
            cmds.select(valid_prev, replace=True)
    else:
        cmds.select(clear=True)

    return tr, shape


def update_hdr_dome_params(rotation=None, intensity=None, hide_bg=None):
    tr, shape = find_existing_hdr_dome()
    if not tr or not shape:
        return False

    if rotation is not None:
        try:
            cmds.setAttr(f"{tr}.rotateY", float(rotation))
        except Exception:
            pass
    if intensity is not None:
        try:
            cmds.setAttr(f"{shape}.intensity", float(intensity))
        except Exception:
            pass
    if hide_bg is not None:
        try:
            if cmds.attributeQuery('camera', node=shape, exists=True):
                cmds.setAttr(f"{shape}.camera", 0.0 if hide_bg else 1.0)
            if cmds.attributeQuery('skyRadius', node=shape, exists=True):
                cmds.setAttr(f"{shape}.skyRadius", 0.001 if hide_bg else 1000.0)
            scale_val = 0.001 if hide_bg else 1.0
            cmds.setAttr(f"{tr}.scale", scale_val, scale_val, scale_val, type="double3")
        except Exception:
            pass
    return True


def get_current_hdr_info():
    info = {'exists': False, 'filepath': '', 'rotation': 0.0, 'intensity': 1.0, 'hide_bg': True, 'visible': True}
    tr, shape = find_existing_hdr_dome()
    if not tr or not shape:
        return info

    info['exists'] = True
    try:
        info['rotation'] = float(cmds.getAttr(f"{tr}.rotateY")) % 360.0
        info['intensity'] = float(cmds.getAttr(f"{shape}.intensity"))
        info['visible'] = bool(cmds.getAttr(f"{tr}.visibility"))
        if cmds.attributeQuery('camera', node=shape, exists=True):
            info['hide_bg'] = (float(cmds.getAttr(f"{shape}.camera")) < 0.01)
        conns = cmds.listConnections(f"{shape}.color", source=True, destination=False, type='file') or []
        if conns:
            info['filepath'] = cmds.getAttr(f"{conns[0]}.fileTextureName") or ""
    except Exception:
        pass
    return info


# ==========================================
# 5. 视口纹理一键修复 与 丢失贴图批量重连模块
# ==========================================
def diagnose_and_fix_viewport_textures():
    """
    1. 开启所有模型视图的平滑着色与硬件纹理，关闭“使用默认材质”，并智能恢复灯光显示；
    2. 扫描全场景 file 节点，排查路径为空/丢失/含中文字符，重载存在的文件；
    3. 刷新 UDIM 预览与 Viewport 2.0 显存缓存并在 Script Editor 输出排查报告。
    """
    hdr_info = get_current_hdr_info()
    target_lights_mode = 'all' if (hdr_info['exists'] and hdr_info['visible']) else 'default'

    model_panels = cmds.getPanel(type="modelPanel") or []
    for panel in model_panels:
        try:
            cmds.modelEditor(
                panel,
                edit=True,
                displayAppearance="smoothShaded",
                displayTextures=True,
                useDefaultMaterial=False,
                displayLights=target_lights_mode
            )
        except Exception as err:
            print(f"[跳过] 视图面板 {panel}: {err}")

    project_root = cmds.workspace(query=True, rootDirectory=True)
    file_nodes = cmds.ls(type="file") or []
    missing_nodes = []
    non_ascii_nodes = []
    reloaded_count = 0

    for node in file_nodes:
        raw_path = cmds.getAttr(f"{node}.fileTextureName") or ""
        if not raw_path.strip():
            missing_nodes.append((node, "路径为空"))
            continue

        resolved_path = raw_path if os.path.isabs(raw_path) else os.path.join(project_root, raw_path)

        if any(ord(ch) > 127 for ch in resolved_path):
            non_ascii_nodes.append((node, resolved_path))

        tiling_mode = 0
        if cmds.attributeQuery("uvTilingMode", node=node, exists=True):
            try:
                tiling_mode = cmds.getAttr(f"{node}.uvTilingMode")
            except Exception:
                tiling_mode = 0

        if tiling_mode == 0 and not os.path.exists(resolved_path):
            missing_nodes.append((node, raw_path))
        else:
            try:
                cmds.setAttr(f"{node}.fileTextureName", raw_path, type="string")
                reloaded_count += 1
            except Exception:
                pass

    try:
        mel.eval("generateAllUvTilePreviews;")
    except Exception:
        pass

    try:
        cmds.ogs(reset=True)
    except Exception:
        pass

    cmds.refresh(force=True)

    print("=" * 55)
    print(f"[视口纹理修复] 共检测到 {len(file_nodes)} 个贴图节点，已重载 {reloaded_count} 个。")
    if missing_nodes:
        print(f"\n[错误] 以下 {len(missing_nodes)} 个贴图路径丢失或为空：")
        for node, path in missing_nodes:
            print(f"  - 节点: {node} | 路径: {path}")
    else:
        print("\n[正常] 所有常规贴图文件路径均存在。")

    if non_ascii_nodes:
        print(f"\n[警告] 以下 {len(non_ascii_nodes)} 个路径包含中文或特殊字符，建议改为纯英文路径：")
        for node, path in non_ascii_nodes:
            print(f"  - 节点: {node} | 路径: {path}")
    print("=" * 55)

    return {
        'total': len(file_nodes),
        'reloaded': reloaded_count,
        'missing': missing_nodes,
        'non_ascii': non_ascii_nodes,
        'lights_mode': target_lights_mode
    }


def relink_missing_textures_in_folder(search_dir):
    """递归索引目标目录并自动重连场景中路径丢失的贴图节点（兼容常规贴图与 UDIM）"""
    if not search_dir or not os.path.isdir(search_dir):
        return {'fixed': 0, 'still_missing': 0, 'fixed_list': []}

    project_root = cmds.workspace(query=True, rootDirectory=True)

    file_index = {}
    all_files = []
    for root, _, files in os.walk(search_dir):
        for fname in files:
            full_path = os.path.join(root, fname).replace("\\", "/")
            fname_lower = fname.lower()
            if fname_lower not in file_index:
                file_index[fname_lower] = full_path
            all_files.append((fname_lower, full_path))

    fixed_list = []
    still_missing = 0

    cmds.undoInfo(openChunk=True)
    try:
        for node in cmds.ls(type="file") or []:
            old_path = cmds.getAttr(f"{node}.fileTextureName") or ""
            if not old_path.strip():
                still_missing += 1
                continue

            resolved = old_path if os.path.isabs(old_path) else os.path.join(project_root, old_path)
            if os.path.exists(resolved):
                continue

            norm_old = old_path.replace("\\", "/")
            filename = os.path.basename(norm_old)
            filename_lower = filename.lower()
            new_path = None

            if filename_lower in file_index:
                new_path = file_index[filename_lower]
            elif "<udim>" in filename_lower:
                pattern_str = "^" + re.escape(filename_lower).replace(re.escape("<udim>"), r"\d{4}") + "$"
                pattern = re.compile(pattern_str)
                for cand_name, cand_path in all_files:
                    if pattern.match(cand_name):
                        new_path = os.path.join(os.path.dirname(cand_path), filename).replace("\\", "/")
                        break

            if new_path:
                try:
                    cmds.setAttr(f"{node}.fileTextureName", new_path, type="string")
                    fixed_list.append((node, new_path))
                    print(f"[已重连] {node} -> {new_path}")
                except Exception as err:
                    print(f"[重连失败] {node}: {err}")
                    still_missing += 1
            else:
                still_missing += 1

        try:
            mel.eval("generateAllUvTilePreviews;")
        except Exception:
            pass

        try:
            cmds.ogs(reset=True)
        except Exception:
            pass

        refresh_viewport_display()
        cmds.refresh(force=True)
    finally:
        cmds.undoInfo(closeChunk=True)

    print(f"\n[批量重连完成] 共修复 {len(fixed_list)} 个贴图节点，仍缺失 {still_missing} 个。")
    return {
        'fixed': len(fixed_list),
        'still_missing': still_missing,
        'fixed_list': fixed_list
    }


# ==========================================
# 6. 紧凑可缩放侧边栏 UI 界面 (v6.8)
# ==========================================
class DropAreaWidget(QtWidgets.QLabel):
    filesDropped = QtCore.Signal(list)

    def __init__(self):
        QtWidgets.QLabel.__init__(self)
        self.setAcceptDrops(True)
        self.setAlignment(QtCore.Qt.AlignCenter)
        self.setMinimumHeight(44)
        self.setMaximumHeight(48)
        self.setWordWrap(True)
        self.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
        self.setText(
            "一键贴图  ·  拖入贴图 / 文件夹 / MRA / HDR\n"
            "支持 _C _N _R _M 及 _MRA(R金属/G粗糙/B-AO/A发光) 自动拆分"
        )
        self.default_style = """
            QLabel {
                border: 2px dashed #666666;
                border-radius: 6px;
                background-color: #252525;
                color: #dcdcdc;
                font-size: 11px;
                padding: 4px;
            }
        """
        self.hover_style = """
            QLabel {
                border: 2px dashed #4CAF50;
                border-radius: 6px;
                background-color: #2c3e2c;
                color: #ffffff;
                font-size: 11px;
                padding: 4px;
            }
        """
        self.setStyleSheet(self.default_style)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self.setStyleSheet(self.hover_style)
        else:
            event.ignore()

    def dragLeaveEvent(self, event):
        self.setStyleSheet(self.default_style)

    def dropEvent(self, event):
        self.setStyleSheet(self.default_style)
        filepaths = [u.toLocalFile() for u in event.mimeData().urls()]
        if filepaths:
            event.acceptProposedAction()
            self.filesDropped.emit(filepaths)


class AutoTexturePanel(QtWidgets.QWidget):
    """材质页内嵌控件，事件和定时器随管家面板释放。"""

    def __init__(self, log, hdr_open=False):
        super().__init__()
        self.setObjectName("AGAutoTexturePanel")
        self.log = log
        self.current_slots = []
        self.current_shader = None
        self.current_sg = None
        self.current_channel_details = {}
        self.last_valid_mesh_selection = []
        self._updating_ui_state = False
        self._suspend_selection_job = False

        self.hdr_rot_timer = QtCore.QTimer(self)
        self.hdr_rot_timer.setInterval(33)
        self.hdr_rot_timer.timeout.connect(self._on_hdr_auto_rotate_tick)

        self.build_ui()
        self.hdr_toggle.setChecked(hdr_open)
        self._toggle_hdr(hdr_open)
        self.ensurePolished()
        self.setFixedHeight(self.layout().sizeHint().height())

    def _toggle_hdr(self, expanded):
        self.hdr_toggle.setArrowType(QtCore.Qt.DownArrow if expanded else QtCore.Qt.RightArrow)
        self.hdr_body.setVisible(expanded)
        self.layout().invalidate()
        self.setFixedHeight(self.layout().sizeHint().height())
        self.updateGeometry()

    def mount(self, layout):
        parent = omui.MQtUtil.findLayout(layout)
        omui.MQtUtil.addWidgetToMayaLayout(int(getCppPointer(self)[0]), int(parent))
        self.selection_job = cmds.scriptJob(
            event=["SelectionChanged", self.refresh_selection], parent=layout)

    def refresh_selection(self):
        if self._is_ui_alive() and self.isVisible():
            self.on_maya_selection_changed()

    def showEvent(self, event):
        super().showEvent(event)
        self.on_maya_selection_changed()
        self.sync_hdr_ui_state()

    def hideEvent(self, event):
        self.stop_hdr_auto_rotation()
        super().hideEvent(event)

    def reset_scene(self):
        self.stop_hdr_auto_rotation()
        self.current_slots = []
        self.current_shader = self.current_sg = None
        self.current_channel_details = {}
        self.last_valid_mesh_selection = []
        self.lock_target_btn.setChecked(False)
        self.mode_combo.setCurrentIndex(0)
        self.on_maya_selection_changed()
        self.sync_hdr_ui_state()

    def _make_compact_combo(self, items=None):
        combo = NoWheelComboBox()
        combo.setSizeAdjustPolicy(QtWidgets.QComboBox.AdjustToMinimumContentsLengthWithIcon)
        combo.setMinimumContentsLength(6)
        combo.setMinimumHeight(22)
        if items:
            combo.addItems(items)
        return combo

    def is_force_new_mode(self):
        return self.mode_combo.currentIndex() == 1

    def build_ui(self):
        main_layout = QtWidgets.QVBoxLayout(self)
        main_layout.setContentsMargins(1, 0, 1, 0)
        main_layout.setSpacing(3)

        self.setStyleSheet("""
            QGroupBox {
                border: 1px solid #3f3f3f;
                border-radius: 4px;
                margin-top: 6px;
                padding-top: 4px;
                font-weight: bold;
                color: #b0c4de;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 6px;
                padding: 0 3px;
            }
        """)

        # 1. 顶部拖拽区
        self.drop_widget = DropAreaWidget()
        self.drop_widget.filesDropped.connect(self.on_files_dropped)
        main_layout.addWidget(self.drop_widget)

        # 2. 目标材质槽与【选中同材质模型 / 场景材质对象选择】功能区
        slot_group = QtWidgets.QGroupBox("目标材质槽与场景选择")
        slot_layout = QtWidgets.QVBoxLayout(slot_group)
        slot_layout.setContentsMargins(5, 7, 5, 3)
        slot_layout.setSpacing(2)

        row_slot = QtWidgets.QHBoxLayout()
        row_slot.setSpacing(4)
        self.slot_combo = self._make_compact_combo()
        self.slot_combo.setStyleSheet("font-weight: bold; color: #ffffff; background-color: #323232;")
        self.slot_combo.currentIndexChanged.connect(self.on_slot_combo_changed)
        row_slot.addWidget(self.slot_combo, 1)

        self.lock_target_btn = QtWidgets.QPushButton("锁定目标")
        self.lock_target_btn.setCheckable(True)
        self.lock_target_btn.setMinimumHeight(22)
        self.lock_target_btn.setToolTip("开启后锁定当前模型与材质槽列表，即使在视口点击其他物体也不会切换目标")
        self.lock_target_btn.toggled.connect(self.on_lock_target_toggled)
        row_slot.addWidget(self.lock_target_btn)

        self.sel_faces_btn = QtWidgets.QPushButton("选中面")
        self.sel_faces_btn.setMinimumHeight(22)
        self.sel_faces_btn.setToolTip("在视口中高亮选中该材质球对应的模型面")
        self.sel_faces_btn.clicked.connect(self.on_select_slot_faces)
        row_slot.addWidget(self.sel_faces_btn)
        slot_layout.addLayout(row_slot)

        row_sel_mat_objs = QtWidgets.QHBoxLayout()
        row_sel_mat_objs.setSpacing(4)

        self.sel_same_mat_btn = QtWidgets.QPushButton("选中同材质模型")
        self.sel_same_mat_btn.setMinimumHeight(23)
        self.sel_same_mat_btn.setStyleSheet("background-color: #2e6b4e; color: #ffffff; font-weight: bold;")
        self.sel_same_mat_btn.setToolTip("一键选中场景中所有使用【当前材质球】的模型对象")
        self.sel_same_mat_btn.clicked.connect(self.on_select_same_material_models)
        row_sel_mat_objs.addWidget(self.sel_same_mat_btn, 1)

        self.sel_mat_objs_btn = QtWidgets.QPushButton("选场景有材质对象")
        self.sel_mat_objs_btn.setMinimumHeight(23)
        self.sel_mat_objs_btn.setStyleSheet("background-color: #2b5b6c; color: #ffffff; font-weight: bold;")
        self.sel_mat_objs_btn.setToolTip("一键选中场景中所有已赋予自定义材质或已连贴图的模型对象 (过滤默认白模)")
        self.sel_mat_objs_btn.clicked.connect(lambda: self.on_select_scene_material_objects('custom_material'))
        row_sel_mat_objs.addWidget(self.sel_mat_objs_btn, 1)

        self.sel_mat_filter_btn = QtWidgets.QPushButton("筛选菜单")
        self.sel_mat_filter_btn.setMinimumHeight(23)
        self.sel_mat_filter_btn.setStyleSheet("background-color: #384652; color: #e0e0e0; font-weight: bold;")
        self.sel_mat_filter_btn.setToolTip("按【已连贴图】、【当前材质】、【未赋材质白模】或【指定材质球名】精准选中场景模型")
        self.sel_mat_filter_btn.clicked.connect(self.on_show_material_object_filter_menu)
        row_sel_mat_objs.addWidget(self.sel_mat_filter_btn)

        slot_layout.addLayout(row_sel_mat_objs)

        row_opts = QtWidgets.QHBoxLayout()
        row_opts.setSpacing(6)
        self.ask_multi_cb = QtWidgets.QCheckBox("多材质时确认")
        self.ask_multi_cb.setChecked(True)
        row_opts.addWidget(self.ask_multi_cb)

        self.mra_alpha_emit_cb = QtWidgets.QCheckBox("MRA 的 Alpha 接自发光")
        self.mra_alpha_emit_cb.setChecked(True)
        self.mra_alpha_emit_cb.setStyleSheet("color: #81c784; font-weight: bold;")
        self.mra_alpha_emit_cb.setToolTip(
            "当 MRA 贴图为 32位 RGBA (含有 Alpha 通道) 时，自动将 A 通道连入自发光；\n"
            "若检测到 TGA 只有 24位 RGB (无 Alpha 通道)，将自动跳过自发光！"
        )
        row_opts.addWidget(self.mra_alpha_emit_cb)
        row_opts.addStretch()
        slot_layout.addLayout(row_opts)
        main_layout.addWidget(slot_group)

        # 3. 材质与贴图实时控制（含法线反转Y、粗糙度反转、颜色去色黑白）
        ctrl_group = QtWidgets.QGroupBox("材质与贴图实时控制")
        ctrl_layout = QtWidgets.QGridLayout(ctrl_group)
        ctrl_layout.setContentsMargins(5, 7, 5, 3)
        ctrl_layout.setHorizontalSpacing(5)
        ctrl_layout.setVerticalSpacing(2)

        ctrl_layout.addWidget(QtWidgets.QLabel("材质类型:"), 0, 0)
        self.shader_type_combo = self._make_compact_combo([
            "Standard Surface",
            "aiStandardSurface"
        ])
        self.shader_type_combo.currentIndexChanged.connect(lambda _: self.refresh_channel_table())
        ctrl_layout.addWidget(self.shader_type_combo, 0, 1)

        self.mode_combo = self._make_compact_combo([
            "更新当前槽",
            "新建独立材质"
        ])
        self.mode_combo.setToolTip("切换到【强制新建独立材质】时将自动清空下方通道表，拖入或双击选图将直接创建新材质球")
        self.mode_combo.currentIndexChanged.connect(self.on_mode_combo_changed)
        ctrl_layout.addWidget(self.mode_combo, 0, 2)

        # 三联实时开关行：法线反转Y / 粗糙度反转 / 颜色去色(黑白)
        toggles_layout = QtWidgets.QHBoxLayout()
        toggles_layout.setContentsMargins(0, 2, 0, 2)
        toggles_layout.setSpacing(6)

        self.flip_y_cb = QtWidgets.QCheckBox("法线反转Y")
        self.flip_y_cb.setStyleSheet("color: #ffd54f; font-weight: bold;")
        self.flip_y_cb.setToolTip("反转法线绿通道 (Flip Y / DirectX 法线 - 视口实时生效)")
        self.flip_y_cb.toggled.connect(self.on_live_toggle_changed)
        toggles_layout.addWidget(self.flip_y_cb)

        self.invert_rough_cb = QtWidgets.QCheckBox("粗糙度反转")
        self.invert_rough_cb.setStyleSheet("color: #4fc3f7; font-weight: bold;")
        self.invert_rough_cb.setToolTip(
            "反转粗糙度贴图 (Glossiness <-> Roughness 实时互转)\n"
            "使用原生 reverse 节点实现，兼容独立贴图与 MRA-G 通道，不影响金属度/AO"
        )
        self.invert_rough_cb.toggled.connect(self.on_live_toggle_changed)
        toggles_layout.addWidget(self.invert_rough_cb)

        self.desat_color_cb = QtWidgets.QCheckBox("颜色去色(黑白)")
        self.desat_color_cb.setStyleSheet("color: #e0e0e0; font-weight: bold;")
        self.desat_color_cb.setToolTip(
            "将基础颜色贴图实时转为黑白灰度 (Luminance 真实亮度去色)\n"
            "不破坏原贴图，取消勾选即可立即恢复彩色"
        )
        self.desat_color_cb.toggled.connect(self.on_live_toggle_changed)
        toggles_layout.addWidget(self.desat_color_cb)

        toggles_layout.addStretch()
        ctrl_layout.addLayout(toggles_layout, 1, 0, 1, 3)

        ctrl_layout.addWidget(QtWidgets.QLabel("法线强度:"), 2, 0)
        self.bump_slider = NoWheelSlider(QtCore.Qt.Horizontal)
        self.bump_slider.setRange(0, 300)
        self.bump_slider.setValue(100)
        self.bump_spin = NoWheelDoubleSpinBox()
        self.bump_spin.setRange(0.0, 5.0)
        self.bump_spin.setSingleStep(0.1)
        self.bump_spin.setValue(1.0)
        self.bump_spin.setFixedWidth(54)
        self.bump_slider.valueChanged.connect(self._on_bump_slider_moved)
        self.bump_spin.valueChanged.connect(self._on_bump_spin_changed)
        ctrl_layout.addWidget(self.bump_slider, 2, 1)
        ctrl_layout.addWidget(self.bump_spin, 2, 2)

        ctrl_layout.addWidget(QtWidgets.QLabel("默认粗糙:"), 3, 0)
        self.rough_slider = NoWheelSlider(QtCore.Qt.Horizontal)
        self.rough_slider.setRange(0, 100)
        self.rough_slider.setValue(55)
        self.rough_spin = NoWheelDoubleSpinBox()
        self.rough_spin.setRange(0.0, 1.0)
        self.rough_spin.setSingleStep(0.05)
        self.rough_spin.setValue(0.55)
        self.rough_spin.setFixedWidth(54)
        self.rough_slider.valueChanged.connect(self._on_rough_slider_moved)
        self.rough_spin.valueChanged.connect(self._on_rough_spin_changed)
        ctrl_layout.addWidget(self.rough_slider, 3, 1)
        ctrl_layout.addWidget(self.rough_spin, 3, 2)
        main_layout.addWidget(ctrl_group)

        # 4. HDR 环境球照明控制面板
        self.hdr_toggle = QtWidgets.QToolButton()
        self.hdr_toggle.setText("HDR 环境照明")
        self.hdr_toggle.setCheckable(True)
        self.hdr_toggle.setToolButtonStyle(QtCore.Qt.ToolButtonTextBesideIcon)
        self.hdr_toggle.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
        self.hdr_toggle.setStyleSheet("QToolButton { text-align:left; font-weight:bold; padding:2px; }")
        main_layout.addWidget(self.hdr_toggle)
        self.hdr_body = hdr_group = QtWidgets.QWidget()
        self.hdr_toggle.toggled.connect(self._toggle_hdr)
        hdr_layout = QtWidgets.QGridLayout(hdr_group)
        hdr_layout.setContentsMargins(5, 7, 5, 3)
        hdr_layout.setHorizontalSpacing(5)
        hdr_layout.setVerticalSpacing(4)

        self.hdr_load_btn = QtWidgets.QPushButton("加载/更换 HDR...")
        self.hdr_load_btn.setMinimumHeight(22)
        self.hdr_load_btn.setStyleSheet("background-color: #2b4c6f; color: white; font-weight: bold;")
        self.hdr_load_btn.clicked.connect(self.on_browse_hdr_clicked)
        hdr_layout.addWidget(self.hdr_load_btn, 0, 0)

        self.hdr_hide_bg_cb = QtWidgets.QCheckBox("隐藏背景球")
        self.hdr_hide_bg_cb.setChecked(True)
        self.hdr_hide_bg_cb.toggled.connect(self.on_hdr_param_changed)
        hdr_layout.addWidget(self.hdr_hide_bg_cb, 0, 1)

        hdr_btn_sub = QtWidgets.QHBoxLayout()
        hdr_btn_sub.setSpacing(3)
        self.hdr_vis_btn = QtWidgets.QPushButton("开关")
        self.hdr_vis_btn.setMinimumHeight(22)
        self.hdr_vis_btn.clicked.connect(self.on_toggle_hdr_visibility)
        self.hdr_del_btn = QtWidgets.QPushButton("删除")
        self.hdr_del_btn.setMinimumHeight(22)
        self.hdr_del_btn.clicked.connect(self.on_delete_hdr_dome)
        hdr_btn_sub.addWidget(self.hdr_vis_btn)
        hdr_btn_sub.addWidget(self.hdr_del_btn)
        hdr_layout.addLayout(hdr_btn_sub, 0, 2)

        hdr_layout.addWidget(QtWidgets.QLabel("HDR 角度:"), 1, 0)
        self.hdr_rot_slider = NoWheelSlider(QtCore.Qt.Horizontal)
        self.hdr_rot_slider.setRange(0, 360)
        self.hdr_rot_slider.setValue(0)
        self.hdr_rot_spin = NoWheelDoubleSpinBox()
        self.hdr_rot_spin.setRange(0.0, 360.0)
        self.hdr_rot_spin.setSingleStep(5.0)
        self.hdr_rot_spin.setFixedWidth(54)
        self.hdr_rot_slider.valueChanged.connect(lambda v: self.hdr_rot_spin.setValue(float(v)))
        self.hdr_rot_spin.valueChanged.connect(self._on_hdr_rot_changed)
        hdr_layout.addWidget(self.hdr_rot_slider, 1, 1)
        hdr_layout.addWidget(self.hdr_rot_spin, 1, 2)

        self.hdr_auto_rot_btn = QtWidgets.QPushButton("自动旋转: 关")
        self.hdr_auto_rot_btn.setCheckable(True)
        self.hdr_auto_rot_btn.setMinimumHeight(22)
        self.hdr_auto_rot_btn.toggled.connect(self.on_hdr_auto_rot_toggled)
        hdr_layout.addWidget(self.hdr_auto_rot_btn, 2, 0)

        speed_sub_layout = QtWidgets.QHBoxLayout()
        speed_sub_layout.setContentsMargins(0, 0, 0, 0)
        speed_sub_layout.setSpacing(4)
        speed_lbl = QtWidgets.QLabel("转速:")
        self.hdr_speed_slider = NoWheelSlider(QtCore.Qt.Horizontal)
        self.hdr_speed_slider.setRange(-100, 100)
        self.hdr_speed_slider.setValue(15)
        speed_sub_layout.addWidget(speed_lbl)
        speed_sub_layout.addWidget(self.hdr_speed_slider, 1)
        hdr_layout.addLayout(speed_sub_layout, 2, 1)

        self.hdr_speed_spin = NoWheelDoubleSpinBox()
        self.hdr_speed_spin.setRange(-10.0, 10.0)
        self.hdr_speed_spin.setSingleStep(0.2)
        self.hdr_speed_spin.setValue(1.5)
        self.hdr_speed_spin.setFixedWidth(54)
        self.hdr_speed_slider.valueChanged.connect(self._on_hdr_speed_slider_moved)
        self.hdr_speed_spin.valueChanged.connect(self._on_hdr_speed_spin_changed)
        hdr_layout.addWidget(self.hdr_speed_spin, 2, 2)

        hdr_layout.addWidget(QtWidgets.QLabel("HDR 强度:"), 3, 0)
        self.hdr_int_slider = NoWheelSlider(QtCore.Qt.Horizontal)
        self.hdr_int_slider.setRange(0, 2000)
        self.hdr_int_slider.setValue(100)
        self.hdr_int_spin = NoWheelDoubleSpinBox()
        self.hdr_int_spin.setRange(0.0, 20.0)
        self.hdr_int_spin.setSingleStep(0.1)
        self.hdr_int_spin.setValue(1.0)
        self.hdr_int_spin.setFixedWidth(54)
        self.hdr_int_slider.valueChanged.connect(lambda v: self.hdr_int_spin.setValue(v / 100.0))
        self.hdr_int_spin.valueChanged.connect(self._on_hdr_int_changed)
        hdr_layout.addWidget(self.hdr_int_slider, 3, 1)
        hdr_layout.addWidget(self.hdr_int_spin, 3, 2)
        main_layout.addWidget(hdr_group)

        # 5. 快捷工具栏（双排紧凑布局：含视口纹理修复与批量重连）
        util_vbox = QtWidgets.QVBoxLayout()
        util_vbox.setSpacing(2)

        util_row1 = QtWidgets.QHBoxLayout()
        util_row1.setSpacing(4)

        self.fix_btn = QtWidgets.QPushButton("修复法线/色彩")
        self.fix_btn.setMinimumHeight(23)
        self.fix_btn.setStyleSheet("background-color: #3a5a40; color: white; font-weight: bold;")
        self.fix_btn.clicked.connect(self.on_fix_clicked)

        self.reload_tex_btn = QtWidgets.QPushButton("重载贴图")
        self.reload_tex_btn.setMinimumHeight(23)
        self.reload_tex_btn.clicked.connect(self.on_reload_all_textures)

        self.sel_shader_btn = QtWidgets.QPushButton("属性面板")
        self.sel_shader_btn.setMinimumHeight(23)
        self.sel_shader_btn.clicked.connect(self.on_select_current_shader)

        self.clean_unused_btn = QtWidgets.QPushButton("清理废节点")
        self.clean_unused_btn.setMinimumHeight(23)
        self.clean_unused_btn.setStyleSheet("background-color: #6b3e3e; color: white; font-weight: bold;")
        self.clean_unused_btn.clicked.connect(self.on_delete_unused_nodes)

        util_row1.addWidget(self.fix_btn)
        util_row1.addWidget(self.reload_tex_btn)
        util_row1.addWidget(self.sel_shader_btn)
        util_row1.addWidget(self.clean_unused_btn)
        util_vbox.addLayout(util_row1)

        util_row2 = QtWidgets.QHBoxLayout()
        util_row2.setSpacing(4)

        self.fix_vp_tex_btn = QtWidgets.QPushButton("一键修复视口纹理")
        self.fix_vp_tex_btn.setMinimumHeight(23)
        self.fix_vp_tex_btn.setStyleSheet("background-color: #2c6e63; color: white; font-weight: bold;")
        self.fix_vp_tex_btn.setToolTip(
            "一键开启所有视图的硬件纹理、关闭默认材质、重置 Viewport 2.0 缓存，\n"
            "并自动排查路径丢失或含中文字符的贴图节点"
        )
        self.fix_vp_tex_btn.clicked.connect(self.on_fix_viewport_textures)

        self.relink_tex_btn = QtWidgets.QPushButton("批量重连丢失贴图")
        self.relink_tex_btn.setMinimumHeight(23)
        self.relink_tex_btn.setStyleSheet("background-color: #7a5c2e; color: white; font-weight: bold;")
        self.relink_tex_btn.setToolTip(
            "选择存放贴图的根目录，自动递归搜索并批量重新链接场景中路径丢失的贴图（支持常规图与 UDIM）"
        )
        self.relink_tex_btn.clicked.connect(self.on_relink_missing_textures)

        util_row2.addWidget(self.fix_vp_tex_btn, 1)
        util_row2.addWidget(self.relink_tex_btn, 1)
        util_vbox.addLayout(util_row2)

        main_layout.addLayout(util_vbox)

        # 6. 通道状态表格 (带 MRA 一键贴入按钮)
        status_group = QtWidgets.QGroupBox("通道连接 · 拖拽换槽 / 双击换图 / 右键拆分 MRA")
        status_layout = QtWidgets.QVBoxLayout(status_group)
        status_layout.setContentsMargins(5, 7, 5, 3)
        status_layout.setSpacing(3)

        mat_header_row = QtWidgets.QHBoxLayout()
        mat_header_row.setSpacing(4)
        self.mat_label = QtWidgets.QLabel("当前材质: [未选中]")
        self.mat_label.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Preferred)
        self.mat_label.setStyleSheet("color: #8ab4f8; font-weight: bold; font-size: 11px;")
        mat_header_row.addWidget(self.mat_label, 1)

        self.mra_quick_btn = QtWidgets.QPushButton("贴入 MRA")
        self.mra_quick_btn.setMinimumHeight(20)
        self.mra_quick_btn.setStyleSheet("background-color: #5c3d75; color: #ffffff; font-weight: bold; font-size: 10px; padding: 2px 6px;")
        self.mra_quick_btn.setToolTip(
            "选择一张 MRA (TGA等) 贴图，自动拆分通道并连入:\n"
            "- R -> 金属度 (Metalness)\n"
            "- G -> 粗糙度 (Roughness)\n"
            "- B -> 环境光遮蔽 (AO)\n"
            "- A -> 自发光 (若TGA为纯RGB无Alpha通道，则自动跳过自发光)"
        )
        self.mra_quick_btn.clicked.connect(self.on_browse_and_split_mra_clicked)
        mat_header_row.addWidget(self.mra_quick_btn)
        status_layout.addLayout(mat_header_row)

        self.table = ChannelSlotTableWidget(len(CHANNEL_LABELS), 2, self)
        self.table.setHorizontalHeaderLabels(["通道", "已连接贴图"])
        self.table.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setMinimumSectionSize(17)
        self.table.verticalHeader().setDefaultSectionSize(18)
        self.table.setFixedHeight(self.table.verticalHeader().length() + self.table.horizontalHeader().sizeHint().height() + 4)
        self.table.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self.table.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)

        self.table.cellDoubleClicked.connect(self.on_table_cell_double_clicked)
        self.table.customContextMenuRequested.connect(self.on_table_right_clicked)
        self.table.channelDragDropped.connect(self.on_table_channel_drag_dropped)
        self.table.externalFileDroppedOnRow.connect(self.on_table_external_file_dropped)
        status_layout.addWidget(self.table, 1)
        main_layout.addWidget(status_group, 1)


    # ------------------------------------------
    # 视口纹理一键修复 与 批量重连丢失贴图回调
    # ------------------------------------------
    def on_fix_viewport_textures(self):
        report = diagnose_and_fix_viewport_textures()
        self.refresh_channel_table()

        total = report['total']
        missing = report['missing']
        non_ascii = report['non_ascii']

        if missing:
            msg = f"[视口已修复] 共 {total} 个贴图，发现 {len(missing)} 个路径丢失，详情已打印至脚本编辑器！"
            self.set_log(msg, is_warn=True)
            cmds.inViewMessage(amg=f"<hl>{msg}</hl>", pos='midCenter', fade=True)

            preview_lines = [f"- {n}: {p}" for n, p in missing[:6]]
            if len(missing) > 6:
                preview_lines.append(f"... 共 {len(missing)} 个丢失节点（完整清单见 Script Editor）")
            ask_text = (
                "已重置视口硬件纹理与 Viewport 2.0 缓存，\n"
                f"但检测到场景中存在 {len(missing)} 个贴图路径丢失：\n\n"
                + "\n".join(preview_lines)
                + "\n\n是否立即选择贴图文件夹进行批量重连？"
            )
            reply = QtWidgets.QMessageBox.question(
                self, "检测到贴图路径丢失", ask_text,
                QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
                QtWidgets.QMessageBox.Yes
            )
            if reply == QtWidgets.QMessageBox.Yes:
                self.on_relink_missing_textures()
        elif non_ascii:
            msg = f"[视口已修复] 共 {total} 个贴图均存在，但有 {len(non_ascii)} 个含中文路径（见脚本编辑器）。"
            self.set_log(msg, is_warn=True)
            cmds.inViewMessage(amg=f"<hl>{msg}</hl>", pos='midCenter', fade=True)
        else:
            msg = f"[视口纹理修复完成] 已重置 Viewport 2.0 缓存，共检查重载 {total} 个贴图，路径均正常！"
            self.set_log(msg)
            cmds.inViewMessage(amg=f"<hl>{msg}</hl>", pos='midCenter', fade=True)

    def on_relink_missing_textures(self):
        start_dir = self.get_initial_browse_dir()
        search_dir = QtWidgets.QFileDialog.getExistingDirectory(
            self, "选择存放贴图的根目录（将递归搜索子文件夹）", start_dir
        )
        if not search_dir:
            return

        result = relink_missing_textures_in_folder(search_dir)
        self.refresh_channel_table()
        self.sync_hdr_ui_state()

        fixed = result['fixed']
        still_missing = result['still_missing']
        if fixed > 0 and still_missing == 0:
            msg = f"[重连成功] 已批量重连 {fixed} 个丢失贴图并刷新 Viewport 2.0 缓存！"
            self.set_log(msg)
        elif fixed > 0:
            msg = f"[部分重连] 已修复 {fixed} 个贴图，仍有 {still_missing} 个未在所选目录中找到。"
            self.set_log(msg, is_warn=True)
        elif still_missing == 0:
            msg = "[无需重连] 场景中所有贴图文件路径均有效，已刷新视口缓存。"
            self.set_log(msg)
        else:
            msg = f"[未匹配到文件] 所选目录中未找到对应的丢失贴图（仍缺失 {still_missing} 个）。"
            self.set_log(msg, is_warn=True)

        cmds.inViewMessage(amg=f"<hl>{msg}</hl>", pos='midCenter', fade=True)

    # ------------------------------------------
    # 选中场景中使用相同材质球的模型
    # ------------------------------------------
    def on_select_same_material_models(self):
        target_sgs = []
        shader_names = []

        if self.current_sg and cmds.objExists(self.current_sg):
            target_sgs.append(self.current_sg)
            if self.current_shader:
                shader_names.append(self.current_shader)
        else:
            slots = get_all_material_slots_from_selection()
            for s in slots:
                if s['sg'] not in target_sgs:
                    target_sgs.append(s['sg'])
                    shader_names.append(s['shader'])

        if not target_sgs:
            msg = "[提示] 请先选中一个模型或材质球，再点击【选中同材质模型】！"
            self.set_log(msg, is_warn=True)
            cmds.inViewMessage(amg=f"<hl>{msg}</hl>", pos='midCenter', fade=True)
            return

        matched_models = []
        seen = set()
        for sg in target_sgs:
            for tr in get_transforms_from_sg(sg):
                if tr not in seen:
                    seen.add(tr)
                    matched_models.append(tr)

        if not matched_models:
            msg = f"[未找到] 场景中没有检测到使用材质 [{', '.join(shader_names)}] 的模型。"
            self.set_log(msg, is_warn=True)
            cmds.inViewMessage(amg=f"<hl>{msg}</hl>", pos='midCenter', fade=True)
            return

        self._suspend_selection_job = True
        try:
            cmds.select(matched_models, replace=True)
            self.last_valid_mesh_selection = list(matched_models)
        finally:
            self._suspend_selection_job = False

        self.on_maya_selection_changed(preferred_sg=target_sgs[0])
        shd_str = ", ".join(shader_names)
        msg = f"[已选中同材质模型] 共选中 {len(matched_models)} 个使用材质 [{shd_str}] 的模型对象！"
        self.set_log(msg)
        cmds.inViewMessage(amg=f"<hl>{msg}</hl>", pos='midCenter', fade=True)

    # ------------------------------------------
    # MRA (金属/粗糙/AO + 智能A发光) 一键选择与已有贴图转换拆分
    # ------------------------------------------
    def on_browse_and_split_mra_clicked(self):
        start_dir = self.get_initial_browse_dir()
        force_new = self.is_force_new_mode()
        title_target = "新建独立材质" if force_new else (self.current_shader or "当前材质")

        filepath, _ = QtWidgets.QFileDialog.getOpenFileName(
            self,
            f"为 [{title_target}] 选择 MRA 合并贴图 (自动检测是否含 Alpha 发光通道)",
            start_dir,
            FILE_DIALOG_FILTER
        )
        if not filepath:
            return
        self.apply_classified_textures(
            {'mra_pack': filepath.replace('\\', '/')},
            allow_force_new=force_new,
            ask_slot_confirm=False
        )

    def convert_existing_row_to_mra_pack(self, row):
        ch_keys = list(CHANNEL_LABELS.keys())
        if not (0 <= row < len(ch_keys)):
            return
        ch_key = ch_keys[row]
        ch_data = self.current_channel_details.get(ch_key)
        if not ch_data or not ch_data.get('filepath'):
            return
        filepath = ch_data['filepath']

        if ch_key not in ('metalness', 'roughness', 'ao', 'emission'):
            disconnect_or_clear_channel(
                self.current_shader, self.current_sg, ch_key,
                delete_nodes=True, default_roughness=self.rough_spin.value()
            )

        self.apply_classified_textures(
            {'mra_pack': filepath},
            allow_force_new=False,
            ask_slot_confirm=False
        )

    # ------------------------------------------
    # 选中场景中具有材质的对象 与 多维筛选菜单
    # ------------------------------------------
    def on_select_scene_material_objects(self, mode='custom_material', target_sg=None, shader_label=""):
        if self.lock_target_btn.isChecked():
            self.lock_target_btn.blockSignals(True)
            self.lock_target_btn.setChecked(False)
            self.lock_target_btn.setStyleSheet("")
            self.lock_target_btn.blockSignals(False)

        objs = find_scene_objects_by_material_mode(mode=mode, target_sg=target_sg)

        if not objs and mode == 'custom_material':
            fallback_objs = find_scene_objects_by_material_mode(mode='default_white')
            if fallback_objs:
                cmds.select(fallback_objs, replace=True)
                msg = f"[提示] 场景中尚无自定义材质，已为您选中全部 {len(fallback_objs)} 个默认材质(lambert1)模型。"
                self.set_log(msg, is_warn=True)
                cmds.inViewMessage(amg=f"<hl>{msg}</hl>", pos='midCenter', fade=True)
                return

        if not objs:
            cmds.select(clear=True)
            mode_names = {
                'custom_material': '具有自定义材质',
                'textured_only': '已连接贴图文件',
                'default_white': '未赋材质(默认lambert1白模)',
                'specific_sg': f'使用材质 [{shader_label}]'
            }
            msg = f"[未找到] 场景中没有检测到{mode_names.get(mode, '符合条件')}的模型对象。"
            self.set_log(msg, is_warn=True)
            cmds.inViewMessage(amg=f"<hl>{msg}</hl>", pos='midCenter', fade=True)
            return

        cmds.select(objs, replace=True)
        if mode == 'specific_sg' and target_sg:
            self.on_maya_selection_changed(preferred_sg=target_sg)
        else:
            self.on_maya_selection_changed()

        desc_map = {
            'custom_material': '具有自定义材质',
            'textured_only': '已连贴图',
            'default_white': '未赋材质(默认白模)',
            'specific_sg': f'材质为 [{shader_label}]'
        }
        msg = f"[已选中] 场景中 {len(objs)} 个{desc_map.get(mode, '有材质')}的模型对象！"
        self.set_log(msg)
        cmds.inViewMessage(amg=f"<hl>{msg}</hl>", pos='midCenter', fade=True)

    def on_show_material_object_filter_menu(self):
        menu = QtWidgets.QMenu(self)

        act_same = ActionClass(f"1. 选中场景中使用【当前材质球 ({self.current_shader or '无'})】的模型", self)
        act_custom = ActionClass("2. 选中场景中所有【具有自定义材质】的对象 (排除默认白模)", self)
        act_textured = ActionClass("3. 选中场景中所有【已连接贴图文件】的对象", self)
        act_white = ActionClass("4. 选中场景中所有【未赋材质 (默认 lambert1)】的白模 (查漏补缺)", self)

        if not self.current_sg or not cmds.objExists(self.current_sg):
            act_same.setEnabled(False)

        act_same.triggered.connect(self.on_select_same_material_models)
        act_custom.triggered.connect(lambda: self.on_select_scene_material_objects('custom_material'))
        act_textured.triggered.connect(lambda: self.on_select_scene_material_objects('textured_only'))
        act_white.triggered.connect(lambda: self.on_select_scene_material_objects('default_white'))

        menu.addAction(act_same)
        menu.addAction(act_custom)
        menu.addAction(act_textured)
        menu.addAction(act_white)
        menu.addSeparator()

        mat_summary = get_scene_active_material_summary()
        sub_menu = menu.addMenu(f"按场景材质球列表选中模型 (共 {len(mat_summary)} 个材质)...")
        if not mat_summary:
            empty_act = ActionClass("[场景中暂无模型材质]", self)
            empty_act.setEnabled(False)
            sub_menu.addAction(empty_act)
        else:
            for item in mat_summary:
                shd = item['shader']
                sg = item['sg']
                cnt = item['count']
                stype = item['shader_type']
                tex_tag = " [含贴图]" if item['has_tex'] else ""
                act_m = ActionClass(f"{shd}  ({stype}{tex_tag})  ->  {cnt} 个模型", self)
                act_m.triggered.connect(
                    lambda checked=False, s_sg=sg, s_shd=shd: self.on_select_scene_material_objects('specific_sg', target_sg=s_sg, shader_label=s_shd)
                )
                sub_menu.addAction(act_m)

        btn_pos = self.sel_mat_filter_btn.mapToGlobal(QtCore.QPoint(0, self.sel_mat_filter_btn.height()))
        menu.exec_(btn_pos)

    # ------------------------------------------
    # 模式切换回调
    # ------------------------------------------
    def on_mode_combo_changed(self, index):
        if self._updating_ui_state or not self._is_ui_alive():
            return
        if index == 1:
            self.mode_combo.setStyleSheet("background-color: #6d4c41; color: #ffd54f; font-weight: bold;")
            self.set_log("[新建独立材质模式] 通道表已清空！现在拖入贴图或点击【贴入MRA】将直接创建全新材质球。")
        else:
            self.mode_combo.setStyleSheet("")
            if 0 <= self.slot_combo.currentIndex() < len(self.current_slots):
                slot = self.current_slots[self.slot_combo.currentIndex()]
                self.current_shader = slot['shader']
                self.current_sg = slot['sg']
                self.sync_params_from_current_shader()
            self.set_log("[原位更新模式] 已恢复显示当前材质槽的贴图通道。")
        self.refresh_channel_table()

    # ------------------------------------------
    # 滑块与数值框防循环联动
    # ------------------------------------------
    def _on_bump_slider_moved(self, val):
        if not self._updating_ui_state:
            self.bump_spin.setValue(val / 100.0)

    def _on_bump_spin_changed(self, val):
        self.bump_slider.blockSignals(True)
        self.bump_slider.setValue(int(round(val * 100)))
        self.bump_slider.blockSignals(False)
        if not self._updating_ui_state:
            self.on_live_param_changed(refresh_table=False)

    def _on_rough_slider_moved(self, val):
        if not self._updating_ui_state:
            self.rough_spin.setValue(val / 100.0)

    def _on_rough_spin_changed(self, val):
        self.rough_slider.blockSignals(True)
        self.rough_slider.setValue(int(round(val * 100)))
        self.rough_slider.blockSignals(False)
        if not self._updating_ui_state:
            self.on_live_param_changed(refresh_table=False)

    def _on_hdr_rot_changed(self, val):
        self.hdr_rot_slider.blockSignals(True)
        self.hdr_rot_slider.setValue(int(round(val)))
        self.hdr_rot_slider.blockSignals(False)
        if not self._updating_ui_state:
            self.on_hdr_param_changed()

    def _on_hdr_speed_slider_moved(self, val):
        if not self._updating_ui_state:
            self.hdr_speed_spin.setValue(val / 10.0)

    def _on_hdr_speed_spin_changed(self, val):
        self.hdr_speed_slider.blockSignals(True)
        self.hdr_speed_slider.setValue(int(round(val * 10)))
        self.hdr_speed_slider.blockSignals(False)

    def _on_hdr_int_changed(self, val):
        self.hdr_int_slider.blockSignals(True)
        self.hdr_int_slider.setValue(int(round(val * 100)))
        self.hdr_int_slider.blockSignals(False)
        if not self._updating_ui_state:
            self.on_hdr_param_changed()

    # ------------------------------------------
    # HDR 自动旋转定时器核心逻辑
    # ------------------------------------------
    def stop_hdr_auto_rotation(self):
        if self.hdr_rot_timer.isActive():
            self.hdr_rot_timer.stop()
        if self._is_ui_alive() and hasattr(self, 'hdr_auto_rot_btn'):
            self.hdr_auto_rot_btn.blockSignals(True)
            self.hdr_auto_rot_btn.setChecked(False)
            self.hdr_auto_rot_btn.setText("自动旋转: 关")
            self.hdr_auto_rot_btn.setStyleSheet("")
            self.hdr_auto_rot_btn.blockSignals(False)

    def on_hdr_auto_rot_toggled(self, checked):
        if checked:
            tr, shape = find_existing_hdr_dome()
            if not tr or not shape:
                self.set_log("[提示] 场景中尚无 HDR 环境球，请先加载一张 HDR 贴图。", is_warn=True)
                self.stop_hdr_auto_rotation()
                self.on_browse_hdr_clicked()
                return
            if not cmds.getAttr(f"{tr}.visibility"):
                cmds.setAttr(f"{tr}.visibility", 1)
            refresh_viewport_display(use_all_lights=True)

            self.hdr_auto_rot_btn.setText("自动旋转: 开")
            self.hdr_auto_rot_btn.setStyleSheet("background-color: #2e7d32; color: white; font-weight: bold;")
            self.hdr_rot_timer.start()
            self.set_log(f"[HDR 自动旋转] 已开启实时旋转 (转速: {self.hdr_speed_spin.value():.1f} 度/帧)。")
        else:
            self.stop_hdr_auto_rotation()
            self.set_log("[HDR 自动旋转] 已暂停。")

    def _on_hdr_auto_rotate_tick(self):
        if not self._is_ui_alive():
            self.hdr_rot_timer.stop()
            return
        tr, shape = find_existing_hdr_dome()
        if not tr or not shape:
            self.stop_hdr_auto_rotation()
            return

        step = self.hdr_speed_spin.value()
        if abs(step) < 1e-4:
            return
        new_rot = (self.hdr_rot_spin.value() + step) % 360.0

        self._updating_ui_state = True
        try:
            self.hdr_rot_spin.setValue(new_rot)
            self.hdr_rot_slider.setValue(int(round(new_rot)))
        finally:
            self._updating_ui_state = False

        prev_undo_state = cmds.undoInfo(query=True, state=True)
        cmds.undoInfo(stateWithoutFlush=False)
        try:
            cmds.setAttr(f"{tr}.rotateY", float(new_rot))
            cmds.refresh()
        except Exception:
            pass
        finally:
            if prev_undo_state:
                cmds.undoInfo(stateWithoutFlush=True)

    # ------------------------------------------
    # 基础校验与目录辅助
    # ------------------------------------------
    def _is_ui_alive(self):
        try:
            return isValid(self) and isValid(self.mat_label) and isValid(self.table) and isValid(self.slot_combo)
        except Exception:
            return False

    def get_preferred_shader_type(self):
        return 'standardSurface' if self.shader_type_combo.currentIndex() == 0 else 'aiStandardSurface'

    def get_initial_browse_dir(self, ch_key=None):
        if ch_key and ch_key in self.current_channel_details:
            p = self.current_channel_details[ch_key].get('filepath', '')
            if p and os.path.exists(os.path.dirname(p)):
                return os.path.dirname(p)
        for data in self.current_channel_details.values():
            p = data.get('filepath', '')
            if p and os.path.exists(os.path.dirname(p)):
                return os.path.dirname(p)
        try:
            ws = cmds.workspace(query=True, rootDirectory=True)
            src_img = os.path.join(ws, "sourceimages")
            return src_img if os.path.exists(src_img) else ws
        except Exception:
            return ""

    def on_lock_target_toggled(self, checked):
        if checked:
            self.lock_target_btn.setStyleSheet("background-color: #b75d28; color: white; font-weight: bold;")
            self.set_log("[已锁定目标] 当前材质槽已固定，可随意在视口点击其他物体而不丢失贴图目标。")
        else:
            self.lock_target_btn.setStyleSheet("")
            self.on_maya_selection_changed()

    # ------------------------------------------
    # 智能目标记忆与多材质槽管理
    # ------------------------------------------
    def on_maya_selection_changed(self, preferred_sg=None):
        if not self._is_ui_alive():
            return
        if self._suspend_selection_job:
            return

        if self.lock_target_btn.isChecked() and self.current_slots and preferred_sg is None:
            valid_locked = [s for s in self.current_slots if cmds.objExists(s['shader']) and cmds.objExists(s['sg'])]
            if valid_locked:
                self.current_slots = valid_locked
                return

        prev_sg = preferred_sg or self.current_sg
        cur_sel = cmds.ls(selection=True, long=True) or []
        detected_slots = get_all_material_slots_from_selection(cur_sel)

        if detected_slots:
            self.current_slots = detected_slots
            roots = list(dict.fromkeys(o.split('.')[0] for o in cur_sel))
            mesh_shapes = cmds.ls(roots, dag=True, leaf=True, shapes=True, long=True, noIntermediate=True) or []
            if any(cmds.nodeType(s) in ('mesh', 'nurbsSurface', 'subdiv') for s in mesh_shapes):
                self.last_valid_mesh_selection = list(cur_sel)
        else:
            valid_cached = [s for s in self.current_slots if cmds.objExists(s['shader']) and cmds.objExists(s['sg'])]
            self.current_slots = valid_cached if valid_cached else []

        self._updating_ui_state = True
        self.slot_combo.clear()

        if not self.current_slots:
            self.slot_combo.addItem("[无现有材质 - 选中模型并拖入贴图将自动新建]")
            self.current_shader = None
            self.current_sg = None
            self._updating_ui_state = False
            self.refresh_channel_table()
            return

        total = len(self.current_slots)
        target_idx = 0
        for idx, slot in enumerate(self.current_slots):
            shd = slot['shader']
            sg = slot['sg']
            stype = slot['shader_type']
            tag = "" if stype in PBR_SHADER_TYPES else " · 自动升级"
            if is_default_material(shd, sg):
                tag = " · 贴图时新建"
            self.slot_combo.addItem(f"[{idx + 1}/{total}] {shd}{tag}")
            if prev_sg and sg == prev_sg:
                target_idx = idx

        self.slot_combo.setCurrentIndex(target_idx)
        self._updating_ui_state = False
        if self.is_force_new_mode():
            self.current_shader = self.current_slots[target_idx]['shader']
            self.current_sg = self.current_slots[target_idx]['sg']
            self.refresh_channel_table()
        else:
            self.on_slot_combo_changed(target_idx)

    def on_slot_combo_changed(self, index):
        if self._updating_ui_state or not self._is_ui_alive():
            return
        if self.is_force_new_mode() and len(self.current_slots) > 0:
            self._updating_ui_state = True
            self.mode_combo.setCurrentIndex(0)
            self.mode_combo.setStyleSheet("")
            self._updating_ui_state = False

        if 0 <= index < len(self.current_slots):
            slot = self.current_slots[index]
            self.current_shader = slot['shader']
            self.current_sg = slot['sg']
            self.sync_params_from_current_shader()
        else:
            self.current_shader = None
            self.current_sg = None

        self.refresh_channel_table()

    def sync_params_from_current_shader(self):
        if not self.current_shader or not cmds.objExists(self.current_shader):
            return
        params = query_shader_live_params(self.current_shader)
        self._updating_ui_state = True
        try:
            self.flip_y_cb.setChecked(params['flip_y'])
            self.invert_rough_cb.setChecked(params['invert_roughness'])
            self.desat_color_cb.setChecked(params['desat_color'])
            self.bump_spin.setValue(params['bump_depth'])
            self.bump_slider.setValue(int(round(params['bump_depth'] * 100)))
            self.rough_spin.setValue(params['roughness'])
            self.rough_slider.setValue(int(round(params['roughness'] * 100)))
        finally:
            self._updating_ui_state = False

    def on_select_slot_faces(self):
        idx = self.slot_combo.currentIndex()
        if 0 <= idx < len(self.current_slots):
            slot = self.current_slots[idx]
            faces = [f for f in (slot.get('faces') or []) if cmds.objExists(f.split('.')[0])]
            if faces:
                self._suspend_selection_job = True
                try:
                    cmds.select(faces, replace=True)
                finally:
                    self._suspend_selection_job = False
                self.set_log(f"[已高亮面] 已在视口选中材质 [{slot['shader']}] 分配的模型区域。")
                return
            elif slot.get('sg') and cmds.objExists(slot['sg']):
                cmds.select(slot['sg'], replace=True)
                return
        self.set_log("[提示] 当前没有可高亮选中的材质面。", is_warn=True)

    def refresh_channel_table(self):
        """刷新下方 9 通道连接表"""
        if not self._is_ui_alive():
            return

        pref_type = self.get_preferred_shader_type()
        force_new = self.is_force_new_mode()

        if force_new:
            self.mat_label.setStyleSheet("color: #ffd54f; font-weight: bold; font-size: 11px;")
            self.mat_label.setText(f"当前状态: [准备新建 {pref_type}]")
            self.current_channel_details = {}
        elif self.current_shader and cmds.objExists(self.current_shader):
            self.mat_label.setStyleSheet("color: #8ab4f8; font-weight: bold; font-size: 11px;")
            shd_type = cmds.nodeType(self.current_shader)
            total_slots = len(self.current_slots)
            multi_tip = f" ({total_slots}槽)" if total_slots > 1 else ""
            self.mat_label.setText(f"{self.current_shader} · {shd_type}{multi_tip}")
            self.current_channel_details = get_shader_channel_details(self.current_shader, self.current_sg)
        else:
            self.mat_label.setStyleSheet("color: #8ab4f8; font-weight: bold; font-size: 11px;")
            self.mat_label.setText(f"当前材质: [待新建 {pref_type}]")
            self.current_channel_details = {}

        self.mat_label.setToolTip(self.mat_label.text())
        empty_text = "未连接 (拖入或双击将新建独立材质)" if force_new else "未连接 (双击或拖入贴图)"

        for row, (ch_key, ch_name) in enumerate(CHANNEL_LABELS.items()):
            item_ch = QtWidgets.QTableWidgetItem(ch_name)
            item_ch.setToolTip("按住左键上下拖拽可将该槽贴图移动/互换到其他通道；双击可单独换图")
            ch_data = self.current_channel_details.get(ch_key)
            tex_file = ch_data['filename'] if ch_data else empty_text

            item_tex = QtWidgets.QTableWidgetItem(tex_file)
            if ch_data:
                if ch_data.get('is_mra_split'):
                    item_tex.setForeground(QtGui.QColor("#ce93d8"))
                else:
                    item_tex.setForeground(QtGui.QColor("#81c784"))
                item_tex.setToolTip(
                    f"路径: {ch_data['filepath']}\n"
                    f"节点: {ch_data['file_node']}\n"
                    f"【左键上下拖拽】移动/互换到其他卡槽 (按住Ctrl拖拽为复制)\n"
                    f"【右键】可按 MRA(金属/粗糙/AO/发光) 拆分 或 断开连接"
                )
            else:
                item_tex.setForeground(QtGui.QColor("#ffb74d") if force_new else QtGui.QColor("#777777"))
                item_tex.setToolTip("双击或将外部贴图拖入此行，立即赋给该通道")
            self.table.setItem(row, 0, item_ch)
            self.table.setItem(row, 1, item_tex)

    # ------------------------------------------
    # 表格内拖拽移动 / 互换 / 复制卡槽贴图逻辑
    # ------------------------------------------
    def on_table_channel_drag_dropped(self, src_row, dst_row, is_copy=False):
        if not self._is_ui_alive():
            return
        if self.is_force_new_mode():
            self.set_log("[提示] 当前处于【强制新建独立材质】待命状态，请先拖入贴图生成新材质后再调整卡槽。", is_warn=True)
            return
        if not self.current_shader or not cmds.objExists(self.current_shader):
            self.set_log("[提示] 当前没有可操作的材质球。", is_warn=True)
            return

        ch_keys = list(CHANNEL_LABELS.keys())
        if not (0 <= src_row < len(ch_keys) and 0 <= dst_row < len(ch_keys)):
            return

        src_ch = ch_keys[src_row]
        dst_ch = ch_keys[dst_row]
        src_data = self.current_channel_details.get(src_ch)

        if not src_data or not src_data.get('filepath'):
            self.set_log(f"[提示] 源通道 [{CHANNEL_LABELS[src_ch]}] 未连接贴图，无法拖拽移动。", is_warn=True)
            return

        src_filepath = src_data['filepath']
        dst_data = self.current_channel_details.get(dst_ch)
        dst_filepath = dst_data.get('filepath') if dst_data else None

        common_kwargs = {
            'bump_depth': self.bump_spin.value(),
            'flip_y': self.flip_y_cb.isChecked(),
            'default_roughness': self.rough_spin.value(),
            'invert_roughness': self.invert_rough_cb.isChecked(),
            'desat_color': self.desat_color_cb.isChecked()
        }

        prev_sel = cmds.ls(selection=True, long=True)
        self._suspend_selection_job = True
        cmds.undoInfo(openChunk=True)
        try:
            if cmds.nodeType(self.current_shader) not in PBR_SHADER_TYPES:
                self.current_shader, self.current_sg, _ = upgrade_legacy_shader_to_pbr(
                    self.current_shader,
                    self.current_sg,
                    preferred_type=self.get_preferred_shader_type(),
                    default_roughness=self.rough_spin.value()
                )

            if is_copy:
                connect_single_channel_texture(
                    self.current_shader, self.current_sg, dst_ch, src_filepath, **common_kwargs
                )
                action_msg = f"[复制卡槽] 已将 [{CHANNEL_LABELS[src_ch]}] 的贴图复制到 [{CHANNEL_LABELS[dst_ch]}]"
            elif dst_filepath:
                disconnect_or_clear_channel(self.current_shader, self.current_sg, src_ch, delete_nodes=True, default_roughness=self.rough_spin.value())
                disconnect_or_clear_channel(self.current_shader, self.current_sg, dst_ch, delete_nodes=True, default_roughness=self.rough_spin.value())
                connect_single_channel_texture(
                    self.current_shader, self.current_sg, dst_ch, src_filepath, **common_kwargs
                )
                connect_single_channel_texture(
                    self.current_shader, self.current_sg, src_ch, dst_filepath, **common_kwargs
                )
                action_msg = f"[互换卡槽] 已互换 [{CHANNEL_LABELS[src_ch]}] 与 [{CHANNEL_LABELS[dst_ch]}] 的贴图"
            else:
                disconnect_or_clear_channel(self.current_shader, self.current_sg, src_ch, delete_nodes=True, default_roughness=self.rough_spin.value())
                connect_single_channel_texture(
                    self.current_shader, self.current_sg, dst_ch, src_filepath, **common_kwargs
                )
                action_msg = f"[移动卡槽] 已将贴图从 [{CHANNEL_LABELS[src_ch]}] 移至 [{CHANNEL_LABELS[dst_ch]}]"

            if prev_sel:
                valid_prev = [o for o in prev_sel if cmds.objExists(o.split('.')[0])]
                if valid_prev:
                    cmds.select(valid_prev, replace=True)

            refresh_viewport_display()
            cmds.refresh(force=True)
            self.refresh_channel_table()
            self.table.selectRow(dst_row)
            self.set_log(action_msg)
            cmds.inViewMessage(amg=f"<hl>{action_msg}</hl>", pos='midCenter', fade=True)
        except Exception as e:
            self.set_log(f"[错误] 拖拽换槽失败: {e}", is_warn=True)
        finally:
            cmds.undoInfo(closeChunk=True)
            self._suspend_selection_job = False

    def on_table_external_file_dropped(self, dst_row, filepath):
        ch_keys = list(CHANNEL_LABELS.keys())
        if 0 <= dst_row < len(ch_keys):
            ch_key = ch_keys[dst_row]
            force_new = self.is_force_new_mode()
            detected = detect_texture_type(os.path.basename(filepath))
            if detected == 'mra_pack':
                self.apply_classified_textures({'mra_pack': filepath}, allow_force_new=force_new, ask_slot_confirm=False)
            else:
                self.apply_classified_textures({ch_key: filepath}, allow_force_new=force_new, ask_slot_confirm=False)
            self.table.selectRow(dst_row)

    # ------------------------------------------
    # HDR 环境球 UI 交互回调
    # ------------------------------------------
    def sync_hdr_ui_state(self):
        info = get_current_hdr_info()
        self._updating_ui_state = True
        try:
            self.hdr_rot_spin.setValue(info['rotation'])
            self.hdr_rot_slider.setValue(int(round(info['rotation'])))
            self.hdr_int_spin.setValue(info['intensity'])
            self.hdr_int_slider.setValue(int(round(info['intensity'] * 100)))
            self.hdr_hide_bg_cb.setChecked(info['hide_bg'])
            if info['exists'] and info['filepath']:
                fname = os.path.basename(info['filepath'])
                self.hdr_load_btn.setText(f"HDR: {fname[:14]}")
                self.hdr_load_btn.setToolTip(f"当前 HDR 路径:\n{info['filepath']}\n点击可更换 HDR 贴图")
            else:
                self.hdr_load_btn.setText("加载/更换 HDR...")
                self.hdr_load_btn.setToolTip("点击选择 .hdr / .exr 环境贴图创建照明球")
        finally:
            self._updating_ui_state = False

    def on_browse_hdr_clicked(self):
        info = get_current_hdr_info()
        start_dir = os.path.dirname(info['filepath']) if info['filepath'] and os.path.exists(os.path.dirname(info['filepath'])) else self.get_initial_browse_dir()
        filepath, _ = QtWidgets.QFileDialog.getOpenFileName(self, "选择 HDR / EXR 环境贴图", start_dir, HDR_DIALOG_FILTER)
        if filepath:
            self.load_hdr_environment(filepath.replace('\\', '/'))

    def load_hdr_environment(self, filepath):
        self._suspend_selection_job = True
        try:
            tr, shape = create_or_update_hdr_dome(
                filepath=filepath,
                rotation=self.hdr_rot_spin.value(),
                intensity=self.hdr_int_spin.value(),
                hide_bg=self.hdr_hide_bg_cb.isChecked()
            )
            if tr:
                self.sync_hdr_ui_state()
                self.set_log(f"[HDR 已生效] 已加载环境球: {os.path.basename(filepath)} (可点击[自动旋转]预览动态光影)")
        finally:
            self._suspend_selection_job = False

    def on_hdr_param_changed(self):
        if not self._updating_ui_state:
            if update_hdr_dome_params(rotation=self.hdr_rot_spin.value(), intensity=self.hdr_int_spin.value(), hide_bg=self.hdr_hide_bg_cb.isChecked()):
                cmds.refresh(force=True)

    def on_toggle_hdr_visibility(self):
        tr, _ = find_existing_hdr_dome()
        if not tr:
            self.on_browse_hdr_clicked()
            return
        new_vis = not bool(cmds.getAttr(f"{tr}.visibility"))
        cmds.setAttr(f"{tr}.visibility", 1 if new_vis else 0)
        if not new_vis and self.hdr_rot_timer.isActive():
            self.stop_hdr_auto_rotation()
        refresh_viewport_display(use_all_lights=new_vis)
        self.set_log(f"[HDR 状态] 已{'开启' if new_vis else '关闭'} HDR 环境照明与全灯光模式。")

    def on_delete_hdr_dome(self):
        self.stop_hdr_auto_rotation()
        tr, _ = find_existing_hdr_dome()
        self._suspend_selection_job = True
        try:
            if tr and cmds.objExists(tr):
                cmds.delete(tr)
            if cmds.objExists(HDR_DOME_FILE_NODE):
                cmds.delete(HDR_DOME_FILE_NODE)
            refresh_viewport_display(use_all_lights=False)
            self.sync_hdr_ui_state()
            self.set_log("[HDR 已移除] 已删除 HDR 环境球并恢复视口默认灯光。")
        finally:
            self._suspend_selection_job = False

    # ------------------------------------------
    # 表格双击与右键菜单操作
    # ------------------------------------------
    def on_table_cell_double_clicked(self, row, column):
        if not self._is_ui_alive():
            return
        ch_keys = list(CHANNEL_LABELS.keys())
        if 0 <= row < len(ch_keys):
            self.browse_and_assign_channel(ch_keys[row])

    def browse_and_assign_channel(self, ch_key):
        ch_label = CHANNEL_LABELS[ch_key]
        start_dir = self.get_initial_browse_dir(ch_key)
        force_new = self.is_force_new_mode()
        title_target = "新建独立材质" if force_new else (self.current_shader or "新建材质")

        filepath, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, f"为 [{title_target}] 选择 [{ch_label}] 贴图", start_dir, FILE_DIALOG_FILTER
        )
        if not filepath:
            return
        self.apply_classified_textures({ch_key: filepath.replace('\\', '/')}, allow_force_new=force_new, ask_slot_confirm=False)

    def on_table_right_clicked(self, pos):
        if not self._is_ui_alive():
            return
        item = self.table.itemAt(pos)
        if not item:
            return
        row = item.row()
        ch_keys = list(CHANNEL_LABELS.keys())
        if row < 0 or row >= len(ch_keys):
            return

        ch_key = ch_keys[row]
        ch_label = CHANNEL_LABELS[ch_key]
        ch_data = self.current_channel_details.get(ch_key)

        menu = QtWidgets.QMenu(self)
        act_browse = ActionClass(f"选择/替换 [{ch_label}] 贴图... (双击)", self)
        act_mra_browse = ActionClass("选择一张 MRA 合并贴图并拆分 (R金属/G粗糙/B-AO/智能A发光)...", self)
        act_mra_convert = ActionClass("将该行当前贴图按 MRA(R金属/G粗糙/B-AO/智能A发光) 拆分", self)

        move_menu = menu.addMenu("将该贴图移动到其他卡槽...")
        for dst_idx, (dst_k, dst_lbl) in enumerate(CHANNEL_LABELS.items()):
            if dst_k != ch_key:
                act_mv = ActionClass(f"-> {dst_lbl}", self)
                act_mv.triggered.connect(lambda checked=False, s=row, d=dst_idx: self.on_table_channel_drag_dropped(s, d, False))
                move_menu.addAction(act_mv)

        act_del = ActionClass(f"断开并删除 [{ch_label}] 贴图节点", self)
        act_disc = ActionClass(f"仅断开 [{ch_label}] 连接 (保留节点)", self)
        act_sel = ActionClass("在属性编辑器中查看该贴图节点", self)
        act_open = ActionClass("在资源管理器中打开所在文件夹", self)

        if not ch_data or not self.current_shader or self.is_force_new_mode():
            act_mra_convert.setEnabled(False)
            move_menu.setEnabled(False)
            act_del.setEnabled(False)
            act_disc.setEnabled(False)
            act_sel.setEnabled(False)
            act_open.setEnabled(False)

        act_browse.triggered.connect(lambda: self.browse_and_assign_channel(ch_key))
        act_mra_browse.triggered.connect(self.on_browse_and_split_mra_clicked)
        act_mra_convert.triggered.connect(lambda: self.convert_existing_row_to_mra_pack(row))
        act_del.triggered.connect(lambda: self.disconnect_channel_action(ch_key, delete_nodes=True))
        act_disc.triggered.connect(lambda: self.disconnect_channel_action(ch_key, delete_nodes=False))
        act_sel.triggered.connect(lambda: self.select_channel_file_node(ch_key))
        act_open.triggered.connect(lambda: self.open_channel_file_folder(ch_key))

        menu.addAction(act_browse)
        menu.addAction(act_mra_browse)
        menu.addAction(act_mra_convert)
        menu.addMenu(move_menu)
        menu.addSeparator()
        menu.addAction(act_del)
        menu.addAction(act_disc)
        menu.addSeparator()
        menu.addAction(act_sel)
        menu.addAction(act_open)
        menu.exec_(self.table.viewport().mapToGlobal(pos))

    def disconnect_channel_action(self, ch_key, delete_nodes=True):
        if not self.current_shader or not cmds.objExists(self.current_shader):
            return
        prev_sel = cmds.ls(selection=True, long=True)
        self._suspend_selection_job = True
        cmds.undoInfo(openChunk=True)
        try:
            ok = disconnect_or_clear_channel(
                self.current_shader, self.current_sg, ch_key,
                delete_nodes=delete_nodes, default_roughness=self.rough_spin.value()
            )
            if ok:
                mode_str = "断开并清理" if delete_nodes else "断开连接"
                self.set_log(f"[成功] 已从 [{self.current_shader}] {mode_str}通道: {CHANNEL_LABELS[ch_key]}")
                self.sync_params_from_current_shader()
                self.refresh_channel_table()
            if prev_sel:
                valid_prev = [o for o in prev_sel if cmds.objExists(o)]
                if valid_prev:
                    cmds.select(valid_prev, replace=True)
        finally:
            cmds.undoInfo(closeChunk=True)
            self._suspend_selection_job = False

    def select_channel_file_node(self, ch_key):
        ch_data = self.current_channel_details.get(ch_key)
        if ch_data and cmds.objExists(ch_data['file_node']):
            self._suspend_selection_job = True
            try:
                cmds.select(ch_data['file_node'], replace=True)
                mel.eval('openAEWindow;')
            finally:
                self._suspend_selection_job = False
            self.set_log(f"[属性面板] 已定位贴图节点: {ch_data['file_node']}")

    def open_channel_file_folder(self, ch_key):
        ch_data = self.current_channel_details.get(ch_key)
        if ch_data and os.path.exists(ch_data['filepath']):
            os.startfile(os.path.dirname(os.path.normpath(ch_data['filepath'])))

    # ------------------------------------------
    # 实用工具栏按钮回调
    # ------------------------------------------
    def on_delete_unused_nodes(self):
        prev_sel = cmds.ls(selection=True, long=True)
        self._suspend_selection_job = True
        cmds.undoInfo(openChunk=True)
        try:
            before_count = len(cmds.ls())
            mel.eval('MLdeleteUnused;')
            cleaned = max(0, before_count - len(cmds.ls()))
            msg = f"[清理完成] 已清理 {cleaned} 个未使用材质与冗余节点"
            self.set_log(msg)
            cmds.inViewMessage(amg=f"<hl>{msg}</hl>", pos='midCenter', fade=True)
            if prev_sel:
                valid_prev = [o for o in prev_sel if cmds.objExists(o)]
                if valid_prev:
                    cmds.select(valid_prev, replace=True)
        except Exception as e:
            self.set_log(f"[错误] 清理节点时出错: {e}", is_warn=True)
        finally:
            cmds.undoInfo(closeChunk=True)
            self._suspend_selection_job = False
            self.on_maya_selection_changed()

    def on_reload_all_textures(self):
        count = 0
        project_root = cmds.workspace(query=True, rootDirectory=True)
        for fn in cmds.ls(type='file') or []:
            path = cmds.getAttr(f"{fn}.fileTextureName") or ""
            if not path.strip():
                continue
            resolved = path if os.path.isabs(path) else os.path.join(project_root, path)
            if os.path.exists(resolved):
                cmds.setAttr(f"{fn}.fileTextureName", path, type="string")
                count += 1
        refresh_viewport_display()
        msg = f"[刷新完成] 已重新加载场景中 {count} 张贴图文件！"
        self.set_log(msg)
        cmds.inViewMessage(amg=f"<hl>{msg}</hl>", pos='midCenter', fade=True)

    def on_select_current_shader(self):
        if self.current_shader and cmds.objExists(self.current_shader):
            self._suspend_selection_job = True
            try:
                cmds.select(self.current_shader, replace=True)
                mel.eval('openAEWindow;')
            finally:
                self._suspend_selection_job = False
            self.set_log(f"[属性面板] 已打开材质球: {self.current_shader}")
        else:
            self.set_log("[提示] 当前没有可查看的材质球", is_warn=True)

    # ------------------------------------------
    # 生命周期与实时参数响应
    # ------------------------------------------
    def set_log(self, text, is_warn=False):
        if self._is_ui_alive():
            self.log(text, "warn" if is_warn else "info")

    def on_live_toggle_changed(self):
        self.on_live_param_changed(refresh_table=True)

    def on_live_param_changed(self, refresh_table=False):
        if self._updating_ui_state or not self._is_ui_alive():
            return
        if not self.current_shader or not cmds.objExists(self.current_shader):
            return

        if self.is_force_new_mode() or is_default_material(self.current_shader, self.current_sg):
            return
        flip_y = self.flip_y_cb.isChecked()
        inv_rough = self.invert_rough_cb.isChecked()
        desat_col = self.desat_color_cb.isChecked()

        fix_shader_normals_and_colorspace(
            self.current_shader,
            bump_depth=self.bump_spin.value(),
            flip_y=flip_y,
            roughness_val=self.rough_spin.value(),
            invert_roughness=inv_rough,
            desat_color=desat_col,
            fix_colorspace=False
        )
        if refresh_table:
            self.refresh_channel_table()

        flip_str = "反转" if flip_y else "标准"
        rough_str = "反转" if inv_rough else "标准"
        color_str = "黑白" if desat_col else "彩色"
        self.set_log(
            f"[实时更新] {self.current_shader} | 法线Y:{flip_str} | 粗糙:{rough_str} | 颜色:{color_str} | 强度:{self.bump_spin.value():.2f}"
        )

    def on_fix_clicked(self):
        if is_default_material(self.current_shader, self.current_sg) or self.is_force_new_mode():
            self.set_log("请先为模型指定独立材质，再修复法线和色彩。", is_warn=True)
            return
        if not self.current_shader or not cmds.objExists(self.current_shader):
            cmds.warning("[警告] 请先选中模型并在上方选择目标材质槽！")
            return
        shader = fix_shader_normals_and_colorspace(
            self.current_shader,
            bump_depth=self.bump_spin.value(),
            flip_y=self.flip_y_cb.isChecked(),
            roughness_val=self.rough_spin.value(),
            invert_roughness=self.invert_rough_cb.isChecked(),
            desat_color=self.desat_color_cb.isChecked(),
            fix_colorspace=True
        )
        if shader:
            self.refresh_channel_table()
            self.set_log(f"[成功] 已修复材质 [{shader}] 的法线、粗糙度反转、颜色去色状态与色彩空间！")
            cmds.inViewMessage(amg=f"<hl>[成功] 已修复材质 {shader} 的视口法线与色彩空间</hl>", pos='midCenter', fade=True)

    def prompt_manual_channel(self, filename):
        items = (
            ["mra_pack - MRA合并贴图自动拆分 (R金属/G粗糙/B-AO/含A则连发光)"]
            + [f"{k} - {v}" for k, v in CHANNEL_LABELS.items()]
            + ["hdri - 作为 HDR 环境球照明贴图加载"]
        )
        item, ok = QtWidgets.QInputDialog.getItem(
            self, "手动指定贴图用途",
            f"未能从文件名自动识别通道:\n[{filename}]\n\n请选择要将该贴图连入哪个通道:",
            items, 0, False
        )
        if ok and item:
            return item.split(" - ")[0]
        return None

    def choose_target_slot_for_multi_material(self, tex_prefix):
        if not self.current_slots:
            return None
        if len(self.current_slots) == 1:
            return self.current_slots[0]

        default_idx = max(0, self.slot_combo.currentIndex())
        tex_lower = tex_prefix.lower()
        for idx, slot in enumerate(self.current_slots):
            shd_clean = re.sub(r'\d+$', '', slot['shader'].lower())
            if len(shd_clean) >= 3 and shd_clean in tex_lower:
                default_idx = idx
                break

        if not self.ask_multi_cb.isChecked():
            return self.current_slots[default_idx]

        items = [f"[材质槽 {idx + 1}] {s['shader']}  ({s['shader_type']})" for idx, s in enumerate(self.current_slots)]
        chosen, ok = QtWidgets.QInputDialog.getItem(
            self, "单模型多材质球槽位选择",
            f"当前模型包含 {len(self.current_slots)} 个材质球。\n请选择要将贴图 [{tex_prefix}] 赋予哪个材质槽:",
            items, default_idx, False
        )
        if not ok or not chosen:
            return "CANCELLED"

        chosen_idx = items.index(chosen)
        self._updating_ui_state = True
        self.slot_combo.setCurrentIndex(chosen_idx)
        self._updating_ui_state = False
        return self.current_slots[chosen_idx]

    # ------------------------------------------
    # 统一贴图分配核心（支持自动判断 MRA 是否有 Alpha 通道）
    # ------------------------------------------
    def apply_classified_textures(self, classified_tex, allow_force_new=True, ask_slot_confirm=True):
        if not classified_tex:
            return

        cur_sel = cmds.ls(selection=True, long=True) or []
        active_selection = [o for o in self.last_valid_mesh_selection if cmds.objExists(o)]
        if not self.lock_target_btn.isChecked():
            roots = list(dict.fromkeys(o.split('.')[0] for o in cur_sel))
            shapes = cmds.ls(roots, dag=True, leaf=True, shapes=True, long=True, noIntermediate=True) or []
            if any(cmds.nodeType(s) in ('mesh', 'nurbsSurface', 'subdiv') for s in shapes):
                active_selection = cur_sel
                self.last_valid_mesh_selection = list(cur_sel)

        force_new = self.is_force_new_mode() if allow_force_new else False
        preferred_type = self.get_preferred_shader_type()
        tex_prefix = get_material_prefix(list(classified_tex.values()))
        mat_name = tex_prefix + "_MAT"

        if force_new and not active_selection:
            cmds.warning("[警告] 请先在视口中选中要赋予新材质的模型或面！")
            self.set_log("[警告] 未检测到选中的模型或面，无法新建独立材质球。", is_warn=True)
            return

        target_slot = None
        if not force_new and self.current_slots:
            if ask_slot_confirm and len(self.current_slots) > 1:
                target_slot = self.choose_target_slot_for_multi_material(tex_prefix)
                if target_slot == "CANCELLED":
                    self.set_log("[已取消] 已取消本次多材质贴图操作。", is_warn=True)
                    return
            else:
                idx = max(0, self.slot_combo.currentIndex())
                if idx < len(self.current_slots):
                    target_slot = self.current_slots[idx]

        if target_slot and is_default_material(target_slot['shader'], target_slot['sg']) and not active_selection:
            self.set_log("请先选中使用默认材质的模型或面，再拖入贴图。", is_warn=True)
            return
        sg = None
        self._suspend_selection_job = True
        cmds.undoInfo(openChunk=True)
        try:
            is_new = False
            need_assign_to_selection = False
            faces_to_assign = None

            if target_slot and not force_new and cmds.objExists(target_slot['shader']):
                shader = target_slot['shader']
                sg = target_slot['sg']
                if is_default_material(shader, sg) or cmds.nodeType(shader) not in PBR_SHADER_TYPES:
                    shader, sg, created_new_sg = upgrade_legacy_shader_to_pbr(
                        shader, sg,
                        preferred_type=preferred_type,
                        default_roughness=self.rough_spin.value()
                    )
                    is_new = True
                    target_slot['shader'] = shader
                    target_slot['sg'] = sg
                    target_slot['shader_type'] = cmds.nodeType(shader)
                    if created_new_sg:
                        faces_to_assign = active_selection
                        if len(self.current_slots) > 1:
                            faces_to_assign = target_slot.get('faces') or active_selection
                        need_assign_to_selection = True
            else:
                actual_type = ensure_shader_plugin(preferred_type)
                shader = cmds.shadingNode(actual_type, asShader=True, name=mat_name)
                sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=f"{shader}SG")
                cmds.connectAttr(f"{shader}.outColor", f"{sg}.surfaceShader", f=True)
                cmds.setAttr(f"{shader}.specularRoughness", self.rough_spin.value())
                is_new = True
                need_assign_to_selection = True
                faces_to_assign = active_selection

            ordered_items = sorted(classified_tex.items(), key=lambda x: 0 if x[0] == 'mra_pack' else 1)
            applied_labels = []

            for tex_type, path in ordered_items:
                res = connect_single_channel_texture(
                    shader, sg, tex_type, path,
                    bump_depth=self.bump_spin.value(),
                    flip_y=self.flip_y_cb.isChecked(),
                    default_roughness=self.rough_spin.value(),
                    mra_alpha_emit=self.mra_alpha_emit_cb.isChecked(),
                    invert_roughness=self.invert_rough_cb.isChecked(),
                    desat_color=self.desat_color_cb.isChecked()
                )
                if tex_type == 'mra_pack':
                    if res:
                        applied_labels.append("MRA四通道(R金属/G粗糙/B-AO/A发光)")
                    else:
                        applied_labels.append("MRA三通道(无Alpha-仅R金属/G粗糙/B-AO)")
                else:
                    applied_labels.append(tex_type)

            if need_assign_to_selection and faces_to_assign and sg:
                valid_assign = [f for f in faces_to_assign if cmds.objExists(f.split('.')[0])]
                if valid_assign:
                    try:
                        cmds.sets(valid_assign, edit=True, forceElement=sg)
                    except Exception as e:
                        cmds.warning(f"分配着色组警告: {e}")

            restored = False
            if active_selection:
                valid_restore = [o for o in active_selection if cmds.objExists(o.split('.')[0])]
                if valid_restore:
                    cmds.select(valid_restore, replace=True)
                    restored = True
            if not restored and cmds.objExists(shader):
                cmds.select(shader, replace=True)

            if force_new:
                self._updating_ui_state = True
                self.mode_combo.setCurrentIndex(0)
                self.mode_combo.setStyleSheet("")
                self._updating_ui_state = False

            refresh_viewport_display()
            cmds.refresh(force=True)

            action_text = f"新建独立材质 {cmds.nodeType(shader)}" if force_new else (f"升级 {cmds.nodeType(shader)}" if is_new else "更新材质")
            ch_list = ", ".join(applied_labels)
            msg = f"[成功] {action_text} [{shader}] | 已连入: {ch_list}"
            self.set_log(msg)
            cmds.inViewMessage(amg=f"<hl>{msg}</hl>", pos='midCenter', fade=True)

        except Exception as e:
            self.set_log(f"[错误] 执行出错: {e}", is_warn=True)
            return
        finally:
            cmds.undoInfo(closeChunk=True)
            self._suspend_selection_job = False

        self.on_maya_selection_changed(preferred_sg=sg)

    def on_files_dropped(self, filepaths):
        classified_tex = {}
        unrecognized_files = []
        hdr_files = []

        for path in filepaths:
            if os.path.isdir(path):
                for sub_f in os.listdir(path):
                    if sub_f.lower().endswith(SUPPORTED_EXTS):
                        full_p = os.path.join(path, sub_f).replace('\\', '/')
                        if is_hdri_environment_file(full_p):
                            hdr_files.append(full_p)
                            continue
                        t_type = detect_texture_type(sub_f)
                        if t_type:
                            classified_tex[t_type] = full_p
                        else:
                            unrecognized_files.append(full_p)
            elif path.lower().endswith(SUPPORTED_EXTS):
                full_p = path.replace('\\', '/')
                if is_hdri_environment_file(full_p):
                    hdr_files.append(full_p)
                    continue
                t_type = detect_texture_type(os.path.basename(full_p))
                if t_type:
                    classified_tex[t_type] = full_p
                else:
                    unrecognized_files.append(full_p)

        if hdr_files:
            self.load_hdr_environment(hdr_files[0])
            if not classified_tex and not unrecognized_files:
                return

        if unrecognized_files and len(unrecognized_files) <= 3:
            for u_path in list(unrecognized_files):
                chosen_ch = self.prompt_manual_channel(os.path.basename(u_path))
                if chosen_ch == 'hdri':
                    self.load_hdr_environment(u_path)
                    unrecognized_files.remove(u_path)
                elif chosen_ch:
                    classified_tex[chosen_ch] = u_path
                    unrecognized_files.remove(u_path)

        if not classified_tex:
            if not hdr_files:
                self.set_log("[警告] 未识别出有效通道贴图（请检查后缀名或点击【贴入MRA】按钮）。", is_warn=True)
            return

        self.apply_classified_textures(classified_tex, allow_force_new=True, ask_slot_confirm=True)


def _archive_command(func):
    """按钮内部已处理排版和文字，避免再触发一轮异步刷新。"""
    @wraps(func)
    def wrapper(self, *args, **kwargs):
        previous = getattr(self, "_archive_editing", False)
        self._archive_editing = True
        try:
            return func(self, *args, **kwargs)
        finally:
            self._archive_editing = previous
    return _ag_undo(wrapper)


class Backup:
    def _build_backup_controls(self):
        cmds.separator(height=5, style="in")
        cmds.frameLayout(labelVisible=False, marginWidth=4, marginHeight=4, backgroundColor=(0.19, 0.22, 0.20))
        cmds.columnLayout(adjustableColumn=True, rowSpacing=2)
        cmds.text(label=" 备份排版  ·  组内 Ctrl+G 按原始位置拼合", align="left", font="boldLabelFont")
        self.ui_bak_auto_start = cmds.checkBox(
            label="从原件右侧开始（取消后 X 为世界坐标）", value=True,
            changeCommand=self.relayout_all_backups)
        self.ui_bak_offsets = []
        for label, initial in (("X 间距", 50.0), ("起点 Y", 0.0), ("起点 Z", 0.0)):
            self.ui_bak_offsets.append(cmds.floatSliderGrp(
                label=label, field=True, minValue=-500.0, maxValue=500.0, value=initial,
                fieldMinValue=-1e8, fieldMaxValue=1e8, cw3=[85, 65, 155],
                dragCommand=self.on_backup_slider_drag, changeCommand=self.relayout_all_backups))
        self.ui_bak_max_x = cmds.floatSliderGrp(
            label="单行最大宽(X):", field=True, minValue=50.0, maxValue=1000.0,
            fieldMinValue=10.0, fieldMaxValue=10000.0, value=300.0, cw3=[85, 50, 170],
            dragCommand=self.on_backup_slider_drag, changeCommand=self.relayout_all_backups
        )
        self.ui_bak_space_x = cmds.floatSliderGrp(
            label="X 轴排列间距:", field=True, minValue=0.0, maxValue=50.0,
            fieldMinValue=0.0, fieldMaxValue=1000.0, value=5.0, cw3=[85, 50, 170],
            dragCommand=self.on_backup_slider_drag, changeCommand=self.relayout_all_backups
        )
        self.ui_bak_space_y = cmds.floatSliderGrp(
            label="Y 轴换行间距:", field=True, minValue=0.0, maxValue=50.0,
            fieldMinValue=0.0, fieldMaxValue=1000.0, value=6.0, cw3=[85, 50, 170],
            dragCommand=self.on_backup_slider_drag, changeCommand=self.relayout_all_backups
        )
        self.ui_bak_piv_mode = cmds.radioButtonGrp(
            label="排版轴心", labelArray2=["几何中心", "底部贴地"],
            numberOfRadioButtons=2, select=1, cw3=[80, 120, 120],
            changeCommand=self.relayout_all_backups
        )
        cmds.rowLayout(numberOfColumns=2, columnWidth2=(170, 165), adjustableColumn=2)
        self.ui_bak_auto_hide = cmds.checkBox(label="完成后隐藏备份组", value=False)
        cmds.button(label="显示 / 隐藏备份", height=25, bgc=self.COL_DEF, command=self.toggle_backup_group_vis)
        cmds.setParent('..')
        self.ui_bak_status = cmds.text(label="暂无备份", align="left", height=20)
        cmds.rowLayout(numberOfColumns=2, columnWidth2=(214, 121), adjustableColumn=1)
        cmds.button(label="一键备份（多选为一组）", height=33, bgc=self.COL_OK, command=self.backup_models)
        cmds.button(label="显示并定位总组", height=33, bgc=self.COL_ACT, command=self.locate_backups)
        cmds.setParent('..')
        cmds.text(label="  只还原选中的模型，可加选多个。选组不展开。", align="left", height=20)
        cmds.button(
            label="新建副本，恢复原位与轴心",
            height=28, bgc=(0.35, 0.42, 0.52), command=self.restore_backup_to_orig_pos
        )
        cmds.button(
            label="新建副本，重置副本变换",
            height=28, bgc=(0.42, 0.38, 0.38), command=self.restore_backup_native_reset
        )
        self._build_label_controls()
        cmds.setParent('..')
        cmds.setParent('..')

    @property
    def _archive(self):
        return "|" + self.BACKUP_GRP

    def _backup_entries(self):
        """直属分组负责排版，组内的原位记录负责还原。"""
        return list(self._layout_records())

    def _layout_records(self):
        if not cmds.objExists(self._archive):
            return {}
        descendants = cmds.listRelatives(
            self._archive, allDescendents=True, type="transform", fullPath=True) or []
        records = {}
        prefix = self._archive + "|"
        for node in descendants:
            if node.startswith(prefix) and cmds.objExists(node + ".bakOrigMatrix"):
                top = prefix + node[len(prefix):].split("|", 1)[0]
                records.setdefault(top, []).append(node)
        children = cmds.listRelatives(self._archive, children=True, type="transform", fullPath=True) or []
        return {child: records[child] for child in children if child in records}

    def _assembly_plan(self, group, records):
        # 原生批次和模型内部已有相对位置，只拼合手工组下互相独立的备份根。
        if group in records:
            return None
        roots = self._top_nodes(records)
        marker = group + ".agAssemblyMembers"
        previous = cmds.getAttr(marker) if cmds.objExists(marker) else ""
        if len(roots) < 2 and not previous:
            return None
        members = " ".join(sorted(cmds.ls(roots, uuid=True) or []))
        if members == previous:
            return None
        return roots, members

    def _assemble_group(self, group, plan):
        roots, members = plan
        if len(roots) < 2:
            self._write_record(group, "agAssemblyMembers", members)
            return

        # 每个根保留备份时的世界旋转和缩放。所有根共用同一平移量，
        # 使首件留在备份区。随后用拼好的包围盒统一排版。
        original = {root: self._read_backup_state(root)[0] for root in roots}
        current = {root: cmds.xform(root, q=True, ws=True, matrix=True) for root in roots}
        first = roots[0]
        offset = [current[first][i] - original[first][i] for i in range(12, 15)]
        changed = []
        try:
            for root in roots:
                target = original[root][:]
                target[12:15] = [a + b for a, b in zip(target[12:15], offset)]
                if all(abs(a - b) < 1e-7 for a, b in zip(current[root], target)):
                    continue
                changed.append(root)
                if all(abs(a - b) < 1e-7 for a, b in zip(current[root][:12], target[:12])):
                    delta = [target[i] - current[root][i] for i in range(12, 15)]
                    cmds.move(*delta, root, relative=True, worldSpace=True)
                else:
                    cmds.xform(root, worldSpace=True, matrix=target)
                actual = cmds.xform(root, q=True, ws=True, matrix=True)
                if any(abs(a - b) > 1e-5 for a, b in zip(actual, target)):
                    raise ValueError(f"{root} 的变换受限，无法按原位拼合")
            self._write_record(group, "agAssemblyMembers", members)
        except (RuntimeError, ValueError, TypeError):
            for root in reversed(changed):
                try:
                    cmds.xform(root, worldSpace=True, matrix=current[root])
                except RuntimeError as exc:
                    self.log(f"请检查 {root} 的锁定属性。{exc}", "warn")
            raise
        self.log(f"已按原始相对位置拼合 {group.rsplit('|', 1)[-1]} 的 {len(roots)} 项。", "success")

    @_archive_command
    def _upgrade_archive(self):
        """打开已有场景时，补齐旧版分组和悬浮字。已拼合的组保留后续手调。"""
        try:
            entries = self._layout_records()
            if any(self._assembly_plan(group, nodes) for group, nodes in entries.items()):
                self._layout_archive(entries)
                self._update_labels(backup_only=True)
            self._sync_label_colors()
        except (ValueError, RuntimeError, TypeError) as exc:
            self.log(f"检查旧版备份时遇到问题。{exc}", "warn")

    def _source_right(self, nodes):
        edges = []
        for node in self._top_nodes(nodes):
            if cmds.objExists(node + ".agSourceRight"):
                edge = float(cmds.getAttr(node + ".agSourceRight"))
            else:
                matrix, _ = self._read_backup_state(node)
                bounds = cmds.exactWorldBoundingBox(node, ignoreInvisible=False)
                edge = matrix[12] + (bounds[3] - bounds[0]) * 0.5
            if not math.isfinite(edge):
                raise ValueError("备份原位置无效")
            edges.append(edge)
        return max(edges)

    def _record_tree(self, source, copy):
        # 每个模型都带自己的记录，之后即使从原组拆出也可以独立还原。
        self._record_backup_original_state(source, copy)
        descendants = cmds.listRelatives(source, allDescendents=True, fullPath=True, type="transform") or []
        for child in descendants:
            if not self._model_shapes(child):
                continue
            duplicate = copy + child[len(source):]
            if not cmds.objExists(duplicate):
                raise RuntimeError(f"无法匹配备份中的子模型 {child}")
            self._record_backup_original_state(child, duplicate)

    @staticmethod
    def _model_shapes(node):
        shapes = cmds.listRelatives(node, shapes=True, noIntermediate=True, fullPath=True) or []
        return [shape for shape in shapes if cmds.nodeType(shape) in
                ("mesh", "nurbsSurface", "nurbsCurve", "subdiv", "bezierCurve")]

    def _backup_status(self):
        if not cmds.text(self.ui_bak_status, exists=True):
            return
        entries = self._backup_entries()
        message = "暂无备份"
        if entries:
            state = "显示" if cmds.getAttr(self._archive + ".visibility") else "隐藏"
            message = f"备份组开关为{state}，共 {len(entries)} 个排版项。"
        cmds.text(self.ui_bak_status, edit=True, label=message)

    def _layout_controls(self):
        return self.ui_bak_offsets + [self.ui_bak_max_x, self.ui_bak_space_x, self.ui_bak_space_y]

    def _layout_values(self):
        values = [cmds.floatSliderGrp(control, query=True, value=True) for control in self._layout_controls()]
        auto = cmds.checkBox(self.ui_bak_auto_start, query=True, value=True)
        mode = cmds.radioButtonGrp(self.ui_bak_piv_mode, query=True, select=True)
        return values, auto, mode

    def _load_backup_settings(self):
        if not cmds.text(self.ui_bak_status, exists=True):
            return
        values, auto, mode = [50.0, 0.0, 0.0, 300.0, 5.0, 6.0], True, 1
        setting = self._archive + ".agLayoutV8"
        if cmds.objExists(setting):
            try:
                saved, automatic, pivot = json.loads(cmds.getAttr(setting))
                if (len(saved) != 6 or not all(math.isfinite(value) for value in saved)
                        or saved[3] <= 0 or min(saved[4:]) < 0 or pivot not in (1, 2)):
                    raise ValueError("排版记录无效")
                values, auto, mode = saved, bool(automatic), pivot
            except (ValueError, TypeError, RuntimeError):
                self.log("排版记录无法读取，使用默认参数。", "warn")
        for control, value in zip(self._layout_controls(), values):
            cmds.floatSliderGrp(control, edit=True, value=value)
        cmds.checkBox(self.ui_bak_auto_start, edit=True, value=auto)
        cmds.radioButtonGrp(self.ui_bak_piv_mode, edit=True, select=mode)
        self._update_start_label(auto)
        self._backup_status()

    def _update_start_label(self, auto):
        cmds.floatSliderGrp(self.ui_bak_offsets[0], edit=True, label="X 间距" if auto else "起点 X")

    @staticmethod
    def _write_record(node, name, value):
        if not cmds.attributeQuery(name, node=node, exists=True):
            cmds.addAttr(node, longName=name, dataType="string", hidden=True)
        cmds.setAttr(node + "." + name, value, type="string")

    @staticmethod
    def _top_nodes(paths):
        unique = dict.fromkeys(paths)
        roots = []
        for path in unique:
            ancestor = path.rpartition("|")[0]
            while ancestor and ancestor not in unique:
                ancestor = ancestor.rpartition("|")[0]
            if not ancestor:
                roots.append(path)
        return roots

    @staticmethod
    def _copy_to_parent(source, destination, name):
        temporary = "AGtmp_" + uuid.uuid4().hex
        result = cmds.duplicate(source, name=":" + temporary, returnRootsOnly=True)[0]
        matches = cmds.ls(result, long=True) or []
        if len(matches) != 1 or matches[0].rsplit("|", 1)[-1] != temporary:
            raise RuntimeError(f"无法确认副本路径 {result}")
        node = matches[0]
        try:
            for attr in ("tx", "ty", "tz", "rx", "ry", "rz", "sx", "sy", "sz", "visibility"):
                if cmds.getAttr(node + "." + attr, lock=True):
                    cmds.setAttr(node + "." + attr, lock=False)
            if node.rpartition("|")[0] != destination:
                if destination:
                    result = cmds.parent(node, destination, absolute=True)[0]
                else:
                    result = cmds.parent(node, world=True, absolute=True)[0]
                node = destination + "|" + result.rsplit("|", 1)[-1]
            leaf = cmds.rename(node, ":" + name).rsplit("|", 1)[-1]
            return destination + "|" + leaf
        except Exception:
            if cmds.objExists(node):
                cmds.delete(node)
            raise

    @staticmethod
    def _record_backup_original_state(source_obj, backup_obj):
        """在不冻结变换的前提下，将备份前的世界矩阵和原轴心记录到备份模型身上"""
        world_matrix = cmds.xform(source_obj, query=True, worldSpace=True, matrix=True)
        orig_rp = cmds.xform(source_obj, query=True, objectSpace=True, rotatePivot=True)
        orig_sp = cmds.xform(source_obj, query=True, objectSpace=True, scalePivot=True)

        if not cmds.attributeQuery("bakOrigMatrix", node=backup_obj, exists=True):
            cmds.addAttr(backup_obj, longName="bakOrigMatrix", dataType="string")
        if not cmds.attributeQuery("bakOrigPivot", node=backup_obj, exists=True):
            cmds.addAttr(backup_obj, longName="bakOrigPivot", dataType="string")

        matrix_str = ",".join([str(v) for v in world_matrix])
        pivot_str = ",".join([str(v) for v in (orig_rp + orig_sp)])

        cmds.setAttr("{}.bakOrigMatrix".format(backup_obj), matrix_str, type="string")
        cmds.setAttr("{}.bakOrigPivot".format(backup_obj), pivot_str, type="string")

    @staticmethod
    def _backup_positions(items, spacing_x, spacing_y, limit):
        rows, row, cursor = [], [], 0.0
        for node, bounds, pivot in items:
            width = bounds[3] - bounds[0]
            if row and cursor + width > limit:
                rows.append(row)
                row, cursor = [], 0.0
            row.append((node, cursor + pivot[0] - bounds[0],
                        bounds[4] - pivot[1], pivot[1] - bounds[1]))
            cursor += width + spacing_x
        if row:
            rows.append(row)
        bottom = None
        for members in rows:
            baseline = 0.0 if bottom is None else bottom - spacing_y - max(item[2] for item in members)
            bottom = baseline - max(item[3] for item in members)
            for node, position_x, _, _ in members:
                yield node, position_x, baseline

    def _layout_archive(self, entries=None):
        values, auto, mode = self._layout_values()
        self._update_start_label(auto)
        if entries is None:
            entries = self._layout_records()
        if not entries:
            return
        start_x, start_y, start_z, width, gap_x, gap_y = values
        items = []
        right_edges = []
        for node in entries:
            try:
                plan = self._assembly_plan(node, entries[node])
                if plan:
                    self._assemble_group(node, plan)
                bounds = cmds.exactWorldBoundingBox(node, ignoreInvisible=False)
                if len(bounds) != 6 or not all(map(math.isfinite, bounds)):
                    raise ValueError("无效包围盒")
                center = [(bounds[index] + bounds[index + 3]) * 0.5 for index in range(3)]
                if mode == 2:
                    center[1] = bounds[1]
                if auto:
                    right_edges.append(self._source_right(entries[node]))
                pivot = cmds.xform(node, query=True, worldSpace=True, rotatePivot=True)
                scale_pivot = cmds.xform(node, query=True, worldSpace=True, scalePivot=True)
                if any(abs(actual - expected) > 1e-6 for values_now in (pivot, scale_pivot)
                       for actual, expected in zip(values_now, center)):
                    cmds.xform(node, worldSpace=True, pivots=center, preserve=True)
                items.append((node, bounds, center))
            except (TypeError, ValueError, RuntimeError) as exc:
                self.log(f"已跳过排版 {node}。{exc}", "warn")
        if auto:
            start_x = max(right_edges, default=0.0) + max(0.0, start_x)
        for node, offset_x, offset_y in self._backup_positions(items, gap_x, gap_y, width):
            try:
                cmds.move(start_x + offset_x, start_y + offset_y, start_z, node,
                          rotatePivotRelative=True, worldSpace=True)
            except RuntimeError as exc:
                self.log(f"无法移动备份 {node}。{exc}", "warn")
        settings = json.dumps([values, auto, mode])
        if not cmds.objExists(self._archive + ".agLayoutV8") or cmds.getAttr(self._archive + ".agLayoutV8") != settings:
            self._write_record(self._archive, "agLayoutV8", settings)

    @_archive_command
    def relayout_all_backups(self, *args):
        try:
            self._layout_archive()
            self._update_labels(backup_only=True)
        except (RuntimeError, ValueError) as exc:
            self.log(f"排版未完成。{exc}", "warn")
        self._backup_status()

    def on_backup_slider_drag(self, *args):
        if cmds.objExists(self._archive) and cmds.getAttr(self._archive + ".visibility"):
            self.relayout_all_backups()

    def _new_batch(self, roots, bounds):
        first = roots[0].rsplit("|", 1)[-1].rsplit(":", 1)[-1]
        label = re.sub(r"_BAK[0-9]*$", "", first) or "Model"
        batch = None
        try:
            if len(roots) == 1:
                batch = self._copy_to_parent(roots[0], self._archive, label + "_BAK")
                self._record_tree(roots[0], batch)
            else:
                name = f":{label}_{len(roots)}pcs_BAK"
                leaf = cmds.group(empty=True, parent=self._archive, name=name).rsplit("|", 1)[-1]
                batch = self._archive + "|" + leaf
                center = [(bounds[index] + bounds[index + 3]) * 0.5 for index in range(3)]
                cmds.xform(batch, worldSpace=True, translation=center)
                for source in roots:
                    child_name = source.rsplit("|", 1)[-1].rsplit(":", 1)[-1]
                    child = self._copy_to_parent(source, batch, child_name)
                    if child.rpartition("|")[0] != batch or not cmds.objExists(child):
                        raise RuntimeError(f"未能归组 {source}")
                    self._record_tree(source, child)
                self._record_backup_original_state(batch, batch)
            self._write_record(batch, "agSourceRight", str(bounds[3]))
            cmds.setAttr(batch + ".visibility", True)
            return batch
        except Exception:
            if batch and cmds.objExists(batch):
                cmds.delete(batch)
            raise

    @_archive_command
    def backup_models(self, *args):
        selection = cmds.ls(selection=True, long=True) or []
        transforms = cmds.ls(selection=True, transforms=True, long=True) or []
        protected = {self.HIGH_GRP, self.LOW_GRP, self.BACKUP_GRP, self.LABEL_ROOT, *self.DIVIDERS}
        roots = self._top_nodes(node for node in transforms
                                if not node.startswith(self._archive + "|")
                                and node.rsplit("|", 1)[-1] not in protected)
        if not roots:
            self.log("请先选择备份组以外的模型或组。", "warn")
            return
        created = False
        batch = None
        try:
            bounds = cmds.exactWorldBoundingBox(*roots, ignoreInvisible=False)
            if len(bounds) != 6 or not all(map(math.isfinite, bounds)):
                raise ValueError("原件包围盒无效")
            if not cmds.objExists(self._archive):
                if cmds.objExists(self.BACKUP_GRP):
                    raise ValueError("发现同名非根节点，请先检查备份组")
                cmds.group(empty=True, world=True, name=":" + self.BACKUP_GRP)
                created = True
            if cmds.nodeType(self._archive) != "transform":
                raise ValueError("备份组名称被其他节点占用")
            batch = self._new_batch(roots, bounds)
            self._layout_archive()
            auto_hide = cmds.checkBox(self.ui_bak_auto_hide, query=True, value=True)
            cmds.setAttr(self._archive + ".visibility", not auto_hide)
            if created:
                self._set_node_outliner_rgb(self._archive, self.SEMANTIC_COLORS[self.BACKUP_GRP])
            for node in self._collect_hierarchy_transforms([batch]):
                if not cmds.getAttr(node + ".useOutlinerColor"):
                    self._set_node_outliner_rgb(node, self.SEMANTIC_COLORS[self.BACKUP_GRP])
            cmds.reorder(self._archive, back=True)
            self._update_labels(backup_only=True)
            self._archive_signature = self._archive_tree()
            self._watch_archive_nodes()
            self.log(f"已备份 {len(roots)} 个对象为一批，名为 {batch.rsplit('|', 1)[-1]}。", "success")
        except Exception as exc:
            if batch:
                self.log(f"备份已保留，但排版或显示设置未全部完成。{exc}", "warn")
            else:
                self.log(f"本次备份未完成。{exc}", "error")
                if created and cmds.objExists(self._archive) and not cmds.listRelatives(self._archive, children=True):
                    cmds.delete(self._archive)
        finally:
            cmds.select(selection, replace=True)
            self._backup_status()

    @_archive_command
    def toggle_backup_group_vis(self, *args):
        if not cmds.objExists(self._archive):
            self.log("尚未创建备份组。", "warn")
            return
        attr = self._archive + ".visibility"
        cmds.setAttr(attr, not cmds.getAttr(attr))
        self._update_labels(backup_only=True)
        self._backup_status()

    @_archive_command
    def locate_backups(self, *args):
        entries = self._backup_entries()
        if not entries:
            self.log("未找到带原位记录的备份。", "warn")
            return
        cmds.setAttr(self._archive + ".visibility", True)
        self._update_labels(backup_only=True)
        cmds.select(self._archive, replace=True)
        self._backup_status()

    def _selected_restore_targets(self):
        # 只看直接选中的模型。组、备份总组和其他选中项均不扩展到子节点。
        prefix = self._archive + "|"
        targets = {}
        for path in cmds.ls(selection=True, objectsOnly=True, long=True) or []:
            if not path.startswith(prefix):
                continue
            node = path if cmds.objectType(path, isAType="transform") else path.rpartition("|")[0]
            if node in targets or not self._model_shapes(node):
                continue
            record = node
            while record.startswith(prefix) and not cmds.objExists(record + ".bakOrigMatrix"):
                record = record.rpartition("|")[0]
            if record.startswith(prefix):
                targets[node] = record
            else:
                self.log(f"{node} 没有可用原位记录，已跳过。", "warn")
        return list(targets.items())

    def _copy_model_only(self, target, name):
        # Maya duplicate 会连同模型下挂的其他 transform 一起复制。
        result = self._copy_to_parent(target, "", name)
        try:
            children = cmds.listRelatives(result, children=True, type="transform", fullPath=True) or []
            if children:
                cmds.delete(children)
            return result
        except Exception:
            cmds.delete(result)
            raise

    @staticmethod
    def _compute_descendant_orig_matrix(node, batch, batch_orig_matrix):
        node_now = oma.MMatrix(cmds.xform(node, query=True, worldSpace=True, matrix=True))
        batch_now = oma.MMatrix(cmds.xform(batch, query=True, worldSpace=True, matrix=True))
        if abs(batch_now.det4x4()) < 1e-12:
            raise ValueError(f"备份组 {batch} 矩阵异常，无法推算子物体原位")
        batch_orig = oma.MMatrix(batch_orig_matrix)
        orig_matrix = node_now * batch_now.inverse() * batch_orig
        return [orig_matrix[i] for i in range(16)]

    @staticmethod
    def _read_backup_state(node):
        def read(attribute, length):
            raw = cmds.getAttr(node + "." + attribute)
            values = [float(value) for value in (raw or "").split(",")]
            if len(values) != length or not all(map(math.isfinite, values)):
                raise ValueError(f"备份数据 {attribute} 不完整")
            return values

        matrix = read("bakOrigMatrix", 16)
        pivots = read("bakOrigPivot", 6) if cmds.objExists(node + ".bakOrigPivot") else None
        return matrix, pivots

    def _restore_batches(self, reset):
        previous = cmds.ls(selection=True, long=True) or []
        targets = self._selected_restore_targets()
        if not targets:
            self.log("请直接选择备份组里的模型，可加选多个。选组不会整组还原。", "warn")
            return
        restored = []
        for target, batch in targets:
            result = None
            try:
                if cmds.objExists(target + ".bakOrigMatrix"):
                    matrix, pivots = self._read_backup_state(target)
                else:
                    batch_matrix, _ = self._read_backup_state(batch)
                    matrix = self._compute_descendant_orig_matrix(target, batch, batch_matrix)
                    pivots = None
                base = re.sub(r"_BAK[0-9]*$", "", target.rsplit("|", 1)[-1].rsplit(":", 1)[-1])
                result = self._copy_model_only(target, base + "_RESTORED")
                if pivots is not None:
                    cmds.xform(result, objectSpace=True, rotatePivot=pivots[:3],
                               scalePivot=pivots[3:], preserve=True)
                cmds.xform(result, worldSpace=True, matrix=matrix)
                cmds.setAttr(result + ".visibility", True)
                if reset:
                    cmds.select(result, replace=True)
                    cmds.ResetTransformations()
                for node in self._collect_hierarchy_transforms([result]):
                    for attribute in ("bakOrigMatrix", "bakOrigPivot", "agSourceRight", "agAssemblyMembers"):
                        if cmds.objExists(node + "." + attribute):
                            cmds.deleteAttr(node + "." + attribute)
                    self._set_node_outliner_rgb(node, (0.40, 0.91, 0.78))
                restored.append(result)
            except Exception as exc:
                if result and cmds.objExists(result):
                    try:
                        cmds.delete(result)
                    except RuntimeError as cleanup_error:
                        self.log(f"请检查未完成的副本 {result}。{cleanup_error}", "warn")
                self.log(f"还原 {target} 失败，原备份保留。{exc}", "error")
        cmds.select(restored or previous, replace=True)
        action = "已重置副本变换" if reset else "已按原位还原"
        self.log(f"{action} {len(restored)}/{len(targets)} 项，原备份保留。",
                 "success" if len(restored) == len(targets) else "warn")

    @_archive_command
    def restore_backup_to_orig_pos(self, *args):
        self._restore_batches(reset=False)

    @_archive_command
    def restore_backup_native_reset(self, *args):
        self._restore_batches(reset=True)


class Diagnostics:
    # ==========================================================
    # === 全局全面体检 (SCAN SCENE) & 一键全自动修复 (AUTO FIX) ===
    # ==========================================================
    def reset_button_colors(self):
        btns = [
            self.btn_history, self.btn_freeze, self.btn_pivot, self.btn_reset,
            self.btn_ngons, self.btn_lamina, self.btn_nonmanifold, self.btn_zeroarea, self.btn_normal,
            self.btn_dup_name, self.btn_mats, self.btn_swatch, self.btn_vtx_color,
            self.btn_empty, self.btn_ghost, self.btn_vram_fix,
            self.btn_uv_bound, self.btn_uv_overlap, self.btn_uv_flip
        ]
        for btn in btns:
            if cmds.button(btn, exists=True):
                cmds.button(btn, edit=True, bgc=self.COL_DEF)

    def set_warn_btn(self, btn):
        if cmds.button(btn, exists=True):
            cmds.button(btn, edit=True, bgc=self.COL_ERR)

    def log(self, message, level="info"):
        prefix = ">>> "
        if level == "error": prefix = "[!!] "
        elif level == "success": prefix = "[OK] "
        elif level == "warn": prefix = "[!] "
        final_msg = prefix + message + "\n"
        if hasattr(self, 'report_scroll') and cmds.scrollField(self.report_scroll, exists=True):
            cmds.scrollField(self.report_scroll, edit=True, insertText=final_msg)
            cmds.scrollField(self.report_scroll, edit=True, insertionPosition=0)

    def clear_log(self, *args):
        cmds.scrollField(self.report_scroll, edit=True, text="")

    def run_full_scan(self, *args):
        self.clear_log()
        self.reset_button_colors()
        self._save_last_issues([])
        selection = cmds.ls(selection=True, objectsOnly=True, long=True)
        if not selection:
            self.log("请先选择需要体检的模型或组！", "error")
            return

        mesh_shapes = self._selected_meshes()
        all_transforms = set(cmds.ls(selection, dag=True, type="transform", long=True) or [])
        all_transforms.update(shape.rpartition("|")[0] for shape in mesh_shapes)
        if not all_transforms:
            return self.log("请选择模型或组进行体检。", "warn")

        self.log(f"开始全面体检: {len(all_transforms)} 个变换节点 ({len(mesh_shapes)} 个网格)...", "info")

        flags = {
            'history': False, 'freeze': False, 'ngons': False,
            'lamina': False, 'nonmanifold': False, 'zeroarea': False,
            'uv_bound': False, 'uv_overlap': False, 'uv_flip': False,
            'color_set': False, 'dup_name': False
        }
        issue_nodes = set()
        errors = []

        if cmds.objExists("swatchShadingGroup") and cmds.nodeType("swatchShadingGroup") != "shadingEngine":
            self.set_warn_btn(self.btn_swatch)
            errors.append("swatchShadingGroup 名称被其他类型的节点占用。")

        ignored_history_types = {
            'mesh', 'shadingEngine', 'displayLayer', 'renderLayer',
            'objectSet', 'groupId', 'groupParts', 'materialInfo',
            'nodeGraphEditorInfo', 'defaultShaderList', 'lightLinker'
        }

        for obj in all_transforms:
            short_name = obj.split('|')[-1]
            if short_name in self.DIVIDERS:
                continue
            if len(self._working_matches(short_name)) > 1:
                flags['dup_name'] = True
                issue_nodes.add(obj)

            t = cmds.getAttr(obj + ".t")[0]
            r = cmds.getAttr(obj + ".r")[0]
            s = cmds.getAttr(obj + ".s")[0]
            if not (all(abs(x) < 0.001 for x in t) and all(abs(x) < 0.001 for x in r) and all(abs(x - 1) < 0.001 for x in s)):
                flags['freeze'] = True
                issue_nodes.add(obj)

        for shp in mesh_shapes:
            obj = shp.rpartition("|")[0]
            if len(self._working_matches(shp.split('|')[-1])) > 1:
                flags['dup_name'] = True
                issue_nodes.add(obj)

            hist = cmds.listHistory(shp, pruneDagObjects=True) or []
            real_hist = [h for h in hist if cmds.nodeType(h) not in ignored_history_types]
            if real_hist:
                flags['history'] = True
                issue_nodes.add(obj)

            try:
                bbox = cmds.polyEvaluate(shp, boundingBox2d=True)
                if bbox and len(bbox) == 2 and (bbox[0][0] < -0.001 or bbox[1][0] < -0.001 or bbox[0][1] > 1.001 or bbox[1][1] > 1.001):
                    flags['uv_bound'] = True
                    issue_nodes.add(obj)
            except (RuntimeError, TypeError, ValueError) as exc:
                errors.append(f"{shp} 未能检查 UV 范围。{exc}")

            try:
                if cmds.polyColorSet(shp, query=True, allColorSets=True):
                    flags['color_set'] = True
                    issue_nodes.add(obj)
            except RuntimeError as exc:
                errors.append(f"{shp} 未能检查顶点色。{exc}")

        if mesh_shapes:
            issue_nodes.update(self._scan_topology_openmaya(
                mesh_shapes, ngons=True, lamina=True, nonmanifold=True,
                zero_area=True, summary=flags, errors=errors))
            flipped = self._collect_flipped_uv_faces_openmaya(mesh_shapes, errors)
            if flipped:
                flags['uv_flip'] = True
                issue_nodes.update(face.split(".")[0] for face in flipped)
            try:
                overlaps = self._overlapping_faces(mesh_shapes)
                if overlaps:
                    flags['uv_overlap'] = True
                    owners = cmds.ls(overlaps, objectsOnly=True, long=True) or []
                    issue_nodes.update(owner.rpartition("|")[0] if cmds.nodeType(owner) == "mesh" else owner
                                       for owner in owners)
            except (RuntimeError, TypeError, ValueError) as exc:
                errors.append(f"未能检查 UV 重叠。{exc}")
        self._save_last_issues(sorted(issue_nodes))

        if flags['history']: self.set_warn_btn(self.btn_history); self.log("发现建模历史记录 -> [清除历史]已标红", "error")
        if flags['freeze']: self.set_warn_btn(self.btn_freeze); self.log("发现变换未冻结 -> [冻结变换]已标红", "error")
        if flags['ngons']: self.set_warn_btn(self.btn_ngons); self.log("发现多边面 N-gons -> [选中 N-gons]已标红", "error")
        if flags['lamina']: self.set_warn_btn(self.btn_lamina); self.log("发现层叠面 Lamina -> [选中层叠面]已标红", "error")
        if flags['nonmanifold']: self.set_warn_btn(self.btn_nonmanifold); self.log("发现非流形边 -> [选中非流形边]已标红", "error")
        if flags['zeroarea']: self.set_warn_btn(self.btn_zeroarea); self.log("发现零面积微面 -> [选中零面积微面]已标红", "error")
        if flags['dup_name']: self.set_warn_btn(self.btn_dup_name); self.log("发现重名冲突节点 -> [修复重名]已标红", "error")
        if flags['color_set']: self.set_warn_btn(self.btn_vtx_color); self.log("发现残留顶点颜色集 -> [清理顶点色]已标红", "error")
        if flags['uv_bound']: self.set_warn_btn(self.btn_uv_bound); self.log("发现 UV 越界 -> [UV 越界]已标红", "error")
        if flags['uv_overlap']: self.set_warn_btn(self.btn_uv_overlap); self.log("发现 UV 重叠 -> [UV 重叠]已标红", "error")
        if flags['uv_flip']: self.set_warn_btn(self.btn_uv_flip); self.log("发现反面 UV -> [反面 UV]已标红", "error")

        for error in errors:
            self.log(error, "warn")
        if not any(flags.values()) and not errors:
            self.log("体检完成，所选对象通过全部检查。", "success")
        else:
            self.log(f"发现 {len(issue_nodes)} 个异常对象，{len(errors)} 项检查需复核。", "warn")

    @staticmethod
    def _confirm_operation(title, message):
        return cmds.confirmDialog(title=title, message=message, button=["继续", "取消"],
                                  defaultButton="取消", cancelButton="取消",
                                  dismissString="取消") == "继续"

    @_ag_undo
    def run_auto_fix(self, *args):
        selection = cmds.ls(selection=True, long=True) or []
        if not selection or any("." in path or cmds.nodeType(path) != "transform" for path in selection):
            self.log("请选择模型或组。空选、组件及非变换节点不会触发自动修复。", "warn")
            return
        roots = [path for path in selection if not any(
            path.startswith(parent + "|") for parent in selection)]
        if not self._confirm_operation("修复所选模型", f"将清除所选 {len(roots)} 个对象层级的历史并冻结变换。绑定模型可能受影响，请先另存。不会自动合并 UV 或删除顶点色。"):
            return
        count = 0
        for node in roots:
            try:
                if (node == self._archive or node.startswith(self._archive + "|")
                        or node.split("|")[-1] in self.DIVIDERS or cmds.referenceQuery(node, isNodeReferenced=True)):
                    self.log(f"跳过备份、分割线或引用对象 {node}", "warn")
                    continue
                cmds.delete(node, constructionHistory=True)
                cmds.makeIdentity(node, apply=True, t=True, r=True, s=True, n=0)
                count += 1
            except RuntimeError as exc:
                self.log(f"{node} 未完全修复。{exc}", "error")
        remaining = [node for node in selection if cmds.objExists(node)]
        if remaining:
            cmds.select(remaining, replace=True)
        self.log(f"已完成 {count}/{len(roots)} 个对象的常规修复。全场景清理和重名修复请单独执行。",
                 "success" if count == len(roots) else "warn")

    # --- 基础修复函数 ---


class DisplayExport:
    def build_display_export_tab(self):
        # ----------------------------------------------------------
        # Tab 6: 显示/导出 (NPR 卡通光影 / 视口控制 / 零点导出 / 系统防卡)
        # ----------------------------------------------------------
        tab_display = cmds.columnLayout(adjustableColumn=True, rowSpacing=4)
        cmds.text(label=" NPR 二次元无光平涂与轮廓线 (NPR Toon Shading)", align="left", font="boldLabelFont")
        self.btn_toon_shading = cmds.button(label="切换 无光平涂 / 自动生成卡通轮廓 (收纳至 TOON_LINES_GRP)", height=38, bgc=self.COL_ACT, command=self.toggle_flat_toon_outline)
        cmds.rowLayout(numberOfColumns=2, columnWidth2=(245, 95), adjustableColumn=1)
        self.ui_toon_width = cmds.floatSliderGrp(label="轮廓线宽", field=True, minValue=0.01, maxValue=2.0, value=0.15, step=0.01, dc=self.update_toon_line_width, cc=self.update_toon_line_width, cw3=[55, 40, 130])
        cmds.button(label="清除卡通线", height=26, bgc=self.COL_ERR, command=self.remove_all_toon_lines)
        cmds.setParent('..')

        cmds.separator(height=6, style="in")
        cmds.text(label=" 视口辅助开关与显存优化 (Viewport & VRAM)", align="left", font="boldLabelFont")
        cmds.rowLayout(numberOfColumns=2, columnWidth2=(170, 170), adjustableColumn=2)
        self.btn_wos = cmds.button(label="切换线框叠加 (Wire on Shaded)", height=32, bgc=self.COL_DEF, command=self.toggle_wireframe_on_shaded)
        self.btn_sel_highlight = cmds.button(label="切换选中高亮 (Selection Hilite)", height=32, bgc=self.COL_DEF, command=self.toggle_selection_highlight)
        cmds.setParent('..')
        cmds.rowLayout(numberOfColumns=2, columnWidth2=(170, 170), adjustableColumn=2)
        self.btn_isolate = cmds.button(label="开启/关闭 隔离选定 (Isolate)", height=32, bgc=self.COL_DEF, command=self.toggle_isolate_select)
        self.btn_xray = cmds.button(label="切换 X光半透模式 (X-Ray)", height=32, bgc=self.COL_DEF, command=self.toggle_xray)
        cmds.setParent('..')
        cmds.rowLayout(numberOfColumns=2, columnWidth2=(170, 170), adjustableColumn=2)
        cmds.button(label="切换背面消隐 (Backface Cull)", height=30, bgc=self.COL_DEF, command=self.toggle_backface_culling)
        self.btn_vram_fix = cmds.button(label="修复贴图模糊 (8G显存优化)", height=30, bgc=self.COL_DEF, command=self.optimize_for_8gb_vram)
        cmds.setParent('..')

        cmds.separator(height=6, style="in")
        cmds.text(label=" 游戏引擎导出与卡死窗口强杀 (Export & System)", align="left", font="boldLabelFont")
        cmds.button(label="一键零点导出选中模型 FBX/OBJ (导出后自动恢复原坐标)", height=36, bgc=self.COL_OK, command=self.quick_zero_export)

        cmds.rowLayout(numberOfColumns=2, columnWidth2=(235, 100), adjustableColumn=1)
        self.ui_target_field = cmds.textField(text="AriSymmetryChecker", height=30)
        cmds.button(label="强杀卡死UI", height=30, bgc=self.COL_ERR, command=self.clean_target_ui)
        cmds.setParent('..')
        cmds.setParent('..')

        return tab_display

    # ==========================================================
    # === Tab 6: NPR 卡通光影 / 视口控制 / 零点导出 / 强杀 UI ===
    # ==========================================================
    @_ag_undo
    def toggle_flat_toon_outline(self, *args):
        visible_panels = cmds.getPanel(visiblePanels=True)
        model_panels = [p for p in visible_panels if cmds.getPanel(typeOf=p) == "modelPanel"]
        if not model_panels:
            self.log("当前界面没有打开任何模型视口！", "error")
            return

        target_panel = model_panels[0]
        light_mode = cmds.modelEditor(target_panel, query=True, displayLights=True)
        line_w = cmds.floatSliderGrp(self.ui_toon_width, query=True, value=True) if hasattr(self, 'ui_toon_width') else 0.15

        if light_mode == "flat":
            for panel in model_panels:
                cmds.modelEditor(panel, edit=True, displayLights="default")
                cmds.modelEditor(panel, edit=True, strokes=False)
            self.log("视口已恢复：默认光影 (卡通轮廓已隐藏)。", "success")
        else:
            for panel in model_panels:
                cmds.modelEditor(panel, edit=True, displayAppearance="smoothShaded", displayTextures=True, displayLights="flat")
                cmds.modelEditor(panel, edit=True, strokes=True)

            selection = cmds.ls(selection=True, long=True)
            if selection:
                needs_toon = []
                for obj in selection:
                    shapes = cmds.ls(obj, dag=True, type="surfaceShape", long=True) or []
                    has_toon = any(cmds.listConnections(s, type="pfxToon") for s in shapes)
                    if not has_toon:
                        needs_toon.append(obj)

                if needs_toon:
                    cmds.select(needs_toon, replace=True)
                    try:
                        pfx_before = set(cmds.ls(type="pfxToon"))
                        assemblies_before = set(cmds.ls(assemblies=True))
                        mel.eval("assignNewPfxToon")
                        new_pfx = list(set(cmds.ls(type="pfxToon")) - pfx_before)

                        for toon_node in new_pfx:
                            cmds.setAttr(f"{toon_node}.profileLines", 2)
                            cmds.setAttr(f"{toon_node}.borderLines", 0)
                            cmds.setAttr(f"{toon_node}.creaseLines", 0)
                            cmds.setAttr(f"{toon_node}.intersectionLines", 0)
                            cmds.setAttr(f"{toon_node}.lineWidth", line_w)

                        new_assemblies = list(set(cmds.ls(assemblies=True)) - assemblies_before)
                        if new_assemblies:
                            if not cmds.objExists(self.TOON_GRP):
                                cmds.group(empty=True, name=self.TOON_GRP)
                            for new_node in new_assemblies:
                                if new_node != self.TOON_GRP:
                                    try: cmds.parent(new_node, self.TOON_GRP)
                                    except Exception: pass
                            self._apply_semantic_color_to_group(self.TOON_GRP, tint_uncolored_children=True)
                            self.sort_top_pipeline_order()
                    except Exception as e:
                        self.log(f"卡通轮廓添加失败: {e}", "error")

                    cmds.select(selection, replace=True)
                    self.log(f"已开启无光平涂并生成卡通轮廓 -> 收纳至 {self.TOON_GRP}！", "success")
                else:
                    self.log("已切换无光平涂 (已有轮廓直接显示)。", "success")
            else:
                self.log("已切换无光平涂 (未选中模型，仅切换光影)。", "info")

    def update_toon_line_width(self, *args):
        val = cmds.floatSliderGrp(self.ui_toon_width, query=True, value=True)
        for toon_node in (cmds.ls(type="pfxToon") or []):
            try:
                cmds.setAttr(f"{toon_node}.lineWidth", val)
            except Exception:
                pass

    @_ag_undo
    def remove_all_toon_lines(self, *args):
        pfx_shapes = cmds.ls(type="pfxToon") or []
        for s in pfx_shapes:
            p = cmds.listRelatives(s, parent=True, fullPath=True)
            if p and cmds.objExists(p[0]):
                try: cmds.delete(p[0])
                except Exception: pass
        if cmds.objExists(self.TOON_GRP):
            try: cmds.delete(self.TOON_GRP)
            except Exception: pass
        self.log("已彻底清除场景中所有 pfxToon 卡通轮廓线与收纳组。", "success")

    @_ag_undo
    def toggle_backface_culling(self, *args):
        sel = cmds.ls(selection=True, long=True)
        shapes = cmds.ls(sel, dag=True, type='mesh', noIntermediate=True, long=True) if sel else cmds.ls(type='mesh', noIntermediate=True, long=True)
        if not shapes:
            return
        cur = cmds.getAttr(shapes[0] + ".backfaceCulling")
        new_val = 0 if cur else 3
        for s in shapes:
            try: cmds.setAttr(s + ".backfaceCulling", new_val)
            except Exception: pass
        self.log(f"已将 {len(shapes)} 个网格的背面消隐设置为: {'开启' if new_val else '关闭'}。", "success")

    def optimize_for_8gb_vram(self, *args):
        try:
            node = "hardwareRenderingGlobals"
            if cmds.objExists(node + ".textureMaxResolution"):
                cmds.setAttr(node + ".textureMaxResolution", 2048)
            cmds.ogs(reset=True)
            cmds.ogs(reloadTextures=True)
            self.log("显存缓存已清理！视口分辨率限制至 2048，贴图恢复清晰。", "success")
        except Exception as e:
            self.log("显存优化执行失败: " + str(e), "error")

    def toggle_selection_highlight(self, *args):
        panels = cmds.getPanel(type='modelPanel') or []
        if not panels: return
        ns = not cmds.modelEditor(panels[0], query=True, selectionHiliteDisplay=True)
        for p in panels: cmds.modelEditor(p, edit=True, selectionHiliteDisplay=ns)
        self.log("已全局【%s】选中模型高亮。" % ("开启" if ns else "关闭"), "success")

    def toggle_wireframe_on_shaded(self, *args):
        panels = cmds.getPanel(type='modelPanel') or []
        if not panels: return
        ns = not cmds.modelEditor(panels[0], query=True, wireframeOnShaded=True)
        for p in panels: cmds.modelEditor(p, edit=True, wireframeOnShaded=ns)
        self.log("已全局【%s】线框叠加显示。" % ("开启" if ns else "关闭"), "success")

    def toggle_isolate_select(self, *args):
        pan = cmds.getPanel(withFocus=True)
        if cmds.getPanel(typeOf=pan) != 'modelPanel':
            pans = cmds.getPanel(type='modelPanel') or []
            if pans: pan = pans[0]
            else: return
        if not cmds.isolateSelect(pan, query=True, state=True):
            cmds.isolateSelect(pan, state=True)
            cmds.isolateSelect(pan, addSelected=True)
            self.log("已进入【专注隔离模式】。", "success")
        else:
            cmds.isolateSelect(pan, state=False)
            self.log("已退出隔离模式。", "success")

    def toggle_xray(self, *args):
        panels = cmds.getPanel(type='modelPanel') or []
        if not panels: return
        ns = not cmds.modelEditor(panels[0], query=True, xray=True)
        for p in panels: cmds.modelEditor(p, edit=True, xray=ns)
        self.log("已全局【%s】X光透视模式。" % ("开启" if ns else "关闭"), "success")

    @_ag_undo
    def quick_zero_export(self, *args):
        sel = cmds.ls(selection=True, type='transform', long=True)
        if not sel:
            self.log("请先选择要导出的模型！", "error")
            return
        file_filters = "FBX export (*.fbx);;OBJ export (*.obj)"
        path_list = cmds.fileDialog2(fileFilter=file_filters, dialogStyle=2, fileMode=0, caption="一键零点导出资产")
        if not path_list:
            return
        export_path = path_list[0]
        ext = os.path.splitext(export_path)[1].lower()
        formats = {".fbx": ("fbxmaya", "FBX export"), ".obj": ("objExport", "OBJexport")}
        if ext not in formats:
            self.log("请使用 .fbx 或 .obj 扩展名。", "error")
            return
        plugin, export_type = formats[ext]
        roots = [node for node in sel if not any(node.startswith(parent + "|") for parent in sel)]
        saved_positions = {}
        exported = False
        failed = []
        try:
            if not cmds.pluginInfo(plugin, query=True, loaded=True):
                cmds.loadPlugin(plugin)
            for obj in roots:
                saved_positions[obj] = cmds.xform(obj, query=True, worldSpace=True, translation=True)
                cmds.move(0, 0, 0, obj, rotatePivotRelative=True, worldSpace=True)
            cmds.select(sel, replace=True)
            cmds.file(export_path, force=True, options="v=0;", type=export_type,
                      preserveReferences=False, exportSelected=True)
            exported = True
        except Exception as exc:
            self.log(f"导出失败。{exc}", "error")
        finally:
            for obj, position in saved_positions.items():
                try:
                    cmds.xform(obj, worldSpace=True, translation=position)
                except RuntimeError as exc:
                    failed.append(obj)
                    self.log(f"{obj} 坐标未能恢复，原坐标为 {position}。{exc}", "error")
        if exported:
            self.log(f"已导出 {export_path}，坐标恢复失败 {len(failed)} 个。", "warn" if failed else "success")

    def clean_target_ui(self, *args):
        tgt = cmds.textField(self.ui_target_field, query=True, text=True).strip()
        if not tgt: return
        cw, cp = False, False
        try:
            if cmds.window(tgt, exists=True): cmds.deleteUI(tgt); cw = True
            if cmds.workspaceControl(tgt, exists=True): cmds.deleteUI(tgt); cw = True
            if cmds.windowPref(tgt, exists=True): cmds.windowPref(tgt, remove=True); cp = True
            if cw or cp: self.log("已强行关闭 [%s] 窗口及其缓存。" % tgt, "success")
            else: self.log("环境很干净，未发现 [%s] 残留。" % tgt, "info")
        except Exception:
            pass


class Geometry:
    def build_geometry_tab(self):
        # ----------------------------------------------------------
        # Tab 2: 几何 (OpenMaya 极速拓扑诊断 / 法线工具 / 智能选面)
        # ----------------------------------------------------------
        tab_geo = cmds.columnLayout(adjustableColumn=True, rowSpacing=4)
        cmds.text(label=" OpenMaya 2.0 极速拓扑诊断 (Topology Check)", align="left", font="boldLabelFont")
        cmds.rowLayout(numberOfColumns=2, columnWidth2=(170, 170), adjustableColumn=2)
        self.btn_ngons = cmds.button(label="选中 N-gons (多边面)", height=32, bgc=self.COL_DEF, command=self.select_ngons)
        self.btn_lamina = cmds.button(label="选中层叠面 (Lamina)", height=32, bgc=self.COL_DEF, command=self.select_lamina)
        cmds.setParent('..')
        cmds.rowLayout(numberOfColumns=2, columnWidth2=(170, 170), adjustableColumn=2)
        self.btn_nonmanifold = cmds.button(label="选中非流形边 (Non-Manifold)", height=30, bgc=self.COL_DEF, command=self.select_non_manifold)
        self.btn_zeroarea = cmds.button(label="选中零面积微面 (Zero-Area)", height=30, bgc=self.COL_DEF, command=self.select_zero_area_faces)
        cmds.setParent('..')
        cmds.rowLayout(numberOfColumns=2, columnWidth2=(170, 170), adjustableColumn=2)
        cmds.button(label="选中开放边界边 (Open Border)", height=30, bgc=self.COL_DEF, command=self.select_open_borders)
        cmds.button(label="选中高星极点 (>5边顶点)", height=30, bgc=self.COL_DEF, command=self.select_star_poles)
        cmds.setParent('..')

        cmds.separator(height=6, style="in")
        cmds.text(label=" 法线与软硬边控制 (Normals & Hard Edges)", align="left", font="boldLabelFont")
        cmds.rowLayout(numberOfColumns=3, columnWidth3=(112, 112, 112), adjustableColumn=3)
        self.btn_normal = cmds.button(label="自动软硬边(30°)", height=30, bgc=self.COL_DEF, command=self.fix_normals)
        cmds.button(label="全部软边 (Soft)", height=30, bgc=self.COL_DEF, command=lambda *a: self.set_edge_smoothing(180))
        cmds.button(label="全部硬边 (Hard)", height=30, bgc=self.COL_DEF, command=lambda *a: self.set_edge_smoothing(0))
        cmds.setParent('..')
        cmds.rowLayout(numberOfColumns=3, columnWidth3=(112, 112, 112), adjustableColumn=3)
        cmds.button(label="解锁法线(Unlock)", height=28, bgc=self.COL_DEF, command=self.unlock_normals)
        cmds.button(label="翻转法线(Reverse)", height=28, bgc=self.COL_DEF, command=self.reverse_normals)
        cmds.button(label="选中所有硬边", height=28, bgc=self.COL_DEF, command=self.select_hard_edges)
        cmds.setParent('..')

        cmds.separator(height=6, style="in")
        cmds.text(label=" 智能选面与组件提取 (Smart Component Selector)", align="left", font="boldLabelFont")
        cmds.floatSliderGrp("growAngleSlider", label="最大扩张角度", field=True, minValue=0.0, maxValue=180.0, value=10.0, step=0.1, cc=self.smart_update, dc=self.smart_update, cw3=[78, 45, 170])
        cmds.floatSliderGrp("edgeBarrierSlider", label="边界阻挡角度", field=True, minValue=0.0, maxValue=90.0, value=25.0, step=0.1, cc=self.smart_update, dc=self.smart_update, cw3=[78, 45, 170])

        cmds.button(label="1. 获取初始面 (开始动态扩张)", command=self.smart_pick_seed, height=34, bgc=(0.2, 0.4, 0.6))
        cmds.rowLayout(numberOfColumns=3, columnWidth3=(112, 112, 112), adjustableColumn=3)
        cmds.button(label="提取: 边周长", command=lambda *a: self.smart_convert_component("edge", "perimeter"), height=30, bgc=(0.6, 0.4, 0.2))
        cmds.button(label="提取: 内部边", command=lambda *a: self.smart_convert_component("edge", "contained"), height=30, bgc=(0.2, 0.5, 0.4))
        cmds.button(label="提取: 顶点周长", command=lambda *a: self.smart_convert_component("vertex", "perimeter"), height=30, bgc=self.COL_PURP)
        cmds.setParent('..')
        self.text_smart_status = cmds.text(label="状态: 等待操作...", align="center", height=22, font="boldLabelFont")
        cmds.setParent('..')

        return tab_geo

    @_ag_undo
    def fix_normals(self, *args):
        sel = cmds.ls(selection=True, long=True)
        if sel:
            cmds.polySoftEdge(sel, angle=30, constructionHistory=False)
            self.log("已按 30° 自动重置软硬边。", "success")

    @_ag_undo
    def set_edge_smoothing(self, angle):
        sel = cmds.ls(selection=True, long=True)
        if sel:
            cmds.polySoftEdge(sel, angle=angle, constructionHistory=False)
            self.log(f"已将选中对象设置为 {'全部软边' if angle > 0 else '全部硬边'}。", "success")

    @_ag_undo
    def unlock_normals(self, *args):
        sel = cmds.ls(selection=True, long=True)
        if sel:
            cmds.polyNormalPerVertex(sel, unFreezeNormal=True)
            cmds.polySoftEdge(sel, angle=30, constructionHistory=False)
            self.log("已解锁法线并恢复默认平滑。", "success")

    @_ag_undo
    def reverse_normals(self, *args):
        sel = cmds.ls(selection=True, long=True)
        if sel:
            cmds.polyNormal(sel, normalMode=0, userNormalMode=0, constructionHistory=False)
            self.log("已翻转选中模型/面的法线方向。", "success")

    # --- 智能选面核心算法 ---
    def _smart_n(self, v):
        return v.normal() if v.length() > 1e-12 else oma.MVector(0.0, 0.0, 1.0)

    def _smart_shape(self, xform):
        for s in cmds.listRelatives(xform, s=True, ni=True, fullPath=True) or []:
            if cmds.nodeType(s) == "mesh":
                return s
        return None

    def _smart_dag(self, shape):
        sl = oma.MSelectionList()
        sl.add(shape)
        return sl.getDagPath(0)

    def _smart_sel_faces(self):
        sel = cmds.ls(sl=True, fl=True, long=True) or []
        if not sel:
            return {}
        comps = cmds.polyListComponentConversion(sel, tf=True) or []
        faces = [f for f in (cmds.ls(comps, fl=True, long=True) or []) if ".f[" in f]
        out = {}
        for f in faces:
            obj_comp = f.split(".f[")
            obj = obj_comp[0]
            if cmds.nodeType(obj) == "mesh":
                p = cmds.listRelatives(obj, p=True, fullPath=True) or []
                if not p:
                    continue
                obj = p[0]
            try:
                fid = int(obj_comp[-1].rstrip("]"))
            except ValueError:
                continue
            out.setdefault(obj, set()).add(fid)
        return {k: sorted(v) for k, v in out.items()}

    def _smart_build(self, xform, seed_ids):
        sh = self._smart_shape(xform)
        if not sh:
            return None
        dag = self._smart_dag(sh)
        fn = oma.MFnMesh(dag)
        pc = fn.numPolygons
        if not pc:
            return None
        norms = [self._smart_n(fn.getPolygonNormal(i, oma.MSpace.kObject)) for i in range(pc)]
        adj = [[] for _ in range(pc)]
        it = oma.MItMeshPolygon(dag)
        while not it.isDone():
            i = it.index()
            adj[i] = it.getConnectedFaces()
            it.next()
        acc = oma.MVector()
        used = 0
        for i in seed_ids:
            if 0 <= i < pc:
                acc += norms[i]
                used += 1
        seed_avg = self._smart_n(acc) if used else oma.MVector(0, 0, 1)
        return {
            "pc": pc, "norms": norms, "adj": adj,
            "seed": list(seed_ids), "seedAvg": seed_avg,
            "comps": [f"{xform}.f[{i}]" for i in range(pc)]
        }

    def _smart_grow(self, d, max_seed_deg, edge_bar_deg):
        seed_avg, norms, adj, pc = d["seedAvg"], d["norms"], d["adj"], d["pc"]
        vis = set()
        q = deque()
        for f in d["seed"]:
            if 0 <= f < pc:
                vis.add(f)
                q.append(f)
        eps = 1e-6
        max_dot = math.cos(math.radians(max_seed_deg))
        edge_dot = math.cos(math.radians(edge_bar_deg))
        while q:
            f = q.popleft()
            fn = norms[f]
            for nb in adj[f]:
                if nb in vis:
                    continue
                if (norms[nb] * fn) < (edge_dot - eps):
                    continue
                if (norms[nb] * seed_avg) >= (max_dot - eps):
                    vis.add(nb)
                    q.append(nb)
        return vis

    def smart_update(self, *_):
        if not self.smart_sel_cache:
            return
        max_ang = cmds.floatSliderGrp("growAngleSlider", q=True, v=True)
        edge_bar = cmds.floatSliderGrp("edgeBarrierSlider", q=True, v=True)
        sel = []
        for d in self.smart_sel_cache.values():
            ids = self._smart_grow(d, max_ang, edge_bar)
            sel += [d["comps"][i] for i in ids]
        if sel:
            cmds.select(sel, r=True)
        cmds.text(self.text_smart_status, e=True, l=f"状态: 当前扩张了 {len(sel)} 个面")

    def smart_pick_seed(self, *_):
        m = self._smart_sel_faces()
        if not m:
            self.log("请先选择一个或多个面作为初始面。", "error")
            cmds.text(self.text_smart_status, e=True, l="状态: 未选择任何面")
            return
        self.smart_sel_cache.clear()
        for xform, ids in m.items():
            d = self._smart_build(xform, ids)
            if d:
                self.smart_sel_cache[xform] = d
        self.smart_update()
        self.log("已捕获目标，请拖动上方角度滑块进行动态扩张。", "info")

    def smart_convert_component(self, to_type, style="all"):
        sel_faces = cmds.ls(sl=True, fl=True, long=True) or []
        faces = [f for f in sel_faces if ".f[" in f]
        if not faces:
            self.log("请先获取一个面选区，再执行转换！", "error")
            cmds.text(self.text_smart_status, e=True, l="状态: 提取失败，没有面选区")
            return
        comps = []
        msg_name = ""
        if to_type == "edge":
            if style == "perimeter":
                comps = cmds.polyListComponentConversion(faces, fromFace=True, toEdge=True, border=True)
                msg_name = "条边周长"
            elif style == "contained":
                comps = cmds.polyListComponentConversion(faces, fromFace=True, toEdge=True, internal=True)
                msg_name = "条内部边"
            else:
                comps = cmds.polyListComponentConversion(faces, fromFace=True, toEdge=True)
                msg_name = "条边"
        elif to_type == "vertex":
            if style == "perimeter":
                temp_edges = cmds.polyListComponentConversion(faces, fromFace=True, toEdge=True, border=True)
                comps = cmds.polyListComponentConversion(temp_edges, fromEdge=True, toVertex=True)
                msg_name = "个顶点周长"
            else:
                comps = cmds.polyListComponentConversion(faces, fromFace=True, toVertex=True)
                msg_name = "个顶点"
        if comps:
            comps_fl = cmds.ls(comps, fl=True, long=True)
            cmds.select(comps_fl, r=True)
            cmds.text(self.text_smart_status, e=True, l=f"状态: 成功提取了 {len(comps_fl)} {msg_name}")
            self.log(f"成功提取了 {len(comps_fl)} {msg_name}。", "success")
            self.smart_sel_cache.clear()
        else:
            self.log("未能提取任何组件！", "warn")


def get_short_name(node):
    return node.rsplit("|", 1)[-1]


def get_display_name(node):
    short = get_short_name(node)
    return short.rsplit(":", 1)[-1]


def get_str_attr(node, attr_name):
    if cmds.attributeQuery(attr_name, node=node, exists=True):
        return cmds.getAttr("{}.{}".format(node, attr_name))
    return None


def has_any_geometry_shape(node):
    shapes = cmds.listRelatives(node, shapes=True, noIntermediate=True, fullPath=True) or []
    if shapes:
        return True
    desc = cmds.listRelatives(node, allDescendents=True, type="shape", noIntermediate=True, fullPath=True) or []
    return bool(desc)


def is_node_visible_in_hierarchy(node):
    cur = node
    while cur:
        if cmds.objExists(cur + ".visibility") and not cmds.getAttr(cur + ".visibility"):
            return False
        parents = cmds.listRelatives(cur, parent=True, fullPath=True)
        cur = parents[0] if parents else None
    return True


def set_node_unselectable(node):
    cmds.setAttr(node + ".overrideEnabled", True)
    cmds.setAttr(node + ".overrideDisplayType", 2)


def ensure_viewport_annotations_visible():
    """自动开启所有模型视口的 Dimensions 显示"""
    for panel in cmds.getPanel(type="modelPanel") or []:
        try:
            if not cmds.modelEditor(panel, q=True, dimensions=True):
                cmds.modelEditor(panel, e=True, dimensions=True)
        except Exception:
            pass


def calc_label_pos(node, height_offset=0.5):
    bb = cmds.exactWorldBoundingBox(node, ignoreInvisible=False)
    xmin, ymin, zmin, xmax, ymax, zmax = bb
    size_y = max(ymax - ymin, 0.01)
    cx = (xmin + xmax) * 0.5
    cz = (zmin + zmax) * 0.5
    pos_y = ymax + max(size_y * 0.08, 0.2) + float(height_offset)
    return cx, pos_y, cz



class ViewportLabels:
    """悬浮字只连接共享锚点，通过 UUID 跟踪场景对象。"""
    LABEL_ROOT = "AG_SuffixLabels_GRP"
    ANCHOR = "AG_LabelAnchor_LOC"
    LABEL_UUID = "ag_label_target_uuid"

    def _build_label_controls(self):
        self._begin_fold("Labels", "悬浮字设置与管理", 2)
        self.ui_auto_labels = cmds.checkBox(
            label="备份组实时悬浮字（按直属模型或组显示）", value=True,
            changeCommand=self._switch_auto_labels)
        self.ui_label_height = cmds.floatSliderGrp(
            label="悬浮高度", field=True, minValue=-5, maxValue=20,
            fieldMinValue=-50, fieldMaxValue=200, value=0.5, precision=1, step=0.5,
            cw3=[75, 60, 165], changeCommand=self._sync_labels)
        cmds.rowLayout(numberOfColumns=3, columnWidth3=(58, 206, 64), adjustableColumn=2)
        cmds.text(label="目标大组")
        self.ui_label_group = cmds.textField(text=self.BACKUP_GRP)
        cmds.button(label="拾取", command=self._pick_label_group)
        cmds.setParent("..")
        for left, right in (
                (("刷新大组直属项文字", self._refresh_group_labels), ("显示 / 隐藏文字", self._toggle_labels)),
                (("选中项加字", self._add_labels), ("移除选中文字", self._remove_labels)),
                (("同步名称与位置", self._sync_labels), ("清除全部悬浮字", self._clear_labels))):
            cmds.rowLayout(numberOfColumns=2, columnWidth2=(166, 166), adjustableColumn=2)
            for title, action in (left, right):
                cmds.button(label=title, height=25, command=action)
            cmds.setParent("..")

        cmds.setParent("..")
        cmds.setParent("..")

    def _auto_labels(self):
        return cmds.checkBox(self.ui_auto_labels, query=True, value=True)

    def _pick_label_group(self, *_):
        selected = cmds.ls(selection=True, transforms=True, long=True) or []
        if len(selected) != 1:
            return self.log("请选择一个目标组。", "warn")
        cmds.textField(self.ui_label_group, edit=True, text=selected[0])

    def _label_root(self, create=False):
        root = "|" + self.LABEL_ROOT
        if not cmds.objExists(root):
            if not create:
                return None
            cmds.createNode("transform", name=":" + self.LABEL_ROOT, skipSelect=True)
        if cmds.nodeType(root) != "transform":
            raise RuntimeError("悬浮字组名被占用")
        return root

    @staticmethod
    def _label_child(parent, kind, name):
        created = cmds.createNode(kind, name=":" + name, parent=parent, skipSelect=True)
        return parent + "|" + get_short_name(created)

    def _label_anchor(self):
        root = self._label_root(create=True)
        path = root + "|" + self.ANCHOR
        if cmds.objExists(path):
            shapes = cmds.listRelatives(path, shapes=True, type="locator", fullPath=True) or []
            if not shapes:
                raise RuntimeError("悬浮字锚点名称被占用")
            return shapes[0]
        transform = self._label_child(root, "transform", self.ANCHOR)
        shape = self._label_child(transform, "locator", self.ANCHOR + "Shape")
        cmds.setAttr(shape + ".localScale", 0, 0, 0, type="double3")
        cmds.setAttr(transform + ".hiddenInOutliner", True)
        set_node_unselectable(transform)
        set_node_unselectable(shape)
        return shape

    def _label_nodes(self):
        root = self._label_root()
        if root:
            for node in cmds.listRelatives(root, children=True, type="transform", fullPath=True) or []:
                uid = get_str_attr(node, self.LABEL_UUID)
                if uid and cmds.listRelatives(node, shapes=True, type="annotationShape"):
                    yield node, uid

    @staticmethod
    def _filter_label_selection(*_):
        """只从当前选区移除管家的悬浮字，保留模型和组件的选择顺序。"""
        selection = oma.MGlobal.getActiveSelectionList()
        prefix = "|" + ViewportLabels.LABEL_ROOT + "|"
        changed = False
        for index in reversed(range(selection.length())):
            try:
                path = selection.getDagPath(index)
            except (TypeError, RuntimeError):
                continue
            if not path.fullPathName().startswith(prefix):
                continue
            if path.node().hasFn(oma.MFn.kShape):
                path.pop()
            if oma.MFnDependencyNode(path.node()).hasAttribute(ViewportLabels.LABEL_UUID):
                selection.remove(index)
                changed = True
        if changed:
            oma.MGlobal.setActiveSelectionList(selection)

    @staticmethod
    def _label_color(node, label, shape):
        rgb = (0.82, 0.82, 0.82)
        if cmds.getAttr(node + ".useOutlinerColor"):
            rgb = cmds.getAttr(node + ".outlinerColor")[0]
        # 选中高亮开启时，Template 会盖过 RGB。防误选交给选区回调。
        for target in (label, shape):
            for attr, expected in (("template", False), ("overrideEnabled", True),
                                   ("overrideDisplayType", 0), ("overrideRGBColors", True)):
                if cmds.getAttr(target + "." + attr) != expected:
                    cmds.setAttr(target + "." + attr, expected)
            color = target + ".overrideColorRGB"
            if any(abs(old - new) > 1e-6 for old, new in zip(cmds.getAttr(color)[0], rgb)):
                cmds.setAttr(color, *rgb, type="float3")

    def _sync_label_colors(self):
        for label, uid in self._label_nodes():
            targets = cmds.ls(uid, long=True) or []
            if targets:
                shape = cmds.listRelatives(label, shapes=True, type="annotationShape", fullPath=True)[0]
                try:
                    self._label_color(targets[0], label, shape)
                except RuntimeError as exc:
                    self.log(f"无法更新悬浮字颜色 {label}。{exc}", "warn")

    def _write_label(self, node, uid, label, anchor, height, automatic):
        if not label:
            name = re.sub(r"[^0-9A-Za-z_]", "_", get_short_name(node)) + "_LBL"
            label = self._label_child(self._label_root(), "transform", name)
            shape = self._label_child(label, "annotationShape", name + "Shape")
            self._write_record(label, self.LABEL_UUID, uid)
        else:
            shape = cmds.listRelatives(label, shapes=True, type="annotationShape", fullPath=True)[0]
        plug = shape + ".dagObjectMatrix[0]"
        if not cmds.isConnected(anchor + ".worldMatrix[0]", plug):
            cmds.connectAttr(anchor + ".worldMatrix[0]", plug, force=True)
        if automatic and not get_str_attr(label, "agBackupLabel"):
            self._write_record(label, "agBackupLabel", "1")
        if cmds.getAttr(shape + ".text") != get_display_name(node):
            cmds.setAttr(shape + ".text", get_display_name(node), type="string")
        if cmds.getAttr(shape + ".displayArrow"):
            cmds.setAttr(shape + ".displayArrow", False)
        self._label_color(node, label, shape)
        if not cmds.getAttr(label + ".hiddenInOutliner"):
            cmds.setAttr(label + ".hiddenInOutliner", True)
        position = calc_label_pos(node, height)
        current = cmds.xform(label, query=True, worldSpace=True, translation=True)
        if any(abs(old - new) > 1e-6 for old, new in zip(current, position)):
            cmds.xform(label, worldSpace=True, translation=position)
        visible = is_node_visible_in_hierarchy(node)
        if cmds.getAttr(label + ".visibility") != visible:
            cmds.setAttr(label + ".visibility", visible)
        return label

    def _label_targets(self, group):
        if not group or not cmds.objExists(group):
            return []
        return cmds.listRelatives(group, children=True, type="transform", fullPath=True) or []

    def _update_labels(self, add=(), strict_group=None, refresh=False, backup_only=False):
        auto = self._auto_labels()
        root = self._label_root()
        if backup_only and not auto:
            return 0
        excluded = set((get_str_attr(root, "agExcludedLabels") or "").split()) if root else set()
        if refresh and strict_group == self._archive:
            excluded.clear()
        desired = {}
        existing = {}
        for label, uid in list(self._label_nodes()):
            paths = cmds.ls(uid, long=True) or []
            node = paths[0] if paths else None
            direct = node and node.rpartition("|")[0] == self._archive
            managed = bool(get_str_attr(label, "agBackupLabel"))
            if backup_only and not (managed or (node and node.startswith(self._archive + "|"))):
                continue
            # 新分组接管第一层文字。独立添加的组外标签继续保留。
            nested = (strict_group and node and node.startswith(strict_group + "|")
                      and node.rpartition("|")[0] != strict_group)
            legacy = (node and node.startswith(self._archive + "|") and not direct
                      and not get_str_attr(label, "agManualLabel"))
            if (not node or nested or uid in existing or not has_any_geometry_shape(node)
                    or (auto and ((managed and not direct) or legacy))):
                cmds.delete(label)
                continue
            existing[uid] = label
            desired[uid] = node
        if auto:
            for node in self._label_targets(self._archive):
                uid = cmds.ls(node, uuid=True)[0]
                if uid not in excluded:
                    desired[uid] = node
        manual = set()
        for node in add:
            uid = cmds.ls(node, uuid=True)[0]
            manual.add(uid)
            excluded.discard(uid)
            desired[uid] = node
        height = cmds.floatSliderGrp(self.ui_label_height, query=True, value=True)
        count = 0
        anchor = None
        for uid, node in desired.items():
            if node == "|" + self.LABEL_ROOT or node.startswith("|" + self.LABEL_ROOT + "|"):
                continue
            if not has_any_geometry_shape(node):
                continue
            if not anchor:
                anchor = self._label_anchor()
                if not cmds.about(batch=True) and (manual or not existing):
                    ensure_viewport_annotations_visible()
            direct = node.rpartition("|")[0] == self._archive
            label = self._write_label(node, uid, existing.get(uid), anchor, height, direct)
            if uid in manual and not direct:
                self._write_record(label, "agManualLabel", "1")
            if not manual or uid in manual:
                count += 1
        if manual and self._label_root():
            self._write_record(self._label_root(), "agExcludedLabels", " ".join(sorted(excluded)))
            cmds.setAttr(self._label_root() + ".visibility", True)
        if not backup_only:
            self._watch_manual_labels()
        return count

    @_ag_undo
    def _refresh_group_labels(self, *_):
        name = cmds.textField(self.ui_label_group, query=True, text=True).strip()
        groups = cmds.ls(name, long=True, transforms=True) if name else []
        if not groups or len(groups) != 1:
            return self.log("目标组不存在或重名，请用拾取按钮指定。", "warn")
        group = groups[0]
        if group == self._archive:
            cmds.checkBox(self.ui_auto_labels, edit=True, value=True)
        count = self._update_labels(self._label_targets(group), strict_group=group, refresh=True)
        self.log(f"已刷新 {count} 个直属项的悬浮字。", "success")

    @_ag_undo
    def _switch_auto_labels(self, *_):
        if self._auto_labels():
            self._update_labels(backup_only=True)
        else:
            for label, uid in self._label_nodes():
                if get_str_attr(label, "agBackupLabel"):
                    cmds.delete(label)

    @_ag_undo
    def _add_labels(self, *_):
        selection = cmds.ls(selection=True, transforms=True, long=True) or []
        if not selection:
            return self.log("请选择模型或组。", "warn")
        count = self._update_labels(selection)
        self.log(f"已为 {count} 个对象添加悬浮字。", "success")

    @_ag_undo
    def _remove_labels(self, *_):
        selected = set(cmds.ls(selection=True, transforms=True, uuid=True) or [])
        root = self._label_root()
        if not selected or not root:
            return self.log("请选中有悬浮字的模型或组。", "warn")
        excluded = set((get_str_attr(root, "agExcludedLabels") or "").split())
        for label, uid in list(self._label_nodes()):
            if uid in selected:
                excluded.add(uid)
                cmds.delete(label)
        self._write_record(root, "agExcludedLabels", " ".join(sorted(excluded)))
        self._watch_manual_labels()

    @_ag_undo
    def _toggle_labels(self, *_):
        root = self._label_root()
        if not root:
            return self.log("暂无悬浮字。", "warn")
        cmds.setAttr(root + ".visibility", not cmds.getAttr(root + ".visibility"))

    @_ag_undo
    def _sync_labels(self, *_):
        count = self._update_labels()
        self.log(f"已同步 {count} 个悬浮字。", "success")

    @_ag_undo
    def _clear_labels(self, *_):
        cmds.checkBox(self.ui_auto_labels, edit=True, value=False)
        root = self._label_root()
        if not root:
            return
        for label, uid in list(self._label_nodes()):
            cmds.delete(label)
        anchor = root + "|" + self.ANCHOR
        if cmds.objExists(anchor) and cmds.listRelatives(anchor, shapes=True, type="locator"):
            if not cmds.listRelatives(anchor, children=True, type="transform"):
                cmds.delete(anchor)
        if not cmds.listRelatives(root, children=True):
            cmds.delete(root)
        self._watch_manual_labels()
        self.log("已清除悬浮字。勾选实时悬浮字可重新生成。", "success")


class Material:
    def build_material_tab(self):
        tab_mat = cmds.columnLayout(adjustableColumn=True, rowSpacing=2)
        self.texture_panel = AutoTexturePanel(self.log, self._is_open("HDR"))
        self.texture_panel.hdr_toggle.toggled.connect(
            lambda checked: self._remember_fold("HDR", 3, checked))
        self.texture_panel.mount(tab_mat)
        cmds.rowLayout(numberOfColumns=3, columnWidth3=(112, 112, 112), adjustableColumn=3)
        cmds.button(label="复制材质 (Copy)", height=25, bgc=(0.35, 0.45, 0.4), command=self.copy_material)
        cmds.button(label="粘贴材质 (Paste)", height=25, bgc=(0.4, 0.35, 0.45), command=self.paste_material)
        cmds.button(label="选中同材质对象", height=25, bgc=self.COL_DEF, command=self.select_same_material)
        cmds.setParent('..')

        clip_label = f"剪贴板材质: {self.copied_material}" if (self.copied_material and cmds.objExists(self.copied_material)) else "剪贴板材质: 暂无 (支持模型与单面复制)"
        self.ui_mat_clipboard_text = cmds.text(label=clip_label, align="center", enable=False, height=16)

        self._begin_fold("Project", "工程目录与全场景贴图收集  ·  imagePlane / UDIM", 3)
        self.ui_proj_path_text = cmds.text(label="正在检查工程状态...", align="left", wordWrap=True, height=34)
        self.ui_proj_status_text = cmds.text(label="", align="center", height=34, backgroundColor=(0.25, 0.25, 0.25))

        cmds.rowLayout(numberOfColumns=4, columnWidth4=(84, 84, 84, 84), adjustableColumn=4)
        cmds.button(label="设置工程", height=28, bgc=self.COL_DEF, command=self.set_project)
        cmds.button(label="新建工程", height=28, bgc=self.COL_DEF, command=self.new_project)
        cmds.button(label="打开贴图夹", height=28, bgc=self.COL_DEF, command=self.open_sourceimages_folder)
        cmds.button(label="刷新状态", height=28, bgc=self.COL_DEF, command=self.refresh_project_status)
        cmds.setParent('..')

        self.btn_gather_tex = cmds.button(label="一键收集全场景贴图并转为相对路径 (智能去重)", height=40, bgc=self.COL_OK, command=self.consolidate_textures)
        cmds.setParent('..')

        cmds.setParent('..')
        cmds.setParent('..')
        return tab_mat

    # ==========================================================
    # === Tab 4: 材质赋色 / 同材质选中 / UV 棋盘格 / 贴图收集 ===
    # ==========================================================
    @_ag_undo
    def create_and_assign_material(self, mat_type, *args):
        selection = cmds.ls(selection=True, long=True)
        if not selection:
            self.log("请先在场景中选择至少一个模型或面！", "error")
            return

        color_val = cmds.colorSliderGrp(self.ui_quick_color, query=True, rgbValue=True)
        mat_name = cmds.shadingNode(mat_type, asShader=True, name=mat_type + "_fastMat#")
        sg_name = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=mat_name + "SG")
        cmds.connectAttr(mat_name + ".outColor", sg_name + ".surfaceShader", force=True)

        color_attr = "baseColor" if cmds.attributeQuery("baseColor", node=mat_name, exists=True) else "color"
        if cmds.attributeQuery(color_attr, node=mat_name, exists=True):
            cmds.setAttr(f"{mat_name}.{color_attr}", color_val[0], color_val[1], color_val[2], type="double3")

        cmds.sets(selection, forceElement=sg_name)
        cmds.select(selection, replace=True)

        rgb_round = [round(c, 2) for c in color_val]
        self.log(f"已新建并赋予 [{mat_name}] ({mat_type})，RGB: {rgb_round}", "success")

    def _get_sg_from_target(self, target):
        sgs = cmds.listSets(type=1, object=target) or []
        if not sgs and cmds.nodeType(target) == 'transform':
            shapes = cmds.listRelatives(target, shapes=True, noIntermediate=True, fullPath=True) or []
            for shp in shapes:
                sgs = cmds.listSets(type=1, object=shp) or []
                if sgs:
                    break
        if not sgs and "." in target:
            base_node = target.split(".")[0]
            if cmds.objExists(base_node):
                if cmds.nodeType(base_node) == 'transform':
                    shapes = cmds.listRelatives(base_node, shapes=True, noIntermediate=True, fullPath=True) or []
                    for shp in shapes:
                        sgs = cmds.listSets(type=1, object=shp) or []
                        if sgs:
                            break
                else:
                    sgs = cmds.listSets(type=1, object=base_node) or []
        return sgs[0] if sgs else None

    def _clear_material_clipboard(self):
        self.copied_material = self.copied_sg = None
        main = sys.modules.get('__main__')
        if main:
            main._ag_copied_mat = main._ag_copied_sg = None
        cmds.text(self.ui_mat_clipboard_text, edit=True, label="剪贴板材质: 暂无 (支持模型与单面复制)")

    def copy_material(self, *args):
        sel = cmds.ls(selection=True, flatten=True, long=True)
        if not sel:
            self.log("请先选择一个模型或表面 (Face) 进行材质复制！", "error")
            return

        sg = self._get_sg_from_target(sel[0])
        if not sg:
            self.log("选中的对象或面没有分配任何着色组(SG)！", "error")
            return

        shader_plugs = cmds.listConnections(sg + ".surfaceShader", source=True, destination=False) or []
        mats = cmds.ls(shader_plugs, materials=True) if shader_plugs else []

        if mats:
            self.copied_sg = sg
            self.copied_material = mats[0]
            main_mod = sys.modules.get('__main__')
            if main_mod:
                setattr(main_mod, '_ag_copied_mat', self.copied_material)
                setattr(main_mod, '_ag_copied_sg', self.copied_sg)

            if cmds.text(self.ui_mat_clipboard_text, exists=True):
                cmds.text(self.ui_mat_clipboard_text, edit=True, label=f"剪贴板材质: {self.copied_material}")
            self.log(f"已成功复制材质: [{self.copied_material}] (着色组: {self.copied_sg})", "success")
        else:
            self.log("未在着色组上找到连接的材质球！", "error")

    @_ag_undo
    def paste_material(self, *args):
        if not self.copied_material or not cmds.objExists(self.copied_material):
            self.log("材质剪贴板为空或原材质已被删除，请重新复制！", "error")
            return

        sel = cmds.ls(selection=True, long=True)
        if not sel:
            self.log("请先选择要粘贴材质的目标模型或面 (Face)！", "error")
            return

        if not self.copied_sg or not cmds.objExists(self.copied_sg):
            self.copied_sg = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=self.copied_material + "SG")
            cmds.connectAttr(self.copied_material + ".outColor", self.copied_sg + ".surfaceShader", force=True)

        cmds.sets(sel, forceElement=self.copied_sg)
        cmds.select(sel, replace=True)
        self.log(f"已将材质 [{self.copied_material}] 粘贴至选中的 {len(sel)} 个目标。", "success")

    def select_same_material(self, *args):
        sel = cmds.ls(selection=True, flatten=True, long=True)
        if not sel:
            self.log("请先选择一个模型或面！", "error")
            return
        sg = self._get_sg_from_target(sel[0])
        if not sg:
            self.log("未找到当前对象的着色组！", "error")
            return
        members = cmds.sets(sg, query=True) or []
        if members:
            cmds.select(members, replace=True)
            self.log(f"已选中共用着色组 [{sg}] 的 {len(members)} 个对象/面组。", "success")

    @staticmethod
    def _checker_snapshot(shape):
        selected = oma.MSelectionList()
        selected.add(shape)
        path = selected.getDagPath(0)
        if path.isInstanced():
            raise ValueError("实例网格需单独处理")
        mesh = oma.MFnMesh(path)
        shaders, indices = mesh.getConnectedShaders(path.instanceNumber())
        if not len(indices) or any(index < 0 for index in indices):
            raise ValueError("含未分配材质的面")
        groups = {}
        start = 0
        while start < len(indices):
            index = indices[start]
            end = start
            while end + 1 < len(indices) and indices[end + 1] == index:
                end += 1
            groups.setdefault(index, []).append([start, end])
            start = end + 1
        entries = []
        for index, ranges in groups.items():
            shader = oma.MFnDependencyNode(shaders[index]).name()
            entries.append([cmds.ls(shader, uuid=True)[0], ranges])
        return [cmds.ls(shape, uuid=True)[0], len(indices), entries]

    @staticmethod
    def _checker_lookup(identifier):
        nodes = cmds.ls(identifier, long=True) or []
        if len(nodes) != 1:
            raise ValueError(f"找不到唯一节点 {identifier}")
        return nodes[0]

    def _restore_checker(self, data):
        owned = [self._checker_lookup(identifier) for identifier in data["nodes"]]
        expected = [self.CHECKER_MAT, self.CHECKER_SG, self.CHECKER_TEX, self.CHECKER_P2D]
        expected_types = ["lambert", "shadingEngine", "checker", "place2dTexture"]
        if owned != expected or [cmds.nodeType(node) for node in owned] != expected_types:
            raise ValueError("棋盘格节点名称或类型发生变化，已停止还原")
        planned = []
        for identifier, count, groups in data["meshes"]:
            shape = self._checker_lookup(identifier)
            if cmds.polyEvaluate(shape, face=True) != count:
                raise ValueError(f"{shape} 面数已改变，无法可靠恢复原材质")
            for group_id, ranges in groups:
                group = self._checker_lookup(group_id)
                members = [shape] if len(groups) == 1 else [
                    f"{shape}.f[{start}:{end}]" for start, end in ranges]
                planned.append((group, members))
        for group, members in planned:
            cmds.sets(members, forceElement=group)
        if cmds.sets(self.CHECKER_SG, query=True):
            raise ValueError("棋盘格仍有其他成员，已保留临时节点")
        cmds.delete(owned)

    @_ag_undo
    def toggle_uv_checker(self, *args):
        marker = self.CHECKER_SG + ".agCheckerState791"
        if cmds.objExists(marker):
            try:
                data = json.loads(cmds.getAttr(marker))
                self._restore_checker(data)
                self.log("已恢复检查对象原来的材质分配。", "success")
            except (KeyError, ValueError, TypeError, RuntimeError) as exc:
                self.log(f"材质未完全恢复，保留备份供重试。{exc}", "error")
            return
        reserved = (self.CHECKER_SG, self.CHECKER_MAT, self.CHECKER_TEX, self.CHECKER_P2D)
        if any(cmds.objExists(name) for name in reserved):
            self.log("有旧版棋盘格或同名节点。请先用原版本还原或检查命名。", "warn")
            return
        selection = cmds.ls(selection=True, long=True) or []
        if selection:
            shapes = self._selected_meshes()
        else:
            shapes = cmds.ls(type="mesh", noIntermediate=True, long=True)
        targets, snapshots = [], []
        for shape in dict.fromkeys(shapes or []):
            try:
                snapshots.append(self._checker_snapshot(shape))
                targets.append(shape)
            except (ValueError, RuntimeError, IndexError, TypeError) as exc:
                self.log(f"跳过 {shape}。{exc}", "warn")
        if not targets:
            self.log("没有可可靠还原材质的网格。", "warn")
            return
        created = []
        try:
            mat = cmds.shadingNode("lambert", asShader=True, name=self.CHECKER_MAT)
            created.append(mat)
            group = cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name=self.CHECKER_SG)
            created.append(group)
            tex = cmds.shadingNode("checker", asTexture=True, name=self.CHECKER_TEX)
            created.append(tex)
            place = cmds.shadingNode("place2dTexture", asUtility=True, name=self.CHECKER_P2D)
            created.append(place)
            if group != self.CHECKER_SG:
                raise ValueError("请切换到根命名空间后重试")
            cmds.connectAttr(place + ".outUV", tex + ".uvCoord", force=True)
            cmds.connectAttr(place + ".outUvFilterSize", tex + ".uvFilterSize", force=True)
            cmds.setAttr(place + ".repeatU", 16)
            cmds.setAttr(place + ".repeatV", 16)
            cmds.setAttr(tex + ".color1", 0.22, 0.24, 0.27, type="double3")
            cmds.setAttr(tex + ".color2", 0.78, 0.80, 0.82, type="double3")
            cmds.connectAttr(tex + ".outColor", mat + ".color", force=True)
            cmds.connectAttr(mat + ".outColor", group + ".surfaceShader", force=True)
            data = {"meshes": snapshots, "nodes": [cmds.ls(node, uuid=True)[0] for node in created]}
            cmds.addAttr(group, longName="agCheckerState791", dataType="string")
            cmds.setAttr(marker, json.dumps(data), type="string")
        except Exception as exc:
            self.log(f"无法建立棋盘格。{exc}", "error")
            if created:
                cmds.delete(created)
            return
        finally:
            if selection:
                cmds.select(selection, replace=True)
            else:
                cmds.select(clear=True)
        try:
            cmds.sets(targets, forceElement=group)
        except RuntimeError as exc:
            self.log(f"棋盘格赋予失败。{exc}", "error")
            try:
                self._restore_checker(data)
            except (ValueError, RuntimeError) as restore_error:
                self.log(f"请保留棋盘格备份并重试还原。{restore_error}", "error")
            return
        for panel in cmds.getPanel(type="modelPanel") or []:
            try:
                cmds.modelEditor(panel, edit=True, displayAppearance="smoothShaded", displayTextures=True)
            except RuntimeError:
                continue
        self.log(f"已开启 {len(targets)} 个网格的棋盘格。请在编辑拓扑和清理材质前还原。", "success")

    # --- 工程目录检查与贴图整合 (含 UDIM 支持) ---
    def auto_refresh_project(self, *args):
        if getattr(self, "_project_pending", False):
            return
        self._project_pending = True

        def refresh():
            self._project_pending = False
            if getattr(self, "_archive_active", False):
                self.refresh_project_status()

        cmds.evalDeferred(refresh)

    def refresh_project_status(self, *args):
        if not hasattr(self, 'ui_proj_path_text') or not cmds.text(self.ui_proj_path_text, exists=True):
            return

        current_project = cmds.workspace(q=True, rootDirectory=True)
        current_scene = cmds.file(q=True, sceneName=True)

        if not current_project:
            self._update_proj_ui_state("[错误] 未设置工程！", "red", False)
            return

        proj_norm = os.path.normpath(current_project).replace('\\', '/')
        scene_norm = os.path.normpath(current_scene).replace('\\', '/') if current_scene else ""

        info_text = "当前工程: {}\n当前文件: {}".format(
            proj_norm,
            scene_norm if scene_norm else "未保存的新场景"
        )
        metrics = guardian_widget(self.ui_proj_path_text).fontMetrics()
        short_text = "\n".join(metrics.elidedText(line, QtCore.Qt.ElideMiddle, 312)
                               for line in info_text.splitlines())
        cmds.text(self.ui_proj_path_text, edit=True, label=short_text, annotation=info_text)

        if os.path.basename(os.path.normpath(proj_norm)).lower() == "default":
            self._update_proj_ui_state("[警告] 正在使用 default 默认工程\n建议点击下方设置独立工程目录", "yellow", True)
            return

        if scene_norm and not scene_norm.lower().startswith(proj_norm.lower().rstrip("/") + "/"):
            msg = "[警告] 场景文件不在当前工程目录内！\n请点击下方 [设置工程] 重新指定"
            self._update_proj_ui_state(msg, "yellow", True)
            return

        self._update_proj_ui_state("[正常] 场景与工程目录匹配，设置正确", "green", True)

    def _update_proj_ui_state(self, message, color_mode, btn_enable):
        if color_mode == "red": bg_color = (0.75, 0.25, 0.25)
        elif color_mode == "yellow": bg_color = (0.75, 0.55, 0.2)
        elif color_mode == "green": bg_color = (0.25, 0.55, 0.3)
        else: bg_color = (0.25, 0.25, 0.25)

        if cmds.text(self.ui_proj_status_text, exists=True):
            cmds.text(self.ui_proj_status_text, edit=True, label=message, backgroundColor=bg_color)
        if cmds.button(self.btn_gather_tex, exists=True):
            cmds.button(self.btn_gather_tex, edit=True, enable=btn_enable)

    def set_project(self, *args):
        mel.eval('setProject ""')
        self.auto_refresh_project()

    def new_project(self, *args):
        mel.eval('ProjectWindow')
        self.auto_refresh_project()

    def open_sourceimages_folder(self, *args):
        project_path = cmds.workspace(q=True, rootDirectory=True)
        if not project_path:
            self.log("未找到有效工程目录！", "error")
            return
        source_images_rule = cmds.workspace(fileRuleEntry='sourceImages') or "sourceimages"
        source_images_dir = os.path.normpath(os.path.join(project_path, source_images_rule))
        if not os.path.exists(source_images_dir):
            try:
                os.makedirs(source_images_dir)
            except Exception as e:
                self.log(f"无法创建 sourceimages 目录: {e}", "error")
                return
        try:
            os.startfile(source_images_dir)
            self.log(f"已打开贴图目录: {source_images_dir}", "info")
        except Exception as e:
            self.log(f"打开目录失败: {e}", "error")


class Modeling:
    def build_modeling_tab(self):
        # ----------------------------------------------------------
        # Tab 3: 建模 (面提取 / 实例镜像 / 高低模配对 / 备份与还原)
        # ----------------------------------------------------------
        tab_model = cmds.columnLayout(adjustableColumn=True, rowSpacing=2)
        cmds.text(label=" 面提取与实例镜像", align="left", font="boldLabelFont")
        cmds.button(label="一键提取选中面为独立新模型 (保留原模型)", height=32, bgc=self.COL_ACT, command=self.extract_selected_faces)

        cmds.rowLayout(numberOfColumns=3, columnWidth3=(112, 112, 112), adjustableColumn=3)
        cmds.button(label="-X轴 实例镜像", height=28, bgc=self.COL_DEF, command=self.instance_x)
        cmds.button(label="-Y轴 实例镜像", height=28, bgc=self.COL_DEF, command=self.instance_y)
        cmds.button(label="-Z轴 实例镜像", height=28, bgc=self.COL_DEF, command=self.instance_z)
        cmds.setParent('..')
        cmds.button(label="实例转独立对象", height=28, bgc=self.COL_DEF, command=self.convert_instance)

        cmds.separator(height=5, style="in")
        cmds.text(label=" 高低模烘焙管线与图层联动 (Bake Pipeline)", align="left", font="boldLabelFont")
        cmds.rowLayout(numberOfColumns=2, columnWidth2=(170, 170), adjustableColumn=2)
        cmds.button(label="归入高模组 (隐藏+冰川蓝)", height=34, bgc=self.COL_HIGH, command=self.send_to_high_poly)
        cmds.button(label="归入低模组 (显示+翡翠绿)", height=34, bgc=self.COL_LOW, command=self.send_to_low_poly)
        cmds.setParent('..')
        cmds.button(label="按空间包围盒自动匹配高低模烘焙命名 (_high / _low)", height=28, bgc=self.COL_PURP, command=self.auto_match_bake_names)

        self._build_backup_controls()
        cmds.setParent('..')
        return tab_model

    @_ag_undo
    def auto_match_bake_names(self, *args):
        if not (cmds.objExists(self.LOW_GRP) and cmds.objExists(self.HIGH_GRP)):
            self.log(f"请先将模型分别归入 {self.LOW_GRP} 与 {self.HIGH_GRP}！", "error")
            return

        low_meshes = cmds.listRelatives(self.LOW_GRP, children=True, type='transform', fullPath=True) or []
        high_meshes = cmds.listRelatives(self.HIGH_GRP, children=True, type='transform', fullPath=True) or []
        if not low_meshes or not high_meshes:
            self.log("高模组或低模组为空，无法执行自动配对！", "error")
            return

        def _bbox_center(node):
            b = cmds.exactWorldBoundingBox(node)
            return ((b[0] + b[3]) * 0.5, (b[1] + b[4]) * 0.5, (b[2] + b[5]) * 0.5)

        low_centers = {m: _bbox_center(m) for m in low_meshes}
        high_centers = {m: _bbox_center(m) for m in high_meshes}

        paired_count = 0
        used_highs = set()
        for idx, l_obj in enumerate(low_meshes, start=1):
            lc = low_centers[l_obj]
            best_h = None
            best_dist = float('inf')
            for h_obj, hc in high_centers.items():
                if h_obj in used_highs:
                    continue
                dist = math.sqrt(sum((lc[i] - hc[i]) ** 2 for i in range(3)))
                if dist < best_dist:
                    best_dist = dist
                    best_h = h_obj
            if best_h:
                used_highs.add(best_h)
                raw_base = l_obj.split('|')[-1]
                for suf in ("_low", "_LOW", "_high", "_HIGH"):
                    if raw_base.endswith(suf):
                        raw_base = raw_base[:-len(suf)]
                if not raw_base:
                    raw_base = f"BakePart_{idx:02d}"
                try:
                    cmds.rename(l_obj, f"{raw_base}_low")
                    cmds.rename(best_h, f"{raw_base}_high")
                    paired_count += 1
                except Exception:
                    pass
        self.log(f"烘焙命名配对完成！共成功匹配 {paired_count} 对 (_low / _high) 模型。", "success")

    @_ag_undo
    def _execute_instance_mirror(self, scale_x, scale_y, scale_z, axis_name):
        sel = cmds.ls(selection=True, long=True)
        if not sel:
            self.log("请先选择需要实例的模型！", "error")
            return
        instanced_objs = []
        for obj in sel:
            inst = cmds.instance(obj)[0]
            cmds.scale(scale_x, scale_y, scale_z, inst, relative=True)
            instanced_objs.append(inst)
        cmds.select(instanced_objs)
        self.log("已沿 %s 轴创建实例镜像。" % axis_name, "success")

    def instance_x(self, *args): self._execute_instance_mirror(-1, 1, 1, "-X")
    def instance_y(self, *args): self._execute_instance_mirror(1, -1, 1, "-Y")
    def instance_z(self, *args): self._execute_instance_mirror(1, 1, -1, "-Z")

    @_ag_undo
    def convert_instance(self, *args):
        sel = cmds.ls(selection=True, long=True)
        if not sel:
            self.log("请先选择实例对象！", "error")
            return
        try:
            mel.eval("ConvertInstanceToObject;")
            self.log("成功将实例转化为独立对象。", "success")
        except Exception as e:
            self.log("转化失败: %s" % str(e), "error")

    @_ag_undo
    def extract_selected_faces(self, *args):
        sel_faces = cmds.filterExpand(sm=34, fullPath=True)
        if not sel_faces:
            self.log("请先进入面级别，并选择需要提取的面！", "error")
            return

        obj_faces = {}
        for face in sel_faces:
            obj_name, face_idx = face.split('.f[')
            if cmds.nodeType(obj_name) == "mesh":
                parents = cmds.listRelatives(obj_name, parent=True, fullPath=True)
                if parents:
                    obj_name = parents[0]
            obj_faces.setdefault(obj_name, []).append(face_idx)

        new_extracted_objects = []
        for obj, face_indices in obj_faces.items():
            if not cmds.objExists(obj):
                continue
            dup_res = cmds.duplicate(obj)
            new_obj = cmds.ls(dup_res[0], long=True)[0]

            keep_faces = [f"{new_obj}.f[{idx}" for idx in face_indices]
            all_faces = cmds.ls(f"{new_obj}.f[*]", flatten=True, long=True)

            keep_faces_set = set(cmds.ls(keep_faces, flatten=True, long=True))
            faces_to_delete = list(set(all_faces) - keep_faces_set)

            if faces_to_delete:
                cmds.delete(faces_to_delete)
            cmds.xform(new_obj, centerPivots=True)
            new_extracted_objects.append(new_obj)

        if new_extracted_objects:
            cmds.select(new_extracted_objects, replace=True)
        self.log("已成功复制并提取选中的面为新模型！", "success")

    # --- 会话级监听，关闭面板后继续保护悬浮字和同步高低模图层 ---
    def _install_dag_sync_callbacks(self):
        main_mod = sys.modules.get('__main__')
        if not main_mod:
            return
        old_ids = getattr(main_mod, '_ag_dag_cb_ids', [])
        for cid in old_ids:
            try:
                oma.MMessage.removeCallback(cid)
            except Exception:
                pass
        setattr(main_mod, '_ag_sync_pending', False)

        def _deferred_sync():
            setattr(main_mod, '_ag_sync_pending', False)
            Modeling.sync_poly_layers_static(silent=True)

        def _on_dag_changed(*args):
            if not getattr(main_mod, '_ag_sync_pending', False):
                setattr(main_mod, '_ag_sync_pending', True)
                try:
                    cmds.evalDeferred(_deferred_sync, lowestPriority=True)
                except Exception:
                    setattr(main_mod, '_ag_sync_pending', False)

        new_ids = []
        try:
            new_ids.append(oma.MDagMessage.addParentAddedCallback(_on_dag_changed))
            new_ids.append(oma.MDagMessage.addParentRemovedCallback(_on_dag_changed))
            if not cmds.about(batch=True):
                new_ids.append(oma.MEventMessage.addEventCallback("SelectionChanged", self._filter_label_selection))
        except RuntimeError as exc:
            cmds.warning(f"管家会话监听注册不完整。{exc}")
        setattr(main_mod, '_ag_dag_cb_ids', new_ids)

    @staticmethod
    def sync_poly_layers_static(silent=True):
        pairs = [
            ("AG_HighPoly_GRP", "AG_HighPoly_GRP1"),
            ("AG_LowPoly_GRP", "AG_LowPoly_GRP1")
        ]
        suspend = silent and cmds.undoInfo(query=True, state=True)
        if suspend:
            cmds.undoInfo(stateWithoutFlush=False)
        try:
            for grp_name, layer_name in pairs:
                if not (cmds.objExists(layer_name) and cmds.nodeType(layer_name) == "displayLayer"):
                    continue
                layer_members = set(cmds.editDisplayLayerMembers(layer_name, query=True, fullNames=True) or [])
                if not layer_members:
                    continue
                if cmds.objExists(grp_name):
                    grp_long = cmds.ls(grp_name, long=True)[0]
                    descendants = cmds.listRelatives(grp_long, allDescendents=True, type='transform', fullPath=True) or []
                    valid_members = set([grp_long] + descendants)
                else:
                    valid_members = set()
                removed_objs = [o for o in (layer_members - valid_members) if cmds.objExists(o)]
                if removed_objs:
                    try:
                        cmds.editDisplayLayerMembers("defaultLayer", removed_objs, noRecurse=True)
                    except Exception:
                        pass

            for grp_name, layer_name in pairs:
                if not (cmds.objExists(layer_name) and cmds.nodeType(layer_name) == "displayLayer"):
                    continue
                if not cmds.objExists(grp_name):
                    continue
                grp_long = cmds.ls(grp_name, long=True)[0]
                descendants = cmds.listRelatives(grp_long, allDescendents=True, type='transform', fullPath=True) or []
                valid_members = set([grp_long] + descendants)
                layer_members = set(cmds.editDisplayLayerMembers(layer_name, query=True, fullNames=True) or [])
                missing_objs = [o for o in (valid_members - layer_members) if cmds.objExists(o)]
                if missing_objs:
                    try:
                        cmds.editDisplayLayerMembers(layer_name, missing_objs, noRecurse=True)
                    except Exception:
                        pass
        finally:
            if suspend:
                cmds.undoInfo(stateWithoutFlush=True)

    @_ag_undo
    def _send_to_group(self, target_grp, target_layer, hide):
        sel = cmds.ls(selection=True, type='transform', long=True)
        if not sel:
            self.log("请先在场景中选中模型！", "error")
            return

        if not cmds.objExists(target_grp):
            cmds.group(empty=True, name=target_grp)
            self.log("已自动创建组: " + target_grp, "info")
        try:
            cmds.setAttr(target_grp + ".visibility", 1)
        except Exception:
            pass

        if not cmds.objExists(target_layer):
            cmds.createDisplayLayer(name=target_layer, empty=True)
            self.log("已自动创建显示图层: " + target_layer, "info")
        elif cmds.nodeType(target_layer) != "displayLayer":
            try:
                cmds.delete(target_layer)
                cmds.createDisplayLayer(name=target_layer, empty=True)
            except Exception:
                pass

        moved_count = 0
        target_full_path = cmds.ls(target_grp, long=True)[0]

        for obj in sel:
            if not cmds.objExists(obj):
                continue
            short_name = obj.split('|')[-1]
            if (obj.startswith(self._archive + "|") or short_name in [self.HIGH_GRP, self.LOW_GRP, self.BACKUP_GRP]
                    or short_name in self.DIVIDERS):
                continue
            try:
                cmds.setAttr(obj + ".visibility", 1)
            except Exception:
                pass
            parent = cmds.listRelatives(obj, parent=True, fullPath=True)
            if parent and parent[0] == target_full_path:
                moved_count += 1
                continue
            try:
                cmds.parent(obj, target_full_path)
                moved_count += 1
            except Exception:
                pass

        if cmds.objExists(target_layer) and cmds.nodeType(target_layer) == "displayLayer":
            try:
                cmds.setAttr(target_layer + ".visibility", 0 if hide else 1)
            except Exception:
                pass

        self._apply_semantic_color_to_group(target_grp, tint_uncolored_children=True)
        self.sort_top_pipeline_order()
        self.sync_poly_layers_static(silent=False)

        if moved_count > 0:
            state_str = "隐藏" if hide else "显示"
            self.log("已将 %d 个模型归入【%s】并同步图层【%s】(%s + 自动语义配色)。" % (moved_count, target_grp, target_layer, state_str), "success")
        else:
            self.log("未发现可移动的有效模型。", "warn")

    def send_to_high_poly(self, *args): self._send_to_group(self.HIGH_GRP, self.HIGH_LAYER, hide=True)
    def send_to_low_poly(self, *args): self._send_to_group(self.LOW_GRP, self.LOW_LAYER, hide=False)


try:
    from PySide6 import QtCore, QtGui, QtWidgets
    from shiboken6 import wrapInstance, isValid
except ImportError:
    from PySide2 import QtCore, QtGui, QtWidgets
    from shiboken2 import wrapInstance, isValid


def guardian_widget(name):
    ptr = omui.MQtUtil.findLayout(name) or omui.MQtUtil.findControl(name)
    return wrapInstance(int(ptr), QtWidgets.QWidget)


class PanelNavigation(QtCore.QObject):
    """只在管家面板内处理滚轮，避免 Maya 控件先改变参数。"""

    def __init__(self, owner):
        super().__init__(owner.qt_window)
        self.owner = owner
        self.delta = 0
        self.last_time = 0
        self.active = True
        self.pages = []
        self.tabs = guardian_widget(owner.tabs)
        self.bar = self.tabs.findChild(QtWidgets.QTabBar)
        self.log = guardian_widget(owner.report_scroll)
        if self.bar:
            self.bar.currentChanged.connect(self._page_changed)
            self.bar.setStyleSheet(self.bar.styleSheet() + """
                QTabBar::tab { min-width: 32px; min-height: 18px; padding: 1px 6px;
                    border: 0px; border-bottom: 2px solid transparent; margin-right: 1px; }
                QTabBar::tab:selected { color: #ffffff; background: #545b63;
                    border-bottom: 2px solid #91c5e5; font-weight: bold; }
            """)
        # 保留 Maya 的布局包装对象，保证滚动区域的 Python 引用有效。
        self.containers = []
        for layout, content, color in owner.pages:
            container = guardian_widget(layout)
            self.containers.append(container)
            page = container if isinstance(container, QtWidgets.QScrollArea) else container.findChild(QtWidgets.QScrollArea)
            self.pages.append(page)
            if page is None:
                raise RuntimeError("无法定位标签页滚动区域 " + layout)
            page.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
            page.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAsNeeded)
            if color:
                for widget in (page.viewport(), guardian_widget(content)):
                    pal = widget.palette()
                    pal.setColor(QtGui.QPalette.Window, QtGui.QColor(color))
                    widget.setBackgroundRole(QtGui.QPalette.Window)
                    widget.setPalette(pal)
                    widget.setAutoFillBackground(True)
        self._watch(owner.qt_window)
        cmds.scriptJob(uiDeleted=[owner.workspace_name, self.stop], runOnce=True)

    def _watch(self, root):
        root.installEventFilter(self)
        for child in root.findChildren(QtWidgets.QWidget):
            child.installEventFilter(self)

    def stop(self, *_):
        self.active = False
        self.owner = None

    def _page_changed(self, index):
        self.delta = 0
        if self.active and index == 0:
            self.owner.check_viewport_button_state()

    def reset_scroll(self, index):
        page = self.pages[index]
        if isValid(page):
            page.verticalScrollBar().setValue(0)

    def eventFilter(self, obj, event):
        if not self.active:
            return False
        kind = event.type()
        if kind == QtCore.QEvent.ChildPolished:
            child = event.child()
            if isinstance(child, QtWidgets.QWidget):
                child.installEventFilter(self)
        if kind != QtCore.QEvent.Wheel:
            return False
        if not self.owner.qt_window.isAncestorOf(obj) and obj != self.owner.qt_window:
            return False
        if self.log == obj or self.log.isAncestorOf(obj):
            return False
        # 下拉菜单打开时允许查看选项，不把滚轮传给数值控件。
        if QtWidgets.QApplication.activePopupWidget() is not None:
            return isinstance(obj, (QtWidgets.QComboBox, QtWidgets.QAbstractSpinBox, QtWidgets.QAbstractSlider))
        event.accept()
        amount = event.angleDelta().y()
        pixels = event.pixelDelta().y()
        if not amount and not pixels:
            return True
        index = cmds.tabLayout(self.owner.tabs, query=True, selectTabIndex=True) - 1
        if not 0 <= index < len(self.pages):
            return True
        page = self.pages[index]
        scrollbar = page.verticalScrollBar()
        in_page = obj == page or page.isAncestorOf(obj)
        if in_page and scrollbar.maximum() and (self.owner.page_expanded(index) or
                                                 obj == scrollbar or event.modifiers() & QtCore.Qt.ShiftModifier):
            step = pixels or round(amount * 0.5)
            scrollbar.setValue(scrollbar.value() - step)
            self.delta = 0
            return True
        now = time.monotonic()
        movement = amount or pixels * 2
        if now - self.last_time > 0.35 or movement * self.delta < 0:
            self.delta = 0
        self.last_time = now
        self.delta += movement
        if abs(self.delta) >= 120:
            target = index + (1 if self.delta < 0 else -1)
            self.delta = 0
            if 0 <= target < len(self.pages):
                cmds.tabLayout(self.owner.tabs, edit=True, selectTabIndex=target + 1)
        return True


class Outliner:
    def build_outliner_tab(self):
        # ----------------------------------------------------------
        # Tab 1: 大纲 (Outliner Master 全维管控工作台 + 变换复制粘贴)
        # ----------------------------------------------------------
        tab_basic = cmds.columnLayout(adjustableColumn=True, rowSpacing=2)

        # 区块 1: 基础变换与轴心对齐
        cmds.text(label=" [1] 基础变换与轴心对齐 (Transform & Pivot)", align="left", font="boldLabelFont")
        cmds.rowLayout(numberOfColumns=3, columnWidth3=(112, 112, 112), adjustableColumn=3)
        self.btn_history = cmds.button(label="清除历史", height=27, bgc=self.COL_DEF, command=self.fix_history)
        self.btn_freeze = cmds.button(label="冻结变换", height=27, bgc=self.COL_DEF, command=self.fix_freeze)
        self.btn_reset = cmds.button(label="重置变换", height=27, bgc=self.COL_DEF, command=self.fix_reset_trans)
        cmds.setParent('..')

        cmds.rowLayout(numberOfColumns=3, columnWidth3=(112, 112, 112), adjustableColumn=3)
        cmds.button(label="轴心居中 (Center)", height=26, bgc=self.COL_DEF, command=self.pivot_to_center)
        cmds.button(label="轴心至底部 (Bottom)", height=26, bgc=self.COL_HIGH, command=self.pivot_to_bottom)
        self.btn_pivot = cmds.button(label="轴心归零 (0,0,0)", height=26, bgc=self.COL_DEF, command=self.fix_pivot)
        cmds.setParent('..')

        cmds.rowLayout(numberOfColumns=2, columnWidth2=(170, 170), adjustableColumn=2)
        cmds.button(label="模型底部贴地 (Drop Y=0)", height=25, bgc=self.COL_DEF, command=self.drop_to_ground)
        cmds.button(label="按轴心移至世界原点", height=25, bgc=self.COL_DEF, command=self.move_to_origin)
        cmds.setParent('..')

        # 区块 2: 物体移动/旋转/大小 (TRS) 一键复制与粘贴专区
        cmds.separator(height=5, style="in")
        cmds.frameLayout(labelVisible=False, marginWidth=4, marginHeight=4, backgroundColor=(0.20, 0.23, 0.26))
        cmds.columnLayout(adjustableColumn=True, rowSpacing=3)
        cmds.rowLayout(numberOfColumns=5, columnWidth5=(88, 58, 58, 58, 72), adjustableColumn=1)
        cmds.text(label=" [2] 变换传递:", align="left", font="boldLabelFont")
        self.ui_trs_t = cmds.checkBox(label="移动", value=True)
        self.ui_trs_r = cmds.checkBox(label="旋转", value=True)
        self.ui_trs_s = cmds.checkBox(label="大小", value=True)
        self.ui_trs_ws = cmds.checkBox(label="世界空间", value=True)
        cmds.setParent('..')

        cmds.rowLayout(numberOfColumns=2, columnWidth2=(165, 165), adjustableColumn=2)
        cmds.button(label="一键复制物体变换 (Copy TRS)", height=30, bgc=self.COL_HIGH, command=self.copy_transform)
        cmds.button(label="一键粘贴变换 (Paste TRS)", height=30, bgc=self.COL_OK, command=lambda *a: self.paste_transform(mode="checked"))
        cmds.setParent('..')

        cmds.rowLayout(numberOfColumns=3, columnWidth3=(110, 110, 110), adjustableColumn=3)
        cmds.button(label="仅粘贴位置 (Pos)", height=24, bgc=self.COL_DEF, command=lambda *a: self.paste_transform(mode="pos"))
        cmds.button(label="仅粘贴旋转 (Rot)", height=24, bgc=self.COL_DEF, command=lambda *a: self.paste_transform(mode="rot"))
        cmds.button(label="仅粘贴大小 (Scale)", height=24, bgc=self.COL_DEF, command=lambda *a: self.paste_transform(mode="scale"))
        cmds.setParent('..')

        trs_label = f"已复制源物体: [{self.copied_trs['src']}]" if self.copied_trs else "变换剪贴板: 暂无 (先选源物体点复制，再选目标点粘贴)"
        self.ui_trs_status_text = cmds.text(label=trs_label, align="center", enable=False, height=15)
        cmds.setParent('..')
        cmds.setParent('..')

        # 区块 3: 大纲全维整理、一键收起全部展开组、防手滑排序
        cmds.separator(height=5, style="in")
        cmds.text(label=" [3] 大纲全维管控与一键收起 (Outliner Master)", align="left", font="boldLabelFont")
        cmds.rowLayout(numberOfColumns=2, columnWidth2=(245, 95), adjustableColumn=1)
        cmds.button(label="一键工业归类 + 黄金顺位 + 自动语义配色", height=32, bgc=self.COL_ACT, command=self.organize_outliner)
        cmds.button(label="开关分割线", height=32, bgc=self.COL_DEF, command=self.toggle_outliner_dividers)
        cmds.setParent('..')

        cmds.button(label="一键收起大纲全部展开组 (Collapse All Outliner Groups)", height=32, bgc=self.COL_OK, command=self.collapse_all_outliner)

        cmds.rowLayout(numberOfColumns=4, columnWidth4=(84, 84, 84, 84), adjustableColumn=4)
        cmds.button(label="置顶 (Top)", height=25, bgc=self.COL_DEF, command=lambda *a: self.manual_reorder("top"))
        cmds.button(label="上移 (Up)", height=25, bgc=self.COL_DEF, command=lambda *a: self.manual_reorder("up"))
        cmds.button(label="下移 (Down)", height=25, bgc=self.COL_DEF, command=lambda *a: self.manual_reorder("down"))
        cmds.button(label="置底 (Bot)", height=25, bgc=self.COL_DEF, command=lambda *a: self.manual_reorder("bottom"))
        cmds.setParent('..')

        cmds.rowLayout(numberOfColumns=3, columnWidth3=(112, 112, 112), adjustableColumn=3)
        cmds.button(label="A-Z 自然排序", height=27, bgc=(0.28, 0.42, 0.52), command=self.sort_outliner_natural)
        cmds.button(label="按颜色聚类排序", height=27, bgc=self.COL_PURP, command=self.sort_outliner_by_color)
        cmds.button(label="剥离冗余套娃组", height=27, bgc=(0.52, 0.40, 0.28), command=self.unwrap_redundant_groups)
        cmds.setParent('..')

        # 区块 4: 大纲 8 色预设与漏色雷达
        cmds.separator(height=4, style="in")
        cmds.text(label=" [4] 大纲 8 色快捷预设与漏色雷达 (Outliner Colors)", align="left", font="boldLabelFont")

        cmds.rowLayout(numberOfColumns=8, columnWidth=[(i, 42) for i in range(1, 9)], adjustableColumn=8)
        for p_name, p_rgb in self.PRESET_PALETTE:
            cmds.button(
                label=p_name,
                height=23,
                bgc=p_rgb,
                command=lambda _, rgb=p_rgb, nm=p_name: self.apply_preset_outliner_color(rgb, nm)
            )
        cmds.setParent('..')

        self.ui_hueSlider = cmds.floatSliderGrp(label="H 色相", field=True, minValue=0.0, maxValue=360.0, value=153.0, precision=1, step=1, dragCommand=self.update_color_preview, changeCommand=self.update_color_preview, cw3=[52, 42, 170])
        self.ui_satSlider = cmds.floatSliderGrp(label="S 饱和度", field=True, minValue=0.0, maxValue=1.0, value=0.5, precision=2, step=0.01, dragCommand=self.update_color_preview, changeCommand=self.update_color_preview, cw3=[52, 42, 170])
        self.ui_valSlider = cmds.floatSliderGrp(label="V 明暗度", field=True, minValue=0.0, maxValue=1.0, value=0.95, precision=2, step=0.01, dragCommand=self.update_color_preview, changeCommand=self.update_color_preview, cw3=[52, 42, 170])

        cmds.rowLayout(numberOfColumns=3, columnWidth3=(55, 145, 95), adjustableColumn=2)
        cmds.text(label="预览: ", align="right")
        cmds.canvas('ag_colorBlock_ctrl', rgbValue=(0.47, 0.95, 0.73), height=18)
        cmds.button(label="原生拾色器", command=self.open_native_color_picker, height=20, bgc=self.COL_DEF)
        cmds.setParent("..")

        cmds.rowLayout(numberOfColumns=2, columnWidth2=(166, 170), adjustableColumn=2)
        cmds.button(label="提亮所选层级旧色", command=self.brighten_outliner, height=26, bgc=self.COL_DEF)
        cmds.button(label="检查选中项隐藏原因", command=self.inspect_visibility, height=26, bgc=self.COL_DEF)
        cmds.setParent("..")

        cmds.rowLayout(numberOfColumns=3, columnWidth3=(112, 112, 112), adjustableColumn=3)
        cmds.button(label="设置大纲色", command=self.set_outliner_color, bgc=(0.15, 0.55, 0.15), height=28)
        self.btn_viewport_color = cmds.button(label="同步视口色", command=self.sync_viewport_color_toggle, bgc=(0.4, 0.4, 0.6), height=28)
        cmds.button(label="清除颜色", command=self.reset_outliner_color, bgc=(0.55, 0.15, 0.15), height=28)
        cmds.setParent('..')

        cmds.rowLayout(numberOfColumns=3, columnWidth3=(112, 112, 112), adjustableColumn=3)
        cmds.button(label="揪出未上色项", height=25, bgc=self.COL_WARN, command=self.select_uncolored_outliner_nodes)
        cmds.button(label="选中同大纲色", height=25, bgc=self.COL_DEF, command=self.select_same_outliner_color)
        cmds.button(label="恢复管线组默认色", height=25, bgc=self.COL_DEF, command=self.reapply_pipeline_semantic_colors)
        cmds.setParent('..')

        # 区块 5: 批量重命名
        cmds.separator(height=4, style="in")
        cmds.text(label=" [5] 批量重命名引擎 (Batch Renamer)", align="left", font="boldLabelFont")
        cmds.rowLayout(numberOfColumns=2, columnWidth2=(170, 170), adjustableColumn=1)
        self.ui_rename_A = cmds.textField(placeholderText="新名称 / 前缀 / 查找词", height=24)
        self.ui_rename_B = cmds.textField(placeholderText="后缀 / 替换词 (可留空)", height=24)
        cmds.setParent('..')
        cmds.rowLayout(numberOfColumns=4, columnWidth4=(84, 84, 84, 84), adjustableColumn=4)
        cmds.button(label="序列命名_01", height=24, bgc=self.COL_DEF, command=lambda *a: self.batch_rename("seq"))
        cmds.button(label="加前缀", height=24, bgc=self.COL_DEF, command=lambda *a: self.batch_rename("prefix"))
        cmds.button(label="加后缀", height=24, bgc=self.COL_DEF, command=lambda *a: self.batch_rename("suffix"))
        cmds.button(label="查找替换", height=24, bgc=self.COL_DEF, command=lambda *a: self.batch_rename("replace"))
        cmds.setParent('..')
        cmds.setParent('..')

        return tab_basic

    # ==========================================================
    # === 物体移动/旋转/大小 (TRS) 复制与多模式粘贴 ===
    # ==========================================================
    def copy_transform(self, *args):
        """一键复制选中物体的移动(Translate)、旋转(Rotate)、大小(Scale)信息"""
        sel = cmds.ls(selection=True, type='transform', long=True)
        if not sel:
            self.log("请先选择一个要复制变换信息的源物体！", "error")
            return

        src = sel[0]
        short_name = src.split('|')[-1]
        try:
            ws_piv = cmds.xform(src, query=True, worldSpace=True, rotatePivot=True)
            ws_t_raw = cmds.xform(src, query=True, worldSpace=True, translation=True)
            ws_r = cmds.xform(src, query=True, worldSpace=True, rotation=True)
            ws_s = cmds.xform(src, query=True, worldSpace=True, scale=True)

            os_t = list(cmds.getAttr(src + ".translate")[0])
            os_r = list(cmds.getAttr(src + ".rotate")[0])
            os_s = list(cmds.getAttr(src + ".scale")[0])

            self.copied_trs = {
                "src": short_name,
                "ws_piv": ws_piv,
                "ws_t": ws_t_raw,
                "ws_r": ws_r,
                "ws_s": ws_s,
                "os_t": os_t,
                "os_r": os_r,
                "os_s": os_s
            }
            main_mod = sys.modules.get('__main__')
            if main_mod:
                setattr(main_mod, '_ag_copied_trs', self.copied_trs)

            if hasattr(self, 'ui_trs_status_text') and cmds.text(self.ui_trs_status_text, exists=True):
                cmds.text(
                    self.ui_trs_status_text,
                    edit=True,
                    label=f"已复制: [{short_name}] T:{[round(x,1) for x in os_t]} R:{[round(x,1) for x in os_r]} S:{[round(x,2) for x in os_s]}"
                )
            self.log(f"已复制 [{short_name}] 的移动/旋转/大小信息。", "success")
        except Exception as e:
            self.log(f"复制变换失败: {e}", "error")

    @_ag_undo
    def paste_transform(self, mode="checked"):
        """将已复制的移动/旋转/大小信息一键粘贴给选中的一个或多个目标物体"""
        if not self.copied_trs:
            self.log("变换剪贴板为空！请先选中源物体点击【一键复制物体变换】。", "error")
            return

        sel = cmds.ls(selection=True, type='transform', long=True)
        if not sel:
            self.log("请先选中一个或多个要粘贴变换的目标物体！", "error")
            return

        if mode == "pos":
            do_t, do_r, do_s = True, False, False
        elif mode == "rot":
            do_t, do_r, do_s = False, True, False
        elif mode == "scale":
            do_t, do_r, do_s = False, False, True
        else:
            do_t = cmds.checkBox(self.ui_trs_t, query=True, value=True)
            do_r = cmds.checkBox(self.ui_trs_r, query=True, value=True)
            do_s = cmds.checkBox(self.ui_trs_s, query=True, value=True)

        use_ws = cmds.checkBox(self.ui_trs_ws, query=True, value=True)

        if not (do_t or do_r or do_s):
            self.log("请至少勾选【移动 / 旋转 / 大小】中的一项！", "warn")
            return

        pasted_count = 0
        for obj in sel:
            if not cmds.objExists(obj) or obj.split('|')[-1] in self.DIVIDERS:
                continue
            try:
                if use_ws:
                    if do_t:
                        tx, ty, tz = self.copied_trs["ws_piv"]
                        cmds.move(tx, ty, tz, obj, rotatePivotRelative=True, worldSpace=True)
                    if do_r:
                        rx, ry, rz = self.copied_trs["ws_r"]
                        cmds.xform(obj, worldSpace=True, rotation=(rx, ry, rz))
                    if do_s:
                        sx, sy, sz = self.copied_trs["ws_s"]
                        cmds.xform(obj, worldSpace=True, scale=(sx, sy, sz))
                else:
                    if do_t:
                        tx, ty, tz = self.copied_trs["os_t"]
                        for attr, val in zip((".tx", ".ty", ".tz"), (tx, ty, tz)):
                            if cmds.getAttr(obj + attr, settable=True):
                                cmds.setAttr(obj + attr, val)
                    if do_r:
                        rx, ry, rz = self.copied_trs["os_r"]
                        for attr, val in zip((".rx", ".ry", ".rz"), (rx, ry, rz)):
                            if cmds.getAttr(obj + attr, settable=True):
                                cmds.setAttr(obj + attr, val)
                    if do_s:
                        sx, sy, sz = self.copied_trs["os_s"]
                        for attr, val in zip((".sx", ".sy", ".sz"), (sx, sy, sz)):
                            if cmds.getAttr(obj + attr, settable=True):
                                cmds.setAttr(obj + attr, val)
                pasted_count += 1
            except Exception as e:
                self.log(f"粘贴变换至 {obj.split('|')[-1]} 失败: {e}", "warn")

        mode_str = "世界空间" if use_ws else "局部通道盒"
        parts = [p for p, b in (("移动", do_t), ("旋转", do_r), ("大小", do_s)) if b]
        self.log(f"已将 [{self.copied_trs['src']}] 的 {'/'.join(parts)} ({mode_str}) 粘贴至 {pasted_count} 个物体。", "success")

    # ==========================================================
    # === 一键收起大纲全部展开组 (三重折叠引擎) ===
    # ==========================================================
    def _get_all_outliner_editors(self):
        """精准获取当前 Maya 中所有 outlinerEditor 编辑器实例"""
        editors = set()
        for pan in (cmds.getPanel(type='outlinerPanel') or []):
            try:
                ed = cmds.outlinerPanel(pan, query=True, outlinerEditor=True)
                if ed and cmds.outlinerEditor(ed, exists=True):
                    editors.add(ed)
            except Exception:
                pass
        for ed in (cmds.lsUI(editors=True) or []):
            try:
                if cmds.outlinerEditor(ed, exists=True):
                    editors.add(ed)
            except Exception:
                pass
        return list(editors)

    def collapse_all_outliner(self, *args):
        """三重机制彻底收起大纲中所有展开的组层级"""
        outliners = self._get_all_outliner_editors()
        if not outliners:
            self.log("当前未找到打开的大纲视图 (Outliner) 面板！", "warn")
            return

        original_selection = cmds.ls(selection=True, long=True) or []
        undo_enabled = cmds.undoInfo(query=True, state=True)
        temp_conn = None
        try:
            if undo_enabled:
                cmds.undoInfo(stateWithoutFlush=False)
            cmds.select(clear=True)
            temp_conn = cmds.selectionConnection()

            for ed in outliners:
                try:
                    orig_conn = cmds.outlinerEditor(ed, query=True, mainListConnection=True) or "worldList"
                    dag_only = cmds.outlinerEditor(ed, query=True, showDagOnly=True)

                    cmds.outlinerEditor(ed, edit=True, mainListConnection=temp_conn)
                    cmds.refresh(force=True)

                    cmds.outlinerEditor(ed, edit=True, mainListConnection=orig_conn)
                    cmds.outlinerEditor(ed, edit=True, showDagOnly=not dag_only)
                    cmds.outlinerEditor(ed, edit=True, showDagOnly=dag_only)
                    cmds.outlinerEditor(ed, edit=True, expandAllAttributes=False, expandAllItems=False)
                    cmds.refresh(force=True)
                except Exception:
                    pass
        finally:
            try:
                if temp_conn and cmds.selectionConnection(temp_conn, exists=True):
                    cmds.deleteUI(temp_conn)
            finally:
                try:
                    if original_selection:
                        cmds.select(original_selection, replace=True)
                finally:
                    if undo_enabled:
                        cmds.undoInfo(stateWithoutFlush=True)

        self.log("已一键收起大纲视图中所有展开的组层级！", "success")

    # ==========================================================
    # === Tab 1: 轴心对齐 / 贴地 / 批量重命名 / 大纲全维管控 ===
    # ==========================================================
    @_ag_undo
    def pivot_to_center(self, *args):
        sel = cmds.ls(selection=True, type='transform', long=True)
        if not sel:
            self.log("请先选择模型或组！", "error")
            return
        for obj in sel:
            cmds.xform(obj, centerPivots=True)
        self.log(f"已将 {len(sel)} 个对象的轴心居中。", "success")

    @_ag_undo
    def pivot_to_bottom(self, *args):
        sel = cmds.ls(selection=True, type='transform', long=True)
        if not sel:
            self.log("请先选择模型或组！", "error")
            return
        for obj in sel:
            bbox = cmds.exactWorldBoundingBox(obj)
            bottom_center = ((bbox[0] + bbox[3]) * 0.5, bbox[1], (bbox[2] + bbox[5]) * 0.5)
            cmds.xform(obj, worldSpace=True, pivots=bottom_center)
        self.log(f"已将 {len(sel)} 个对象的轴心移至【底部中心】。", "success")

    @_ag_undo
    def drop_to_ground(self, *args):
        sel = cmds.ls(selection=True, type='transform', long=True)
        if not sel:
            self.log("请先选择需要贴地的模型！", "error")
            return
        for obj in sel:
            bbox = cmds.exactWorldBoundingBox(obj)
            min_y = bbox[1]
            if abs(min_y) > 1e-6:
                cmds.move(0, -min_y, 0, obj, relative=True, worldSpace=True)
        self.log(f"已将 {len(sel)} 个对象的底部精准贴合至地面 (Y=0)。", "success")

    @_ag_undo
    def move_to_origin(self, *args):
        sel = cmds.ls(selection=True, type='transform', long=True)
        if not sel:
            self.log("请先选择需要移至原点的模型！", "error")
            return
        for obj in sel:
            cmds.move(0, 0, 0, obj, rotatePivotRelative=True, worldSpace=True)
        self.log(f"已按轴心将 {len(sel)} 个对象移至世界原点 (0,0,0)。", "success")

    @_ag_undo
    def batch_rename(self, mode):
        sel = cmds.ls(selection=True, long=True)
        if not sel:
            self.log("请先选中需要重命名的对象！", "error")
            return
        str_a = cmds.textField(self.ui_rename_A, query=True, text=True).strip()
        str_b = cmds.textField(self.ui_rename_B, query=True, text=True).strip()

        sel_sorted = sorted(sel, key=lambda x: x.count('|'), reverse=True)
        count = 0
        for idx, obj in enumerate(sel_sorted, start=1):
            if not cmds.objExists(obj):
                continue
            short = obj.split('|')[-1]
            if short in self.DIVIDERS:
                continue
            new_name = short
            if mode == "seq":
                base = str_a if str_a else "Asset"
                seq_num = len(sel_sorted) - idx + 1
                new_name = f"{base}_{seq_num:02d}{str_b}"
            elif mode == "prefix" and str_a:
                new_name = f"{str_a}{short}"
            elif mode == "suffix":
                suf = str_b if str_b else str_a
                if suf:
                    new_name = f"{short}{suf}"
            elif mode == "replace" and str_a:
                new_name = short.replace(str_a, str_b)

            if new_name != short:
                try:
                    cmds.rename(obj, new_name)
                    count += 1
                except Exception:
                    pass
        if count > 0:
            self.log(f"批量重命名完成，共修改 {count} 个对象。", "success")
        else:
            self.log("未执行重命名，请检查输入框内容。", "warn")

    # ----------------------------------------------------------
    # === 大纲顶层黄金顺位 / 分割线 / 自动语义配色 ===
    # ----------------------------------------------------------
    @staticmethod
    def _readable_rgb(rgb):
        channels = tuple(min(1.0, max(0.0, float(value))) for value in rgb)
        brightness = sum(value * weight for value, weight in zip(channels, (0.213, 0.715, 0.072)))
        if brightness >= 0.62:
            return channels
        blend = (0.62 - brightness) / (1.0 - brightness)
        return tuple(value + (1.0 - value) * blend for value in channels)

    def _set_node_outliner_rgb(self, node, rgb):
        try:
            if cmds.objExists(node) and self.has_outliner_color(node):
                for suffix, value in zip("RGB", self._readable_rgb(rgb)):
                    cmds.setAttr(f"{node}.outlinerColor{suffix}", value)
                cmds.setAttr(f"{node}.useOutlinerColor", 1)
                return True
        except RuntimeError as exc:
            self.log(f"无法设置大纲颜色 {node}。{exc}", "warn")
        return False

    @_ag_undo
    def brighten_outliner(self, *args):
        roots = cmds.ls(selection=True, transforms=True, long=True) or []
        if not roots:
            self.log("请选中要提亮的对象或父组。", "warn")
            return
        changed = 0
        for node in self._collect_hierarchy_transforms(roots):
            if self.has_outliner_color(node) and cmds.getAttr(node + ".useOutlinerColor"):
                current = tuple(cmds.getAttr(node + ".outlinerColor" + suffix) for suffix in "RGB")
                if any(abs(old - new) > 1e-5 for old, new in zip(current, self._readable_rgb(current))):
                    changed += int(self._set_node_outliner_rgb(node, current))
        self.log(f"已提亮 {changed} 个节点，未改变显示或隐藏状态。", "info")

    def inspect_visibility(self, *args):
        selected = cmds.ls(selection=True, objectsOnly=True, long=True) or []
        if not selected:
            self.log("请在大纲选中需要检查的节点。", "warn")
            return
        for node in dict.fromkeys(selected):
            reasons = []
            current = node
            while current:
                if cmds.objExists(current + ".visibility") and not cmds.getAttr(current + ".visibility"):
                    reasons.append(f"{current} 已隐藏")
                if cmds.objExists(current + ".overrideEnabled") and cmds.getAttr(current + ".overrideEnabled"):
                    if not cmds.getAttr(current + ".overrideVisibility"):
                        reasons.append(f"{current} 的显示覆盖已隐藏")
                override = current + ".drawOverride"
                layers = cmds.listConnections(override, type="displayLayer") if cmds.objExists(override) else []
                for layer in layers or []:
                    if not cmds.getAttr(layer + ".visibility"):
                        reasons.append(f"显示层 {layer} 已隐藏")
                current = current.rpartition("|")[0]
            if reasons:
                self.log(f"{node} 受以下设置影响，" + "，".join(dict.fromkeys(reasons)), "warn")
            else:
                self.log(f"{node} 的节点、父级和显示层未见隐藏设置。", "info")

    def _apply_semantic_color_to_group(self, grp_name, tint_uncolored_children=True):
        if not cmds.objExists(grp_name):
            return
        short_name = grp_name.split('|')[-1]
        if short_name not in self.SEMANTIC_COLORS:
            return
        base_rgb = self.SEMANTIC_COLORS[short_name]
        grp_long = cmds.ls(grp_name, long=True)[0]
        self._set_node_outliner_rgb(grp_long, base_rgb)

        if tint_uncolored_children and short_name not in self.DIVIDERS:
            child_rgb = base_rgb
            children = cmds.listRelatives(grp_long, allDescendents=True, type='transform', fullPath=True) or []
            for ch in children:
                if self.has_outliner_color(ch) and not cmds.getAttr(ch + ".useOutlinerColor"):
                    self._set_node_outliner_rgb(ch, child_rgb)

    @_ag_undo
    def reapply_pipeline_semantic_colors(self, *args):
        count = 0
        for grp_name in self.SEMANTIC_COLORS:
            if cmds.objExists(grp_name):
                self._apply_semantic_color_to_group(grp_name, tint_uncolored_children=True)
                count += 1
        if count > 0:
            self.log(f"已刷新 {count} 个管线大组与分割线的标准语义配色。", "success")
        else:
            self.log("当前场景尚未创建标准管线组。", "info")

    def _ensure_outliner_dividers(self):
        for div_name in self.DIVIDERS:
            if not cmds.objExists(div_name):
                div_node = cmds.group(empty=True, name=div_name)
                for attr in ("tx", "ty", "tz", "rx", "ry", "rz", "sx", "sy", "sz", "v"):
                    try:
                        cmds.setAttr(f"{div_node}.{attr}", lock=True, keyable=False, channelBox=False)
                    except Exception:
                        pass
            self._apply_semantic_color_to_group(div_name, tint_uncolored_children=False)

    @_ag_undo
    def toggle_outliner_dividers(self, *args):
        existing = [d for d in self.DIVIDERS if cmds.objExists(d)]
        if existing:
            for d in existing:
                try:
                    cmds.lockNode(d, lock=False)
                    cmds.delete(d)
                except Exception:
                    pass
            self.log("已移除大纲顶层视觉分割线。", "info")
        else:
            self._ensure_outliner_dividers()
            self.sort_top_pipeline_order()
            self.log("已生成大纲视觉分割线并按黄金顺位对齐！", "success")

    def sort_top_pipeline_order(self):
        assemblies = cmds.ls(assemblies=True, long=True) or []
        default_cams = {'|persp', '|top', '|front', '|side', 'persp', 'top', 'front', 'side'}
        user_assemblies = [a for a in assemblies if a not in default_cams]
        if not user_assemblies:
            return

        short_to_long = {a.split('|')[-1]: a for a in user_assemblies}
        ordered_targets = []

        pre_archive_keys = [
            self.DIV_WORK, self.LOW_GRP, self.HIGH_GRP, "GEO_GRP",
            self.DIV_STAGE, "RIG_GRP", "CURVE_GRP", "LIGHT_GRP", "CAM_GRP", self.REF_GRP, self.TOON_GRP
        ]
        for k in pre_archive_keys:
            if k in short_to_long:
                ordered_targets.append(short_to_long.pop(k))

        archive_keys = [self.DIV_ARCH, self.BACKUP_GRP, "EXTRA_GRP"]
        custom_roots = [v for k, v in short_to_long.items() if k not in archive_keys]
        custom_roots.sort(key=self._natural_sort_key)
        ordered_targets.extend(custom_roots)

        for k in archive_keys:
            if k in short_to_long:
                ordered_targets.append(short_to_long.pop(k))

        for node in ordered_targets:
            if cmds.objExists(node):
                try:
                    cmds.reorder(node, back=True)
                except Exception:
                    pass

    @_ag_undo
    def organize_outliner(self, *args):
        sel = cmds.ls(selection=True, long=True)
        if not sel:
            sel = cmds.ls(assemblies=True, long=True)

        default_cams = {'|persp', '|top', '|front', '|side', 'persp', 'top', 'front', 'side'}
        protected_grps = set(self.GOLDEN_ORDER) | {self.LABEL_ROOT}
        valid_nodes = [
            x for x in sel
            if x not in default_cams
            and x.split('|')[-1] not in protected_grps
            and not x.startswith("|" + self.BACKUP_GRP + "|")
            and cmds.objExists(x)
            and cmds.nodeType(x) in ('transform', 'joint')
        ]

        moved_count = 0
        self._ensure_outliner_dividers()

        for obj in valid_nodes:
            if not cmds.objExists(obj):
                continue
            shapes = cmds.listRelatives(obj, shapes=True, fullPath=True) or []
            target_grp = "EXTRA_GRP"

            if shapes:
                stype = cmds.nodeType(shapes[0])
                if stype == "mesh": target_grp = "GEO_GRP"
                elif stype == "nurbsCurve": target_grp = "CURVE_GRP"
                elif stype in ["locator", "ikHandle"]: target_grp = "RIG_GRP"
                elif stype == "camera": target_grp = "CAM_GRP"
                elif stype == "imagePlane": target_grp = self.REF_GRP
                elif "Light" in stype or "light" in stype: target_grp = "LIGHT_GRP"
            else:
                if cmds.nodeType(obj) == 'joint':
                    target_grp = "RIG_GRP"
                else:
                    children = cmds.listRelatives(obj, children=True)
                    if children:
                        continue
                    target_grp = "EXTRA_GRP"

            if not cmds.objExists(target_grp):
                cmds.group(empty=True, name=target_grp)

            target_full = cmds.ls(target_grp, long=True)[0]
            parent = cmds.listRelatives(obj, parent=True, fullPath=True)
            if parent and parent[0] == target_full:
                continue
            if obj == target_full:
                continue

            try:
                cmds.parent(obj, target_full)
                moved_count += 1
            except Exception:
                pass

        for grp_name in self.SEMANTIC_COLORS:
            if cmds.objExists(grp_name):
                self._apply_semantic_color_to_group(grp_name, tint_uncolored_children=True)

        self.sort_top_pipeline_order()
        self.log(f"大纲全维整理完毕：归类 {moved_count} 个对象，已对齐黄金顺位并赋予语义配色！", "success")

    # ----------------------------------------------------------
    # === 防手滑手动调序 / 自然排序 / 颜色聚类 / 去套娃 ===
    # ----------------------------------------------------------
    def _get_sibling_list(self, node_long):
        parents = cmds.listRelatives(node_long, parent=True, fullPath=True)
        if parents:
            return cmds.listRelatives(parents[0], children=True, type='transform', fullPath=True) or []
        return cmds.ls(assemblies=True, long=True) or []

    @_ag_undo
    def manual_reorder(self, direction):
        sel = cmds.ls(selection=True, long=True)
        if not sel:
            self.log("请先在大纲中选中需要调整顺序的节点！", "error")
            return

        parent_map = {}
        for node in sel:
            if not cmds.objExists(node):
                continue
            p = (cmds.listRelatives(node, parent=True, fullPath=True) or ["__WORLD__"])[0]
            parent_map.setdefault(p, []).append(node)

        for p, nodes in parent_map.items():
            siblings = self._get_sibling_list(nodes[0])
            nodes_sorted = sorted(nodes, key=lambda x: siblings.index(x) if x in siblings else 99999)

            if direction == "top":
                for n in reversed(nodes_sorted):
                    cmds.reorder(n, front=True)
                    if p == "__WORLD__":
                        cmds.reorder(n, relative=4)
            elif direction == "bottom":
                for n in nodes_sorted:
                    cmds.reorder(n, back=True)
            elif direction == "up":
                for n in nodes_sorted:
                    cur_sibs = self._get_sibling_list(n)
                    idx = cur_sibs.index(n) if n in cur_sibs else 0
                    min_idx = 4 if p == "__WORLD__" else 0
                    if idx > min_idx:
                        cmds.reorder(n, relative=-1)
            elif direction == "down":
                for n in reversed(nodes_sorted):
                    cmds.reorder(n, relative=1)

        cmds.select(sel, replace=True)

    @staticmethod
    def _natural_sort_key(node_path):
        short = node_path.split('|')[-1]
        return [int(t) if t.isdigit() else t.lower() for t in re.split(r'(\d+)', short)]

    def _get_sorting_containers(self):
        sel = cmds.ls(selection=True, type='transform', long=True) or []
        if not sel:
            return ["__WORLD__"]
        containers = []
        for s in sel:
            children = cmds.listRelatives(s, children=True, type='transform', fullPath=True) or []
            if children:
                containers.append(s)
            else:
                p = (cmds.listRelatives(s, parent=True, fullPath=True) or ["__WORLD__"])[0]
                if p not in containers:
                    containers.append(p)
        return containers

    @_ag_undo
    def sort_outliner_natural(self, *args):
        containers = self._get_sorting_containers()
        sorted_groups = 0
        for cont in containers:
            if cont == "__WORLD__":
                self.sort_top_pipeline_order()
                sorted_groups += 1
            elif cmds.objExists(cont):
                children = cmds.listRelatives(cont, children=True, type='transform', fullPath=True) or []
                if len(children) > 1:
                    children.sort(key=self._natural_sort_key)
                    for ch in children:
                        cmds.reorder(ch, back=True)
                    sorted_groups += 1
        self.log(f"已完成 {sorted_groups} 个层级的 A-Z 自然数排序。", "success")

    def _color_cluster_sort_key(self, node_path):
        if self.has_outliner_color(node_path) and cmds.getAttr(f"{node_path}.useOutlinerColor") == 1:
            r = cmds.getAttr(f"{node_path}.outlinerColorR")
            g = cmds.getAttr(f"{node_path}.outlinerColorG")
            b = cmds.getAttr(f"{node_path}.outlinerColorB")
            h, s, v = colorsys.rgb_to_hsv(r, g, b)
            return (0, round(h, 2), -round(v, 2), self._natural_sort_key(node_path))
        return (1, 0.0, 0.0, self._natural_sort_key(node_path))

    @_ag_undo
    def sort_outliner_by_color(self, *args):
        containers = self._get_sorting_containers()
        default_cams = {'|persp', '|top', '|front', '|side', 'persp', 'top', 'front', 'side'}
        for cont in containers:
            if cont == "__WORLD__":
                children = [
                    a for a in (cmds.ls(assemblies=True, long=True) or [])
                    if a not in default_cams and a.split('|')[-1] not in self.DIVIDERS
                ]
            else:
                children = cmds.listRelatives(cont, children=True, type='transform', fullPath=True) or []
            if len(children) > 1:
                children.sort(key=self._color_cluster_sort_key)
                for ch in children:
                    if cmds.objExists(ch):
                        cmds.reorder(ch, back=True)
        self.log("已完成【按大纲颜色聚类排序】：有色节点同色相邻在前，未上色节点在后。", "success")

    @_ag_undo
    def unwrap_redundant_groups(self, *args):
        sel = cmds.ls(selection=True, type='transform', long=True)
        protected = set(self.GOLDEN_ORDER) | {'persp', 'top', 'front', 'side', self.LABEL_ROOT}
        unwrapped_count = 0

        for _ in range(15):
            changed = False
            candidates = (
                cmds.ls(sel, dag=True, type='transform', long=True)
                if sel else cmds.ls(type='transform', long=True)
            ) or []
            candidates.sort(key=lambda x: x.count('|'), reverse=True)
            for node in candidates:
                if not cmds.objExists(node):
                    continue
                short = node.split('|')[-1]
                if node.startswith("|" + self.BACKUP_GRP + "|") or short in protected or cmds.nodeType(node) != 'transform':
                    continue
                shapes = cmds.listRelatives(node, shapes=True, fullPath=True) or []
                if shapes:
                    continue
                children = cmds.listRelatives(node, children=True, fullPath=True) or []
                if len(children) == 1:
                    parent = cmds.listRelatives(node, parent=True, fullPath=True)
                    try:
                        if parent:
                            cmds.parent(children[0], parent[0])
                        else:
                            cmds.parent(children[0], world=True)
                        cmds.delete(node)
                        unwrapped_count += 1
                        changed = True
                    except Exception:
                        pass
            if not changed:
                break

        if unwrapped_count > 0:
            self.log(f"成功剥离 {unwrapped_count} 层冗余套娃空壳组！", "success")
        else:
            self.log("未发现需要剥离的单子物体冗余套娃组。", "info")

    # ----------------------------------------------------------
    # === 8 色快捷预设色板 & 漏色雷达 ===
    # ----------------------------------------------------------
    @_ag_undo
    def apply_preset_outliner_color(self, rgb, preset_name=""):
        h, s, v = colorsys.rgb_to_hsv(rgb[0], rgb[1], rgb[2])
        cmds.floatSliderGrp(self.ui_hueSlider, edit=True, value=h * 360.0)
        cmds.floatSliderGrp(self.ui_satSlider, edit=True, value=s)
        cmds.floatSliderGrp(self.ui_valSlider, edit=True, value=v)
        self.update_color_preview()

        sel = cmds.ls(selection=True, long=True, transforms=True)
        if sel:
            self._paint_hierarchies(sel, rgb, preset_name or "预设色")
            self.check_viewport_button_state()
        else:
            self.log(f"已切换调色板为【{preset_name}】，选中物体后点击可立即上色。", "info")

    def select_uncolored_outliner_nodes(self, *args):
        default_cams = {'|persp', '|top', '|front', '|side', 'persp', 'top', 'front', 'side'}
        all_xforms = cmds.ls(type='transform', long=True) or []
        uncolored = []
        for x in all_xforms:
            short = x.split('|')[-1]
            if x in default_cams or short in self.DIVIDERS:
                continue
            if self.has_outliner_color(x) and cmds.getAttr(f"{x}.useOutlinerColor") == 0:
                uncolored.append(x)

        if uncolored:
            cmds.select(uncolored, replace=True)
            self._save_last_issues(uncolored)
            self.log(f"雷达扫描完成：已选中 {len(uncolored)} 个尚未设置大纲颜色的节点。", "warn")
        else:
            self.log("太棒了！场景内所有大纲节点均已分配大纲颜色。", "success")

    def select_same_outliner_color(self, *args):
        sel = cmds.ls(selection=True, type='transform', long=True)
        if not sel:
            self.log("请先选择一个已上色的大纲节点作为颜色样本！", "error")
            return
        sample = sel[0]
        if not (self.has_outliner_color(sample) and cmds.getAttr(f"{sample}.useOutlinerColor") == 1):
            self.log("当前选中的节点尚未开启大纲颜色，请先为其上色或使用[揪出未上色项]。", "warn")
            return

        sr = cmds.getAttr(f"{sample}.outlinerColorR")
        sg = cmds.getAttr(f"{sample}.outlinerColorG")
        sb = cmds.getAttr(f"{sample}.outlinerColorB")

        matched = []
        for x in (cmds.ls(type='transform', long=True) or []):
            if self.has_outliner_color(x) and cmds.getAttr(f"{x}.useOutlinerColor") == 1:
                r = cmds.getAttr(f"{x}.outlinerColorR")
                g = cmds.getAttr(f"{x}.outlinerColorG")
                b = cmds.getAttr(f"{x}.outlinerColorB")
                if math.sqrt((r - sr) ** 2 + (g - sg) ** 2 + (b - sb) ** 2) < 0.15:
                    matched.append(x)

        if matched:
            cmds.select(matched, replace=True)
            self.log(f"已选中共用相近大纲色的 {len(matched)} 个大纲节点。", "success")

    # =======================================================
    # === 大纲层级颜色与视口线框色系统 (Shape 级无冲突渲染) ===
    # =======================================================
    def has_outliner_color(self, node):
        return cmds.attributeQuery("useOutlinerColor", node=node, exists=True)

    def _is_override_writable(self, node):
        if not cmds.objExists(node) or not cmds.attributeQuery("overrideEnabled", node=node, exists=True):
            return False
        try:
            if cmds.listConnections(node + ".drawOverride", source=True, destination=False):
                return False
            if cmds.listConnections(node + ".overrideEnabled", source=True, destination=False):
                return False
            return bool(cmds.getAttr(node + ".overrideEnabled", settable=True))
        except Exception:
            return False

    def _free_shape_from_display_layer(self, shape_node):
        try:
            layer_conns = cmds.listConnections(shape_node + ".drawOverride", source=True, destination=False, type="displayLayer") or []
            if layer_conns and "defaultLayer" not in layer_conns:
                cmds.editDisplayLayerMembers("defaultLayer", shape_node, noRecurse=True)
        except Exception:
            pass

    def _get_colorable_targets_for_transform(self, xform):
        shapes = cmds.listRelatives(xform, shapes=True, noIntermediate=True, fullPath=True) or []
        if shapes:
            return shapes
        child_xforms = cmds.listRelatives(xform, children=True, type="transform", fullPath=True) or []
        if not child_xforms and self._is_override_writable(xform):
            return [xform]
        return []

    def _paint_hierarchies(self, roots, rgb, label):
        targets = self._collect_hierarchy_transforms(roots)
        count = sum(self._set_node_outliner_rgb(node, rgb) for node in targets)
        self.log(f"已为 {count}/{len(targets)} 个节点设置{label}，父子使用同色。",
                 "success" if count == len(targets) else "warn")

    def get_current_rgb(self):
        try:
            h = cmds.floatSliderGrp(self.ui_hueSlider, query=True, value=True) / 360.0
            s = cmds.floatSliderGrp(self.ui_satSlider, query=True, value=True)
            v = cmds.floatSliderGrp(self.ui_valSlider, query=True, value=True)
            return list(colorsys.hsv_to_rgb(h, s, v))
        except Exception:
            return [0.47, 0.95, 0.73]

    def update_color_preview(self, *args):
        if cmds.canvas('ag_colorBlock_ctrl', exists=True):
            rgb = self._readable_rgb(self.get_current_rgb())
            cmds.canvas('ag_colorBlock_ctrl', edit=True, rgbValue=rgb)

    def open_native_color_picker(self, *args):
        current_rgb = self.get_current_rgb()
        cmds.colorEditor(rgbValue=current_rgb)
        if cmds.colorEditor(query=True, result=True):
            new_rgb = cmds.colorEditor(query=True, rgbValue=True)
            h, s, v = colorsys.rgb_to_hsv(new_rgb[0], new_rgb[1], new_rgb[2])
            cmds.floatSliderGrp(self.ui_hueSlider, edit=True, value=h * 360.0)
            cmds.floatSliderGrp(self.ui_satSlider, edit=True, value=s)
            cmds.floatSliderGrp(self.ui_valSlider, edit=True, value=v)
            self.update_color_preview()

    @_ag_undo
    def set_outliner_color(self, *args):
        rgb = self.get_current_rgb()
        sel = cmds.ls(selection=True, transforms=True, long=True)
        if not sel:
            self.log("请先选中需要上色的大纲对象或组！", "error")
            return
        self._paint_hierarchies(sel, rgb, "大纲色")
        self.check_viewport_button_state()

    def _collect_hierarchy_transforms(self, sel):
        all_xforms = []
        seen = set()
        for obj in sel:
            targets = [obj] + (cmds.listRelatives(obj, allDescendents=True, type="transform", fullPath=True) or [])
            for t in targets:
                if t not in seen and cmds.objExists(t):
                    seen.add(t)
                    all_xforms.append(t)
        return all_xforms

    def _is_selection_viewport_color_enabled(self, sel):
        all_xforms = self._collect_hierarchy_transforms(sel)
        if not all_xforms:
            return False
        checked_any = False
        for xform in all_xforms:
            targets = self._get_colorable_targets_for_transform(xform)
            for tgt in targets:
                if cmds.attributeQuery("overrideEnabled", node=tgt, exists=True) and cmds.attributeQuery("overrideRGBColors", node=tgt, exists=True):
                    checked_any = True
                    if not (cmds.getAttr(tgt + ".overrideEnabled") and cmds.getAttr(tgt + ".overrideRGBColors")):
                        return False
        return checked_any

    @_ag_undo
    def sync_viewport_color_toggle(self, *args):
        sel = cmds.ls(selection=True, long=True)
        if not sel:
            self.log("请先选中对象或组！", "error")
            return

        all_xforms = self._collect_hierarchy_transforms(sel)
        should_enable = not self._is_selection_viewport_color_enabled(sel)

        if should_enable:
            has_any_outliner_col = any(
                self.has_outliner_color(x) and cmds.getAttr(x + ".useOutlinerColor") == 1
                for x in all_xforms
            )
            if not has_any_outliner_col:
                rgb = self.get_current_rgb()
                self._paint_hierarchies(sel, rgb, "大纲色")

            colored_count = 0
            for xform in all_xforms:
                if not (self.has_outliner_color(xform) and cmds.getAttr(xform + ".useOutlinerColor") == 1):
                    continue
                r = cmds.getAttr(xform + ".outlinerColorR")
                g = cmds.getAttr(xform + ".outlinerColorG")
                b = cmds.getAttr(xform + ".outlinerColorB")

                shapes = cmds.listRelatives(xform, shapes=True, noIntermediate=True, fullPath=True) or []
                if shapes and self._is_override_writable(xform):
                    try:
                        cmds.setAttr(xform + ".overrideRGBColors", 0)
                        cmds.setAttr(xform + ".overrideEnabled", 0)
                    except Exception:
                        pass

                targets = self._get_colorable_targets_for_transform(xform)
                for tgt in targets:
                    if tgt in shapes:
                        self._free_shape_from_display_layer(tgt)
                    if self._is_override_writable(tgt):
                        try:
                            cmds.setAttr(tgt + ".overrideEnabled", 1)
                            cmds.setAttr(tgt + ".overrideRGBColors", 1)
                            cmds.setAttr(tgt + ".overrideColorR", r)
                            cmds.setAttr(tgt + ".overrideColorG", g)
                            cmds.setAttr(tgt + ".overrideColorB", b)
                            colored_count += 1
                        except Exception:
                            pass

            if colored_count > 0:
                self.log(f"已同步 {colored_count} 个网格/节点的视口线框颜色。", "success")
                cmds.button(self.btn_viewport_color, edit=True, label="关闭视口线框色")
            else:
                self.log("所选组内暂无可着色的网格模型。", "warn")
                cmds.button(self.btn_viewport_color, edit=True, label="同步视口色")
        else:
            for xform in all_xforms:
                shapes = cmds.listRelatives(xform, shapes=True, noIntermediate=True, fullPath=True) or []
                for node in ([xform] + shapes):
                    if self._is_override_writable(node):
                        try:
                            cmds.setAttr(node + ".overrideRGBColors", 0)
                            cmds.setAttr(node + ".overrideEnabled", 0)
                        except Exception:
                            pass
            self.log("已关闭视口线框颜色显示。", "success")
            cmds.button(self.btn_viewport_color, edit=True, label="同步视口色")

    @_ag_undo
    def reset_outliner_color(self, *args):
        sel = cmds.ls(selection=True, long=True)
        if not sel:
            self.log("请先选中大纲对象！", "error")
            return
        all_xforms = self._collect_hierarchy_transforms(sel)
        for xform in all_xforms:
            if self.has_outliner_color(xform):
                try:
                    cmds.setAttr(xform + ".useOutlinerColor", 0)
                except Exception:
                    pass
            shapes = cmds.listRelatives(xform, shapes=True, noIntermediate=True, fullPath=True) or []
            for node in ([xform] + shapes):
                if self._is_override_writable(node):
                    try:
                        cmds.setAttr(node + ".overrideRGBColors", 0)
                        cmds.setAttr(node + ".overrideEnabled", 0)
                    except Exception:
                        pass
        self.log("已重置选中物体的大纲与视口线框颜色。", "success")
        cmds.button(self.btn_viewport_color, edit=True, label="同步视口色")

    def check_viewport_button_state(self):
        if not hasattr(self, 'btn_viewport_color') or not cmds.button(self.btn_viewport_color, exists=True):
            return
        sel = cmds.ls(selection=True, long=True)
        if not sel:
            cmds.button(self.btn_viewport_color, edit=True, label="同步视口色")
            return
        if self._is_selection_viewport_color_enabled(sel):
            cmds.button(self.btn_viewport_color, edit=True, label="关闭视口线框色")
        else:
            cmds.button(self.btn_viewport_color, edit=True, label="同步视口色")


class Textures:
    @staticmethod
    def _tile_parts(filename):
        token = re.search(r"<udim>", filename, re.I)
        if token is None:
            matches = list(re.finditer(r"(?<!\d)1\d{3}(?!\d)", filename))
            if len(matches) != 1:
                raise ValueError("无法唯一识别分块编号，请使用 <UDIM> 标记")
            token = matches[0]
        return filename[:token.start()], token.group(), filename[token.end():]

    @staticmethod
    def _tile_paths(folder, prefix, suffix):
        pattern = glob.escape(os.path.join(folder, prefix)) + "1[0-9][0-9][0-9]" + glob.escape(suffix)
        return sorted(path for path in glob.glob(pattern) if os.path.isfile(path))

    def _resolve_file_path(self, raw_path, project_path, source_images_dir):
        if not raw_path:
            return None
        path = os.path.expanduser(os.path.expandvars(raw_path))
        name = os.path.basename(path)
        if os.path.isabs(path):
            candidates = [path]
        else:
            candidates = [os.path.join(project_path, path)]
            if path == name:
                candidates.append(os.path.join(source_images_dir, name))
            scene = cmds.file(q=True, sceneName=True)
            if scene:
                folder = os.path.dirname(scene)
                candidates.append(os.path.join(folder, path))
                if path == name:
                    candidates.append(os.path.join(folder, "sourceimages", name))
        for candidate in dict.fromkeys(candidates):
            candidate = os.path.normpath(candidate)
            if "<udim>" in name.lower():
                prefix, _, suffix = self._tile_parts(name)
                matches = self._tile_paths(os.path.dirname(candidate), prefix, suffix)
                if matches:
                    return matches[0]
            elif os.path.isfile(candidate):
                return candidate
        return None

    def _collect_tiles(self, resolved, original, destination):
        filename = os.path.basename(original) if "<udim>" in original.lower() else os.path.basename(resolved)
        prefix, token, suffix = self._tile_parts(filename)
        sources = self._tile_paths(os.path.dirname(resolved), prefix, suffix)
        if not sources:
            raise FileNotFoundError(resolved)
        target_names = {os.path.normcase(os.path.basename(path)): path for path in sources}
        existing = self._tile_paths(destination, prefix, suffix)
        for path in existing:
            source = target_names.get(os.path.normcase(os.path.basename(path)))
            if source is None or not filecmp.cmp(source, path, shallow=False):
                raise FileExistsError(f"目标分块冲突，保留原链接。{path}")
        copied = False
        for source in sources:
            target = os.path.join(destination, os.path.basename(source))
            if not os.path.exists(target):
                self._copy_texture(source, target)
                copied = True
            elif not os.path.isfile(target) or not filecmp.cmp(source, target, shallow=False):
                raise FileExistsError(target)
        return prefix + token + suffix, copied

    @staticmethod
    def _copy_texture(source, target):
        with open(source, "rb") as input_stream, open(target, "xb") as output_stream:
            try:
                shutil.copyfileobj(input_stream, output_stream)
                output_stream.flush()
            except OSError:
                output_stream.close()
                os.remove(target)
                raise

    @staticmethod
    def _link_texture(node, attribute, old_path, new_path):
        if old_path == new_path:
            return
        space_attr = node + ".colorSpace"
        old_space = cmds.getAttr(space_attr) if cmds.objExists(space_attr) else None
        def restore_space():
            if old_space and cmds.getAttr(space_attr) != old_space:
                cmds.setAttr(space_attr, old_space, type="string")
        cmds.setAttr(attribute, new_path, type="string")
        try:
            restore_space()
        except RuntimeError:
            cmds.setAttr(attribute, old_path, type="string")
            restore_space()
            raise

    def _get_target_filename(self, src_file, target_folder, filename):
        base_name, ext = os.path.splitext(filename)
        counter = 1
        candidate_name = filename
        while True:
            candidate_path = os.path.join(target_folder, candidate_name)
            if not os.path.exists(candidate_path):
                return candidate_name, False
            try:
                if filecmp.cmp(src_file, candidate_path, shallow=False):
                    return candidate_name, True
            except Exception:
                pass
            candidate_name = "{}_{:02d}{}".format(base_name, counter, ext)
            counter += 1

    @_ag_undo
    def consolidate_textures(self, *args):
        project_path = cmds.workspace(q=True, rootDirectory=True)
        if not project_path:
            self.log("未找到有效的工程目录，请先设置工程！", "error")
            return

        source_images_rule = cmds.workspace(fileRuleEntry='sourceImages') or "sourceimages"
        source_images_dir = os.path.join(project_path, source_images_rule)

        if not os.path.exists(source_images_dir):
            try:
                os.makedirs(source_images_dir)
            except Exception as e:
                self.log(f"无法创建 sourceimages 文件夹: {e}", "error")
                return

        node_attr_dict = {
            'file': 'fileTextureName',
            'imagePlane': 'imageName',
            'aiImage': 'filename',
            'RedshiftNormalMap': 'tex0',
            'RedshiftTexture': 'tex0'
        }

        moved_count = 0
        skip_count = 0
        error_count = 0
        missing_textures = []

        for node_type, attr_name in node_attr_dict.items():
            try:
                nodes = cmds.ls(type=node_type) or []
            except Exception:
                continue

            for node in nodes:
                attr_path = "{}.{}".format(node, attr_name)
                if not cmds.objExists(attr_path):
                    continue

                try:
                    raw = cmds.getAttr(attr_path)
                    if not raw:
                        continue
                    source = self._resolve_file_path(raw, project_path, source_images_dir)
                    if not source:
                        missing_textures.append(f"{raw} (节点: {node})")
                        continue
                    tiled = "<udim>" in raw.lower() or (
                        cmds.attributeQuery("uvTilingMode", node=node, exists=True)
                        and cmds.getAttr(node + ".uvTilingMode") == 3)
                    if tiled:
                        filename, copied = self._collect_tiles(source, raw, source_images_dir)
                    else:
                        filename, reused = self._get_target_filename(
                            source, source_images_dir, os.path.basename(source))
                        copied = not reused
                        if copied:
                            self._copy_texture(source, os.path.join(source_images_dir, filename))
                    relative = os.path.join(source_images_rule, filename).replace("\\", "/")
                    self._link_texture(node, attr_path, raw, relative)
                    if copied:
                        moved_count += 1
                    else:
                        skip_count += 1
                except (OSError, RuntimeError, ValueError, TypeError) as exc:
                    self.log(f"贴图处理失败 [{node}]。{exc}", "error")
                    error_count += 1

        self.log(f"贴图收集完成，复制 {moved_count}，复用 {skip_count}，失败 {error_count}，缺失 {len(missing_textures)}。",
                 "warn" if error_count or missing_textures else "success")
        if missing_textures:
            self.log(f"发现 {len(missing_textures)} 个丢失贴图链接:", "error")
            for mt in missing_textures:
                self.log(f"  丢失 -> {mt}", "warn")

        result_msg = "全场景图像收集完成！\n\n"
        result_msg += f"[完成] 新拷贝并转为相对路径: {moved_count} 个节点\n"
        result_msg += f"[跳过/复用] 已在目录并转为相对路径: {skip_count} 个节点\n"
        if error_count > 0:
            result_msg += f"\n[错误] 有 {error_count} 个节点处理失败，请查看管家日志。"
        if missing_textures:
            result_msg += f"\n\n[严重警告] 发现 {len(missing_textures)} 个丢失的图像链接：\n"
            for mt in missing_textures[:4]:
                result_msg += f"- {mt}\n"
            if len(missing_textures) > 4:
                result_msg += f"...等共 {len(missing_textures)} 个丢失项（完整名单已输出至管家顶部日志框）。"
        cmds.confirmDialog(title="贴图整合报告", message=result_msg, button=["好的"])


class Topology:
    # ==========================================================
    # === Tab 2: OpenMaya 2.0 极速拓扑诊断 / 法线 / 智能选面 ===
    # ==========================================================
    @staticmethod
    def _selected_meshes():
        nodes = cmds.ls(selection=True, objectsOnly=True, long=True) or []
        if not nodes:
            return []
        shapes = cmds.ls(nodes, dag=True, type="mesh", noIntermediate=True, long=True) or []
        return list(dict.fromkeys(shapes))

    def _scan_topology_openmaya(self, shapes, ngons=False, lamina=False, nonmanifold=False,
                                zero_area=False, open_border=False, poles=False, hard_edges=False,
                                summary=None, errors=None):
        out = []
        for shp in shapes:
            try:
                sl = oma.MSelectionList()
                sl.add(shp)
                dag = sl.getDagPath(0)
                xform = dag.fullPathName().rpartition("|")[0]
                found = set()

                if ngons or lamina or zero_area:
                    it_poly = oma.MItMeshPolygon(dag)
                    while not it_poly.isDone():
                        if ngons and it_poly.polygonVertexCount() > 4:
                            found.add("ngons")
                        if lamina and it_poly.isLamina():
                            found.add("lamina")
                        if zero_area and (it_poly.zeroArea() or it_poly.getArea(oma.MSpace.kWorld) < 1e-6):
                            found.add("zeroarea")
                        if summary is None and found:
                            out.append(f"{xform}.f[{it_poly.index()}]")
                            found.clear()
                        it_poly.next()

                if nonmanifold or open_border or hard_edges:
                    it_edge = oma.MItMeshEdge(dag)
                    while not it_edge.isDone():
                        eid = it_edge.index()
                        if nonmanifold and it_edge.numConnectedFaces() > 2:
                            if summary is not None:
                                found.add("nonmanifold")
                                break
                            out.append(f"{xform}.e[{eid}]")
                        elif open_border and it_edge.onBoundary():
                            out.append(f"{xform}.e[{eid}]")
                        elif hard_edges and not it_edge.isSmooth and not it_edge.onBoundary():
                            out.append(f"{xform}.e[{eid}]")
                        it_edge.next()

                if poles:
                    it_vtx = oma.MItMeshVertex(dag)
                    while not it_vtx.isDone():
                        if it_vtx.numConnectedEdges() > 5:
                            out.append(f"{xform}.vtx[{it_vtx.index()}]")
                        it_vtx.next()
                if summary is not None and found:
                    summary.update(dict.fromkeys(found, True))
                    out.append(xform)
            except (ValueError, RuntimeError, TypeError) as exc:
                if errors is None:
                    raise
                errors.append(f"{shp} 拓扑检测失败。{exc}")
        return out

    def _run_topo_select(self, label_name, btn_handle=None, **kwargs):
        sel = cmds.ls(selection=True, long=True)
        if not sel:
            self.log("请先选择需要检测的模型或组！", "error")
            return
        shapes = self._selected_meshes()
        if not shapes:
            self.log("未在所选对象中发现有效网格。", "warn")
            return
        errors = []
        res = self._scan_topology_openmaya(shapes, errors=errors, **kwargs)
        for error in errors:
            self.log(error, "warn")
        if res:
            cmds.select(res, replace=True)
            self._save_last_issues(res)
            self.log(f"已精准选中 {len(res)} 个 {label_name}。", "warn")
        elif not errors:
            self.log(f"未发现 {label_name}，拓扑健康。", "success")
            if btn_handle and cmds.button(btn_handle, exists=True):
                cmds.button(btn_handle, edit=True, bgc=self.COL_DEF)
            cmds.select(sel, replace=True)

    def select_ngons(self, *args): self._run_topo_select("N-gons (多边面)", self.btn_ngons, ngons=True)
    def select_lamina(self, *args): self._run_topo_select("层叠面 (Lamina)", self.btn_lamina, lamina=True)
    def select_non_manifold(self, *args): self._run_topo_select("非流形边 (Non-Manifold)", self.btn_nonmanifold, nonmanifold=True)
    def select_zero_area_faces(self, *args): self._run_topo_select("零面积微面 (Zero-Area)", self.btn_zeroarea, zero_area=True)
    def select_open_borders(self, *args): self._run_topo_select("开放边界边 (Open Borders)", None, open_border=True)
    def select_star_poles(self, *args): self._run_topo_select("高星极点 (>5边顶点)", None, poles=True)
    def select_hard_edges(self, *args): self._run_topo_select("硬边 (Hard Edges)", None, hard_edges=True)


class UvCleanup:
    def build_uv_cleanup_tab(self):
        # ----------------------------------------------------------
        # Tab 5: UV/清理 (UV诊断 / 纹素密度 / UV棋盘格 / 重名排错 / 场景病毒净化)
        # ----------------------------------------------------------
        tab_uv_clean = cmds.columnLayout(adjustableColumn=True, rowSpacing=4)
        cmds.text(label=" 快速材质赋色 (Quick Shader)", align="left", font="boldLabelFont")
        self.ui_quick_color = cmds.colorSliderGrp(label="材质颜色:", rgb=(0.5, 0.5, 0.5), cw3=[60, 50, 180])

        cmds.rowLayout(numberOfColumns=4, columnWidth4=(84, 84, 84, 84), adjustableColumn=4)
        cmds.button(label="Lambert\n(兰伯特)", height=36, bgc=(0.3, 0.4, 0.5), command=lambda *a: self.create_and_assign_material("lambert"))
        cmds.button(label="Blinn\n(布林)", height=36, bgc=(0.5, 0.4, 0.3), command=lambda *a: self.create_and_assign_material("blinn"))
        cmds.button(label="Phong\n(冯氏)", height=36, bgc=(0.4, 0.5, 0.3), command=lambda *a: self.create_and_assign_material("phong"))
        cmds.button(label="Standard\n(标准表面)", height=36, bgc=(0.35, 0.45, 0.55), command=lambda *a: self.create_and_assign_material("standardSurface"))
        cmds.setParent('..')

        cmds.separator(height=6, style="in")
        cmds.text(label=" UV 空间诊断、纹素密度与棋盘格 (UV Check & Density)", align="left", font="boldLabelFont")
        cmds.rowLayout(numberOfColumns=3, columnWidth3=(112, 112, 112), adjustableColumn=3)
        self.btn_uv_bound = cmds.button(label="UV 越界 (0-1)", height=32, bgc=self.COL_DEF, command=self.select_uv_out_bounds)
        self.btn_uv_overlap = cmds.button(label="UV 重叠 (Overlap)", height=32, bgc=self.COL_DEF, command=self.select_uv_overlap)
        self.btn_uv_flip = cmds.button(label="反面 UV (Flipped)", height=32, bgc=self.COL_DEF, command=self.select_uv_flipped)
        cmds.setParent('..')

        cmds.rowLayout(numberOfColumns=4, columnWidth4=(75, 95, 85, 85), adjustableColumn=2)
        self.ui_td_map_size = cmds.optionMenu(label="", height=28)
        for sz in ["512", "1024", "2048", "4096"]:
            cmds.menuItem(label=sz)
        cmds.optionMenu(self.ui_td_map_size, edit=True, value="2048")
        self.ui_td_val = cmds.floatField(value=10.24, precision=2, height=28)
        cmds.button(label="吸取密度(Get)", height=28, bgc=self.COL_DEF, command=self.get_texel_density)
        cmds.button(label="赋予密度(Set)", height=28, bgc=self.COL_ACT, command=self.set_texel_density)
        cmds.setParent('..')

        # [v7.9 移动至此] UV 棋盘格检查材质按钮放入 UV/清理 栏
        self.btn_uv_checker = cmds.button(label="一键开启 / 还原 UV 棋盘格检查材质", height=34, bgc=self.COL_PURP, command=self.toggle_uv_checker)

        cmds.separator(height=6, style="in")
        cmds.text(label=" 深度场景清理与防崩修复 (Deep Scene Cleanup)", align="left", font="boldLabelFont")
        self.btn_dup_name = cmds.button(label="修复重名冲突 (解决:与名称匹配的对象不止一个)", height=32, bgc=self.COL_DEF, command=self.fix_duplicate_names)
        self.btn_ghost = cmds.button(label="清理幽灵形节点 & 合并 UV 至 map1（会删除其他集）", height=32, bgc=self.COL_DEF, command=self.fix_ghost_shapes_and_uvs)

        cmds.rowLayout(numberOfColumns=2, columnWidth2=(170, 170), adjustableColumn=2)
        self.btn_vtx_color = cmds.button(label="清理残留顶点色 (修黑/白模)", height=30, bgc=self.COL_DEF, command=self.fix_vertex_colors)
        self.btn_empty = cmds.button(label="强力删除空组/空变换节点", height=30, bgc=self.COL_DEF, command=self.delete_empty_groups)
        cmds.setParent('..')

        cmds.rowLayout(numberOfColumns=2, columnWidth2=(170, 170), adjustableColumn=2)
        self.btn_mats = cmds.button(label="清理未使用材质 (ML算法)", height=30, bgc=self.COL_DEF, command=self.clean_unused_nodes)
        self.btn_swatch = cmds.button(label="重建 swatchShadingGroup", height=30, bgc=self.COL_DEF, command=self.fix_swatch_error)
        cmds.setParent('..')

        self.btn_virus_clean = cmds.button(label="深度清除未知节点 / 未知插件 / 海龟与脚本病毒", height=34, bgc=(0.55, 0.28, 0.28), command=self.clean_unknown_and_virus_nodes)
        cmds.setParent('..')

        return tab_uv_clean

    # ==========================================================
    # === Tab 5: UV 诊断 (含反面UV / 纹素密度) & 深度清理/杀毒 ===
    # ==========================================================
    def _collect_flipped_uv_faces_openmaya(self, shapes, errors=None):
        flipped_faces = []
        for shp in shapes:
            try:
                sl = oma.MSelectionList()
                sl.add(shp)
                dag = sl.getDagPath(0)
                xform = dag.fullPathName().rpartition("|")[0]
                it = oma.MItMeshPolygon(dag)
                while not it.isDone():
                    if it.hasUVs():
                        u_arr, v_arr = it.getUVs()
                        n_uv = len(u_arr)
                        if n_uv >= 3:
                            signed_area = 0.0
                            for i in range(n_uv):
                                j = (i + 1) % n_uv
                                signed_area += u_arr[i] * v_arr[j] - u_arr[j] * v_arr[i]
                            if signed_area * 0.5 < -1e-7:
                                flipped_faces.append(f"{xform}.f[{it.index()}]")
                    it.next()
            except (ValueError, RuntimeError, TypeError) as exc:
                if errors is None:
                    raise
                errors.append(f"{shp} UV 方向检测失败。{exc}")
        return flipped_faces

    def select_uv_flipped(self, *args):
        sel = cmds.ls(selection=True, long=True)
        if not sel:
            self.log("请先选择需要检测的模型！", "error")
            return
        shapes = self._selected_meshes()
        if not shapes:
            return
        errors = []
        flipped = self._collect_flipped_uv_faces_openmaya(shapes, errors)
        for error in errors:
            self.log(error, "warn")
        if flipped:
            cmds.select(flipped, replace=True)
            self._save_last_issues(flipped)
            self.log(f"已选中 {len(flipped)} 个反面 UV (Flipped UVs)。", "warn")
        elif not errors:
            self.log("未发现反面 UV，所有 UV 朝向正向。", "success")
            cmds.button(self.btn_uv_flip, edit=True, bgc=self.COL_DEF)
            cmds.select(sel, replace=True)

    def select_uv_out_bounds(self, *args):
        sel = cmds.ls(selection=True, long=True)
        if not sel:
            return
        bad_objs = []
        shapes = self._selected_meshes()
        if not shapes:
            return self.log("请选择包含网格的模型。", "warn")
        for shp in shapes:
            try:
                bbox = cmds.polyEvaluate(shp, boundingBox2d=True)
                if bbox and len(bbox) == 2:
                    u_min, u_max = bbox[0]
                    v_min, v_max = bbox[1]
                    if u_min < -0.001 or v_min < -0.001 or u_max > 1.001 or v_max > 1.001:
                        parent = cmds.listRelatives(shp, parent=True, fullPath=True)
                        if parent:
                            bad_objs.append(parent[0])
            except Exception:
                pass
        if bad_objs:
            bad_objs = list(set(bad_objs))
            cmds.select(bad_objs, replace=True)
            self._save_last_issues(bad_objs)
            self.log(f"选中了 {len(bad_objs)} 个存在 UV 越界 (0-1) 的物体。", "warn")
        else:
            self.log("所有选中物体的 UV 均在 0-1 范围内。", "success")
            cmds.button(self.btn_uv_bound, edit=True, bgc=self.COL_DEF)
            cmds.select(sel, replace=True)

    @staticmethod
    def _overlapping_faces(shapes):
        # polyUVOverlap 需要面组件。直接传形节点会返回空结果。
        if not shapes:
            return []
        faces = [shape + ".f[*]" for shape in shapes]
        return cmds.polyUVOverlap(faces, overlappingComponents=True) or []

    def select_uv_overlap(self, *args):
        sel = cmds.ls(selection=True, long=True)
        if not sel:
            return
        shapes = self._selected_meshes()
        if not shapes:
            self.log("请选择包含网格的模型进行检测。", "error")
            return
        try:
            overlaps = self._overlapping_faces(shapes)
            if overlaps:
                cmds.select(overlaps, replace=True)
                self._save_last_issues(overlaps)
                self.log("已高亮选中 UV 重叠区域。", "warn")
            else:
                self.log("未发现重叠 UV。", "success")
                cmds.button(self.btn_uv_overlap, edit=True, bgc=self.COL_DEF)
                cmds.select(sel, replace=True)
        except Exception as e:
            self.log(f"重叠检测失败: {str(e)}", "error")

    def _compute_mesh_texel_density(self, shp, map_size):
        sl = oma.MSelectionList()
        sl.add(shp)
        dag = sl.getDagPath(0)
        it = oma.MItMeshPolygon(dag)
        total_3d_area = 0.0
        total_uv_area = 0.0
        while not it.isDone():
            total_3d_area += it.getArea(oma.MSpace.kWorld)
            if it.hasUVs():
                u_arr, v_arr = it.getUVs()
                n_uv = len(u_arr)
                if n_uv >= 3:
                    sa = 0.0
                    for i in range(n_uv):
                        j = (i + 1) % n_uv
                        sa += u_arr[i] * v_arr[j] - u_arr[j] * v_arr[i]
                    total_uv_area += abs(sa) * 0.5
            it.next()
        if total_3d_area <= 1e-8 or total_uv_area <= 1e-8:
            return 0.0
        return math.sqrt(total_uv_area / total_3d_area) * map_size

    def get_texel_density(self, *args):
        shapes = self._selected_meshes()
        if not shapes:
            self.log("请先选择一个网格模型以读取纹素密度！", "error")
            return
        map_size = float(cmds.optionMenu(self.ui_td_map_size, query=True, value=True))
        td = self._compute_mesh_texel_density(shapes[0], map_size)
        if td > 0:
            cmds.floatField(self.ui_td_val, edit=True, value=round(td, 2))
            self.log(f"读取纹素密度成功: {td:.2f} px/unit (基于 {int(map_size)} 贴图)。", "success")
        else:
            self.log("无法计算纹素密度，请检查模型是否有有效 UV。", "error")

    @_ag_undo
    def set_texel_density(self, *args):
        shapes = self._selected_meshes()
        if not shapes:
            self.log("请先选择要统一纹素密度的模型！", "error")
            return
        map_size = float(cmds.optionMenu(self.ui_td_map_size, query=True, value=True))
        target_td = cmds.floatField(self.ui_td_val, query=True, value=True)
        if target_td <= 0.01:
            self.log("目标纹素密度必须大于 0！", "error")
            return
        scaled_count = 0
        for shp in shapes:
            cur_td = self._compute_mesh_texel_density(shp, map_size)
            if cur_td > 1e-5:
                scale_ratio = target_td / cur_td
                bbox = cmds.polyEvaluate(shp, boundingBox2d=True)
                u_mid = (bbox[0][0] + bbox[0][1]) * 0.5 if bbox else 0.5
                v_mid = (bbox[1][0] + bbox[1][1]) * 0.5 if bbox else 0.5
                cmds.polyEditUV(f"{shp}.map[*]", pu=u_mid, pv=v_mid, su=scale_ratio, sv=scale_ratio)
                scaled_count += 1
        self.log(f"已将 {scaled_count} 个模型的纹素密度统一为 {target_td:.2f} px/unit。", "success")

    @_ag_undo
    def clean_unknown_and_virus_nodes(self, *args):
        if not self._confirm_operation("全场景深度清理", "将移除未知插件记录、未知节点和匹配的脚本任务。部分操作无法撤销，请先另存场景。"):
            return
        removed_nodes = 0
        removed_plugins = 0
        killed_jobs = 0
        try:
            for job in (cmds.scriptJob(listJobs=True) or []):
                if any(v in job for v in ("leukocyte", "vaccine", "breed_gene", "antivirus")):
                    jid = int(job.split(":")[0])
                    cmds.scriptJob(kill=jid, force=True)
                    killed_jobs += 1
        except Exception:
            pass

        suspect_nodes = (cmds.ls(type="unknown") or [])
        for sc in (cmds.ls(type="script") or []):
            if any(k in sc.lower() for k in ("vaccine", "breed", "leukocyte")):
                suspect_nodes.append(sc)
        for node in suspect_nodes:
            if cmds.objExists(node):
                try:
                    cmds.lockNode(node, lock=False)
                    cmds.delete(node)
                    removed_nodes += 1
                except Exception:
                    pass

        for plug in (cmds.unknownPlugin(query=True, list=True) or []):
            try:
                cmds.unknownPlugin(plug, remove=True)
                removed_plugins += 1
            except Exception:
                pass

        self.log(f"清理完成，移除 {removed_nodes} 个未知或可疑节点、{removed_plugins} 个未知插件记录和 {killed_jobs} 个匹配任务。", "info")

    @_ag_undo
    def fix_history(self, *args):
        sel = cmds.ls(selection=True, long=True)
        if sel:
            cmds.delete(sel, ch=True)
            self.log("已清除历史。", "success")
            cmds.button(self.btn_history, edit=True, bgc=self.COL_DEF)

    @_ag_undo
    def fix_freeze(self, *args):
        sel = cmds.ls(selection=True, long=True)
        if sel:
            for o in sel:
                if o.split('|')[-1] in self.DIVIDERS:
                    continue
                try:
                    cmds.makeIdentity(o, apply=True, t=1, r=1, s=1, n=0)
                except Exception:
                    pass
            self.log("已冻结变换。", "success")
            cmds.button(self.btn_freeze, edit=True, bgc=self.COL_DEF)

    @_ag_undo
    def fix_pivot(self, *args):
        sel = cmds.ls(selection=True, type='transform', long=True)
        if sel:
            for o in sel:
                if o.split('|')[-1] in self.DIVIDERS:
                    continue
                cmds.xform(o, worldSpace=True, pivots=(0, 0, 0))
            self.log("轴心已归零至世界原点 (0,0,0)。", "success")

    @_ag_undo
    def fix_reset_trans(self, *args):
        sel = cmds.ls(selection=True, long=True)
        if sel:
            for o in sel:
                if o.split('|')[-1] in self.DIVIDERS:
                    continue
                try:
                    cmds.makeIdentity(o, apply=False, t=1, r=1, s=1)
                except Exception:
                    pass
            self.log("已重置变换。", "success")

    def _working_matches(self, leaf):
        return [path for path in (cmds.ls(leaf, long=True) or [])
                if path != self._archive and not path.startswith(self._archive + "|")]

    @_ag_undo
    def fix_duplicate_names(self, *args):
        all_dag = cmds.ls(dag=True, long=True)
        if not all_dag:
            return
        all_dag.sort(key=lambda x: x.count('|'), reverse=True)
        fixed_count = 0
        for obj_path in all_dag:
            if obj_path == self._archive or obj_path.startswith(self._archive + "|") or not cmds.objExists(obj_path):
                continue
            short_name = obj_path.split('|')[-1]
            matches = self._working_matches(short_name)
            if matches and len(matches) > 1:
                try:
                    cmds.rename(obj_path, short_name + "_fix")
                    fixed_count += 1
                except Exception:
                    pass
        if fixed_count > 0:
            self.log("已深度修复 %d 个重名节点，致命报错已解除！" % fixed_count, "success")
        else:
            self.log("场景中未发现重名节点。", "success")
        cmds.button(self.btn_dup_name, edit=True, bgc=self.COL_DEF)

    def ensure_swatch_group_exists(self):
        current_namespace = cmds.namespaceInfo(currentNamespace=True)
        try: cmds.namespace(setNamespace=":")
        except Exception: pass
        try:
            if cmds.objExists("swatchShadingGroup") and cmds.nodeType("swatchShadingGroup") != "shadingEngine":
                self.log("同名节点占用了 swatchShadingGroup，已保留原节点。", "warn")
                return False
            if not cmds.objExists("swatchShadingGroup"):
                try: cmds.createNode("shadingEngine", name="swatchShadingGroup", skipSelect=True)
                except Exception:
                    try: cmds.sets(renderable=True, noSurfaceShader=True, empty=True, name="swatchShadingGroup")
                    except Exception: pass
            if cmds.objExists("swatchShadingGroup"):
                try: cmds.setAttr("swatchShadingGroup.isHistoricallyInteresting", 0)
                except Exception: pass
        except Exception: pass
        finally:
            try: cmds.namespace(setNamespace=current_namespace)
            except Exception: pass
        return cmds.objExists("swatchShadingGroup") and cmds.nodeType("swatchShadingGroup") == "shadingEngine"

    def clean_unused_nodes(self, *args):
        if cmds.objExists(self.CHECKER_SG):
            self.log("请先还原棋盘格，以免原材质被当作未使用材质清除。", "warn")
            return
        self.ensure_swatch_group_exists()
        try:
            mel.eval("MLdeleteUnused;")
            self.log("已安全清理场景中所有未使用的材质球与节点。", "success")
        except Exception as e:
            self.log("清理材质失败: %s" % str(e), "error")

    def fix_swatch_error(self, *args):
        if self.ensure_swatch_group_exists():
            self.log("已强行重建 swatchShadingGroup 节点！满屏红字已根治。", "success")
            cmds.button(self.btn_swatch, edit=True, bgc=self.COL_DEF)
        else:
            self.log("无法重建 swatch 节点，请检查同名节点或引用。", "error")

    @_ag_undo
    def fix_vertex_colors(self, *args):
        sel = cmds.ls(selection=True, long=True)
        if not sel:
            return
        fixed_count = 0
        shapes = cmds.ls(sel, dag=True, type="mesh", long=True, noIntermediate=True) or []
        for shp in shapes:
            try:
                if cmds.attributeQuery('displayColors', node=shp, exists=True):
                    cmds.setAttr(shp + ".displayColors", 0)
                for cs in (cmds.polyColorSet(shp, query=True, allColorSets=True) or []):
                    cmds.polyColorSet(shp, delete=True, colorSet=cs)
                fixed_count += 1
            except Exception:
                pass
        if fixed_count > 0:
            self.log("已清理 %d 个网格的顶点色。" % fixed_count, "success")
            cmds.button(self.btn_vtx_color, edit=True, bgc=self.COL_DEF)

    @_ag_undo
    def delete_empty_groups(self, *args):
        dc = 0
        if not self._confirm_operation("清理全场景空组", "将删除全场景中没有子节点、连接或自定义属性的普通空组。"):
            return
        protected_names = {'persp', 'top', 'front', 'side'} | set(self.GOLDEN_ORDER)
        for _ in range(10):
            trash = [
                t for t in cmds.ls(type='transform', long=True)
                if t.split('|')[-1] not in protected_names
                and not t.startswith(self._archive + "|")
                and not cmds.listRelatives(t, c=True, f=True)
                and not cmds.listRelatives(t, s=True, f=True)
                and not cmds.referenceQuery(t, isNodeReferenced=True)
                and not any(cmds.lockNode(t, query=True, lock=True) or [])
                and not cmds.listAttr(t, userDefined=True)
                and not cmds.listConnections(t, source=True, destination=True)
            ]
            if trash:
                trash.sort(key=len, reverse=True)
                try:
                    cmds.delete(trash)
                    dc += len(trash)
                except Exception:
                    pass
            else:
                break
        if dc > 0:
            self.log("共删除 %d 个空组/空节点 (已自动保护大纲分割线)。" % dc, "success")
        else:
            self.log("没有发现多余空组。", "success")

    @_ag_undo
    def fix_ghost_shapes_and_uvs(self, *args):
        sel = cmds.ls(selection=True, long=True)
        if not sel:
            return
        if not self._confirm_operation("合并 UV 集", "将删除所选层级的历史和中间形状，并只保留一套 UV。其他 UV 集中同一面的不同展开会丢失。"):
            return
        all_transforms = list(set(
            cmds.ls(sel, type='transform', long=True) +
            (cmds.listRelatives(sel, allDescendents=True, type='transform', fullPath=True) or [])
        ))
        cs, fuv = 0, 0
        for obj in all_transforms:
            if not cmds.objExists(obj) or obj.split('|')[-1] in self.DIVIDERS:
                continue
            cmds.delete(obj, ch=True)
            for shp in (cmds.listRelatives(obj, shapes=True, fullPath=True) or []):
                if cmds.getAttr(shp + ".intermediateObject"):
                    try:
                        cmds.delete(shp)
                        cs += 1
                    except Exception:
                        pass
            for shp in (cmds.listRelatives(obj, shapes=True, noIntermediate=True, fullPath=True) or []):
                if cmds.nodeType(shp) != "mesh":
                    continue
                uvs = cmds.polyUVSet(shp, query=True, allUVSets=True) or []
                if len(uvs) >= 2:
                    d_uv = 'map1' if 'map1' in uvs else uvs[0]
                    for ou in [u for u in uvs if u != d_uv]:
                        try:
                            cmds.polyUVSet(shp, currentUVSet=True, uvSet=d_uv)
                            f_def = set(cmds.ls(cmds.polyListComponentConversion(cmds.ls(shp + ".map[*]", fl=True) or [], fromUV=True, toFace=True), fl=True) or [])
                            cmds.polyUVSet(shp, currentUVSet=True, uvSet=ou)
                            ouvs = cmds.ls(shp + ".map[*]", fl=True) or []
                            if ouvs:
                                f_cp = list(set(cmds.ls(cmds.polyListComponentConversion(ouvs, fromUV=True, toFace=True), fl=True) or []) - f_def)
                                if f_cp:
                                    cmds.polyCopyUV(f_cp, uvSetNameInput=ou, uvSetName=d_uv)
                            cmds.polyUVSet(shp, delete=True, uvSet=ou)
                        except Exception:
                            pass
                    try:
                        cmds.polyUVSet(shp, currentUVSet=True, uvSet=d_uv)
                        if d_uv != 'map1':
                            cmds.polyUVSet(shp, rename=True, uvSet=d_uv, newUVSet='map1')
                        fuv += 1
                    except Exception:
                        pass
                elif len(uvs) == 1 and uvs[0] != 'map1':
                    try:
                        cmds.polyUVSet(shp, rename=True, uvSet=uvs[0], newUVSet='map1')
                        fuv += 1
                    except Exception:
                        pass
            cmds.delete(obj, ch=True)
        self.log("剔除 %d 个幽灵节点, 规范 %d 个 UV 集至 map1。" % (cs, fuv), "success")
        cmds.button(self.btn_ghost, edit=True, bgc=self.COL_DEF)


class GuardianWindow:
    version = "v8.3.1 Pro"

    def __init__(self):
        self.window_name = "AssetGuardianWinSmartFix"
        self.workspace_name = "AGSmartFixWorkspaceControl"
        self.window_title = f"全能资产管家 {self.version} (工业管线工作站)"

        # 经典工业暗色调色板
        self.COL_DEF = (0.34, 0.34, 0.34)
        self.COL_OK = (0.25, 0.55, 0.35)
        self.COL_ERR = (0.78, 0.28, 0.28)
        self.COL_WARN = (0.78, 0.56, 0.20)
        self.COL_ACT = (0.20, 0.52, 0.82)
        self.COL_HIGH = (0.25, 0.45, 0.65)
        self.COL_LOW = (0.32, 0.55, 0.45)
        self.COL_PURP = (0.45, 0.35, 0.58)

        # 标准管线组名与图层名
        self.HIGH_GRP = "AG_HighPoly_GRP"
        self.HIGH_LAYER = "AG_HighPoly_GRP1"
        self.LOW_GRP = "AG_LowPoly_GRP"
        self.LOW_LAYER = "AG_LowPoly_GRP1"
        self.BACKUP_GRP = "AG_Backup_GRP"
        self.TOON_GRP = "TOON_LINES_GRP"
        self.REF_GRP = "REF_GRP"

        # 顶层大纲视觉分割线书签组
        self.DIV_WORK = "______1_CORE_WORKSPACE______"
        self.DIV_STAGE = "______2_STAGE_AND_AUX______"
        self.DIV_ARCH = "______3_BACKUP_ARCHIVE______"
        self.DIVIDERS = [self.DIV_WORK, self.DIV_STAGE, self.DIV_ARCH]

        # 顶层黄金顺位列表
        self.GOLDEN_ORDER = [
            self.DIV_WORK,
            self.LOW_GRP,
            self.HIGH_GRP,
            "GEO_GRP",
            self.DIV_STAGE,
            "RIG_GRP",
            "CURVE_GRP",
            "LIGHT_GRP",
            "CAM_GRP",
            self.REF_GRP,
            self.TOON_GRP,
            self.DIV_ARCH,
            self.BACKUP_GRP,
            "EXTRA_GRP"
        ]

        # 管线组专属自动语义配色字典 (RGB)
        self.SEMANTIC_COLORS = {
            self.DIV_WORK: (0.68, 0.62, 0.45),
            self.DIV_STAGE: (0.68, 0.62, 0.45),
            self.DIV_ARCH: (0.68, 0.62, 0.45),
            self.LOW_GRP: (0.25, 0.88, 0.48),   # 翡翠绿: 低模活跃工作区
            self.HIGH_GRP: (0.28, 0.68, 1.00),  # 冰川蓝: 高模烘焙参考区
            "GEO_GRP": (0.25, 0.82, 0.82),      # 青玉色: 常规模型组
            "RIG_GRP": (0.95, 0.52, 0.28),      # 珊瑚橙: 骨骼与绑定控制
            "CURVE_GRP": (0.92, 0.60, 0.32),    # 暖橙色: 曲线组
            "LIGHT_GRP": (0.96, 0.82, 0.25),    # 琥珀黄: 灯光组
            "CAM_GRP": (0.90, 0.75, 0.30),      # 暖金色: 相机组
            self.REF_GRP: (0.72, 0.52, 0.95),   # 罗兰紫: 参考图平面组
            self.TOON_GRP: (0.68, 0.48, 0.90),  # 浅紫色: NPR卡通线组
            self.BACKUP_GRP: (1.0, 0.84, 0.36),
            "EXTRA_GRP": (0.52, 0.52, 0.52)     # 中灰色: 附加杂项组
        }

        # 8 色快捷预设色板 (名称, RGB)
        self.PRESET_PALETTE = [
            ("赤红", (0.95, 0.32, 0.32)),
            ("琥珀", (0.96, 0.56, 0.24)),
            ("柠檬", (0.95, 0.86, 0.25)),
            ("翡翠", (0.28, 0.88, 0.48)),
            ("青玉", (0.25, 0.82, 0.85)),
            ("深海", (0.32, 0.62, 0.98)),
            ("罗兰", (0.74, 0.46, 0.96)),
            ("冷灰", (0.55, 0.58, 0.62))
        ]

        self.CHECKER_MAT = "AG_UVChecker_MAT"
        self.CHECKER_SG = "AG_UVChecker_SG"
        self.CHECKER_TEX = "AG_UVChecker_TEX"
        self.CHECKER_P2D = "AG_UVChecker_P2D"

        self.smart_sel_cache = {}

        # 跨窗口启停持久化状态
        main_mod = sys.modules.get('__main__')
        self.copied_material = getattr(main_mod, '_ag_copied_mat', None) if main_mod else None
        self.copied_sg = getattr(main_mod, '_ag_copied_sg', None) if main_mod else None
        self.copied_trs = getattr(main_mod, '_ag_copied_trs', None) if main_mod else None
        self.last_issue_nodes = getattr(main_mod, '_ag_last_issues', []) if main_mod else []

        # 确保后台高低模图层双向同步监听器处于激活状态
        self._install_dag_sync_callbacks()

    # ==========================================================
    # === 主界面构建 (跨版本智能热重载 + 单键智能启停) ===
    # ==========================================================
    def show_ui(self):
        main_mod = sys.modules.get('__main__')
        running_ver = getattr(main_mod, '_ag_running_version', None) if main_mod else None

        # 跨版本智能热重载：同版本再次点击则关闭；新版本运行则销毁旧窗口并立即弹出新窗口
        if cmds.workspaceControl(self.workspace_name, exists=True):
            cmds.deleteUI(self.workspace_name)
            if running_ver == self.version:
                return

        if main_mod:
            setattr(main_mod, '_ag_running_version', self.version)

        for old_win in [self.window_name, "TextureManagerWindowV5", "QuickMaterialWindow", "ModelBackupToolWin"]:
            if cmds.window(old_win, exists=True):
                cmds.deleteUI(old_win)
            if cmds.windowPref(old_win, exists=True):
                cmds.windowPref(old_win, remove=True)

        self.window = cmds.workspaceControl(
            self.workspace_name,
            label=self.window_title,
            retain=False,
            floating=True,
            initialWidth=375,
            initialHeight=945
        )

        form = cmds.formLayout(parent=self.workspace_name)
        header = cmds.columnLayout(adjustableColumn=True, rowSpacing=3)
        self.folds = {}

        # === 0. 顶部实时场景监控仪表盘 (Live HUD) ===
        cmds.frameLayout(labelVisible=False, marginWidth=4, marginHeight=4, backgroundColor=(0.14, 0.14, 0.14))
        self.ui_hud_text = cmds.text(label="当前选中: 0 物体 | 面: 0 | 三角面: 0 | 顶点: 0", align="center", font="smallBoldLabelFont", height=18)
        cmds.setParent('..')

        # === 1. 全局体检与一键自动修复 ===
        cmds.frameLayout(label="全局体检与自动修复 (Inspection & Auto-Fix)", collapsable=False, marginWidth=5, marginHeight=4, backgroundColor=(0.2, 0.2, 0.2))
        cmds.columnLayout(adjustableColumn=True, rowSpacing=4)
        cmds.rowLayout(numberOfColumns=2, columnWidth2=(200, 150), adjustableColumn=1)
        cmds.button(label="执行全面体检 (SCAN SCENE)", height=40, backgroundColor=self.COL_ACT, command=self.run_full_scan)
        cmds.button(label="一键修复常规项 (AUTO)", height=40, backgroundColor=self.COL_OK, command=self.run_auto_fix)
        cmds.setParent('..')
        cmds.setParent('..')
        cmds.setParent('..')

        # === 2. 检测报告与异常追踪 ===
        cmds.frameLayout(label="检测报告与实时日志 (Diagnostic Log)", collapsable=False, marginWidth=5, marginHeight=4)
        self.report_scroll = cmds.scrollField(editable=False, height=54, wordWrap=True, backgroundColor=(0.13, 0.13, 0.13))
        cmds.rowLayout(numberOfColumns=2, columnWidth2=(175, 175), adjustableColumn=1)
        cmds.button(label="重新选中上次异常项", height=20, bgc=self.COL_DEF, command=self.reselect_last_issues)
        cmds.button(label="清空日志 (Clear Log)", height=20, bgc=self.COL_DEF, command=self.clear_log)
        cmds.setParent('..')
        cmds.setParent('..')

        # 顶部和标签栏固定，各页分别管理自己的滚动区域。
        self.tabs = cmds.tabLayout(parent=form, innerMarginWidth=2, innerMarginHeight=2)
        self.pages = []
        labels = []
        for title, color, build in (
                ("大纲", "#343B43", self.build_outliner_tab),
                ("几何", "#303F3D", self.build_geometry_tab),
                ("建模", "#423A33", self.build_modeling_tab),
                ("材质", "#3E3546", self.build_material_tab),
                ("UV/清理", "#3D4033", self.build_uv_cleanup_tab),
                ("显示/导出", None, self.build_display_export_tab)):
            page = cmds.scrollLayout(parent=self.tabs, childResizable=True,
                                     horizontalScrollBarThickness=0)
            content = build()
            self.pages.append((page, content, color))
            labels.append((page, title))
        cmds.tabLayout(self.tabs, edit=True, tabLabel=labels)
        cmds.formLayout(form, edit=True, attachForm=[
            (header, 'top', 0), (header, 'left', 0), (header, 'right', 0),
            (self.tabs, 'left', 0), (self.tabs, 'right', 0), (self.tabs, 'bottom', 0)],
            attachControl=[(self.tabs, 'top', 3, header)])

        # 强制刷新 workspaceControl 标题缓存
        cmds.workspaceControl(self.workspace_name, edit=True, restore=True, label=self.window_title)

        # 挂载后台自动监听事件
        for event, callback, parent in (
            ("workspaceChanged", self.auto_refresh_project, self.ui_proj_path_text),
            ("SceneSaved", self.auto_refresh_project, self.ui_proj_path_text),
            ("SceneOpened", self._scene_changed, self.ui_proj_path_text),
            ("NewSceneOpened", self._scene_changed, self.ui_proj_path_text),
            ("SelectionChanged", self.update_hud_deferred, self.ui_hud_text),
        ):
            try:
                cmds.scriptJob(event=[event, callback], parent=parent)
            except RuntimeError as exc:
                self.log(f"事件 {event} 注册失败，其他监听仍可用。{exc}", "warn")

        self.qt_window = guardian_widget(self.workspace_name)
        self.scroll_filter = PanelNavigation(self)
        self.update_color_preview()
        self.refresh_project_status()
        self._load_backup_settings()
        self._start_archive_watch()
        self._upgrade_archive()
        self.update_hud()

        self.log(f"已热重载至 {self.window_title}", "success")
        self.log("备份还原仅处理有效记录。合并 UV、清理顶点色及全场景清理需单独操作。", "info")

    # ==========================================================
    def _scene_changed(self, *args):
        self.texture_panel.reset_scene()
        self._clear_material_clipboard()
        self._archive_pending.clear()
        self.smart_sel_cache.clear()
        self._save_last_issues([])
        self.auto_refresh_project()
        self._load_backup_settings()
        self._archive_signature = self._archive_tree()
        self._watch_archive_nodes()
        self._upgrade_archive()

    # ==========================================================
    # === 实时场景监控 HUD 与滚轮事件拦截 ===
    # ==========================================================
    def update_hud_deferred(self, *args):
        if getattr(self, "_hud_pending", False):
            return
        self._hud_pending = True
        def refresh():
            self._hud_pending = False
            if getattr(self, "_archive_active", False):
                self.update_hud()
        try:
            cmds.evalDeferred(refresh)
        except RuntimeError:
            self._hud_pending = False

    def update_hud(self, *args):
        if not hasattr(self, 'ui_hud_text') or not cmds.text(self.ui_hud_text, exists=True):
            return
        try:
            sel = cmds.ls(selection=True, long=True) or []
            if not sel:
                cmds.text(self.ui_hud_text, edit=True, label="当前未选中对象 | 滚轮可切换下方标签页")
            else:
                meshes = self._selected_meshes()
                if meshes:
                    counts = cmds.polyEvaluate(meshes, face=True, triangle=True, vertex=True)
                    f_cnt = counts.get("face", 0)
                    t_cnt = counts.get("triangle", 0)
                    v_cnt = counts.get("vertex", 0)
                    cmds.text(self.ui_hud_text, edit=True, label=f"选中: {len(sel)} | 面: {f_cnt} | 三角面: {t_cnt} | 顶点: {v_cnt}")
                else:
                    cmds.text(self.ui_hud_text, edit=True, label=f"选中: {len(sel)} 个非网格节点")
            if cmds.tabLayout(self.tabs, query=True, selectTabIndex=True) == 1:
                self.check_viewport_button_state()
        except Exception:
            pass

    def _remember_fold(self, key, page, expanded):
        cmds.optionVar(intValue=("AGPanelOpen_" + key, int(expanded)))
        if not expanded and hasattr(self, "scroll_filter"):
            self.scroll_filter.reset_scroll(page)

    @staticmethod
    def _is_open(key):
        name = "AGPanelOpen_" + key
        return cmds.optionVar(exists=name) and bool(cmds.optionVar(query=name))

    def _begin_fold(self, key, title, page):
        frame = cmds.frameLayout(
            label=title, collapsable=True, collapse=not self._is_open(key),
            marginWidth=2, marginHeight=2,
            expandCommand=lambda *_: self._remember_fold(key, page, True),
            collapseCommand=lambda *_: self._remember_fold(key, page, False))
        self.folds.setdefault(page, []).append(frame)
        cmds.columnLayout(adjustableColumn=True, rowSpacing=3)

    def page_expanded(self, index):
        if index == 3 and self.texture_panel.hdr_toggle.isChecked():
            return True
        return any(not cmds.frameLayout(f, query=True, collapse=True)
                   for f in self.folds.get(index, ()))

    def _save_last_issues(self, nodes):
        self.last_issue_nodes = list(nodes) if nodes else []
        main_mod = sys.modules.get('__main__')
        if main_mod:
            setattr(main_mod, '_ag_last_issues', self.last_issue_nodes)

    def reselect_last_issues(self, *args):
        valid = [n for n in self.last_issue_nodes if cmds.objExists(n.split('.')[0])]
        if valid:
            cmds.select(valid, replace=True)
            self.log(f"已重新选中上次检测出的 {len(valid)} 个问题元素。", "warn")
        else:
            self.log("暂无已记录的异常元素，或目标已被修复删除。", "info")


class AssetGuardianSmartFix(
        Outliner,
        Geometry,
        Modeling,
        Material,
        UvCleanup,
        DisplayExport,
        Topology,
        Textures,
        Diagnostics,
        Backup,
        ArchiveEvents,
        ViewportLabels,
        GuardianWindow):
    """一个面板，按标签页与独立功能组织实现。"""


def show():
    tool = AssetGuardianSmartFix()
    tool.show_ui()
    return tool


if __name__ == "__main__":
    tool = show()
