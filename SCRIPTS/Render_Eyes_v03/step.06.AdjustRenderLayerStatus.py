import maya.cmds as cmds
import maya.app.renderSetup.model.renderSetup as renderSetup

def set_eye_only_renderable_including_base_layer():
    rs = renderSetup.instance()

    # --- encontra o layer EYES ---
    eye_layer = None
    for l in (rs.getRenderLayers() or []):
        if l.name() == "EYES":
            eye_layer = l
            break

    if not eye_layer:
        cmds.warning('Render Layer "EYES" nao existe no Render Setup.')
        return

    # --- garante ativo ---
    try:
        rs.switchToLayer(eye_layer)
    except Exception as e:
        cmds.warning("Nao consegui trocar para o layer EYES via Render Setup: {}".format(e))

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

    # --- liga SOMENTE EYES ---
    try:
        eye_layer.setRenderable(True)
    except Exception as e:
        cmds.warning("Nao consegui setar EYES renderable=True: {}".format(e))

    # opcional: reforça que o current layer ficou EYES
    try:
        rs.switchToLayer(eye_layer)
    except Exception:
        pass

    print('OK: EYES ativo e renderable. Base/default e todos os outros layers foram setados como nao-renderable.')

# Executar
set_eye_only_renderable_including_base_layer()