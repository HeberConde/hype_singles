# -*- coding: utf-8 -*-
"""
Auto Review Render Prep Tool (Maya + Arnold) - FULL SCRIPT

Implements:
- Folder picker listing shot files matching:
  SEQXXX-SHXXXX_03_animation_02_refine_vXXXX(.ma/.mb)
- Run on entire folder OR only selected files (multi-select list + toggle)
- Backup folder per shot: backup_autoReview (timestamped copies)
- Default Output template:
  L:\GAL\01_production\episodes\<SEQ>\qualityCheck\<seq>_<shot>_<camera>_<frame>_<task>.jpg
- Arnold Quality: AA/Diff/Spec/Trans/Vol/SSS Samples + Depths + Total depth
- Removed: load references
- Fur enable: delete animation keys before forcing true
- Removed: frustum visibility step
- Missing .ass: log + append to txt file in shot folder (missing_ass_autoReview.txt)
- Midframe ON: sets currentTime to mid and sets render globals to "single frame style"
- Saved file name: adds suffix _autoReview_ => ..._autoReview_v0001.ma (increment)
- MASH: connect *_render camera to MASH Visibility nodes (toggle)

Usage:
1) Paste into Maya Script Editor (Python) and run.
2) Call:
   auto_review_ui()
(or render_prep_ui() alias)
"""

from __future__ import print_function

import os
import re
import shutil
import traceback
import datetime

import maya.cmds as cmds


# -------------------------
# Constants / patterns
# -------------------------
WIN = "autoReviewToolWin"

SHOT_RE = re.compile(
    r"^(SEQ\d{3})-(SH\d{4})_03_animation_02_refine(_autoReview_)?_v(\d{4})\.(ma|mb)$",
    re.IGNORECASE
)

DEFAULT_OUT_TEMPLATE = r"L:\GAL\01_production\episodes\<SEQ>\qualityCheck\<seq>_<shot>_<camera>_<frame>_<task>.jpg"


# -------------------------
# UI logging
# -------------------------
def _ui_log(log_ctl, msg):
    try:
        cmds.scrollField(log_ctl, e=True, insertText=str(msg) + "\n")
    except Exception:
        print(msg)


def _clear_log(log_ctl):
    try:
        cmds.scrollField(log_ctl, e=True, clear=True)
    except Exception:
        pass


# -------------------------
# Helpers
# -------------------------
def ensure_dir(path):
    if not os.path.isdir(path):
        os.makedirs(path, exist_ok=True)


def safe_set_attr(node_attr, value, attr_type=None):
    try:
        if not cmds.objExists(node_attr):
            return False
        if attr_type:
            cmds.setAttr(node_attr, value, type=attr_type)
        else:
            cmds.setAttr(node_attr, value)
        return True
    except Exception:
        return False


def list_shot_files(folder):
    """Return absolute paths of .ma/.mb matching the shot naming pattern."""
    if not folder or not os.path.isdir(folder):
        return []
    out = []
    for name in os.listdir(folder):
        if SHOT_RE.match(name):
            out.append(os.path.join(folder, name))
    return sorted(out, key=lambda p: os.path.basename(p).lower())


def parse_seq_shot_from_filename(scene_path):
    base = os.path.basename(scene_path)
    m = SHOT_RE.match(base)
    if not m:
        return None, None
    seq = m.group(1).upper()   # SEQ002
    shot = m.group(2).upper()  # SH0020
    return seq, shot


def _get_camera_shape(cam_transform):
    if not cam_transform or not cmds.objExists(cam_transform):
        return None
    if cmds.nodeType(cam_transform) == "camera":
        return cam_transform
    shapes = cmds.listRelatives(cam_transform, shapes=True, type="camera") or []
    return shapes[0] if shapes else None


def find_render_camera_transform(log_ctl=None):
    """Find first camera transform ending with _render."""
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
        _ui_log(log_ctl, "[Camera] Multiple *_render cameras found; using first:")
        for t in transforms:
            _ui_log(log_ctl, "  - {}".format(t))

    if log_ctl:
        _ui_log(log_ctl, "[Camera] Using: {}".format(transforms[0]))
    return transforms[0]


