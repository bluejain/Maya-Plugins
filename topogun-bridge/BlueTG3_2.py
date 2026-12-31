# -*- coding: utf-8 -*-
import os
import sys
import uuid
import time
import shutil
import subprocess
from pathlib import Path
from datetime import datetime

VERSION = "3.2"
EXE_OPTION = "BlueTopoGunBridgeExecutable"
DIR_OPTION = "BlueTopoGunBridgeDirectory"
OBJECT_NAME = "BlueTopoGun3BridgeV3"
EXPORT_OPTIONS = "groups=1;ptgroups=0;materials=0;smoothing=1;normals=1"
_ui = None


def fingerprint(path):
    """A missing, zero-byte or inaccessible file is not ready."""
    try:
        s = Path(path).stat()
        if s.st_size > 0 and Path(path).is_file():
            return (s.st_size, s.st_mtime_ns)
    except OSError:
        pass
    return None


class StableFile:
    """Require unchanged size+mtime across several polls before reading."""
    def __init__(self, polls=4):
        self.polls = polls
        self.last = None
        self.count = 0

    def ready(self, path):
        sig = fingerprint(path)
        if sig is None:
            self.last, self.count = None, 0
            return False
        if sig != self.last:
            self.last, self.count = sig, 1
        else:
            self.count += 1
        return self.count >= self.polls


def inspect_obj(path):
    """Check that the export has at least one vertex and polygon.
    This is not a full OBJ parser; Maya validates the rest on import.
    """
    verts = faces = 0
    with Path(path).open("rb") as handle:
        for line in handle:
            tokens = line.lstrip().split(None, 1)
            if not tokens:
                continue
            if tokens[0] == b"v" and len(tokens) == 2:
                verts += 1
            elif tokens[0] == b"f" and len(tokens) == 2:
                if len(tokens[1].split(b"#", 1)[0].split()) >= 3:
                    faces += 1
    if verts < 3 or faces < 1:
        raise ValueError("OBJ 不含有效的顶点及多边形：{}".format(path))
    return verts, faces


def create_session(base):
    root = Path(base).expanduser()
    root.mkdir(parents=True, exist_ok=True)
    folder = root / ("TG_" + datetime.now().strftime("%Y%m%d_%H%M%S") +
                     "_" + uuid.uuid4().hex[:8])
    folder.mkdir()
    return folder


def copy_stable_obj(src, folder):
    """Snapshot a completed result; never overwrite the original or read a changing file."""
    src = Path(src)
    if src.suffix.lower() != ".obj":
        raise ValueError("请选择 OBJ 格式的拓扑结果。")
    before = fingerprint(src)
    if not before:
        raise ValueError("文件不存在或尚未写完。")
    # Keep the readback beside the selected source so relative MTL paths still resolve.
    # If the chosen source is outside our session, use it directly after validating
    # instead of writing a new copy into the user's project directory.
    folder = Path(folder).resolve() if folder else None
    if folder is None or src.resolve().parent != folder:
        inspect_obj(src)
        if fingerprint(src) != before:
            raise ValueError("OBJ 正在变化，请等导出完成后再取回。")
        return src
    dst = folder / ("readback_" + uuid.uuid4().hex[:10] + ".obj")
    try:
        shutil.copyfile(str(src), str(dst))
        if fingerprint(src) != before or dst.stat().st_size != before[0]:
            raise ValueError("OBJ 正在写入，请稍候。")
        inspect_obj(dst)
        return dst
    except Exception:
        # Only remove a file created by this function.
        if dst.exists():
            dst.unlink()
        raise


def _maya():
    import maya.cmds as cmds
    return cmds


def _ensure_obj(cmds):
    try:
        loaded = cmds.pluginInfo("objExport", query=True, loaded=True)
    except RuntimeError:
        loaded = False
    if not loaded:
        cmds.loadPlugin("objExport", quiet=True)


def selected_meshes(cmds):
    """Collect unique non-intermediate polygon shape DAG paths, including groups/components.
    Non-polygon objects and intermediate construction shapes are ignored.
    """
    selected = cmds.ls(selection=True, long=True, objectsOnly=True) or []
    shapes = []
    for node in selected:
        if cmds.nodeType(node) == "mesh":
            candidates = [node]
        elif cmds.nodeType(node) in ("transform", "joint"):
            candidates = (cmds.listRelatives(node, allDescendents=True, fullPath=True,
                                             type="mesh") or [])
        else:
            continue
        for shape in candidates:
            if shape not in shapes and not cmds.getAttr(shape + ".intermediateObject"):
                shapes.append(shape)
    return shapes


