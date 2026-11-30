import faulthandler

faulthandler.enable()

import inspect
import itertools
import os
import pathlib
import platform
import re
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import traceback
import typing

import attr
import hyperlink
import lddwrap
import requests
import setuptools.command.build_py
import tenacity

fspath = getattr(os, "fspath", str)


class BuildPy(setuptools.command.build_py.build_py):
    def build_package_data(self):
        super().build_package_data()

        try:
            [package_name] = (
                package for package in self.distribution.packages if "." not in package
            )

            build_command = self.distribution.command_obj["build"]

            cwd = pathlib.Path.cwd()
            lib_path = cwd / build_command.build_lib
            package_path = lib_path / package_name

            main(
                package_path=package_path,
                build_base_path=cwd / build_command.build_base,
            )
        except:
            # something apparently consumes tracebacks (not exception messages)
            # for OSError at least.  let's avoid that silliness.
            traceback.print_exc()
            raise


Collector = typing.Callable[
    [pathlib.Path, pathlib.Path],
    typing.Iterable[pathlib.Path],
]


@attr.s(frozen=True)
class Destinations:
    package = attr.ib()
    examples = attr.ib()
    qt = attr.ib()
    qt_bin = attr.ib()
    qt_plugins = attr.ib()
    qt_platforms = attr.ib()

    @classmethod
    def build(cls, package_path):
        qt = package_path / "Qt"
        qt_bin = qt / "bin"
        qt_plugins = qt_bin / "plugins"
        qt_platforms = qt_plugins / "platforms"

        return cls(
            package=package_path,
            examples=package_path / "examples",
            qt=qt,
            qt_bin=qt_bin,
            qt_plugins=qt_plugins,
            qt_platforms=qt_platforms,
        )

    def create_directories(self):
        for path in [
            self.qt,
            self.qt_bin,
            self.qt_plugins,
            self.qt_platforms,
        ]:
            path.mkdir(parents=True, exist_ok=True)


bits = int(platform.architecture()[0][0:2])
machine = platform.machine()


T = typing.TypeVar("T")


@attr.s(frozen=True)
class FileCopyAction:
    source = attr.ib()
    destination = attr.ib()  # including file name, relative

    @classmethod
    def from_path(
        cls: type[T],
        source: pathlib.Path,
        root: pathlib.Path,
    ) -> T:
        action = cls(
            source=source,
            destination=source.resolve().relative_to(root.resolve()),
        )

        return action

    @classmethod
    def from_tree_path(
        cls: type[T],
        source: pathlib.Path,
        root: pathlib.Path,
        filter: typing.Callable[[pathlib.Path], bool] = lambda path: True,
    ) -> set[T]:
        actions = {
            cls(
                source=source,
                destination=source.relative_to(root),
            )
            for source in source.rglob("*")
            if filter(source)
            if source.is_file()
        }

        return actions

    @tenacity.retry(
        reraise=True,
        retry=tenacity.retry_if_exception_type(
            (NotADirectoryError, FileExistsError),
        ),
        stop=tenacity.stop_after_attempt(5),
        wait=tenacity.wait_fixed(5),
    )
    def copy(self, destination_root: pathlib.Path) -> None:
        destination = destination_root / self.destination
        destination.parent.mkdir(parents=True, exist_ok=True)

        shutil.copy(src=fspath(self.source), dst=fspath(destination))


def create_script_function_name(path: pathlib.Path):
    return path.stem.replace("-", "_")


def linuxdeployqt_substitute_list_source(
    target,
) -> list[pathlib.Path]:
    paths = [
        dependency.path
        for dependency in lddwrap.list_dependencies(
            path=target,
        )
        if dependency.path is not None
    ]

    return paths


def linux_executable_copy_actions(
    source_path: pathlib.Path,
    reference_path: pathlib.Path,
) -> set[FileCopyAction]:
    actions = {
        FileCopyAction.from_path(
            source=source_path,
            root=reference_path,
        ),
        *(
            FileCopyAction.from_path(
                source=path,
                root=reference_path,
            )
            for path in filtered_relative_to(
                base=reference_path,
                paths=linuxdeployqt_substitute_list_source(
                    target=source_path,
                ),
            )
        ),
    }

    return actions