def delete_attr_animation(plug):
    """Remove animation keys from a plug if any."""
    try:
        if cmds.listConnections(plug, s=True, d=False, type="animCurve"):
            cmds.cutKey(plug, clear=True)
    except Exception:
        pass


def backup_scene(original_scene_path, log_ctl=None):
    """Create backup folder in same dir and copy original scene there."""
    shot_dir = os.path.dirname(original_scene_path)
    backup_dir = os.path.join(shot_dir, "backup_autoReview")
    ensure_dir(backup_dir)

    base = os.path.basename(original_scene_path)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_name = base.replace(".", "_{}.".format(ts), 1)  # insert timestamp once
    backup_path = os.path.join(backup_dir, backup_name)

    shutil.copy2(original_scene_path, backup_path)
    if log_ctl:
        _ui_log(log_ctl, "[Backup] {}".format(backup_path))
    return backup_path


def write_missing_ass_report(scene_path, missing_pairs, log_ctl=None):
    """Append missing .ass report to a txt file in the shot folder."""
    shot_dir = os.path.dirname(scene_path)
    report_path = os.path.join(shot_dir, "missing_ass_autoReview.txt")

    if not missing_pairs:
        lines = ["[OK] No missing .ass found for {}".format(os.path.basename(scene_path))]
    else:
        lines = ["[MISSING] {}".format(os.path.basename(scene_path))]
        for node, pth in missing_pairs:
            lines.append("{} -> {}".format(node, pth))

    with open(report_path, "a", encoding="utf-8") as f:
        f.write("\n" + "=" * 80 + "\n")
        f.write(datetime.datetime.now().isoformat() + "\n")
        f.write("\n".join(lines) + "\n")

    if log_ctl:
        _ui_log(log_ctl, "[ASS Report] {}".format(report_path))


def next_version_path_with_suffix(original_scene_path, save_in_versions_folder, log_ctl=None):
    """
    Builds next version path with _autoReview_ suffix:
      <base>_autoReview_v0001.ma
    Preserves original base up to ..._03_animation_02_refine
    """
    shot_dir = os.path.dirname(original_scene_path)
    base = os.path.basename(original_scene_path)
    name, _ext = os.path.splitext(base)

    # Normalize: remove trailing version and any existing autoReview marker
    name = re.sub(r"_v\d{4}$", "", name, flags=re.IGNORECASE)
    name = name.replace("_autoReview_", "_")

    # Ensure suffix exactly once
    if not name.endswith("_"):
        name += "_"
    name = name + "autoReview_"

    out_dir = os.path.join(shot_dir, "versions") if save_in_versions_folder else shot_dir
    ensure_dir(out_dir)

    out_ext = ".ma"

    existing = []
    for f in os.listdir(out_dir):
        if not f.lower().endswith(out_ext):
            continue
        fn, _ = os.path.splitext(f)
        m = re.match(re.escape(name) + r"v(\d{4})$", fn, re.IGNORECASE)
        if m:
            existing.append(int(m.group(1)))

    next_v = (max(existing) + 1) if existing else 1
    new_name = "{}v{:04d}{}".format(name, next_v, out_ext)
    out_path = os.path.join(out_dir, new_name).replace("\\", "/")

    if log_ctl:
        _ui_log(log_ctl, "[Save Target] {}".format(out_path))
    return out_path


