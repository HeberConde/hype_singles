# -*- coding: utf-8 -*-
"""
Render Prep Tool (Maya + Arnold)
UI updated:
- Two-column layout (left: inputs + steps | right: log + big Run button)
- Run button always visible
"""

from __future__ import print_function

import os
import re
import math
import traceback

import maya.cmds as cmds
import pymel.core as pm

from maya.api import OpenMaya as om


# -------------------------
# Logging helpers
# -------------------------
def _nowarn_set_attr(attr, value):
    try:
        if cmds.objExists(attr):
            cmds.setAttr(attr, value)
    except Exception:
        pass

def _ui_log(ctl, msg):
    try:
        cmds.scrollField(ctl, e=True, insertText=str(msg) + "\n")
    except Exception:
        print(msg)


# -------------------------
# EDL parsing (CMX timecode)
# -------------------------
_TC_RE = re.compile(
    r"^\s*\d+\s+\S+\s+\S+\s+\S+\s+"
    r"(\d{2}:\d{2}:\d{2}:\d{2})\s+"
    r"(\d{2}:\d{2}:\d{2}:\d{2})\s+"
    r"(\d{2}:\d{2}:\d{2}:\d{2})\s+"
    r"(\d{2}:\d{2}:\d{2}:\d{2})"
)

def _tc_to_frames(tc, fps):
    hh, mm, ss, ff = [int(x) for x in tc.split(":")]
    return ((hh * 3600 + mm * 60 + ss) * fps) + ff