def win32_executable_copy_actions(
    source_path: pathlib.Path,
    reference_path: pathlib.Path,
    windeployqt: pathlib.Path,
) -> set[FileCopyAction]:
    actions = {
        FileCopyAction.from_path(
            source=source_path,
            root=reference_path,
        ),
        *(
            FileCopyAction.from_path(
                source=path,
                root=reference_path,
            )
            for path in filtered_relative_to(
                base=reference_path,
                paths=windeployqt_list_source(
                    target=source_path,
                    windeployqt=windeployqt,
                ),
            )
        ),
    }

    return actions


def darwin_executable_copy_actions(
    source_path: pathlib.Path,
    reference_path: pathlib.Path,
    # TODO: shouldn't need this once using a real lib to identify dependencies
    lib_path: pathlib.Path,
) -> set[FileCopyAction]:
    actions = {
        FileCopyAction.from_path(
            source=source_path,
            root=reference_path,
        ),
        *FileCopyAction.from_tree_path(
            source=lib_path,
            root=reference_path,
        ),
    }

    return actions


@attr.s(frozen=True)
class QtPaths:
    compiler = attr.ib()
    bin = attr.ib()
    lib = attr.ib()
    translation = attr.ib()
    qmake = attr.ib()
    windeployqt = attr.ib()
    platform_plugins = attr.ib()

    @classmethod
    def build(
        cls,
        base,
        version,
        compiler,
        platform_,
        major,
    ):
        if sys.platform == "darwin" and major == "6":
            compiler_path = base / version / "macos"
        else:
            compiler_path = base / version / compiler
        bin_path = compiler_path / "bin"
        lib_path = compiler_path / "lib"
        translation_path = compiler_path / "translations"

        windeployqt = bin_path / "windeployqt.exe"

        # TODO: CAMPid 05470781340806731460631
        qmake_suffix = ""
        extras = {}
        if platform_ == "win32":
            qmake_suffix = ".exe"
            extras["windeployqt"] = windeployqt
        elif platform_ == "darwin":
            extras["lib_path"] = lib_path

        return cls(
            compiler=compiler_path,
            bin=bin_path,
            lib=lib_path,
            translation=translation_path,
            qmake=(bin_path / "qmake").with_suffix(qmake_suffix),
            windeployqt=windeployqt,
            platform_plugins=compiler_path / "plugins" / "platforms",
        )


def identify_preferred_newlines(f):
    if isinstance(f.newlines, str):
        return f.newlines
    return "\n"


# TODO: CAMPid 974597249731467124675t40136706803641679349342342
# https://github.com/altendky/altendpy/issues/8
def callers_line_info():
    here = inspect.currentframe()
    caller = here.f_back

    if caller is None:
        return None

    there = caller.f_back
    info = inspect.getframeinfo(there)

    return f'File "{info.filename}", line {info.lineno}, in {info.function}'


# TODO: CAMPid 079079043724533410718467080456813604134316946765431341384014
def report_and_check_call(command, *args, cwd=None, shell=False, **kwargs):
    command = [fspath(c) for c in command]

    print("\nCalling:")
    print(f"    Caller: {callers_line_info()}")
    print(f"    CWD: {cwd!r}")
    print(f"    As passed: {command!r}")
    print(
        "    Full: {}".format(
            " ".join(shlex.quote(fspath(x)) for x in command),
        )
    )

    if shell:
        print(f"    {command!r}")
    else:
        for arg in command:
            print(f"    {arg!r}")

    sys.stdout.flush()
    if cwd is not None:
        cwd = fspath(cwd)
    return subprocess.run(command, *args, cwd=cwd, check=True, **kwargs)