# -------------------------
# Steps
# -------------------------
def step_enable_fur_on_master_ctrl(log_ctl=None):
    """
    Heuristic: on *_master_CTRL, find user attrs containing fur/yeti/groom/hair/cache,
    delete animation keys, then set to 1.
    """
    masters = cmds.ls("*_master_CTRL", type="transform") or []
    patt = re.compile(r"(fur|yeti|groom|hair|cache)", re.IGNORECASE)
    changed = 0

    if not masters:
        if log_ctl:
            _ui_log(log_ctl, "[FUR] No *_master_CTRL found.")
        return

    for m in masters:
        attrs = cmds.listAttr(m, userDefined=True) or []
        for a in attrs:
            if not patt.search(a):
                continue
            plug = "{}.{}".format(m, a)
            try:
                atype = cmds.getAttr(plug, type=True)
                if atype in ("bool", "long", "short", "byte"):
                    delete_attr_animation(plug)
                    cmds.setAttr(plug, 1)
                    changed += 1
            except Exception:
                pass

    if log_ctl:
        _ui_log(log_ctl, "[FUR] master_CTRL nodes: {} | attrs forced ON: {}".format(len(masters), changed))


def step_report_missing_ass(scene_path, log_ctl=None):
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
            _ui_log(log_ctl, "[ASS] MISSING count: {}".format(len(missing)))
            for n, p in missing:
                _ui_log(log_ctl, "  - {} -> {}".format(n, p))

    write_missing_ass_report(scene_path, missing, log_ctl=log_ctl)


def step_add_skydome(log_ctl=None):
    existing = cmds.ls(type="aiSkyDomeLight") or []
    if existing:
        if log_ctl:
            _ui_log(log_ctl, "[Skydome] already exists: {}".format(existing[0]))
        return

    t = cmds.createNode("transform", name="skydomeLight1")
    s = cmds.createNode("aiSkyDomeLight", name="skydomeLightShape1", parent=t)
    safe_set_attr(s + ".intensity", 1.0)
    if log_ctl:
        _ui_log(log_ctl, "[Skydome] created: {}".format(t))


def step_set_resolution(width=1470, height=625, log_ctl=None):
    safe_set_attr("defaultResolution.width", width)
    safe_set_attr("defaultResolution.height", height)
    safe_set_attr("defaultResolution.pixelAspect", 1.0)
    safe_set_attr("defaultResolution.lockDeviceAspectRatio", 0)
    if log_ctl:
        _ui_log(log_ctl, "[Resolution] {}x{} (lockDeviceAspectRatio=OFF)".format(width, height))


def step_set_arnold_quality(aa, diff_samp, spec_samp, trans_samp, vol_samp, sss_samp,
                            diff_depth, spec_depth, trans_depth, vol_depth, total_depth,
                            log_ctl=None):
    opts = "defaultArnoldRenderOptions"
    if not cmds.objExists(opts):
        raise RuntimeError("Arnold not found: defaultArnoldRenderOptions node missing.")

    # Samples
    sample_attrs = [
        ("AASamples", aa),
        ("GIDiffuseSamples", diff_samp),
        ("GISpecularSamples", spec_samp),
        ("GITransmissionSamples", trans_samp),
        ("GIVolumeSamples", vol_samp),
        ("GISssSamples", sss_samp),
        ("GISSsSamples", sss_samp),
        ("GISSSSamples", sss_samp),
    ]
    for attr, val in sample_attrs:
        if cmds.attributeQuery(attr, node=opts, exists=True):
            cmds.setAttr("{}.{}".format(opts, attr), int(val))

    # Depths
    depth_pairs = [
        ("GIDiffuseDepth", diff_depth),
        ("GISpecularDepth", spec_depth),
        ("GIReflectionDepth", spec_depth),
        ("GITransmissionDepth", trans_depth),
        ("GIVolumeDepth", vol_depth),
        ("totalRayDepth", total_depth),
    ]
    for attr, val in depth_pairs:
        if cmds.attributeQuery(attr, node=opts, exists=True):
            cmds.setAttr("{}.{}".format(opts, attr), int(val))

    if log_ctl:
        _ui_log(
            log_ctl,
            "[Arnold] AA={} DiffS={} SpecS={} TransS={} VolS={} SSSS={} | DiffD={} SpecD={} TransD={} VolD={} TotalD={}".format(
                aa, diff_samp, spec_samp, trans_samp, vol_samp, sss_samp,
                diff_depth, spec_depth, trans_depth, vol_depth, total_depth
            )
        )


