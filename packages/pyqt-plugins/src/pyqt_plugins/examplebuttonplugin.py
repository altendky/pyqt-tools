# TODO: CAMPid 0970432108721340872130742130870874321
import importlib
import importlib.metadata

major = int(importlib.metadata.version(__name__.partition(".")[0]).partition(".")[0])


def import_it(*segments):
    m = {
        "pyqt_tools": f"pyqt{major}_tools",
        "pyqt_plugins": f"pyqt{major}_plugins",
        "qt_tools": f"qt{major}_tools",
        "qt_applications": f"qt{major}_applications",
        "PyQt": f"PyQt{major}",
    }

    majored = [m[segments[0]], *segments[1:]]
    return importlib.import_module(".".join(majored))


QtGui = import_it("PyQt", "QtGui")
QtDesigner = import_it("PyQt", "QtDesigner")
pyqt_plugins = import_it("pyqt_plugins")
import_it("pyqt_plugins", "examplebutton")


class ExampleButtonPlugin(QtDesigner.QPyDesignerCustomWidgetPlugin):
    # https://wiki.python.org/moin/PyQt/Using_Python_Custom_Widgets_in_Qt_Designer

    def __init__(self, parent=None):
        super().__init__(parent=parent)

        self.initialized = False

    def initialize(self, core):
        if self.initialized:
            return

        self.initialized = True

    def isInitialized(self):
        return self.initialized

    def createWidget(self, parent):
        return pyqt_plugins.examplebutton.ExampleButton(parent)

    def name(self):
        return pyqt_plugins.examplebutton.ExampleButton.__name__

    def group(self):
        return f"pyqt{major}-tools"

    def icon(self):
        return QtGui.QIcon()

    def toolTip(self):
        return f"pyqt{major}-tools Example Button Tool Tip"

    def whatsThis(self):
        return f"pyqt{major}-tools Example Button What's this"

    def isContainer(self):
        return False

    def includeFile(self):
        return f"pyqt{major}_plugins.examplebutton"