@attr.s(frozen=True)
class Configuration:
    qt_version = attr.ib()
    qt_path = attr.ib()
    qt_architecture = attr.ib()
    qt_compiler = attr.ib()
    qt_host = attr.ib()
    pyqt_version = attr.ib()
    pyqt_major = attr.ib()
    pyqt_source_path = attr.ib()
    platform = attr.ib()
    architecture = attr.ib()
    build_path = attr.ib()
    download_path = attr.ib()
    package_path = attr.ib()

    @classmethod
    def build(cls, environment, build_path, package_path):
        platform = sys.platform
        qt_version = environment["QT_VERSION"]
        qt_version_ints = tuple(int(s) for s in qt_version.split("."))

        qt_host = {
            "linux": "linux",
            "win32": "windows",
            "darwin": "mac",
        }[platform]

        # Qt publishes its Linux Arm64 builds, from Qt 6.7, as a separate host.
        if platform == "linux" and machine == "aarch64":
            qt_host = "linux_arm64"
            qt_compiler = "gcc_arm64"
            qt_architecture = "linux_gcc_arm64"
        elif platform == "linux":
            qt_compiler = "gcc_64"
            qt_architecture = "gcc_64"
            if qt_version_ints >= (6, 7):
                qt_architecture = f"linux_{qt_architecture}"
        elif platform == "darwin":
            qt_compiler = "clang_64"
            qt_architecture = "clang_64"
        elif platform == "win32":
            # TODO: change the actual storage

            if qt_version_ints >= (6, 8):
                year = "2022"
            elif qt_version_ints >= (5, 15):
                year = "2019"
            else:
                year = "2017"

            qt_compiler = f"msvc{year}"
            qt_architecture = f"win{bits}_msvc{year}"

            if bits == 64:
                qt_compiler += "_64"
                qt_architecture += "_64"

        pyqt_version = environment["PYQT_VERSION"]

        return cls(
            qt_version=qt_version,
            qt_path=build_path / "qt",
            qt_architecture=qt_architecture,
            qt_compiler=qt_compiler,
            qt_host=qt_host,
            pyqt_version=pyqt_version,
            pyqt_major=pyqt_version.partition(".")[0],
            pyqt_source_path=build_path / "pyqt",
            platform=platform,
            architecture=qt_architecture,
            build_path=build_path,
            download_path=build_path / "downloads",
            package_path=package_path,
        )

    def create_directories(self):
        for path in [
            self.qt_path,
            self.pyqt_source_path,
            self.build_path,
            self.download_path,
        ]:
            path.mkdir(parents=True, exist_ok=True)


# https://repl.it/@altendky/requests-stream-download-to-file-2
default_chunk_size = 2**24


def download_base(
    file, method, url, *args, chunk_size=default_chunk_size, resume=True, **kwargs
):
    if resume:
        headers = kwargs.get("headers", {})
        headers.setdefault("Range", f"bytes={file.tell()}-")

    response = requests.request(
        method,
        url,
        *args,
        stream=True,
        **kwargs,
    )
    response.raise_for_status()

    for chunk in response.iter_content(chunk_size=chunk_size):
        file.write(chunk)


def get_down(file, url, *args, **kwargs):
    return download_base(
        *args,
        file=file,
        method="GET",
        url=url,
        **kwargs,
    )


# CI runners sometimes lose DNS or their connection for a moment.  Each attempt
# rewrites the file from the start.
@tenacity.retry(
    reraise=True,
    retry=tenacity.retry_if_exception_type(
        (requests.exceptions.ConnectionError, requests.exceptions.Timeout),
    ),
    stop=tenacity.stop_after_attempt(5),
    wait=tenacity.wait_exponential(multiplier=5, max=60),
)
def save_sdist(project, version, directory):
    project_url = hyperlink.URL(
        scheme="https",
        host="pypi.org",
        path=("pypi", project, version, "json"),
    )
    response = requests.get(project_url)
    response.raise_for_status()

    urls = response.json()["urls"]

    [record] = (url for url in urls if url.get("packagetype") == "sdist")

    url = hyperlink.URL.from_text(record["url"])

    directory.mkdir(parents=True, exist_ok=True)
    path = directory / url.path[-1]

    with path.open("wb") as file:
        get_down(file=file, url=url)

    return path


@attr.s
class LinuxPlugin:
    original_path = attr.ib()
    relative_path = attr.ib()
    copy_actions = attr.ib()

    @classmethod
    def from_name(
        cls: type[T],
        name: str,
        reference_path: pathlib.Path,
        plugin_path: pathlib.Path,
    ) -> T:
        file_name = f"libq{name}.so"
        path = plugin_path / file_name

        copy_actions = linux_executable_copy_actions(
            source_path=path,
            reference_path=reference_path,
        )

        return cls(
            original_path=path,
            relative_path=path.relative_to(reference_path),
            copy_actions=copy_actions,
        )


