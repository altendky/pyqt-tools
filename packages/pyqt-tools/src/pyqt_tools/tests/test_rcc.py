import importlib.util
import os
import pathlib
import subprocess
import sys
import sysconfig

import pytest

from .. import _import_it, major, rcc

# The generated code is checked by loading it when PyQt is installed.
if importlib.util.find_spec(f"PyQt{major}") is None:
    QtCore = None
else:
    QtCore = _import_it("PyQt", "QtCore")

needs_pyqt = pytest.mark.skipif(QtCore is None, reason=f"PyQt{major} is not installed")

scripts_path = pathlib.Path(sysconfig.get_path("scripts"))

# Text that looks like the import, inside a resource, should be left alone.
resource_contents = "from PySide6 import QtCore\n" * 1000


@pytest.fixture(
    name="executable_cmd",
    params=[
        [os.fspath(scripts_path.joinpath(f"pyqt{major}-tools"))],
        [os.fspath(scripts_path.joinpath(f"pyqt{major}-toolsw"))],
        [sys.executable, "-m", f"pyqt{major}_tools"],
    ],
    ids=lambda cmd: pathlib.Path(cmd[0]).name,
)
def executable_cmd_fixture(request):
    return request.param


@pytest.fixture(name="qrc_path")
def qrc_path_fixture(tmp_path):
    tmp_path.joinpath("text.txt").write_bytes(resource_contents.encode())
    path = tmp_path.joinpath("resources.qrc")
    path.write_text(
        '<!DOCTYPE RCC><RCC version="1.0">\n'
        '<qresource prefix="/rcc_test"><file>text.txt</file></qresource>\n'
        "</RCC>\n"
    )
    return path


def run_rcc(executable_cmd, *arguments, cwd):
    return subprocess.run(
        [*executable_cmd, "rcc", *arguments],
        check=True,
        cwd=cwd,
        capture_output=True,
        timeout=40,
    ).stdout


def load_resources(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    resource = QtCore.QFile(":/rcc_test/text.txt")
    assert resource.open(QtCore.QIODevice.OpenModeFlag.ReadOnly)
    try:
        return bytes(resource.readAll()).decode()
    finally:
        resource.close()
        module.qCleanupResources()


def test_pyqt_code_changes_pyside_imports():
    code = (
        "# from PySide6 import QtCore\n"
        "from PySide6 import QtCore\n"
        "from PySide2.QtCore import qRegisterResourceData\n"
        "import os; from PySide6 import QtGui\n"
        "from PySideX import QtCore\n"
        'data = b"from PySide6 import QtCore\\n"\n'
    )

    assert rcc.pyqt_code(code) == (
        "# from PySide6 import QtCore\n"
        f"from PyQt{major} import QtCore\n"
        f"from PyQt{major}.QtCore import qRegisterResourceData\n"
        f"import os; from PyQt{major} import QtGui\n"
        "from PySideX import QtCore\n"
        'data = b"from PySide6 import QtCore\\n"\n'
    )


@pytest.mark.parametrize(
    argnames=["arguments", "expected"],
    argvalues=[
        [["x.qrc"], None],
        [["-o", "a.py", "x.qrc"], "a.py"],
        [["--output", "a.py", "x.qrc"], "a.py"],
        [["--output=a.py", "x.qrc"], "a.py"],
        [["-o", "a.py", "-o", "b.py"], "b.py"],
        [["--", "-o", "a.py"], None],
    ],
)
def test_option_value(arguments, expected):
    assert rcc.option_value(arguments, rcc.output_options) == expected


@needs_pyqt
def test_rcc_writes_pyqt_code(executable_cmd, qrc_path):
    output_path = qrc_path.with_name("resources_rc.py")

    run_rcc(executable_cmd, qrc_path.name, "-o", output_path.name, cwd=qrc_path.parent)

    code = output_path.read_text()
    assert f"from PyQt{major} import QtCore" in code
    assert "from PySide" not in code.partition("qt_resource_data")[0]
    assert load_resources(output_path) == resource_contents


def test_rcc_prints_pyqt_code(qrc_path):
    executable_cmd = [os.fspath(scripts_path.joinpath(f"pyqt{major}-tools"))]

    output = run_rcc(executable_cmd, qrc_path.name, cwd=qrc_path.parent)

    assert f"from PyQt{major} import QtCore".encode() in output


def test_rcc_passes_other_generators_through(qrc_path):
    executable_cmd = [os.fspath(scripts_path.joinpath(f"pyqt{major}-tools"))]

    output = run_rcc(executable_cmd, "-g", "cpp", qrc_path.name, cwd=qrc_path.parent)

    assert b"qt_resource_data[]" in output
