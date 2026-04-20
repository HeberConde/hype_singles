import maya.cmds as cmds
from .arnold_utils import ensure_arnold_loaded

def create_eye_aovs():
    if not ensure_arnold_loaded():
        return

    if not cmds.objExists("aiAOV_Eyes"):
        aov = cmds.createNode("aiAOV", name="aiAOV_Eyes")
        cmds.setAttr(aov + ".name", "Eyes", type="string")

    if not cmds.objExists("aiAOV_EyeMask"):
        aov = cmds.createNode("aiAOV", name="aiAOV_EyeMask")
        cmds.setAttr(aov + ".name", "EyeMask", type="string")