import maya.cmds as cmds
import maya.app.renderSetup.model.renderSetup as renderSetup

def _short_name(dag_path):
    return dag_path.split("|")[-1] if dag_path else dag_path

def _strip_namespace(name):
    # namespaces concatenados: a:b:c -> c
    return name.split(":")[-1] if name else name

def _clean_name(dag_path):
    return _strip_namespace(_short_name(dag_path))

def _depth(dag_path):
    return len([p for p in dag_path.split("|") if p])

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
    """
    Lê a staticSelection do selector de forma compatível com variações do Maya/RenderSetup.
    Retorna lista de DAG paths.
    """
    sel = collection.getSelector()
    ss = getattr(sel, "staticSelection", None)
    if ss is None:
        return []

    for attr in ("get", "getSelection", "asList", "value", "members"):
        fn = getattr(ss, attr, None)
        if callable(fn):
            try:
                val = fn()
                if val is None:
                    continue
                return list(val)
            except Exception:
                pass

    try:
        return list(ss)
    except Exception:
        return []

def _static_set(collection, paths_list):
    """
    Escreve a staticSelection de forma compatível.
    """
    sel = collection.getSelector()
    ss = getattr(sel, "staticSelection", None)

    if ss is not None:
        fn = getattr(ss, "set", None)
        if callable(fn):
            try:
                fn(paths_list)
                return True
            except Exception:
                pass

        fn = getattr(ss, "setSelection", None)
        if callable(fn):
            try:
                fn(paths_list)
                return True
            except Exception:
                pass

    fn = getattr(sel, "setStaticSelection", None)
    if callable(fn):
        try:
            fn(paths_list)
            return True
        except Exception:
            pass

    return False


def select_topmost_eye_groups_from_specific_refs_concatenated():
    # 01) keywords no PATH do arquivo referenciado (case-insensitive)
    ref_keywords = ["pintinho_amarelinho", "gaviaozinho", "gaviazinha"]

    # 02) keywords no NOME do grupo (ignorando namespace)
    grp_keywords = ["eyebrows_geo_grp", "eyelashes_geo_grp", "eyes_geo_grp"]

    # pega todos os reference nodes da cena (inclui nested/concatenadas)
    ref_nodes = cmds.ls(type="reference") or []
    if not ref_nodes:
        cmds.warning("Nao encontrei reference nodes na cena.")
        return

    matched_rfns = []
    for rfn in ref_nodes:
        # pula sharedReferenceNode e afins
        if rfn in ("sharedReferenceNode",):
            continue

        try:
            fn = cmds.referenceQuery(rfn, filename=True)
        except Exception:
            continue

        if not fn:
            continue

        import unicodedata
        fn_clean = ''.join(c for c in unicodedata.normalize('NFD', fn) if unicodedata.category(c) != 'Mn').replace("\\", "/").lower()
        if any(k in fn_clean for k in ref_keywords):
            matched_rfns.append(rfn)

    if not matched_rfns:
        cmds.warning("Nenhuma referencia com keywords foi encontrada no path do arquivo.")
        return

    selection = []

    for rfn in matched_rfns:
        try:
            nodes = cmds.referenceQuery(rfn, nodes=True, dagPath=True) or []
        except Exception:
            nodes = []

        if not nodes:
            continue

        # transforms da referência
        transforms = [n for n in nodes if n and cmds.objExists(n) and cmds.nodeType(n) == "transform"]
        if not transforms:
            continue

        # top-down = menor depth
        for kw in grp_keywords:
            candidates = [t for t in transforms if kw in _clean_name(t).lower()]
            if candidates:
                topmost = min(candidates, key=_depth)
                selection.append(topmost)

    selection = [n for n in selection if n and cmds.objExists(n)]

    if not selection:
        cmds.warning("Nenhum grupo alvo foi encontrado nas referencias filtradas.")
        return

    # Seleciona na cena (pra conferência)
    cmds.select(selection, replace=True)
    print("Selecionados {} item(ns) (refs concatenadas consideradas).".format(len(selection)))

    # --- Adiciona ao Collection EYE do Render Layer EYES (sem apagar o que já existe) ---
    eyes_collection = _get_or_create_layer_and_collection("EYES", "EYE")

    existing = _static_get(eyes_collection)
    existing_set = set(existing)

    merged = list(existing)
    added_count = 0
    for n in selection:
        if n not in existing_set:
            merged.append(n)
            existing_set.add(n)
            added_count += 1

    if not _static_set(eyes_collection, merged):
        cmds.warning("Nao consegui setar staticSelection na Collection EYE (API diferente nesta instalacao).")
        return

    print("Adicionados {} novo(s) item(ns) ao Collection EYE. Total agora: {}.".format(added_count, len(merged)))


# Executar
select_topmost_eye_groups_from_specific_refs_concatenated()