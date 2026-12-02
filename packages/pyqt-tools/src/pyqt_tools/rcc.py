"""Qt's rcc, with Python output that imports PyQt rather than PySide.

PyQt 6 has no pyrcc, and Qt's rcc generates Python that imports PySide.  This
runs Qt's rcc, generating Python unless another generator is chosen, and
changes the PySide imports in the generated code to PyQt.
"""

import os
import pathlib
import subprocess
import sys

import parso

from . import _import_it, major

qt_tools = _import_it("qt_tools")

generator_options = {"-g", "--generator"}
output_options = {"-o", "--output"}
python_generators = {"python", "python2"}
pyside_names = {"PySide2", "PySide6"}


def option_value(arguments, names):
    """Return the last value given for the named option, or None."""
    value = None
    remaining = iter(arguments)

    for argument in remaining:
        if argument == "--":
            break

        if argument in names:
            value = next(remaining, None)
            continue

        name, equals, given = argument.partition("=")
        if equals and name.startswith("--") and name in names:
            value = given

    return value


def pyqt_code(code):
    """Return the code with top-level PySide imports changed to PyQt.

    The code is parsed into a concrete syntax tree so that only import
    statements change, and not, for example, the same text inside a resource.
    """
    module = parso.parse(code, version="3.11")

    for statement in module.children:
        nodes = statement.children if statement.type == "simple_stmt" else [statement]

        for node in nodes:
            if node.type != "import_from":
                continue

            imported = node.children[1]
            if imported.type == "dotted_name":
                imported = imported.children[0]

            if imported.type == "name" and imported.value in pyside_names:
                imported.value = f"PyQt{major}"

    return module.get_code()


def pyqt_output(output):
    # Qt's rcc writes ASCII, and Latin-1 keeps any other bytes as they are.
    return pyqt_code(output.decode("latin-1")).encode("latin-1")


def run(arguments):
    if option_value(arguments, generator_options) is None:
        arguments = ["--generator", "python", *arguments]

    command = [*qt_tools.create_command_elements(name="rcc"), *arguments]
    environment = qt_tools.create_environment(os.environ)

    generates_python = (
        option_value(arguments, generator_options) in python_generators
        # A binary resource file holds the resources' raw contents.
        and "--binary" not in arguments
    )
    if not generates_python:
        return subprocess.call(command, env=environment)

    output_path = option_value(arguments, output_options)

    if output_path is None or output_path == "-":
        completed_process = subprocess.run(
            command,
            env=environment,
            stdout=subprocess.PIPE,
        )
        sys.stdout.buffer.write(pyqt_output(completed_process.stdout))
        sys.stdout.buffer.flush()
        return completed_process.returncode

    return_code = subprocess.call(command, env=environment)

    if return_code == 0:
        path = pathlib.Path(output_path)
        path.write_bytes(pyqt_output(path.read_bytes()))

    return return_code
