==========
pyqt-tools
==========


|PyPI| |Pythons| |GitHub|

The PyQt6 wheels do not provide tools such as Qt Designer that were included in
the old binary installers. This package aims to provide those in a separate
package which is useful for developers while the official PyQt6 wheels stay
focused on fulfilling the dependencies of PyQt6 applications.

The explanations below use Windows paths.  Adjust them accordingly on Linux
and macOS.

.. |PyPI| image:: https://img.shields.io/pypi/v/pyqt6-tools.svg
   :alt: PyPI version
   :target: https://pypi.org/project/pyqt6-tools/

.. |Pythons| image:: https://img.shields.io/pypi/pyversions/pyqt6-tools.svg
   :alt: supported Python versions
   :target: https://pypi.org/project/pyqt6-tools/

.. |GitHub| image:: https://img.shields.io/github/last-commit/altendky/pyqt-tools/main.svg
   :alt: source on GitHub
   :target: https://github.com/altendky/pyqt-tools

-------
Support
-------

Each release is built for one Qt and PyQt version of each major version, for
every Python version and platform below.

.. list-table::
   :header-rows: 1
   :stub-columns: 1

   * -
     - Qt 5
     - Qt 6
   * - Qt
     - 5.15.2
     - 6.12.1
   * - PyQt
     - 5.15.11
     - 6.12.1
   * - Python
     - 3.11 to 3.15
     - 3.11 to 3.15
   * - Linux x86_64
     - yes
     - yes
   * - Linux aarch64
     - no
     - yes
   * - Windows x86_64
     - yes
     - yes
   * - macOS x86_64
     - yes
     - yes
   * - macOS arm64
     - no
     - yes

The exceptions:

- Qt 5.15.2 has no Linux aarch64 or macOS arm64 builds.
- On Linux aarch64, the PyQt wheels for Qt 6 need glibc 2.39 or newer, as in
  Debian 13 or Ubuntu 24.04.
- On macOS, the Qt 6 applications wheel is universal, covering both
  architectures.

Not supported: 32-bit and arm64 Windows, musl-based Linux such as Alpine,
PyPy, free-threaded Python builds, and Python before 3.11.  Older Qt and PyQt
versions are only available from earlier releases on PyPI.

Maintenance is hopeful rather than scheduled.  New Qt, PyQt and Python
versions are picked up when time allows, so there can be a delay before a
matching release.  If you need a version that hasn't been released yet, please
`open an issue`_ so it's known that someone is waiting for it.  Reports of
problems with the current release are welcome too.

.. _`open an issue`: https://github.com/altendky/pyqt-tools/issues

------------
Installation
------------

.. code-block:: powershell

  yourenv/Scripts/pip.exe install pyqt6-tools~=6.12

You will generally install pyqt6-tools using ``pip install``.  In most cases
you should be using virtualenv_ or venv_ to create isolated environments to
install your dependencies in.  The above command assumes an env in the
directory ``yourenv``.  The ``~=6.12`` is a `release compatible with`_
specifier that picks the latest pyqt6-tools built for that PyQt6_ version.  If
you are using a different PyQt6 version, use its major and minor version
instead.  PyPI keeps a list of `all available versions`_.

On Linux the Designer and QML plugins load Python's shared library,
``libpython3.X.so.1.0``, so they don't work with a Python built without one.
Debian and Ubuntu provide it for their Pythons in the ``libpython3.X`` package.
On macOS they likewise need ``libpython3.X.dylib`` in the Python's ``LIBDIR``,
which python.org, Homebrew and uv Pythons have.  The ``pyqt6-tools`` commands
tell the plugins which library to load with the ``PYQT_PLUGINS_LIBPYTHON``
environment variable.  If you run Designer or another Qt program some other
way, set it to the library's path yourself.

.. _virtualenv: https://virtualenv.pypa.io/en/stable/
.. _venv: https://docs.python.org/3/library/venv.html
.. _PyQt6: https://pypi.org/project/PyQt6/
.. _`release compatible with`: https://www.python.org/dev/peps/pep-0440/#compatible-release
.. _`all available versions`: https://pypi.org/project/pyqt6-tools/#history

