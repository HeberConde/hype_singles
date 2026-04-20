#render eyes_v01
#maya batch
import os
import re
import datetime
import maya.cmds as cmds
import maya.app.renderSetup.model.renderSetup as renderSetup
# -------------------------------
# variaveis globais
# -------------------------------

LOG_PATH = ""
SEQ_LIST = []
SHOT_CHECKBOXES = {}
DEFAULT_EPISODES = r"L:\GAL\01_production\episodes"
ROOT_PATH = DEFAULT_EPISODES

# -------------------------------
# FUNÇÕES DA INTERFACE
# -------------------------------

#funcao para buscar a pasta base
def choose_root_folder(*args):
    global ROOT_PATH

    folder = cmds.fileDialog2(dialogStyle=2, fileMode=3)
    if not folder:
        return

    ROOT_PATH = folder[0]
    cmds.textField("rootField", e=True, text=ROOT_PATH)
    load_sequences()

#funcao para buscar a pasta onde salvar o log
def choose_log_folder(*args):
    global LOG_PATH

    folder = cmds.fileDialog2(dialogStyle=2, fileMode=3)
    if folder:
        LOG_PATH = folder[0]
        cmds.textField("logField", e=True, text=LOG_PATH)

#funcao para carregar sequencias e adicioná-las ao menu drop
def load_sequences():
    global SEQ_LIST

    if not ROOT_PATH:
        return

    SEQ_LIST = [f for f in os.listdir(ROOT_PATH) if f.startswith("SEQ")]

    cmds.optionMenu("seqMenu", e=True, deleteAllItems=True)

    for seq in SEQ_LIST:
        cmds.menuItem(label=seq)

    load_shots()

#funcao para carregar shots com checkboxes
def load_shots(*args):
    global SHOT_CHECKBOXES

    SHOT_CHECKBOXES.clear()

    seq = cmds.optionMenu("seqMenu", q=True, value=True)
    seq_path = os.path.join(ROOT_PATH, seq)

    shots = [f for f in os.listdir(seq_path) if f.startswith("SH")]

    if cmds.columnLayout("shotColumn", exists=True):
        cmds.deleteUI("shotColumn")

    cmds.setParent("shotScroll")
    cmds.columnLayout("shotColumn", adjustableColumn=True)

    for shot in shots:
        cb = cmds.checkBox(label=shot, value=True)
        SHOT_CHECKBOXES[shot] = cb


# -------------------------------
# PROCESS
# -------------------------------

def process_shots(*args):

    if not LOG_PATH:
        cmds.warning("Selecione a pasta para salvar o LOG antes de processar.")
        return

    seq = cmds.optionMenu("seqMenu", q=True, value=True)

    processed = []
    ignored = []
    errors = []

    start_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    for shot, cb in SHOT_CHECKBOXES.items():

        if not cmds.checkBox(cb, q=True, value=True):
            continue

        lighting_path = os.path.join(
        ROOT_PATH,
        seq,
        shot,
        "LRC_VFX",
        "04_lighting",
        "02_tasks"
    )
        lighting_path = os.path.normpath(lighting_path).replace("\\", "/")

        if not os.path.exists(lighting_path):
            errors.append(f"Pasta não encontrada: {lighting_path}")
            continue

        # procura qualquer arquivo lighting_vXXX.ma
        files = os.listdir(lighting_path)
        lighting_files = [
            f for f in files
            if re.search(r"lighting(_v\d+)?\.ma$", f, re.IGNORECASE)
        ]

        if not lighting_files:
            errors.append(f"Nenhum lighting encontrado em: {lighting_path}")
            continue

        # pega o mais recente (última versão)
        lighting_files.sort()
        target_file = lighting_files[-1]

        full_path = os.path.join(lighting_path, target_file)

        print("\nProcessando:", full_path)

        try:
            cmds.file(full_path, open=True, force=True)

            # força ativar Render Setup
            cmds.optionVar(intValue=("renderSetupEnable", 1))

            # força Maya reconstruir o Render Setup interno
            import maya.app.renderSetup.model.renderSetup as renderSetup
            

            result = create_eye_render_setup()

            if result is False:
                ignored.append(target_file)
                continue
            cmds.refresh(force=True)
            # ---------------------------
            # SAVE COM NOMENCLATURA EYES
            # ---------------------------

            if "_EYES_lighting" in target_file:
                ignored.append(target_file)
                continue

            new_filename = re.sub(
            r"_lighting(_v\d+)?",
            r"_EYES_lighting\1",
            target_file
        )

            new_full_path = os.path.join(lighting_path, new_filename)

            if os.path.exists(new_full_path):
                ignored.append(new_filename)
                continue

            cmds.file(rename=new_full_path)
            cmds.file(save=True)

            processed.append(new_filename)

        except Exception as e:
            errors.append(f"Erro no shot {shot}: {str(e)}")

    # -------------------------------
    # SAVE LOG
    # -------------------------------

    log_name = f"EYE_BATCH_LOG_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
    log_path = os.path.join(LOG_PATH, log_name)

    with open(log_path, "w", encoding="utf-8") as log_file:

        log_file.write("EYE BATCH PROCESS\n")
        log_file.write(f"Data: {start_time}\n\n")

        log_file.write("PROCESSADOS:\n")
        for item in processed:
            log_file.write(f"✔ {item}\n")

        log_file.write("\nIGNORADOS:\n")
        for item in ignored:
            log_file.write(f"- {item}\n")

        log_file.write("\nERROS:\n")
        for item in errors:
            log_file.write(f"- {item}\n")

    print("\nProcesso finalizado.")
    print("Log salvo em:", log_path)


