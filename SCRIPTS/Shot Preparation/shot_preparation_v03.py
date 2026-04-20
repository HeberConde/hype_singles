# -*- coding: utf-8 -*-
"""
Auto Review Render Prep Tool (Maya + Arnold) - FULL SCRIPT (with Hide-By-Camera integration)

Adds:
- Hide by camera step (from user script), as a UI toggle:
  - Samples N frames across timeline
  - Creates sets: OBJECTS and BEHIND_CAMERA
  - Hides transforms in BEHIND_CAMERA
  - Ignores lights/cameras, uses WORLD BBOX centers
  - If camera enters an object's BBOX in any sampled frame, it won't be behind-camera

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
import maya.api.OpenMaya as om


# -------------------------
# Constants / patterns
# -------------------------
WIN = "autoReviewToolWin"

SHOT_RE = re.compile(
    r"^(SEQ\d{3})-(SH\d{4})_03_animation_02_refine(_autoReview_)?_v(\d{4})\.(ma|mb)$",
    re.IGNORECASE
)

DEFAULT_OUT_TEMPLATE = r"L:\GAL\01_production\episodes\<SEQ>\qualityCheck\<seq>_<shot>_<camera>_<frame>_<task>.jpg"

# Sets for hide-by-camera
SET_OBJECTS = "OBJECTS"
SET_BEHIND = "BEHIND_CAMERA"

# Light types (includes Arnold)
_LIGHT_SHAPE_TYPES = {
    "ambientLight", "directionalLight", "pointLight", "spotLight", "areaLight", "volumeLight",
    "aiAreaLight", "aiSkyDomeLight", "aiPhotometricLight", "aiMeshLight",
}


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
    backup_name = base.replace(".", "_{}.".format(ts), 1)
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
    """
    shot_dir = os.path.dirname(original_scene_path)
    base = os.path.basename(original_scene_path)
    name, _ext = os.path.splitext(base)

    name = re.sub(r"_v\d{4}$", "", name, flags=re.IGNORECASE)
    name = name.replace("_autoReview_", "_")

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
# Hide-by-camera (integrated)
# -------------------------
def _as_mvector(xyz):
    return om.MVector(float(xyz[0]), float(xyz[1]), float(xyz[2]))


def _get_camera_world_pos_and_forward(cam_transform):
    """
    Returns (camPos, camForward) in world.
    Maya camera looks towards -Z in local space.
    """
    cam_pos = _as_mvector(cmds.xform(cam_transform, q=True, ws=True, t=True))

    m = cmds.xform(cam_transform, q=True, ws=True, m=True)
    mtx = om.MMatrix(m)

    local_fwd = om.MVector(0.0, 0.0, -1.0)
    world_fwd = local_fwd * mtx
    world_fwd.normalize()

    return cam_pos, world_fwd


def _is_intermediate(shape):
    if cmds.attributeQuery("intermediateObject", node=shape, exists=True):
        try:
            return bool(cmds.getAttr(shape + ".intermediateObject"))
        except Exception:
            return False
    return False


def _shape_is_light_or_camera(shape):
    t = cmds.nodeType(shape)
    return (t in _LIGHT_SHAPE_TYPES) or (t == "camera")


def _transform_contains_light_shape(xform):
    shapes = cmds.listRelatives(xform, shapes=True, fullPath=True) or []
    for s in shapes:
        if cmds.nodeType(s) in _LIGHT_SHAPE_TYPES:
            return True
    return False


def _exact_world_bbox(node):
    return cmds.exactWorldBoundingBox(node)


def _bbox_center_from_bb(bb):
    cx = (bb[0] + bb[3]) * 0.5
    cy = (bb[1] + bb[4]) * 0.5
    cz = (bb[2] + bb[5]) * 0.5
    return (cx, cy, cz)


def _point_inside_bb(point_xyz, bb):
    x, y, z = float(point_xyz[0]), float(point_xyz[1]), float(point_xyz[2])
    return (bb[0] <= x <= bb[3]) and (bb[1] <= y <= bb[4]) and (bb[2] <= z <= bb[5])


def _is_effectively_visible(transform):
    """Visibility of node + parents."""
    if not cmds.objExists(transform):
        return False

    try:
        if not cmds.getAttr(transform + ".visibility"):
            return False
    except Exception:
        return False

    parents = cmds.listRelatives(transform, parent=True, fullPath=True) or []
    while parents:
        p = parents[0]
        try:
            if not cmds.getAttr(p + ".visibility"):
                return False
        except Exception:
            return False
        parents = cmds.listRelatives(p, parent=True, fullPath=True) or []

    return True