PyQt extra
==========

.. code-block:: powershell

  yourenv/Scripts/pip.exe install "pyqt6-tools[pyqt]~=6.12"

As of pyqt6-tools v4, PyQt6 is an optional extra named ``pyqt``, so installing
pyqt6-tools leaves the PyQt6 you already have in place.  pyqt6-tools uses
PyQt6 for Designer's View Python Code.  Install the ``pyqt`` extra as shown
above to also install the PyQt6 version pyqt6-tools was built for.  The
``plugins`` extra installs it too.

Plugins extra
=============

.. code-block:: powershell

  yourenv/Scripts/pip.exe install "pyqt6-tools[plugins]~=6.12"

As of pyqt6-tools v4, the PyQt Designer and QML plugins from pyqt6-plugins_
are an optional extra named ``plugins``.  A plain
``pip install pyqt6-tools`` installs Designer and the other Qt tools and the
``pyqt6-tools`` commands run them without any Python plugin setup.

Install the ``plugins`` extra as shown above if you want Designer to load
custom widgets written in Python or QML to load Python plugins.  It adds:

- Designer's PyQt plugin, so ``PYQTDESIGNERPATH`` and ``--widget-path`` work,
- the exception dialog for exceptions raised by your widgets' Python code,
- the QML plugin and the PyQt QML import path,
- the example and test options: ``--example-widget-path``,
  ``--test-exception-dialog``, ``--run-qml-example`` and
  ``--test-qml-example``.

Using any of these options without the extra exits with an error saying to
install it.  pyqt6-plugins uses only Python's limited API, so one wheel per
platform serves Python 3.11 and later, including Python versions released
after it.

pyqt6-tools holds the wrappers.  The plugins are in pyqt6-plugins_, the Qt
application wrappers in qt6-tools_, and the applications themselves in
qt6-applications_.

.. _pyqt6-plugins: https://github.com/altendky/pyqt-tools/tree/main/packages/pyqt-plugins
.. _qt6-tools: https://github.com/altendky/pyqt-tools/tree/main/packages/qt-tools
.. _qt6-applications: https://github.com/altendky/pyqt-tools/tree/main/packages/qt-applications

-----
Usage
-----

A program is provided available as ``Scripts/pyqt6-tools.exe``.  There are
subcommands provided for each of Designer, QML Scene, the QML Test Runner, and
the resource compiler.
These wrapper commands provide additional functionality related to launching
the underlying programs.  A larger set of Qt application are available as
subcommands of the ``Scripts/qt6-tools.exe`` program.  In both cases, passing
``--help`` will list the available subcommands.

Additionally, each ``pyqt6-tools`` subcommand listed below includes a parameter
to run a basic example which can be used to see if the plugins are working.
These need the ``plugins`` extra.
These examples are `not` intended to be used as examples of good code.

Each subcommand searches up the filesystem tree from your current
working directory to find a ``.env`` file and loads it if found.  If found, the
environment variable ``DOT_ENV_DIRECTORY`` will be set to the directory
containing the ``.env`` file.  With this extra variable you can specify paths
relative to the ``.env`` location.

There are alternative ways to call ``Scripts/pyqt6-tools.exe``, ``python -m pyqt6_tools``
works the same way but allows you to choose the version of python to run the tools
with. On Windows if you create a shortcut to `pyqt6-tools.exe`, it will show a
command prompt that stays open for the duration of the launched application. You
can address this by using ``Scripts/pyqt6-toolsw.exe`` or ``pythonw -m pyqt6_tools``.

.. code-block:: powershell

  PYQTDESIGNERPATH=${PYQTDESIGNERPATH};${DOT_ENV_DIRECTORY}/path/to/my/widgets


Designer
========

There is a ``Scripts/pyqt6-tools.exe designer`` entry point that will help fill out
``PYQTDESIGNERPATH`` from either command line arguments or a ``.env`` file.
``PYQTDESIGNERPATH`` and the plugin options need the ``plugins`` extra.
Unknown arguments are passed through to the original Qt Designer program.

