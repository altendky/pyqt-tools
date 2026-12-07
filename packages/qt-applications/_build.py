import faulthandler

faulthandler.enable()

import hashlib
import inspect
import itertools
import os
import pathlib
import platform
import shlex
import shutil
import subprocess
import sys
import tempfile
import traceback
import typing
import xml.etree.ElementTree

import attr
import hyperlink
import lddwrap
import py7zr
import requests
import setuptools.command.build_py

fspath = getattr(os, "fspath", str)


class BuildPy(setuptools.command.build_py.build_py):
    def build_packages(self):
        super().build_packages()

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

# Matches qt_applications._library_executables_variable.
library_executables_variable = "QT_APPLICATIONS_LIBRARY_EXECUTABLES"

# platform_names = {
#     32: 'win32',
#     64: 'win_amd64'
# }
# try:
#     platform_name = platform_names[bits]
# except KeyError:
#     raise Exception(
#         'Bit depth {bits} not recognized {options}'.format(
#             bits=bits,
#             options=platform_names.keys(),
#         ),
#     )


# @attr.s(frozen=True)
# class Application:
#     original_path = attr.ib()
#     relative_path = attr.ib()
#     file_name = attr.ib()
#     identifier = attr.ib()
#
#     @classmethod
#     def build(cls, path, relative_path):
#         return cls(
#             original_path=path,
#             relative_path=relative_path,
#             file_name=path.name,
#             identifier=path.stem.replace('-', '_'),
#         )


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

    def linux_less_specific_so_target(self: T) -> T:
        destination = self.destination

        if ".so." in destination.name:
            marker = ".so."
            index = destination.name.find(marker)
            index = destination.name.find(".", index + len(marker))
            less_specific = destination.with_name(destination.name[:index])

            if destination != less_specific:
                return attr.evolve(self, destination=less_specific)

        return self

    def copy(self, destination_root: pathlib.Path) -> None:
        destination = destination_root / self.destination
        destination.parent.mkdir(parents=True, exist_ok=True)

        src = fspath(self.source)
        dst = fspath(destination)
        print(f"copying:\n    {src}\n    {dst}")
        shutil.copy(src=src, dst=dst)


# @attr.s(frozen=True)
# class DirectoryCopyAction:
#     source = attr.ib()
#     destination = attr.ib() # including target root directory name, relative
#
#     def copy(self, destination_root: pathlib.Path) -> None:
#         destination = destination_root / self.destination
#         destination.mkdir(parents=True, exist_ok=True)
#
#         shutil.copytree(
#             src=self.source,
#             dst=destination,
#             dirs_exist_ok=True,
#         )


def create_script_function_name(path: pathlib.Path):
    return path.stem.replace("-", "_")


def linuxdeployqt_substitute_list_source(
    target,
) -> list[pathlib.Path]:
    try:
        paths = [
            dependency.path
            for dependency in lddwrap.list_dependencies(
                path=target,
            )
            if dependency.path is not None
        ]
    except RuntimeError as e:
        if "Failed to ldd external" not in str(e):
            raise

        paths = []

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


@attr.s(frozen=True)
class LinuxExecutable:
    original_path = attr.ib()
    relative_path = attr.ib()
    executable_relative_path = attr.ib()
    path_name = attr.ib()
    script_function_name = attr.ib()
    copy_actions = attr.ib()

    @classmethod
    def from_path(
        cls: type[T],
        path: pathlib.Path,
        reference_path: pathlib.Path,
    ) -> T:
        relative_path = path.resolve().relative_to(reference_path)
        copy_actions = linux_executable_copy_actions(
            source_path=path,
            reference_path=reference_path,
        )

        return cls(
            original_path=path,
            relative_path=relative_path,
            executable_relative_path=relative_path,
            path_name=path.name,
            script_function_name=create_script_function_name(path=path),
            copy_actions=copy_actions,
        )

    @classmethod
    def list_from_directory(
        cls: type[T],
        directory: pathlib.Path,
        reference_path: pathlib.Path,
    ) -> list[T]:
        applications = []

        for path in directory.iterdir():
            if not path.is_file() or path.suffix != "":
                print(f"skipping: {path}")
                continue

            try:
                application = cls.from_path(
                    path=path,
                    reference_path=reference_path,
                )
            except DependencyCollectionError:
                print(f"failed: {path}")
                continue

            print(f"including: {path}")
            applications.append(application)

        return applications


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


