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

        fn_norm = fn.replace("\\", "/")
        if any(k in fn_norm.lower() for k in ref_keywords):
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

    # --- Adiciona ao Collection EYES do Render Layer EYE (sem apagar o que já existe) ---
    eyes_collection = _get_or_create_layer_and_collection("EYE", "EYES")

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
        cmds.warning("Nao consegui setar staticSelection na Collection EYES (API diferente nesta instalacao).")
        return

    print("Adicionados {} novo(s) item(ns) ao Collection EYES. Total agora: {}.".format(added_count, len(merged)))


# Executar
select_topmost_eye_groups_from_specific_refs_concatenated()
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

        fn_norm = fn.replace("\\", "/").lower()
        if any(k in fn_norm for k in ref_keywords):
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

                # ?? FILTROS NOVOS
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
    eyes_collection = _get_or_create_layer_and_collection("EYE", "EYES")

    existing = []
    try:
        existing = list(eyes_collection.getSelector().staticSelection)
    except:
        pass

    merged = list(set(existing + selection))
    eyes_collection.getSelector().staticSelection.set(merged)

    print("Adicionados ao Collection EYES.")


# Executar
select_yeti_grp_eyebrow_filtered()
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
            return path.replace("\\", "/").lower()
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

    # Cameras
    cams = cmds.ls(type="camera", long=True) or []
    for cam_shape in cams:
        cam_xform = (cmds.listRelatives(cam_shape, parent=True, fullPath=True) or [None])[0]
        if cam_xform:
            excluded.add(_reference_root_transform(cam_xform))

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
                ref_cache[node] = fn
                return fn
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

    # Cria ou pega o layer EYE
    layer = None
    for l in rs.getRenderLayers():
        if l.name() == "EYE":
            layer = l
            break

    if not layer:
        layer = rs.createRenderLayer("EYE")
        print("Render Layer EYE criado.")
    else:
        print("Render Layer EYE ja existe.")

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

    print("Setup do Render Layer EYE concluido (sem criar EYES).")

# Executar
create_eye_render_layer()
import maya.cmds as cmds

def _norm_path(p):
    return (p or "").replace("\\", "/").lower()

def _is_valid_ref_node(rn):
    if not rn or rn == "sharedReferenceNode":
        return False
    if not cmds.objExists(rn):
        return False
    return True

def _get_ref_filename(ref_node):
    try:
        return cmds.referenceQuery(ref_node, filename=True)
    except Exception:
        return None

def _reference_passes_filters(filename,
                              include_keyword="characters",
                              exclude_keywords=("pintinho_amarelinho", "gaviaozinho", "gaviazinha")):
    p = _norm_path(filename)
    if include_keyword.lower() not in p:
        return False
    for k in exclude_keywords:
        if k.lower() in p:
            return False
    return True

def _get_top_dag_roots_from_ref(ref_node):
    """
    Retorna transforms de hierarquia mais alta pertencentes à referência.
    Critério: o parent do transform não pertence à mesma referência.
    """
    try:
        nodes = cmds.referenceQuery(ref_node, nodes=True, dagPath=True) or []
    except Exception:
        return []

    dag_nodes = [n for n in nodes if n and cmds.objExists(n)]
    if not dag_nodes:
        return []

    dag_set = set(dag_nodes)
    top_roots = []
    seen = set()

    for n in dag_nodes:
        # Se for shape, sobe pro transform
        if cmds.nodeType(n) != "transform":
            parents = cmds.listRelatives(n, parent=True, fullPath=True) or []
            if not parents:
                continue
            n = parents[0]
            if not cmds.objExists(n) or cmds.nodeType(n) != "transform":
                continue

        if n in seen:
            continue

        parent = (cmds.listRelatives(n, parent=True, fullPath=True) or [None])[0]
        if (not parent) or (parent not in dag_set):
            top_roots.append(n)
            seen.add(n)

    return list(dict.fromkeys(top_roots))

def _find_collection_recursive(root_layer, collection_name):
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
        return walk(root_layer.getCollections())
    except Exception:
        return None

def _get_static_selection_obj(selector):
    """
    Tenta obter o objeto de seleção estática do selector, cobrindo variações de API.
    Retorna None se não for possível.
    """
    if selector is None:
        return None

    # atributo/property
    if hasattr(selector, "staticSelection"):
        try:
            ss = getattr(selector, "staticSelection")
            if callable(ss):
                ss = ss()
            return ss
        except Exception:
            pass

    # métodos alternativos
    for meth in ("getStaticSelection", "getSelection", "selection"):
        if hasattr(selector, meth):
            try:
                return getattr(selector, meth)()
            except Exception:
                pass

    return None

def _prune_redundant_by_hierarchy(nodes):
    """
    Remove redundâncias por hierarquia:
    se um pai já estiver presente, remove todos os descendentes dele.
    Mantém o conjunto mínimo de roots.
    """
    # garante fullPath e existência
    cleaned = []
    for n in (nodes or []):
        if not n or not cmds.objExists(n):
            continue
        # garante long path
        try:
            cleaned.append(cmds.ls(n, long=True)[0])
        except Exception:
            cleaned.append(n)

    cleaned = list(dict.fromkeys(cleaned))  # remove duplicados exatos

    # Ordena por profundidade (pais primeiro)
    def depth(p): return p.count("|")
    cleaned.sort(key=depth)

    kept = []
    kept_prefixes = []  # "|A|" etc

    for n in cleaned:
        redundant = False
        for pref in kept_prefixes:
            if n.startswith(pref):
                redundant = True
                break
        if redundant:
            continue
        kept.append(n)
        kept_prefixes.append(n + "|")

    return kept

def _add_nodes_to_render_setup_collection(nodes,
                                         layer_name="EYE",
                                         collection_name="MATTE",
                                         verbose=True):
    """
    Adiciona 'nodes' na collection estática do Render Setup.
    Tenta add() (não sobrescreve), fallback para set() (pode sobrescrever).
    """
    from maya.app.renderSetup.model import renderSetup

    nodes = [n for n in (nodes or []) if n and cmds.objExists(n)]
    if not nodes:
        if verbose:
            print("[MATTE] Nenhum node válido para adicionar.")
        return False

    rs = renderSetup.instance()
    layer = rs.getRenderLayer(layer_name)
    if not layer:
        print(f"[MATTE] Render Layer '{layer_name}' não encontrada.")
        return False

    collection = _find_collection_recursive(layer, collection_name)
    if not collection:
        print(f"[MATTE] Collection '{collection_name}' não encontrada na layer '{layer_name}' (nem em sub-collections).")
        return False

    selector = collection.getSelector()
    static_sel = _get_static_selection_obj(selector)
    if not static_sel:
        print(f"[MATTE] Não consegui acessar a seleção estática do selector da collection '{collection_name}'.")
        if verbose:
            try:
                print("[MATTE] Tipo do selector:", type(selector))
                print("[MATTE] Atributos do selector (parcial):", [a for a in dir(selector) if not a.startswith("_")][:60])
            except Exception:
                pass
        return False

    # add primeiro (sem sobrescrever)
    if hasattr(static_sel, "add"):
        try:
            static_sel.add(nodes)
            if verbose:
                print(f"[MATTE] Adicionados {len(nodes)} item(ns) via add() em {layer_name}/{collection_name}.")
            return True
        except Exception as e:
            print(f"[MATTE] Falhou add(): {e}")

    # fallback set (pode sobrescrever)
    if hasattr(static_sel, "set"):
        try:
            static_sel.set(nodes)
            if verbose:
                print(f"[MATTE] Setados {len(nodes)} item(ns) via set() em {layer_name}/{collection_name} (fallback).")
            return True
        except Exception as e:
            print(f"[MATTE] Falhou set(): {e}")
            return False

    print("[MATTE] staticSelection não tem add() nem set().")
    if verbose:
        try:
            methods = [m for m in dir(static_sel) if not m.startswith("_")]
            print("[MATTE] Métodos/attrs disponíveis (parcial):", ", ".join(methods[:60]))
            if len(methods) > 60:
                print("[MATTE] ...")
        except Exception:
            pass
    return False

def add_character_ref_roots_to_matte_collection(layer_name="EYE",
                                               collection_name="MATTE",
                                               include_keyword="characters",
                                               exclude_keywords=("pintinho_amarelinho", "gaviaozinho", "gaviazinha"),
                                               also_select_in_viewport=False,
                                               verbose=True):
    """
    1) Encontra referências cujo filename contém include_keyword (case-insensitive),
       exceto se também contiver qualquer exclude_keywords (case-insensitive).
    2) Pega os DAG roots (grupos mais altos) dessas referências.
    3) Remove redundâncias por hierarquia (não adiciona pai+filho).
    4) Adiciona esses roots na collection MATTE do render layer EYE.
    """
    ref_nodes = cmds.ls(type="reference") or []
    ref_nodes = [rn for rn in ref_nodes if _is_valid_ref_node(rn)]

    approved_refs = []
    all_roots = []

    for rn in ref_nodes:
        fn = _get_ref_filename(rn)
        if not fn:
            continue

        if not _reference_passes_filters(fn, include_keyword=include_keyword, exclude_keywords=exclude_keywords):
            continue

        roots = _get_top_dag_roots_from_ref(rn)
        if roots:
            approved_refs.append((rn, fn, roots))
            all_roots.extend(roots)

    # De-dup simples
    all_roots = list(dict.fromkeys(all_roots))

    # ? PRUNE hierárquico (remove redundâncias pai/filho)
    before = len(all_roots)
    all_roots = _prune_redundant_by_hierarchy(all_roots)
    after = len(all_roots)

    if verbose:
        print("========================================")
        print(f"[MATTE] Referências aprovadas: {len(approved_refs)}")
        print(f"[MATTE] Roots coletados (de-dup): {before}")
        print(f"[MATTE] Roots após prune hierárquico: {after}")
        for rn, fn, roots in approved_refs[:15]:
            print(f"  - {rn} | {fn} | roots: {len(roots)}")
        if len(approved_refs) > 15:
            print("  ...")
        print("========================================")

    if not all_roots:
        print("[MATTE] Nenhum root encontrado para adicionar.")
        return False

    if also_select_in_viewport:
        try:
            cmds.select(all_roots, r=True)
        except Exception:
            pass

    return _add_nodes_to_render_setup_collection(all_roots,
                                                 layer_name=layer_name,
                                                 collection_name=collection_name,
                                                 verbose=verbose)

# EXECUTAR
add_character_ref_roots_to_matte_collection()
========================================
[MATTE] Referências aprovadas: 1
[MATTE] Roots coletados (de-dup): 8711
[MATTE] Roots após prune hierárquico: 1
  - Seq10_SH0080_v04:_gaviao_Public_masterRN | L:/GAL/01_production/assets/assets_Z/characters/00006_gaviao/Export/public/master/00006_gaviao_Public_master.ma | roots: 8711
========================================
[MATTE] Adicionados 1 item(ns) via add() em EYE/MATTE.
import maya.cmds as cmds
import maya.app.renderSetup.model.renderSetup as renderSetup

def set_eye_only_renderable_including_base_layer():
    rs = renderSetup.instance()

    # --- encontra o layer EYE ---
    eye_layer = None
    for l in (rs.getRenderLayers() or []):
        if l.name() == "EYE":
            eye_layer = l
            break

    if not eye_layer:
        cmds.warning('Render Layer "EYE" nao existe no Render Setup.')
        return

    # --- garante ativo ---
    try:
        rs.switchToLayer(eye_layer)
    except Exception as e:
        cmds.warning("Nao consegui trocar para o layer EYE via Render Setup: {}".format(e))

    # --- desliga renderable de TODOS os layers do Render Setup (inclusive o default, quando exposto) ---
    all_layers = []
    try:
        all_layers = rs.getRenderLayers() or []
    except Exception:
        all_layers = []

    # Tenta pegar explicitamente o default/base layer, se a API expuser
    for meth in ("getDefaultRenderLayer", "getMasterLayer", "getBaseRenderLayer"):
        fn = getattr(rs, meth, None)
        if callable(fn):
            try:
                dl = fn()
                if dl and dl not in all_layers:
                    all_layers.append(dl)
            except Exception:
                pass

    for l in all_layers:
        try:
            l.setRenderable(False)
        except Exception:
            pass

    # --- força o base legacy node também (aparece como "defaultRenderLayer" no DG) ---
    if cmds.objExists("defaultRenderLayer.renderable"):
        try:
            cmds.setAttr("defaultRenderLayer.renderable", 0)
        except Exception:
            pass

    # --- liga SOMENTE EYE ---
    try:
        eye_layer.setRenderable(True)
    except Exception as e:
        cmds.warning("Nao consegui setar EYE renderable=True: {}".format(e))

    # opcional: reforça que o current layer ficou EYE
    try:
        rs.switchToLayer(eye_layer)
    except Exception:
        pass

    print('OK: EYE ativo e renderable. Base/default e todos os outros layers foram setados como nao-renderable.')

# Executar
set_eye_only_renderable_including_base_layer()
OK: EYE ativo e renderable. Base/default e todos os outros layers foram setados como nao-renderable.
import maya.cmds as cmds

# -------------------------
# Config
# -------------------------
ASSET_KEYWORDS = ("pintinho_amarelinho", "gaviaozinho", "gaviazinha")
CHAR_KEYWORDS  = ("character", "characters")
EXCLUDE_GROUPS = ("eyebrows", "eyelashes", "eyes")  # case-insensitive

RENDER_GRP_NAME = "Render_Grp"
GEO_SHAPE_TYPES = ("mesh", "nurbsSurface", "subdiv")


# -------------------------
# Helpers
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

def _find_render_grp_in_namespace(ns):
    """Procura Render_Grp dentro do namespace."""
    if not ns:
        return None

    direct = f"{ns}:{RENDER_GRP_NAME}"
    if cmds.objExists(direct) and cmds.nodeType(direct) == "transform":
        return cmds.ls(direct, long=True)[0]

    # fallback: varre transforms do namespace e acha basename Render_Grp
    candidates = cmds.ls(f"{ns}:*", type="transform", long=True) or []
    for c in candidates:
        short = c.split("|")[-1].split(":")[-1]
        if short == RENDER_GRP_NAME:
            return c

    return None

