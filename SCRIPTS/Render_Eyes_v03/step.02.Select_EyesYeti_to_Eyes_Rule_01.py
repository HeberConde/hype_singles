import maya.cmds as cmds
import maya.app.renderSetup.model.renderSetup as renderSetup


def _short_name(dag_path):
    return dag_path.split("|")[-1] if dag_path else dag_path

def _strip_namespace(name):
    return name.split(":")[-1] if name else name

def _clean_name(dag_path):
    return _strip_namespace(_short_name(dag_path))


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


def select_yeti_grp_eyebrow_filtered():
    ref_keywords = ["pintinho_amarelinho", "gaviaozinho", "gaviazinha"]
    target_group_name = "YETI_GRP"
    eyebrow_kw = "eyebrow"

    ref_nodes = cmds.ls(type="reference") or []
    if not ref_nodes:
        cmds.warning("Nao encontrei reference nodes na cena.")
        return

    matched_rfns = []
    for rfn in ref_nodes:
        if rfn == "sharedReferenceNode":
            continue

        try:
            fn = cmds.referenceQuery(rfn, filename=True)
        except:
            continue

        if not fn:
            continue

        import unicodedata
        fn_clean = ''.join(c for c in unicodedata.normalize('NFD', fn) if unicodedata.category(c) != 'Mn').replace("\\", "/").lower()
        if any(k in fn_clean for k in ref_keywords):
            matched_rfns.append(rfn)

    selection = []

    for rfn in matched_rfns:
        try:
            nodes = cmds.referenceQuery(rfn, nodes=True, dagPath=True) or []
        except:
            nodes = []

        transforms = [n for n in nodes if n and cmds.objExists(n) and cmds.nodeType(n) == "transform"]

        yeti_grps = [t for t in transforms if _clean_name(t) == target_group_name]

        for yg in yeti_grps:
            desc = cmds.listRelatives(yg, allDescendents=True, fullPath=True, type="transform") or []

            for d in desc:
                if eyebrow_kw not in _clean_name(d).lower():
                    continue

                # 🔥 FILTROS NOVOS
                if _is_texture_reference(d):
                    continue

                if _is_yeti_groom(d):
                    continue

                selection.append(d)

    selection = [n for n in selection if n and cmds.objExists(n)]

    if not selection:
        cmds.warning('Nenhum eyebrow valido encontrado.')
        return

    cmds.select(selection, replace=True)
    print("Selecionados {} item(ns) filtrados.".format(len(selection)))

    # --- adiciona ao collection ---
    eyes_collection = _get_or_create_layer_and_collection("EYES", "EYE")

    existing = []
    try:
        existing = list(eyes_collection.getSelector().staticSelection)
    except:
        pass

    merged = list(set(existing + selection))
    eyes_collection.getSelector().staticSelection.set(merged)

    print("Adicionados ao Collection EYE.")


# Executar
select_yeti_grp_eyebrow_filtered()