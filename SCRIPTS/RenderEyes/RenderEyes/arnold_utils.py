import maya.cmds as cmds

def ensure_arnold_loaded():
    if not cmds.pluginInfo("mtoa", query=True, loaded=True):
        try:
            cmds.loadPlugin("mtoa")
            return True
        except:
            cmds.warning("Arnold (mtoa) não encontrado.")
            return False
    return True


def apply_matte_override(objects):
    for obj in objects:
        shapes = cmds.listRelatives(obj, shapes=True, fullPath=True) or []
        for shape in shapes:
            if cmds.attributeQuery("aiMatte", node=shape, exists=True):
                cmds.setAttr(shape + ".aiMatte", 1)
            if cmds.attributeQuery("aiOpaque", node=shape, exists=True):
                cmds.setAttr(shape + ".aiOpaque", 0)
            if cmds.attributeQuery("primaryVisibility", node=shape, exists=True):
                cmds.setAttr(shape + ".primaryVisibility", 0)