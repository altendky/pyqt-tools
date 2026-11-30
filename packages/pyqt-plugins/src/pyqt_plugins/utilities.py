# TODO: CAMPid 0970432108721340872130742130870874321
import importlib
import importlib.metadata
import os

major = int(importlib.metadata.version(__name__.partition(".")[0]).partition(".")[0])


def import_it(*segments):
    m = {
        "pyqt_tools": f"pyqt{major}_tools",
        "pyqt_plugins": f"pyqt{major}_plugins",
        "qt_tools": f"qt{major}_tools",
        "qt_applications": f"qt{major}_applications",
        "PyQt": f"PyQt{major}",
    }

    majored = [m[segments[0]], *segments[1:]]
    return importlib.import_module(".".join(majored))


pyqt_plugins = import_it("pyqt_plugins")


fspath = getattr(os, "fspath", str)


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
    # Leave out the existing value when it is empty, since an empty entry
    # would search the current directory.  Callers add one explicitly if
    # they want it.
    existing = [value] if (value := env.get(name, "")) != "" else []
    return {name: os.pathsep.join((*before, *existing, *after))}


def print_environment_variables(env, *variables):
    for name in variables:
        value = env.get(name)
        if value is None:
            print(f"{name} is not set")
        else:
            print(f"{name}: {value}")


def mutate_qml_path(env, paths):
    env.update(
        add_to_env_var_path_list(
            env=env,
            name="QML2_IMPORT_PATH",
            before=[*paths, fspath(pyqt_plugins.pyqt_qml_path)],
            after=[""],
        )
    )
