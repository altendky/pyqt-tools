"""A uic for Designer that generates PyQt code.

Designer runs uic with ``-g python`` for its View Python Code menu item, and
Qt's uic answers with PySide code.  This runs PyQt's pyuic for that, and passes
anything else on to Qt's uic.
"""

import importlib.util
import os
import subprocess
import sys

from . import _import_it, major

qt_tools = _import_it("qt_tools")

maybe_extension = {
    "linux": lambda name: name,
    "win32": lambda name: f"{name}.exe",
    "darwin": lambda name: name,
}[sys.platform]

# installuic keeps Qt's own uic under this name when it puts this in its place.
qt_uic_name = "qt-uic"

# Set when passing arguments on to Qt's uic, to catch it being this again.
forwarded_variable = "PYQT_TOOLS_UIC_FORWARDED"


def qt_uic_path():
    kept = qt_tools.bin_path().joinpath(maybe_extension(qt_uic_name))
    if kept.exists():
        return kept

    return qt_tools.application_path("uic")


def is_qt_uic(path):
    """Whether the program at path is Qt's uic, rather than this or pyuic."""
    try:
        completed_process = subprocess.run(
            [os.fspath(path), "--version"],
            env={**qt_tools.create_environment(os.environ), forwarded_variable: "1"},
            # Capture the output, as on Windows without a console Qt otherwise
            # shows --version in a message box and waits.
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return False

    output = completed_process.stdout
    return completed_process.returncode == 0 and output.startswith("uic ")


def without_python_generator(arguments):
    """Return the arguments without ``-g python``, or None if it isn't there."""
    for index, argument in enumerate(arguments):
        following = arguments[index + 1 : index + 2]
        if argument in {"-g", "--generator"} and following == ["python"]:
            return [*arguments[:index], *arguments[index + 2 :]]

        if argument == "--generator=python":
            return [*arguments[:index], *arguments[index + 1 :]]

    return None


def main():
    arguments = sys.argv[1:]
    pyuic_arguments = without_python_generator(arguments)

    if pyuic_arguments is None:
        if os.environ.get(forwarded_variable) is not None:
            sys.exit(f"pyqt{major}-tools: Qt's uic could not be found")

        sys.exit(
            subprocess.call(
                [os.fspath(qt_uic_path()), *arguments],
                env={**os.environ, forwarded_variable: "1"},
            )
        )

    if importlib.util.find_spec(f"PyQt{major}") is None:
        sys.exit(
            f"pyqt{major}-tools: PyQt{major} is needed for Python code.  Install it"
            f' with: pip install "pyqt{major}-tools[pyqt]"'
        )

    pyuic = _import_it("PyQt", "uic", "pyuic")
    sys.argv = [f"pyuic{major}", *pyuic_arguments]
    sys.exit(pyuic.main())
