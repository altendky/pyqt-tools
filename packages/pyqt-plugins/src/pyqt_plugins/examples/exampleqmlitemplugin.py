import sys

sys.stderr.write("exampleqmlitemplugin.py debug: : just imported sys\n")
sys.stderr.flush()
import os  # noqa: E402
import traceback  # noqa: E402

sys.stderr.write("exampleqmlitemplugin.py debug: : just imported traceback\n")
sys.stderr.flush()

# TODO: CAMPid 0970432108721340872130742130870874321
import importlib  # noqa: E402

major = None


def import_it(*segments):
    global major

    options = [5, 6] if major is None else [major]

    error = None
    for major in options:
        # TODO: this is not great but the plugin gets imported directly rather
        #       than as part of the module so...  could add some code here on
        #       build or something.  but yeah, all kind of a mess.  require an
        #       env var be set, etc.
        try:
            m = {
                "pyqt_tools": f"pyqt{major}_tools",
                "pyqt_plugins": f"pyqt{major}_plugins",
                "qt_tools": f"qt{major}_tools",
                "qt_applications": f"qt{major}_applications",
                "PyQt": f"PyQt{major}",
            }

            majored = [m[segments[0]], *segments[1:]]
            return importlib.import_module(".".join(majored))
        except ModuleNotFoundError as e:
            if error is None:
                error = e
                continue
            else:
                raise e from error


QtQml = import_it("PyQt", "QtQml")
sys.stderr.write("exampleqmlitemplugin.py debug: : just imported QtQml\n")
sys.stderr.flush()

pyqt_plugins = import_it("pyqt_plugins")
import_it("pyqt_plugins", "examples", "exampleqmlitem")
sys.stderr.write(
    f"exampleqmlitemplugin.py debug: : just imported pyqt{major}_plugins.examples.exampleqmlitem\n"
)
sys.stderr.flush()


class ExampleQmlItemPlugin(QtQml.QQmlExtensionPlugin):
    def registerTypes(self, uri):
        sys.stderr.write(
            f"exampleqmlitemplugin.py debug: ExampleQmlItemPlugin.registerTypes(): uri - {uri!r}\n"
        )
        sys.stderr.flush()
        try:
            QtQml.qmlRegisterType(
                pyqt_plugins.examples.exampleqmlitem.ExampleQmlItem,
                "examples",
                1,
                0,
                "ExampleQmlItem",
            )
        except Exception as e:
            sys.stderr.write(
                f"exampleqmlitemplugin.py debug: ExampleQmlItemPlugin.registerTypes(): exception - {e!r}\n"
            )
            sys.stderr.flush()
            traceback.print_exc(file=sys.stderr)
            sys.stderr.flush()
            raise

        sys.stderr.write(
            "exampleqmlitemplugin.py debug: ExampleQmlItemPlugin.registerTypes(): about to return None\n"
        )
        sys.stderr.flush()
        return None

    def initializeEngine(self, engine, uri):
        sys.stderr.write(
            f"exampleqmlitemplugin.py debug: ExampleQmlItemPlugin.initializeEngine(): engine - {engine!r}, uri - {uri!r}\n"
        )
        sys.stderr.flush()

        exampleqmlitem = pyqt_plugins.examples.exampleqmlitem
        path = os.environ.get(exampleqmlitem.engine_test_path_env_var)
        if path is not None and isinstance(engine, QtQml.QQmlEngine):
            with open(path, "ab") as f:
                f.write(exampleqmlitem.engine_test_file_contents)


sys.stderr.write("exampleqmlitemplugin.py debug: : import complete\n")
sys.stderr.flush()