def _has_immediate_geo_child(transform_node):
    """
    True se o transform tiver, como FILHO DIRETO, um shape de geometria (mesh/nurbsSurface/subdiv).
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
            if cmds.nodeType(s) in GEO_SHAPE_TYPES:
                return True
        except Exception:
            pass

    return False

def _collect_descendant_transforms(root_grp):
    """Todos os transforms descendentes (não inclui o próprio root_grp)."""
    return cmds.listRelatives(root_grp, allDescendents=True, type="transform", fullPath=True) or []


# -------------------------
# Main
# -------------------------
def select_render_grp_subgroups_with_immediate_geo_child(verbose=True):
    """
    - Filtra referências por path:
        (pintinho_amarelinho|gaviaozinho|gaviazinha) E (character|characters)
    - Dentro do namespace, acha Render_Grp
    - Coleta transforms descendentes
    - Exclui names com eyebrows/eyelashes/eyes
    - Ignora invisíveis (incluindo herdado)
    - Mantém apenas transforms que têm geometria como FILHO DIRETO (shape logo abaixo)
    """
    refs = _list_reference_nodes()
    if not refs:
        if verbose:
            print("[Render_Grp] Nenhuma referência encontrada.")
        cmds.select(clear=True)
        return []

    final = []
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

        desc = _collect_descendant_transforms(rg)

        for t in desc:
            name_l = t.lower()

            # exclui eyes/eyelashes/eyebrows
            if any(k in name_l for k in (e.lower() for e in EXCLUDE_GROUPS)):
                continue

            # ignora invisíveis (incluindo herdado)
            if not _is_visible_hier(t):
                continue

            # ? mantém apenas quem tem geometria como filho imediato
            if not _has_immediate_geo_child(t):
                continue

            final.append(t)

    # remove duplicatas preservando ordem
    seen = set()
    uniq = []
    for x in final:
        if x not in seen:
            uniq.append(x)
            seen.add(x)

    if uniq:
        cmds.select(uniq, r=True)
    else:
        cmds.select(clear=True)

    if verbose:
        print("--------------------------------------------------")
        print(f"[Render_Grp] Referências que bateram no filtro: {matched_refs}")
        print(f"[Render_Grp] Render_Grp encontrados: {found_rg}")
        print(f"[Render_Grp] Selecionados (geo child imediato): {len(uniq)}")

    return uniq


# EXECUTAR
select_render_grp_subgroups_with_immediate_geo_child()
--------------------------------------------------
[Render_Grp] Referências que bateram no filtro: 1
[Render_Grp] Render_Grp encontrados: 1
[Render_Grp] Selecionados (geo child imediato): 14
select -cl  ;
import maya.cmds as cmds


# -------------------------
# CONFIG
# -------------------------

ASSET_KEYWORDS = ("pintinho_amarelinho", "gaviaozinho", "gaviazinha")
CHAR_KEYWORDS  = ("character", "characters")

EXCLUDE_GROUPS = ("eyebrows", "eyelashes", "eyes")

RENDER_GRP_NAME = "Render_Grp"
GEO_TYPES = ("mesh", "nurbsSurface", "subdiv")

TARGET_LAYER = "EYE"
TARGET_COLLECTION = "MATTE"


# -------------------------
# HELPERS
# -------------------------

def _ci_contains_all_groups(text, groups):
    t = text.lower()
    for g in groups:
        if not any(k.lower() in t for k in g):
            return False
    return True


def _is_visible(node):

    cur = node

    while cur:

        try:
            if not cmds.getAttr(cur + ".visibility"):
                return False
        except:
            return False

        p = cmds.listRelatives(cur, parent=True, fullPath=True)

        cur = p[0] if p else None

    return True


def _has_immediate_geo_child(node):

    shapes = cmds.listRelatives(
        node,
        shapes=True,
        noIntermediate=True,
        fullPath=True
    ) or []

    for s in shapes:

        if cmds.nodeType(s) in GEO_TYPES:
            return True

    return False


def _find_render_grp(namespace):

    direct = namespace + ":" + RENDER_GRP_NAME

    if cmds.objExists(direct):
        return cmds.ls(direct, long=True)[0]

    nodes = cmds.ls(namespace + ":*", type="transform", long=True) or []

    for n in nodes:

        short = n.split("|")[-1].split(":")[-1]

        if short == RENDER_GRP_NAME:
            return n

    return None


# -------------------------
# RENDER SETUP HELPERS
# -------------------------

def _find_collection_recursive(layer, name):

    def walk(cols):

        for c in cols:

            if c.name() == name:
                return c

            try:
                found = walk(c.getCollections())

                if found:
                    return found
            except:
                pass

        return None

    return walk(layer.getCollections())


def _add_to_collection(nodes):

    from maya.app.renderSetup.model import renderSetup

    rs = renderSetup.instance()

    layer = rs.getRenderLayer(TARGET_LAYER)

    if not layer:
        raise RuntimeError("Render Layer não encontrada: " + TARGET_LAYER)

    collection = _find_collection_recursive(layer, TARGET_COLLECTION)

    if not collection:
        raise RuntimeError("Collection não encontrada: " + TARGET_COLLECTION)

    selector = collection.getSelector()

    try:
        static_sel = selector.staticSelection()

    except:
        static_sel = selector.getStaticSelection()

    try:
        static_sel.add(nodes)

    except:
        for n in nodes:
            static_sel.add(n)


# -------------------------
# MAIN
# -------------------------

def select_render_geo_groups_and_add_to_matte():

    refs = cmds.ls(type="reference")

    refs = [r for r in refs if r != "sharedReferenceNode"]

    selected = []

    for ref in refs:

        try:
            path = cmds.referenceQuery(ref, filename=True).replace("\\", "/")
        except:
            continue

        if not _ci_contains_all_groups(path, [ASSET_KEYWORDS, CHAR_KEYWORDS]):
            continue

        try:
            ns = cmds.referenceQuery(ref, namespace=True).lstrip(":")
        except:
            continue

        rg = _find_render_grp(ns)

        if not rg:
            continue

        desc = cmds.listRelatives(
            rg,
            allDescendents=True,
            type="transform",
            fullPath=True
        ) or []

        for d in desc:

            name_lower = d.lower()

            if any(k in name_lower for k in EXCLUDE_GROUPS):
                continue

            if not _is_visible(d):
                continue

            if not _has_immediate_geo_child(d):
                continue

            selected.append(d)

    selected = list(dict.fromkeys(selected))

    if selected:
        cmds.select(selected, r=True)
        _add_to_collection(selected)

    else:
        cmds.select(clear=True)

    print("Objetos selecionados:", len(selected))
    print("Adicionados à collection MATTE:", len(selected))


# EXECUTAR
select_render_geo_groups_and_add_to_matte()
# Error: AttributeError: file <maya console> line 142: 'str' object has no attribute 'add'
select -r CASA_GAVIAO_TOP_GAVIAO ;
import maya.cmds as cmds

# -------------------------
# CONFIG
# -------------------------
ASSET_KEYWORDS = ("pintinho_amarelinho", "gaviaozinho", "gaviazinha")
CHAR_KEYWORDS  = ("character", "characters")
EXCLUDE_GROUPS = ("eyebrows", "eyelashes", "eyes")  # case-insensitive

RENDER_GRP_NAME = "Render_Grp"
GEO_TYPES = ("mesh", "nurbsSurface", "subdiv")

TARGET_LAYER = "EYE"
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
    E adiciona à RenderLayer EYE / Collection MATTE.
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
--------------------------------------------------
[Render_Grp] Referências que bateram no filtro: 1
[Render_Grp] Render_Grp encontrados: 1
[Render_Grp] Selecionados (geo child imediato): 14
[MATTE] Adicionados em EYE/MATTE: 14
file -f -options "v=0;"  -ignoreVersion  -typ "mayaAscii" -o "L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma";addRecentFile("L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma", "mayaAscii");
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 79: RuntimeError: file <maya console> line 1: Plug-in, "3delight_for_maya2008", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 80: RuntimeError: file <maya console> line 1: Plug-in, "COLLADA", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 81: RuntimeError: file <maya console> line 1: Plug-in, "3delight_for_maya2012", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 82: RuntimeError: file <maya console> line 1: Plug-in, "rig_skinFixNode_loader.py", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 83: RuntimeError: file <maya console> line 1: Plug-in, "CpClothPlugin", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 84: RuntimeError: file <maya console> line 1: Plug-in, "AT_MPView", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 85: RuntimeError: file <maya console> line 1: Plug-in, "ByronsPolyTools", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 86: RuntimeError: file <maya console> line 1: Plug-in, "px_hwProjectionShader", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 87: RuntimeError: file <maya console> line 1: Plug-in, "CorrectiveShape70", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 88: RuntimeError: file <maya console> line 1: Plug-in, "xfrog4.5", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 89: RuntimeError: file <maya console> line 1: Plug-in, "DisplaceD", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 90: RuntimeError: file <maya console> line 1: Plug-in, "FurryBall_2009_x86", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 91: RuntimeError: file <maya console> line 1: Plug-in, "hctMayaSceneExport", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 92: RuntimeError: file <maya console> line 1: Plug-in, "GeoMaya", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 93: RuntimeError: file <maya console> line 1: Plug-in, "MayaShockwave3DExporter", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 94: RuntimeError: file <maya console> line 1: Plug-in, "px_ponga", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 96: RuntimeError: file <maya console> line 1: Plug-in, "vrayformaya2008", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 97: RuntimeError: file <maya console> line 1: Plug-in, "RNAMayaShader", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 98: RuntimeError: file <maya console> line 1: Plug-in, "RenderMan_for_Maya", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 99: RuntimeError: file <maya console> line 1: Plug-in, "TurtleForMaya2009", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 101: RuntimeError: file <maya console> line 1: Plug-in, "vrayformaya", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 102: RuntimeError: file <maya console> line 1: Plug-in, "faceMachine", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 103: RuntimeError: file <maya console> line 1: Plug-in, "TurtleForMaya60", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 104: RuntimeError: file <maya console> line 1: Plug-in, "TurtleForMaya65", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 105: RuntimeError: file <maya console> line 1: Plug-in, "TurtleForMaya70", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 106: RuntimeError: file <maya console> line 1: Plug-in, "TurtleForMaya80", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 107: RuntimeError: file <maya console> line 1: Plug-in, "px_alight04a", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 108: RuntimeError: file <maya console> line 1: Plug-in, "cartoonShader50", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 109: RuntimeError: file <maya console> line 1: Plug-in, "mtorsubdiv", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 110: RuntimeError: file <maya console> line 1: Plug-in, "elastikSolver", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 111: RuntimeError: file <maya console> line 1: Plug-in, "redshift4maya", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 112: RuntimeError: file <maya console> line 1: Plug-in, "px_marionette", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 113: RuntimeError: file <maya console> line 1: Plug-in, "finalRender", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 114: RuntimeError: file <maya console> line 1: Plug-in, "ftb_displayNode.py", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 115: RuntimeError: file <maya console> line 1: Plug-in, "hctMayaPhysics", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 116: RuntimeError: file <maya console> line 1: Plug-in, "maxwell", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 117: RuntimeError: file <maya console> line 1: Plug-in, "px_alight09a", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 118: RuntimeError: file <maya console> line 1: Plug-in, "mayall_maya70", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 119: RuntimeError: file <maya console> line 1: Plug-in, "px_alight05a", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 120: RuntimeError: file <maya console> line 1: Plug-in, "px_alight07a", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 121: RuntimeError: file <maya console> line 1: Plug-in, "px_mainCam04a", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 122: RuntimeError: file <maya console> line 1: Plug-in, "px_mainCam06a", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 123: RuntimeError: file <maya console> line 1: Plug-in, "px_slimmgr", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 124: RuntimeError: file <maya console> line 1: Plug-in, "px_treeMan", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 125: RuntimeError: file <maya console> line 1: Plug-in, "rpmaya", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 126: RuntimeError: file <maya console> line 1: Plug-in, "shaveNode", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 127: RuntimeError: file <maya console> line 1: Plug-in, "sk_rayShooter", was not found on MAYA_PLUG_IN_PATH.
// Warning: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 739: Unrecognized node type 'VRaySettingsNode'; preserving node information during this session.
// Warning: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 1105: Unrecognized node type 'RedshiftOptions'; preserving node information during this session.
# Error: file: Z:/Jobs/fm017_galinha_pintadinha/fm017_galinha_pintadinha/GAL/prism/GAL/01_production/episodes/SEQ010/SH0040/Export/Public/master/SEQ010-SH0040_Public_master.ma line 94: RuntimeError: file <maya console> line 1: Plug-in, "vrayformaya", was not found on MAYA_PLUG_IN_PATH.
// Error: file: Z:/Jobs/fm017_galinha_pintadinha/fm017_galinha_pintadinha/GAL/prism/GAL/01_production/episodes/SEQ010/SH0040/Export/Public/master/SEQ010-SH0040_Public_master.ma line 5254: The displayLayer 'defaultLayer' has no '.ufem' attribute.
// Error: file: Z:/Jobs/fm017_galinha_pintadinha/fm017_galinha_pintadinha/GAL/prism/GAL/01_production/episodes/SEQ010/SH0040/Export/Public/master/SEQ010-SH0040_Public_master.ma line 5254: setAttr: No object matches name: .ufem
// Warning: file: Z:/Jobs/fm017_galinha_pintadinha/fm017_galinha_pintadinha/GAL/prism/GAL/01_production/episodes/SEQ010/SH0040/Export/Public/master/SEQ010-SH0040_Public_master.ma line 232131: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: Z:/Jobs/fm017_galinha_pintadinha/fm017_galinha_pintadinha/GAL/prism/GAL/01_production/episodes/SEQ010/SH0040/Export/Public/master/SEQ010-SH0040_Public_master.ma line 232132: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: Z:/Jobs/fm017_galinha_pintadinha/fm017_galinha_pintadinha/GAL/prism/GAL/01_production/episodes/SEQ010/SH0040/Export/Public/master/SEQ010-SH0040_Public_master.ma line 232133: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: Z:/Jobs/fm017_galinha_pintadinha/fm017_galinha_pintadinha/GAL/prism/GAL/01_production/episodes/SEQ010/SH0040/Export/Public/master/SEQ010-SH0040_Public_master.ma line 232134: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: Z:/Jobs/fm017_galinha_pintadinha/fm017_galinha_pintadinha/GAL/prism/GAL/01_production/episodes/SEQ010/SH0040/Export/Public/master/SEQ010-SH0040_Public_master.ma line 232135: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/characters/00006_gaviao/Export/public/master/00006_gaviao_Public_master.ma line 1465133: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/characters/00006_gaviao/Export/public/master/00006_gaviao_Public_master.ma line 1465134: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/characters/00006_gaviao/Export/public/master/00006_gaviao_Public_master.ma line 1465135: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/characters/00006_gaviao/Export/public/master/00006_gaviao_Public_master.ma line 1465136: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/characters/00006_gaviao/Export/public/master/00006_gaviao_Public_master.ma line 1465137: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20621_porrete_cozinha_interna_casa_do_gaviao/Export/Public/master/20621_porrete_cozinha_interna_casa_do_gaviao_Public_master.ma line 76107: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20621_porrete_cozinha_interna_casa_do_gaviao/Export/Public/master/20621_porrete_cozinha_interna_casa_do_gaviao_Public_master.ma line 76136: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20621_porrete_cozinha_interna_casa_do_gaviao/Export/Public/master/20621_porrete_cozinha_interna_casa_do_gaviao_Public_master.ma line 76708: ':defaultArnoldDisplayDriver.message' is already connected to ':defaultArnoldRenderOptions.drivers'.
# Error: file: L:/GAL/01_production/assets/assets_Z/characters/00003_pintinho_amarelinho/Export/Public/master/00003_pintinho_amarelinho_Public_master.ma line 36: RuntimeError: file <maya console> line 1: Plug-in, "TurtleForMaya70", was not found on MAYA_PLUG_IN_PATH.
// Warning: file: L:/GAL/01_production/assets/assets_Z/characters/00003_pintinho_amarelinho/Export/Public/master/00003_pintinho_amarelinho_Public_master.ma line 3747736: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/characters/00003_pintinho_amarelinho/Export/Public/master/00003_pintinho_amarelinho_Public_master.ma line 3747767: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/characters/00003_pintinho_amarelinho/Export/Public/master/00003_pintinho_amarelinho_Public_master.ma line 3747796: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/characters/00003_pintinho_amarelinho/Export/Public/master/00003_pintinho_amarelinho_Public_master.ma line 3856326: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/characters/00003_pintinho_amarelinho/Export/Public/master/00003_pintinho_amarelinho_Public_master.ma line 3856327: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/characters/00003_pintinho_amarelinho/Export/Public/master/00003_pintinho_amarelinho_Public_master.ma line 3856328: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/characters/00003_pintinho_amarelinho/Export/Public/master/00003_pintinho_amarelinho_Public_master.ma line 3856329: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/characters/00003_pintinho_amarelinho/Export/Public/master/00003_pintinho_amarelinho_Public_master.ma line 3856330: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
# Error: file: L:/GAL/01_production/assets/assets_Z/environments/10013_interna_casa_do_gaviao/Export/Public/master/10013_interna_casa_do_gaviao_Public_master.ma line 101: RuntimeError: file <maya console> line 1: Plug-in, "vrayformaya", was not found on MAYA_PLUG_IN_PATH.
// Error: file: L:/GAL/01_production/assets/assets_Z/environments/10013_interna_casa_do_gaviao/Export/Public/master/10013_interna_casa_do_gaviao_Public_master.ma line 231: The displayLayer 'defaultLayer' has no '.ufem' attribute.
// Error: file: L:/GAL/01_production/assets/assets_Z/environments/10013_interna_casa_do_gaviao/Export/Public/master/10013_interna_casa_do_gaviao_Public_master.ma line 231: setAttr: No object matches name: .ufem
// Error: file: L:/GAL/01_production/assets/assets_Z/environments/10013_interna_casa_do_gaviao/Export/Public/master/10013_interna_casa_do_gaviao_Public_master.ma line 1062: The displayLayer 'Props_Ctrls' has no '.ufem' attribute.
// Error: file: L:/GAL/01_production/assets/assets_Z/environments/10013_interna_casa_do_gaviao/Export/Public/master/10013_interna_casa_do_gaviao_Public_master.ma line 1062: setAttr: No object matches name: .ufem
// Error: file: L:/GAL/01_production/assets/assets_Z/environments/10013_interna_casa_do_gaviao/Export/Public/master/10013_interna_casa_do_gaviao_Public_master.ma line 1231: The displayLayer 'Floor_Ctrls' has no '.ufem' attribute.
// Error: file: L:/GAL/01_production/assets/assets_Z/environments/10013_interna_casa_do_gaviao/Export/Public/master/10013_interna_casa_do_gaviao_Public_master.ma line 1231: setAttr: No object matches name: .ufem
// Warning: file: L:/GAL/01_production/assets/assets_Z/environments/10013_interna_casa_do_gaviao/Export/Public/master/10013_interna_casa_do_gaviao_Public_master.ma line 2389: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/environments/10013_interna_casa_do_gaviao/Export/Public/master/10013_interna_casa_do_gaviao_Public_master.ma line 2390: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/environments/10013_interna_casa_do_gaviao/Export/Public/master/10013_interna_casa_do_gaviao_Public_master.ma line 2391: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/environments/10013_interna_casa_do_gaviao/Export/Public/master/10013_interna_casa_do_gaviao_Public_master.ma line 2392: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/environments/10013_interna_casa_do_gaviao/Export/Public/master/10013_interna_casa_do_gaviao_Public_master.ma line 2393: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20316_casa_gaviao_interna_casa_gaviao/Export/Public/master/20316_casa_gaviao_interna_casa_gaviao_Public_master.ma line 508200: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20316_casa_gaviao_interna_casa_gaviao/Export/Public/master/20316_casa_gaviao_interna_casa_gaviao_Public_master.ma line 508229: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20316_casa_gaviao_interna_casa_gaviao/Export/Public/master/20316_casa_gaviao_interna_casa_gaviao_Public_master.ma line 510094: ':defaultArnoldDisplayDriver.message' is already connected to ':defaultArnoldRenderOptions.drivers'.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20316_casa_gaviao_interna_casa_gaviao/Export/Public/master/20316_casa_gaviao_interna_casa_gaviao_Public_master.ma line 510176: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20316_casa_gaviao_interna_casa_gaviao/Export/Public/master/20316_casa_gaviao_interna_casa_gaviao_Public_master.ma line 510177: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20316_casa_gaviao_interna_casa_gaviao/Export/Public/master/20316_casa_gaviao_interna_casa_gaviao_Public_master.ma line 510178: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20316_casa_gaviao_interna_casa_gaviao/Export/Public/master/20316_casa_gaviao_interna_casa_gaviao_Public_master.ma line 510179: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20316_casa_gaviao_interna_casa_gaviao/Export/Public/master/20316_casa_gaviao_interna_casa_gaviao_Public_master.ma line 510180: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20320_prateleira_pia_interna_casa_gaviao/Export/Public/master/20320_prateleira_pia_interna_casa_gaviao_Public_master.ma line 6030: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20320_prateleira_pia_interna_casa_gaviao/Export/Public/master/20320_prateleira_pia_interna_casa_gaviao_Public_master.ma line 6059: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20320_prateleira_pia_interna_casa_gaviao/Export/Public/master/20320_prateleira_pia_interna_casa_gaviao_Public_master.ma line 6457: ':defaultArnoldDisplayDriver.message' is already connected to ':defaultArnoldRenderOptions.drivers'.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20320_prateleira_pia_interna_casa_gaviao/Export/Public/master/20320_prateleira_pia_interna_casa_gaviao_Public_master.ma line 6471: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20320_prateleira_pia_interna_casa_gaviao/Export/Public/master/20320_prateleira_pia_interna_casa_gaviao_Public_master.ma line 6472: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20320_prateleira_pia_interna_casa_gaviao/Export/Public/master/20320_prateleira_pia_interna_casa_gaviao_Public_master.ma line 6473: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20320_prateleira_pia_interna_casa_gaviao/Export/Public/master/20320_prateleira_pia_interna_casa_gaviao_Public_master.ma line 6474: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20320_prateleira_pia_interna_casa_gaviao/Export/Public/master/20320_prateleira_pia_interna_casa_gaviao_Public_master.ma line 6475: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20320_prateleira_pia_interna_casa_gaviao/Export/Public/master/20320_prateleira_pia_interna_casa_gaviao_Public_master.ma line 6478: Scene-Metadata is not supported for referenced files.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20317_tempero_01_interna_casa_gaviao/Export/Public/master/20317_tempero_01_interna_casa_gaviao_Public_master.ma line 6756: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20317_tempero_01_interna_casa_gaviao/Export/Public/master/20317_tempero_01_interna_casa_gaviao_Public_master.ma line 6785: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20317_tempero_01_interna_casa_gaviao/Export/Public/master/20317_tempero_01_interna_casa_gaviao_Public_master.ma line 7320: ':defaultArnoldDisplayDriver.message' is already connected to ':defaultArnoldRenderOptions.drivers'.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20317_tempero_01_interna_casa_gaviao/Export/Public/master/20317_tempero_01_interna_casa_gaviao_Public_master.ma line 7342: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20317_tempero_01_interna_casa_gaviao/Export/Public/master/20317_tempero_01_interna_casa_gaviao_Public_master.ma line 7343: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20317_tempero_01_interna_casa_gaviao/Export/Public/master/20317_tempero_01_interna_casa_gaviao_Public_master.ma line 7344: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20317_tempero_01_interna_casa_gaviao/Export/Public/master/20317_tempero_01_interna_casa_gaviao_Public_master.ma line 7345: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20317_tempero_01_interna_casa_gaviao/Export/Public/master/20317_tempero_01_interna_casa_gaviao_Public_master.ma line 7346: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20317_tempero_01_interna_casa_gaviao/Export/Public/master/20317_tempero_01_interna_casa_gaviao_Public_master.ma line 7349: Scene-Metadata is not supported for referenced files.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20318_tempero_02_interna_casa_gaviao/Export/Public/master/20318_tempero_02_interna_casa_gaviao_Public_master.ma line 4577: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20318_tempero_02_interna_casa_gaviao/Export/Public/master/20318_tempero_02_interna_casa_gaviao_Public_master.ma line 4606: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20318_tempero_02_interna_casa_gaviao/Export/Public/master/20318_tempero_02_interna_casa_gaviao_Public_master.ma line 5066: ':defaultArnoldDisplayDriver.message' is already connected to ':defaultArnoldRenderOptions.drivers'.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20318_tempero_02_interna_casa_gaviao/Export/Public/master/20318_tempero_02_interna_casa_gaviao_Public_master.ma line 5086: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20318_tempero_02_interna_casa_gaviao/Export/Public/master/20318_tempero_02_interna_casa_gaviao_Public_master.ma line 5087: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20318_tempero_02_interna_casa_gaviao/Export/Public/master/20318_tempero_02_interna_casa_gaviao_Public_master.ma line 5088: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20318_tempero_02_interna_casa_gaviao/Export/Public/master/20318_tempero_02_interna_casa_gaviao_Public_master.ma line 5089: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20318_tempero_02_interna_casa_gaviao/Export/Public/master/20318_tempero_02_interna_casa_gaviao_Public_master.ma line 5090: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20318_tempero_02_interna_casa_gaviao/Export/Public/master/20318_tempero_02_interna_casa_gaviao_Public_master.ma line 5093: Scene-Metadata is not supported for referenced files.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20319_cumbuca_interna_casa_gaviao/Export/Public/master/20319_cumbuca_interna_casa_gaviao_Public_master.ma line 2137: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20319_cumbuca_interna_casa_gaviao/Export/Public/master/20319_cumbuca_interna_casa_gaviao_Public_master.ma line 2166: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20319_cumbuca_interna_casa_gaviao/Export/Public/master/20319_cumbuca_interna_casa_gaviao_Public_master.ma line 2582: ':defaultArnoldDisplayDriver.message' is already connected to ':defaultArnoldRenderOptions.drivers'.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20319_cumbuca_interna_casa_gaviao/Export/Public/master/20319_cumbuca_interna_casa_gaviao_Public_master.ma line 2599: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20319_cumbuca_interna_casa_gaviao/Export/Public/master/20319_cumbuca_interna_casa_gaviao_Public_master.ma line 2600: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20319_cumbuca_interna_casa_gaviao/Export/Public/master/20319_cumbuca_interna_casa_gaviao_Public_master.ma line 2601: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20319_cumbuca_interna_casa_gaviao/Export/Public/master/20319_cumbuca_interna_casa_gaviao_Public_master.ma line 2602: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20319_cumbuca_interna_casa_gaviao/Export/Public/master/20319_cumbuca_interna_casa_gaviao_Public_master.ma line 2603: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20319_cumbuca_interna_casa_gaviao/Export/Public/master/20319_cumbuca_interna_casa_gaviao_Public_master.ma line 2606: Scene-Metadata is not supported for referenced files.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20321_frigideira_interna_casa_gaviao/Export/Public/master/20321_frigideira_interna_casa_gaviao_Public_master.ma line 5165: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20321_frigideira_interna_casa_gaviao/Export/Public/master/20321_frigideira_interna_casa_gaviao_Public_master.ma line 5194: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20321_frigideira_interna_casa_gaviao/Export/Public/master/20321_frigideira_interna_casa_gaviao_Public_master.ma line 5745: ':defaultArnoldDisplayDriver.message' is already connected to ':defaultArnoldRenderOptions.drivers'.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20321_frigideira_interna_casa_gaviao/Export/Public/master/20321_frigideira_interna_casa_gaviao_Public_master.ma line 5764: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20321_frigideira_interna_casa_gaviao/Export/Public/master/20321_frigideira_interna_casa_gaviao_Public_master.ma line 5765: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20321_frigideira_interna_casa_gaviao/Export/Public/master/20321_frigideira_interna_casa_gaviao_Public_master.ma line 5766: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20321_frigideira_interna_casa_gaviao/Export/Public/master/20321_frigideira_interna_casa_gaviao_Public_master.ma line 5767: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20321_frigideira_interna_casa_gaviao/Export/Public/master/20321_frigideira_interna_casa_gaviao_Public_master.ma line 5768: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20321_frigideira_interna_casa_gaviao/Export/Public/master/20321_frigideira_interna_casa_gaviao_Public_master.ma line 5771: Scene-Metadata is not supported for referenced files.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20322_bancada_pia_interna_casa_gaviao/Export/Public/master/20322_bancada_pia_interna_casa_gaviao_Public_master.ma line 116013: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20322_bancada_pia_interna_casa_gaviao/Export/Public/master/20322_bancada_pia_interna_casa_gaviao_Public_master.ma line 116042: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20322_bancada_pia_interna_casa_gaviao/Export/Public/master/20322_bancada_pia_interna_casa_gaviao_Public_master.ma line 116814: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20322_bancada_pia_interna_casa_gaviao/Export/Public/master/20322_bancada_pia_interna_casa_gaviao_Public_master.ma line 116815: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20322_bancada_pia_interna_casa_gaviao/Export/Public/master/20322_bancada_pia_interna_casa_gaviao_Public_master.ma line 116816: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20322_bancada_pia_interna_casa_gaviao/Export/Public/master/20322_bancada_pia_interna_casa_gaviao_Public_master.ma line 116817: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20322_bancada_pia_interna_casa_gaviao/Export/Public/master/20322_bancada_pia_interna_casa_gaviao_Public_master.ma line 116818: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20323_conjunto_pedras_pontudas_interna_casa_gaviao/Export/Public/master/20323_conjunto_pedras_pontudas_interna_casa_gaviao_Public_master.ma line 76121: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20323_conjunto_pedras_pontudas_interna_casa_gaviao/Export/Public/master/20323_conjunto_pedras_pontudas_interna_casa_gaviao_Public_master.ma line 76150: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20323_conjunto_pedras_pontudas_interna_casa_gaviao/Export/Public/master/20323_conjunto_pedras_pontudas_interna_casa_gaviao_Public_master.ma line 76700: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20323_conjunto_pedras_pontudas_interna_casa_gaviao/Export/Public/master/20323_conjunto_pedras_pontudas_interna_casa_gaviao_Public_master.ma line 76701: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20323_conjunto_pedras_pontudas_interna_casa_gaviao/Export/Public/master/20323_conjunto_pedras_pontudas_interna_casa_gaviao_Public_master.ma line 76702: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20323_conjunto_pedras_pontudas_interna_casa_gaviao/Export/Public/master/20323_conjunto_pedras_pontudas_interna_casa_gaviao_Public_master.ma line 76703: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20323_conjunto_pedras_pontudas_interna_casa_gaviao/Export/Public/master/20323_conjunto_pedras_pontudas_interna_casa_gaviao_Public_master.ma line 76704: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20324_conjunto_arvore_pedras_interna_casa_gaviao/Export/Public/master/20324_conjunto_arvore_pedras_interna_casa_gaviao_Public_master.ma line 189372: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20324_conjunto_arvore_pedras_interna_casa_gaviao/Export/Public/master/20324_conjunto_arvore_pedras_interna_casa_gaviao_Public_master.ma line 189401: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20324_conjunto_arvore_pedras_interna_casa_gaviao/Export/Public/master/20324_conjunto_arvore_pedras_interna_casa_gaviao_Public_master.ma line 190083: ':defaultArnoldDisplayDriver.message' is already connected to ':defaultArnoldRenderOptions.drivers'.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20324_conjunto_arvore_pedras_interna_casa_gaviao/Export/Public/master/20324_conjunto_arvore_pedras_interna_casa_gaviao_Public_master.ma line 190124: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20324_conjunto_arvore_pedras_interna_casa_gaviao/Export/Public/master/20324_conjunto_arvore_pedras_interna_casa_gaviao_Public_master.ma line 190125: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20324_conjunto_arvore_pedras_interna_casa_gaviao/Export/Public/master/20324_conjunto_arvore_pedras_interna_casa_gaviao_Public_master.ma line 190126: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20324_conjunto_arvore_pedras_interna_casa_gaviao/Export/Public/master/20324_conjunto_arvore_pedras_interna_casa_gaviao_Public_master.ma line 190127: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20324_conjunto_arvore_pedras_interna_casa_gaviao/Export/Public/master/20324_conjunto_arvore_pedras_interna_casa_gaviao_Public_master.ma line 190128: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20324_conjunto_arvore_pedras_interna_casa_gaviao/Export/Public/master/20324_conjunto_arvore_pedras_interna_casa_gaviao_Public_master.ma line 190130: Scene-Metadata is not supported for referenced files.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20325_espelho_interna_casa_gaviao/Export/Public/master/20325_espelho_interna_casa_gaviao_Public_master.ma line 51898: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20325_espelho_interna_casa_gaviao/Export/Public/master/20325_espelho_interna_casa_gaviao_Public_master.ma line 51927: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20325_espelho_interna_casa_gaviao/Export/Public/master/20325_espelho_interna_casa_gaviao_Public_master.ma line 52488: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20325_espelho_interna_casa_gaviao/Export/Public/master/20325_espelho_interna_casa_gaviao_Public_master.ma line 52489: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20325_espelho_interna_casa_gaviao/Export/Public/master/20325_espelho_interna_casa_gaviao_Public_master.ma line 52490: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20325_espelho_interna_casa_gaviao/Export/Public/master/20325_espelho_interna_casa_gaviao_Public_master.ma line 52491: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20325_espelho_interna_casa_gaviao/Export/Public/master/20325_espelho_interna_casa_gaviao_Public_master.ma line 52492: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20326_cabeceira_sala_interna_casa_gaviao/Export/Public/master/20326_cabeceira_sala_interna_casa_gaviao_Public_master.ma line 99793: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20326_cabeceira_sala_interna_casa_gaviao/Export/Public/master/20326_cabeceira_sala_interna_casa_gaviao_Public_master.ma line 99822: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20326_cabeceira_sala_interna_casa_gaviao/Export/Public/master/20326_cabeceira_sala_interna_casa_gaviao_Public_master.ma line 100462: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20326_cabeceira_sala_interna_casa_gaviao/Export/Public/master/20326_cabeceira_sala_interna_casa_gaviao_Public_master.ma line 100463: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20326_cabeceira_sala_interna_casa_gaviao/Export/Public/master/20326_cabeceira_sala_interna_casa_gaviao_Public_master.ma line 100464: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20326_cabeceira_sala_interna_casa_gaviao/Export/Public/master/20326_cabeceira_sala_interna_casa_gaviao_Public_master.ma line 100465: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20326_cabeceira_sala_interna_casa_gaviao/Export/Public/master/20326_cabeceira_sala_interna_casa_gaviao_Public_master.ma line 100466: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20328_mesa_cozinha_interna_casa_gaviao/Export/Public/master/20328_mesa_cozinha_interna_casa_gaviao_Public_master.ma line 16096: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20328_mesa_cozinha_interna_casa_gaviao/Export/Public/master/20328_mesa_cozinha_interna_casa_gaviao_Public_master.ma line 16525: ':defaultArnoldDisplayDriver.message' is already connected to ':defaultArnoldRenderOptions.drivers'.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20328_mesa_cozinha_interna_casa_gaviao/Export/Public/master/20328_mesa_cozinha_interna_casa_gaviao_Public_master.ma line 16549: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20328_mesa_cozinha_interna_casa_gaviao/Export/Public/master/20328_mesa_cozinha_interna_casa_gaviao_Public_master.ma line 16550: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20328_mesa_cozinha_interna_casa_gaviao/Export/Public/master/20328_mesa_cozinha_interna_casa_gaviao_Public_master.ma line 16551: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20328_mesa_cozinha_interna_casa_gaviao/Export/Public/master/20328_mesa_cozinha_interna_casa_gaviao_Public_master.ma line 16552: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20328_mesa_cozinha_interna_casa_gaviao/Export/Public/master/20328_mesa_cozinha_interna_casa_gaviao_Public_master.ma line 16553: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20329_prateleira_cactu_interna_casa_gaviao/Export/Public/master/20329_prateleira_cactu_interna_casa_gaviao_Public_master.ma line 23749: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20329_prateleira_cactu_interna_casa_gaviao/Export/Public/master/20329_prateleira_cactu_interna_casa_gaviao_Public_master.ma line 23778: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20329_prateleira_cactu_interna_casa_gaviao/Export/Public/master/20329_prateleira_cactu_interna_casa_gaviao_Public_master.ma line 24522: ':defaultArnoldDisplayDriver.message' is already connected to ':defaultArnoldRenderOptions.drivers'.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20329_prateleira_cactu_interna_casa_gaviao/Export/Public/master/20329_prateleira_cactu_interna_casa_gaviao_Public_master.ma line 24540: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20329_prateleira_cactu_interna_casa_gaviao/Export/Public/master/20329_prateleira_cactu_interna_casa_gaviao_Public_master.ma line 24541: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20329_prateleira_cactu_interna_casa_gaviao/Export/Public/master/20329_prateleira_cactu_interna_casa_gaviao_Public_master.ma line 24542: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20329_prateleira_cactu_interna_casa_gaviao/Export/Public/master/20329_prateleira_cactu_interna_casa_gaviao_Public_master.ma line 24543: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20329_prateleira_cactu_interna_casa_gaviao/Export/Public/master/20329_prateleira_cactu_interna_casa_gaviao_Public_master.ma line 24544: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20329_prateleira_cactu_interna_casa_gaviao/Export/Public/master/20329_prateleira_cactu_interna_casa_gaviao_Public_master.ma line 24547: Scene-Metadata is not supported for referenced files.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20331_cabeceira_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20331_cabeceira_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 28797: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20331_cabeceira_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20331_cabeceira_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 28826: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20331_cabeceira_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20331_cabeceira_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 29405: ':defaultArnoldDisplayDriver.message' is already connected to ':defaultArnoldRenderOptions.drivers'.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20331_cabeceira_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20331_cabeceira_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 29425: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20331_cabeceira_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20331_cabeceira_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 29426: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20331_cabeceira_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20331_cabeceira_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 29427: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20331_cabeceira_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20331_cabeceira_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 29428: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20331_cabeceira_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20331_cabeceira_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 29429: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20331_cabeceira_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20331_cabeceira_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 29432: Scene-Metadata is not supported for referenced files.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20333_lustre_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20333_lustre_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 39100: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20333_lustre_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20333_lustre_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 39129: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20333_lustre_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20333_lustre_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 40260: ':defaultArnoldDisplayDriver.message' is already connected to ':defaultArnoldRenderOptions.drivers'.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20333_lustre_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20333_lustre_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 40284: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20333_lustre_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20333_lustre_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 40285: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20333_lustre_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20333_lustre_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 40286: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20333_lustre_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20333_lustre_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 40287: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20333_lustre_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20333_lustre_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 40288: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20333_lustre_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20333_lustre_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 40290: Scene-Metadata is not supported for referenced files.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20334_ninho_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20334_ninho_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 3333564: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20334_ninho_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20334_ninho_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 3334868: ':defaultArnoldDisplayDriver.message' is already connected to ':defaultArnoldRenderOptions.drivers'.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20334_ninho_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20334_ninho_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 3334911: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20334_ninho_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20334_ninho_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 3334913: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20334_ninho_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20334_ninho_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 3334914: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20334_ninho_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20334_ninho_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 3334915: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20334_ninho_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20334_ninho_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 3334916: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20334_ninho_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20334_ninho_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 3334918: Scene-Metadata is not supported for referenced files.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20335_prateleira_livros_interna_casa_gaviao/Export/Public/master/20335_prateleira_livros_interna_casa_gaviao_Public_master.ma line 101760: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20335_prateleira_livros_interna_casa_gaviao/Export/Public/master/20335_prateleira_livros_interna_casa_gaviao_Public_master.ma line 101789: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20335_prateleira_livros_interna_casa_gaviao/Export/Public/master/20335_prateleira_livros_interna_casa_gaviao_Public_master.ma line 102339: ':defaultArnoldDisplayDriver.message' is already connected to ':defaultArnoldRenderOptions.drivers'.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20335_prateleira_livros_interna_casa_gaviao/Export/Public/master/20335_prateleira_livros_interna_casa_gaviao_Public_master.ma line 102358: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20335_prateleira_livros_interna_casa_gaviao/Export/Public/master/20335_prateleira_livros_interna_casa_gaviao_Public_master.ma line 102359: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20335_prateleira_livros_interna_casa_gaviao/Export/Public/master/20335_prateleira_livros_interna_casa_gaviao_Public_master.ma line 102360: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20335_prateleira_livros_interna_casa_gaviao/Export/Public/master/20335_prateleira_livros_interna_casa_gaviao_Public_master.ma line 102361: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20335_prateleira_livros_interna_casa_gaviao/Export/Public/master/20335_prateleira_livros_interna_casa_gaviao_Public_master.ma line 102362: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20335_prateleira_livros_interna_casa_gaviao/Export/Public/master/20335_prateleira_livros_interna_casa_gaviao_Public_master.ma line 102365: Scene-Metadata is not supported for referenced files.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20336_cama_gaviao_interna_casa_gaviao/Export/Public/master/20336_cama_gaviao_interna_casa_gaviao_Public_master.ma line 102665: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20336_cama_gaviao_interna_casa_gaviao/Export/Public/master/20336_cama_gaviao_interna_casa_gaviao_Public_master.ma line 102694: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20336_cama_gaviao_interna_casa_gaviao/Export/Public/master/20336_cama_gaviao_interna_casa_gaviao_Public_master.ma line 103850: ':defaultArnoldDisplayDriver.message' is already connected to ':defaultArnoldRenderOptions.drivers'.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20336_cama_gaviao_interna_casa_gaviao/Export/Public/master/20336_cama_gaviao_interna_casa_gaviao_Public_master.ma line 103891: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20336_cama_gaviao_interna_casa_gaviao/Export/Public/master/20336_cama_gaviao_interna_casa_gaviao_Public_master.ma line 103892: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20336_cama_gaviao_interna_casa_gaviao/Export/Public/master/20336_cama_gaviao_interna_casa_gaviao_Public_master.ma line 103893: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20336_cama_gaviao_interna_casa_gaviao/Export/Public/master/20336_cama_gaviao_interna_casa_gaviao_Public_master.ma line 103894: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20336_cama_gaviao_interna_casa_gaviao/Export/Public/master/20336_cama_gaviao_interna_casa_gaviao_Public_master.ma line 103895: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20336_cama_gaviao_interna_casa_gaviao/Export/Public/master/20336_cama_gaviao_interna_casa_gaviao_Public_master.ma line 103898: Scene-Metadata is not supported for referenced files.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20337_vaso_quarto_gaviao_interna_casa_gaviao/Export/Public/master/20337_vaso_quarto_gaviao_interna_casa_gaviao_Public_master.ma line 34236: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20337_vaso_quarto_gaviao_interna_casa_gaviao/Export/Public/master/20337_vaso_quarto_gaviao_interna_casa_gaviao_Public_master.ma line 34265: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20337_vaso_quarto_gaviao_interna_casa_gaviao/Export/Public/master/20337_vaso_quarto_gaviao_interna_casa_gaviao_Public_master.ma line 34760: ':defaultArnoldDisplayDriver.message' is already connected to ':defaultArnoldRenderOptions.drivers'.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20337_vaso_quarto_gaviao_interna_casa_gaviao/Export/Public/master/20337_vaso_quarto_gaviao_interna_casa_gaviao_Public_master.ma line 34781: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20337_vaso_quarto_gaviao_interna_casa_gaviao/Export/Public/master/20337_vaso_quarto_gaviao_interna_casa_gaviao_Public_master.ma line 34782: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20337_vaso_quarto_gaviao_interna_casa_gaviao/Export/Public/master/20337_vaso_quarto_gaviao_interna_casa_gaviao_Public_master.ma line 34783: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20337_vaso_quarto_gaviao_interna_casa_gaviao/Export/Public/master/20337_vaso_quarto_gaviao_interna_casa_gaviao_Public_master.ma line 34784: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20337_vaso_quarto_gaviao_interna_casa_gaviao/Export/Public/master/20337_vaso_quarto_gaviao_interna_casa_gaviao_Public_master.ma line 34785: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20337_vaso_quarto_gaviao_interna_casa_gaviao/Export/Public/master/20337_vaso_quarto_gaviao_interna_casa_gaviao_Public_master.ma line 34788: Scene-Metadata is not supported for referenced files.
// Warning: line 0: Error reading file. : L:/GAL/01_production/assets/assets_Z/environments/10013_interna_casa_do_gaviao/Export/Public/master/10013_interna_casa_do_gaviao_Public_master.ma
// Warning: line 0: Error reading file. : Z:/Jobs/fm017_galinha_pintadinha/fm017_galinha_pintadinha/GAL/prism/GAL/01_production/episodes/SEQ010/SH0040/Export/Public/master/SEQ010-SH0040_Public_master.ma
// Warning: line 1349: The default image may not be modified. Use the -i/image flag instead.
// Warning: line 0: Errors have occurred while reading this scene that may result in data loss.
// 
// Please check the Script Editor for details.
// Read 25 files in  49.7 seconds.
// Warning: Viewport textures have been optimized to fit within available GPU ram.  1 textures downscaled from original size.
// Warning: OpenSubdiv gets different edge topology to Maya poly.
// Warning: Fail to create OpenSubdiv TopologyRefiner.
// Warning: The OpenSubdiv Catmull-Clark subdivision method cannot be applied to non-manifold geometry. Seq10_SH0080_v04:_interna_casa_do_gaviao_Public_master:_casa_gaviao_interna_casa_gaviao_Public_master:door_geoShape will use "Maya Catmull-Clark" subdivision method for Smooth Mesh Preview.
// Warning: Viewport texture resolution has been drastically reduced to fit available GPU ram ( 0.5 gb).
# Warning: GPU RENDERING NOT SUPPORTED : b'Unable to initialize CUDA No CUDA-capable device available (100)'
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

        fn_norm = fn.replace("\\", "/")
        if any(k in fn_norm.lower() for k in ref_keywords):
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

    # --- Adiciona ao Collection EYES do Render Layer EYE (sem apagar o que já existe) ---
    eyes_collection = _get_or_create_layer_and_collection("EYE", "EYES")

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
        cmds.warning("Nao consegui setar staticSelection na Collection EYES (API diferente nesta instalacao).")
        return

    print("Adicionados {} novo(s) item(ns) ao Collection EYES. Total agora: {}.".format(added_count, len(merged)))


# Executar
select_topmost_eye_groups_from_specific_refs_concatenated()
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

        fn_norm = fn.replace("\\", "/").lower()
        if any(k in fn_norm for k in ref_keywords):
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

                # ?? FILTROS NOVOS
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
    eyes_collection = _get_or_create_layer_and_collection("EYE", "EYES")

    existing = []
    try:
        existing = list(eyes_collection.getSelector().staticSelection)
    except:
        pass

    merged = list(set(existing + selection))
    eyes_collection.getSelector().staticSelection.set(merged)

    print("Adicionados ao Collection EYES.")


# Executar
select_yeti_grp_eyebrow_filtered()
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
            return path.replace("\\", "/").lower()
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

    # Cameras
    cams = cmds.ls(type="camera", long=True) or []
    for cam_shape in cams:
        cam_xform = (cmds.listRelatives(cam_shape, parent=True, fullPath=True) or [None])[0]
        if cam_xform:
            excluded.add(_reference_root_transform(cam_xform))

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
                ref_cache[node] = fn
                return fn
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

    # Cria ou pega o layer EYE
    layer = None
    for l in rs.getRenderLayers():
        if l.name() == "EYE":
            layer = l
            break

    if not layer:
        layer = rs.createRenderLayer("EYE")
        print("Render Layer EYE criado.")
    else:
        print("Render Layer EYE ja existe.")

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

    print("Setup do Render Layer EYE concluido (sem criar EYES).")

# Executar
create_eye_render_layer()
import maya.cmds as cmds

def _norm_path(p):
    return (p or "").replace("\\", "/").lower()

def _is_valid_ref_node(rn):
    if not rn or rn == "sharedReferenceNode":
        return False
    if not cmds.objExists(rn):
        return False
    return True

def _get_ref_filename(ref_node):
    try:
        return cmds.referenceQuery(ref_node, filename=True)
    except Exception:
        return None

def _reference_passes_filters(filename,
                              include_keyword="characters",
                              exclude_keywords=("pintinho_amarelinho", "gaviaozinho", "gaviazinha")):
    p = _norm_path(filename)
    if include_keyword.lower() not in p:
        return False
    for k in exclude_keywords:
        if k.lower() in p:
            return False
    return True

def _get_top_dag_roots_from_ref(ref_node):
    """
    Retorna transforms de hierarquia mais alta pertencentes à referência.
    Critério: o parent do transform não pertence à mesma referência.
    """
    try:
        nodes = cmds.referenceQuery(ref_node, nodes=True, dagPath=True) or []
    except Exception:
        return []

    dag_nodes = [n for n in nodes if n and cmds.objExists(n)]
    if not dag_nodes:
        return []

    dag_set = set(dag_nodes)
    top_roots = []
    seen = set()

    for n in dag_nodes:
        # Se for shape, sobe pro transform
        if cmds.nodeType(n) != "transform":
            parents = cmds.listRelatives(n, parent=True, fullPath=True) or []
            if not parents:
                continue
            n = parents[0]
            if not cmds.objExists(n) or cmds.nodeType(n) != "transform":
                continue

        if n in seen:
            continue

        parent = (cmds.listRelatives(n, parent=True, fullPath=True) or [None])[0]
        if (not parent) or (parent not in dag_set):
            top_roots.append(n)
            seen.add(n)

    return list(dict.fromkeys(top_roots))

def _find_collection_recursive(root_layer, collection_name):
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
        return walk(root_layer.getCollections())
    except Exception:
        return None

def _get_static_selection_obj(selector):
    """
    Tenta obter o objeto de seleção estática do selector, cobrindo variações de API.
    Retorna None se não for possível.
    """
    if selector is None:
        return None

    # atributo/property
    if hasattr(selector, "staticSelection"):
        try:
            ss = getattr(selector, "staticSelection")
            if callable(ss):
                ss = ss()
            return ss
        except Exception:
            pass

    # métodos alternativos
    for meth in ("getStaticSelection", "getSelection", "selection"):
        if hasattr(selector, meth):
            try:
                return getattr(selector, meth)()
            except Exception:
                pass

    return None

def _prune_redundant_by_hierarchy(nodes):
    """
    Remove redundâncias por hierarquia:
    se um pai já estiver presente, remove todos os descendentes dele.
    Mantém o conjunto mínimo de roots.
    """
    # garante fullPath e existência
    cleaned = []
    for n in (nodes or []):
        if not n or not cmds.objExists(n):
            continue
        # garante long path
        try:
            cleaned.append(cmds.ls(n, long=True)[0])
        except Exception:
            cleaned.append(n)

    cleaned = list(dict.fromkeys(cleaned))  # remove duplicados exatos

    # Ordena por profundidade (pais primeiro)
    def depth(p): return p.count("|")
    cleaned.sort(key=depth)

    kept = []
    kept_prefixes = []  # "|A|" etc

    for n in cleaned:
        redundant = False
        for pref in kept_prefixes:
            if n.startswith(pref):
                redundant = True
                break
        if redundant:
            continue
        kept.append(n)
        kept_prefixes.append(n + "|")

    return kept

def _add_nodes_to_render_setup_collection(nodes,
                                         layer_name="EYE",
                                         collection_name="MATTE",
                                         verbose=True):
    """
    Adiciona 'nodes' na collection estática do Render Setup.
    Tenta add() (não sobrescreve), fallback para set() (pode sobrescrever).
    """
    from maya.app.renderSetup.model import renderSetup

    nodes = [n for n in (nodes or []) if n and cmds.objExists(n)]
    if not nodes:
        if verbose:
            print("[MATTE] Nenhum node válido para adicionar.")
        return False

    rs = renderSetup.instance()
    layer = rs.getRenderLayer(layer_name)
    if not layer:
        print(f"[MATTE] Render Layer '{layer_name}' não encontrada.")
        return False

    collection = _find_collection_recursive(layer, collection_name)
    if not collection:
        print(f"[MATTE] Collection '{collection_name}' não encontrada na layer '{layer_name}' (nem em sub-collections).")
        return False

    selector = collection.getSelector()
    static_sel = _get_static_selection_obj(selector)
    if not static_sel:
        print(f"[MATTE] Não consegui acessar a seleção estática do selector da collection '{collection_name}'.")
        if verbose:
            try:
                print("[MATTE] Tipo do selector:", type(selector))
                print("[MATTE] Atributos do selector (parcial):", [a for a in dir(selector) if not a.startswith("_")][:60])
            except Exception:
                pass
        return False

    # add primeiro (sem sobrescrever)
    if hasattr(static_sel, "add"):
        try:
            static_sel.add(nodes)
            if verbose:
                print(f"[MATTE] Adicionados {len(nodes)} item(ns) via add() em {layer_name}/{collection_name}.")
            return True
        except Exception as e:
            print(f"[MATTE] Falhou add(): {e}")

    # fallback set (pode sobrescrever)
    if hasattr(static_sel, "set"):
        try:
            static_sel.set(nodes)
            if verbose:
                print(f"[MATTE] Setados {len(nodes)} item(ns) via set() em {layer_name}/{collection_name} (fallback).")
            return True
        except Exception as e:
            print(f"[MATTE] Falhou set(): {e}")
            return False

    print("[MATTE] staticSelection não tem add() nem set().")
    if verbose:
        try:
            methods = [m for m in dir(static_sel) if not m.startswith("_")]
            print("[MATTE] Métodos/attrs disponíveis (parcial):", ", ".join(methods[:60]))
            if len(methods) > 60:
                print("[MATTE] ...")
        except Exception:
            pass
    return False

def add_character_ref_roots_to_matte_collection(layer_name="EYE",
                                               collection_name="MATTE",
                                               include_keyword="characters",
                                               exclude_keywords=("pintinho_amarelinho", "gaviaozinho", "gaviazinha"),
                                               also_select_in_viewport=False,
                                               verbose=True):
    """
    1) Encontra referências cujo filename contém include_keyword (case-insensitive),
       exceto se também contiver qualquer exclude_keywords (case-insensitive).
    2) Pega os DAG roots (grupos mais altos) dessas referências.
    3) Remove redundâncias por hierarquia (não adiciona pai+filho).
    4) Adiciona esses roots na collection MATTE do render layer EYE.
    """
    ref_nodes = cmds.ls(type="reference") or []
    ref_nodes = [rn for rn in ref_nodes if _is_valid_ref_node(rn)]

    approved_refs = []
    all_roots = []

    for rn in ref_nodes:
        fn = _get_ref_filename(rn)
        if not fn:
            continue

        if not _reference_passes_filters(fn, include_keyword=include_keyword, exclude_keywords=exclude_keywords):
            continue

        roots = _get_top_dag_roots_from_ref(rn)
        if roots:
            approved_refs.append((rn, fn, roots))
            all_roots.extend(roots)

    # De-dup simples
    all_roots = list(dict.fromkeys(all_roots))

    # ? PRUNE hierárquico (remove redundâncias pai/filho)
    before = len(all_roots)
    all_roots = _prune_redundant_by_hierarchy(all_roots)
    after = len(all_roots)

    if verbose:
        print("========================================")
        print(f"[MATTE] Referências aprovadas: {len(approved_refs)}")
        print(f"[MATTE] Roots coletados (de-dup): {before}")
        print(f"[MATTE] Roots após prune hierárquico: {after}")
        for rn, fn, roots in approved_refs[:15]:
            print(f"  - {rn} | {fn} | roots: {len(roots)}")
        if len(approved_refs) > 15:
            print("  ...")
        print("========================================")

    if not all_roots:
        print("[MATTE] Nenhum root encontrado para adicionar.")
        return False

    if also_select_in_viewport:
        try:
            cmds.select(all_roots, r=True)
        except Exception:
            pass

    return _add_nodes_to_render_setup_collection(all_roots,
                                                 layer_name=layer_name,
                                                 collection_name=collection_name,
                                                 verbose=verbose)

# EXECUTAR
add_character_ref_roots_to_matte_collection()
========================================
[MATTE] Referências aprovadas: 1
[MATTE] Roots coletados (de-dup): 8711
[MATTE] Roots após prune hierárquico: 1
  - Seq10_SH0080_v04:_gaviao_Public_masterRN | L:/GAL/01_production/assets/assets_Z/characters/00006_gaviao/Export/public/master/00006_gaviao_Public_master.ma | roots: 8711
========================================
[MATTE] Adicionados 1 item(ns) via add() em EYE/MATTE.
import maya.cmds as cmds
import maya.app.renderSetup.model.renderSetup as renderSetup

def set_eye_only_renderable_including_base_layer():
    rs = renderSetup.instance()

    # --- encontra o layer EYE ---
    eye_layer = None
    for l in (rs.getRenderLayers() or []):
        if l.name() == "EYE":
            eye_layer = l
            break

    if not eye_layer:
        cmds.warning('Render Layer "EYE" nao existe no Render Setup.')
        return

    # --- garante ativo ---
    try:
        rs.switchToLayer(eye_layer)
    except Exception as e:
        cmds.warning("Nao consegui trocar para o layer EYE via Render Setup: {}".format(e))

    # --- desliga renderable de TODOS os layers do Render Setup (inclusive o default, quando exposto) ---
    all_layers = []
    try:
        all_layers = rs.getRenderLayers() or []
    except Exception:
        all_layers = []

    # Tenta pegar explicitamente o default/base layer, se a API expuser
    for meth in ("getDefaultRenderLayer", "getMasterLayer", "getBaseRenderLayer"):
        fn = getattr(rs, meth, None)
        if callable(fn):
            try:
                dl = fn()
                if dl and dl not in all_layers:
                    all_layers.append(dl)
            except Exception:
                pass

    for l in all_layers:
        try:
            l.setRenderable(False)
        except Exception:
            pass

    # --- força o base legacy node também (aparece como "defaultRenderLayer" no DG) ---
    if cmds.objExists("defaultRenderLayer.renderable"):
        try:
            cmds.setAttr("defaultRenderLayer.renderable", 0)
        except Exception:
            pass

    # --- liga SOMENTE EYE ---
    try:
        eye_layer.setRenderable(True)
    except Exception as e:
        cmds.warning("Nao consegui setar EYE renderable=True: {}".format(e))

    # opcional: reforça que o current layer ficou EYE
    try:
        rs.switchToLayer(eye_layer)
    except Exception:
        pass

    print('OK: EYE ativo e renderable. Base/default e todos os outros layers foram setados como nao-renderable.')

# Executar
set_eye_only_renderable_including_base_layer()
OK: EYE ativo e renderable. Base/default e todos os outros layers foram setados como nao-renderable.
import maya.cmds as cmds

# -------------------------
# CONFIG
# -------------------------
ASSET_KEYWORDS = ("pintinho_amarelinho", "gaviaozinho", "gaviazinha")
CHAR_KEYWORDS  = ("character", "characters")
EXCLUDE_GROUPS = ("eyebrows", "eyelashes", "eyes")  # case-insensitive

RENDER_GRP_NAME = "Render_Grp"
GEO_TYPES = ("mesh", "nurbsSurface", "subdiv")

TARGET_LAYER = "EYE"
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
    E adiciona à RenderLayer EYE / Collection MATTE.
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
--------------------------------------------------
[Render_Grp] Referências que bateram no filtro: 1
[Render_Grp] Render_Grp encontrados: 1
[Render_Grp] Selecionados (geo child imediato): 14
[MATTE] Adicionados em EYE/MATTE: 14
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
    layer_name="EYE",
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

    # ? AQUI está a correção (compatível com as duas assinaturas)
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
[MATTE] Shape selecionado: |Seq10_SH0080_v04:SCENE_grp|Seq10_SH0080_v04:static|Seq10_SH0080_v04:environments_stc|Seq10_SH0080_v04:_interna_casa_do_gaviao_Public_master:interna_casa_do_gaviao_grp|Seq10_SH0080_v04:_interna_casa_do_gaviao_Public_master:_casa_gaviao_interna_casa_gaviao_Public_master:INTERNA_CASA_DO_GAVIAO|Seq10_SH0080_v04:_interna_casa_do_gaviao_Public_master:_casa_gaviao_interna_casa_gaviao_Public_master:model|Seq10_SH0080_v04:_interna_casa_do_gaviao_Public_master:_casa_gaviao_interna_casa_gaviao_Public_master:INTERNA_CASA_DO_GAVIAO|Seq10_SH0080_v04:_interna_casa_do_gaviao_Public_master:_casa_gaviao_interna_casa_gaviao_Public_master:estrutura_grp|Seq10_SH0080_v04:_interna_casa_do_gaviao_Public_master:_casa_gaviao_interna_casa_gaviao_Public_master:door_geo_grp|Seq10_SH0080_v04:_interna_casa_do_gaviao_Public_master:_casa_gaviao_interna_casa_gaviao_Public_master:door_geo|Seq10_SH0080_v04:_interna_casa_do_gaviao_Public_master:_casa_gaviao_interna_casa_gaviao_Public_master:door_geoShape
[MATTE] Criado Absolute Override em EYE/MATTE: aiMatte = 1
select -r CASA_GAVIAO_BACK_PINTINHO ;
select -r Seq10_SH0080_v04:_gaviao_Public_master:head_geo ;
// Seq10_SH0080_v04:_interna_casa_do_gaviao_Public_master:_prateleira_livros_interna_casa_gaviao_Public_master:prateleira_livros_interna_casa_gaviao Seq10_SH0080_v04:_pintinho_amarelinho_Public_master:r_foot_geo Seq10_SH0080_v04:_pintinho_amarelinho_Public_master:hair_03_geo Seq10_SH0080_v04:_pintinho_amarelinho_Public_master:hair_02_geo Seq10_SH0080_v04:_pintinho_amarelinho_Public_master:r_arm_geo Seq10_SH0080_v04:_gaviao_Public_master:Gaviao Seq10_SH0080_v04:_pintinho_amarelinho_Public_master:r_hock_geo Seq10_SH0080_v04:_pintinho_amarelinho_Public_master:l_foot_geo Seq10_SH0080_v04:_pintinho_amarelinho_Public_master:tail_02_geo Seq10_SH0080_v04:_interna_casa_do_gaviao_Public_master:_prateleira_cactu_interna_casa_gaviao_Public_master:Prateleira_Cactu Seq10_SH0080_v04:environments_anim Seq10_SH0080_v04:_pintinho_amarelinho_Public_master:l_hock_geo Seq10_SH0080_v04:static Seq10_SH0080_v04:_pintinho_amarelinho_Public_master:tail_01_geo Seq10_SH0080_v04:_pintinho_amarelinho_Public_master:hair_01_geo Seq10_SH0080_v04:_pintinho_amarelinho_Public_master:tongue_geo Seq10_SH0080_v04:_pintinho_amarelinho_Public_master:body_geo Seq10_SH0080_v04:_pintinho_amarelinho_Public_master:l_arm_geo Seq10_SH0080_v04:_pintinho_amarelinho_Public_master:hair_04_geo Seq10_SH0080_v04:props_anim //
select -cl  ;
# Traceback (most recent call last):
#   File "C:\Program Files\Autodesk\Maya2023\Python\lib\site-packages\maya\app\renderSetup\views\propertyEditor\main.py", line 311, in <lambda>
#     QTimer.singleShot(0, lambda: self.rebuild())
#   File "C:\Program Files\Autodesk\Maya2023\Python\lib\site-packages\maya\app\renderSetup\views\propertyEditor\main.py", line 319, in rebuild
#     self.scrollArea.setVisible(False)
# RuntimeError: Internal C++ object (PropertyEditorScrollArea) already deleted.
file -f -options "v=0;"  -ignoreVersion  -typ "mayaAscii" -o "L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma";addRecentFile("L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma", "mayaAscii");
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 79: RuntimeError: file <maya console> line 1: Plug-in, "3delight_for_maya2008", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 80: RuntimeError: file <maya console> line 1: Plug-in, "COLLADA", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 81: RuntimeError: file <maya console> line 1: Plug-in, "3delight_for_maya2012", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 82: RuntimeError: file <maya console> line 1: Plug-in, "rig_skinFixNode_loader.py", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 83: RuntimeError: file <maya console> line 1: Plug-in, "CpClothPlugin", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 84: RuntimeError: file <maya console> line 1: Plug-in, "AT_MPView", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 85: RuntimeError: file <maya console> line 1: Plug-in, "ByronsPolyTools", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 86: RuntimeError: file <maya console> line 1: Plug-in, "px_hwProjectionShader", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 87: RuntimeError: file <maya console> line 1: Plug-in, "CorrectiveShape70", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 88: RuntimeError: file <maya console> line 1: Plug-in, "xfrog4.5", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 89: RuntimeError: file <maya console> line 1: Plug-in, "DisplaceD", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 90: RuntimeError: file <maya console> line 1: Plug-in, "FurryBall_2009_x86", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 91: RuntimeError: file <maya console> line 1: Plug-in, "hctMayaSceneExport", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 92: RuntimeError: file <maya console> line 1: Plug-in, "GeoMaya", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 93: RuntimeError: file <maya console> line 1: Plug-in, "MayaShockwave3DExporter", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 94: RuntimeError: file <maya console> line 1: Plug-in, "px_ponga", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 96: RuntimeError: file <maya console> line 1: Plug-in, "vrayformaya2008", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 97: RuntimeError: file <maya console> line 1: Plug-in, "RNAMayaShader", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 98: RuntimeError: file <maya console> line 1: Plug-in, "RenderMan_for_Maya", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 99: RuntimeError: file <maya console> line 1: Plug-in, "TurtleForMaya2009", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 101: RuntimeError: file <maya console> line 1: Plug-in, "vrayformaya", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 102: RuntimeError: file <maya console> line 1: Plug-in, "faceMachine", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 103: RuntimeError: file <maya console> line 1: Plug-in, "TurtleForMaya60", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 104: RuntimeError: file <maya console> line 1: Plug-in, "TurtleForMaya65", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 105: RuntimeError: file <maya console> line 1: Plug-in, "TurtleForMaya70", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 106: RuntimeError: file <maya console> line 1: Plug-in, "TurtleForMaya80", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 107: RuntimeError: file <maya console> line 1: Plug-in, "px_alight04a", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 108: RuntimeError: file <maya console> line 1: Plug-in, "cartoonShader50", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 109: RuntimeError: file <maya console> line 1: Plug-in, "mtorsubdiv", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 110: RuntimeError: file <maya console> line 1: Plug-in, "elastikSolver", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 111: RuntimeError: file <maya console> line 1: Plug-in, "redshift4maya", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 112: RuntimeError: file <maya console> line 1: Plug-in, "px_marionette", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 113: RuntimeError: file <maya console> line 1: Plug-in, "finalRender", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 114: RuntimeError: file <maya console> line 1: Plug-in, "ftb_displayNode.py", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 115: RuntimeError: file <maya console> line 1: Plug-in, "hctMayaPhysics", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 116: RuntimeError: file <maya console> line 1: Plug-in, "maxwell", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 117: RuntimeError: file <maya console> line 1: Plug-in, "px_alight09a", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 118: RuntimeError: file <maya console> line 1: Plug-in, "mayall_maya70", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 119: RuntimeError: file <maya console> line 1: Plug-in, "px_alight05a", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 120: RuntimeError: file <maya console> line 1: Plug-in, "px_alight07a", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 121: RuntimeError: file <maya console> line 1: Plug-in, "px_mainCam04a", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 122: RuntimeError: file <maya console> line 1: Plug-in, "px_mainCam06a", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 123: RuntimeError: file <maya console> line 1: Plug-in, "px_slimmgr", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 124: RuntimeError: file <maya console> line 1: Plug-in, "px_treeMan", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 125: RuntimeError: file <maya console> line 1: Plug-in, "rpmaya", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 126: RuntimeError: file <maya console> line 1: Plug-in, "shaveNode", was not found on MAYA_PLUG_IN_PATH.
# Error: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 127: RuntimeError: file <maya console> line 1: Plug-in, "sk_rayShooter", was not found on MAYA_PLUG_IN_PATH.
// Warning: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 739: Unrecognized node type 'VRaySettingsNode'; preserving node information during this session.
// Warning: file: L:/GAL/01_production/episodes/SEQ010/SH0040/LRC_VFX/04_lighting/02_tasks/GAL_SEQ10_SH0040_lighting.ma line 1105: Unrecognized node type 'RedshiftOptions'; preserving node information during this session.
# Error: file: Z:/Jobs/fm017_galinha_pintadinha/fm017_galinha_pintadinha/GAL/prism/GAL/01_production/episodes/SEQ010/SH0040/Export/Public/master/SEQ010-SH0040_Public_master.ma line 94: RuntimeError: file <maya console> line 1: Plug-in, "vrayformaya", was not found on MAYA_PLUG_IN_PATH.
// Error: file: Z:/Jobs/fm017_galinha_pintadinha/fm017_galinha_pintadinha/GAL/prism/GAL/01_production/episodes/SEQ010/SH0040/Export/Public/master/SEQ010-SH0040_Public_master.ma line 5254: The displayLayer 'defaultLayer' has no '.ufem' attribute.
// Error: file: Z:/Jobs/fm017_galinha_pintadinha/fm017_galinha_pintadinha/GAL/prism/GAL/01_production/episodes/SEQ010/SH0040/Export/Public/master/SEQ010-SH0040_Public_master.ma line 5254: setAttr: No object matches name: .ufem
// Warning: file: Z:/Jobs/fm017_galinha_pintadinha/fm017_galinha_pintadinha/GAL/prism/GAL/01_production/episodes/SEQ010/SH0040/Export/Public/master/SEQ010-SH0040_Public_master.ma line 232131: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: Z:/Jobs/fm017_galinha_pintadinha/fm017_galinha_pintadinha/GAL/prism/GAL/01_production/episodes/SEQ010/SH0040/Export/Public/master/SEQ010-SH0040_Public_master.ma line 232132: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: Z:/Jobs/fm017_galinha_pintadinha/fm017_galinha_pintadinha/GAL/prism/GAL/01_production/episodes/SEQ010/SH0040/Export/Public/master/SEQ010-SH0040_Public_master.ma line 232133: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: Z:/Jobs/fm017_galinha_pintadinha/fm017_galinha_pintadinha/GAL/prism/GAL/01_production/episodes/SEQ010/SH0040/Export/Public/master/SEQ010-SH0040_Public_master.ma line 232134: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: Z:/Jobs/fm017_galinha_pintadinha/fm017_galinha_pintadinha/GAL/prism/GAL/01_production/episodes/SEQ010/SH0040/Export/Public/master/SEQ010-SH0040_Public_master.ma line 232135: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/characters/00006_gaviao/Export/public/master/00006_gaviao_Public_master.ma line 1465133: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/characters/00006_gaviao/Export/public/master/00006_gaviao_Public_master.ma line 1465134: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/characters/00006_gaviao/Export/public/master/00006_gaviao_Public_master.ma line 1465135: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/characters/00006_gaviao/Export/public/master/00006_gaviao_Public_master.ma line 1465136: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/characters/00006_gaviao/Export/public/master/00006_gaviao_Public_master.ma line 1465137: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20621_porrete_cozinha_interna_casa_do_gaviao/Export/Public/master/20621_porrete_cozinha_interna_casa_do_gaviao_Public_master.ma line 76107: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20621_porrete_cozinha_interna_casa_do_gaviao/Export/Public/master/20621_porrete_cozinha_interna_casa_do_gaviao_Public_master.ma line 76136: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20621_porrete_cozinha_interna_casa_do_gaviao/Export/Public/master/20621_porrete_cozinha_interna_casa_do_gaviao_Public_master.ma line 76708: ':defaultArnoldDisplayDriver.message' is already connected to ':defaultArnoldRenderOptions.drivers'.
# Error: file: L:/GAL/01_production/assets/assets_Z/characters/00003_pintinho_amarelinho/Export/Public/master/00003_pintinho_amarelinho_Public_master.ma line 36: RuntimeError: file <maya console> line 1: Plug-in, "TurtleForMaya70", was not found on MAYA_PLUG_IN_PATH.
// Warning: file: L:/GAL/01_production/assets/assets_Z/characters/00003_pintinho_amarelinho/Export/Public/master/00003_pintinho_amarelinho_Public_master.ma line 3747736: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/characters/00003_pintinho_amarelinho/Export/Public/master/00003_pintinho_amarelinho_Public_master.ma line 3747767: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/characters/00003_pintinho_amarelinho/Export/Public/master/00003_pintinho_amarelinho_Public_master.ma line 3747796: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/characters/00003_pintinho_amarelinho/Export/Public/master/00003_pintinho_amarelinho_Public_master.ma line 3856326: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/characters/00003_pintinho_amarelinho/Export/Public/master/00003_pintinho_amarelinho_Public_master.ma line 3856327: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/characters/00003_pintinho_amarelinho/Export/Public/master/00003_pintinho_amarelinho_Public_master.ma line 3856328: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/characters/00003_pintinho_amarelinho/Export/Public/master/00003_pintinho_amarelinho_Public_master.ma line 3856329: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/characters/00003_pintinho_amarelinho/Export/Public/master/00003_pintinho_amarelinho_Public_master.ma line 3856330: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
# Error: file: L:/GAL/01_production/assets/assets_Z/environments/10013_interna_casa_do_gaviao/Export/Public/master/10013_interna_casa_do_gaviao_Public_master.ma line 101: RuntimeError: file <maya console> line 1: Plug-in, "vrayformaya", was not found on MAYA_PLUG_IN_PATH.
// Error: file: L:/GAL/01_production/assets/assets_Z/environments/10013_interna_casa_do_gaviao/Export/Public/master/10013_interna_casa_do_gaviao_Public_master.ma line 231: The displayLayer 'defaultLayer' has no '.ufem' attribute.
// Error: file: L:/GAL/01_production/assets/assets_Z/environments/10013_interna_casa_do_gaviao/Export/Public/master/10013_interna_casa_do_gaviao_Public_master.ma line 231: setAttr: No object matches name: .ufem
// Error: file: L:/GAL/01_production/assets/assets_Z/environments/10013_interna_casa_do_gaviao/Export/Public/master/10013_interna_casa_do_gaviao_Public_master.ma line 1062: The displayLayer 'Props_Ctrls' has no '.ufem' attribute.
// Error: file: L:/GAL/01_production/assets/assets_Z/environments/10013_interna_casa_do_gaviao/Export/Public/master/10013_interna_casa_do_gaviao_Public_master.ma line 1062: setAttr: No object matches name: .ufem
// Error: file: L:/GAL/01_production/assets/assets_Z/environments/10013_interna_casa_do_gaviao/Export/Public/master/10013_interna_casa_do_gaviao_Public_master.ma line 1231: The displayLayer 'Floor_Ctrls' has no '.ufem' attribute.
// Error: file: L:/GAL/01_production/assets/assets_Z/environments/10013_interna_casa_do_gaviao/Export/Public/master/10013_interna_casa_do_gaviao_Public_master.ma line 1231: setAttr: No object matches name: .ufem
// Warning: file: L:/GAL/01_production/assets/assets_Z/environments/10013_interna_casa_do_gaviao/Export/Public/master/10013_interna_casa_do_gaviao_Public_master.ma line 2389: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/environments/10013_interna_casa_do_gaviao/Export/Public/master/10013_interna_casa_do_gaviao_Public_master.ma line 2390: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/environments/10013_interna_casa_do_gaviao/Export/Public/master/10013_interna_casa_do_gaviao_Public_master.ma line 2391: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/environments/10013_interna_casa_do_gaviao/Export/Public/master/10013_interna_casa_do_gaviao_Public_master.ma line 2392: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/environments/10013_interna_casa_do_gaviao/Export/Public/master/10013_interna_casa_do_gaviao_Public_master.ma line 2393: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20316_casa_gaviao_interna_casa_gaviao/Export/Public/master/20316_casa_gaviao_interna_casa_gaviao_Public_master.ma line 508200: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20316_casa_gaviao_interna_casa_gaviao/Export/Public/master/20316_casa_gaviao_interna_casa_gaviao_Public_master.ma line 508229: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20316_casa_gaviao_interna_casa_gaviao/Export/Public/master/20316_casa_gaviao_interna_casa_gaviao_Public_master.ma line 510094: ':defaultArnoldDisplayDriver.message' is already connected to ':defaultArnoldRenderOptions.drivers'.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20316_casa_gaviao_interna_casa_gaviao/Export/Public/master/20316_casa_gaviao_interna_casa_gaviao_Public_master.ma line 510176: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20316_casa_gaviao_interna_casa_gaviao/Export/Public/master/20316_casa_gaviao_interna_casa_gaviao_Public_master.ma line 510177: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20316_casa_gaviao_interna_casa_gaviao/Export/Public/master/20316_casa_gaviao_interna_casa_gaviao_Public_master.ma line 510178: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20316_casa_gaviao_interna_casa_gaviao/Export/Public/master/20316_casa_gaviao_interna_casa_gaviao_Public_master.ma line 510179: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20316_casa_gaviao_interna_casa_gaviao/Export/Public/master/20316_casa_gaviao_interna_casa_gaviao_Public_master.ma line 510180: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20320_prateleira_pia_interna_casa_gaviao/Export/Public/master/20320_prateleira_pia_interna_casa_gaviao_Public_master.ma line 6030: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20320_prateleira_pia_interna_casa_gaviao/Export/Public/master/20320_prateleira_pia_interna_casa_gaviao_Public_master.ma line 6059: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20320_prateleira_pia_interna_casa_gaviao/Export/Public/master/20320_prateleira_pia_interna_casa_gaviao_Public_master.ma line 6457: ':defaultArnoldDisplayDriver.message' is already connected to ':defaultArnoldRenderOptions.drivers'.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20320_prateleira_pia_interna_casa_gaviao/Export/Public/master/20320_prateleira_pia_interna_casa_gaviao_Public_master.ma line 6471: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20320_prateleira_pia_interna_casa_gaviao/Export/Public/master/20320_prateleira_pia_interna_casa_gaviao_Public_master.ma line 6472: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20320_prateleira_pia_interna_casa_gaviao/Export/Public/master/20320_prateleira_pia_interna_casa_gaviao_Public_master.ma line 6473: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20320_prateleira_pia_interna_casa_gaviao/Export/Public/master/20320_prateleira_pia_interna_casa_gaviao_Public_master.ma line 6474: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20320_prateleira_pia_interna_casa_gaviao/Export/Public/master/20320_prateleira_pia_interna_casa_gaviao_Public_master.ma line 6475: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20320_prateleira_pia_interna_casa_gaviao/Export/Public/master/20320_prateleira_pia_interna_casa_gaviao_Public_master.ma line 6478: Scene-Metadata is not supported for referenced files.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20317_tempero_01_interna_casa_gaviao/Export/Public/master/20317_tempero_01_interna_casa_gaviao_Public_master.ma line 6756: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20317_tempero_01_interna_casa_gaviao/Export/Public/master/20317_tempero_01_interna_casa_gaviao_Public_master.ma line 6785: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20317_tempero_01_interna_casa_gaviao/Export/Public/master/20317_tempero_01_interna_casa_gaviao_Public_master.ma line 7320: ':defaultArnoldDisplayDriver.message' is already connected to ':defaultArnoldRenderOptions.drivers'.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20317_tempero_01_interna_casa_gaviao/Export/Public/master/20317_tempero_01_interna_casa_gaviao_Public_master.ma line 7342: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20317_tempero_01_interna_casa_gaviao/Export/Public/master/20317_tempero_01_interna_casa_gaviao_Public_master.ma line 7343: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20317_tempero_01_interna_casa_gaviao/Export/Public/master/20317_tempero_01_interna_casa_gaviao_Public_master.ma line 7344: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20317_tempero_01_interna_casa_gaviao/Export/Public/master/20317_tempero_01_interna_casa_gaviao_Public_master.ma line 7345: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20317_tempero_01_interna_casa_gaviao/Export/Public/master/20317_tempero_01_interna_casa_gaviao_Public_master.ma line 7346: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20317_tempero_01_interna_casa_gaviao/Export/Public/master/20317_tempero_01_interna_casa_gaviao_Public_master.ma line 7349: Scene-Metadata is not supported for referenced files.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20318_tempero_02_interna_casa_gaviao/Export/Public/master/20318_tempero_02_interna_casa_gaviao_Public_master.ma line 4577: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20318_tempero_02_interna_casa_gaviao/Export/Public/master/20318_tempero_02_interna_casa_gaviao_Public_master.ma line 4606: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20318_tempero_02_interna_casa_gaviao/Export/Public/master/20318_tempero_02_interna_casa_gaviao_Public_master.ma line 5066: ':defaultArnoldDisplayDriver.message' is already connected to ':defaultArnoldRenderOptions.drivers'.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20318_tempero_02_interna_casa_gaviao/Export/Public/master/20318_tempero_02_interna_casa_gaviao_Public_master.ma line 5086: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20318_tempero_02_interna_casa_gaviao/Export/Public/master/20318_tempero_02_interna_casa_gaviao_Public_master.ma line 5087: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20318_tempero_02_interna_casa_gaviao/Export/Public/master/20318_tempero_02_interna_casa_gaviao_Public_master.ma line 5088: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20318_tempero_02_interna_casa_gaviao/Export/Public/master/20318_tempero_02_interna_casa_gaviao_Public_master.ma line 5089: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20318_tempero_02_interna_casa_gaviao/Export/Public/master/20318_tempero_02_interna_casa_gaviao_Public_master.ma line 5090: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20318_tempero_02_interna_casa_gaviao/Export/Public/master/20318_tempero_02_interna_casa_gaviao_Public_master.ma line 5093: Scene-Metadata is not supported for referenced files.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20319_cumbuca_interna_casa_gaviao/Export/Public/master/20319_cumbuca_interna_casa_gaviao_Public_master.ma line 2137: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20319_cumbuca_interna_casa_gaviao/Export/Public/master/20319_cumbuca_interna_casa_gaviao_Public_master.ma line 2166: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20319_cumbuca_interna_casa_gaviao/Export/Public/master/20319_cumbuca_interna_casa_gaviao_Public_master.ma line 2582: ':defaultArnoldDisplayDriver.message' is already connected to ':defaultArnoldRenderOptions.drivers'.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20319_cumbuca_interna_casa_gaviao/Export/Public/master/20319_cumbuca_interna_casa_gaviao_Public_master.ma line 2599: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20319_cumbuca_interna_casa_gaviao/Export/Public/master/20319_cumbuca_interna_casa_gaviao_Public_master.ma line 2600: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20319_cumbuca_interna_casa_gaviao/Export/Public/master/20319_cumbuca_interna_casa_gaviao_Public_master.ma line 2601: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20319_cumbuca_interna_casa_gaviao/Export/Public/master/20319_cumbuca_interna_casa_gaviao_Public_master.ma line 2602: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20319_cumbuca_interna_casa_gaviao/Export/Public/master/20319_cumbuca_interna_casa_gaviao_Public_master.ma line 2603: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20319_cumbuca_interna_casa_gaviao/Export/Public/master/20319_cumbuca_interna_casa_gaviao_Public_master.ma line 2606: Scene-Metadata is not supported for referenced files.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20321_frigideira_interna_casa_gaviao/Export/Public/master/20321_frigideira_interna_casa_gaviao_Public_master.ma line 5165: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20321_frigideira_interna_casa_gaviao/Export/Public/master/20321_frigideira_interna_casa_gaviao_Public_master.ma line 5194: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20321_frigideira_interna_casa_gaviao/Export/Public/master/20321_frigideira_interna_casa_gaviao_Public_master.ma line 5745: ':defaultArnoldDisplayDriver.message' is already connected to ':defaultArnoldRenderOptions.drivers'.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20321_frigideira_interna_casa_gaviao/Export/Public/master/20321_frigideira_interna_casa_gaviao_Public_master.ma line 5764: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20321_frigideira_interna_casa_gaviao/Export/Public/master/20321_frigideira_interna_casa_gaviao_Public_master.ma line 5765: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20321_frigideira_interna_casa_gaviao/Export/Public/master/20321_frigideira_interna_casa_gaviao_Public_master.ma line 5766: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20321_frigideira_interna_casa_gaviao/Export/Public/master/20321_frigideira_interna_casa_gaviao_Public_master.ma line 5767: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20321_frigideira_interna_casa_gaviao/Export/Public/master/20321_frigideira_interna_casa_gaviao_Public_master.ma line 5768: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20321_frigideira_interna_casa_gaviao/Export/Public/master/20321_frigideira_interna_casa_gaviao_Public_master.ma line 5771: Scene-Metadata is not supported for referenced files.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20322_bancada_pia_interna_casa_gaviao/Export/Public/master/20322_bancada_pia_interna_casa_gaviao_Public_master.ma line 116013: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20322_bancada_pia_interna_casa_gaviao/Export/Public/master/20322_bancada_pia_interna_casa_gaviao_Public_master.ma line 116042: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20322_bancada_pia_interna_casa_gaviao/Export/Public/master/20322_bancada_pia_interna_casa_gaviao_Public_master.ma line 116814: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20322_bancada_pia_interna_casa_gaviao/Export/Public/master/20322_bancada_pia_interna_casa_gaviao_Public_master.ma line 116815: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20322_bancada_pia_interna_casa_gaviao/Export/Public/master/20322_bancada_pia_interna_casa_gaviao_Public_master.ma line 116816: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20322_bancada_pia_interna_casa_gaviao/Export/Public/master/20322_bancada_pia_interna_casa_gaviao_Public_master.ma line 116817: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20322_bancada_pia_interna_casa_gaviao/Export/Public/master/20322_bancada_pia_interna_casa_gaviao_Public_master.ma line 116818: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20323_conjunto_pedras_pontudas_interna_casa_gaviao/Export/Public/master/20323_conjunto_pedras_pontudas_interna_casa_gaviao_Public_master.ma line 76121: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20323_conjunto_pedras_pontudas_interna_casa_gaviao/Export/Public/master/20323_conjunto_pedras_pontudas_interna_casa_gaviao_Public_master.ma line 76150: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20323_conjunto_pedras_pontudas_interna_casa_gaviao/Export/Public/master/20323_conjunto_pedras_pontudas_interna_casa_gaviao_Public_master.ma line 76700: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20323_conjunto_pedras_pontudas_interna_casa_gaviao/Export/Public/master/20323_conjunto_pedras_pontudas_interna_casa_gaviao_Public_master.ma line 76701: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20323_conjunto_pedras_pontudas_interna_casa_gaviao/Export/Public/master/20323_conjunto_pedras_pontudas_interna_casa_gaviao_Public_master.ma line 76702: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20323_conjunto_pedras_pontudas_interna_casa_gaviao/Export/Public/master/20323_conjunto_pedras_pontudas_interna_casa_gaviao_Public_master.ma line 76703: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20323_conjunto_pedras_pontudas_interna_casa_gaviao/Export/Public/master/20323_conjunto_pedras_pontudas_interna_casa_gaviao_Public_master.ma line 76704: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20324_conjunto_arvore_pedras_interna_casa_gaviao/Export/Public/master/20324_conjunto_arvore_pedras_interna_casa_gaviao_Public_master.ma line 189372: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20324_conjunto_arvore_pedras_interna_casa_gaviao/Export/Public/master/20324_conjunto_arvore_pedras_interna_casa_gaviao_Public_master.ma line 189401: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20324_conjunto_arvore_pedras_interna_casa_gaviao/Export/Public/master/20324_conjunto_arvore_pedras_interna_casa_gaviao_Public_master.ma line 190083: ':defaultArnoldDisplayDriver.message' is already connected to ':defaultArnoldRenderOptions.drivers'.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20324_conjunto_arvore_pedras_interna_casa_gaviao/Export/Public/master/20324_conjunto_arvore_pedras_interna_casa_gaviao_Public_master.ma line 190124: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20324_conjunto_arvore_pedras_interna_casa_gaviao/Export/Public/master/20324_conjunto_arvore_pedras_interna_casa_gaviao_Public_master.ma line 190125: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20324_conjunto_arvore_pedras_interna_casa_gaviao/Export/Public/master/20324_conjunto_arvore_pedras_interna_casa_gaviao_Public_master.ma line 190126: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20324_conjunto_arvore_pedras_interna_casa_gaviao/Export/Public/master/20324_conjunto_arvore_pedras_interna_casa_gaviao_Public_master.ma line 190127: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20324_conjunto_arvore_pedras_interna_casa_gaviao/Export/Public/master/20324_conjunto_arvore_pedras_interna_casa_gaviao_Public_master.ma line 190128: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20324_conjunto_arvore_pedras_interna_casa_gaviao/Export/Public/master/20324_conjunto_arvore_pedras_interna_casa_gaviao_Public_master.ma line 190130: Scene-Metadata is not supported for referenced files.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20325_espelho_interna_casa_gaviao/Export/Public/master/20325_espelho_interna_casa_gaviao_Public_master.ma line 51898: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20325_espelho_interna_casa_gaviao/Export/Public/master/20325_espelho_interna_casa_gaviao_Public_master.ma line 51927: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20325_espelho_interna_casa_gaviao/Export/Public/master/20325_espelho_interna_casa_gaviao_Public_master.ma line 52488: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20325_espelho_interna_casa_gaviao/Export/Public/master/20325_espelho_interna_casa_gaviao_Public_master.ma line 52489: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20325_espelho_interna_casa_gaviao/Export/Public/master/20325_espelho_interna_casa_gaviao_Public_master.ma line 52490: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20325_espelho_interna_casa_gaviao/Export/Public/master/20325_espelho_interna_casa_gaviao_Public_master.ma line 52491: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20325_espelho_interna_casa_gaviao/Export/Public/master/20325_espelho_interna_casa_gaviao_Public_master.ma line 52492: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20326_cabeceira_sala_interna_casa_gaviao/Export/Public/master/20326_cabeceira_sala_interna_casa_gaviao_Public_master.ma line 99793: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20326_cabeceira_sala_interna_casa_gaviao/Export/Public/master/20326_cabeceira_sala_interna_casa_gaviao_Public_master.ma line 99822: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20326_cabeceira_sala_interna_casa_gaviao/Export/Public/master/20326_cabeceira_sala_interna_casa_gaviao_Public_master.ma line 100462: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20326_cabeceira_sala_interna_casa_gaviao/Export/Public/master/20326_cabeceira_sala_interna_casa_gaviao_Public_master.ma line 100463: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20326_cabeceira_sala_interna_casa_gaviao/Export/Public/master/20326_cabeceira_sala_interna_casa_gaviao_Public_master.ma line 100464: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20326_cabeceira_sala_interna_casa_gaviao/Export/Public/master/20326_cabeceira_sala_interna_casa_gaviao_Public_master.ma line 100465: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20326_cabeceira_sala_interna_casa_gaviao/Export/Public/master/20326_cabeceira_sala_interna_casa_gaviao_Public_master.ma line 100466: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20328_mesa_cozinha_interna_casa_gaviao/Export/Public/master/20328_mesa_cozinha_interna_casa_gaviao_Public_master.ma line 16096: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20328_mesa_cozinha_interna_casa_gaviao/Export/Public/master/20328_mesa_cozinha_interna_casa_gaviao_Public_master.ma line 16525: ':defaultArnoldDisplayDriver.message' is already connected to ':defaultArnoldRenderOptions.drivers'.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20328_mesa_cozinha_interna_casa_gaviao/Export/Public/master/20328_mesa_cozinha_interna_casa_gaviao_Public_master.ma line 16549: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20328_mesa_cozinha_interna_casa_gaviao/Export/Public/master/20328_mesa_cozinha_interna_casa_gaviao_Public_master.ma line 16550: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20328_mesa_cozinha_interna_casa_gaviao/Export/Public/master/20328_mesa_cozinha_interna_casa_gaviao_Public_master.ma line 16551: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20328_mesa_cozinha_interna_casa_gaviao/Export/Public/master/20328_mesa_cozinha_interna_casa_gaviao_Public_master.ma line 16552: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20328_mesa_cozinha_interna_casa_gaviao/Export/Public/master/20328_mesa_cozinha_interna_casa_gaviao_Public_master.ma line 16553: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20329_prateleira_cactu_interna_casa_gaviao/Export/Public/master/20329_prateleira_cactu_interna_casa_gaviao_Public_master.ma line 23749: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20329_prateleira_cactu_interna_casa_gaviao/Export/Public/master/20329_prateleira_cactu_interna_casa_gaviao_Public_master.ma line 23778: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20329_prateleira_cactu_interna_casa_gaviao/Export/Public/master/20329_prateleira_cactu_interna_casa_gaviao_Public_master.ma line 24522: ':defaultArnoldDisplayDriver.message' is already connected to ':defaultArnoldRenderOptions.drivers'.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20329_prateleira_cactu_interna_casa_gaviao/Export/Public/master/20329_prateleira_cactu_interna_casa_gaviao_Public_master.ma line 24540: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20329_prateleira_cactu_interna_casa_gaviao/Export/Public/master/20329_prateleira_cactu_interna_casa_gaviao_Public_master.ma line 24541: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20329_prateleira_cactu_interna_casa_gaviao/Export/Public/master/20329_prateleira_cactu_interna_casa_gaviao_Public_master.ma line 24542: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20329_prateleira_cactu_interna_casa_gaviao/Export/Public/master/20329_prateleira_cactu_interna_casa_gaviao_Public_master.ma line 24543: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20329_prateleira_cactu_interna_casa_gaviao/Export/Public/master/20329_prateleira_cactu_interna_casa_gaviao_Public_master.ma line 24544: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20329_prateleira_cactu_interna_casa_gaviao/Export/Public/master/20329_prateleira_cactu_interna_casa_gaviao_Public_master.ma line 24547: Scene-Metadata is not supported for referenced files.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20331_cabeceira_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20331_cabeceira_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 28797: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20331_cabeceira_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20331_cabeceira_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 28826: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20331_cabeceira_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20331_cabeceira_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 29405: ':defaultArnoldDisplayDriver.message' is already connected to ':defaultArnoldRenderOptions.drivers'.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20331_cabeceira_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20331_cabeceira_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 29425: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20331_cabeceira_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20331_cabeceira_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 29426: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20331_cabeceira_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20331_cabeceira_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 29427: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20331_cabeceira_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20331_cabeceira_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 29428: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20331_cabeceira_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20331_cabeceira_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 29429: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20331_cabeceira_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20331_cabeceira_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 29432: Scene-Metadata is not supported for referenced files.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20333_lustre_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20333_lustre_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 39100: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20333_lustre_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20333_lustre_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 39129: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20333_lustre_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20333_lustre_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 40260: ':defaultArnoldDisplayDriver.message' is already connected to ':defaultArnoldRenderOptions.drivers'.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20333_lustre_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20333_lustre_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 40284: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20333_lustre_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20333_lustre_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 40285: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20333_lustre_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20333_lustre_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 40286: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20333_lustre_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20333_lustre_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 40287: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20333_lustre_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20333_lustre_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 40288: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20333_lustre_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20333_lustre_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 40290: Scene-Metadata is not supported for referenced files.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20334_ninho_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20334_ninho_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 3333564: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20334_ninho_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20334_ninho_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 3334868: ':defaultArnoldDisplayDriver.message' is already connected to ':defaultArnoldRenderOptions.drivers'.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20334_ninho_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20334_ninho_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 3334911: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20334_ninho_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20334_ninho_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 3334913: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20334_ninho_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20334_ninho_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 3334914: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20334_ninho_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20334_ninho_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 3334915: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20334_ninho_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20334_ninho_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 3334916: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20334_ninho_quarto_pintinho_interna_casa_gaviao/Export/Public/master/20334_ninho_quarto_pintinho_interna_casa_gaviao_Public_master.ma line 3334918: Scene-Metadata is not supported for referenced files.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20335_prateleira_livros_interna_casa_gaviao/Export/Public/master/20335_prateleira_livros_interna_casa_gaviao_Public_master.ma line 101760: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20335_prateleira_livros_interna_casa_gaviao/Export/Public/master/20335_prateleira_livros_interna_casa_gaviao_Public_master.ma line 101789: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20335_prateleira_livros_interna_casa_gaviao/Export/Public/master/20335_prateleira_livros_interna_casa_gaviao_Public_master.ma line 102339: ':defaultArnoldDisplayDriver.message' is already connected to ':defaultArnoldRenderOptions.drivers'.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20335_prateleira_livros_interna_casa_gaviao/Export/Public/master/20335_prateleira_livros_interna_casa_gaviao_Public_master.ma line 102358: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20335_prateleira_livros_interna_casa_gaviao/Export/Public/master/20335_prateleira_livros_interna_casa_gaviao_Public_master.ma line 102359: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20335_prateleira_livros_interna_casa_gaviao/Export/Public/master/20335_prateleira_livros_interna_casa_gaviao_Public_master.ma line 102360: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20335_prateleira_livros_interna_casa_gaviao/Export/Public/master/20335_prateleira_livros_interna_casa_gaviao_Public_master.ma line 102361: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20335_prateleira_livros_interna_casa_gaviao/Export/Public/master/20335_prateleira_livros_interna_casa_gaviao_Public_master.ma line 102362: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20335_prateleira_livros_interna_casa_gaviao/Export/Public/master/20335_prateleira_livros_interna_casa_gaviao_Public_master.ma line 102365: Scene-Metadata is not supported for referenced files.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20336_cama_gaviao_interna_casa_gaviao/Export/Public/master/20336_cama_gaviao_interna_casa_gaviao_Public_master.ma line 102665: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20336_cama_gaviao_interna_casa_gaviao/Export/Public/master/20336_cama_gaviao_interna_casa_gaviao_Public_master.ma line 102694: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20336_cama_gaviao_interna_casa_gaviao/Export/Public/master/20336_cama_gaviao_interna_casa_gaviao_Public_master.ma line 103850: ':defaultArnoldDisplayDriver.message' is already connected to ':defaultArnoldRenderOptions.drivers'.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20336_cama_gaviao_interna_casa_gaviao/Export/Public/master/20336_cama_gaviao_interna_casa_gaviao_Public_master.ma line 103891: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20336_cama_gaviao_interna_casa_gaviao/Export/Public/master/20336_cama_gaviao_interna_casa_gaviao_Public_master.ma line 103892: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20336_cama_gaviao_interna_casa_gaviao/Export/Public/master/20336_cama_gaviao_interna_casa_gaviao_Public_master.ma line 103893: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20336_cama_gaviao_interna_casa_gaviao/Export/Public/master/20336_cama_gaviao_interna_casa_gaviao_Public_master.ma line 103894: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20336_cama_gaviao_interna_casa_gaviao/Export/Public/master/20336_cama_gaviao_interna_casa_gaviao_Public_master.ma line 103895: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20336_cama_gaviao_interna_casa_gaviao/Export/Public/master/20336_cama_gaviao_interna_casa_gaviao_Public_master.ma line 103898: Scene-Metadata is not supported for referenced files.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20337_vaso_quarto_gaviao_interna_casa_gaviao/Export/Public/master/20337_vaso_quarto_gaviao_interna_casa_gaviao_Public_master.ma line 34236: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20337_vaso_quarto_gaviao_interna_casa_gaviao/Export/Public/master/20337_vaso_quarto_gaviao_interna_casa_gaviao_Public_master.ma line 34265: You must either select the affected nodes or specify them on the command line.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20337_vaso_quarto_gaviao_interna_casa_gaviao/Export/Public/master/20337_vaso_quarto_gaviao_interna_casa_gaviao_Public_master.ma line 34760: ':defaultArnoldDisplayDriver.message' is already connected to ':defaultArnoldRenderOptions.drivers'.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20337_vaso_quarto_gaviao_interna_casa_gaviao/Export/Public/master/20337_vaso_quarto_gaviao_interna_casa_gaviao_Public_master.ma line 34781: Structure 'FBXFastExportSetting_FBX' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20337_vaso_quarto_gaviao_interna_casa_gaviao/Export/Public/master/20337_vaso_quarto_gaviao_interna_casa_gaviao_Public_master.ma line 34782: Structure 'FBXFastExportSetting_MB' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20337_vaso_quarto_gaviao_interna_casa_gaviao/Export/Public/master/20337_vaso_quarto_gaviao_interna_casa_gaviao_Public_master.ma line 34783: Structure 'faceConnectOutputStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20337_vaso_quarto_gaviao_interna_casa_gaviao/Export/Public/master/20337_vaso_quarto_gaviao_interna_casa_gaviao_Public_master.ma line 34784: Structure 'idStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20337_vaso_quarto_gaviao_interna_casa_gaviao/Export/Public/master/20337_vaso_quarto_gaviao_interna_casa_gaviao_Public_master.ma line 34785: Structure 'faceConnectMarkerStructure' is already defined. Using the original rather than creating a copy.
// Warning: file: L:/GAL/01_production/assets/assets_Z/props/20337_vaso_quarto_gaviao_interna_casa_gaviao/Export/Public/master/20337_vaso_quarto_gaviao_interna_casa_gaviao_Public_master.ma line 34788: Scene-Metadata is not supported for referenced files.
// Warning: line 0: Error reading file. : L:/GAL/01_production/assets/assets_Z/environments/10013_interna_casa_do_gaviao/Export/Public/master/10013_interna_casa_do_gaviao_Public_master.ma
// Warning: line 0: Error reading file. : Z:/Jobs/fm017_galinha_pintadinha/fm017_galinha_pintadinha/GAL/prism/GAL/01_production/episodes/SEQ010/SH0040/Export/Public/master/SEQ010-SH0040_Public_master.ma
// Warning: line 1349: The default image may not be modified. Use the -i/image flag instead.
// Warning: line 0: Errors have occurred while reading this scene that may result in data loss.
// 
// Please check the Script Editor for details.
// Read 25 files in  50.4 seconds.
// Warning: OpenSubdiv gets different edge topology to Maya poly.
// Warning: Fail to create OpenSubdiv TopologyRefiner.
// Warning: The OpenSubdiv Catmull-Clark subdivision method cannot be applied to non-manifold geometry. Seq10_SH0080_v04:_interna_casa_do_gaviao_Public_master:_casa_gaviao_interna_casa_gaviao_Public_master:door_geoShape will use "Maya Catmull-Clark" subdivision method for Smooth Mesh Preview.
// Warning: Viewport textures have been optimized to fit within available GPU ram.  1 textures downscaled from original size.
# Warning: GPU RENDERING NOT SUPPORTED : b'Unable to initialize CUDA No CUDA-capable device available (100)'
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
Itens GEO encontrados : 3
Itens YETI encontrados: 2
Total adicionados     : 5
import maya.cmds as cmds
import maya.app.renderSetup.model.renderSetup as renderSetup

# ============================================================
# CONFIG
# ============================================================

DEBUG = False

TARGET_LAYER = "EYE"
TARGET_COLLECTION = "MATTE"

# (C) Special characters + Render_Grp rule
ASSET_KEYWORDS = ("pintinho_amarelinho", "gaviaozinho", "gaviazinha")
CHAR_KEYWORDS  = ("character", "characters")
EXCLUDE_GROUPS = ("eyebrows", "eyelashes", "eyes")  # case-insensitive
RENDER_GRP_NAME = "Render_Grp"
GEO_TYPES = ("mesh", "nurbsSurface", "subdiv")

# (A) Non-character matte rule
A_NAME_KEYWORDS = ("props", "environments", "static")
A_REF_KEYWORDS  = ("props", "environments")

# (B) Other characters rule
B_INCLUDE_KEYWORD = "characters"
B_EXCLUDE_KEYWORDS = ("pintinho_amarelinho", "gaviaozinho", "gaviazinha")

# ============================================================
# GENERIC UTILS
# ============================================================

def _norm_path(p):
    return (p or "").replace("\\", "/")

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
    return (node or "").count("|")

def _dedupe_keep_order(seq):
    seen = set()
    out = []
    for x in (seq or []):
        if x and x not in seen and cmds.objExists(x):
            seen.add(x)
            out.append(x)
    return out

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
    if not node or not cmds.objExists(node):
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

def _keep_only_global_topmost(nodes_long):
    """
    Remove redundância por hierarquia:
    se um pai estiver na lista, remove seus descendentes.
    """
    nodes_long = [cmds.ls(n, long=True)[0] for n in (nodes_long or []) if n and cmds.objExists(n)]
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

# ============================================================
# VISIBILITY (A) + (C)
# ============================================================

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
    """
    Considera visibility hierárquico + override.
    """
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

def _is_visible_hier(transform):
    """
    Versão simples (C): visibilidade considerando hierarquia.
    """
    if not transform or not cmds.objExists(transform):
        return False

    cur = transform
    while cur:
        try:
            if cmds.attributeQuery("visibility", node=cur, exists=True):
                if not cmds.getAttr(cur + ".visibility"):
                    return False
        except Exception:
            return False
        cur = _get_parent(cur)
    return True

# ============================================================
# REFERENCE PATH HELPERS (A, B, C)
# ============================================================

def _get_reference_filename_lower(node):
    try:
        if not cmds.referenceQuery(node, isNodeReferenced=True):
            return None
        ref_node = cmds.referenceQuery(node, referenceNode=True)
        path = cmds.referenceQuery(ref_node, filename=True, withoutCopyNumber=True)
        if path:
            return _norm_path(path).lower()
    except Exception:
        pass
    return None

def _ignore_if_ref_path_has_characters(node):
    """
    (A) Ignora TODO objeto referenciado cujo path contenha 'character' ou 'characters'
    """
    ref_path = _get_reference_filename_lower(node)
    if not ref_path:
        return False
    return ("character" in ref_path) or ("characters" in ref_path)

def _list_reference_nodes():
    refs = cmds.ls(type="reference") or []
    return [r for r in refs if r and r != "sharedReferenceNode" and cmds.objExists(r)]

def _ref_filename(ref_node):
    try:
        if cmds.referenceQuery(ref_node, isLoaded=True):
            return _norm_path(cmds.referenceQuery(ref_node, filename=True))
    except Exception:
        pass
    return None

def _ref_namespace(ref_node):
    try:
        ns = cmds.referenceQuery(ref_node, namespace=True) or ""
        return ns[1:] if ns.startswith(":") else ns
    except Exception:
        return ""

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

# ============================================================
# CAMERA/LIGHT EXCLUSION (A)
# ============================================================

def _collect_excluded_roots_by_cameras_lights():
    excluded = set()

    # Cameras
    cams = cmds.ls(type="camera", long=True) or []
    for cam_shape in cams:
        cam_xform = (cmds.listRelatives(cam_shape, parent=True, fullPath=True) or [None])[0]
        if cam_xform:
            excluded.add(_reference_root_transform(cam_xform))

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

# ============================================================
# GEO HELPERS (C)
# ============================================================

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

# ============================================================
# RENDER SETUP HELPERS (Maya 2023-safe)
# ============================================================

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

    return layer, coll

def _static_get(collection):
    """
    Lê a staticSelection do selector de forma compatível.
    Retorna lista de DAG paths.
    """
    sel = collection.getSelector()
    ss = getattr(sel, "staticSelection", None)
    if ss is None:
        return []

    # alguns builds retornam objeto; outros suportam iter
    try:
        return list(ss)
    except Exception:
        pass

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

def _merge_into_collection(collection, nodes_to_add):
    """
    Merge (não destrutivo): mantém o que já existe + adiciona novos.
    """
    nodes_to_add = [n for n in (nodes_to_add or []) if n and cmds.objExists(n)]
    if not nodes_to_add:
        return 0, len(_static_get(collection))

    existing = _static_get(collection)
    existing_set = set(existing)

    merged = list(existing)
    added = 0
    for n in nodes_to_add:
        if n not in existing_set:
            merged.append(n)
            existing_set.add(n)
            added += 1

    if not _static_set(collection, merged):
        raise RuntimeError("[MATTE] Não consegui setar staticSelection (API diferente nesta instalação).")

    return added, len(merged)

# ============================================================
# COLLECTORS (A) (B) (C)
# ============================================================

def collect_A_non_character_matte_groups():
    """
    (A) Seleciona highest_match por nome/path (props/environments/static),
        exclui blocos de cameras/lights, exclui hidden/override,
        exclui refs cujo path tenha character(s).
    """
    excluded_roots = _collect_excluded_roots_by_cameras_lights()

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
                fn = _norm_path(fn)
                ref_cache[node] = fn
                return fn
        except Exception:
            pass
        ref_cache[node] = None
        return None

    all_transforms = cmds.ls(type="transform", long=True) or []
    selected = []

    for node in all_transforms:
        node_root = _reference_root_transform(node)
        if node_root in excluded_roots:
            continue

        highest_match = None
        cur = node

        while cur:
            nm = _clean_name(cur).lower()
            name_match = any(k in nm for k in A_NAME_KEYWORDS)

            ref_match = False
            fn = ref_filename_cached(cur)
            if fn:
                f_low = fn.lower()
                ref_match = any(k in f_low for k in A_REF_KEYWORDS)

            if name_match or ref_match:
                highest_match = cur

            cur = get_parent_cached(cur)

        if not highest_match:
            continue

        if not _is_effectively_visible(highest_match):
            continue

        if _ignore_if_ref_path_has_characters(highest_match):
            continue

        selected.append(highest_match)

    selected = _dedupe_keep_order(selected)
    selected = _keep_only_global_topmost(selected)
    selected = [n for n in selected if _is_effectively_visible(n)]
    return selected


def collect_B_character_ref_roots():
    """
    (B) Encontra refs com 'characters' no path, excluindo ASSET_KEYWORDS,
        pega DAG roots (top-level) e faz prune hierárquico.
    """
    def _reference_passes_filters(filename):
        p = _norm_path(filename).lower()
        if B_INCLUDE_KEYWORD.lower() not in p:
            return False
        for k in B_EXCLUDE_KEYWORDS:
            if k.lower() in p:
                return False
        return True

    def _get_top_dag_roots_from_ref(ref_node):
        try:
            nodes = cmds.referenceQuery(ref_node, nodes=True, dagPath=True) or []
        except Exception:
            return []

        dag_nodes = [n for n in nodes if n and cmds.objExists(n)]
        if not dag_nodes:
            return []

        dag_set = set(dag_nodes)
        top_roots = []
        seen = set()

        for n in dag_nodes:
            if cmds.nodeType(n) != "transform":
                parents = cmds.listRelatives(n, parent=True, fullPath=True) or []
                if not parents:
                    continue
                n = parents[0]
                if not cmds.objExists(n) or cmds.nodeType(n) != "transform":
                    continue

            if n in seen:
                continue

            parent = (cmds.listRelatives(n, parent=True, fullPath=True) or [None])[0]
            if (not parent) or (parent not in dag_set):
                top_roots.append(n)
                seen.add(n)

        # remove duplicados exatos mantendo ordem
        return list(dict.fromkeys(top_roots))

    def _prune_redundant_by_hierarchy(nodes):
        cleaned = []
        for n in (nodes or []):
            if not n or not cmds.objExists(n):
                continue
            try:
                cleaned.append(cmds.ls(n, long=True)[0])
            except Exception:
                cleaned.append(n)

        cleaned = list(dict.fromkeys(cleaned))
        cleaned.sort(key=lambda p: p.count("|"))  # pais primeiro

        kept = []
        kept_prefixes = []
        for n in cleaned:
            redundant = False
            for pref in kept_prefixes:
                if n.startswith(pref):
                    redundant = True
                    break
            if redundant:
                continue
            kept.append(n)
            kept_prefixes.append(n + "|")
        return kept

    refs = _list_reference_nodes()
    all_roots = []

    for rn in refs:
        fn = _ref_filename(rn)
        if not fn:
            continue
        if not _reference_passes_filters(fn):
            continue
        roots = _get_top_dag_roots_from_ref(rn)
        if roots:
            all_roots.extend(roots)

    all_roots = list(dict.fromkeys(all_roots))
    all_roots = _prune_redundant_by_hierarchy(all_roots)
    return all_roots


def collect_C_special_characters_non_eyes():
    """
    (C) refs cujo path contém (ASSET_KEYWORDS) E (CHAR_KEYWORDS),
        acha Render_Grp no namespace e pega descendentes transforms que:
          - não contenham EXCLUDE_GROUPS
          - estejam visíveis
          - tenham geo shape como filho imediato
    """
    refs = _list_reference_nodes()
    picked = []

    for ref in refs:
        path = _ref_filename(ref)
        if not path:
            continue

        if not _ci_contains_all_groups(path, [ASSET_KEYWORDS, CHAR_KEYWORDS]):
            continue

        ns = _ref_namespace(ref)
        rg = _find_render_grp_in_namespace(ns)
        if not rg:
            continue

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

    return _dedupe_keep_order(picked)

# ============================================================
# MAIN
# ============================================================

def build_eye_matte_collection(select_in_viewport=True):
    """
    Une (A)+(B)+(C) e faz merge na collection EYE/MATTE sem apagar o existente.
    """
    rs = renderSetup.instance()
    layer, matte = _get_or_create_layer_and_collection(TARGET_LAYER, TARGET_COLLECTION)

    a_nodes = collect_A_non_character_matte_groups()
    b_nodes = collect_B_character_ref_roots()
    c_nodes = collect_C_special_characters_non_eyes()

    combined = _dedupe_keep_order(a_nodes + b_nodes + c_nodes)
    combined = _keep_only_global_topmost(combined)

    if not combined:
        cmds.warning("[MATTE] Nada encontrado para adicionar.")
        return []

    if select_in_viewport:
        try:
            cmds.select(combined, r=True)
        except Exception:
            pass

    added, total = _merge_into_collection(matte, combined)

    print("========================================")
    print(f"[MATTE] Layer/Collection: {TARGET_LAYER}/{TARGET_COLLECTION}")
    print(f"[MATTE] A (non-character)   : {len(a_nodes)}")
    print(f"[MATTE] B (other characters): {len(b_nodes)}")
    print(f"[MATTE] C (special non-eyes): {len(c_nodes)}")
    print(f"[MATTE] Combined (pruned)   : {len(combined)}")
    print(f"[MATTE] Added (new)         : {added}")
    print(f"[MATTE] Total in collection : {total}")
    print("========================================")

    return combined


# EXECUTAR
build_eye_matte_collection()
========================================
[MATTE] Layer/Collection: EYE/MATTE
[MATTE] A (non-character)   : 5
[MATTE] B (other characters): 1
[MATTE] C (special non-eyes): 14
[MATTE] Combined (pruned)   : 20
[MATTE] Added (new)         : 20
[MATTE] Total in collection : 20
========================================
