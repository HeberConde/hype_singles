import maya.cmds as cmds
import maya.app.renderSetup.model.renderSetup as renderSetup

DEBUG = False  # True para prints

# ----------------------------
# UTILIDADES
# ----------------------------

def _short_name(dag_path):
    return dag_path.split("|")[-1] if dag_path else dag_path

def _strip_namespace(name):
    return name.split(":")[-1] if name else name

def _clean_name(dag_path):
    return _strip_namespace(_short_name(dag_path))

def _get_parent(node):
    p = cmds.listRelatives(node, parent=True, fullPath=True) or []
    return p[0] if p else None

def _dag_depth(node):
    return node.count("|")

def _is_referenced(node):
    try:
        return bool(cmds.referenceQuery(node, isNodeReferenced=True))
    except Exception:
        return False

def _reference_root_transform(node):
    """
    Root do "bloco": para referências concatenadas, sobe enquanto parent também é referenciado.
    Para não-referenciado, sobe até o transform top-level do mundo.
    """
    if not cmds.objExists(node):
        return node

    cur = node
    while True:
        p = _get_parent(cur)
        if not p:
            break

        if _is_referenced(cur):
            if _is_referenced(p):
                cur = p
                continue
            break
        else:
            cur = p
            continue

    return cur

def _dedupe_keep_order(seq):
    seen = set()
    out = []
    for x in seq:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out

def _keep_only_global_topmost(nodes_long):
    node_set = set(nodes_long)
    nodes_sorted = sorted(nodes_long, key=_dag_depth)  # mais altos primeiro
    keep = []

    for n in nodes_sorted:
        cur = n
        is_child_of_other_selected = False
        while True:
            p = _get_parent(cur)
            if not p:
                break
            if p in node_set:
                is_child_of_other_selected = True
                break
            cur = p

        if not is_child_of_other_selected:
            keep.append(n)

    return _dedupe_keep_order(keep)

# ----------------------------
# VISIBILIDADE (hidden direto/hierárquico/override)
# ----------------------------

def _override_hides(node):
    try:
        if cmds.attributeQuery("overrideEnabled", node=node, exists=True) and \
           cmds.attributeQuery("overrideVisibility", node=node, exists=True):
            if cmds.getAttr(node + ".overrideEnabled"):
                return cmds.getAttr(node + ".overrideVisibility") == 0
    except Exception:
        pass
    return False

def _is_effectively_visible(transform):
    cur = transform
    while cur:
        if not cmds.objExists(cur):
            return False

        try:
            if cmds.attributeQuery("visibility", node=cur, exists=True):
                if cmds.getAttr(cur + ".visibility") == 0:
                    return False
        except Exception:
            pass

        if _override_hides(cur):
            return False

        cur = _get_parent(cur)

    return True

# ----------------------------
# REFERÊNCIA: ignorar se path contém character/characters
# ----------------------------

def _get_reference_filename_lower(node):
    try:
        if not cmds.referenceQuery(node, isNodeReferenced=True):
            return None
        ref_node = cmds.referenceQuery(node, referenceNode=True)
        path = cmds.referenceQuery(ref_node, filename=True, withoutCopyNumber=True)
        if path:
            import unicodedata
            path_clean = ''.join(c for c in unicodedata.normalize('NFD', path) if unicodedata.category(c) != 'Mn')
            return path_clean.replace("\\", "/").lower()
    except Exception:
        pass
    return None

def _ignore_if_ref_path_has_characters(node):
    """
    Ignora TODO objeto referenciado cujo path contenha 'character' ou 'characters'
    (case-insensitive).
    """
    ref_path = _get_reference_filename_lower(node)
    if not ref_path:
        return False
    return ("character" in ref_path) or ("characters" in ref_path)

# ----------------------------
# EXCLUSÃO POR BLOCO: camera/light
# ----------------------------

def _collect_excluded_roots_by_cameras_lights():
    excluded = set()

    # Cameras (Regra Removida por solicitacao do usuario)
    pass

    # Lights
    all_shapes = cmds.ls(dag=True, long=True, shapes=True) or []
    for shp in all_shapes:
        try:
            t = cmds.nodeType(shp)
        except Exception:
            continue
        if t.endswith("Light"):
            lgt_xform = (cmds.listRelatives(shp, parent=True, fullPath=True) or [None])[0]
            if lgt_xform:
                excluded.add(_reference_root_transform(lgt_xform))

    return excluded