@attr.s
class Win32Plugin:
    original_path = attr.ib()
    relative_path = attr.ib()
    copy_actions = attr.ib()

    @classmethod
    def from_name(
        cls: type[T],
        name: str,
        reference_path: pathlib.Path,
        plugin_path: pathlib.Path,
        windeployqt: pathlib.Path,
    ) -> T:
        file_name = f"q{name}.dll"
        path = plugin_path / file_name

        copy_actions = win32_executable_copy_actions(
            source_path=path,
            reference_path=reference_path,
            windeployqt=windeployqt,
        )

        return cls(
            original_path=path,
            relative_path=path.relative_to(reference_path),
            copy_actions=copy_actions,
        )


@attr.s
class DarwinPlugin:
    original_path = attr.ib()
    relative_path = attr.ib()
    copy_actions = attr.ib()

    @classmethod
    def from_name(
        cls: type[T],
        name: str,
        reference_path: pathlib.Path,
        plugin_path: pathlib.Path,
        lib_path: pathlib.Path,
    ) -> T:
        file_name = f"libq{name}.dylib"
        path = plugin_path / file_name

        copy_actions = darwin_executable_copy_actions(
            source_path=path,
            reference_path=reference_path,
            lib_path=lib_path,
        )

        return cls(
            original_path=path,
            relative_path=path.relative_to(reference_path),
            copy_actions=copy_actions,
        )


def main(package_path, build_base_path):
    print("before ---!!!", file=sys.stderr)
    # TODO: uhhh....  i'm trying to use an existing directory i thought
    build_base_path.mkdir(parents=True, exist_ok=True)
    build_path = tempfile.mkdtemp(
        prefix="pyqt_plugins-",
        dir=fspath(build_base_path),
    )
    print("after ---!!!", file=sys.stderr)
    build_path = pathlib.Path(build_path)

    configuration = Configuration.build(
        environment=os.environ,
        build_path=build_path,
        package_path=package_path,
    )
    configuration.create_directories()

    return build(configuration=configuration)


def checkpoint(name):
    print(f"    ----<==== {name} ====>----")


def build(configuration: Configuration):
    qmldir_path = configuration.package_path.joinpath("examples", "qmldir")
    qmldir_path.write_text(
        qmldir_path.read_text().replace("qtX", f"qt{configuration.pyqt_major}")
    )

    checkpoint("Install Qt")
    install_qt(configuration=configuration)

    # application_filter = {
    #     'win32': lambda path: path.suffix == '.exe',
    #     'linux': lambda path: path.suffix == '',
    #     # TODO: darwin  the .app is for directories but it still grabs files but not designer...
    #     # 'darwin': lambda path: path.suffix == '.app',
    #     'darwin': lambda path: path.suffix == '',
    # }[configuration.platform]

    checkpoint("Define Paths")
    qt_paths = QtPaths.build(
        base=configuration.qt_path,
        version=configuration.qt_version,
        compiler=configuration.qt_compiler,
        platform_=configuration.platform,
        major=configuration.pyqt_major,
    )

    destinations = Destinations.build(package_path=configuration.package_path)

    checkpoint("Create Directories")
    destinations.create_directories()

    checkpoint("Define Plugins")
    platform_plugin_type = {  # noqa: F841
        "linux": LinuxPlugin,
        "win32": Win32Plugin,
        "darwin": DarwinPlugin,
    }[configuration.platform]

    # TODO: CAMPid 05470781340806731460631
    extras = {}
    if configuration.platform == "win32":
        extras["windeployqt"] = qt_paths.windeployqt
    elif configuration.platform == "darwin":
        extras["lib_path"] = qt_paths.lib

    checkpoint("Download PyQt")
    pyqt_sdist_path = save_sdist(
        project=f"PyQt{configuration.pyqt_major}",
        version=configuration.pyqt_version,
        directory=configuration.download_path,
    )

    with tarfile.open(fspath(pyqt_sdist_path)) as tar_file:
        for member in tar_file.getmembers():
            member.name = pathlib.Path(*pathlib.Path(member.name).parts[1:])
            member.name = fspath(member.name)
            tar_file.extract(
                member=member,
                path=fspath(configuration.pyqt_source_path),
            )

    checkpoint("Build PyQt")
    build_path = build_pyqt(configuration, qt_paths)

    checkpoint("Build PyQt Plugin Copy Actions")
    all_copy_actions = {
        destinations.package: set(),
    }

    # Where each plugin goes, relative to the package.  The QML example's
    # qmldir loads the QML plugin from beside it.
    package_plugins = destinations.qt / "plugins"
    plugin_directories = {
        "designer": [package_plugins / "designer"],
        "qmlscene": [package_plugins, destinations.examples],
    }

    for name, target in plugin_targets(configuration).items():
        if configuration.platform == "win32":
            file_name = f"{target}.dll"
            sources = {file_name: build_path / name / "release" / file_name}
        else:
            # The shim, and the loader in a subdirectory, where Designer, which
            # loads every library in its plugin directories, won't find it.
            file_name = shared_library_name(configuration, target)
            loader_name = shared_library_name(configuration, f"{target}-loader")
            sources = {
                file_name: build_path / "shims" / name / file_name,
                f"{loader_directory}/{loader_name}": build_path / name / loader_name,
            }

        for directory in plugin_directories[name]:
            for relative, source in sources.items():
                all_copy_actions[destinations.package].add(
                    FileCopyAction(
                        source=source,
                        destination=directory.relative_to(destinations.package)
                        / relative,
                    )
                )

    checkpoint("Execute Copy Actions")
    for reference, actions in sorted(all_copy_actions.items()):
        for action in sorted(actions):
            action.copy(destination_root=reference)