def step_set_output_from_template(template_path, seq, shot, camera, frame, task_name, log_ctl=None):
    """
    Sets image prefix and driver to jpg as best effort, and ensures directories exist.
    """
    if not template_path:
        template_path = DEFAULT_OUT_TEMPLATE

    SEQ = seq.upper() if seq else "SEQ000"
    seq_l = SEQ.lower()
    shot_l = (shot or "SH0000").lower()

    cam = (camera or "cam_render").replace("|", "_").replace(":", "_")
    frm = str(int(frame))
    task = (task_name or "task").strip().replace(" ", "_")

    out = template_path
    out = out.replace("<SEQ>", SEQ)
    out = out.replace("<seq>", seq_l)
    out = out.replace("<shot>", shot_l)
    out = out.replace("<camera>", cam)
    out = out.replace("<frame>", frm)
    out = out.replace("<task>", task)

    out = out.replace("\\", "/")
    out_dir = os.path.dirname(out)
    ensure_dir(out_dir)

    prefix_no_ext = os.path.splitext(out)[0].replace("\\", "/")
    safe_set_attr("defaultRenderGlobals.imageFilePrefix", prefix_no_ext, attr_type="string")

    if cmds.objExists("defaultArnoldDriver.aiTranslator"):
        safe_set_attr("defaultArnoldDriver.aiTranslator", "jpg", attr_type="string")

    if log_ctl:
        _ui_log(log_ctl, "[Output] {}".format(out))
        _ui_log(log_ctl, "[Output] imageFilePrefix = {}".format(prefix_no_ext))

    return out


def step_midframe_single_frame_mode(midframe_on, start, end, log_ctl=None):
    """
    If midframe is ON:
      - set currentTime to mid
      - switch render globals to single-frame style
    """
    if not midframe_on:
        return None

    mid = int((start + end) / 2)
    cmds.currentTime(mid, edit=True)

    safe_set_attr("defaultRenderGlobals.animation", 0)
    safe_set_attr("defaultRenderGlobals.putFrameBeforeExt", 0)
    safe_set_attr("defaultRenderGlobals.periodInExt", 0)

    if log_ctl:
        _ui_log(log_ctl, "[MidFrame] currentTime -> {}".format(mid))
        _ui_log(log_ctl, "[RenderGlobals] Single frame mode enabled")

    return mid


def step_mash_connect_camera(cam_transform, log_ctl=None):
    """
    Connects <cameraShape>.message to MASH visibility nodes when compatible attrs exist.
    Works with default MASH and many custom networks by scanning for attributes.
    """
    cam_shape = _get_camera_shape(cam_transform)
    if not cam_shape:
        raise RuntimeError("Camera not found/invalid: {}".format(cam_transform))

    cam_msg = cam_shape + ".message"

    # Prefer known node types
    node_types = ["MASH_Visibility", "MASH_VisibilityNode", "MASH_Vis"]
    nodes = []
    for nt in node_types:
        nodes.extend(cmds.ls(type=nt) or [])

    # Fallback: scan likely MASH nodes with camera-ish attributes
    if not nodes:
        for n in (cmds.ls() or []):
            if "MASH" not in n.upper():
                continue
            for a in ("camera", "frustumCamera", "renderCamera"):
                if cmds.attributeQuery(a, node=n, exists=True):
                    nodes.append(n)
                    break

    nodes = sorted(set(nodes), key=lambda x: x.lower())

    connected = 0
    scanned = 0

    for n in nodes:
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
        _ui_log(log_ctl, "[MASH] nodes={} scanned={} connected={}".format(len(nodes), scanned, connected))

    return connected