def parse_edl_frame_range(edl_path, fps=24):
    if not edl_path or not os.path.isfile(edl_path):
        raise RuntimeError("EDL not found: {}".format(edl_path))

    rec_ins = []
    rec_outs = []

    with open(edl_path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            m = _TC_RE.match(line)
            if not m:
                continue
            rec_in_tc = m.group(3)
            rec_out_tc = m.group(4)
            rec_ins.append(_tc_to_frames(rec_in_tc, fps))
            rec_outs.append(_tc_to_frames(rec_out_tc, fps))

    if not rec_ins or not rec_outs:
        raise RuntimeError("Could not parse any edit lines from EDL (unexpected format).")

    return min(rec_ins), max(rec_outs)


# -------------------------
# Camera helpers
# -------------------------
def _get_camera_shape(cam_name):
    if not cam_name or not cmds.objExists(cam_name):
        return None
    if cmds.nodeType(cam_name) == "camera":
        return cam_name
    shapes = cmds.listRelatives(cam_name, shapes=True, type="camera") or []
    return shapes[0] if shapes else None

def find_render_camera_transform(log_ctl=None):
    cams = cmds.ls(type="camera") or []
    transforms = []
    for c in cams:
        parents = cmds.listRelatives(c, parent=True, fullPath=False) or []
        if not parents:
            continue
        t = parents[0]
        if t.lower().endswith("_render"):
            transforms.append(t)

    transforms = sorted(set(transforms), key=lambda x: x.lower())

    if not transforms:
        if log_ctl:
            _ui_log(log_ctl, "[Camera] No camera ending with '_render' found.")
        return None

    if len(transforms) > 1 and log_ctl:
        _ui_log(log_ctl, "[Camera] Multiple *_render cameras found, using first:")
        for t in transforms:
            _ui_log(log_ctl, "  - {}".format(t))

    if log_ctl:
        _ui_log(log_ctl, "[Camera] Using: {}".format(transforms[0]))
    return transforms[0]


# -------------------------
# Frustum math (API 2.0)
# -------------------------
def _world_to_clip(point, world_to_clip_mat):
    p = point * world_to_clip_mat
    if abs(p.w) < 1e-8:
        return None
    return om.MPoint(p.x / p.w, p.y / p.w, p.z / p.w, 1.0)

def _compute_world_to_clip(cam_shape):
    sel = om.MSelectionList()
    sel.add(cam_shape)
    dag = sel.getDagPath(0)
    fn_cam = om.MFnCamera(dag)

    inclusive = dag.inclusiveMatrix()
    world_to_cam = inclusive.inverse()

    aspect = fn_cam.aspectRatio()
    near = fn_cam.nearClippingPlane
    far = fn_cam.farClippingPlane

    if fn_cam.isOrtho:
        w = fn_cam.orthoWidth
        h = w / aspect if aspect else w
        l, r = -w / 2.0, w / 2.0
        b, t = -h / 2.0, h / 2.0
        proj = om.MMatrix([
            [2.0/(r-l), 0, 0, -(r+l)/(r-l)],
            [0, 2.0/(t-b), 0, -(t+b)/(t-b)],
            [0, 0, -2.0/(far-near), -(far+near)/(far-near)],
            [0, 0, 0, 1]
        ])
    else:
        fov = fn_cam.horizontalFieldOfView()
        f = 1.0 / math.tan(fov / 2.0) if fov else 1.0
        proj = om.MMatrix([
            [f, 0, 0, 0],
            [0, f*aspect, 0, 0],
            [0, 0, (far+near)/(near-far), (2*far*near)/(near-far)],
            [0, 0, -1, 0],
        ])

    return world_to_cam * proj


# -------------------------
# Steps
# -------------------------
def step_set_frame_range_from_edl(edl_path, fps, map_start_to_1001, start_frame_1001, log_ctl=None):
    start, end = parse_edl_frame_range(edl_path, fps=fps)

    if map_start_to_1001:
        base = int(start_frame_1001)
        delta = base - start
        start += delta
        end += delta

    cmds.playbackOptions(min=start, max=end)
    cmds.playbackOptions(animationStartTime=start, animationEndTime=end)

    _nowarn_set_attr("defaultRenderGlobals.startFrame", start)
    _nowarn_set_attr("defaultRenderGlobals.endFrame", end)

    if log_ctl:
        _ui_log(log_ctl, "[FrameRange] start={} end={} (fps={})".format(start, end, fps))
    return start, end


def step_load_all_references(ignore_broken=True, log_ctl=None):
    refs = cmds.ls(type="reference") or []
    refs = [r for r in refs if r not in ("sharedReferenceNode",)]

    skipped = 0
    for r in refs:
        try:
            if cmds.referenceQuery(r, isLoaded=True):
                continue
            cmds.file(loadReference=r)
        except Exception:
            skipped += 1
            if not ignore_broken:
                raise
            if log_ctl:
                _ui_log(log_ctl, "[Refs] Skipped broken/unloadable ref node: {}".format(r))

    if log_ctl:
        _ui_log(log_ctl, "[Refs] Completed (skipped broken: {})".format(skipped))


def step_enable_fur_on_master_ctrl(log_ctl=None):
    masters = cmds.ls("*_master_CTRL", type="transform") or []
    patt = re.compile(r"(fur|yeti|groom|hair|cache)", re.IGNORECASE)
    changed = 0

    for m in masters:
        attrs = cmds.listAttr(m, userDefined=True) or []
        for a in attrs:
            if not patt.search(a):
                continue
            plug = "{}.{}".format(m, a)
            try:
                atype = cmds.getAttr(plug, type=True)
                if atype in ("bool", "long", "short", "byte"):
                    cmds.setAttr(plug, 1)
                    changed += 1
            except Exception:
                pass

    if log_ctl:
        _ui_log(log_ctl, "[FUR] master_CTRL nodes: {} | attrs enabled: {}".format(len(masters), changed))


def step_visibility_by_frustum(cam_transform, at_frame, log_ctl=None):
    cam_shape = _get_camera_shape(cam_transform)
    if not cam_shape:
        raise RuntimeError("Camera not found/invalid: {}".format(cam_transform))

    cmds.currentTime(at_frame, edit=True)
    world_to_clip = _compute_world_to_clip(cam_shape)

    shapes = cmds.ls(type=("mesh", "nurbsSurface", "subdiv", "gpuCache")) or []
    transforms = set()
    for s in shapes:
        t = cmds.listRelatives(s, parent=True, fullPath=True) or []
        if t:
            transforms.add(t[0])

    hidden = 0
    total = 0

    for t in sorted(transforms):
        try:
            if not cmds.getAttr(t + ".visibility"):
                continue
        except Exception:
            continue

        total += 1
        try:
            bb = cmds.exactWorldBoundingBox(t)
            cx = (bb[0] + bb[3]) * 0.5
            cy = (bb[1] + bb[4]) * 0.5
            cz = (bb[2] + bb[5]) * 0.5

            clip = _world_to_clip(om.MPoint(cx, cy, cz, 1.0), world_to_clip)
            if clip is None:
                continue

            inside = (-1.0 <= clip.x <= 1.0) and (-1.0 <= clip.y <= 1.0) and (-1.0 <= clip.z <= 1.0)
            if not inside:
                cmds.setAttr(t + ".visibility", 0)
                hidden += 1
        except Exception:
            pass

    if log_ctl:
        _ui_log(log_ctl, "[Frustum] Camera={} Frame={} | hidden {} / {} transforms".format(cam_transform, at_frame, hidden, total))


def step_mash_connect_camera(cam_transform, log_ctl=None):
    cam_shape = _get_camera_shape(cam_transform)
    if not cam_shape:
        raise RuntimeError("Camera not found/invalid: {}".format(cam_transform))

    node_types = ["MASH_Visibility", "MASH_VisibilityNode", "MASH_Vis"]
    nodes = []
    for nt in node_types:
        nodes.extend(cmds.ls(type=nt) or [])

    if not nodes:
        for n in (cmds.ls() or []):
            if "MASH" not in n.upper():
                continue
            for a in ("camera", "frustumCamera", "renderCamera"):
                if cmds.attributeQuery(a, node=n, exists=True):
                    nodes.append(n)
                    break

    connected = 0
    scanned = 0
    cam_msg = cam_shape + ".message"

    for n in sorted(set(nodes)):
        scanned += 1
        for a in ("camera", "frustumCamera", "renderCamera"):
            if not cmds.attributeQuery(a, node=n, exists=True):
                continue
            dst = "{}.{}".format(n, a)
            try:
                conns = cmds.listConnections(dst, s=True, d=False, p=True) or []
                for c in conns:
                    try:
                        cmds.disconnectAttr(c, dst)
                    except Exception:
                        pass
                cmds.connectAttr(cam_msg, dst, force=True)
                connected += 1
                break
            except Exception:
                pass

    if log_ctl:
        _ui_log(log_ctl, "[MASH] scanned={} | camera connected={}".format(scanned, connected))


def step_report_missing_ass(log_ctl=None):
    standins = cmds.ls(type="aiStandIn") or []
    missing = []

    for s in standins:
        try:
            dso = cmds.getAttr(s + ".dso")
            if dso and not os.path.exists(dso):
                missing.append((s, dso))
        except Exception:
            pass

    if log_ctl:
        if not missing:
            _ui_log(log_ctl, "[ASS] OK: no missing .ass files in aiStandIn")
        else:
            _ui_log(log_ctl, "[ASS] MISSING:")
            for n, p in missing:
                _ui_log(log_ctl, "  - {} -> {}".format(n, p))


def step_add_skydome(log_ctl=None):
    existing = cmds.ls(type="aiSkyDomeLight") or []
    if existing:
        if log_ctl:
            _ui_log(log_ctl, "[Skydome] already exists: {}".format(existing[0]))
        return

    t = cmds.createNode("transform", name="skydomeLight1")
    s = cmds.createNode("aiSkyDomeLight", name="skydomeLightShape1", parent=t)
    _nowarn_set_attr(s + ".intensity", 1.0)

    if log_ctl:
        _ui_log(log_ctl, "[Skydome] created: {}".format(t))


def step_set_resolution(width=1470, height=625, log_ctl=None):
    _nowarn_set_attr("defaultResolution.width", width)
    _nowarn_set_attr("defaultResolution.height", height)
    _nowarn_set_attr("defaultResolution.pixelAspect", 1.0)
    _nowarn_set_attr("defaultResolution.lockDeviceAspectRatio", 0)
    if log_ctl:
        _ui_log(log_ctl, "[Resolution] {}x{} (lockDeviceAspectRatio=OFF)".format(width, height))


def step_set_arnold_quality(aa, diff_samp, spec_samp, trans_samp, vol_samp,
                            diff_depth, spec_depth, trans_depth, vol_depth,
                            total_depth, log_ctl=None):
    opts = "defaultArnoldRenderOptions"
    if not cmds.objExists(opts):
        raise RuntimeError("Arnold not found: defaultArnoldRenderOptions node missing.")

    for attr, val in [
        ("AASamples", aa),
        ("GIDiffuseSamples", diff_samp),
        ("GISpecularSamples", spec_samp),
        ("GITransmissionSamples", trans_samp),
        ("GIVolumeSamples", vol_samp),
    ]:
        if cmds.attributeQuery(attr, node=opts, exists=True):
            cmds.setAttr("{}.{}".format(opts, attr), int(val))

    depth_pairs = [
        ("GIDiffuseDepth", diff_depth),
        ("GISpecularDepth", spec_depth),
        ("GITransmissionDepth", trans_depth),
        ("GIVolumeDepth", vol_depth),
        ("totalRayDepth", total_depth),
        ("GIReflectionDepth", spec_depth),
    ]
    for attr, val in depth_pairs:
        if cmds.attributeQuery(attr, node=opts, exists=True):
            cmds.setAttr("{}.{}".format(opts, attr), int(val))

    if log_ctl:
        _ui_log(log_ctl, "[Arnold] AA={} DiffS={} SpecS={} TransS={} VolS={} | DiffD={} SpecD={} TransD={} VolD={} TotalD={}".format(
            aa, diff_samp, spec_samp, trans_samp, vol_samp,
            diff_depth, spec_depth, trans_depth, vol_depth, total_depth
        ))


def infer_seq_shot_from_path(scene_path):
    p = scene_path.replace("\\", "/")
    seq = None
    shot = None
    m_seq = re.search(r"(SEQ[_\-]?\d+)", p, re.IGNORECASE)
    if m_seq:
        seq = m_seq.group(1).upper().replace("-", "_")
    m_sh = re.search(r"(SH[_\-]?\d+)", p, re.IGNORECASE)
    if m_sh:
        shot = m_sh.group(1).upper().replace("-", "_")
    return seq, shot

def ensure_dir(path):
    if not os.path.isdir(path):
        os.makedirs(path, exist_ok=True)

def step_set_output_path(task_name, root_override, log_ctl=None):
    scene_path = cmds.file(q=True, sn=True) or ""
    if not scene_path:
        raise RuntimeError("Scene must be saved first (no scene path).")

    seq, shot = infer_seq_shot_from_path(scene_path)
    scene_dir = os.path.dirname(scene_path)

    task = (task_name or "").strip() or os.path.basename(scene_dir)
    root = root_override.strip().replace("\\", "/") if root_override and root_override.strip() else os.path.join(scene_dir, "renders").replace("\\", "/")

    parts = [root]
    if seq:
        parts.append(seq)
    if shot:
        parts.append(shot)
    parts.append(task)

    out_dir = os.path.join(*parts).replace("\\", "/")
    ensure_dir(out_dir)

    prefix = out_dir.replace("\\", "/") + "/<Scene>/<Layer>/<RenderPass>/<RenderPass>"
    if cmds.objExists("defaultRenderGlobals.imageFilePrefix"):
        cmds.setAttr("defaultRenderGlobals.imageFilePrefix", prefix, type="string")

    if log_ctl:
        _ui_log(log_ctl, "[Output] dir: {}".format(out_dir))
        _ui_log(log_ctl, "[Output] imageFilePrefix set")

    return out_dir

def step_set_mid_frame(start, end, log_ctl=None):
    mid = int((start + end) / 2)
    cmds.currentTime(mid, edit=True)
    if log_ctl:
        _ui_log(log_ctl, "[MidFrame] currentTime -> {}".format(mid))
    return mid

def step_save_versioned_ma(save_in_versions_folder=True, log_ctl=None):
    scene_path = cmds.file(q=True, sn=True) or ""
    if not scene_path:
        raise RuntimeError("Scene must be saved first (no scene path).")

    scene_dir = os.path.dirname(scene_path)
    base = os.path.basename(scene_path)

    name, ext = os.path.splitext(base)
    name_nover = re.sub(r"_v\d{3,}$", "", name, flags=re.IGNORECASE)

    out_dir = os.path.join(scene_dir, "versions") if save_in_versions_folder else scene_dir
    ensure_dir(out_dir)

    existing = []
    for f in os.listdir(out_dir):
        if not f.lower().endswith(".ma"):
            continue
        fn, _ = os.path.splitext(f)
        m = re.match(re.escape(name_nover) + r"_v(\d{3,})$", fn, re.IGNORECASE)
        if m:
            existing.append(int(m.group(1)))

    next_v = (max(existing) + 1) if existing else 1
    new_name = "{}_v{:03d}.ma".format(name_nover, next_v)
    new_path = os.path.join(out_dir, new_name).replace("\\", "/")

    cmds.file(rename=new_path)
    cmds.file(save=True, type="mayaAscii")

    if log_ctl:
        _ui_log(log_ctl, "[Save] {}".format(new_path))

    return new_path


# -------------------------
# UI (Two Columns)
# -------------------------
_WIN = "renderPrepToolWin"

def render_prep_ui():
    if cmds.window(_WIN, exists=True):
        cmds.deleteUI(_WIN)

    win = cmds.window(_WIN, title="Render Prep Tool", widthHeight=(980, 650), sizeable=True)
    root = cmds.formLayout(parent=win)

    # IMPORTANT: create both panes as DIRECT children of the formLayout
    left = cmds.scrollLayout(parent=root, childResizable=True)
    right = cmds.columnLayout(parent=root, adj=True, rowSpacing=8)

    # Attach the two panes
    cmds.formLayout(
        root, e=True,
        attachForm=[
            (left, "top", 8), (left, "left", 8), (left, "bottom", 8),
            (right, "top", 8), (right, "right", 8), (right, "bottom", 8),
        ],
        attachPosition=[
            (left, "right", 6, 55),    # left ends at 55%
            (right, "left", 6, 55),    # right starts at 55%
        ]
    )

    # ---------------- LEFT COLUMN (scroll) ----------------
    cmds.setParent(left)
    cmds.columnLayout(adj=True, rowSpacing=8)

    cmds.text(label="EDL / Frame Range", align="left")
    edl_grp = cmds.textFieldButtonGrp(
        label="EDL File",
        buttonLabel="Browse",
        text="",
        columnWidth=[(1, 70), (2, 320), (3, 70)],
        bc=lambda: _browse_edl(edl_grp)
    )

    fps_grp = cmds.intFieldGrp(label="EDL FPS", numberOfFields=1, value1=24)
    map1001_chk = cmds.checkBoxGrp(label="Map EDL start to 1001", numberOfCheckBoxes=1, value1=True)
    start1001_grp = cmds.intFieldGrp(label="Start Frame (if mapped)", numberOfFields=1, value1=1001)

    cmds.separator(h=10, style="in")

    cmds.text(label="Camera", align="left")
    cam_grp = cmds.textFieldGrp(label="RenderCam Transform (optional)", text="")
    cmds.text(label="(Leave empty to auto-detect camera ending with '_render')", align="left")

    cmds.separator(h=10, style="in")

    cmds.text(label="Output", align="left")
    task_grp = cmds.textFieldGrp(label="Task Name", text="")
    root_grp = cmds.textFieldButtonGrp(
        label="Output Root (optional)",
        buttonLabel="Browse",
        text="",
        columnWidth=[(1, 130), (2, 250), (3, 70)],
        bc=lambda: _browse_dir(root_grp)
    )

    cmds.separator(h=10, style="in")

    cmds.text(label="Arnold Quality (configurable)", align="left")
    aa_grp = cmds.intFieldGrp(label="AA Samples", numberOfFields=1, value1=6)
    diffS_grp = cmds.intFieldGrp(label="Diffuse Samples", numberOfFields=1, value1=2)
    specS_grp = cmds.intFieldGrp(label="Specular Samples", numberOfFields=1, value1=2)
    transS_grp = cmds.intFieldGrp(label="Transmission Samples", numberOfFields=1, value1=2)
    volS_grp = cmds.intFieldGrp(label="Volume Samples", numberOfFields=1, value1=0)

    diffD_grp = cmds.intFieldGrp(label="Diffuse Depth", numberOfFields=1, value1=2)
    specD_grp = cmds.intFieldGrp(label="Specular/Reflection Depth", numberOfFields=1, value1=2)
    transD_grp = cmds.intFieldGrp(label="Transmission Depth", numberOfFields=1, value1=2)
    volD_grp = cmds.intFieldGrp(label="Volume Depth", numberOfFields=1, value1=0)
    totalD_grp = cmds.intFieldGrp(label="Total Ray Depth", numberOfFields=1, value1=10)

    cmds.separator(h=10, style="in")

    cmds.text(label="Steps", align="left")
    steps = {}
    steps["frame"] = cmds.checkBox(label="01) Set Frame Range from EDL", value=True)
    steps["refs"] = cmds.checkBox(label="02) Load ALL References (ignore broken)", value=True)
    steps["fur"] = cmds.checkBox(label="03) Enable FUR/Yeti on *_master_CTRL (heuristic)", value=True)
    steps["frustum"] = cmds.checkBox(label="04) Visibility by Frustum (RenderCam @ mid frame)", value=True)
    steps["mash"] = cmds.checkBox(label="05) MASH: connect camera to visibility/frustum nodes", value=True)
    steps["ass"] = cmds.checkBox(label="06) Report missing .ass in aiStandIn (log only)", value=True)
    steps["sky"] = cmds.checkBox(label="07) Add aiSkyDomeLight", value=True)
    steps["res"] = cmds.checkBox(label="08) Set Resolution 1470x625", value=True)
    steps["arnold"] = cmds.checkBox(label="09) Set Arnold samples/depth", value=True)
    steps["out"] = cmds.checkBox(label="10) Set Output Path + create folders", value=True)
    steps["mid"] = cmds.checkBox(label="11) Set currentTime to mid frame", value=True)
    steps["save"] = cmds.checkBox(label="12) Save versioned .ma (_v###)", value=True)

    render_mid_only_chk = cmds.checkBox(label="Option: Render ONLY mid frame (not executed now)", value=False)
    save_versions_chk = cmds.checkBox(label="Save into /versions folder", value=True)

    # ---------------- RIGHT COLUMN (fixed) ----------------
    cmds.setParent(right)
    cmds.text(label="Log", align="left")
    log_ctl = cmds.scrollField(editable=False, wordWrap=True, height=520, text="")

    cmds.button(
        label="RUN PREP",
        height=50,
        command=lambda *_: _run_prep(
            edl_grp, fps_grp, map1001_chk, start1001_grp,
            cam_grp, task_grp, root_grp,
            aa_grp, diffS_grp, specS_grp, transS_grp, volS_grp,
            diffD_grp, specD_grp, transD_grp, volD_grp, totalD_grp,
            steps, render_mid_only_chk, save_versions_chk,
            log_ctl
        )
    )

    cmds.showWindow(win)


def _browse_edl(edl_grp):
    f = cmds.fileDialog2(fileMode=1, caption="Select EDL file", fileFilter="EDL (*.edl);;All (*.*)")
    if f:
        cmds.textFieldButtonGrp(edl_grp, e=True, text=f[0])


def _browse_dir(root_grp):
    f = cmds.fileDialog2(fileMode=3, caption="Select folder")
    if f:
        cmds.textFieldButtonGrp(root_grp, e=True, text=f[0])


def _run_prep(
    edl_grp, fps_grp, map1001_chk, start1001_grp,
    cam_grp, task_grp, root_grp,
    aa_grp, diffS_grp, specS_grp, transS_grp, volS_grp,
    diffD_grp, specD_grp, transD_grp, volD_grp, totalD_grp,
    steps, render_mid_only_chk, save_versions_chk,
    log_ctl
):
    cmds.scrollField(log_ctl, e=True, clear=True)

    try:
        edl_path = cmds.textFieldButtonGrp(edl_grp, q=True, text=True).strip()
        fps = cmds.intFieldGrp(fps_grp, q=True, value1=True)
        map1001 = cmds.checkBoxGrp(map1001_chk, q=True, value1=True)
        start1001 = cmds.intFieldGrp(start1001_grp, q=True, value1=True)

        cam = cmds.textFieldGrp(cam_grp, q=True, text=True).strip()
        task = cmds.textFieldGrp(task_grp, q=True, text=True).strip()
        root = cmds.textFieldButtonGrp(root_grp, q=True, text=True).strip()

        aa = cmds.intFieldGrp(aa_grp, q=True, value1=True)
        dS = cmds.intFieldGrp(diffS_grp, q=True, value1=True)
        sS = cmds.intFieldGrp(specS_grp, q=True, value1=True)
        tS = cmds.intFieldGrp(transS_grp, q=True, value1=True)
        vS = cmds.intFieldGrp(volS_grp, q=True, value1=True)

        dD = cmds.intFieldGrp(diffD_grp, q=True, value1=True)
        sD = cmds.intFieldGrp(specD_grp, q=True, value1=True)
        tD = cmds.intFieldGrp(transD_grp, q=True, value1=True)
        vD = cmds.intFieldGrp(volD_grp, q=True, value1=True)
        totD = cmds.intFieldGrp(totalD_grp, q=True, value1=True)

        do = {k: cmds.checkBox(v, q=True, value=True) for k, v in steps.items()}
        render_mid_only = cmds.checkBox(render_mid_only_chk, q=True, value=True)
        save_in_versions = cmds.checkBox(save_versions_chk, q=True, value=True)

        _ui_log(log_ctl, "=== Render Prep Started ===")

        # Camera resolve
        if not cam:
            cam = find_render_camera_transform(log_ctl=log_ctl)
        if (do["frustum"] or do["mash"]) and not cam:
            raise RuntimeError("No render camera. Provide a camera transform or ensure one ends with '_render'.")

        # Frame range
        if do["frame"]:
            start, end = step_set_frame_range_from_edl(
                edl_path, fps=fps,
                map_start_to_1001=map1001,
                start_frame_1001=start1001,
                log_ctl=log_ctl
            )
        else:
            start = cmds.playbackOptions(q=True, min=True)
            end = cmds.playbackOptions(q=True, max=True)

        if do["refs"]:
            step_load_all_references(ignore_broken=True, log_ctl=log_ctl)

        if do["fur"]:
            step_enable_fur_on_master_ctrl(log_ctl=log_ctl)

        if do["res"]:
            step_set_resolution(1470, 625, log_ctl=log_ctl)

        if do["arnold"]:
            step_set_arnold_quality(aa, dS, sS, tS, vS, dD, sD, tD, vD, totD, log_ctl=log_ctl)

        if do["out"]:
            step_set_output_path(task, root, log_ctl=log_ctl)

        mid = int((start + end) / 2)

        if do["mid"]:
            step_set_mid_frame(start, end, log_ctl=log_ctl)

        if do["frustum"]:
            step_visibility_by_frustum(cam, at_frame=mid, log_ctl=log_ctl)

        if do["mash"]:
            step_mash_connect_camera(cam, log_ctl=log_ctl)

        if do["ass"]:
            step_report_missing_ass(log_ctl=log_ctl)

        if do["sky"]:
            step_add_skydome(log_ctl=log_ctl)

        if render_mid_only:
            _ui_log(log_ctl, "[Option] Render only mid frame is ON (not executed here).")

        if do["save"]:
            step_save_versioned_ma(save_in_versions_folder=save_in_versions, log_ctl=log_ctl)

        _ui_log(log_ctl, "=== Done ===")

    except Exception as e:
        _ui_log(log_ctl, "ERROR: {}".format(e))
        _ui_log(log_ctl, traceback.format_exc())
render_prep_ui()