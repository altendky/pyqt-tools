import importlib
import importlib.metadata
import os
import re
import shutil
import subprocess
import sys
import sysconfig
import time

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


@pytest.fixture
def wayland_environment(tmp_path):
    # A headless Wayland compositor, with the environment for connecting to it.
    weston = shutil.which("weston")
    if weston is None:
        message = "Weston is needed to test on Wayland"
        if os.environ.get("CI"):
            pytest.fail(message)
        pytest.skip(message)

    runtime_directory = tmp_path / "runtime"
    runtime_directory.mkdir(mode=0o700)
    environment = {
        "XDG_RUNTIME_DIR": fspath(runtime_directory),
        "WAYLAND_DISPLAY": "qt-applications-test",
    }
    process = subprocess.Popen(
        [
            weston,
            "--backend=headless-backend.so",
            f"--socket={environment['WAYLAND_DISPLAY']}",
            "--idle-time=0",
        ],
        env={**os.environ, **environment},
    )
    try:
        deadline = time.monotonic() + 30
        while not runtime_directory.joinpath(environment["WAYLAND_DISPLAY"]).exists():
            assert process.poll() is None, f"Weston exited with {process.returncode}"
            assert time.monotonic() < deadline, "Weston didn't start"
            time.sleep(0.1)

        yield environment
    finally:
        process.terminate()
        process.wait(timeout=10)


def application_command(name):
    path = qt_applications._application_path(name)
    if path.suffix == ".app":
        # Run the executable itself, rather than with open, to get its output.
        path = path / "Contents" / "MacOS" / path.stem

    return [fspath(path)]


def designer_command():
    return application_command("designer")


def run_until(command, environment, output_path, finished, timeout=30):
    # Run an application until its standard error output satisfies finished,
    # and return the output.
    with output_path.open("w") as output_file:
        process = subprocess.Popen(command, env=environment, stderr=output_file)
    try:
        deadline = time.monotonic() + timeout
        while True:
            output = output_path.read_text(errors="replace")
            if (
                finished(output)
                or process.poll() is not None
                or time.monotonic() > deadline
            ):
                return output
            time.sleep(0.5)
    finally:
        process.kill()
        process.wait()


@pytest.mark.skipif(sys.platform != "linux", reason="Wayland is only on Linux")
def test_designer_wayland(tmp_path, wayland_environment):
    # Without a window Designer still runs, so look for it asking the
    # compositor for one, in the protocol messages from WAYLAND_DEBUG.
    def has_window(output):
        return ".get_toplevel(" in output

    output = run_until(
        command=designer_command(),
        environment={
            **create_environment(os.environ),
            **wayland_environment,
            "QT_QPA_PLATFORM": "wayland",
            "WAYLAND_DEBUG": "client",
        },
        output_path=tmp_path / "stderr.txt",
        finished=has_window,
    )

    qt_messages = "\n".join(
        line for line in output.splitlines() if not line.startswith("[")
    )
    assert has_window(output), qt_messages


# Plugins Designer should find at startup, by directory, with keys from their
# metadata.  An empty set accepts any keys.
expected_designer_plugins = {
    "iconengines": {"svg"},
    "imageformats": {"gif", "jpeg", "svg", "tiff", "webp"},
}
if sys.platform == "linux":
    expected_designer_plugins.update(
        {
            "platforminputcontexts": {"compose", "ibus"},
            "xcbglintegrations": {"xcb_egl", "xcb_glx"},
        }
    )
elif sys.platform == "darwin":
    expected_designer_plugins["styles"] = set()


def found_plugins(output):
    # The keys of the plugins Qt found, by directory, from QT_DEBUG_PLUGINS.
    plugins = {}
    directory = None
    for line in output.splitlines():
        match = re.search(r'checking directory path "(.*)"', line)
        if match is not None:
            directory = match.group(1).replace("\\", "/").rpartition("/")[2]
        elif "Got keys from plugin meta data" in line and directory is not None:
            plugins.setdefault(directory, set()).update(re.findall(r'"([^"]*)"', line))

    return plugins


def loaded_quick_widget_plugin(output):
    return any(
        "loaded library" in line and "qquickwidget" in line
        for line in output.splitlines()
    )


def test_designer_plugins(tmp_path):
    def found_expected(output):
        plugins = found_plugins(output)
        return loaded_quick_widget_plugin(output) and all(
            directory in plugins and keys <= plugins[directory]
            for directory, keys in expected_designer_plugins.items()
        )

    output = run_until(
        command=designer_command(),
        environment={
            **create_environment(os.environ),
            "QT_DEBUG_PLUGINS": "1",
            "QT_FORCE_STDERR_LOGGING": "1",
        },
        output_path=tmp_path / "stderr.txt",
        finished=found_expected,
    )

    plugins = found_plugins(output)
    assert loaded_quick_widget_plugin(output), output
    for directory, keys in expected_designer_plugins.items():
        assert keys <= plugins.get(directory, set()), (directory, plugins)
        assert plugins.get(directory), (directory, plugins)


@pytest.mark.skipif(
    sys.platform != "linux", reason="The OpenGL integrations are for X11 on Linux"
)
def test_opengl():
    completed_process = subprocess.run(
        [fspath(qt_applications._application_path("qtdiag"))],
        check=True,
        env=create_environment(os.environ),
        capture_output=True,
        text=True,
        timeout=60,
    )

    output = completed_process.stdout + completed_process.stderr
    capabilities = [
        line
        for line in output.splitlines()
        if line.startswith("Platform capabilities:")
    ]
    assert capabilities, output
    assert "OpenGL" in capabilities[0].split(), output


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