# -------------------------
# Batch execution
# -------------------------
def process_one_scene(scene_path, task_name, out_template, do_midframe, do_fur, do_ass, do_sky, do_mash, do_res, do_arnold,
                      arnold_vals, save_in_versions_folder, log_ctl=None):
    """
    Opens a scene, applies requested steps, saves versioned _autoReview_.
    """
    if log_ctl:
        _ui_log(log_ctl, "\n--- Processing: {} ---".format(scene_path))

    # Backup BEFORE opening/modifying (copy from disk)
    backup_scene(scene_path, log_ctl=log_ctl)

    # Open scene
    cmds.file(scene_path, o=True, force=True)

    # Detect seq/shot from filename
    seq, shot = parse_seq_shot_from_filename(scene_path)

    # Determine frame range from current playback/render globals (EDL step removed by request)
    start = int(cmds.playbackOptions(q=True, min=True))
    end = int(cmds.playbackOptions(q=True, max=True))

    # Camera
    cam = find_render_camera_transform(log_ctl=log_ctl)
    if not cam:
        cam = "no_renderCam"

    # MASH: connect camera to visibility/frustum nodes (if present)
    if do_mash and cam != "no_renderCam":
        step_mash_connect_camera(cam, log_ctl=log_ctl)

    # Midframe + single frame mode (and choose frame token for output)
    mid = None
    if do_midframe:
        mid = step_midframe_single_frame_mode(True, start, end, log_ctl=log_ctl)
        frame_for_output = mid
    else:
        frame_for_output = start

    # Output template (jpg path)
    step_set_output_from_template(
        out_template, seq=seq, shot=shot, camera=cam,
        frame=frame_for_output, task_name=task_name,
        log_ctl=log_ctl
    )

    # Resolution
    if do_res:
        step_set_resolution(1470, 625, log_ctl=log_ctl)

    # Arnold
    if do_arnold:
        step_set_arnold_quality(
            aa=arnold_vals["aa"],
            diff_samp=arnold_vals["diffS"],
            spec_samp=arnold_vals["specS"],
            trans_samp=arnold_vals["transS"],
            vol_samp=arnold_vals["volS"],
            sss_samp=arnold_vals["sssS"],
            diff_depth=arnold_vals["diffD"],
            spec_depth=arnold_vals["specD"],
            trans_depth=arnold_vals["transD"],
            vol_depth=arnold_vals["volD"],
            total_depth=arnold_vals["totalD"],
            log_ctl=log_ctl
        )

    # Fur
    if do_fur:
        step_enable_fur_on_master_ctrl(log_ctl=log_ctl)

    # Missing ASS report + file
    if do_ass:
        step_report_missing_ass(scene_path, log_ctl=log_ctl)

    # Skydome
    if do_sky:
        step_add_skydome(log_ctl=log_ctl)

    # Save versioned with _autoReview_
    out_path = next_version_path_with_suffix(scene_path, save_in_versions_folder, log_ctl=log_ctl)
    cmds.file(rename=out_path)
    cmds.file(save=True, type="mayaAscii")

    if log_ctl:
        _ui_log(log_ctl, "[Saved] {}".format(out_path))

    return out_path