# -------------------------------
# UI BUILD
# -------------------------------

def build_ui():

    if cmds.window("eyeBatchWin", exists=True):
        cmds.deleteUI("eyeBatchWin")

    cmds.window(
        "eyeBatchWin",
        title="Render Eyes Batch ",
        sizeable=True,
        widthHeight=(500, 700)
    )

    main_col = cmds.columnLayout(adjustableColumn=True, rowSpacing=8)

    # -------------------------------------------------
    # HEADER
    # -------------------------------------------------
    cmds.separator(h=10, style="none")
    cmds.text(
        label="EYE RENDER SETUP BATCH",
        height=30,
        align="center",
        font="boldLabelFont"
    )
    cmds.separator(h=10)

    # -------------------------------------------------
    # ROOT SECTION
    # -------------------------------------------------
    cmds.frameLayout(label="Projeto", collapsable=False, marginHeight=8)

    cmds.columnLayout(adjustableColumn=True, rowSpacing=5)

    cmds.text(label="Pasta Base:")
    cmds.rowLayout(numberOfColumns=2, adjustableColumn=1)
    cmds.textField("rootField", editable=False, height=25)
    cmds.button(label="Selecionar", width=120, command=choose_root_folder)
    cmds.setParent("..")

    cmds.separator(h=8)

    cmds.text(label="Pasta do Log:")
    cmds.rowLayout(numberOfColumns=2, adjustableColumn=1)
    cmds.textField("logField", editable=False, height=25)
    cmds.button(label="Selecionar", width=120, command=choose_log_folder)
    cmds.setParent("..")

    cmds.setParent("..")
    cmds.setParent("..")

    # -------------------------------------------------
    # SEQUENCE SECTION
    # -------------------------------------------------
    cmds.frameLayout(label="Sequência", collapsable=False, marginHeight=8)

    cmds.columnLayout(adjustableColumn=True, rowSpacing=5)

    cmds.optionMenu("seqMenu", changeCommand=load_shots, height=30)

    cmds.setParent("..")
    cmds.setParent("..")

    # -------------------------------------------------
    # SHOTS SECTION
    # -------------------------------------------------
    cmds.frameLayout(label="Shots", collapsable=False, marginHeight=8)

    cmds.columnLayout(adjustableColumn=True)

    cmds.scrollLayout("shotScroll", height=250)

    cmds.setParent("..")
    cmds.setParent("..")

    # -------------------------------------------------
    # PROCESS SECTION
    # -------------------------------------------------
    cmds.separator(h=15)

    cmds.button(
        label="PROCESSAR SHOTS",
        height=50,
        backgroundColor=(0.2, 0.5, 0.2),
        command=process_shots
    )

    cmds.separator(h=10)

    # seta default automaticamente
    cmds.textField("rootField", e=True, text=ROOT_PATH)

    if os.path.exists(ROOT_PATH):
        load_sequences()

    cmds.showWindow("eyeBatchWin")


#render eyes execucao