def export_reference(cmds, target):
    target = Path(target)
    if target.exists():
        raise RuntimeError("参考模型文件已存在，本工具不会覆盖它。")
    previous = cmds.ls(selection=True, long=True, flatten=False) or []
    meshes = selected_meshes(cmds)
    if not meshes:
        raise ValueError("请先选中一个或多个多边形模型（或模型组）。")
    _ensure_obj(cmds)
    try:
        # Use exact DAG shape paths so no unselected sibling mesh is exported.
        cmds.select(meshes, replace=True, noExpand=True)
        cmds.file(str(target).replace("\\", "/"), type="OBJexport",
                  options=EXPORT_OPTIONS, exportSelected=True,
                  preserveReferences=False, force=False)
    finally:
        if previous:
            cmds.select(previous, replace=True, noExpand=True)
        else:
            cmds.select(clear=True)
    verts, faces = inspect_obj(target)
    return len(meshes), verts, faces





def parse_obj(source):
    points, uv, normals = [], [], []
    objects = {}
    obj = group = ""

    def index(token, size):
        i = int(token)
        k = i - 1 if i > 0 else size + i
        if not 0 <= k < size:
            raise ValueError("索引越界")
        return k

    with Path(source).open("rb") as stream:
        for line_no, line in enumerate(stream, 1):
            fields = line.partition(b"#")[0].split()
            if not fields:
                continue
            tag = fields[0]
            try:
                if tag in (b"v", b"vt", b"vn"):
                    size = 2 if tag == b"vt" else 3
                    v = tuple(map(float, fields[1:size+1]))
                    if len(v) != size or not all(abs(x) < 3.4e38 for x in v):
                        raise ValueError("坐标非法")
                    if tag == b"vn" and not any(v):
                        raise ValueError("零法线")
                    (points if tag == b"v" else uv if tag == b"vt" else normals).append(v)
                elif tag in (b"g", b"o"):
                    name = b"_".join(fields[1:]).decode("utf8", "replace")
                    if tag == b"o":
                        obj, group = name, ""
                    else:
                        group = name
                elif tag == b"f":
                    verts, tex, norm = [], [], []
                    for token in fields[1:]:
                        parts = token.split(b"/")
                        if len(parts) > 3:
                            raise ValueError("面格式非法")
                        verts.append(index(parts[0], len(points)))
                        if len(parts)>1 and parts[1]:
                            tex.append(index(parts[1], len(uv)))
                        if len(parts)>2 and parts[2]:
                            norm.append(index(parts[2], len(normals)))
                    n = len(verts)
                    if n < 3 or len(set(verts)) != n or len(tex) not in (0,n) or len(norm) not in (0,n):
                        raise ValueError("面数据残缺或顶点重复")
                    objects.setdefault(obj or group, []).append((verts,tex,norm))
            except ValueError as exc:
                raise ValueError("OBJ 第 {} 行：{}".format(line_no, exc)) from exc
    if not objects:
        raise ValueError("OBJ 没有面")
    return points, uv, normals, objects


def shells(faces):
    # Union by shared vertex, within the OBJ object boundary.
    parent = {}
    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for verts, _, _ in faces:
        a = root(parent.setdefault(verts[0], verts[0]))
        for v in verts[1:]:
            parent[root(parent.setdefault(v, v))] = a
    groups = {}
    for face in faces:
        groups.setdefault(root(face[0][0]), []).append(face)
    return groups.values()


def coordinates(points, faces):
    ids = {v for face, _, _ in faces for v in face}
    return sorted(points[i] for i in ids)


def reference_names(path):
    names = {}
    points, _, _, objects = parse_obj(path)
    for name, faces in objects.items():
        if name:
            pts = coordinates(points, faces)
            names.setdefault((len(faces),len(pts)), []).append((name,pts))
    return names


def same_points(pts, other):
    from itertools import product
    from math import floor
    eps = 2e-6
    def near(a,b):
        return all(abs(x-y) <= eps for x,y in zip(a,b))
    if all(near(a,b) for a,b in zip(pts,other)):
        return True
    # Rounding can reorder equal X coordinates. Consume each candidate once.
    cells = {}
    for pt in other:
        cells.setdefault(tuple(floor(x/eps) for x in pt), []).append(pt)
    for pt in pts:
        center = tuple(floor(x/eps) for x in pt)
        for cell in product(*(range(v-1,v+2) for v in center)):
            pool = cells.get(cell)
            if pool:
                found = next((j for j,q in enumerate(pool) if near(pt,q)),None)
                if found is not None:
                    pool.pop(found)
                    break
        else:
            return False
    return True


