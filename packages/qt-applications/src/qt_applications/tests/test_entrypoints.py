import importlib
import importlib.metadata
import os
import subprocess
import sys
import sysconfig

import pytest

major = int(importlib.metadata.version(__name__.partition(".")[0]).partition(".")[0])
qt_version = tuple(
    int(segment)
    for segment in importlib.metadata.version(__name__.partition(".")[0]).split(".")[:3]
)


m = {
    "pyqt_tools": f"pyqt{major}_tools",
    "pyqt_plugins": f"pyqt{major}_plugins",
    "qt_tools": f"qt{major}_tools",
    "qt_applications": f"qt{major}_applications",
}


def import_it(*segments):
    majored = [m[segments[0]], *segments[1:]]
    return importlib.import_module(".".join(majored))


qt_applications = import_it("qt_applications")


fspath = getattr(os, "fspath", str)


def add_to_env_var_path_list(environment, name, before, after):
    return {name: os.pathsep.join((*before, environment.get(name, ""), *after))}


def create_environment(reference):
    environment = dict(reference)

    if sys.platform in ["linux", "darwin"]:
        if sys.platform == "linux":
            variable = "LD_LIBRARY_PATH"
        else:
            variable = "DYLD_LIBRARY_PATH"
        environment.update(
            add_to_env_var_path_list(
                environment=environment,
                name=variable,
                before=[""],
                after=[sysconfig.get_config_var("LIBDIR")],
            )
        )
    if sys.platform == "win32":
        environment.update(
            add_to_env_var_path_list(
                environment=environment,
                name="PATH",
                before=[""],
                after=[sysconfig.get_path("scripts")],
            )
        )

    return environment


def test_designer():
    path = fspath(qt_applications._application_path("designer"))
    if path.endswith(".app"):
        cmd = ["open", path]

        subprocess.run(
            cmd,
            check=True,
            env={**create_environment(os.environ), "QT_DEBUG_PLUGINS": "1"},
            timeout=10,
        )
    else:
        cmd = [path]

        with pytest.raises(subprocess.TimeoutExpired):
            subprocess.run(
                cmd,
                check=True,
                env={**create_environment(os.environ), "QT_DEBUG_PLUGINS": "1"},
                timeout=10,
            )


def test_qmlscene():
    with pytest.raises(subprocess.TimeoutExpired):
        subprocess.run(
            [
                fspath(qt_applications._application_path("qmlscene")),
            ],
            check=True,
            env={**create_environment(os.environ), "QT_DEBUG_PLUGINS": "1"},
            timeout=10,
        )


# Designer runs uic for its View Code menu items.  Qt 6 installs these in
# libexec on Linux and macOS, and in bin on Windows.
@pytest.mark.parametrize("name", ["moc", "rcc", "uic"])
def test_build_tool_runs(name):
    # Capture the output, as on Windows without a console Qt otherwise shows
    # --version in a message box and waits.
    completed_process = subprocess.run(
        [fspath(qt_applications._application_path(name)), "--version"],
        check=True,
        env=create_environment(os.environ),
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert name in completed_process.stdout


@pytest.mark.skipif(qt_version < (6, 8), reason="qt.conf placeholders need Qt 6.8")
def test_qt_conf_names_library_executables_variable():
    if sys.platform == "darwin":
        path = qt_applications._application_path("designer").joinpath(
            "Contents", "Resources", "qt.conf"
        )
    else:
        path = qt_applications._bin.joinpath("qt.conf")

    variable = qt_applications._library_executables_variable
    assert f"LibraryExecutables = $({variable})" in path.read_text(encoding="utf-8")


# TODO: hangs on GHA
# def test_language():
#     completed_process = subprocess.run(
#         [
#             fspath(qt_applications._application_path('qtdiag')),
#         ],
#         check=True,
#         env={**os.environ, 'LANGUAGE': 'de_DE'},
#         stdout=subprocess.PIPE,
#         timeout=30,
#     )
#
#     assert b'de_DE' in completed_process.stdout
