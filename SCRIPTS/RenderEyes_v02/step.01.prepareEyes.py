import maya.cmds as cmds
import maya.app.renderSetup.model.renderSetup as renderSetup


# ------------------------------------------------------------
# Utils
# ------------------------------------------------------------

def _short_name(dag_path):
    return dag_path.split("|")[-1] if dag_path else dag_path


def _strip_namespace(name):
    return name.split(":")[-1] if name else name


def _clean_name(dag_path):
    return _strip_namespace(_short_name(dag_path))


def _depth(dag_path):
    return len([p for p in dag_path.split("|") if p])


def _is_texture_reference(transform):
    shapes = cmds.listRelatives(transform, shapes=True, fullPath=True) or []
    for s in shapes:
        if cmds.nodeType(s) == "mesh":
            try:
                if cmds.getAttr(s + ".intermediateObject"):
                    return True
            except:
                pass
    return False


def _is_yeti_groom(transform):
    shapes = cmds.listRelatives(transform, shapes=True, fullPath=True) or []
    for s in shapes:
        if cmds.nodeType(s) == "pgYetiGroom":
            return True
    return False


# ------------------------------------------------------------
# Render Setup Helpers
# ------------------------------------------------------------

def _get_or_create_layer_and_collection(layer_name, collection_name):

    rs = renderSetup.instance()

    layer = None
    for l in rs.getRenderLayers():
        if l.name() == layer_name:
            layer = l
            break

    if not layer:
        layer = rs.createRenderLayer(layer_name)

    rs.switchToLayer(layer)

    coll = None
    for c in layer.getCollections():
        if c.name() == collection_name:
            coll = c
            break

    if not coll:
        coll = layer.createCollection(collection_name)

    return coll


def _static_get(collection):

    sel = collection.getSelector()
    ss = getattr(sel, "staticSelection", None)

    if not ss:
        return []

    try:
        return list(ss)
    except:
        pass

    try:
        return list(ss.get())
    except:
        pass

    return []


def _static_set(collection, items):

    sel = collection.getSelector()
    ss = getattr(sel, "staticSelection", None)

    try:
        ss.set(items)
        return True
    except:
        pass

    try:
        sel.setStaticSelection(items)
        return True
    except:
        pass

    return False


# ------------------------------------------------------------
# STEP 01
# GEO EYES
# ------------------------------------------------------------

def collect_eye_geo_from_refs():

    ref_keywords = ["pintinho_amarelinho", "gaviaozinho", "gaviazinha"]

    grp_keywords = [
        "eyebrows_geo_grp",
        "eyelashes_geo_grp",
        "eyes_geo_grp"
    ]

    ref_nodes = cmds.ls(type="reference") or []
    selection = []

    for rfn in ref_nodes:

        if rfn == "sharedReferenceNode":
            continue

        try:
            fn = cmds.referenceQuery(rfn, filename=True)
        except:
            continue

        if not fn:
            continue

        fn = fn.replace("\\", "/").lower()

        if not any(k in fn for k in ref_keywords):
            continue

        try:
            nodes = cmds.referenceQuery(rfn, nodes=True, dagPath=True) or []
        except:
            continue

        transforms = [
            n for n in nodes
            if cmds.objExists(n) and cmds.nodeType(n) == "transform"
        ]

        for kw in grp_keywords:

            candidates = [
                t for t in transforms
                if kw in _clean_name(t).lower()
            ]

            if candidates:
                topmost = min(candidates, key=_depth)
                selection.append(topmost)

    return selection


# ------------------------------------------------------------
# STEP 02
# YETI EYEBROW
# ------------------------------------------------------------

def collect_yeti_eyebrows():

    ref_keywords = ["pintinho_amarelinho", "gaviaozinho", "gaviazinha"]
    selection = []

    ref_nodes = cmds.ls(type="reference") or []

    for rfn in ref_nodes:

        if rfn == "sharedReferenceNode":
            continue

        try:
            fn = cmds.referenceQuery(rfn, filename=True)
        except:
            continue

        if not fn:
            continue

        fn = fn.replace("\\", "/").lower()

        if not any(k in fn for k in ref_keywords):
            continue

        try:
            nodes = cmds.referenceQuery(rfn, nodes=True, dagPath=True) or []
        except:
            continue

        transforms = [
            n for n in nodes
            if cmds.objExists(n) and cmds.nodeType(n) == "transform"
        ]

        yeti_grps = [
            t for t in transforms
            if _clean_name(t) == "YETI_GRP"
        ]

        for yg in yeti_grps:

            desc = cmds.listRelatives(
                yg,
                allDescendents=True,
                fullPath=True,
                type="transform"
            ) or []

            for d in desc:

                name = _clean_name(d).lower()

                if "eyebrow" not in name:
                    continue

                if _is_texture_reference(d):
                    continue

                if _is_yeti_groom(d):
                    continue

                selection.append(d)

    return selection


# ------------------------------------------------------------
# MAIN
# ------------------------------------------------------------

def build_eye_collection():

    geo_items = collect_eye_geo_from_refs()
    yeti_items = collect_yeti_eyebrows()

    combined = list(set(geo_items + yeti_items))

    if not combined:
        cmds.warning("Nada encontrado para adicionar.")
        return

    cmds.select(combined, replace=True)

    eyes_collection = _get_or_create_layer_and_collection("EYE", "EYES")

    existing = _static_get(eyes_collection)

    merged = list(set(existing + combined))

    if not _static_set(eyes_collection, merged):
        cmds.warning("Falha ao atualizar collection.")
        return

    print("Itens GEO encontrados :", len(geo_items))
    print("Itens YETI encontrados:", len(yeti_items))
    print("Total adicionados     :", len(combined))


# ------------------------------------------------------------
# EXECUTE
# ------------------------------------------------------------

build_eye_collection()