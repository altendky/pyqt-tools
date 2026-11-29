import os
import runpy

import setuptools

import _build
import local_backend

qt_tools_wrapper_version = runpy.run_path("src/qt_tools/_version.py")["__version__"]
qt_tools_version = f"{local_backend.qt_version}.{qt_tools_wrapper_version}"


with open("README.rst") as f:
    readme = f.read()

# TODO: CAMPid 98743987416764218762139847764318798
qt_major_version = os.environ["QT_VERSION"].partition(".")[0]


if qt_major_version == "5":
    replacements = [
        ["qt6", "qt5"],
        ["Qt6", "Qt5"],
        ["Qt6", "Qt 5"],
        ["6.4", "5.15"],
    ]
    for a, b in replacements:
        readme = readme.replace(a, b)


distribution_name = f"qt{qt_major_version}-tools"
import_name = distribution_name.replace("-", "_")


setuptools.setup(
    name=distribution_name,
    description=f"Wrappers for the raw Qt programs from qt{qt_major_version}-applications",
    long_description=readme,
    long_description_content_type="text/x-rst",
    url="https://github.com/altendky/pyqt-tools",
    author="Kyle Altendorf",
    author_email="sda@fstab.net",
    license="LGPLv3",
    classifiers=[
        # complete classifier list: https://pypi.org/pypi?%3Aaction=list_classifiers
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: GNU Lesser General Public License v3 (LGPLv3)",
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
    cmdclass={"build_py": _build.BuildPy},
    packages=[
        package.replace("qt_", f"qt{qt_major_version}_")
        for package in setuptools.find_packages("src")
    ],
    package_dir={import_name: "src/qt_tools"},
    version=qt_tools_version,
    include_package_data=True,
    python_requires=">=3.11",
    install_requires=[
        local_backend.qt_applications_requirement,
        "click",
    ],
    entry_points={
        "console_scripts": [
            f"qt{qt_major_version}-tools = qt{qt_major_version}_tools.entrypoints:main"
        ],
    },
)
