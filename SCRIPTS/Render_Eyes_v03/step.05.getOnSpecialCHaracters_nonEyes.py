import maya.cmds as cmds

# -------------------------
# CONFIG
# -------------------------
ASSET_KEYWORDS = ("pintinho_amarelinho", "gaviaozinho", "gaviazinha")
CHAR_KEYWORDS  = ("character", "characters")
EXCLUDE_GROUPS = ("eyebrows", "eyelashes", "eyes")  # case-insensitive

RENDER_GRP_NAME = "Render_Grp"
GEO_TYPES = ("mesh", "nurbsSurface", "subdiv")

TARGET_LAYER = "EYES"
TARGET_COLLECTION = "MATTE"


# -------------------------
# STRING / FILTER HELPERS
# -------------------------
def _norm(s):
    return (s or "").replace("\\", "/")

def _ci_contains_all_groups(haystack, groups_of_needles):
    """
    groups_of_needles = [(a|b|c), (x|y)]
    True se (qualquer do grupo1) E (qualquer do grupo2)
    """
    h = (haystack or "").lower()
    for grp in groups_of_needles:
        if not any(n.lower() in h for n in grp):
            return False
    return True


# -------------------------
# VISIBILITY / GEO HELPERS
# -------------------------
def _is_visible_hier(node):
    """Visibilidade considerando hierarquia (visibility)."""
    if not node or not cmds.objExists(node):
        return False

    cur = node
    while cur:
        try:
            if cmds.attributeQuery("visibility", node=cur, exists=True):
                if not cmds.getAttr(cur + ".visibility"):
                    return False
        except Exception:
            return False

        parents = cmds.listRelatives(cur, parent=True, fullPath=True) or []
        cur = parents[0] if parents else None

    return True

def _has_immediate_geo_child(transform_node):
    """
    True se o transform tiver, como FILHO DIRETO, um shape de geometria.
    Ignora shapes intermediate.
    """
    if not transform_node or not cmds.objExists(transform_node):
        return False
    if cmds.nodeType(transform_node) != "transform":
        return False

    shapes = cmds.listRelatives(
        transform_node,
        shapes=True,
        noIntermediate=True,
        fullPath=True
    ) or []

    if not shapes:
        return False

    for s in shapes:
        try:
            if cmds.nodeType(s) in GEO_TYPES:
                return True
        except Exception:
            pass

    return False


# -------------------------
# REFERENCE HELPERS
# -------------------------
def _list_reference_nodes():
    refs = cmds.ls(type="reference") or []
    return [r for r in refs if r != "sharedReferenceNode"]

def _ref_filename(ref_node):
    try:
        if cmds.referenceQuery(ref_node, isLoaded=True):
            return _norm(cmds.referenceQuery(ref_node, filename=True))
    except Exception:
        pass
    return None

def _ref_namespace(ref_node):
    try:
        ns = cmds.referenceQuery(ref_node, namespace=True) or ""
        return ns[1:] if ns.startswith(":") else ns
    except Exception:
        return ""

def _find_render_grp_in_namespace(ns):
    """Procura Render_Grp dentro do namespace."""
    if not ns:
        return None

    direct = f"{ns}:{RENDER_GRP_NAME}"
    if cmds.objExists(direct) and cmds.nodeType(direct) == "transform":
        return cmds.ls(direct, long=True)[0]

    candidates = cmds.ls(f"{ns}:*", type="transform", long=True) or []
    for c in candidates:
        short = c.split("|")[-1].split(":")[-1]
        if short == RENDER_GRP_NAME:
            return c

    return None


# -------------------------
# RENDER SETUP HELPERS (Maya 2023-safe)
# -------------------------
def _find_collection_recursive(layer, collection_name):
    """Procura collection por nome (recursivo) dentro da layer."""
    def walk(cols):
        for c in cols or []:
            try:
                if c.name() == collection_name:
                    return c
            except Exception:
                pass
            try:
                found = walk(c.getCollections())
                if found:
                    return found
            except Exception:
                pass
        return None
    return walk(layer.getCollections())

def _get_static_selection_obj(selector):
    """
    Maya 2023: prefira selector.staticSelection (atributo), não selector.staticSelection()
    (que às vezes retorna string).
    """
    if selector is None:
        return None

    # 1) atributo (preferido)
    if hasattr(selector, "staticSelection"):
        try:
            ss = getattr(selector, "staticSelection")
            # se for callable em alguma build, chama
            if callable(ss):
                ss = ss()
            # aqui esperamos um objeto StaticSelection (não string)
            if ss and not isinstance(ss, str):
                return ss
        except Exception:
            pass

    # 2) fallbacks
    for meth in ("getStaticSelection", "getSelection", "selection"):
        if hasattr(selector, meth):
            try:
                ss = getattr(selector, meth)()
                if ss and not isinstance(ss, str):
                    return ss
            except Exception:
                pass

    return None

