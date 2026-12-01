import pathlib


# TODO: CAMPid 0970432108721340872130742130870874321
def import_it(*segments):
    import importlib
    import importlib.metadata

    major = int(importlib.metadata.version(__name__).partition(".")[0])

    m = {
        "pyqt_tools": f"pyqt{major}_tools",
        "pyqt_plugins": f"pyqt{major}_plugins",
        "qt_tools": f"qt{major}_tools",
        "qt_applications": f"qt{major}_applications",
    }

    majored = [m[segments[0]], *segments[1:]]
    return importlib.import_module(".".join(majored))


qt_applications = import_it("qt_applications")
import_it("qt_applications", "_applications")


from ._version import __version__ as __version__  # noqa: E402

_root = pathlib.Path(__file__).absolute().parent
_qt = _root.joinpath("Qt")
_bin = _qt.joinpath("bin")
_plugins = _root.joinpath("Qt", "plugins")

# For Qt 6.8 and later, Designer looks for uic in the directory this names
# before Qt's own.  See the qt.conf written by _build.py.
_library_executables_variable = "QT_APPLICATIONS_LIBRARY_EXECUTABLES"


def _application_names():
    return [*qt_applications._applications.application_paths.keys()]


def _application_path(name):
    # Relative to the Qt directory, as some are in libexec rather than bin.
    return _qt.joinpath(qt_applications._applications.application_paths[name])