def match_name(names, points, part):
    if not names:
        return None
    pts = coordinates(points, part)
    matches = [name for name, other in names.get((len(part),len(pts)), [])
               if same_points(pts,other)]
    return matches[0] if len(matches)==1 else None


def prepare_meshes(source, reference=None):
    points, uv, normals, objects = parse_obj(source)
    names = {}
    if "" in objects and reference and reference.is_file():
        names = reference_names(reference)
    batches = []
    for name, faces in objects.items():
        for part in ([faces] if name else shells(faces)):
            label = name or match_name(names,points,part)
            label = re.sub('[^A-Za-z0-9_]', '_', label or '').strip('_')
            if not label:
                label = 'Mesh_%03d' % (len(batches)+1)
            if label[0].isdigit():
                label = 'M_' + label
            batches.append((label, part))
    return points, uv, normals, batches


def import_result(cmds, source, reference=None, prepared=None):
    from maya.api import OpenMaya as om
    if not cmds.undoInfo(query=True, state=True):
        raise RuntimeError("请在 Maya 中启用撤销后再取回")
    points, uv, normals, batches = prepared or prepare_meshes(source, reference)
    ns = 'TG_RET_' + uuid.uuid4().hex[:10]
    chunk = "Blue TopoGun Import " + ns
    created = []
    cmds.undoInfo(openChunk=True, chunkName=chunk)
    try:
        try:
            cmds.namespace(add=ns, parent=':')
            group = cmds.createNode('transform', name=':'+ns+'_GRP')
            for label, faces in batches:
                vertices, textures = {}, {}
                counts, ids, uv_counts, uv_ids = [], [], [], []
                vectors, normal_faces, normal_ids = [], [], []
                for i, (vs, ts, ns_ids) in enumerate(faces):
                    counts.append(len(vs))
                    ids.extend(vertices.setdefault(v, len(vertices)) for v in vs)
                    uv_counts.append(len(ts))
                    uv_ids.extend(textures.setdefault(t, len(textures)) for t in ts)
                    for v, normal in zip(vs, ns_ids):
                        vectors.append(om.MVector(*normals[normal]).normal())
                        normal_faces.append(i)
                        normal_ids.append(vertices[v])
                obj = cmds.createNode('transform', name=':'+ns+':'+label, parent=group)
                sel = om.MSelectionList()
                sel.add(obj)
                fn = om.MFnMesh()
                fn.create([om.MPoint(*points[v]) for v in vertices], counts, ids,
                          parent=sel.getDependNode(0))
                if fn.numPolygons != len(counts) or fn.numVertices != len(vertices):
                    raise ValueError("Maya 改写了拓扑，请检查非流形或退化面")
                if textures:
                    fn.setUVs([uv[t][0] for t in textures], [uv[t][1] for t in textures])
                    fn.assignUVs(uv_counts, uv_ids)
                if vectors:
                    fn.setFaceVertexNormals(vectors, normal_faces, normal_ids)
                shape = cmds.rename(fn.fullPathName(), ':'+ns+':'+label+'Shape')
                cmds.sets(shape, edit=True, forceElement=':initialShadingGroup')
                created.append(obj)
            cmds.select(created, replace=True)
        finally:
            cmds.undoInfo(closeChunk=True)
    except Exception:
        if cmds.undoInfo(query=True, undoName=True) == chunk:
            cmds.undo()
        raise
    return created


def get_option(cmds, key, fallback=""):
    return cmds.optionVar(query=key) if cmds.optionVar(exists=key) else fallback


def detect_exe(cmds):
    saved = get_option(cmds, EXE_OPTION)
    candidates = [saved, r"D:\topogun\TopoGun.exe", shutil.which("topogun.exe") or ""]
    for env in ("ProgramFiles", "ProgramFiles(x86)"):
        root = os.environ.get(env)
        if root:
            for name in ("TopoGun 3", "TopoGun3", "TopoGun 3 RC2", "TopoGun 3 Beta"):
                candidates.extend(str(Path(root) / name / exe)
                                  for exe in ("topogun.exe", "TopoGun.exe", "TopoGun64.exe"))
    for p in candidates:
        if p and Path(p).is_file():
            return str(Path(p))
    return ""