def filtered_relative_to(
    base: pathlib.Path,
    paths: typing.Iterable[pathlib.Path],
) -> typing.Generator[pathlib.Path, None, None]:
    for path in paths:
        try:
            path.resolve().relative_to(base.resolve())
        except (ValueError, OSError):
            print(f"filtering out: {fspath(path)}")
            continue

        yield path


def linux_collect_dependencies(
    source_base: pathlib.Path,
    target: pathlib.Path,
) -> typing.Generator[pathlib.Path, None, None]:
    yield from filtered_relative_to(
        base=source_base,
        paths=(
            dependency.path.resolve()
            for dependency in lddwrap.list_dependencies(path=target)
            if dependency.path is not None
        ),
    )


def darwin_collect_dependencies(
    source_base: pathlib.Path,
    target: pathlib.Path,
    lib_path: pathlib.Path,
) -> typing.Generator[pathlib.Path, None, None]:
    yield from filtered_relative_to(
        base=source_base,
        paths=(dependency.resolve() for dependency in lib_path.glob("*.framework")),
    )


class DependencyCollectionError(Exception):
    pass


def windeployqt_list_source(
    target: pathlib.Path,
    windeployqt: pathlib.Path,
) -> typing.Iterable[pathlib.Path]:
    try:
        process = report_and_check_call(
            command=[
                windeployqt,
                "--dry-run",
                "--list",
                "source",
                target,
            ],
            stdout=subprocess.PIPE,
            # ugh, 3.5
            # encoding='utf-8',
        )
    except subprocess.CalledProcessError as e:
        raise DependencyCollectionError(target) from e

    paths = [
        pathlib.Path(line)
        # re: .decode...  ugh, 3.5
        for line in process.stdout.decode("utf-8").splitlines()
    ]

    return paths


# The subdirectory of each plugin's directory with the loader the shim loads.
loader_directory = "loaders"


def plugin_targets(configuration):
    # The plugin loaders' directories in the PyQt source and their file names.
    major = configuration.pyqt_major
    return {
        "designer": f"pyqt{major}",
        "qmlscene": f"pyqt{major}qmlplugin",
    }


def shared_library_name(configuration, target):
    suffix = ".dylib" if configuration.platform == "darwin" else ".so"
    return f"lib{target}{suffix}"


def substitute(pattern, replacement, text, path):
    new_text, count = re.subn(pattern, replacement, text)
    if count != 1:
        raise Exception(f"expected one match for {pattern!r} in {path}, found {count}")

    return new_text


# Added to each loader.  PyUnicode_FromKindAndData() isn't in the limited API.
from_qstring_source = """
#include <QPointer>
#include <QString>

// Added by pyqt-plugins in place of PyUnicode_FromKindAndData(), which isn't
// in Python's limited API.
static PyObject *pyqt_plugins_from_qstring(const QString &s)
{
    int byteorder = (Q_BYTE_ORDER == Q_LITTLE_ENDIAN) ? -1 : 1;

    return PyUnicode_DecodeUTF16(reinterpret_cast<const char *>(s.utf16()),
            s.length() * 2, "surrogatepass", &byteorder);
}
"""

