import os
import pathlib
import subprocess
import sys
import sysconfig

import pytest

fspath = getattr(os, "fspath", str)

scripts_path = pathlib.Path(sysconfig.get_path("scripts"))


# TODO: CAMPid 0970432108721340872130742130870874321
import importlib  # noqa: E402
import importlib.metadata  # noqa: E402

major = int(importlib.metadata.version(__name__.partition(".")[0]).partition(".")[0])


def import_it(*segments):

    m = {
        "pyqt_tools": f"pyqt{major}_tools",
        "pyqt_plugins": f"pyqt{major}_plugins",
        "qt_tools": f"qt{major}_tools",
        "qt_applications": f"qt{major}_applications",
    }

    majored = [m[segments[0]], *segments[1:]]
    return importlib.import_module(".".join(majored))


qt_tools = import_it("qt_tools")


def test_environment_without_empty_entries():
    # An empty entry would search the current directory.
    environment = qt_tools.create_environment(reference={})

    for name in ["LD_LIBRARY_PATH", "PATH"]:
        if name in environment:
            assert "" not in environment[name].split(os.pathsep)


def test_designer():
    environment = qt_tools.create_environment()

    with pytest.raises(subprocess.TimeoutExpired):
        subprocess.run(
            [
                fspath(scripts_path.joinpath(f"qt{major}-tools")),
                "designer",
            ],
            check=True,
            env={**environment, "QT_DEBUG_PLUGINS": "1"},
            timeout=10,
        )


@pytest.mark.skipif(sys.platform != "linux", reason="LD_LIBRARY_PATH is for Linux")
def test_designer_with_other_qt_in_library_path(tmp_path):
    # LD_LIBRARY_PATH is searched before Designer's RUNPATH.  An unloadable Qt
    # there stops Designer unless the bundled Qt is searched first.
    tmp_path.joinpath(f"libQt{major}Core.so.{major}").touch()

    with pytest.raises(subprocess.TimeoutExpired):
        subprocess.run(
            [
                fspath(scripts_path.joinpath(f"qt{major}-tools")),
                "designer",
            ],
            check=True,
            env={
                **qt_tools.create_environment(),
                "LD_LIBRARY_PATH": fspath(tmp_path),
                "QT_DEBUG_PLUGINS": "1",
            },
            timeout=10,
        )


def test_qmlscene():
    environment = qt_tools.create_environment()

    with pytest.raises(subprocess.TimeoutExpired):
        subprocess.run(
            [
                fspath(scripts_path.joinpath(f"qt{major}-tools")),
                "qmlscene",
            ],
            check=True,
            env={**environment, "QT_DEBUG_PLUGINS": "1"},
            timeout=10,
        )


# TODO: hangs on GHA
# def test_language():
#     completed_process = subprocess.run(
#         [
#             fspath(scripts_path.joinpath('qt5-tools')),
#             'qtdiag',
#         ],
#         check=True,
#         env={**os.environ, 'LANGUAGE': 'de_DE'},
#         stdout=subprocess.PIPE,
#         timeout=30,
#     )
#
#     assert b'de_DE' in completed_process.stdout
