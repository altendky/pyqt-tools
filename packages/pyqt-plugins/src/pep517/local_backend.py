import os

import setuptools.build_meta

build_wheel = setuptools.build_meta.build_wheel
build_sdist = setuptools.build_meta.build_sdist
prepare_metadata_for_build_wheel = (
    setuptools.build_meta.prepare_metadata_for_build_wheel
)
get_requires_for_build_sdist = setuptools.build_meta.get_requires_for_build_sdist


requirements = {
    "attrs": "",
    # Unreleased, for Qt 6.11+ on Windows: https://github.com/miurahr/aqtinstall/pull/1000
    "aqtinstall": " @ git+https://github.com/miurahr/aqtinstall@4c759852b1108cc801d8e24979136b895b5155d4",
    # != 0.10.0 for https://github.com/miurahr/py7zr/issues/252
    "py7zr": "!= 0.10.0",
    "importlib-metadata": "",
    "hyperlink": "",
    "macholib": "",
    "pylddwrap": "",
    "PyQt-builder": "",
    "requests": "",
    "setuptools": "",
    "sip": "",
    "tenacity": "",
    "wheel": "",
}


overrides = dict(
    sorted(
        {
            (5, 14): {
                "PyQt-builder": "==1.3.1",
                "sip": "==5.2.0",
            },
        }.items()
    )
)


def pick_overrides(version, overrides):
    dicts = []

    for v, d in overrides.items():
        if v == version[: len(v)]:
            dicts.append(d)

    return dicts


def to_list(*dicts):
    merged = {}
    for d in dicts:
        merged.update(d)

    return [package + more for package, more in merged.items()]


def get_requires_for_build_wheel(config_settings=None):
    # TODO: get this in via config_settings maybe
    version = tuple(int(v) for v in os.environ.get("PYQT_VERSION", "6.0.2").split("."))

    dicts = [
        requirements,
        *pick_overrides(version=version, overrides=overrides),
    ]

    return to_list(*dicts)