# -------------------------
# UI
# -------------------------
def auto_review_ui():
    if cmds.window(WIN, exists=True):
        cmds.deleteUI(WIN)

    win = cmds.window(WIN, title="Auto Review Prep Tool", widthHeight=(1120, 700), sizeable=True)
    root = cmds.formLayout(parent=win)

    left = cmds.scrollLayout(parent=root, childResizable=True)
    right = cmds.columnLayout(parent=root, adj=True, rowSpacing=8)

    cmds.formLayout(
        root, e=True,
        attachForm=[
            (left, "top", 8), (left, "left", 8), (left, "bottom", 8),
            (right, "top", 8), (right, "right", 8), (right, "bottom", 8),
        ],
        attachPosition=[
            (left, "right", 6, 58),
            (right, "left", 6, 58),
        ]
    )

    # LEFT
    cmds.setParent(left)
    cmds.columnLayout(adj=True, rowSpacing=8)

    cmds.text(label="Batch Input", align="left")

    folder_grp = cmds.textFieldButtonGrp(
        label="Shots Folder",
        buttonLabel="Browse",
        text="",
        columnWidth=[(1, 90), (2, 360), (3, 70)],
        bc=lambda: _browse_dir_into(folder_grp)
    )

    cmds.rowLayout(numberOfColumns=2, columnWidth2=(260, 260), adjustableColumn=2)
    refresh_btn = cmds.button(label="Refresh Shot List", height=28)
    run_sel_chk = cmds.checkBox(label="Run only selected (multi-select)", value=False)
    cmds.setParent("..")

    shot_list = cmds.textScrollList(numberOfRows=12, allowMultiSelection=True)

    cmds.separator(h=10, style="in")

    cmds.text(label="Output", align="left")
    task_grp = cmds.textFieldGrp(label="Task Name", text="")
    out_tmpl_grp = cmds.textFieldGrp(label="Output Template (jpg)", text=DEFAULT_OUT_TEMPLATE)

    cmds.separator(h=10, style="in")

    cmds.text(label="Arnold Quality (configurable)", align="left")
    aa_grp = cmds.intFieldGrp(label="AA Samples", numberOfFields=1, value1=6)
    diffS_grp = cmds.intFieldGrp(label="Diffuse Samples", numberOfFields=1, value1=2)
    specS_grp = cmds.intFieldGrp(label="Specular Samples", numberOfFields=1, value1=2)
    transS_grp = cmds.intFieldGrp(label="Transmission Samples", numberOfFields=1, value1=2)
    volS_grp = cmds.intFieldGrp(label="Volume Samples", numberOfFields=1, value1=0)
    sssS_grp = cmds.intFieldGrp(label="SSS Samples", numberOfFields=1, value1=0)

    diffD_grp = cmds.intFieldGrp(label="Diffuse Depth", numberOfFields=1, value1=2)
    specD_grp = cmds.intFieldGrp(label="Specular/Reflection Depth", numberOfFields=1, value1=2)
    transD_grp = cmds.intFieldGrp(label="Transmission Depth", numberOfFields=1, value1=2)
    volD_grp = cmds.intFieldGrp(label="Volume Depth", numberOfFields=1, value1=0)
    totalD_grp = cmds.intFieldGrp(label="Total Ray Depth", numberOfFields=1, value1=10)

    cmds.separator(h=10, style="in")

    cmds.text(label="Steps", align="left")
    do_mid_chk = cmds.checkBox(label="Midframe ON + Single Frame Render Mode", value=True)
    do_mash_chk = cmds.checkBox(label="Connect *_render camera to MASH Visibility nodes", value=True)
    do_res_chk = cmds.checkBox(label="Set Resolution 1470x625", value=True)
    do_arnold_chk = cmds.checkBox(label="Apply Arnold Quality", value=True)
    do_fur_chk = cmds.checkBox(label="Enable FUR (delete animation then set true)", value=True)
    do_ass_chk = cmds.checkBox(label="Report missing .ass + write txt in shot folder", value=True)
    do_sky_chk = cmds.checkBox(label="Add aiSkyDomeLight", value=True)

    cmds.separator(h=10, style="in")
    save_versions_chk = cmds.checkBox(label="Save into /versions folder", value=True)

    # RIGHT
    cmds.setParent(right)
    cmds.text(label="Log", align="left")
    log_ctl = cmds.scrollField(editable=False, wordWrap=True, height=560, text="")
    run_btn = cmds.button(label="RUN AUTO REVIEW (BATCH)", height=54)

    # callbacks
    def _refresh(*_):
        _clear_log(log_ctl)
        folder = cmds.textFieldButtonGrp(folder_grp, q=True, text=True).strip()
        files = list_shot_files(folder)
        cmds.textScrollList(shot_list, e=True, removeAll=True)
        for f in files:
            cmds.textScrollList(shot_list, e=True, append=os.path.basename(f))
        _ui_log(log_ctl, "[List] {} files found".format(len(files)))

    cmds.button(refresh_btn, e=True, command=_refresh)

    def _run(*_):
        _clear_log(log_ctl)

        folder = cmds.textFieldButtonGrp(folder_grp, q=True, text=True).strip()
        if not folder or not os.path.isdir(folder):
            _ui_log(log_ctl, "ERROR: Select a valid shots folder.")
            return

        all_files = list_shot_files(folder)
        if not all_files:
            _ui_log(log_ctl, "ERROR: No matching shot files found in folder.")
            return

        only_selected = cmds.checkBox(run_sel_chk, q=True, value=True)
        selected_names = cmds.textScrollList(shot_list, q=True, selectItem=True) or []

        if only_selected:
            if not selected_names:
                _ui_log(log_ctl, "ERROR: 'Run only selected' is ON but no files selected.")
                return
            files = [os.path.join(folder, n) for n in selected_names]
        else:
            files = all_files

        task_name = cmds.textFieldGrp(task_grp, q=True, text=True).strip()
        out_template = cmds.textFieldGrp(out_tmpl_grp, q=True, text=True).strip()

        do_mid = cmds.checkBox(do_mid_chk, q=True, value=True)
        do_mash = cmds.checkBox(do_mash_chk, q=True, value=True)
        do_res = cmds.checkBox(do_res_chk, q=True, value=True)
        do_arnold = cmds.checkBox(do_arnold_chk, q=True, value=True)
        do_fur = cmds.checkBox(do_fur_chk, q=True, value=True)
        do_ass = cmds.checkBox(do_ass_chk, q=True, value=True)
        do_sky = cmds.checkBox(do_sky_chk, q=True, value=True)
        save_in_versions = cmds.checkBox(save_versions_chk, q=True, value=True)

        arnold_vals = {
            "aa": cmds.intFieldGrp(aa_grp, q=True, value1=True),
            "diffS": cmds.intFieldGrp(diffS_grp, q=True, value1=True),
            "specS": cmds.intFieldGrp(specS_grp, q=True, value1=True),
            "transS": cmds.intFieldGrp(transS_grp, q=True, value1=True),
            "volS": cmds.intFieldGrp(volS_grp, q=True, value1=True),
            "sssS": cmds.intFieldGrp(sssS_grp, q=True, value1=True),
            "diffD": cmds.intFieldGrp(diffD_grp, q=True, value1=True),
            "specD": cmds.intFieldGrp(specD_grp, q=True, value1=True),
            "transD": cmds.intFieldGrp(transD_grp, q=True, value1=True),
            "volD": cmds.intFieldGrp(volD_grp, q=True, value1=True),
            "totalD": cmds.intFieldGrp(totalD_grp, q=True, value1=True),
        }

        _ui_log(log_ctl, "=== Batch start ===")
        _ui_log(log_ctl, "Files: {}".format(len(files)))

        saved = []
        for i, f in enumerate(files, 1):
            try:
                _ui_log(log_ctl, "\n[{}/{}] {}".format(i, len(files), os.path.basename(f)))
                outp = process_one_scene(
                    scene_path=f,
                    task_name=task_name,
                    out_template=out_template,
                    do_midframe=do_mid,
                    do_fur=do_fur,
                    do_ass=do_ass,
                    do_sky=do_sky,
                    do_mash=do_mash,
                    do_res=do_res,
                    do_arnold=do_arnold,
                    arnold_vals=arnold_vals,
                    save_in_versions_folder=save_in_versions,
                    log_ctl=log_ctl
                )
                saved.append(outp)
            except Exception as e:
                _ui_log(log_ctl, "ERROR processing {}: {}".format(f, e))
                _ui_log(log_ctl, traceback.format_exc())

        _ui_log(log_ctl, "\n=== Batch done ===")
        _ui_log(log_ctl, "Saved: {}".format(len(saved)))

    cmds.button(run_btn, e=True, command=_run)

    cmds.showWindow(win)


def _browse_dir_into(folder_grp):
    f = cmds.fileDialog2(fileMode=3, caption="Select shots folder")
    if f:
        cmds.textFieldButtonGrp(folder_grp, e=True, text=f[0])


# Alias for compatibility
def render_prep_ui():
    auto_review_ui()
    
render_prep_ui()