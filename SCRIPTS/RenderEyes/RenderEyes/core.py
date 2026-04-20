import maya.cmds as cmds
import maya.app.renderSetup.model.renderSetup as renderSetup
from .arnold_utils import apply_matte_override
from .aov_utils import create_eye_aovs

LAYER_NAME = "RenderEyes_Layer"

def get_render_groups():
    return [g for g in cmds.ls(type="transform") if g.endswith("Render_Grp")]

def find_children_with_suffix(parent, suffixes):
    result = []
    children = cmds.listRelatives(parent, ad=True, type="transform") or []
    for child in children:
        if any(child.endswith(s) for s in suffixes):
            result.append(child)
    return result

def build_setup():

    rs = renderSetup.instance()

    # create layer if not exists
    layer = None
    for l in rs.getRenderLayers():
        if l.name() == LAYER_NAME:
            layer = l
            break

    if not layer:
        layer = rs.createRenderLayer(LAYER_NAME)

    render_groups = get_render_groups()

    for grp in render_groups:

        char_collection = layer.createCollection(grp.replace("_Render_Grp",""))

        matte_col = char_collection.createCollection("Matte")
        eye_col = char_collection.createCollection("Eye")

        static_objs = find_children_with_suffix(grp, ["static"])
        eye_objs = find_children_with_suffix(grp, [
            "head_geo_grp",
            "mouth_geo_grp",
            "body_geo_grp",
            "hair_geo_grp",
            "eyebrows_geo_grp",
            "eyelashes_geo_grp",
            "eyes_geo_grp"
        ])

        for obj in static_objs:
            matte_col.getSelector().staticSelection.add(obj)

        for obj in eye_objs:
            eye_col.getSelector().staticSelection.add(obj)

        apply_matte_override(static_objs)

    create_eye_aovs()

    cmds.warning("Render Eyes setup concluído.")