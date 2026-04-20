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
                                         layer_name="EYES",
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

def add_character_ref_roots_to_matte_collection(layer_name="EYES",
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
    4) Adiciona esses roots na collection MATTE do render layer EYES.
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

    # ✅ PRUNE hierárquico (remove redundâncias pai/filho)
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