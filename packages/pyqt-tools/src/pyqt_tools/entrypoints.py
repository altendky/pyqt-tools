import importlib.metadata
import importlib.util
import os
import pathlib
import shutil
import subprocess
import sys
import sysconfig
import tempfile

import click
import dotenv

from . import _import_it, major, rcc, uic

qt_applications = _import_it("qt_applications")
qt_tools = _import_it("qt_tools")

# PyQt comes with the pyqt and plugins extras, or is installed separately.
PyQt = None if importlib.util.find_spec(f"PyQt{major}") is None else _import_it("PyQt")

pyqt_requirement = f"pyqt{major}-tools[pyqt]"

# pyqt-plugins is only installed with the plugins extra.
if importlib.util.find_spec(f"pyqt{major}_plugins") is None:
    pyqt_plugins = None
else:
    pyqt_plugins = _import_it("pyqt_plugins")
    _import_it("pyqt_plugins", "badplugin")
    _import_it("pyqt_plugins", "excepthook")
    _import_it("pyqt_plugins", "examplebuttonplugin")
    _import_it("pyqt_plugins", "examples")
    _import_it("pyqt_plugins", "examples", "exampleqmlitem")
    _import_it("pyqt_plugins", "tests", "testbutton")

plugins_requirement = f"pyqt{major}-tools[plugins]"


if pyqt_plugins is None:
    example_path = None
    bad_path = None
    excepthook_path = None
else:
    example_path = str(
        pathlib.Path(pyqt_plugins.examplebuttonplugin.__file__).parent,
    )
    bad_path = str(
        pathlib.Path(pyqt_plugins.badplugin.__file__).parent,
    )
    excepthook_path = str(
        pathlib.Path(pyqt_plugins.excepthook.__file__).parent,
    )

pyqt_root = None if PyQt is None else pathlib.Path(PyQt.__file__).parent

maybe_extension = uic.maybe_extension


diagnostic_variables_to_print = [
    "DISPLAY",
    "LD_LIBRARY_PATH",
    "DYLD_LIBRARY_PATH",
    "PYQT_PLUGINS_LIBPYTHON",
    "PYQTDESIGNERPATH",
    "PYTHONPATH",
    "PATH",
    "QML2_IMPORT_PATH",
    "QT_DEBUG_PLUGINS",
    "QT_PLUGIN_PATH",
]


def add_to_env_var_path_list(env, name, before, after):
    return {name: os.pathsep.join((*before, env.get(name, ""), *after))}


def print_environment_variables(env, *variables):
    for name in variables:
        value = env.get(name)
        if value is None:
            print(f"{name} is not set")
        else:
            print(f"{name}: {value}")


def create_environment():
    if pyqt_plugins is None:
        return qt_tools.create_environment(reference=os.environ)

    return pyqt_plugins.create_environment(reference=os.environ)


def mutate_qml_path(env, paths):
    paths = list(paths)

    if pyqt_plugins is not None:
        paths.append(os.fspath(pyqt_plugins.pyqt_qml_path))

    if len(paths) == 0:
        return

    env.update(
        add_to_env_var_path_list(
            env=env,
            name="QML2_IMPORT_PATH",
            before=paths,
            after=[""],
        )
    )


def require_plugins(options):
    used = [name for name, value in options.items() if value]

    if pyqt_plugins is None and len(used) > 0:
        raise click.UsageError(
            "The plugins extra is needed for {options}."
            '  Install it with: pip install "{requirement}"'.format(
                options=", ".join(used),
                requirement=plugins_requirement,
            ),
        )


def plugins_help(text):
    if pyqt_plugins is None:
        return "{} (requires {})".format(text.rstrip("."), plugins_requirement)

    return text


def load_dotenv():
    env_path = dotenv.find_dotenv(usecwd=True)

    if len(env_path) == 0:
        return

    os.environ["DOT_ENV_DIRECTORY"] = os.fspath(
        pathlib.Path(env_path).parent,
    )
    os.environ["SITE_PACKAGES"] = sysconfig.get_path("platlib")
    dotenv.load_dotenv(dotenv_path=env_path, interpolate=True, override=True)


@click.group()
def main():
    pass


def uic_script_path():
    name = maybe_extension(f"pyqt{major}-tools-uic")

    # The installed files include the scripts, wherever they went.
    for file in importlib.metadata.distribution(f"pyqt{major}-tools").files or []:
        if file.name == name:
            path = pathlib.Path(file.locate())
            if path.exists():
                return path

    for scheme in [
        sysconfig.get_default_scheme(),
        sysconfig.get_preferred_scheme("user"),
    ]:
        path = pathlib.Path(sysconfig.get_path("scripts", scheme)).joinpath(name)
        if path.exists():
            return path

    return None