# Added to the QML loader.  PyCapsule_Import() imports only the top-level
# package and looks up the rest as attributes, so it can't find the sip module
# until something has imported it.  Without the sip API the loader never calls
# a Python plugin's initializeEngine().
import_capsule_source = """
// Added by pyqt-plugins in place of PyCapsule_Import(), which doesn't import
// the submodule that has the capsule.
static void *pyqt_plugins_import_capsule(const char *module, const char *name)
{
    PyObject *mod = PyImport_ImportModule(module);

    if (!mod)
        return 0;

    Py_DECREF(mod);

    return PyCapsule_Import(name, 0);
}
"""

# Added to each loader on Linux and macOS, where the shim creates the plugin
# object with it.
create_source = """
// Added by pyqt-plugins.  The shim plugin creates the plugin object with this.
extern "C" Q_DECL_EXPORT QObject *pyqt_plugins_create()
{{
    static QPointer<QObject> instance;

    if (!instance)
        instance = new {class_name};

    return instance;
}}
"""


def patch_loaders(configuration):
    # Build PyQt's Designer and QML plugin loaders with Python's limited API,
    # so that one build works with every Python.
    #
    # On Windows the loaders then link python3.dll, which forwards to the
    # running Python's DLL.  Linux and macOS have no such library, so the
    # loaders aren't linked against a Python library at all.  They are no
    # longer Qt plugins, and a shim plugin from build_shims(), which has the
    # loader's metadata, makes sure the process has Python's symbols, loads
    # the loader and calls its pyqt_plugins_create().
    #
    # Returns each loader's plugin class name and interface ID.
    plugins = {}

    for name, target in plugin_targets(configuration).items():
        directory = configuration.pyqt_source_path / name
        source_path = directory / "pluginloader.cpp"
        header_path = directory / "pluginloader.h"
        project_path = directory / f"{name}.pro-in"

        source = source_path.read_text()
        header = header_path.read_text()
        project = project_path.read_text()

        match = re.search(
            r'class (\w+)[^{;]*\{[^}]*?Q_PLUGIN_METADATA\(IID "([^"]+)"\)',
            header,
        )
        if match is None:
            raise Exception(f"no plugin class found in {header_path}")
        class_name, iid = match.groups()
        plugins[name] = (class_name, iid)

        # PyConfig isn't in the limited API.  Initialize Python the older way,
        # as PyQt5's loaders still do.
        if "PyConfig" in source:
            source = substitute(
                r"PyConfig py_config;\n\s*PyConfig_InitPythonConfig\(&py_config\);\n",
                "",
                source,
                source_path,
            )
            source = substitute(
                r"py_config\.program_name = venv_wc;",
                "Py_SetProgramName(venv_wc);",
                source,
                source_path,
            )
            source = substitute(
                r"PyStatus status = Py_InitializeFromConfig\(&py_config\);\s*"
                r"if \(PyStatus_Exception\(status\)\)\s*return;\s*"
                r"PyConfig_Clear\(&py_config\);",
                "Py_Initialize();",
                source,
                source_path,
            )

        source = substitute(
            r"PyUnicode_FromKindAndData\(PyUnicode_2BYTE_KIND,\s*(\w+)\.constData\(\),"
            r"\s*\1\.length\(\)\)",
            r"pyqt_plugins_from_qstring(\1)",
            source,
            source_path,
        )
        source = substitute(
            r'#include "pluginloader.h"\n',
            lambda match: match.group(0) + from_qstring_source,
            source,
            source_path,
        )

        if name == "qmlscene":
            source = substitute(
                r'PyCapsule_Import\("(PyQt\d\.sip)\._C_API", 0\)',
                r'pyqt_plugins_import_capsule("\1", "\1._C_API")',
                source,
                source_path,
            )
            source = substitute(
                r'#include "pluginloader.h"\n',
                lambda match: match.group(0) + import_capsule_source,
                source,
                source_path,
            )

        project += "\nDEFINES += Py_LIMITED_API=0x030B0000\n"

        if configuration.platform != "win32":
            header = substitute(
                r"\n\s*Q_PLUGIN_METADATA\(IID \"[^\"]+\"\)",
                "",
                header,
                header_path,
            )
            source += create_source.format(class_name=class_name)

            # The shim has loaded the library named by PYQT_PLUGINS_LIBPYTHON,
            # unless Python was already loaded, in which case this isn't
            # reached.
            source = substitute(
                r"QLibrary library\(PYTHON_LIB\);",
                'QLibrary library(QString::fromLocal8Bit(qgetenv("PYQT_PLUGINS_LIBPYTHON")));',
                source,
                source_path,
            )
            project = substitute(
                r"\nLIBS\s*\+= @PYLINK@\n", "\n", project, project_path
            )
            project = substitute(
                r"\nDEFINES\s*\+= PYTHON_LIB=.*\n", "\n", project, project_path
            )
            project = substitute(
                rf"\nTARGET\s*= {target}\n",
                f"\nTARGET = {target}-loader\n",
                project,
                project_path,
            )
            if configuration.platform == "darwin":
                # Python's symbols are found when the shim loads the loader.
                project += "QMAKE_LFLAGS += -undefined dynamic_lookup\n"

        source_path.write_text(source)
        header_path.write_text(header)
        project_path.write_text(project)

    return plugins


