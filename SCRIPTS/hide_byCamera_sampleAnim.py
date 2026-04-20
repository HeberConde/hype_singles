# Maya: cria sets OBJECTS e BEHIND_CAMERA analisando 5 frames na timeline
# - Usa centro do WORLD BBOX (exactWorldBoundingBox), não pivot
# - Inclui múltiplas geometrias (incl. Yeti pgYetiMaya)
# - Ignora luzes/câmeras
# - Se a câmera estiver dentro do BBOX do objeto em algum frame, ele NÃO entra no BEHIND_CAMERA
# - No final: esconde (visibility=0) os objetos do set BEHIND_CAMERA (não revela nada)

import maya.cmds as cmds
import maya.api.OpenMaya as om

# Tipos comuns de lights (inclui Arnold)
_LIGHT_SHAPE_TYPES = {
    "ambientLight", "directionalLight", "pointLight", "spotLight", "areaLight", "volumeLight",
    "aiAreaLight", "aiSkyDomeLight", "aiPhotometricLight", "aiMeshLight",
}

SET_OBJECTS = "OBJECTS"
SET_BEHIND = "BEHIND_CAMERA"


def _as_mvector(xyz):
    return om.MVector(float(xyz[0]), float(xyz[1]), float(xyz[2]))


def _get_camera_from_selection_or_panel():
    """
    Retorna o transform da câmera (não o shape).
    Prioridade:
      1) câmera selecionada
      2) câmera do modelPanel em foco
      3) persp
    """
    sel = cmds.ls(sl=True, long=True) or []
    if sel:
        node = sel[0]
        ntype = cmds.nodeType(node)
        if ntype == "camera":
            parents = cmds.listRelatives(node, parent=True, fullPath=True) or []
            if parents:
                return parents[0]
        if ntype == "transform":
            shapes = cmds.listRelatives(node, shapes=True, fullPath=True) or []
            for s in shapes:
                if cmds.nodeType(s) == "camera":
                    return node

    panel = cmds.getPanel(withFocus=True)
    if panel and cmds.getPanel(typeOf=panel) == "modelPanel":
        cam = cmds.modelPanel(panel, q=True, camera=True)
        if cmds.nodeType(cam) == "camera":
            parents = cmds.listRelatives(cam, parent=True, fullPath=True) or []
            if parents:
                return parents[0]
        return cam

    if cmds.objExists("|persp"):
        return "|persp"

    raise RuntimeError("Nao consegui determinar uma camera. Selecione uma camera ou foque um modelPanel.")


def _get_camera_world_pos_and_forward(cam_transform):
    """
    Retorna (camPos, camForward) em world.
    A câmera no Maya olha para -Z no espaço local.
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
    if t in _LIGHT_SHAPE_TYPES:
        return True
    if t == "camera":
        return True
    return False


def _transform_contains_light_shape(xform):
    shapes = cmds.listRelatives(xform, shapes=True, fullPath=True) or []
    for s in shapes:
        if cmds.nodeType(s) in _LIGHT_SHAPE_TYPES:
            return True
    return False


def _exact_world_bbox(node):
    """
    Retorna [xmin, ymin, zmin, xmax, ymax, zmax] em world.
    """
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
    """
    Considera visibilidade do próprio nó + pais:
    - Se qualquer parent estiver visibility=0, então efetivamente invisível.
    - Se o próprio nó estiver visibility=0, invisível.
    """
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
    Coleta transforms que possuem shapes "de geometria" (inclui Yeti),
    exclui: lights, câmeras, intermediates.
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
        # Se já existe e não é set, renomeia (pra não explodir)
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
    # remove duplicados preservando ordem
    out = []
    seen = set()
    for f in frames:
        if f not in seen:
            out.append(f)
            seen.add(f)
    return out


def analyze_5frames_create_sets_and_hide(camera=None, sample_frames=5, verbose=True):
    """
    Pipeline:
    01) Cria OBJECTS com todas as geometrias efetivamente visíveis
    02) Amostra N frames no range da timeline e marca como "visto" quem ficou à frente
    03) Cria BEHIND_CAMERA com os que nunca foram vistos
    04) Esconde os do BEHIND_CAMERA
    """
    cam = camera or _get_camera_from_selection_or_panel()
    if cmds.nodeType(cam) == "camera":
        cam = (cmds.listRelatives(cam, parent=True, fullPath=True) or [cam])[0]

    # Range da timeline
    tmin = cmds.playbackOptions(q=True, min=True)
    tmax = cmds.playbackOptions(q=True, max=True)
    frames = _linspace_frames(tmin, tmax, n=int(sample_frames))

    # Salva tempo atual e volta no fim
    original_time = cmds.currentTime(q=True)

    # 01) Coleta todas as geometrias e filtra as efetivamente visíveis
    all_geo = _collect_geometry_transforms()
    objects = [t for t in all_geo if _is_effectively_visible(t)]

    # Cria/limpa sets
    set_objects = _ensure_set(SET_OBJECTS)
    set_behind = _ensure_set(SET_BEHIND)

    _clear_set(set_objects)
    _clear_set(set_behind)

    if objects:
        cmds.sets(objects, add=set_objects)

    # 02) Analisa frames
    seen = set()
    inside_cam_bb = set()  # se câmera entra no bb do objeto em algum frame

    for f in frames:
        cmds.currentTime(f, edit=True)

        cam_pos, cam_fwd = _get_camera_world_pos_and_forward(cam)
        cam_pos_xyz = (cam_pos.x, cam_pos.y, cam_pos.z)

        for t in objects:
            if not cmds.objExists(t):
                continue

            # BBOX do transform (em world)
            try:
                bb = _exact_world_bbox(t)
            except Exception:
                continue

            # Regra: se câmera está dentro do BB do objeto -> nunca entra no BEHIND_CAMERA
            if _point_inside_bb(cam_pos_xyz, bb):
                inside_cam_bb.add(t)
                seen.add(t)
                continue

            center = _bbox_center_from_bb(bb)
            obj_pos = _as_mvector(center)
            v = obj_pos - cam_pos
            dp = cam_fwd * v

            # dp > 0: à frente da câmera (pela lógica do vetor forward)
            if dp > 0.0:
                seen.add(t)

    # restaura tempo
    cmds.currentTime(original_time, edit=True)

    # 03) Monta BEHIND_CAMERA
    behind = [t for t in objects if (t not in seen) and (t not in inside_cam_bb)]
    if behind:
        cmds.sets(behind, add=set_behind)

    # 04) Esconde os do set BEHIND_CAMERA (sem revelar nada)
    hidden = 0
    skipped = 0
    for t in behind:
        if not cmds.objExists(t):
            continue
        if _transform_contains_light_shape(t):
            skipped += 1
            continue
        try:
            # não mexe se estiver locked
            if cmds.getAttr(t + ".visibility", lock=True):
                skipped += 1
                continue
            # não revela, só esconde se estiver visível
            if cmds.getAttr(t + ".visibility") != 0:
                cmds.setAttr(t + ".visibility", 0)
                hidden += 1
        except Exception:
            skipped += 1

    if verbose:
        print(
            "[analyze_5frames_create_sets_and_hide] cam=%s timeline=[%s..%s] frames=%s"
            % (cam, str(tmin), str(tmax), str(frames))
        )
        print(
            "[sets] %s=%d members | %s=%d members"
            % (SET_OBJECTS, len(objects), SET_BEHIND, len(behind))
        )
        print(
            "[hide] hidden=%d skipped=%d"
            % (hidden, skipped)
        )

    return {
        "camera": cam,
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


# Executa direto ao rodar o script:
analyze_5frames_create_sets_and_hide()