@attr.s(frozen=True)
class Win32Executable:
    original_path = attr.ib()
    relative_path = attr.ib()
    executable_relative_path = attr.ib()
    path_name = attr.ib()
    script_function_name = attr.ib()
    copy_actions = attr.ib()

    @classmethod
    def from_path(
        cls: type[T],
        path: pathlib.Path,
        reference_path: pathlib.Path,
        windeployqt: pathlib.Path,
    ) -> T:
        relative_path = path.resolve().relative_to(reference_path.resolve())
        copy_actions = win32_executable_copy_actions(
            source_path=path,
            reference_path=reference_path,
            windeployqt=windeployqt,
        )

        return cls(
            original_path=path,
            relative_path=relative_path,
            executable_relative_path=relative_path,
            path_name=path.name,
            script_function_name=create_script_function_name(path=path),
            copy_actions=copy_actions,
        )

    @classmethod
    def list_from_directory(
        cls: type[T],
        directory: pathlib.Path,
        reference_path: pathlib.Path,
        windeployqt: pathlib.Path,
    ) -> list[T]:
        applications = []

        for path in directory.iterdir():
            if not path.is_file() or path.suffix != ".exe":
                print(f"skipping: {path}")
                continue

            try:
                application = cls.from_path(
                    path=path, reference_path=reference_path, windeployqt=windeployqt
                )
            except DependencyCollectionError:
                print(f"failed: {path}")
                continue

            print(f"including: {path}")
            applications.append(application)

        return applications


def is_not_framework_symlink(path: pathlib.Path) -> bool:
    # A framework's top-level library is a symlink into Versions/A, which is
    # copied itself.  Wheels can't hold symlinks, so copying it would duplicate
    # the library, and everything loads the library from Versions/A anyway.
    return not (
        path.is_symlink()
        and any(parent.suffix == ".framework" for parent in path.parents)
    )


def is_not_development_file(path: pathlib.Path, lib_path: pathlib.Path) -> bool:
    # Files for building against Qt, which the applications don't use.
    relative_path = path.relative_to(lib_path)
    return not (
        relative_path.parts[0] in {"cmake", "metatypes", "pkgconfig"}
        or relative_path.suffix in {".la", ".prl"}
        or any(
            part == "Headers" or part.startswith("objects-")
            for part in relative_path.parts
        )
    )


def is_darwin_runtime_library_file(lib_path: pathlib.Path):
    def filter(path: pathlib.Path) -> bool:
        return is_not_framework_symlink(path) and is_not_development_file(
            path=path, lib_path=lib_path
        )

    return filter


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
            filter=is_darwin_runtime_library_file(lib_path=lib_path),
        ),
    }

    return actions


@attr.s(frozen=True)
class DarwinExecutable:
    # The single-file ones

    original_path = attr.ib()
    relative_path = attr.ib()
    executable_relative_path = attr.ib()
    path_name = attr.ib()
    script_function_name = attr.ib()
    copy_actions = attr.ib()

    @classmethod
    def from_path(
        cls: type[T],
        path: pathlib.Path,
        reference_path: pathlib.Path,
        lib_path: pathlib.Path,
    ) -> T:
        relative_path = path.resolve().relative_to(reference_path)
        copy_actions = darwin_executable_copy_actions(
            source_path=path,
            reference_path=reference_path,
            lib_path=lib_path,
        )

        return cls(
            original_path=path,
            relative_path=relative_path,
            executable_relative_path=relative_path,
            path_name=path.name,
            script_function_name=create_script_function_name(path=path),
            copy_actions=copy_actions,
        )

    @classmethod
    def list_from_directory(
        cls: type[T],
        directory: pathlib.Path,
        reference_path: pathlib.Path,
        lib_path: pathlib.Path,
    ) -> list[T]:
        applications = []

        for path in directory.iterdir():
            if not path.is_file() or path.suffix != "":
                print(f"skipping: {path}")
                continue

            try:
                application = cls.from_path(
                    path=path,
                    reference_path=reference_path,
                    lib_path=lib_path,
                )
            except DependencyCollectionError:
                print(f"failed: {path}")
                continue

            print(f"including: {path}")
            applications.append(application)

        return applications