def _collect_geometry_transforms():
    """
    Collect transforms that have geometry-ish shapes (includes Yeti shapes by being "not light/camera"),
    excludes: lights, cameras, intermediates.
    """
    shapes = cmds.ls(dag=True, long=True, shapes=True) or []
    targets = set()

    for s in shapes:
        if not cmds.objExists(s):
            continue
        if _is_intermediate(s):
            continue
        if _shape_is_light_or_camera(s):
            continue

        parent = cmds.listRelatives(s, parent=True, fullPath=True) or []
        if not parent:
            continue
        xform = parent[0]

        if _transform_contains_light_shape(xform):
            continue

        targets.add(xform)

    return sorted(targets)


def _ensure_set(name):
    if cmds.objExists(name):
        if cmds.nodeType(name) != "objectSet":
            name = cmds.rename(name, name + "_SET")
    if not cmds.objExists(name):
        name = cmds.sets(name=name, empty=True)
    return name


def _clear_set(name):
    if cmds.objExists(name) and cmds.nodeType(name) == "objectSet":
        members = cmds.sets(name, q=True) or []
        if members:
            cmds.sets(members, rm=name)


def _linspace_frames(start, end, n=5):
    start = float(start)
    end = float(end)
    if n <= 1 or start == end:
        return [int(round(start))]
    step = (end - start) / float(n - 1)
    frames = []
    for i in range(n):
        frames.append(int(round(start + step * i)))

    out = []
    seen = set()
    for f in frames:
        if f not in seen:
            out.append(f)
            seen.add(f)
    return out


def analyze_frames_create_sets_and_hide(camera_transform, sample_frames=5, log_ctl=None):
    """
    Creates OBJECTS and BEHIND_CAMERA sets and hides BEHIND_CAMERA transforms.
    Uses the camera_transform given (expects transform, not shape).
    """
    if not camera_transform or not cmds.objExists(camera_transform):
        raise RuntimeError("Hide-by-camera: invalid camera transform: {}".format(camera_transform))

    # Timeline range
    tmin = cmds.playbackOptions(q=True, min=True)
    tmax = cmds.playbackOptions(q=True, max=True)
    frames = _linspace_frames(tmin, tmax, n=int(sample_frames))

    original_time = cmds.currentTime(q=True)

    all_geo = _collect_geometry_transforms()
    objects = [t for t in all_geo if _is_effectively_visible(t)]

    set_objects = _ensure_set(SET_OBJECTS)
    set_behind = _ensure_set(SET_BEHIND)
    _clear_set(set_objects)
    _clear_set(set_behind)

    if objects:
        cmds.sets(objects, add=set_objects)

    seen = set()
    inside_cam_bb = set()

    for f in frames:
        cmds.currentTime(f, edit=True)

        cam_pos, cam_fwd = _get_camera_world_pos_and_forward(camera_transform)
        cam_pos_xyz = (cam_pos.x, cam_pos.y, cam_pos.z)

        for t in objects:
            if not cmds.objExists(t):
                continue
            try:
                bb = _exact_world_bbox(t)
            except Exception:
                continue

            if _point_inside_bb(cam_pos_xyz, bb):
                inside_cam_bb.add(t)
                seen.add(t)
                continue

            center = _bbox_center_from_bb(bb)
            obj_pos = _as_mvector(center)
            v = obj_pos - cam_pos
            dp = cam_fwd * v  # dot

            if dp > 0.0:
                seen.add(t)

    cmds.currentTime(original_time, edit=True)

    behind = [t for t in objects if (t not in seen) and (t not in inside_cam_bb)]
    if behind:
        cmds.sets(behind, add=set_behind)

    hidden = 0
    skipped = 0
    for t in behind:
        if not cmds.objExists(t):
            continue
        if _transform_contains_light_shape(t):
            skipped += 1
            continue
        try:
            if cmds.getAttr(t + ".visibility", lock=True):
                skipped += 1
                continue
            if cmds.getAttr(t + ".visibility") != 0:
                cmds.setAttr(t + ".visibility", 0)
                hidden += 1
        except Exception:
            skipped += 1

    if log_ctl:
        _ui_log(log_ctl, "[HideByCam] cam={} timeline=[{}..{}] frames={}".format(camera_transform, int(tmin), int(tmax), frames))
        _ui_log(log_ctl, "[HideByCam] {}={}; {}={}".format(SET_OBJECTS, len(objects), SET_BEHIND, len(behind)))
        _ui_log(log_ctl, "[HideByCam] hidden={} skipped={}".format(hidden, skipped))

    return {
        "camera": camera_transform,
        "timeline_min": tmin,
        "timeline_max": tmax,
        "frames": frames,
        "objects_count": len(objects),
        "behind_count": len(behind),
        "hidden": hidden,
        "skipped": skipped,
        "set_objects": set_objects,
        "set_behind": set_behind,
    }