def provide_uic(env, directory):
    """Have Designer's View Python Code use PyQt's uic, with Qt 6.8 and later."""
    variable = getattr(qt_applications, "_library_executables_variable", None)

    # Qt 5's Designer only looks for uic next to itself, see installuic.  Older
    # qt-applications have no qt.conf to name the directory with.
    if major < 6 or variable is None:
        return

    if PyQt is None:
        print(f"PyQt{major} not installed, View Python Code will show PySide code")
        return

    script_path = uic_script_path()
    if script_path is None:
        print(
            f"pyqt{major}-tools-uic not found, View Python Code will show PySide code"
        )
        return

    uic_path = directory.joinpath(maybe_extension("uic"))
    shutil.copy(src=script_path, dst=uic_path)

    # Designer doesn't try Qt's own uic if this one fails to start, such as
    # when the temporary directory doesn't allow running programs.
    try:
        subprocess.run(
            [os.fspath(uic_path), "-g", "python", "--version"],
            check=True,
            capture_output=True,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError) as e:
        print(f"{uic_path} could not be run, View Python Code will show PySide code")
        print(f"    {type(e).__name__}: {e}")
        return

    env[variable] = os.fspath(directory)
    print_environment_variables(env, variable)


@main.command()
def installuic():
    if major >= 6:
        print(
            f"Not needed with Qt 6, pyqt{major}-tools designer has Designer use"
            f" pyqt{major}-tools-uic for View Python Code."
        )
        return

    if PyQt is None:
        raise click.ClickException(
            f"installuic needs PyQt{major}.  Install it with:"
            f' pip install "{pyqt_requirement}"'
        )

    script_path = uic_script_path()
    if script_path is None:
        raise click.ClickException(f"pyqt{major}-tools-uic not found")

    bin_path = qt_tools.bin_path()
    uic_path = bin_path.joinpath(maybe_extension("uic"))
    qt_uic_path = bin_path.joinpath(maybe_extension(uic.qt_uic_name))

    # Keep Qt's uic for everything other than Python code.  An earlier run may
    # already have, and the original installuic replaced it with pyuic.
    if uic.is_qt_uic(uic_path):
        uic_path.replace(qt_uic_path)
    elif not qt_uic_path.exists():
        raise click.ClickException(
            f"{uic_path} is not Qt's uic.  Reinstall qt{major}-applications, such"
            f" as with: pip install --force-reinstall qt{major}-applications"
        )

    shutil.copy(src=script_path, dst=uic_path)


@main.command(
    name="rcc",
    add_help_option=False,
    context_settings={
        "ignore_unknown_options": True,
        "allow_extra_args": True,
    },
)
@click.pass_context
def rcc_command(ctx):
    """Run Qt's rcc, generating PyQt code by default."""
    ctx.exit(rcc.run(ctx.args))


qt_debug_plugins_option = click.option(
    "--qt-debug-plugins/--no-qt-debug-plugins",
    help="Set QT_DEBUG_PLUGINS=1",
)


@main.command(
    context_settings={
        "ignore_unknown_options": True,
        "allow_extra_args": True,
    },
)
@click.pass_context
@click.option(
    "--widget-path",
    "-p",
    "widget_paths",
    help=plugins_help("Paths to be combined with PYQTDESIGNERPATH"),
    type=click.Path(exists=True, file_okay=False, resolve_path=True),
    multiple=True,
)
@click.option(
    "--example-widget-path",
    help=plugins_help(
        "Include the path for the pyqt{major}-tools example button{path}".format(
            major=major,
            path="" if example_path is None else f" ({example_path})",
        ),
    ),
    is_flag=True,
)
@click.option(
    "--designer-help",
    help="Pass through to get Designer's --help",
    is_flag=True,
)
@click.option(
    "--test-exception-dialog",
    help=plugins_help(
        "Raise an exception to check the exception dialog functionality.",
    ),
    is_flag=True,
)
@qt_debug_plugins_option
def designer(
    ctx,
    widget_paths,
    designer_help,
    example_widget_path,
    test_exception_dialog,
    qt_debug_plugins,
):
    require_plugins(
        {
            "--widget-path": widget_paths,
            "--example-widget-path": example_widget_path,
            "--test-exception-dialog": test_exception_dialog,
        }
    )

    # here for now at least since it still mutates
    load_dotenv()
    env = create_environment()

    extras = []
    widget_paths = list(widget_paths)

    if designer_help:
        extras.append("--help")

    if example_widget_path:
        widget_paths.append(example_path)

    if test_exception_dialog:
        widget_paths.append(bad_path)

    if pyqt_plugins is not None:
        env.update(
            add_to_env_var_path_list(
                env=env,
                name="PYQTDESIGNERPATH",
                # First, so that exceptions from all the other plugins get a dialog.
                before=[excepthook_path, *widget_paths],
                after=[""],
            )
        )

    if qt_debug_plugins:
        env["QT_DEBUG_PLUGINS"] = "1"

    print_environment_variables(env, *diagnostic_variables_to_print)

    command_elements = qt_tools.create_command_elements(
        name="designer",
        sys_platform=sys.platform,
    )

    command = [*command_elements, *extras, *ctx.args]

    with tempfile.TemporaryDirectory() as uic_directory:
        provide_uic(env=env, directory=pathlib.Path(uic_directory))

        return subprocess.call(command, env=env)