def darwin_dot_app_copy_actions(
    source_path: pathlib.Path,
    reference_path: pathlib.Path,
    # TODO: doesn't seem like we should generally need this?  but maybe?
    lib_path: pathlib.Path,
) -> set[FileCopyAction]:
    actions = {
        *FileCopyAction.from_tree_path(
            source=source_path,
            root=reference_path,
        ),
        *FileCopyAction.from_tree_path(
            source=lib_path,
            root=reference_path,
            filter=is_darwin_runtime_library_file(lib_path=lib_path),
        ),
    }

    return actions


@attr.s(frozen=True)
class DarwinDotApp:
    # The *.app directory-file ones

    original_path = attr.ib()
    relative_path = attr.ib()
    executable_relative_path = attr.ib()
    path_name = attr.ib()
    script_function_name = attr.ib()
    copy_actions = attr.ib(factory=list)

    @classmethod
    def from_path(
        cls: type[T],
        path: pathlib.Path,
        reference_path: pathlib.Path,
        lib_path: pathlib.Path,
    ) -> T:
        relative_path = path.resolve().relative_to(reference_path)
        copy_actions = darwin_dot_app_copy_actions(
            source_path=path,
            reference_path=reference_path,
            lib_path=lib_path,
        )

        return cls(
            original_path=path,
            relative_path=relative_path,
            executable_relative_path=relative_path,
            path_name=path.name,
            script_function_name=create_script_function_name(path=path),
            copy_actions=copy_actions,
        )

    @classmethod
    def list_from_directory(
        cls: type[T],
        directory: pathlib.Path,
        reference_path: pathlib.Path,
        lib_path: pathlib.Path,
    ) -> list[T]:
        applications = []

        for path in directory.iterdir():
            if not path.is_dir() or path.suffix != ".app":
                print(f"skipping: {path}")
                continue

            try:
                application = cls.from_path(
                    path=path,
                    reference_path=reference_path,
                    lib_path=lib_path,
                )
            except DependencyCollectionError:
                print(f"failed: {path}")
                continue

            print(f"including: {path}")
            applications.append(application)

        return applications


AnyApplication = DarwinExecutable | DarwinDotApp | Win32Executable

application_types_by_platform = {  # typing.Dict[str, typing.List[AnyApplication]]
    "linux": [LinuxExecutable],
    "win32": [Win32Executable],
    "darwin": [DarwinExecutable, DarwinDotApp],
}


def is_script(path: pathlib.Path) -> bool:
    if not path.is_file():
        return False

    with path.open("rb") as f:
        return f.read(2) == b"#!"


@attr.s(frozen=True)
class QtPaths:
    compiler = attr.ib()
    conf = attr.ib()
    bin = attr.ib()
    lib = attr.ib()
    translation = attr.ib()
    qmake = attr.ib()
    windeployqt = attr.ib()
    applications = attr.ib()
    plugins = attr.ib()

    @classmethod
    def build(
        cls,
        base,
        version,
        compiler,
        platform_,
    ):
        if (
            tuple(int(s) for s in version.split(".")) >= (6, 1, 2)
            and platform_ == "darwin"
        ):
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

        # Qt 6 keeps tools such as uic and rcc in libexec on Linux and macOS.
        libexec_path = compiler_path / "libexec"
        application_directories = [
            directory for directory in [bin_path, libexec_path] if directory.is_dir()
        ]
        application_types = application_types_by_platform[platform_]
        applications = [
            application
            for application in itertools.chain.from_iterable(
                application_type.list_from_directory(
                    directory=directory,
                    reference_path=compiler_path,
                    **extras,
                )
                for directory in application_directories
                for application_type in application_types
            )
            # libexec also has scripts for Qt's own build system.
            if not (
                application.original_path.parent == libexec_path
                and is_script(application.original_path)
            )
        ]

        return cls(
            compiler=compiler_path,
            conf=bin_path.joinpath("qt.conf"),
            bin=bin_path,
            lib=lib_path,
            translation=translation_path,
            qmake=(bin_path / "qmake").with_suffix(qmake_suffix),
            windeployqt=windeployqt,
            applications=applications,
            plugins=compiler_path / "plugins",
        )


