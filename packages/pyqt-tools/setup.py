import os
import re
import runpy

import setuptools


class InvalidVersionError(Exception):
    pass


def pad_version(v, segment_count=3):
    split = v.split(".")

    if len(split) > segment_count:
        raise InvalidVersionError(f"{v} has more than three segments")

    return ".".join(split + ["0"] * (segment_count - len(split)))


# TODO: really doesn't seem quite proper here and probably should come
#       in some other way?
pyqt_version = pad_version(os.environ.setdefault("PYQT_VERSION", "6.1.0"))
qt_version = pad_version(os.environ.setdefault("QT_VERSION", "6.1.0"))
pyqt_major_version = pyqt_version.partition(".")[0]


pyqt_tools_wrapper_version = runpy.run_path("src/pyqt_tools/_version.py")["__version__"]
pyqt_tools_version = f"{pyqt_version}.{pyqt_tools_wrapper_version}"


# Inclusive of the lower bound and exclusive of the upper
pyqt_plugins_wrapper_range = ["2.2", "4"]

pyqt_plugins_version_format = ">={pyqt}.{wrapper[0]}, <{pyqt}.{wrapper[1]}"
pyqt_plugins_version_specifier = pyqt_plugins_version_format.format(
    pyqt=pyqt_version,
    wrapper=pyqt_plugins_wrapper_range,
)

qt_tools_wrapper_range = ["1.2", "3"]

qt_tools_version_format = ">={qt}.{wrapper[0]}, <{qt}.{wrapper[1]}"
qt_tools_version_specifier = qt_tools_version_format.format(
    qt=qt_version,
    wrapper=qt_tools_wrapper_range,
)


with open("README.rst") as f:
    readme = f.read()

if pyqt_major_version == "5":
    # The README's install commands name the Qt 6 PyQt version.
    install_version = re.search(r"~=([0-9.]+)", readme)[1]
    pyqt_minor_version = ".".join(pyqt_version.split(".")[:2])
    replacements = [
        ["qt6", "qt5"],
        ["Qt6", "Qt5"],
        ["Qt6", "Qt 5"],
        [f"~={install_version}", f"~={pyqt_minor_version}"],
        ["pyuic6", "pyuic5"],
    ]
    for a, b in replacements:
        readme = readme.replace(a, b)


distribution_name = f"pyqt{pyqt_major_version}-tools"
import_name = distribution_name.replace("-", "_")


setuptools.setup(
    name=distribution_name,
    description="PyQt Designer and QML plugins",
    long_description=readme,
    long_description_content_type="text/x-rst",
    url="https://github.com/altendky/pyqt-tools",
    author="Kyle Altendorf",
    author_email="sda@fstab.net",
    license="GPLv3",
    classifiers=[
        # complete classifier list: https://pypi.org/pypi?%3Aaction=list_classifiers
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: GNU General Public License v3 (GPLv3)",
        "Operating System :: POSIX :: Linux",
        "Operating System :: MacOS :: MacOS X",
        "Operating System :: Microsoft :: Windows",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Programming Language :: Python :: 3.13",
        "Programming Language :: Python :: 3.14",
        "Programming Language :: Python :: 3.15",
        "Topic :: Software Development",
        "Topic :: Utilities",
    ],
    packages=[
        package.replace("pyqt_tools", import_name)
        for package in setuptools.find_packages("src")
    ],
    package_dir={import_name: "src/pyqt_tools"},
    version=pyqt_tools_version,
    include_package_data=True,
    python_requires=">=3.11",
    install_requires=[
        "click",
        "parso>=0.8.3",
        "python-dotenv",
        f"qt{pyqt_major_version}-tools{qt_tools_version_specifier}",
    ],
    extras_require={
        "pyqt": [
            f"pyqt{pyqt_major_version}=={pyqt_version}",
        ],
        "plugins": [
            f"pyqt{pyqt_major_version}-plugins{pyqt_plugins_version_specifier}",
        ],
    },
    entry_points={
        "console_scripts": [
            f"pyqt{pyqt_major_version}-tools = pyqt{pyqt_major_version}_tools.entrypoints:main",
            f"pyqt{pyqt_major_version}-tools-uic = pyqt{pyqt_major_version}_tools.uic:main",
        ],
        "gui_scripts": [
            f"pyqt{pyqt_major_version}-toolsw = pyqt{pyqt_major_version}_tools.entrypoints:main",
        ],
    },
)
