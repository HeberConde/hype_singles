import maya.cmds as cmds

# -------------------------
# Helpers (Render Setup)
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

    try:
        return walk(layer.getCollections())
    except Exception:
        return None


def _get_static_selection_obj(selector):
    """Tenta obter o objeto de seleção estática do selector (variações de API)."""
    if selector is None:
        return None

    if hasattr(selector, "staticSelection"):
        try:
            ss = getattr(selector, "staticSelection")
            if callable(ss):
                ss = ss()
            return ss
        except Exception:
            pass

    for meth in ("getStaticSelection", "getSelection", "selection"):
        if hasattr(selector, meth):
            try:
                return getattr(selector, meth)()
            except Exception:
                pass

    return None


def _static_selection_to_list(static_sel):
    """Converte StaticSelection em lista de DAG paths."""
    if not static_sel:
        return []

    for meth in ("get", "asList", "members", "items", "getSelection", "getMembers"):
        if hasattr(static_sel, meth):
            try:
                out = getattr(static_sel, meth)()
                if out:
                    return list(out)
            except Exception:
                pass

    try:
        return list(static_sel)
    except Exception:
        return []


def _override_exists(collection, attr_name):
    """Checa se já existe override absoluto para attr_name nessa collection."""
    try:
        ovs = collection.getOverrides() or []
    except Exception:
        return False

    for ov in ovs:
        try:
            if hasattr(ov, "attributeName") and ov.attributeName() == attr_name:
                return True
        except Exception:
            pass
    return False


def _create_absolute_override_compat(collection, sample_node, attr_name):
    """
    Compat: diferentes versões do Maya/RenderSetup mudam a assinatura:
      - createAbsoluteOverride(attrName)
      - createAbsoluteOverride(nodeName, attrName)
    """
    # 1) Novo/algumas builds
    try:
        return collection.createAbsoluteOverride(attr_name)
    except Exception:
        pass

    # 2) Sua build (pede nodeName + attrName)
    try:
        return collection.createAbsoluteOverride(sample_node, attr_name)
    except Exception as e:
        raise RuntimeError(str(e))


# -------------------------
# Helpers (Scene / DAG)
# -------------------------
def _to_transform(node):
    """Garante um transform válido (se receber shape, sobe para o transform)."""
    if not node or not cmds.objExists(node):
        return None
    nt = cmds.nodeType(node)
    if nt == "transform":
        return node
    parents = cmds.listRelatives(node, parent=True, fullPath=True) or []
    if parents and cmds.objExists(parents[0]) and cmds.nodeType(parents[0]) == "transform":
        return parents[0]
    return None


def _first_geo_shape_under_groups(groups):
    """
    Dado uma lista de 'groups' (transforms), encontra o primeiro shape de geometria
    que seja descendente de algum deles.
    """
    geo_types = ("mesh", "nurbsSurface", "subdiv")

    norm_groups = []
    for g in groups or []:
        t = _to_transform(g)
        if t:
            norm_groups.append(cmds.ls(t, long=True)[0])
    norm_groups = list(dict.fromkeys(norm_groups))
    if not norm_groups:
        return None

    for g in norm_groups:
        try:
            shapes = cmds.listRelatives(g, allDescendents=True, fullPath=True, type=geo_types) or []
        except Exception:
            shapes = []

        for s in shapes:
            if not s or not cmds.objExists(s):
                continue
            try:
                if cmds.attributeQuery("intermediateObject", node=s, exists=True) and cmds.getAttr(s + ".intermediateObject"):
                    continue
            except Exception:
                pass
            return s

    return None


def _ensure_mtoa_loaded():
    """Tenta garantir que o MtoA (mtoa) esteja carregado."""
    try:
        if cmds.pluginInfo("mtoa", q=True, loaded=True):
            return True
    except Exception:
        pass
    try:
        cmds.loadPlugin("mtoa")
        return True
    except Exception:
        return False


# -------------------------
# Main
# -------------------------
def select_one_shape_from_matte_groups_and_create_aimatte_override(
    layer_name="EYES",
    collection_name="MATTE",
    override_value=1,
    verbose=True
):
    from maya.app.renderSetup.model import renderSetup

    _ensure_mtoa_loaded()

    rs = renderSetup.instance()
    layer = rs.getRenderLayer(layer_name)
    if not layer:
        raise RuntimeError(f"[MATTE] Render Layer '{layer_name}' não encontrada.")

    collection = _find_collection_recursive(layer, collection_name)
    if not collection:
        raise RuntimeError(f"[MATTE] Collection '{collection_name}' não encontrada na layer '{layer_name}'.")

    selector = collection.getSelector()
    static_sel = _get_static_selection_obj(selector)
    if not static_sel:
        raise RuntimeError(f"[MATTE] Não consegui acessar staticSelection do selector da collection '{collection_name}'.")

    groups = _static_selection_to_list(static_sel)
    if not groups:
        raise RuntimeError(f"[MATTE] A collection '{collection_name}' parece vazia (não consegui ler membros).")

    shape = _first_geo_shape_under_groups(groups)
    if not shape:
        raise RuntimeError(f"[MATTE] Não encontrei nenhum shape de geometria descendente dos grupos em '{collection_name}'.")

    cmds.select(shape, r=True)

    if not cmds.attributeQuery("aiMatte", node=shape, exists=True):
        raise RuntimeError(
            f"[MATTE] O shape '{shape}' não tem o atributo 'aiMatte'. "
            f"Confirme se o MtoA está carregado e se o shape é compatível."
        )

    if _override_exists(collection, "aiMatte"):
        if verbose:
            print(f"[MATTE] Override já existe para 'aiMatte' em {layer_name}/{collection_name}.")
            print(f"[MATTE] Shape selecionado: {shape}")
        return True

    # ✅ AQUI está a correção (compatível com as duas assinaturas)
    try:
        ov = _create_absolute_override_compat(collection, shape, "aiMatte")
    except Exception as e:
        raise RuntimeError(f"[MATTE] Falha ao criar Absolute Override para 'aiMatte': {e}")

    # Seta valor no override
    try:
        if hasattr(ov, "setAttrValue"):
            ov.setAttrValue(int(bool(override_value)))
        else:
            try:
                cmds.setAttr(ov.name() + ".attrValue", int(bool(override_value)))
            except Exception:
                pass
    except Exception:
        pass

    if verbose:
        print(f"[MATTE] Shape selecionado: {shape}")
        print(f"[MATTE] Criado Absolute Override em {layer_name}/{collection_name}: aiMatte = {int(bool(override_value))}")

    return True


# EXECUTAR
select_one_shape_from_matte_groups_and_create_aimatte_override()