def filtered_applications(
    applications: typing.Iterable[AnyApplication],
    filter: typing.Callable[[pathlib.Path], bool] = lambda path: True,
) -> list[AnyApplication]:
    results = []

    for application in applications:
        print(f"\n\nChecking: {application.path_name}")

        if any(
            filter(copy_action.destination) for copy_action in application.copy_actions
        ):
            print("    skipped")
            continue

        results.append(application)

    return results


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

        return cls(
            qt_version=qt_version,
            qt_path=build_path / "qt",
            qt_architecture=qt_architecture,
            qt_compiler=qt_compiler,
            qt_host=qt_host,
            platform=platform,
            architecture=qt_architecture,
            build_path=build_path,
            download_path=build_path / "downloads",
            package_path=package_path,
        )

    def create_directories(self):
        for path in [
            self.qt_path,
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


# def save_linuxdeployqt(version, directory):
#     url = hyperlink.URL(
#         scheme='https',
#         host='github.com',
#         path=(
#             'probonopd',
#             'linuxdeployqt',
#             'releases',
#             'download',
#             str(version),
#             'linuxdeployqt-{version}-x86_64.AppImage'.format(version=version),
#         ),
#     )
#
#     directory.mkdir(parents=True, exist_ok=True)
#     path = directory / url.path[-1]
#
#     with path.open('wb') as file:
#         get_down(file=file, url=url)
#
#     st = os.stat(path)
#     path.chmod(st.st_mode | stat.S_IXUSR)
#
#     return path


# def write_setup_cfg(directory):
#     setup_cfg_path = directory / 'setup.cfg'
#
#     python_tag = 'cp{major}{minor}'.format(
#         major=sys.version_info[0],
#         minor=sys.version_info[1],
#     )
#
#     setup_cfg_path.write_text(textwrap.dedent('''\
#         [bdist_wheel]
#         python-tag = {python_tag}
#         plat-name = {platform_name}
#     ''').format(python_tag=python_tag, platform_name=platform_name))


@attr.s
class LinuxPlugin:
    original_path = attr.ib()
    relative_path = attr.ib()
    copy_actions = attr.ib()

    @classmethod
    def from_path(
        cls: type[T],
        path: pathlib.Path,
        reference_path: pathlib.Path,
    ) -> T:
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
    def from_path(
        cls: type[T],
        path: pathlib.Path,
        reference_path: pathlib.Path,
        windeployqt: pathlib.Path,
    ) -> T:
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
    def from_path(
        cls: type[T],
        path: pathlib.Path,
        reference_path: pathlib.Path,
        lib_path: pathlib.Path,
    ) -> T:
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
        prefix="qt_applications-",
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
    checkpoint("Install Qt")
    install_qt(configuration=configuration)

    checkpoint("Define Paths")
    qt_paths = QtPaths.build(
        base=configuration.qt_path,
        version=configuration.qt_version,
        compiler=configuration.qt_compiler,
        platform_=configuration.platform,
    )

    destinations = Destinations.build(package_path=configuration.package_path)

    checkpoint("Create Directories")
    destinations.create_directories()

    checkpoint("Select Applications")

    def exclude_webengine_filter(path):
        return "webengine" in fspath(path).casefold() and path.suffix not in (
            ".qm",
            ".cmake",
        )

    applications = filtered_applications(
        applications=qt_paths.applications,
        filter=exclude_webengine_filter,
    )

    print(" ---- start all applications:")
    for application in applications:
        print(application.path_name)
    print(" ---- end all applications:")

    checkpoint("Define Plugins")
    # Every plugin, except QtWebEngine's, which isn't included.  See
    # docs/qt-applications.md.
    all_plugin_paths = [
        path
        for path in sorted(qt_paths.plugins.glob("*/*"))
        if path.suffix in {".dll", ".dylib", ".so"}
        and "webengine" not in path.name.casefold()
    ]

    checkpoint("Define QML Imports")
    # Every QML module, except QtWebEngine's, without build leftovers.
    qml_path = qt_paths.compiler.joinpath("qml")
    if not qml_path.is_dir():
        raise Exception(f"Missing QML directory: {qml_path}")
    qml_file_paths = []
    for path in sorted(qml_path.rglob("*")):
        relative_path = path.relative_to(qml_path)
        if (
            path.is_dir()
            or "webengine" in relative_path.as_posix().casefold()
            or relative_path.suffix in {".a", ".lib", ".pdb", ".prl"}
            or any(
                part.startswith("objects-") or part.endswith(".dSYM")
                for part in relative_path.parts
            )
        ):
            continue
        if relative_path.suffix in {".dll", ".dylib", ".so"}:
            # Plugins, which need their libraries copied too.
            all_plugin_paths.append(path)
        else:
            qml_file_paths.append(path)

    if configuration.platform == "win32":
        stems = [path.stem for path in all_plugin_paths]
        plugin_paths = [
            path
            for path in all_plugin_paths
            if not (path.stem.endswith("d") and path.stem[:-1] in stems)
        ]
    else:
        plugin_paths = all_plugin_paths

    plugin_type = {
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

    plugins = [
        plugin_type.from_path(
            path=path,
            reference_path=qt_paths.compiler,
            **extras,
        )
        for path in plugin_paths
    ]

    checkpoint("Build Application And Platform Plugin Copy Actions")
    copy_actions = {
        *itertools.chain.from_iterable(
            application.copy_actions for application in applications
        ),
        *itertools.chain.from_iterable(plugin.copy_actions for plugin in plugins),
        *(
            FileCopyAction.from_path(
                source=path,
                root=qt_paths.compiler,
            )
            for path in filtered_relative_to(
                base=qt_paths.compiler,
                paths=qt_paths.translation.glob("*.qm"),
            )
        ),
        *(
            FileCopyAction.from_path(
                source=path,
                root=qt_paths.compiler,
            )
            for path in qml_file_paths
        ),
        # Linguist's phrase books.
        *(
            FileCopyAction.from_path(
                source=path,
                root=qt_paths.compiler,
            )
            for path in qt_paths.compiler.joinpath("phrasebooks").glob("*.qph")
        ),
    }

    if configuration.platform == "linux":
        copy_actions = {
            action.linux_less_specific_so_target() for action in copy_actions
        }
    elif configuration.platform == "darwin":
        copy_actions = {
            action
            for action in copy_actions
            if action.destination.suffix not in {".a", ".dSYM"}
        }

    checkpoint("Write Applications dict")
    applications_py = destinations.package / "_applications.py"

    write_application_dict(
        python_source_path=applications_py,
        applications=applications,
    )

    all_copy_actions = {
        destinations.qt: copy_actions,
        destinations.package: set(),
        destinations.qt_bin: set(),
    }

    # Designer runs the first uic it finds in the LibraryExecutables paths.
    # Naming a directory in this variable puts it ahead of Qt's own, so that
    # pyqt-tools can supply a uic that generates PyQt code.  qt.conf supports
    # $(VARIABLE) placeholders in Qt 6.8 and later.
    qt_version = tuple(int(s) for s in configuration.qt_version.split("."))
    library_executables_line = (
        f"LibraryExecutables = $({library_executables_variable})"
        if qt_version >= (6, 8)
        else None
    )

    if configuration.platform != "win32" and library_executables_line is not None:
        lines = [
            # Add to Qt's own paths rather than replacing them.
            "[Config]",
            "MergeQtConf = true",
            "",
            "[Paths]",
            library_executables_line,
        ]
        qt_conf_root = configuration.build_path.joinpath("qt_conf")
        if configuration.platform == "darwin":
            # Designer reads qt.conf from its bundle's resources.
            qt_conf_relative = pathlib.Path("Designer.app", "Contents", "Resources")
        else:
            qt_conf_relative = pathlib.Path()
        qt_conf_source = qt_conf_root.joinpath(qt_conf_relative, "qt.conf")
        qt_conf_source.parent.mkdir(parents=True, exist_ok=True)

        with qt_conf_source.open("w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines))

        all_copy_actions[destinations.qt_bin].add(
            FileCopyAction.from_path(
                source=qt_conf_source,
                root=qt_conf_root,
            )
        )

    if configuration.platform == "win32":
        lines = [
            "[Paths]",
            "prefix = ../",
        ]
        if library_executables_line is not None:
            lines.append(library_executables_line)
        qt_conf_source = configuration.build_path.joinpath("qt.conf")

        with qt_conf_source.open("w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines))

        all_copy_actions[destinations.qt_bin].add(
            FileCopyAction.from_path(
                source=qt_conf_source,
                root=qt_conf_source.parent,
            )
        )

        msvc_dir = configuration.build_path.joinpath("msvc_runtime")
        msvc_dir.mkdir(parents=True, exist_ok=True)

        all_copy_actions[destinations.qt_bin].update(
            msvc_copy_actions(target=msvc_dir),
        )

    checkpoint("Execute Copy Actions")
    for reference, actions in all_copy_actions.items():
        for action in actions:
            retries = 4
            for attempt in itertools.count():
                try:
                    action.copy(destination_root=reference)
                except OSError as e:
                    print(
                        f"attempt ({attempt + 1}/{retries + 1}): {type(e).__name__}: {e!s}"
                    )
                    if attempt >= retries:
                        raise
                else:
                    break

    if configuration.platform == "darwin":
        checkpoint("Thin To This Architecture")
        thin_darwin_files(root=destinations.package, architecture=machine)


fat_macho_magics = {b"\xca\xfe\xba\xbe", b"\xca\xfe\xba\xbf"}


def thin_darwin_files(root: pathlib.Path, architecture: str):
    # Qt 6's macOS binaries are universal.  Keeping only the architecture the
    # wheel is built on keeps it under PyPI's file size limit.  See
    # docs/qt-applications.md.
    for path in sorted(root.rglob("*")):
        if path.is_symlink() or not path.is_file():
            continue
        with path.open("rb") as file:
            magic = file.read(4)
        if magic in fat_macho_magics:
            subprocess.run(
                ["lipo", path, "-thin", architecture, "-output", path],
                check=True,
            )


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
            stderr=subprocess.PIPE,
            # ugh, 3.5
            # encoding='utf-8',
        )
    except subprocess.CalledProcessError as e:
        if "does not seem to be a Qt executable" in e.stderr.decode("utf-8"):
            # This can happen with some utilities like
            # `rcc.exe`, which we still want to include.
            return []

        raise DependencyCollectionError(target) from e

    paths = [
        pathlib.Path(line)
        # re: .decode...  ugh, 3.5
        for line in process.stdout.decode("utf-8").splitlines()
    ]

    return [path for path in paths if path.name != "qt_en.qm" and not path.is_dir()]


# Add-on modules that neither PyQt nor PySide provides, so not included, along
# with QtWebEngine.  See docs/qt-applications.md.
excluded_modules = {
    "qtgrpc",
    "qtlanguageserver",
    "qtopenapi",
    "qttasktree",
    "qtwebengine",
    "qtwebglplugin",
}

# Qt 6 keeps these in their own parts of Qt's repository, which aqt doesn't
# install from yet.  See https://github.com/miurahr/aqtinstall/issues/1062 and
# https://github.com/miurahr/aqtinstall/pull/1060.
separate_repository_modules = ["qt3d", "qtlocation"]


def install_qt(configuration):
    # Every add-on module PyQt or PySide provides, without debug information.
    # See docs/qt-applications.md.
    listing = subprocess.run(
        [
            sys.executable,
            "-m",
            "aqt",
            "list-qt",
            configuration.qt_host,
            "desktop",
            "--modules",
            configuration.qt_version,
            configuration.architecture,
        ],
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    )
    listed_modules = listing.stdout.split()
    modules = [
        module
        for module in listed_modules
        if "debug" not in module and module.partition("@")[0] not in excluded_modules
    ]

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
            "--modules",
            *modules,
        ],
    )

    if configuration.qt_version.startswith("6."):
        for module in separate_repository_modules:
            if module not in listed_modules:
                install_separate_repository_module(
                    configuration=configuration, module=module
                )


def install_separate_repository_module(configuration, module):
    host = {
        "linux": "linux_x64",
        "linux_arm64": "linux_arm64",
        "mac": "mac_x64",
        "windows": "windows_x86",
    }[configuration.qt_host]
    version = configuration.qt_version.replace(".", "")
    base = f"https://download.qt.io/online/qtsdkrepository/{host}/desktop/qt6_{version}"
    # Windows names the compiler too, such as qt6_6121_msvc2022_64_qt3d.
    compiler = configuration.architecture.removeprefix("win64_")
    for repository_name in [
        f"qt6_{version}_{module}",
        f"qt6_{version}_{compiler}_{module}",
    ]:
        repository = f"{base}/{repository_name}"
        response = requests.get(f"{repository}/Updates.xml", timeout=60)
        if response.status_code != 404:
            break
    response.raise_for_status()

    package_name = f"qt.qt6.{version}.addons.{module}.{configuration.architecture}"
    root = xml.etree.ElementTree.fromstring(response.content)
    [package] = [
        package
        for package in root.iter("PackageUpdate")
        if package.findtext("Name") == package_name
    ]
    package_version = package.findtext("Version")
    operations = [
        operation
        for operation in package.iter("Operation")
        if operation.get("name") == "Extract"
    ]
    if len(operations) == 0:
        raise Exception(f"No archives found for {package_name}")
    for operation in operations:
        target, archive = [argument.text for argument in operation.iter("Argument")]
        target = target.replace("@TargetDir@", fspath(configuration.qt_path.resolve()))
        url = f"{repository}/{package_name}/{package_version}{archive}"
        print(f"\nInstalling {url} to {target}")

        response = requests.get(f"{url}.sha256", timeout=60)
        response.raise_for_status()
        expected_hash = response.text.split()[0]
        response = requests.get(url, timeout=600)
        response.raise_for_status()
        actual_hash = hashlib.sha256(response.content).hexdigest()
        if actual_hash != expected_hash:
            raise Exception(f"{url} has SHA-256 {actual_hash}, not {expected_hash}")

        with tempfile.TemporaryDirectory() as directory:
            archive_path = pathlib.Path(directory, archive)
            archive_path.write_bytes(response.content)
            with py7zr.SevenZipFile(archive_path) as seven_zip:
                seven_zip.extractall(path=target)


def write_application_dict(
    python_source_path: pathlib.Path,
    applications: list[AnyApplication],
) -> None:
    with python_source_path.open(newline="") as f:
        f.read()
        newlines = identify_preferred_newlines(f)
    with python_source_path.open("a", newline=newlines) as f:
        f.write("application_paths = {\n")

        for application in sorted(applications, key=lambda a: a.path_name):
            f.write(
                f"    {application.original_path.stem.lower()!r}: {application.relative_path.as_posix()!r},\n"
            )

        f.write("}\n")


def msvc_copy_actions(target: pathlib.Path) -> list[FileCopyAction]:
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--target",
            fspath(target),
            "msvc-runtime",
        ],
        check=True,
    )

    scripts = target.joinpath("Scripts")

    copy_actions = [
        FileCopyAction.from_path(source=path.absolute(), root=scripts)
        for path in scripts.glob("*.[Dd][Ll][Ll]")
    ]

    return copy_actions
