from . import import_it, major

QtWidgets = import_it("PyQt", "QtWidgets")


class ExampleButton(QtWidgets.QPushButton):
    def __init__(self, parent):
        super().__init__(parent)

        self.setText(f"pyqt{major}-tools Example Button")
