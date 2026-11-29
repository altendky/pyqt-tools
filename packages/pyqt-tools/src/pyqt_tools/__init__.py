# TODO: CAMPid 0970432108721340872130742130870874321
import importlib.metadata

from ._version import __version__ as __version__

string_version = importlib.metadata.version(__name__.partition(".")[0])
version = tuple(int(segment) for segment in string_version.split(".")[:3])
major = version[0]


def _import_it(*segments):
    import importlib

    m = {
        "pyqt_tools": f"pyqt{major}_tools",
        "pyqt_plugins": f"pyqt{major}_plugins",
        "qt_tools": f"qt{major}_tools",
        "qt_applications": f"qt{major}_applications",
        "PyQt": f"PyQt{major}",
    }

    majored = [m[segments[0]], *segments[1:]]
    return importlib.import_module(".".join(majored))
