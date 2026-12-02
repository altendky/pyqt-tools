"""Tests that run with or without PyQt and the plugins extra installed."""

import os
import pathlib
import subprocess
import sys
import sysconfig

import click.testing
import pytest

from .. import _import_it, entrypoints, major, uic

qt_tools = _import_it("qt_tools")

scripts_path = pathlib.Path(sysconfig.get_path("scripts"))

needs_pyqt = pytest.mark.skipif(
    entrypoints.PyQt is None,
    reason=f"PyQt{major} is not installed",
)

without_pyqt = pytest.mark.skipif(
    entrypoints.PyQt is not None,
    reason=f"PyQt{major} is installed",
)

without_plugins = pytest.mark.skipif(
    entrypoints.pyqt_plugins is not None,
    reason=f"pyqt{major}-plugins is installed",
)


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


@pytest.fixture(name="calls")
def calls_fixture(monkeypatch, tmp_path):
    """Record the commands that would be run instead of running them."""
    calls = []

    def call(command, env):
        calls.append((command, env))
        return 0

    monkeypatch.setattr(subprocess, "call", call)
    # Keep any .env file from being loaded.
    monkeypatch.chdir(tmp_path)
    for name in ["PYQTDESIGNERPATH", "QML2_IMPORT_PATH", "QT_PLUGIN_PATH"]:
        monkeypatch.delenv(name, raising=False)

    return calls


def test_designer_runs(executable_cmd):
    with pytest.raises(subprocess.TimeoutExpired):
        subprocess.run(
            [*executable_cmd, "designer"],
            check=True,
            timeout=40,
        )


@pytest.mark.skipif(
    major < 6 and entrypoints.PyQt is None,
    reason="Qt 5 installuic needs PyQt",
)
def test_installuic_runs(executable_cmd):
    subprocess.run(
        [*executable_cmd, "installuic"],
        check=True,
        timeout=40,
    )


ui_contents = """\
<?xml version="1.0" encoding="UTF-8"?>
<ui version="4.0">
 <class>Form</class>
 <widget class="QWidget" name="Form"/>
 <resources/>
 <connections/>
</ui>
"""


@pytest.fixture(name="ui_path")
def ui_path_fixture(tmp_path):
    path = tmp_path / "form.ui"
    path.write_text(ui_contents, encoding="utf-8")

    return path


def run_uic(path, *arguments):
    # Capture the output, as on Windows without a console Qt otherwise shows
    # some output in a message box and waits.
    return subprocess.run(
        [os.fspath(path), *arguments],
        check=True,
        env=qt_tools.create_environment(os.environ),
        capture_output=True,
        text=True,
        timeout=40,
    ).stdout


uic_script_path = scripts_path.joinpath(uic.maybe_extension(f"pyqt{major}-tools-uic"))


@needs_pyqt
def test_uic_generates_pyqt_code_for_python(ui_path):
    output = run_uic(uic_script_path, "-g", "python", os.fspath(ui_path))

    assert f"from PyQt{major} import" in output


def test_uic_passes_other_arguments_to_qt_uic(ui_path):
    output = run_uic(uic_script_path, os.fspath(ui_path))

    assert "QT_BEGIN_NAMESPACE" in output


@without_pyqt
def test_uic_says_to_install_pyqt_for_python(ui_path):
    completed_process = subprocess.run(
        [os.fspath(uic_script_path), "-g", "python", os.fspath(ui_path)],
        env=qt_tools.create_environment(os.environ),
        capture_output=True,
        text=True,
        timeout=40,
    )

    assert completed_process.returncode != 0
    assert f'pip install "pyqt{major}-tools[pyqt]"' in completed_process.stderr


@needs_pyqt
@pytest.mark.skipif(major >= 6, reason="Qt 6 Designer finds uic through qt.conf")
def test_installed_uic(executable_cmd, ui_path):
    # Twice, to check that a second run keeps Qt's uic.
    for _ in range(2):
        subprocess.run([*executable_cmd, "installuic"], check=True, timeout=40)

    path = qt_tools.bin_path().joinpath(entrypoints.maybe_extension("uic"))

    assert f"from PyQt{major} import" in run_uic(
        path, "-g", "python", os.fspath(ui_path)
    )
    assert "QT_BEGIN_NAMESPACE" in run_uic(path, os.fspath(ui_path))