# ----------------------------
# ENCONTRA GRUPOS MATTE
# ----------------------------

def find_matte_groups():
    name_keywords = ["props", "environments", "static"]
    ref_keywords  = ["props", "environments"]

    parent_cache = {}
    ref_cache = {}

    def get_parent_cached(node):
        if node in parent_cache:
            return parent_cache[node]
        p = cmds.listRelatives(node, parent=True, fullPath=True) or []
        parent_cache[node] = p[0] if p else None
        return parent_cache[node]

    def ref_filename_cached(node):
        if node in ref_cache:
            return ref_cache[node]
        try:
            if cmds.referenceQuery(node, isNodeReferenced=True):
                fn = cmds.referenceQuery(node, filename=True)
                fn = (fn or "").replace("\\", "/")
                import unicodedata
                fn_clean = ''.join(c for c in unicodedata.normalize('NFD', fn) if unicodedata.category(c) != 'Mn')
                ref_cache[node] = fn_clean
                return fn_clean
        except Exception:
            pass
        ref_cache[node] = None
        return None

    excluded_roots = _collect_excluded_roots_by_cameras_lights()

    all_transforms = cmds.ls(type="transform", long=True) or []
    selected = []

    dbg = {"kept": 0, "skip_camlight_root": 0, "skip_hidden": 0, "skip_ref_characters": 0, "no_match": 0}

    for node in all_transforms:
        node_root = _reference_root_transform(node)
        if node_root in excluded_roots:
            dbg["skip_camlight_root"] += 1
            continue

        highest_match = None
        cur = node

        while cur:
            nm = _clean_name(cur).lower()
            name_match = any(k in nm for k in name_keywords)

            ref_match = False
            fn = ref_filename_cached(cur)
            if fn:
                f_low = fn.lower()
                ref_match = any(k in f_low for k in ref_keywords)

            if name_match or ref_match:
                highest_match = cur

            cur = get_parent_cached(cur)

        if not highest_match:
            dbg["no_match"] += 1
            continue

        # hidden direto/hierárquico/override
        if not _is_effectively_visible(highest_match):
            dbg["skip_hidden"] += 1
            continue

        # NOVA regra: ignorar todo referenciado cujo path contenha character(s)
        if _ignore_if_ref_path_has_characters(highest_match):
            dbg["skip_ref_characters"] += 1
            continue

        selected.append(highest_match)
        dbg["kept"] += 1

    selected = _dedupe_keep_order(selected)
    selected = _keep_only_global_topmost(selected)
    selected = [n for n in selected if _is_effectively_visible(n)]

    if DEBUG:
        print("---- find_matte_groups DEBUG ----")
        for k, v in dbg.items():
            print(f"{k}: {v}")
        print(f"final_selected: {len(selected)}")

    return selected

# ----------------------------
# CRIA RENDER LAYER E COLLECTION MATTE
# ----------------------------

def create_eye_render_layer():
    rs = renderSetup.instance()

    # Cria ou pega o layer EYES
    layer = None
    for l in rs.getRenderLayers():
        if l.name() == "EYES":
            layer = l
            break

    if not layer:
        layer = rs.createRenderLayer("EYES")
        print("Render Layer EYES criado.")
    else:
        print("Render Layer EYES ja existe.")

    rs.switchToLayer(layer)

    # MATTE collection
    matte_collection = None
    for c in layer.getCollections():
        if c.name() == "MATTE":
            matte_collection = c
            break

    if not matte_collection:
        matte_collection = layer.createCollection("MATTE")
        print("Collection MATTE criada.")
    else:
        print("Collection MATTE ja existe.")

    matte_members = find_matte_groups()

    if matte_members:
        matte_collection.getSelector().staticSelection.set(matte_members)
        print(f"MATTE populada com {len(matte_members)} objetos.")
    else:
        print("Nenhum objeto encontrado para MATTE.")

    print("Setup do Render Layer EYES concluido (sem criar Eye).")

# Executar
create_eye_render_layer()