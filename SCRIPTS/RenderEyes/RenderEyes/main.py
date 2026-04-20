from .ui import RenderEyesUI
from .version import VERSION

def run():
    try:
        RenderEyesUI.show_ui()
    except Exception as e:
        import maya.cmds as cmds
        cmds.warning("Render Eyes {} failed: {}".format(VERSION, e))