@needs_pyqt
@pytest.mark.skipif(major < 6, reason="Qt 5 Designer only looks next to itself")
def test_designer_provides_uic(monkeypatch, tmp_path):
    found = []

    def call(command, env):
        directory = pathlib.Path(
            env[entrypoints.qt_applications._library_executables_variable]
        )
        found.append(directory.joinpath(uic.maybe_extension("uic")).is_file())
        return 0

    monkeypatch.setattr(subprocess, "call", call)
    # Keep any .env file from being loaded.
    monkeypatch.chdir(tmp_path)

    result = click.testing.CliRunner().invoke(
        entrypoints.main,
        ["designer"],
        catch_exceptions=False,
    )

    assert result.exit_code == 0
    assert found == [True]


@without_pyqt
def test_designer_keeps_qt_uic_without_pyqt(calls):
    result = click.testing.CliRunner().invoke(
        entrypoints.main,
        ["designer"],
        catch_exceptions=False,
    )

    assert result.exit_code == 0
    [(_command, env)] = calls
    variable = getattr(
        entrypoints.qt_applications, "_library_executables_variable", None
    )
    assert variable is None or variable not in env


@without_pyqt
@pytest.mark.skipif(major >= 6, reason="Qt 6 doesn't need installuic")
def test_installuic_says_to_install_pyqt():
    completed_process = subprocess.run(
        [os.fspath(scripts_path.joinpath(f"pyqt{major}-tools")), "installuic"],
        capture_output=True,
        text=True,
        timeout=40,
    )

    assert completed_process.returncode != 0
    assert f'pip install "pyqt{major}-tools[pyqt]"' in completed_process.stderr


@without_plugins
@pytest.mark.parametrize(
    argnames="application",
    argvalues=["designer", "qmlscene", "qmltestrunner"],
)
def test_no_plugin_paths_without_plugins(calls, application):
    result = click.testing.CliRunner().invoke(
        entrypoints.main,
        [application],
        catch_exceptions=False,
    )

    assert result.exit_code == 0
    [(command, env)] = calls
    assert command == qt_tools.create_command_elements(name=application)
    assert "PYQTDESIGNERPATH" not in env
    assert "QML2_IMPORT_PATH" not in env
    assert "QT_PLUGIN_PATH" not in env


@without_plugins
@pytest.mark.parametrize(
    argnames="application",
    argvalues=["qmlscene", "qmltestrunner"],
)
def test_qml2_import_path_without_plugins(calls, tmp_path, application):
    import_path = tmp_path / "imports"
    import_path.mkdir()

    result = click.testing.CliRunner().invoke(
        entrypoints.main,
        [application, "--qml2-import-path", os.fspath(import_path)],
        catch_exceptions=False,
    )

    assert result.exit_code == 0
    [(_command, env)] = calls
    paths = env["QML2_IMPORT_PATH"].split(os.pathsep)
    assert paths[0] == os.fspath(import_path.resolve())


@without_plugins
@pytest.mark.parametrize(
    argnames="arguments",
    argvalues=[
        ["designer", "--widget-path", "."],
        ["designer", "--example-widget-path"],
        ["designer", "--test-exception-dialog"],
        ["qmlscene", "--run-qml-example"],
        ["qmltestrunner", "--test-qml-example"],
    ],
    ids=lambda arguments: " ".join(arguments),
)
def test_plugin_options_need_the_extra(calls, arguments):
    result = click.testing.CliRunner().invoke(
        entrypoints.main,
        arguments,
        catch_exceptions=False,
    )

    assert result.exit_code == 2
    assert calls == []
    assert arguments[1] in result.output
    assert f'pip install "pyqt{major}-tools[plugins]"' in result.output