import ctypes as ct
import hashlib, base64, re, threading
PS = r"""$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.Encoding]::UTF8
Add-Type -AssemblyName UIAutomationClient
$a=[Windows.Automation.AutomationElement]
$r=$a::FromHandle([intptr][long]$env:BLUE_HWND)
if($r.Current.ProcessId -ne [int]$env:BLUE_PID -or $r.Current.ClassName -ne 'TopoGun'){throw 'Wrong window'}
function findtg($property,$value){$r.FindFirst(4,[Windows.Automation.PropertyCondition]::new($property,$value))}
if($env:BLUE_CMD -eq 'verify'){
$r.FindAll(4,[Windows.Automation.Condition]::TrueCondition)|ForEach-Object {if($_.Current.ControlType.ProgrammaticName -eq 'ControlType.TreeItem'){$_.Current.Name}}
exit
}
if($env:BLUE_CMD -eq 'check'){
$r.FindAll(4,[Windows.Automation.Condition]::TrueCondition)|ForEach-Object {if($_.Current.ControlType.ProgrammaticName -eq 'ControlType.Text' -and $_.Current.Name.Contains([char]10)){$_.Current.Name}}
exit
}
Add-Type 'using System; using System.Runtime.InteropServices; public class TGWin { [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h,int m,int w,int l); [DllImport("user32.dll")] public static extern bool ScreenToClient(IntPtr h,ref long pt); }'
function hit($w,$name){
$e=$w.FindFirst(4,[Windows.Automation.PropertyCondition]::new($a::NameProperty,$name))
if(!$e -or !$e.Current.IsEnabled -or $e.Current.IsOffscreen){throw 'File menu unavailable'}
$b=$e.Current.BoundingRectangle
$h=[intptr]$w.Current.NativeWindowHandle
[long]$pt=([long]($b.Y+$b.Height/2) -shl 32) -bor ([long]($b.X+$b.Width/2) -band 4294967295)
[void][TGWin]::ScreenToClient($h,[ref]$pt)
$l=(($pt -shr 16) -band 0xffff0000) -bor ($pt -band 65535)
foreach($m in 512,513,514){[void][TGWin]::PostMessage($h,$m,[int]($m -eq 513),$l)}
}

$id='fileMenu.'+$env:BLUE_CMD
function readyItem {
    $it=findtg $a::AutomationIdProperty $id
    if($it -and !$it.Current.IsOffscreen -and $it.Current.BoundingRectangle.Width -gt 0){return $it}
}
for($attempt=0;$attempt -lt 3;$attempt++){
    $item=readyItem
    if(!$item){
        if(!$r.Current.IsEnabled){exit 22}
        if(findtg $a::NameProperty '文件'){hit $r '文件'}else{hit $r 'File'}
    }
    for($i=0;$i -lt 16;$i++){
        Start-Sleep -Milliseconds 125
        $item=readyItem
        if($item -and $item.Current.IsEnabled){break}
    }
    if($item){break}
}
if(!$item){exit 20}
if(!$item.Current.IsEnabled){exit 21}
if(!$r.Current.IsEnabled){exit 22}
$item.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
"""
def windows(parent=0):
    u=ct.windll.user32
    out=[]
    @ct.WINFUNCTYPE(ct.c_bool,ct.c_void_p,ct.c_void_p)
    def visit(h,_):
        if u.IsWindowVisible(h):
            t=ct.create_unicode_buffer(1024)
            b=ct.create_unicode_buffer(256)
            p=ct.c_uint()
            u.GetWindowThreadProcessId(h,ct.byref(p))
            u.GetClassNameW(h,b,256)
            u.GetWindowTextW(h,t,1024)
            out.append((h,p.value,b.value,t.value))
        return True
    if parent:
        u.EnumChildWindows(parent,visit,0)
    else:
        u.EnumWindows(visit,0)
    return out

def targets():
    return [(h,p,t) for h,p,b,t in windows() if b.startswith("Qt") and t.startswith("TopoGun 3 ")]

def dialog_title(command, title):
    title = re.sub(r"[^a-z0-9一-龥]", "", title.lower())
    aliases = {
        "loadReference": ("loadreferencemesh", "loadreference", "加载参考网格", "加载参照网格", "载入参考网格", "加载参考模型", "打开参考网格", "导入参考网格", "載入參考網格"),
        "exportMesh": ("exportmesh", "导出网格", "导出模型", "匯出網格"),
        "loadMesh": ("loadmesh", "加载网格", "载入网格")
    }
    for name in aliases[command]:
        if title in (name, name+"obj") or re.fullmatch(r"topogun[0-9]*"+name, title) or re.fullmatch(name+r"topogun[0-9]*", title):
            return True
    return False


