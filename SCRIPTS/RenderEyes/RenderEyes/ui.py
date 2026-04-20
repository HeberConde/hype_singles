import maya.cmds as cmds
from PySide2 import QtWidgets
import maya.OpenMayaUI as omui
from shiboken2 import wrapInstance

from .core import build_setup
from .version import VERSION

WINDOW_NAME = "RenderEyesUI"

def maya_main_window():
    ptr = omui.MQtUtil.mainWindow()
    return wrapInstance(int(ptr), QtWidgets.QWidget)

class RenderEyesUI(QtWidgets.QDialog):

    @classmethod
    def show_ui(cls):
        if cmds.window(WINDOW_NAME, exists=True):
            cmds.deleteUI(WINDOW_NAME)
        ui = cls(parent=maya_main_window())
        ui.show()

    def __init__(self, parent=None):
        super(RenderEyesUI, self).__init__(parent)

        self.setWindowTitle("Render Eyes v{}".format(VERSION))
        self.setMinimumWidth(300)

        layout = QtWidgets.QVBoxLayout(self)

        # Main Button
        build_btn = QtWidgets.QPushButton("CREATE RENDER EYES SETUP")
        build_btn.setMinimumHeight(40)
        build_btn.clicked.connect(build_setup)

        layout.addWidget(build_btn)

        # Utilities
        util_group = QtWidgets.QGroupBox("Utilities")
        util_layout = QtWidgets.QVBoxLayout()

        shelf_btn = QtWidgets.QPushButton("Install Shelf Button")
        shelf_btn.clicked.connect(self.install_shelf)

        util_layout.addWidget(shelf_btn)
        util_group.setLayout(util_layout)

        layout.addWidget(util_group)

    def install_shelf(self):
        current_shelf = cmds.tabLayout("ShelfLayout", query=True, selectTab=True)
        cmds.shelfButton(
            command='import RenderEyes; RenderEyes.run()',
            annotation="Render Eyes Tool",
            label="RenderEyes",
            parent=current_shelf,
            sourceType="python"
        )
        cmds.warning("Shelf button criado.")