def create_eye_render_setup():

    if not cmds.pluginInfo("mtoa", query=True, loaded=True):
        cmds.loadPlugin("mtoa", quiet=True)

    import maya.app.renderSetup.model.renderSetup as renderSetup
    rs = renderSetup.instance()

    # ---------------- VALIDA PERSONAGENS PRIMEIRO ----------------

    allowed_namespaces = []

    # Detecta namespaces permitidos
    namespaces = cmds.namespaceInfo(listOnlyNamespaces=True, recurse=True) or []

    allowed_chars = [
        "gaviazinha",
        "gaviaozinho",
        "pintinho_amarelinho"
    ]

    for ns in namespaces:
        for char in allowed_chars:
            if char in ns.lower():
                allowed_namespaces.append(ns)

    if not allowed_namespaces:
        print("Nenhum personagem permitido encontrado. Ignorando criação de EYE.")
        return False

    print("Namespaces permitidos:", allowed_namespaces)

    # ---------------- CRIA / CONFIGURA LAYER ----------------

    layer_name = "EYE"

    # procura layer existente
    eye_layer = None
    for layer in rs.getRenderLayers():
        if layer.name() == layer_name:
            eye_layer = layer
            break

    if not eye_layer:
        eye_layer = rs.createRenderLayer(layer_name)

    rs.switchToLayer(eye_layer)

    # controla renderable 
    for layer in rs.getRenderLayers():
        if layer.name() == "defaultRenderLayer":
            layer.setRenderable(False)

    eye_layer.setRenderable(True)

    # limpa collections
    for col in list(eye_layer.getCollections()):
        eye_layer.removeCollection(col)

    # cria collections
    matte_col = eye_layer.createCollection("MATTE")
    eye_col = eye_layer.createCollection("EYES")

    # ---------------- EYES (calculado primeiro para exclusão do MATTE) ----------------

    valid_eye = []

    allowed_geo = [
        "eyebrows_geo_grp",
        "eyelashes_geo_grp",
        "eyes_geo_grp"
    ]

    for ns in allowed_namespaces:
        for geo in allowed_geo:
            search = f"{ns}:{geo}"
            found = cmds.ls(search, long=True) or []
            valid_eye.extend(found)

    valid_eye = list(set(valid_eye))

    # Monta conjunto de shapes e descendants do EYES para exclusão no MATTE
    eyes_exclusion = set(valid_eye)
    for eye_obj in valid_eye:
        descendants = cmds.listRelatives(eye_obj, allDescendents=True, fullPath=True) or []
        eyes_exclusion.update(descendants)

    # ---------------- MATTE (3 regras) ----------------

    # Palavras-chave buscadas DENTRO dos namespaces dos personagens
    matte_keywords = ["body_geo", "mouth_geo", "hair_geo", "props_anim", "environments_anim"]

    # Namespaces dos 3 personagens (para exclusão nas regras 1 e 2)
    char_namespaces_lower = {"gaviazinha", "gaviaozinho", "pintinho_amarelinho"}

    valid_matte = []
    seen_transforms = set()

    def add_transform(obj):
        """Adiciona transform a valid_matte evitando duplicatas."""
        if obj and obj not in seen_transforms:
            seen_transforms.add(obj)
            valid_matte.append(obj)

    # ------------------------------------------------------------------
    # REGRA 1 — Grupo 'static' (se existir)
    # ------------------------------------------------------------------
    for s in cmds.ls("static", long=True) or []:
        add_transform(s)

    # ------------------------------------------------------------------
    # REGRA 2 — Top-level assemblies com namespace FORA dos 3 personagens
    # ------------------------------------------------------------------
    # cmds.ls(assemblies=True) retorna apenas os nós raiz do DAG (nível mundo)
    for node in cmds.ls(assemblies=True, long=True) or []:
        short = node.split("|")[-1]

        # só interessa nós que tenham namespace
        if ":" not in short:
            continue

        ns_root = short.split(":")[0].lower()

        # verifica se o namespace pertence a algum personagem permitido
        is_char = any(char in ns_root for char in char_namespaces_lower)
        if is_char:
            continue

        # namespace externo → adiciona o assembly inteiro
        if node not in eyes_exclusion:
            add_transform(node)

    # ------------------------------------------------------------------
    # REGRA 3 — Dentro dos 3 personagens, busca por keyword no nome
    # ------------------------------------------------------------------
    for ns in allowed_namespaces:
        for keyword in matte_keywords:
            # busca exata (ex.: gaviazinha_01:body_geo)
            for found in cmds.ls(f"{ns}:{keyword}", long=True) or []:
                if found not in eyes_exclusion:
                    add_transform(found)

            # busca com wildcard (ex.: gaviazinha_01:*body_geo*)
            for found in cmds.ls(f"{ns}:*{keyword}*", long=True) or []:
                obj_type = cmds.objectType(found)
                if obj_type == "transform" and found not in eyes_exclusion:
                    add_transform(found)

    if valid_matte:
        sel = matte_col.getSelector()
        sel.setFilterType(1)
        sel.staticSelection.set(valid_matte)

    # ativa aiMatte por shape

    existing_overrides = matte_col.getOverrides()

    for obj in valid_matte:

        shapes = cmds.listRelatives(obj, shapes=True, fullPath=True) or []

        for shape in shapes:

            # ignora intermediate shape
            if cmds.getAttr(shape + ".intermediateObject"):
                continue

            if not cmds.attributeQuery("aiMatte", node=shape, exists=True):
                continue

            # verifica se já existe override para esse shape
            already_exists = False
            for ov in existing_overrides:
                if ov.name().startswith(shape.split("|")[-1]):
                    already_exists = True
                    break

            if already_exists:
                continue

            ov = matte_col.createAbsoluteOverride(shape, "aiMatte")
            ov.setAttrValue(True)

    # ---------------- EYES (atribuição ao collection) ----------------

    if valid_eye:
        sel = eye_col.getSelector()
        sel.setFilterType(1)
        sel.staticSelection.set(valid_eye)

    print("MATTE aplicado em:", len(valid_matte), "transforms")
    print("EYE aplicado apenas em:", valid_eye)

    return True 

# Run UI
build_ui()