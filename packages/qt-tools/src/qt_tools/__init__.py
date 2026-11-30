import os
import sys
import sysconfig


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


fspath = getattr(os, "fspath", str)


from ._version import __version__ as __version__  # noqa: E402


def bin_path():
    return qt_applications._bin


def application_names():
    return qt_applications._application_names()


def application_path(name):
    return qt_applications._application_path(name)


def _add_to_env_var_path_list(environment, name, before, after):
    # An empty entry would search the current directory.
    entries = [*before, environment.get(name, ""), *after]
    return {name: os.pathsep.join(entry for entry in entries if entry != "")}


def create_environment(reference=None):
    if reference is None:
        reference = os.environ

    environment = dict(reference)

    if sys.platform == "linux":
        # The applications find the bundled Qt through their RUNPATH, but
        # LD_LIBRARY_PATH is searched first.  Keep a Qt found there, such as
        # one in the Python LIBDIR that pyqt-plugins adds, from being loaded.
        environment.update(
            _add_to_env_var_path_list(
                environment=environment,
                name="LD_LIBRARY_PATH",
                before=[fspath(bin_path().parent.joinpath("lib"))],
                after=[],
            )
        )
    if sys.platform == "win32":
        environment.update(
            _add_to_env_var_path_list(
                environment=environment,
                name="PATH",
                before=[],
                after=[sysconfig.get_path("scripts")],
            )
        )

    return environment


def create_command_elements(name, sys_platform=sys.platform):
    path = application_path(name)

    if sys_platform == "darwin" and path.suffix == ".app":
        inner = path.joinpath("Contents", "MacOS", path.stem)
        return [fspath(inner)]

    return [fspath(path)]