def ready_window(target):
    h,p,_ = target
    u=ct.windll.user32
    deadline=time.monotonic()+15
    restored=False
    while time.monotonic()<deadline:
        if not any(w[:2]==(h,p) for w in targets()):
            raise RuntimeError("目标 TopoGun 窗口已关闭")
        if u.IsWindowEnabled(h) and not u.IsHungAppWindow(h):
            if not u.IsIconic(h):
                return
            if not restored:
                u.ShowWindowAsync(h,9)
                restored=True
                time.sleep(.5)
        time.sleep(.15)
    raise RuntimeError("TopoGun 忙碌或有未处理弹窗，请还原窗口并检查启动提示。")


def action(target,cmd,path=None):
    h,p,_=target
    u=ct.windll.user32
    ready_window(target)
    previous={k for k,pid,b,t in windows() if pid==p and b=="#32770"}
    if path is not None and previous:
        raise RuntimeError("TopoGun 已有对话框，请先手动处理。")
    env=os.environ.copy()
    env.update(BLUE_CMD=cmd,BLUE_PID=str(p),BLUE_HWND=str(h))
    proc=subprocess.Popen([os.path.join(env['SYSTEMROOT'],'System32','WindowsPowerShell','v1.0','powershell.exe'),
        '-NoProfile','-NonInteractive','-EncodedCommand',base64.b64encode(PS.encode('utf-16le')).decode()],
        creationflags=subprocess.CREATE_NO_WINDOW,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        if path is None:
            data,err=proc.communicate(timeout=12)
            if proc.returncode: raise RuntimeError('读取 TopoGun 状态失败')
            return data.decode('utf8','replace').splitlines()
        title={'loadReference':'Load Reference Mesh','exportMesh':'Export Mesh','loadMesh':'Load Mesh'}[cmd]
        deadline=time.monotonic()+35
        detail="菜单已调用，未出现文件窗口"
        while time.monotonic()<deadline:
            if not u.IsWindow(h):
                raise RuntimeError("TopoGun 窗口已关闭")
            opened=[(k,t) for k,pid,b,t in windows() if pid==p and b=='#32770' and k not in previous]
            dialogs=[k for k,t in opened if dialog_title(cmd,t) and u.GetAncestor(k,3)==u.GetAncestor(h,3)]
            if len(opened)>1:
                raise RuntimeError("检测到多个 TopoGun 对话框，请手动处理")
            if opened:
                detail="文件名控件未就绪" if dialogs else "未识别的对话框："+opened[0][1][:80]
            if len(dialogs)==1:
                d=dialogs[0]
                edits=[k for k,_,b,_ in windows(d) if b=='Edit' and u.GetDlgCtrlID(k) in (1001,1148)]
                ok=u.GetDlgItem(d,1)
                if len(edits)==1 and ok and u.IsWindowEnabled(edits[0]):
                    time.sleep(.35)
                    if not u.IsChild(d,edits[0]) or not u.IsChild(d,ok): continue
                    if not any(k==d and pid==p and dialog_title(cmd,t) for k,pid,b,t in windows()): continue
                    name=str(Path(path).resolve())
                    if cmd=='exportMesh' and Path(name).exists(): raise RuntimeError("结果文件已存在")
                    result=ct.c_size_t()
                    def send(m,w,l):
                        if not u.SendMessageTimeoutW(edits[0],m,w,l,2,2000,ct.byref(result)):
                            raise RuntimeError("文件名控件无响应")
                    send(12,0,name)
                    buf=ct.create_unicode_buffer(2048)
                    send(13,2048,buf)
                    if buf.value!=name: raise RuntimeError("文件名未通过核对")
                    u.PostMessageW(ok,245,0,0)
                    for j in range(1200):
                        if not u.IsWindow(h): raise RuntimeError("TopoGun 已退出或窗口已关闭")
                        if not u.IsWindowVisible(d) and u.IsWindowEnabled(h): return
                        time.sleep(.1)
                    raise RuntimeError("TopoGun 仍在处理，请检查弹窗")
            if proc.poll() not in (None,0) and not opened:
                reason={20:"文件菜单未展开，已尝试三次",21:"菜单项不可用，请检查可编辑网格",22:"TopoGun 有弹窗"}.get(proc.returncode,"菜单调用失败，请检查窗口、权限及界面语言")
                raise RuntimeError(title+" · "+reason)
            time.sleep(.1)
        raise RuntimeError(title+" · "+detail+"。请检查 TopoGun。")
    finally:
        try: proc.communicate(timeout=2)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.communicate()

def transfer(target,cmd,path):
    action(target,cmd,path)
    if cmd=='loadReference':
        deadline = time.monotonic()+120
        while time.monotonic() < deadline:
            if not any(w[:2]==target[:2] for w in targets()):
                raise RuntimeError("目标窗口已关闭")
            try:
                if path.stem in action(target,'verify'): return
            except (RuntimeError, subprocess.TimeoutExpired):
                pass
            time.sleep(1)
        raise RuntimeError("未在 TopoGun 场景树中确认 "+path.stem)
    stable=StableFile()
    for _ in range(300):
        if stable.ready(path):
            inspect_obj(path)
            return
        time.sleep(.4)
    raise RuntimeError("未检测到完整的 OBJ")

def digest(path):
    sha=hashlib.sha256()
    with open(path,'rb') as f:
        for line in f:
            if not line.lstrip().startswith(b'#'): sha.update(line.strip()+b"\n")
    return sha.hexdigest()
def _build_dialog():
    cmds = _maya()
    try:
        from PySide6 import QtCore, QtGui, QtWidgets
        from shiboken6 import wrapInstance
    except ImportError:
        from PySide2 import QtCore, QtGui, QtWidgets
        from shiboken2 import wrapInstance
    from maya import OpenMayaUI
    from maya.api import OpenMaya

    class BridgeDialog(QtWidgets.QDialog):
        def __init__(self, parent):
            super().__init__(parent)
            self.setObjectName(OBJECT_NAME)
            self.setWindowTitle("Blue Maya ↔ TopoGun 3 Bridge")
            self.setMinimumWidth(330)
            self.loaded=False
            self.job=None
            self.seen={}
            self.processed=None
            self.watch=QtCore.QTimer(self)
            self.watch.setInterval(200)
            self.watch.timeout.connect(self.finish)
            self.setSizeGripEnabled(True)
            self.session = None
            self.monitor = StableFile()
            self.armed = False
            self.timer = QtCore.QTimer(self)
            self.timer.setInterval(1000)
            self.timer.timeout.connect(self.poll_result)
            self.callbacks = []
            self.base = Path(get_option(cmds, DIR_OPTION,
                  str(Path(cmds.internalVar(userAppDir=True)) / "Blue_TopoGun_Bridge")))

            layout = QtWidgets.QVBoxLayout(self)
            layout.setContentsMargins(9, 9, 9, 9)
            layout.setSpacing(5)
            title = QtWidgets.QLabel("MAYA  ↔  TOPOGUN 3")
            title.setStyleSheet("font-weight:bold;color:#7DC6FF;padding:3px")
            layout.addWidget(title)
            self.send = QtWidgets.QPushButton("①  发送到 TopoGun 3")
            self.receive = QtWidgets.QPushButton("②  从 TopoGun 3 取回")
            self.auto = QtWidgets.QPushButton("③  自动往返 · 发送并监测导出")
            for button, callback in ((self.send, self.send_reference),
                                      (self.receive, self.receive_result),
                                      (self.auto, self.auto_roundtrip)):
                button.setMinimumHeight(36)
                button.clicked.connect(callback)
                layout.addWidget(button)
            row = QtWidgets.QHBoxLayout()
            for label, callback in (("复制参考路径", lambda: self.copy_path("reference.obj")),
                                    ("复制取回路径", lambda: self.copy_path("retopo.obj")),
                                    ("打开交换目录", self.open_folder)):
                b = QtWidgets.QPushButton(label)
                b.clicked.connect(callback)
                row.addWidget(b)
            layout.addLayout(row)
            row2 = QtWidgets.QHBoxLayout()
            for label, callback in (("设置 TopoGun 路径", self.pick_exe),
                                    ("设置交换文件夹", self.pick_folder)):
                b = QtWidgets.QPushButton(label)
                b.clicked.connect(callback)
                row2.addWidget(b)
            layout.addLayout(row2)
            self.path_label = QtWidgets.QLabel("尚未发送参考模型")
            self.path_label.setWordWrap(True)
            self.path_label.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
            layout.addWidget(self.path_label)
            self.status = QtWidgets.QLabel("就绪 · 选择模型后发送；原始高模不会被替换。")
            self.status.setTextFormat(QtCore.Qt.PlainText)
            self.status.setWordWrap(True)
            self.status.setStyleSheet("color:#b8c6d4;padding:5px")
            layout.addWidget(self.status)
            foot = QtWidgets.QLabel("v{} | OBJ 本地交换 · 不联网".format(VERSION))
            foot.setStyleSheet("color:#87949e;font-size:10px")
            layout.addWidget(foot)
            for event in (OpenMaya.MSceneMessage.kBeforeNew, OpenMaya.MSceneMessage.kBeforeOpen):
                self.callbacks.append(OpenMaya.MSceneMessage.addCallback(event, self.scene_changing))

        def tell(self, msg, error=False):
            self.status.setText(msg)
            self.status.setStyleSheet("color:{};padding:5px".format("#FF9D95" if error else "#b8c6d4"))
            if error:
                cmds.warning("[Blue TopoGun Bridge] " + msg)

        def pick_exe(self):
            found = detect_exe(cmds)
            result = QtWidgets.QFileDialog.getOpenFileName(
                self, "选择 TopoGun 3 程序", str(Path(found).parent) if found else "",
                "TopoGun executable (*.exe);;All files (*)")[0]
            if result:
                cmds.optionVar(stringValue=(EXE_OPTION, result))
                self.tell("已记录 TopoGun 路径：" + result)
            return result

        def pick_folder(self):
            result = QtWidgets.QFileDialog.getExistingDirectory(self, "选择交换文件夹", str(self.base))
            if result:
                self.base = Path(result)
                cmds.optionVar(stringValue=(DIR_OPTION, result))
                self.tell("新会话将保存到：" + result)

        def open_folder(self):
            try:
                folder = self.session or self.base
                folder.mkdir(parents=True, exist_ok=True)
                QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(str(folder)))
            except OSError as exc:
                self.tell(str(exc), True)

        def copy_path(self, name):
            if self.session is None:
                self.tell("请先发送一个参考模型。", True)
                return
            path = str(self.reference if name=="reference.obj" else self.session / name)
            QtWidgets.QApplication.clipboard().setText(path)
            self.tell("已复制：" + path)

        def choose(self):
            choices=targets()
            if not choices:
                exe=detect_exe(cmds) or self.pick_exe()
                return exe or None
            if len(choices)==1: return choices[0]
            names=[str(p)+"  "+t for h,p,t in choices]
            name,ok=QtWidgets.QInputDialog.getItem(self,"选择 TopoGun","请选择空白目标窗口（进程号）",names,0,False)
            if ok: return choices[names.index(name)]

        def run(self,cmd,path,auto=False):
            if self.job: return
            session=self.session
            target=getattr(self, "target", None)
            box=[]
            self.job=(box,session,cmd,path,auto)
            self.timer.stop()
            for b in (self.send,self.receive,self.auto): b.setEnabled(False)
            self.tell("正在连接 TopoGun，请勿操作其菜单…")
            cancel = self.cancel = threading.Event()
            reference = self.reference if session else None
            known = {key for key, nodes in self.seen.items() if all(cmds.objExists(n) for n in nodes)}
            if cmd=="read":
                self.tell("正在检查并解析 OBJ…")
            elif isinstance(target, str):
                self.tell("正在启动 TopoGun，若出现启动提示请处理，随后将自动发送…")
            def worker():
                nonlocal target
                try:
                    if cmd=="read":
                        if reference and path.resolve()==reference.resolve():
                            raise ValueError("不能取回参考文件")
                        source=copy_stable_obj(path,session)
                        key=digest(source)
                        if cancel.is_set(): return
                        prepared=None if key in known else prepare_meshes(source,reference)
                        box.append((key,prepared))
                        return
                    if isinstance(target, str):
                        if targets():
                            raise RuntimeError("发现新窗口，请重新选择目标")
                        proc = subprocess.Popen([target], cwd=str(Path(target).parent))
                        deadline = time.monotonic()+100
                        while not cancel.wait(.25):
                            if proc.poll() is not None:
                                raise RuntimeError("启动进程退出，请检查 TopoGun")
                            if time.monotonic() > deadline:
                                raise RuntimeError("启动超时，请检查启动提示")
                            matches = [w for w in targets() if w[1]==proc.pid]
                            if len(matches)==1 and ct.windll.user32.IsWindowEnabled(matches[0][0]):
                                candidate = matches[0]
                                if cancel.wait(1): return
                                try:
                                    action(candidate, 'verify')
                                except (RuntimeError, subprocess.TimeoutExpired):
                                    continue
                                if not ct.windll.user32.IsWindowEnabled(candidate[0]):
                                    continue
                                target = candidate
                                break
                    if cancel.is_set(): return
                    if cmd=='exportMesh' and session.name not in action(target,'verify'):
                        raise RuntimeError("当前场景树找不到本次参考，请核对 TopoGun 工程")
                    if cancel.is_set(): return
                    transfer(target,cmd,path)
                    box.append(target)
                    return

                except Exception as exc: box.append(str(exc))
            threading.Thread(target=worker,daemon=True).start()
            self.watch.start()

        def finish(self):
            if not self.job: return
            box,session,cmd,path,auto=self.job
            if not box: return
            self.watch.stop()
            self.job=None
            for b in (self.send,self.receive,self.auto): b.setEnabled(True)
            if session!=self.session: return
            if isinstance(box[0], str):
                self.tell("未确认传输："+box[0],True)
            elif cmd=="read":
                key, prepared = box.pop()
                try:
                    if prepared is None:
                        self.tell("本次结果已取回，跳过重复版本。")
                    else:
                        nodes = import_result(cmds,path,prepared=prepared)
                        self.seen[key] = nodes
                        self.tell("已取回 {} 个网格 · Ctrl+Z 可撤销。{}".format(
                            len(nodes), "仍在监测 retopo.obj。" if self.armed else ""))
                except Exception as exc:
                    self.tell("重建网格失败："+str(exc),True)
            elif cmd=='loadReference':
                self.target=box[0]
                self.loaded=True
                if auto:
                    self.armed=True
                    self.processed=None
                    self.monitor=StableFile()
                    self.auto.setText("③  停止监测 · retopo.obj")
                    self.send.setEnabled(False)
                    self.timer.start()
                self.tell("已在 TopoGun 场景树确认 "+path.stem+"。完成拓扑后点取回。"+
                          ("也可导出至 retopo.obj 自动取回。" if auto else ""))
            else:
                self.import_file(path)
                return
            if self.armed:
                self.send.setEnabled(False)
                self.timer.start()

        def send_reference(self, checked=False, auto=False):
            if self.armed or self.job: return
            try:
                if not selected_meshes(cmds): raise ValueError("请先选择模型")
                target=self.choose()
                if not target: return
                folder=create_session(self.base)
                path=folder/(folder.name+".obj")
                export_reference(cmds,path)
                self.session,self.target,self.reference=folder,target,path
                self.loaded=False
                self.seen.clear()
                self.path_label.setText(str(folder))
                self.run('loadReference',path,auto)
            except Exception as exc: self.tell(str(exc),True)

        def receive_result(self):
            if self.loaded and self.session:
                self.run('exportMesh',self.session/("return_"+uuid.uuid4().hex[:10]+".obj"))
            else:
                path=QtWidgets.QFileDialog.getOpenFileName(self,"手动取回 OBJ",str(self.session or self.base),"OBJ (*.obj)")[0]
                if path: self.import_file(path)

        def auto_roundtrip(self):
            if self.armed:
                self.stop_monitor()
                self.tell("自动取回已停止，仍可手动点击②。")
            else:
                self.send_reference(auto=True)

        def stop_monitor(self):
            self.timer.stop()
            self.armed = False
            self.auto.setText("③  自动往返 · 发送并监测导出")
            self.send.setEnabled(True)

        def scene_changing(self, *args):
            if self.job:
                self.cancel.set()
                self.watch.stop()
                self.job=None
                self.receive.setEnabled(True)
                self.auto.setEnabled(True)
            self.seen.clear()
            # Never import an old session into a new/opened scene unintentionally.
            self.stop_monitor()
            self.loaded=False
            self.session = None
            self.path_label.setText("场景已切换 · 无活动交换会话")
            self.tell("切换 Maya 场景后自动监测已停止。")

        def poll_result(self):
            if self.job or not self.armed or self.session is None:
                return
            path = self.session / "retopo.obj"
            if self.monitor.ready(path):
                if self.processed!=self.monitor.last and self.monitor.last==fingerprint(path):
                    self.processed=self.monitor.last
                    self.timer.stop()
                    self.import_file(path)


        def import_file(self, path):
            self.run("read", Path(path))

        def reject(self):
            self.close()

        def closeEvent(self, event):
            if self.job: self.cancel.set()
            self.job=None
            self.watch.stop()
            self.session=None
            self.stop_monitor()
            for cb in self.callbacks:
                try:
                    OpenMaya.MMessage.removeCallback(cb)
                except RuntimeError:
                    pass
            self.callbacks = []
            event.accept()

    main_ptr = OpenMayaUI.MQtUtil.mainWindow()
    if not main_ptr:
        raise RuntimeError("此工具需要 Maya 图形界面。")
    parent = wrapInstance(int(main_ptr), QtWidgets.QWidget)
    old = parent.findChild(QtWidgets.QDialog, OBJECT_NAME)
    if old:
        old.close()
        old.deleteLater()
    dialog = BridgeDialog(parent)
    dialog.show()
    dialog.raise_()
    dialog.activateWindow()
    return dialog


def show():
    global _ui
    _ui = _build_dialog()
    return _ui


def onMayaDroppedPythonFile(*args):
    """Drag this file into Maya's viewport, or call show() after importing it."""
    return show()


if __name__ == "__main__":
    show()