def _static_selection_add(static_sel, nodes):
    """Tenta adicionar nodes ao StaticSelection com diferentes APIs."""
    if not static_sel:
        raise RuntimeError("StaticSelection inválido (None).")

    if isinstance(static_sel, str):
        raise RuntimeError(
            "StaticSelection retornou string. Isso indica uso da API errada. "
            "Use selector.staticSelection (sem parênteses)."
        )

    nodes = [n for n in (nodes or []) if n and cmds.objExists(n)]
    if not nodes:
        return

    # tenta métodos comuns
    for meth in ("add", "append", "addMembers", "addItems"):
        if hasattr(static_sel, meth):
            try:
                getattr(static_sel, meth)(nodes)
                return
            except Exception:
                pass

    # fallback final: tenta adicionar 1 por 1 via add()
    if hasattr(static_sel, "add"):
        for n in nodes:
            try:
                static_sel.add(n)
            except Exception:
                pass
        return

    raise RuntimeError("Não encontrei um método compatível para adicionar itens ao StaticSelection.")

def _add_nodes_to_matte_collection(nodes, layer_name=TARGET_LAYER, collection_name=TARGET_COLLECTION):
    from maya.app.renderSetup.model import renderSetup

    rs = renderSetup.instance()
    layer = rs.getRenderLayer(layer_name)
    if not layer:
        raise RuntimeError(f"[MATTE] Render Layer '{layer_name}' não encontrada.")

    col = _find_collection_recursive(layer, collection_name)
    if not col:
        raise RuntimeError(f"[MATTE] Collection '{collection_name}' não encontrada na layer '{layer_name}'.")

    selector = col.getSelector()
    static_sel = _get_static_selection_obj(selector)
    if not static_sel:
        raise RuntimeError(f"[MATTE] Não consegui acessar StaticSelection da collection '{collection_name}'.")

    _static_selection_add(static_sel, nodes)


# -------------------------
# MAIN
# -------------------------
def select_groups_and_add_to_eye_matte(verbose=True):
    """
    Seleciona groups dentro de Render_Grp (refs filtradas) que:
      - não contenham eyebrows/eyelashes/eyes
      - estejam visíveis (inclui hierarquia)
      - tenham geometria como filho imediato
    E adiciona à RenderLayer EYES / Collection MATTE.
    """
    refs = _list_reference_nodes()

    picked = []
    matched_refs = 0
    found_rg = 0

    for ref in refs:
        path = _ref_filename(ref)
        if not path:
            continue

        if not _ci_contains_all_groups(path, [ASSET_KEYWORDS, CHAR_KEYWORDS]):
            continue

        matched_refs += 1

        ns = _ref_namespace(ref)
        rg = _find_render_grp_in_namespace(ns)
        if not rg:
            if verbose:
                print(f"[Render_Grp] NÃO achei '{RENDER_GRP_NAME}' no ns='{ns}' | {path}")
            continue

        found_rg += 1

        desc = cmds.listRelatives(rg, allDescendents=True, type="transform", fullPath=True) or []
        for t in desc:
            tl = t.lower()

            if any(k in tl for k in (e.lower() for e in EXCLUDE_GROUPS)):
                continue

            if not _is_visible_hier(t):
                continue

            if not _has_immediate_geo_child(t):
                continue

            picked.append(t)

    # unique
    seen = set()
    final = []
    for x in picked:
        if x not in seen:
            final.append(x)
            seen.add(x)

    # select
    if final:
        cmds.select(final, r=True)
    else:
        cmds.select(clear=True)

    # add to MATTE collection
    if final:
        _add_nodes_to_matte_collection(final, TARGET_LAYER, TARGET_COLLECTION)

    if verbose:
        print("--------------------------------------------------")
        print(f"[Render_Grp] Referências que bateram no filtro: {matched_refs}")
        print(f"[Render_Grp] Render_Grp encontrados: {found_rg}")
        print(f"[Render_Grp] Selecionados (geo child imediato): {len(final)}")
        print(f"[MATTE] Adicionados em {TARGET_LAYER}/{TARGET_COLLECTION}: {len(final)}")

    return final


# EXECUTAR
select_groups_and_add_to_eye_matte()