.. code-block::

    Usage: pyqt6-tools designer [OPTIONS]

    Options:
      -p, --widget-path DIRECTORY     Paths to be combined with PYQTDESIGNERPATH
      --example-widget-path           Include the path for the pyqt6-tools example
                                      button (c:\users\sda\testenv\lib\site-
                                      packages\pyqt6_plugins)

      --designer-help                 Pass through to get Designer's --help
      --test-exception-dialog         Raise an exception to check the exception
                                      dialog functionality.

      --qt-debug-plugins / --no-qt-debug-plugins
                                      Set QT_DEBUG_PLUGINS=1
      --help                          Show this message and exit.

When Designer is started with ``pyqt6-tools designer``, its View Python Code
menu item shows PyQt code rather than PySide code.  Designer then runs
``pyqt6-tools-uic``, which uses ``pyuic6`` for Python code and passes anything
else on to Qt's ``uic``, so View C++ Code still works.  This needs PyQt6, see
`PyQt extra`_.  Without it, View Python Code shows Qt's PySide code.

With Qt 5, run ``pyqt5-tools installuic`` once instead.  It keeps Qt's ``uic``
as ``qt-uic`` and puts ``pyqt5-tools-uic`` in its place, so this works however
Designer is started.  Run it again after reinstalling or upgrading
``qt5-applications``.

With the ``plugins`` extra, in addition to the standard features of the
official Designer plugin, this provides an exception dialog for your widget's
Python code.  Otherwise Designer in Windows silently crashes on Python
exceptions.

QML Plugin
==========

The QML plugin is included with the ``plugins`` extra.  It must be copied
manually to each directory where it is needed.  On Windows copy
``site-packages/pyqt6_plugins/Qt/plugins/pyqt6qmlplugin.dll``.  On Linux and
macOS copy ``libpyqt6qmlplugin.so``, or ``libpyqt6qmlplugin.dylib`` on macOS,
from ``site-packages/pyqt6_plugins/Qt/plugins/`` along with the ``loaders``
directory beside it.

QML Scene
=========

.. code-block::

    Usage: pyqt6-tools qmlscene [OPTIONS]

    Options:
      -p, --qml2-import-path DIRECTORY
                                      Paths to be combined with QML2_IMPORT_PATH
      --qmlscene-help                 Pass through to get QML scene's --help
      --qt-debug-plugins / --no-qt-debug-plugins
                                      Set QT_DEBUG_PLUGINS=1
      --run-qml-example               Run the pyqt6-tools QML example
      --help                          Show this message and exit.

QML Test Runner
===============

.. code-block::

    Usage: pyqt6-tools qmltestrunner [OPTIONS]

    Options:
      -p, --qml2-import-path DIRECTORY
                                      Paths to be combined with QML2_IMPORT_PATH
      --qmltestrunner-help            Pass through to get QML test runner's --help
      --qt-debug-plugins / --no-qt-debug-plugins
                                      Set QT_DEBUG_PLUGINS=1
      --test-qml-example              Test the pyqt6-tools QML example
      --help                          Show this message and exit.

Resource Compiler
=================

``pyqt6-tools rcc`` runs Qt's ``rcc`` with the arguments it's given, generating
Python unless another generator is chosen with ``-g``.  Qt's ``rcc`` writes
Python that imports PySide, so the imports in its Python output are changed to
PyQt6.

.. code-block:: powershell

  yourenv/Scripts/pyqt6-tools.exe rcc resources.qrc -o resources_rc.py

All options go to ``rcc``, so ``pyqt6-tools rcc --help`` shows its help.


--------------
Special Thanks
--------------

|MacStadium|

.. |MacStadium| image:: https://uploads-ssl.webflow.com/5ac3c046c82724970fc60918/5c019d917bba312af7553b49_MacStadium-developerlogo.png
   :alt: MacStadium
   :target: https://www.macstadium.com/

Thanks to MacStadium for providing me with a macOS system to develop and test
out the final pyqt6-tools platform.