qml2_import_path_option = click.option(
    "--qml2-import-path",
    "-p",
    "qml2_import_paths",
    help="Paths to be combined with QML2_IMPORT_PATH",
    type=click.Path(exists=True, file_okay=False, resolve_path=True),
    multiple=True,
)


@main.command(
    context_settings={
        "ignore_unknown_options": True,
        "allow_extra_args": True,
    },
)
@click.pass_context
@qml2_import_path_option
@click.option(
    "--qmlscene-help",
    help="Pass through to get QML scene's --help",
    is_flag=True,
)
@qt_debug_plugins_option
@click.option(
    "--run-qml-example",
    help=plugins_help(
        f"Run the pyqt{major}-tools QML example",
    ),
    is_flag=True,
)
def qmlscene(
    ctx,
    qml2_import_paths,
    qmlscene_help,
    qt_debug_plugins,
    run_qml_example,
):
    require_plugins({"--run-qml-example": run_qml_example})

    # here for now at least since it still mutates
    load_dotenv()
    env = create_environment()
    extras = []

    if qmlscene_help:
        extras.append("--help")

    if run_qml_example:
        qml2_import_paths = (*qml2_import_paths, os.fspath(pyqt_plugins.root))
        extras.append(
            os.fspath(
                pathlib.Path(pyqt_plugins.examples.__file__).parent / "qmlapp.qml"
            )
        )

    mutate_qml_path(env, paths=qml2_import_paths)

    if qt_debug_plugins:
        env["QT_DEBUG_PLUGINS"] = "1"

    print_environment_variables(env, *diagnostic_variables_to_print)

    command_elements = qt_tools.create_command_elements(
        name="qmlscene",
        sys_platform=sys.platform,
    )

    command = [*command_elements, *extras, *ctx.args]

    return subprocess.call(command, env=env)


@main.command(
    context_settings={
        "ignore_unknown_options": True,
        "allow_extra_args": True,
    },
)
@click.pass_context
@qml2_import_path_option
@click.option(
    "--qmltestrunner-help",
    help="Pass through to get QML test runner's --help",
    is_flag=True,
)
@qt_debug_plugins_option
@click.option(
    "--test-qml-example",
    help=plugins_help(
        f"Test the pyqt{major}-tools QML example",
    ),
    is_flag=True,
)
def qmltestrunner(
    ctx,
    qml2_import_paths,
    qmltestrunner_help,
    qt_debug_plugins,
    test_qml_example,
):
    require_plugins({"--test-qml-example": test_qml_example})

    # here for now at least since it still mutates
    load_dotenv()
    env = create_environment()
    extras = []

    if qmltestrunner_help:
        extras.append("--help")

    if test_qml_example:
        qml2_import_paths = (*qml2_import_paths, os.fspath(pyqt_plugins.root))
        extras.extend(
            [
                "-input",
                os.fspath(
                    pathlib.Path(pyqt_plugins.examples.__file__).parent / "qmltest.qml"
                ),
            ]
        )

    mutate_qml_path(env, paths=qml2_import_paths)

    if qt_debug_plugins:
        env["QT_DEBUG_PLUGINS"] = "1"

    print_environment_variables(env, *diagnostic_variables_to_print)

    command_elements = qt_tools.create_command_elements(
        name="qmltestrunner",
        sys_platform=sys.platform,
    )

    command = [*command_elements, *extras, *ctx.args]

    return subprocess.call(command, env=env)