def build_shims(configuration, qt_paths, build_path, plugins, make):
    # Build the shim plugin for each loader.  See patch_loaders() and
    # shim/shim.cpp.in.
    template = pathlib.Path(__file__).parent.joinpath("shim", "shim.cpp.in").read_text()

    for name, target in plugin_targets(configuration).items():
        class_name, iid = plugins[name]
        loader_name = shared_library_name(configuration, f"{target}-loader")

        source = (
            template.replace("@CLASS@", class_name)
            .replace("@IID@", iid)
            .replace("@LOADER@", f"{loader_directory}/{loader_name}")
        )
        if re.search(r"@[A-Z]+@", source):
            raise Exception("the shim template has unknown placeholders")

        directory = build_path / "shims" / name
        directory.mkdir(parents=True)
        directory.joinpath("shim.cpp").write_text(source)
        directory.joinpath("shim.pro").write_text(
            "\n".join(
                [
                    "CONFIG += plugin release warn_on",
                    "QT = core",
                    "TEMPLATE = lib",
                    f"TARGET = {target}",
                    "SOURCES = shim.cpp",
                    "",
                ]
            )
        )

        report_and_check_call(
            command=[fspath(qt_paths.qmake), "shim.pro"], cwd=directory
        )
        report_and_check_call(command=make, cwd=directory)


def build_pyqt(configuration, qt_paths):
    plugins = patch_loaders(configuration)

    sip_module_path = configuration.pyqt_source_path / "sip"
    module_names = [path.name for path in sip_module_path.iterdir() if path.is_dir()]
    report_and_check_call(
        command=[
            "sip-build",
            "--confirm-license",
            "--verbose",
            "--no-make",
            "--no-tools",
            "--no-dbus-python",
            # TODO: don't usually want this
            # '--debug',
            "--qmake",
            qt_paths.qmake,
            *itertools.chain.from_iterable(
                ["--disable", module]
                for module in module_names
                if module
                not in (
                    {"QtCore"}  # sip-build raises
                    | {"QtDesigner", "QtQml"}  # what we want...  ?
                    | {"QtGui", "QtQuick"}  # indirect dependencies
                )
            ),
        ],
        cwd=configuration.pyqt_source_path,
    )
    if configuration.platform == "win32":
        command = ["nmake"]
        env = {**os.environ, "CL": "/MP"}
    else:
        available_cpus = os.cpu_count()

        command = ["make", f"-j{available_cpus}"]
        env = {**os.environ}

    build_path = configuration.pyqt_source_path / "build"

    report_and_check_call(
        command=command,
        env=env,
        cwd=fspath(build_path),
    )

    if configuration.platform != "win32":
        build_shims(configuration, qt_paths, build_path, plugins, make=command)

    return build_path


def install_qt(configuration):
    report_and_check_call(
        command=[
            sys.executable,
            "-m",
            "aqt",
            "install-qt",
            "--outputdir",
            configuration.qt_path.resolve(),
            configuration.qt_host,
            "desktop",
            configuration.qt_version,
            configuration.architecture,
        ],
    )