# Runs QML without a display or OpenGL, with console.log going to stderr.
qml_environment = {
    "QT_FORCE_STDERR_LOGGING": "1",
    "QT_QPA_PLATFORM": "offscreen",
    "QT_QUICK_BACKEND": "software",
}

# Version numbers let Qt 5 import these too.
qml_imports_source = """\
import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import QtQuick.Window 2.15

Window {
    visible: true

    ColumnLayout {
        Button {
            text: "Button"
        }
    }

    Timer {
        interval: 0
        running: true
        onTriggered: {
            console.log("Loaded the QML imports")
            Qt.quit()
        }
    }
}
"""


def test_qml_imports(tmp_path):
    path = tmp_path / "imports.qml"
    path.write_text(qml_imports_source)

    completed_process = subprocess.run(
        [*application_command("qml"), fspath(path)],
        env={**create_environment(os.environ), **qml_environment},
        capture_output=True,
        text=True,
        timeout=60,
    )

    output = completed_process.stdout + completed_process.stderr
    assert completed_process.returncode == 0, output
    assert "Loaded the QML imports" in output, output


# The QML modules of Qt's add-on modules.
qml_addon_imports = {
    5: """\
import QtQuick 2.15
import QtQuick.Window 2.15
import Qt3D.Core 2.14
import QtBluetooth 5.2
import QtCharts 2.15
import QtDataVisualization 1.15
import QtGamepad 1.0
import QtLocation 5.12
import QtMultimedia 5.7
import QtNfc 5.2
import QtPositioning 5.14
import QtQuick.Scene3D 2.14
import QtQuick.Timeline 1.0
import QtQuick.VirtualKeyboard 2.15
import QtQuick3D 1.15
import QtRemoteObjects 5.15
import QtScxml 5.8
import QtSensors 5.9
import QtWebChannel 1.0
import QtWebSockets 1.1
import QtWebView 1.1
import Qt.labs.lottieqt 1.0
""",
    6: """\
import QtQuick
import QtQuick.Window
import Qt3D.Core
import Qt5Compat.GraphicalEffects
import QtCharts
import QtDataVisualization
import QtGraphs
import QtLocation
import QtMultimedia
import QtPositioning
import QtQuick.Pdf
import QtQuick.Scene3D
import QtQuick.Timeline
import QtQuick.VirtualKeyboard
import QtQuick3D
import QtQuick3D.Physics
import QtRemoteObjects
import QtScxml
import QtSensors
import QtTextToSpeech
import QtWebChannel
import QtWebSockets
import QtWebView
import Qt.labs.lottieqt
""",
}

qml_addon_imports_source = (
    qml_addon_imports[major]
    + """
Window {
    Timer {
        interval: 0
        running: true
        onTriggered: {
            console.log("Loaded the QML imports")
            Qt.quit()
        }
    }
}
"""
)


def test_qml_addon_imports(tmp_path):
    path = tmp_path / "imports.qml"
    path.write_text(qml_addon_imports_source)

    completed_process = subprocess.run(
        [*application_command("qml"), fspath(path)],
        env={**create_environment(os.environ), **qml_environment},
        capture_output=True,
        text=True,
        timeout=60,
    )

    output = completed_process.stdout + completed_process.stderr
    assert completed_process.returncode == 0, output
    assert "Loaded the QML imports" in output, output


def test_qmltestrunner(tmp_path):
    path = tmp_path / "tst_example.qml"
    path.write_text(
        """\
import QtQuick 2.15
import QtTest 1.15

TestCase {
    name: "Example"

    function test_addition() {
        compare(1 + 1, 2)
    }
}
"""
    )

    completed_process = subprocess.run(
        [*application_command("qmltestrunner"), "-input", fspath(path)],
        env={**create_environment(os.environ), **qml_environment},
        capture_output=True,
        text=True,
        timeout=60,
    )

    output = completed_process.stdout + completed_process.stderr
    assert completed_process.returncode == 0, output
    assert "PASS   : qmltestrunner::Example::test_addition()" in output, output


@pytest.mark.skipif(major < 6, reason="Qt 5's qmllint only checks syntax")
def test_qmllint_imports(tmp_path):
    path = tmp_path / "imports.qml"
    path.write_text(qml_imports_source)

    completed_process = subprocess.run(
        [*application_command("qmllint"), fspath(path)],
        env=create_environment(os.environ),
        capture_output=True,
        text=True,
        timeout=60,
    )

    output = completed_process.stdout + completed_process.stderr
    assert "Failed to import" not in output, output


def test_phrasebooks():
    # Linguist offers these from Qt's data directory.
    assert sorted(qt_applications._qt.joinpath("phrasebooks").glob("*.qph"))


def test_no_development_files():
    # Files for building against Qt aren't included.  See
    # docs/qt-applications.md.
    development_files = [
        path.relative_to(qt_applications._qt).as_posix()
        for path in qt_applications._qt.rglob("*")
        if path.suffix in {".a", ".cmake", ".h", ".la", ".lib", ".pc", ".pdb", ".prl"}
        or path.name == "Headers"
        or path.name.startswith("objects-")
    ]
    assert development_files == []