# -------------------------
# Other steps
# -------------------------
def step_enable_fur_on_master_ctrl(log_ctl=None):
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
    cmds.createNode("aiSkyDomeLight", name="skydomeLightShape1", parent=t)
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
            "[Arnold] AA={} DiffS={} SpecS={} TransS={} VolS={} SSS={} | DiffD={} SpecD={} TransD={} VolD={} TotalD={}".format(
                aa, diff_samp, spec_samp, trans_samp, vol_samp, sss_samp,
                diff_depth, spec_depth, trans_depth, vol_depth, total_depth
            )
        )


def step_set_output_from_template(template_path, seq, shot, camera, frame, task_name, log_ctl=None):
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
    ensure_dir(os.path.dirname(out))

    prefix_no_ext = os.path.splitext(out)[0].replace("\\", "/")
    safe_set_attr("defaultRenderGlobals.imageFilePrefix", prefix_no_ext, attr_type="string")

    if cmds.objExists("defaultArnoldDriver.aiTranslator"):
        safe_set_attr("defaultArnoldDriver.aiTranslator", "jpg", attr_type="string")

    if log_ctl:
        _ui_log(log_ctl, "[Output] {}".format(out))
        _ui_log(log_ctl, "[Output] imageFilePrefix = {}".format(prefix_no_ext))

    return out


def step_midframe_single_frame_mode(midframe_on, start, end, log_ctl=None):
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
    cam_shape = _get_camera_shape(cam_transform)
    if not cam_shape:
        raise RuntimeError("Camera not found/invalid: {}".format(cam_transform))

    cam_msg = cam_shape + ".message"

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
def process_one_scene(scene_path, task_name, out_template,
                      do_midframe, do_hide_by_cam, hide_samples,
                      do_fur, do_ass, do_sky, do_mash, do_res, do_arnold,
                      arnold_vals, save_in_versions_folder, log_ctl=None):
    if log_ctl:
        _ui_log(log_ctl, "\n--- Processing: {} ---".format(scene_path))

    backup_scene(scene_path, log_ctl=log_ctl)
    cmds.file(scene_path, o=True, force=True)

    seq, shot = parse_seq_shot_from_filename(scene_path)

    start = int(cmds.playbackOptions(q=True, min=True))
    end = int(cmds.playbackOptions(q=True, max=True))

    cam = find_render_camera_transform(log_ctl=log_ctl)
    if not cam:
        cam = "no_renderCam"

    # MASH connect
    if do_mash and cam != "no_renderCam":
        step_mash_connect_camera(cam, log_ctl=log_ctl)

    # Hide-by-camera
    if do_hide_by_cam and cam != "no_renderCam":
        analyze_frames_create_sets_and_hide(cam, sample_frames=int(hide_samples), log_ctl=log_ctl)
    elif do_hide_by_cam and cam == "no_renderCam":
        if log_ctl:
            _ui_log(log_ctl, "[HideByCam] skipped (no *_render camera found).")

    # Midframe + single frame mode
    if do_midframe:
        mid = step_midframe_single_frame_mode(True, start, end, log_ctl=log_ctl)
        frame_for_output = mid
    else:
        frame_for_output = start

    # Output template
    step_set_output_from_template(
        out_template, seq=seq, shot=shot, camera=cam,
        frame=frame_for_output, task_name=task_name,
        log_ctl=log_ctl
    )

    if do_res:
        step_set_resolution(1470, 625, log_ctl=log_ctl)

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

    if do_fur:
        step_enable_fur_on_master_ctrl(log_ctl=log_ctl)

    if do_ass:
        step_report_missing_ass(scene_path, log_ctl=log_ctl)

    if do_sky:
        step_add_skydome(log_ctl=log_ctl)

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

    win = cmds.window(WIN, title="Auto Review Prep Tool", widthHeight=(1120, 740), sizeable=True)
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

    cmds.rowLayout(numberOfColumns=2, columnWidth2=(330, 200), adjustableColumn=2)
    do_hide_chk = cmds.checkBox(label="Hide objects BEHIND camera (sample N frames)", value=False)
    hide_samples_grp = cmds.intFieldGrp(label="Samples", numberOfFields=1, value1=5, columnWidth=[(1, 60), (2, 60)])
    cmds.setParent("..")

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
    log_ctl = cmds.scrollField(editable=False, wordWrap=True, height=600, text="")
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
        do_hide = cmds.checkBox(do_hide_chk, q=True, value=True)
        hide_samples = cmds.intFieldGrp(hide_samples_grp, q=True, value1=True)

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
                    do_hide_by_cam=do_hide,
                    hide_samples=hide_samples,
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